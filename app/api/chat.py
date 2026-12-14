from fastapi import APIRouter,Request,HTTPException
from langchain.messages import *
from openai import APITimeoutError
from langgraph.errors import GraphRecursionError
from app.schemas.chat import ChatRequest, ChatResponse
from psycopg import OperationalError, InterfaceError
from psycopg_pool import PoolTimeout
from fastapi.responses import StreamingResponse
import json
from app.product_cards import product_card, mentioned_cards
router = APIRouter()

def stream_events(agent, request):
    """Forward only public model text, never tool payloads or provider errors."""
    def event(kind, **payload):
        return 'data: ' + json.dumps({'type': kind, **payload}, ensure_ascii=False) + '\n\n'
    yield event('start')
    active_id = None
    candidates = {}
    final_text = ''
    try:
        for mode, payload in agent.stream(
            {'messages': [HumanMessage(content=request.message)]},
            config={'configurable': {'thread_id': request.session_id}, 'recursion_limit': 12},
            stream_mode=['messages', 'updates'],
        ):
            if mode == 'updates':
                for update in payload.values():
                    if not isinstance(update, dict):
                        continue
                    for message in update.get('messages', []):
                        if not isinstance(message, ToolMessage) or message.name != 'search_products' or message.status != 'success':
                            continue
                        artifact = message.artifact
                        if not isinstance(artifact, dict) or not isinstance(artifact.get('products'), list):
                            continue
                        for item in artifact['products']:
                            card = product_card(item)
                            if card:
                                candidates[card['id']] = card
                continue
            if mode != 'messages':
                continue
            chunk, metadata = payload
            if not isinstance(chunk, AIMessage) or metadata.get('langgraph_node') != 'model':
                continue
            message_id = chunk.id
            if message_id != active_id:
                active_id = message_id
                final_text = ''
                yield event('reset')
            if getattr(chunk, 'tool_call_chunks', None) or chunk.tool_calls:
                final_text = ''
                yield event('reset')
                continue
            for block in chunk.content_blocks:
                if block.get('type') == 'text' and block.get('text'):
                    final_text += block['text']
                    yield event('token', text=block['text'])
        cards = mentioned_cards(candidates, final_text)
        if cards:
            yield event('products', products=cards)
        yield event('done')
    except Exception:
        yield event('error', message='本次回复未完成，请稍后重试')


@router.post('/chat/stream')
def chat_stream(request: ChatRequest, http_request: Request):
    return StreamingResponse(
        stream_events(http_request.app.state.recommendation_agent, request),
        media_type='text/event-stream',
        headers={'Cache-Control': 'no-cache, no-transform', 'X-Accel-Buffering': 'no'},
    )

@router.post("/chat",response_model=ChatResponse)
def chat(request: ChatRequest,http_request:Request)->ChatResponse:
    recommendation_agent=http_request.app.state.recommendation_agent
    config={
        "configurable":{
            "thread_id":request.session_id
        },
        "recursion_limit":12
    }
    try:
        result=recommendation_agent.invoke(
            {
                "messages":[
                    HumanMessage(content=request.message)
                ]
            },
            config=config,
        )
    except APITimeoutError as error:
        raise HTTPException(
            status_code=504,
            detail="模型响应超时",
        )from error

    except(OperationalError,InterfaceError,PoolTimeout) as error:
        raise HTTPException(
            status_code=503,
            detail="会话存储暂不可用",
        )from error
    except GraphRecursionError as error:
        raise HTTPException(
            status_code=503,
            detail="本次处理步骤过多，请缩小查询范围后重试"
        )

    except Exception as error:
        # Do not send provider errors, URLs or credentials to the browser.
        raise HTTPException(status_code=503, detail="助手暂时不可用，请稍后重试") from None

    return ChatResponse(
        reply=result["messages"][-1].content,
    )
