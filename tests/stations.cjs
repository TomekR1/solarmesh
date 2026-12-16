const {chromium}=require('playwright'),assert=require('assert'),cp=require('child_process');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM,headless:true});
 try {
 const p=await browser.newPage({viewport:{width:390,height:840}}),errors=[];
 p.on('pageerror',e=>errors.push(String(e)));
 let requests=0;
 const html=cp.execFileSync('node',['small.cjs']);
 await p.route('http://solar.test/**',async route=>{
  const u=new URL(route.request().url());
  if(u.pathname==='/')return route.fulfill({body:html,contentType:'text/html'});
  if(u.pathname!=='/stations')return route.fulfill({status:503,body:'offline'});
  requests++;
  const n=+u.searchParams.get('from');
  return route.fulfill({body:'1000|0|0\n'+Array.from({length:20},(_,i)=>(i+n).toString(16).padStart(64,'0')+'|Solar-'+(i+n)+'|1700000000|'+(i%4)+'|2|0|0\n').join('')});
 });
 await p.goto('http://solar.test/');assert.equal(requests,0);
 await p.evaluate(()=>document.getElementById('load1000').click());
 await p.waitForFunction(()=>document.querySelectorAll('#list1000 tr').length===1001);
 assert.equal(requests,50);
 await p.evaluate(()=>{let q=document.getElementById('q1000');q.value='solar-998';q.oninput()});
 assert.equal(await p.locator('#list1000 tr').count(),2);
 assert.deepEqual(errors,[]);
 console.log('PASS 1000 entries, 50 pages, search, no background archive requests');
 } finally {await browser.close()}
})();
