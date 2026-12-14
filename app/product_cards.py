"""Public card fields sourced exclusively from successful catalog tool results."""
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
import re

TEST_MARKERS = ('测试', '勿购', '勿拍')


def product_card(item):
    if not isinstance(item, dict):
        return None
    raw_id = str(item.get('id', ''))
    name = str(item.get('name') or '').strip()
    if not re.fullmatch(r'[1-9]\d{0,14}', raw_id) or not name or any(word in name for word in TEST_MARKERS):
        return None
    price = None
    try:
        amount = Decimal(str(item.get('starting_price_yuan', item.get('price'))))
        if amount.is_finite() and 0 <= amount <= 99999999.99:
            price = format(amount.quantize(Decimal('.01')), 'f')
    except (InvalidOperation, ValueError, TypeError):
        pass
    image = item.get('image_url') or item.get('cover_image') or ''
    if not isinstance(image, str):
        image = ''
    try:
        url = urlsplit(image)
        if len(image) > 4096 or not ((url.scheme == 'https' and url.hostname and not url.username and not url.password) or image.startswith('/static/')):
            image = ''
    except ValueError:
        image = ''
    return {'id': raw_id, 'name': name[:200], 'starting_price_yuan': price,
            'image_url': image, 'url': f'https://sravxpet.com/#/pages/product-detail/index?id={raw_id}'}


def mentioned_cards(candidates, reply):
    normalize = lambda value: re.sub(r'[\s*`_]', '', value)
    text = normalize(reply)
    return [card for card in candidates.values() if normalize(card['name']) in text][:3]
