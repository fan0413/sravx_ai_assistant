const { chromium } = require('../release/browser/node_modules/playwright');
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.join(__dirname, '../app/web');
const server = http.createServer((req, res) => {
  const file = req.url === '/assistant/' ? 'index.html' : req.url.replace('/assistant/assets/', '');
  if (!['index.html','style.css','chat.js'].includes(file)) { res.writeHead(404).end(); return; }
  res.setHeader('Content-Type', file.endsWith('.js') ? 'application/javascript' : file.endsWith('.css') ? 'text/css' : 'text/html');
  res.end(fs.readFileSync(path.join(root,file)));
});
(async () => {
  await new Promise(resolve => server.listen(0,'127.0.0.1',resolve));
  const browser = await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,
    args:process.env.SRAVX_CHAT_DIRECT ? ['--no-proxy-server','--host-resolver-rules=MAP sravxpet.com 42.192.115.210'] : []});
  try {
    for (const width of [1440,390,320]) {
      const page = await browser.newPage({viewport:{width,height:900}});
      const errors=[]; page.on('pageerror',error=>errors.push(error.message));
      let fail=false;
      await page.route('**/api/chat', route=>route.fulfill({status:fail?503:200,contentType:'application/json',body:JSON.stringify({reply:'测试回答 <script>window.leaked=true</script>'})}));
      await page.goto(process.env.SRAVX_CHAT_URL || `http://127.0.0.1:${server.address().port}/assistant/`, {waitUntil:'domcontentloaded', timeout:60000});
      await page.locator('#input').fill('测试'); await page.locator('#send').click();
      await page.locator('.bot').filter({hasText:'测试回答'}).waitFor();
      assert.equal(await page.evaluate(()=>window.leaked),undefined);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await page.locator('#reset').click(); assert.equal(await page.locator('.user').count(),0);
      fail=true; await page.locator('#input').fill('失败重试'); await page.locator('#send').click();
      await page.locator('.bot').filter({hasText:'未能完成'}).waitFor();
      assert.equal(await page.locator('#input').inputValue(),'失败重试');
      assert.ok(await page.locator('#send').isEnabled()); assert.deepEqual(errors,[]);
      await page.screenshot({path:path.join(__dirname,`../release/chat-${width}.png`),fullPage:true});
      await page.close(); console.log(`UI_PASS width=${width}`);
    }
  } finally { await browser.close(); server.close(); }
})().catch(error=>{console.error(error);server.close();process.exitCode=1;});
