// Replay the already authorized real reply; no additional model calls or business writes.
const {chromium}=require('../release/browser/node_modules/playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const report=JSON.parse(fs.readFileSync(path.join(__dirname,'../release/real-product-cards-1.json'),'utf8'));
const products=report.events.find(e=>e.type==='products').products;
(async()=>{const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--no-proxy-server','--host-resolver-rules=MAP sravxpet.com 42.192.115.210']});try{
 for(const width of [1440,390,320]){
  const context=await browser.newContext({viewport:{width,height:1000}});
  await context.route('**/api/v1/**',route=>route.request().method()==='GET'?route.continue():route.abort());
  const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/api/chat/stream',route=>route.fulfill({contentType:'text/event-stream',body:report.events.map(e=>'data: '+JSON.stringify(e)+'\n\n').join('')}));
  await page.goto('https://sravxpet.com/',{waitUntil:'domcontentloaded'});await page.locator('#sravx-ai-widget .launch').click();
  const frame=page.frameLocator('#sravx-ai-widget iframe');await frame.locator('#input').fill(report.question);await frame.locator('#send').click();
  await frame.locator('.product-card').nth(products.length-1).waitFor();assert.equal(await frame.locator('.product-card').count(),products.length);
  for(let i=0;i<products.length;i++){
   const card=frame.locator('.product-card').nth(i);assert.equal(await card.getAttribute('href'),products[i].url);assert.ok((await card.innerText()).includes(products[i].name));
  }
  assert.ok(await frame.locator('#messages').evaluate(el=>el.scrollWidth<=el.clientWidth));
  await frame.locator('.product-card').first().scrollIntoViewIfNeeded();
  if(products[0].image_url)await frame.locator('.product-card img').first().evaluate(img=>img.decode().catch(()=>{}));
  await page.screenshot({path:path.join(__dirname,`../release/real-cards-${width}.png`),fullPage:false});
  if(width===1440){
   const popupPromise=page.waitForEvent('popup');await frame.locator('.product-card').first().click();const popup=await popupPromise;
   await popup.waitForURL('**/#/pages/product-detail/index?id='+products[0].id);
   await popup.locator('.buy-title').waitFor({timeout:30000});
   assert.ok((await popup.locator('.buy-title').innerText()).includes(products[0].name));await popup.close();
  }
  assert.deepEqual(errors,[]);await context.close();console.log('REAL_CARD_REPLAY_PASS',width);
 }
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1;});
