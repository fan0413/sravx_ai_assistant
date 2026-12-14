import unittest
from unittest.mock import patch, Mock
from fastapi.testclient import TestClient
from langchain.messages import HumanMessage, AIMessage, AIMessageChunk, ToolMessage
from app.api.chat import stream_events
from app.schemas.chat import ChatRequest
from app.JEV.Jev_middleware import JevRoutingMiddleware
from app.main import app
from app.tools.search_products import search_products


class ReleaseTests(unittest.TestCase):
    def test_stream_text_only(self):
        agent = Mock()
        agent.stream.return_value = iter([
            ('messages', (ToolMessage(content='private tool payload', tool_call_id='1'), {'langgraph_node': 'tools'})),
            ('messages', (AIMessageChunk(content='你好', id='answer'), {'langgraph_node': 'model'})),
            ('messages', (AIMessageChunk(content='，欢迎', id='answer'), {'langgraph_node': 'model'})),
        ])
        body = ''.join(stream_events(agent, ChatRequest(message='你好', session_id='stream-test')))
        self.assertIn('你好', body)
        self.assertIn('，欢迎', body)
        self.assertIn('"type": "done"', body)
        self.assertNotIn('private tool payload', body)
        self.assertEqual(agent.stream.call_args.kwargs['stream_mode'], ['messages', 'updates'])

    def test_stream_error_redacted(self):
        agent = Mock()
        agent.stream.side_effect = RuntimeError('private credential')
        body = ''.join(stream_events(agent, ChatRequest(message='你好', session_id='stream-error')))
        self.assertIn('"type": "error"', body)
        self.assertNotIn('private credential', body)
        self.assertNotIn('"type": "done"', body)

    def test_stream_endpoint(self):
        agent = Mock()
        agent.stream.return_value = iter([('messages', (AIMessageChunk(content='回复', id='test'), {'langgraph_node': 'model'}))])
        app.state.recommendation_agent = agent
        result = TestClient(app).post('/api/chat/stream', json={'message': '你好', 'session_id': 'stream'})
        self.assertIn('text/event-stream', result.headers['content-type'])
        self.assertEqual(result.headers['x-accel-buffering'], 'no')
        self.assertIn('回复', result.text)

    def test_first_and_followup_turn(self):
        middleware = JevRoutingMiddleware()
        with patch('app.JEV.Jev_middleware.classify_intent', return_value={'status': 'fallback'}) as route:
            middleware.before_agent({'messages': [HumanMessage(content='你好')]}, None)
            self.assertEqual(route.call_args.kwargs['history'], [])
            middleware.before_agent({'messages': [HumanMessage(content='直剪'), AIMessage(content='您好'), HumanMessage(content='弯剪呢')]}, None)
            self.assertEqual(len(route.call_args.kwargs['history']), 2)

    def test_middleware_hook_registered(self):
        self.assertIn('wrap_model_call', JevRoutingMiddleware.__dict__)
        request = Mock()
        request.state = {'jev_route': {'status': 'ok', 'probabilities': {'needs_knowledge': .9}}}
        request.system_message = None
        handler = Mock(return_value='reply')
        self.assertEqual(JevRoutingMiddleware().wrap_model_call(request, handler), 'reply')
        self.assertIn('needs_knowledge', request.override.call_args.kwargs['system_message'].content_blocks[-1]['text'])

    def test_web_and_api(self):
        # No lifespan: do not call paid services or modify a real database.
        client = TestClient(app, raise_server_exceptions=False)
        self.assertEqual(client.get('/assistant/').status_code, 200)
        self.assertEqual(client.get('/assistant/assets/chat.js').status_code, 200)
        self.assertEqual(client.get('/assistant/assets/.env').status_code, 404)
        self.assertEqual(client.get('/docs').status_code, 404)
        self.assertEqual(client.post('/api/chat', json={'message': ' ', 'session_id': 'x'}).status_code, 422)
        agent = Mock()
        agent.invoke.return_value = {'messages': [AIMessage(content='测试回答')]}
        app.state.recommendation_agent = agent
        self.assertEqual(client.post('/api/chat', json={'message': '你好', 'session_id': 'test'}).json(), {'reply': '测试回答'})
        agent.invoke.side_effect = RuntimeError('private-provider-secret')
        result = client.post('/api/chat', json={'message': '你好', 'session_id': 'test'})
        self.assertEqual(result.status_code, 503)
        self.assertNotIn('private-provider-secret', result.text)

    def test_test_products_excluded(self):
        response = Mock()
        response.json.return_value = {'success': True, 'data': [{'name': '测试勿购直剪'}, {'name': '正式直剪', 'price': 200}]}
        with patch('app.tools.search_products.httpx.get', return_value=response):
            products = search_products.invoke({'keyword': '直剪'})['products']
        self.assertEqual([p['name'] for p in products], ['正式直剪'])


if __name__ == '__main__':
    unittest.main()
