import json
from typing import NotRequired

from langchain.agents import AgentState
from langchain.agents.middleware import (
    AgentMiddleware,
    ModelRequest,
)
from langchain.messages import SystemMessage

from app.JEV.router import classify_intent

class JevState(AgentState):
    jev_route: NotRequired[dict|None]

class JevRoutingMiddleware(AgentMiddleware):

    state_class = JevState

    def before_agent(self, state, runtime):
        messages = state["messages"]
        current_index=next(
            (
                index
                for index in range(len(messages) - 1, -1, -1)
                if messages[index].type == "human"
            ),
        None,
        )

        #每轮覆盖不沿用上一轮
        if current_index is None:
            return{"jev_route":None}

        current=messages[current_index]

        if not isinstance(current.content,str):
            return{"jev_route":None}

        history=[]

        for message in messages[:current_index][-20:]:
            if message.type not in {"human","ai"}:
                continue

            if not isinstance(message.content,str):
                continue

            if not message.content.strip():
                continue

            history.append({
                "role":(
                    "user"
                    if message.type=="human"
                    else "assistant"

                ),
                "content":message.content,
            })
        route=classify_intent(history=history,message=current.content)
        return {"jev_route":route}

    def wrap_model_call(self,request:ModelRequest,handler):
        return _wrap_model_call(self, request, handler)

def _wrap_model_call(self,request:ModelRequest,handler):
    route = request.state.get("jev_route")

    if not route or route.get("status")!="ok":
        return handler(request)

    probabilities=json.dumps(
        route["probabilities"],
        ensure_ascii=False,
    )
    guidance = (
        "\n\n本轮意图分类辅助信息："
        f"{probabilities}。"
        "needs_knowledge表示知识解释需求，"
        "needs_products表示具体商品查询需求。"
        "这些概率仅供参考，不是事实依据或工具执行结果；"
        "不得据此编造答案、取消必要查询，"
        "也不得向用户展示内部概率。"
        "继续遵守原有知识与商品工具使用规则。"
    )
    original = request.system_message
    blocks = (
        list(original.content_blocks)
        if original is not None
        else []
    )
    blocks.append({
        "type": "text",
        "text": guidance,
    })

    updated_request = request.override(
        system_message=SystemMessage(content=blocks)
    )

    return handler(updated_request)
