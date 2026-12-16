// Web console: request, escaping, refusal messages, restart and previous image.
const {chromium}=require('playwright'),assert=require('assert'),cp=require('child_process');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/google-chrome',headless:true});
 try{
 const p=await browser.newPage({viewport:{width:390,height:840}}),errors=[],sent=[];
 p.on('pageerror',e=>errors.push(String(e)));p.on('dialog',d=>d.accept());
 let status=200;
 await p.route('http://solar.test/**',r=>{
  const q=r.request(),u=new URL(q.url()),send=(body,s=200)=>r.fulfill({body,status:s,contentType:'text/plain'});
  if(u.pathname==='/')return r.fulfill({body:cp.execFileSync('node',['small.cjs']),contentType:'text/html'});
  if(u.pathname==='/cli'){assert.equal(q.method(),'POST');assert.equal(q.headers()['x-sq6rt'],'1');sent.push(q.postData());return send(status===200?'> <b>SQ6RT</b> Solar':'Trwa aktualizacja lub restart',status)}
  if(u.pathname==='/data')return send('WiFi=192.168.0.5 BLE=0 left=0s mode=STA policy=9\n{"recv":6,"sent":2,"recv_errors":0}\n{}\n869.618,62.5,8,8\n\nRX');
  if(u.pathname==='/diag'||u.pathname==='/live')return send(Array(66).fill(0).join('|'));
  if(u.pathname==='/roles')return send('');
  return send('',404);
 });
 await p.goto('http://solar.test/#serwis');
 await p.waitForFunction(()=>document.getElementById('status').textContent.startsWith('Połączono'));
 assert(await p.locator('#network').isVisible(),'Wi-Fi settings available in STA mode');
 await p.fill('#cliIn','get name');await p.click('#cliForm button');
 await p.waitForFunction(()=>document.getElementById('cliOut').textContent.includes('> get name'));
 assert((await p.textContent('#cliOut')).includes('<b>SQ6RT</b>'));assert.equal(await p.locator('#cliOut b').count(),0);
 await p.waitForTimeout(400);await p.click('#cliBoot');await p.waitForFunction(()=>document.getElementById('cliOut').textContent.includes('svc restart'));
 status=409;await p.waitForTimeout(400);await p.click('#cliBack');await p.waitForFunction(()=>document.getElementById('cliOut').textContent.includes('Trwa aktualizacja'));
 assert.deepEqual(sent,['get name','svc restart','svc rollback']);assert.deepEqual(errors,[]);
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'no horizontal scroll');
 console.log('PASS web console, text escaping, restart, previous image, refusal, Wi-Fi settings in STA');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
