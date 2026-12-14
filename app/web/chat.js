if (new URLSearchParams(location.search).get('embed') === '1') document.body.classList.add('embedded');
const messages = document.querySelector('#messages');
const input = document.querySelector('#input');
const send = document.querySelector('#send');
const status = document.querySelector('#status');
let session = crypto.randomUUID();
let busy = false;
function append(text, role) {
  const row = document.createElement('div'); row.className = 'message ' + role + '-row';
  if (role === 'bot') {
    const logo = document.createElement('img'); logo.src = '/sravx-icon-v2-180.png';
    logo.alt = 'SRAVX'; logo.className = 'avatar'; row.append(logo);
  }
  const p = document.createElement('div'); p.className = role + ' bubble'; p.textContent = text;
  row.append(p); messages.append(row); messages.scrollTop = messages.scrollHeight;
  return p;
}
messages.replaceChildren();
append('你好，想了解剪刀的材质、剪型，还是查询具体商品？', 'bot');

function appendProductCards(products) {
  const section = document.createElement('section');
  section.className = 'product-recommendations'; section.setAttribute('aria-label', '回复涉及的商品');
  const title = document.createElement('p'); title.className = 'cards-title'; title.textContent = '回复涉及的商品'; section.append(title);
  const seen = new Set();
  for (const product of products.slice(0, 3)) {
    if (!product || !/^[1-9]\d{0,14}$/.test(String(product.id)) || typeof product.name !== 'string' || seen.has(String(product.id))) continue;
    seen.add(String(product.id));
    const card = document.createElement('a'); card.className = 'product-card';
    card.href = 'https://sravxpet.com/#/pages/product-detail/index?id=' + product.id;
    card.target = '_blank'; card.rel = 'noopener'; card.setAttribute('aria-label', '查看商品：' + product.name);
    const media = document.createElement('div'); media.className = 'card-media';
    const fallback = document.createElement('span'); fallback.textContent = '暂无图片'; media.append(fallback);
    if (typeof product.image_url === 'string' && (product.image_url.startsWith('https://') || product.image_url.startsWith('/static/'))) {
      const img = document.createElement('img'); img.alt = product.name; img.loading = 'lazy'; img.referrerPolicy = 'no-referrer';
      img.onload = () => { fallback.hidden = true; }; img.onerror = () => { img.remove(); fallback.hidden = false; fallback.textContent = '图片暂不可用'; };
      img.src = product.image_url; media.append(img);
    }
    const info = document.createElement('div'); info.className = 'card-info';
    const name = document.createElement('strong'); name.textContent = product.name;
    const price = document.createElement('span'); price.className = 'card-price';
    const amount = product.starting_price_yuan;
    price.textContent = typeof amount === 'string' && /^\d+(\.\d{1,2})?$/.test(amount) ? '¥' + Number(amount).toLocaleString('zh-CN', {maximumFractionDigits: 2}) + ' 起' : '价格待确认';
    const cta = document.createElement('span'); cta.className = 'card-cta'; cta.textContent = '查看商品与规格 ↗';
    info.append(name, price, cta); card.append(media, info); section.append(card);
  }
  if (!seen.size) return null;
  const note = document.createElement('p'); note.className = 'cards-note'; note.textContent = '起售价不等于所选规格成交价，价格与库存以商品页为准。'; section.append(note);
  messages.append(section); messages.scrollTop = messages.scrollHeight;
  return section;
}
document.querySelector('#reset').onclick = () => {
  if (busy) return;
  session = crypto.randomUUID(); messages.replaceChildren();
  append('已开始新对话。你想了解什么？', 'bot');
};
document.querySelector('#form').onsubmit = async (event) => {
  event.preventDefault();
  const message = input.value.trim(); if (!message || busy) return;
  busy = true; send.disabled = true; document.querySelector('#reset').disabled = true;
  append(message, 'user'); input.value = ''; status.textContent = '正在查询，请稍候…';
  const reply = append('正在查询…', 'bot');
  let replyText = '';
  let cardSection = null;
  const controller = new AbortController(); const timer = setTimeout(() => controller.abort(), 115000);
  try {
    const response = await fetch('/api/chat/stream', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({message, session_id: session}), signal: controller.signal});
    if (!response.ok) throw new Error('unavailable');
    if (!response.body) throw new Error('missing stream');
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '', completed = false;
    try {
      while (true) {
        const { value, done } = await reader.read();
        buffer += decoder.decode(value, { stream: !done });
        let boundary;
        while ((boundary = buffer.indexOf('\n\n')) !== -1) {
          const frame = buffer.slice(0, boundary); buffer = buffer.slice(boundary + 2);
          const line = frame.split('\n').find(line => line.startsWith('data: '));
          if (!line) continue;
          const event = JSON.parse(line.slice(6));
          if (event.type === 'reset') { replyText = ''; reply.textContent = '正在查询…'; cardSection?.remove(); cardSection = null; }
          if (event.type === 'token' && typeof event.text === 'string') {
            const nearBottom = messages.scrollHeight - messages.scrollTop - messages.clientHeight < 90;
            replyText += event.text; reply.textContent = replyText; status.textContent = '正在回复…';
            if (nearBottom) messages.scrollTop = messages.scrollHeight;
          }
          if (event.type === 'error') throw new Error('stream failed');
          if (event.type === 'products' && Array.isArray(event.products)) { cardSection?.remove(); cardSection = appendProductCards(event.products); }
          if (event.type === 'done') completed = true;
        }
        if (done) break;
      }
      if (!completed || !replyText.trim()) throw new Error('incomplete stream');
    } finally { await reader.cancel().catch(() => {}); }
  } catch (_) {
    cardSection?.remove();
    reply.textContent = (replyText ? replyText + '\n\n' : '') + '本次回复未能完成，请稍后重新发送。'; input.value = message;
  } finally {
    clearTimeout(timer); busy = false; send.disabled = false;
    document.querySelector('#reset').disabled = false; status.textContent = ''; input.focus();
  }
};
// The markup starts disabled so a slow script download cannot submit the form natively.
send.disabled = false;
