const {chromium}=require('../release/browser/node_modules/playwright');
const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const widget=path.resolve('E:/sravxapp/sravx/public/sravx-assistant-widget.js');
const web=path.resolve(__dirname,'../app/web');
const demoProducts=[{id:'123',name:'模拟弯剪 · 卡片显示测试',starting_price_yuan:'268.50',image_url:'https://cards.example.test/good.svg'},
 {id:'124',name:'无图模拟直剪',starting_price_yuan:null,image_url:'https://cards.example.test/missing.png'}];
const productEvent=process.env.SRAVX_TEST_CARDS ? 'data: '+JSON.stringify({type:'products',products:demoProducts})+'\n\n' : '';
const server=http.createServer((req,res)=>{
  const url=new URL(req.url,'http://localhost');
  let file;
  if(url.pathname==='/api/chat/stream'){
    res.writeHead(200,{'Content-Type':'text/event-stream; charset=utf-8'});
    res.write('data: {"type":"reset"}\n\ndata: {"type":"token","text":"这是"}\n\n');
    setTimeout(()=>res.end('data: {"type":"token","text":"测试回复"}\n\n'+productEvent+'data: {"type":"done"}\n\n'),800);return;
  }
  if(url.pathname==='/'){res.setHeader('Content-Type','text/html; charset=utf-8');res.end('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><h1>SRAVX 官网</h1><script defer src="/sravx-assistant-widget.js"></script>');return;}
  if(url.pathname==='/sravx-assistant-widget.js')file=widget;
  else if(url.pathname==='/sravx-icon-v2-180.png')file='E:/sravxapp/sravx/public/sravx-icon-v2-180.png';
  else if(url.pathname==='/assistant/')file=path.join(web,'index.html');
  else if(['/assistant/assets/chat.js','/assistant/assets/style.css'].includes(url.pathname))file=path.join(web,path.basename(url.pathname));
  if(!file){res.writeHead(404).end();return;}
  res.setHeader('Content-Type',file.endsWith('.js')?'application/javascript':file.endsWith('.css')?'text/css':file.endsWith('.png')?'image/png':'text/html');res.end(fs.readFileSync(file));
});
(async()=>{
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--no-proxy-server','--host-resolver-rules=MAP sravxpet.com 42.192.115.210']});
 try{
 for(const width of [1440,390,320]){
  const page=await browser.newPage({viewport:{width,height:900},hasTouch:width<600});const errors=[];page.on('pageerror',e=>errors.push(e.message));let calls=0;
  await page.route('https://cards.example.test/**',route=>route.request().url().endsWith('good.svg')?route.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="80" height="80"><rect width="80" height="80" fill="#edf5ed"/><path d="M20 20L60 60M20 60L60 20" stroke="#315c4b" stroke-width="3"/></svg>'}):route.fulfill({status:404,body:''}));
  if(process.env.SRAVX_WIDGET_URL) await page.route('**/api/chat/stream',route=>{calls++;return route.fulfill({status:200,contentType:'text/event-stream',body:'data: {"type":"token","text":"这是测试回复"}\n\n'+productEvent+'data: {"type":"done"}\n\n'});});
  else page.on('request',req=>{if(req.url().endsWith('/api/chat/stream'))calls++;});
  await page.goto(process.env.SRAVX_WIDGET_URL||`http://127.0.0.1:${server.address().port}/`,{waitUntil:'domcontentloaded',timeout:60000});
  const launch=page.locator('#sravx-ai-widget .launch');await launch.waitFor();
  assert.equal(await page.locator('#sravx-ai-widget iframe').getAttribute('src'),null);
  const before=await launch.boundingBox();
  if(width>600){
    await page.mouse.move(before.x+before.width/2,before.y+before.height/2);await page.mouse.down();
    await page.mouse.move(20,30,{steps:12});await page.mouse.up();
  }else{
    const cdp=await page.context().newCDPSession(page);
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:before.x+before.width/2,y:before.y+before.height/2}]});
    await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:20,y:30}]});
    await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});await cdp.detach();
  }
  const after=await launch.boundingBox();assert.ok(after.x<before.x && after.y<before.y);
  assert.ok(after.x>=8 && after.y>=8);assert.equal(await launch.getAttribute('aria-expanded'),'false');
  await launch.click();const frame=page.frameLocator('#sravx-ai-widget iframe');await frame.locator('#input').waitFor();
  await frame.locator('#input').fill('测试选购');await frame.locator('#send').click();
  if(!process.env.SRAVX_WIDGET_URL){await frame.locator('.bot').filter({hasText:/^这是$/}).waitFor();assert.ok(await frame.locator('#send').isDisabled());}
  await frame.locator('.bot').filter({hasText:'这是测试回复'}).waitFor();
  assert.equal(await frame.locator('.bot-row .avatar').count(),2);
  if(process.env.SRAVX_TEST_CARDS){
    await frame.locator('.product-card').first().waitFor();assert.equal(await frame.locator('.product-card').count(),2);
    assert.equal(await frame.locator('.product-card').first().getAttribute('href'),'https://sravxpet.com/#/pages/product-detail/index?id=123');
    assert.equal(await frame.locator('.product-card').first().getAttribute('target'),'_blank');
    assert.match(await frame.locator('.product-card').first().innerText(),/268.5/);
    assert.match(await frame.locator('.product-card').nth(1).innerText(),/价格待确认/);
    await frame.locator('.product-card').nth(1).getByText('图片暂不可用',{exact:true}).waitFor();
    assert.ok(await frame.locator('#messages').evaluate(el=>el.scrollWidth<=el.clientWidth));
  }
  const userBox=await frame.locator('.user').boundingBox(),botBox=await frame.locator('.bot').last().boundingBox();assert.ok(userBox.x>botBox.x);
  await page.locator('#sravx-ai-widget .close').click();assert.equal(await launch.getAttribute('aria-expanded'),'false');
  await launch.click();assert.equal(await frame.locator('.user').count(),1);assert.equal(calls,1);
  const rect=await page.locator('#sravx-ai-widget .panel').boundingBox();assert.ok(rect.x>=0 && rect.x+rect.width<=width && rect.y>=0 && rect.y+rect.height<=900);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.screenshot({path:path.join(__dirname,`../release/widget-${width}.png`),fullPage:false});
  await frame.locator('#input').press('Escape');assert.equal(await launch.getAttribute('aria-expanded'),'false');
  assert.deepEqual(errors,[]);await page.close();console.log('WIDGET_PASS',width);
 }
 }finally{await browser.close();server.close();}
})().catch(e=>{console.error(e);server.close();process.exitCode=1;});
