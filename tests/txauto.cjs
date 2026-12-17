// Radio tab: switching the automatic power reduction off, on and reading it.
const {chromium}=require('playwright'),assert=require('assert'),cp=require('child_process');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/google-chrome'});
 try{
 const p=await b.newPage({viewport:{width:360,height:740}}),sent=[],errors=[];let auto='on',max=19;
 p.on('pageerror',e=>errors.push(String(e)));p.on('dialog',d=>d.accept());
 await p.route('http://solar.test/**',r=>{
  const q=r.request(),u=new URL(q.url()),send=x=>r.fulfill({body:x,contentType:'text/plain'});
  if(u.pathname==='/')return r.fulfill({body:cp.execFileSync('node',['small.cjs']),contentType:'text/html'});
  if(u.pathname==='/cli'){const c=q.postData();sent.push(c);if(c.endsWith('off')){auto='off';max=22}if(c.endsWith('on'))auto='on';return send(`TX max ${max} dBm, set 22 dBm, auto ${auto}`)}
  if(u.pathname==='/data')return send('WiFi=192.168.0.5 BLE=0 left=0s mode=STA policy=9\n{}\n{}\n869.618,62.5,8,8\n\nRX');
  if(u.pathname==='/diag'||u.pathname==='/live')return send(Array(66).fill(0).join('|'));
  return send('');
 });
 await p.goto('http://solar.test/#radio');
 await p.waitForFunction(()=>document.getElementById('status').textContent.startsWith('Połączono'));
 const step=async(id,text)=>{await p.waitForTimeout(500);await p.click(id);await p.waitForFunction(t=>document.getElementById('txAuto').textContent===t,text,{timeout:5000})};
 await step('#txAutoGet','włączone · moc teraz 19 dBm');
 await step('#txAutoOff','wyłączone · moc teraz 22 dBm');
 await step('#txAutoOn','włączone · moc teraz 22 dBm');
 assert.deepEqual(sent,['svc txauto','svc txauto off','svc txauto on']);assert.deepEqual(errors,[]);
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 console.log('PASS automatic power reduction switch in the panel');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
