const {chromium}=require('playwright'),assert=require('assert'),cp=require('child_process');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM,headless:true});
 try {
 const p=await browser.newPage({viewport:{width:390,height:840}}),errors=[];
 p.on('pageerror',e=>errors.push(String(e)));
 const key='ab'.repeat(32),calls=[];
 const html=cp.execFileSync('node',['small.cjs']);
 await p.route('http://solar.test/**',async route=>{
  const r=route.request(),u=new URL(r.url());
  if(u.pathname==='/')return route.fulfill({body:html,contentType:'text/html'});
  if(u.pathname!=='/roles')return route.fulfill({status:503,body:'offline'});
  if(r.method()==='POST')assert.equal(r.headers()['x-sq6rt'],'1');else assert.equal(r.method(),'GET');
  const b=r.postData()||'list';calls.push(b);
  return route.fulfill({body:b[0]==='D'?'':(b[0]==='A'?3:65)+' '+key+'\n'});
 });
 await p.goto('http://solar.test/#serwis');
 await p.click('#rolesRows button',{timeout:5000});
 assert.equal(await p.inputValue('#rolesKey'),key);
 await p.selectOption('#rolesMode','A');
 p.once('dialog',d=>d.dismiss());await p.click('#rolesSave');
 assert.deepEqual(calls,['list']);
 for(const m of ['A','W','D']){
  await p.selectOption('#rolesMode',m);p.once('dialog',d=>d.accept());
  await Promise.all([p.waitForResponse(r=>r.url().endsWith('/roles')),p.click('#rolesSave')]);
  await p.waitForFunction(()=>!document.getElementById('rolesSave').disabled);
  assert.equal(calls.at(-1),m+key);
  assert.equal(await p.locator('#rolesRows button').count(),m==='D'?0:1);
 }
 assert.deepEqual(errors,[]);console.log('PASS mobile web list, cancel, admin, WiFi only, remove');
 } finally {await browser.close()}
})().catch(err=>{console.error(err);process.exit(1)});
