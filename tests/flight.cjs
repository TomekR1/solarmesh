const {chromium}=require('playwright'),assert=require('assert'),fs=require('fs');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROMIUM});
 try{
  const p=await b.newPage({acceptDownloads:true});
  const line=i=>'1797450000|'+i+'.000|STAT row '+i+' <b>x</b>\n';
  let cur='';for(let i=0;i<400;i++)cur+=line(i);
  const files={1:'0|1.000|BOOT INT_WDT on_air=1\n',0:cur};
  await p.route('http://solar.test/**',r=>{
   const u=new URL(r.request().url());
   if(u.pathname==='/')return r.fulfill({path:'variants/sq6rt/panel.html',contentType:'text/html'});
   if(u.pathname==='/log'){const f=files[u.searchParams.get('old')],n=+u.searchParams.get('from');return r.fulfill({body:f.slice(n,n+6000)});}
   return r.fulfill({status:503,body:'offline'});
  });
  await p.goto('http://solar.test/');
  const wait=p.waitForEvent('download');
  await p.evaluate(()=>document.getElementById('flight').click());
  const text=fs.readFileSync(await (await wait).path(),'utf8').trim().split('\n');
  assert.equal(text.length,401);assert.match(text[0],/bez czasu.*BOOT INT_WDT/);assert.match(text[400],/STAT row 399 /);
  assert.match(await p.textContent('#flightView'),/^.*STAT row 399 <b>x<\/b>/);assert.equal(await p.locator('#flightView b').count(),0);
  console.log('PASS flight log download in parts, order, time, no markup from the log');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
