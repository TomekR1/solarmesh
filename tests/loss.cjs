const {chromium}=require('playwright'),assert=require('assert'),fs=require('fs');
(async()=>{
 const bin=fs.readFileSync('.pio/build/SQ6RT_C3_E22P/firmware.bin');
 const html=require('child_process').execFileSync('node',['small.cjs']);
 const b=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/chromium'});
 try{
  const p=await b.newPage();
  const errors=[];
  p.on('pageerror',e=>errors.push(String(e)));
  p.on('dialog',d=>d.accept());
  await p.route('http://solar.test/**',r=>r.fulfill({body:html,contentType:'text/html'}));
  await p.addInitScript(()=>{
   const timer=window.setTimeout;
   window.setTimeout=(fn,t,...args)=>timer(fn,t>=10000?30:t===1000?1:t,...args);
   window.calls=[];
   window.fetch=async (url,options)=>{
    if(url.startsWith('/ota')||url==='/boot'){
     window.calls.push(url);
     if(window.fail==='boot'||(window.fail==='start'&&url!=='/boot'))
      return new Promise((ok,no)=>options.signal.addEventListener('abort',()=>no(options.signal.reason)));
     if(url==='/boot')return new Response('6.6-rc6H2|a0000001|'+'1'.repeat(64)+'|ready|700|16|');
     if(window.fail==='conflict')return new Response('Inny obraz OTA w toku.',{status:409});
     if(window.fail==='bad')return new Response('17|');
     if(url.startsWith('/ota/start'))return new Response('77|'+window.size);
     if(url.includes('finish=1'))throw Error('dropped');
    }
    return new Response(url==='/diag'?Array(66).fill(0).join('|'):url==='/data'?'WiFi=192.168.0.111 BLE=0 left=650s mode=STA policy=3\n{}\n{}\n869.618,62.5,8,8\n\nRX':'',{headers:{'X-Solar-Target':'5,1310720'}});
   };
  });
  await p.goto('http://solar.test/');
  await p.evaluate(()=>show(4));
  await p.setInputFiles('#file',{name:'app.bin',mimeType:'application/octet-stream',buffer:bin});
  await p.waitForFunction(()=>!document.querySelector('#upload').disabled);
  for(const kind of ['boot','start','conflict','bad']){
   await p.evaluate(k=>{window.fail=k;window.calls=[]},kind);
   await p.click('#upload');await p.waitForFunction(()=>!document.querySelector('#upload').disabled);
   const msg=await p.innerText('#otaText'),calls=await p.evaluate(()=>window.calls);
   assert(msg.includes('Brak potwierdzenia zapisu.')&&!/aborted|zapisano 0 B/i.test(msg),msg);
   if(kind==='boot'||kind==='start')assert(msg.includes('nie odpowiedziała'),msg);
   assert.equal(calls.length,kind==='boot'?32:kind==='start'?33:2);
   assert(!calls.some(path=>path.startsWith('/ota?')));
  }
  await p.evaluate(n=>{window.fail='finish';window.calls=[];window.size=n},bin.length);
  await p.click('#upload');
  await p.waitForFunction(()=>window.calls.filter(u=>u==='/boot').length>=3);
  assert.equal(await p.evaluate(()=>window.calls.filter(u=>u.includes('finish=1')).length),1);
  assert(await p.isDisabled('#upload'));assert.deepEqual(errors,[]);
  console.log('PASS AbortController on boot/start, bounded retries, Polish error, no writes, 409 and malformed position stop immediately, finish sent once');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
