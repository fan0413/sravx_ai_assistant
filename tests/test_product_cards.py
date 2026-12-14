import json
import unittest
from unittest.mock import Mock, patch
from langchain.messages import ToolMessage, AIMessageChunk
from app.product_cards import product_card, mentioned_cards
from app.api.chat import stream_events
from app.schemas.chat import ChatRequest
from app.tools.search_products import search_products


class ProductCardTests(unittest.TestCase):
    def test_real_agent_graph_preserves_tool_card_artifacts(self):
        from langchain.agents import create_agent
        from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
        from langchain.messages import AIMessage
        class FixtureModel(FakeMessagesListChatModel):
            def bind_tools(self, tools, **kwargs):
                return self
        model = FixtureModel(responses=[
            AIMessage(content='', tool_calls=[{'id': 'lookup', 'name': 'search_products', 'args': {'keyword': '直剪'}}]),
            AIMessage(content='可以看看正式直剪。'),
        ])
        agent = create_agent(model=model, tools=[search_products])
        response = Mock()
        response.json.return_value = {'success': True, 'data': [{'id': 123, 'name': '正式直剪', 'price': '268'}]}
        with patch('app.tools.search_products.httpx.get', return_value=response):
            body = ''.join(stream_events(agent, ChatRequest(message='查直剪', session_id='graph')))
        self.assertIn('"type": "products"', body)
        self.assertIn('id=123', body)
        self.assertIn('"type": "done"', body)

    def test_card_fields_and_missing_price(self):
        card = product_card({'id': 123, 'name': '正式直剪', 'price': '268.50', 'cover_image': 'https://example.com/photo.png'})
        self.assertEqual(card['starting_price_yuan'], '268.50')
        self.assertTrue(card['url'].endswith('id=123'))
        self.assertIsNone(product_card({'id': 1, 'name': '正式直剪', 'price': None})['starting_price_yuan'])
        for price in ['NaN', 'Infinity', -1, 'bad']:
            self.assertIsNone(product_card({'id': 1, 'name': '直剪', 'price': price})['starting_price_yuan'])
        for row in [{'id': 'x', 'name': '正式商品'}, {'id': 1, 'name': '测试勿购直剪'}]:
            self.assertIsNone(product_card(row))
        self.assertEqual(product_card({'id': 1, 'name': '直剪', 'cover_image': 'javascript:bad'})['image_url'], '')

    def test_tool_artifact_does_not_send_image_urls_to_model(self):
        response = Mock()
        response.json.return_value = {'success': True, 'data': [{'id': 123, 'name': '正式直剪', 'price': '268.5', 'cover_image': 'https://example.com/public-signed-image'}]}
        with patch('app.tools.search_products.httpx.get', return_value=response):
            result = search_products.invoke({'type': 'tool_call', 'id': 'call-1', 'name': 'search_products', 'args': {'keyword': '直剪'}})
        self.assertIsInstance(result, ToolMessage)
        self.assertNotIn('public-signed-image', result.content)
        self.assertEqual(result.artifact['products'][0]['id'], '123')

    def test_stream_cards_are_current_verified_mentioned_products_only(self):
        cards = [product_card({'id': i, 'name': f'正式直剪{i}', 'price': i}) for i in [1, 2]]
        tool = ToolMessage(content='model text', name='search_products', tool_call_id='1', artifact={'products': cards})
        agent = Mock()
        agent.stream.return_value = iter([
            ('updates', {'tools': {'messages': [tool]}}),
            ('messages', (AIMessageChunk(content='推荐**正式直剪2**。', id='reply'), {'langgraph_node': 'model'})),
        ])
        events = [json.loads(frame[6:]) for frame in stream_events(agent, ChatRequest(message='直剪', session_id='card-test'))]
        products = next(event['products'] for event in events if event['type'] == 'products')
        self.assertEqual([card['id'] for card in products], ['2'])
        self.assertEqual(events[-1]['type'], 'done')

    def test_no_catalog_evidence_means_no_cards(self):
        agent = Mock()
        agent.stream.return_value = iter([('messages', (AIMessageChunk(content='正式直剪1，编号1', id='reply'), {'langgraph_node': 'model'}))])
        self.assertNotIn('"type": "products"', ''.join(stream_events(agent, ChatRequest(message='查询', session_id='missing'))))
        self.assertEqual(mentioned_cards({}, '随意编造'), [])


if __name__ == '__main__':
    unittest.main()
