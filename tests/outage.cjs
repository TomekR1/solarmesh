const {chromium}=require('playwright'),fs=require('fs'),assert=require('assert');
(async()=>{
 const bin=fs.readFileSync('.pio/build/SQ6RT_C3_E22P/firmware.bin'),html=require('child_process').execFileSync('node',['small.cjs']);
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM});
 try{
 const page=await browser.newPage(),errors=[];
 page.on('pageerror',e=>errors.push(String(e)));
 page.on('dialog',d=>d.accept());
 await page.route('http://solar.test/**',r=>r.fulfill({body:html,contentType:'text/html'}));
 await page.addInitScript(({size,elf})=>{
   const timer=window.setTimeout, now=Date.now();
   let t=0,offset=size-size%1536,posts=0,finished=0,missing=0;
   if(offset===size)offset-=1536;
   window.result=()=>({t,offset,posts,finished,missing});
   Date.now=()=>now+t;
   window.setTimeout=(fn,ms,...a)=>ms===1200?timer(fn,1200,...a):ms<10000?timer(()=>{t+=ms;fn(...a)},1):timer(fn,ms,...a);
   window.fetch=async (url,opts)=>{
     const answer=(s)=>new Response(String(s),{headers:{'X-Solar-Target':'5,1310720'}});
     if(url==='/boot'){
       if(t<61000)throw new TypeError('offline');
       if(finished)return answer('6.6-rc23|a0000002|'+elf+'|ready|80|17|');
       return answer('6.6-rc6H2|a0000001|'+'1'.repeat(64)+'|ready|100|16|');
     }
     if(url.startsWith('/ota/start')){
       if(t<126000)throw new TypeError('offline');
       if(posts===6 && missing++<11)throw new TypeError('offline');
       return answer('233|'+offset);
     }
     if(url.startsWith('/ota?')){
       if(url.includes('finish=1')){finished++;throw Error('ACK lost')}
       if(++posts===6)offset+=atob(opts.body).length;
       throw new TypeError('offline');
     }
     return answer(url==='/diag'?Array(66).fill(0).join('|'):url==='/data'?'WiFi=192.168.0.111 BLE=0 left=650s mode=STA policy=3\n{}\n{}\n869.618,62.5,8,8\n\nRX':'');
   };
 },{size:bin.length,elf:bin.subarray(176,208).toString('hex')});
 await page.goto('http://solar.test/');await page.evaluate(()=>show(4));
 await page.setInputFiles('#file',{name:'H5.bin',mimeType:'application/octet-stream',buffer:bin});
 await page.waitForFunction(()=>!document.querySelector('#upload').disabled);
 await page.click('#upload');
 await page.waitForFunction(()=>document.querySelector('#stage').textContent==='Stacja gotowa',null,{polling:5,timeout:9000});
 const r=await page.evaluate(()=>window.result());
 assert.equal(r.posts,6);assert.equal(r.offset,bin.length);assert.equal(r.finished,1);assert.equal(r.missing,12);assert(r.t>=166000);assert.deepEqual(errors,[]);
 console.log('PASS simulated 61s before boot reply, start offline to 126s, 5 lost posts, 6th ACK lost, 11 missed position checks, last block recovered, single finish and verified boot');
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
