const {chromium}=require('playwright'),fs=require('fs'),assert=require('assert'),crypto=require('crypto');
(async()=>{
 const bin=fs.readFileSync(process.argv[2]||'.pio/build/SQ6RT_C3_E22P/firmware.bin');
 // Pass the S3 application path and --s3 for the R04 build.
 const s3=process.argv.includes('--s3'),model=s3?'ESP32-S3 N16R8':'ESP32-C3 SuperMini';
 const hash=crypto.createHash('sha256').update(bin).digest('hex');
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/chromium',headless:true});
 try {
 const p=await browser.newPage({viewport:{width:390,height:840}}),errors=[];
 p.on('pageerror',e=>errors.push(String(e)));
 let offset=0,stops=[.1,.34,.9],done=false,lost=false,fault=false;
 let boots=0,preboot=0,starts=0,failCheck=false,missedChecks=0;
 const sample=Array(61).fill('0');Object.assign(sample,{0:'600',5:'400',7:'0',13:'1',23:'0.0.0.0',25:'50',26:'3300',27:'2',28:'2',31:'2',36:'12',37:'200',38:'2.40',41:'3.94',42:'150',43:'0.59',46:'5',47:'98',48:'0.49',51:'100',52:'-50',54:'1',55:'RF OK'});
 await p.route('http://solar.test/**',async route=>{
  const req=route.request(),u=new URL(req.url());
  const send=(body,status=200)=>route.fulfill({body:String(body),status,contentType:'text/plain',
   headers:u.pathname==='/data'?{'X-Solar-Target':s3?'9,6553600':'5,1310720'}:{}});
  if(u.pathname==='/')return route.fulfill({body:require('child_process').execFileSync('node',['small.cjs']),contentType:'text/html'});
  if(u.pathname==='/boot'){
   if(!done&&++preboot===1)return route.abort();
   if(!done)return send('6.6-rc25|a|'+hash+'|ready|700|16|');
   if(++boots===1)return route.abort();
   return send('6.6-rc25|b|'+bin.subarray(176,208).toString('hex')+'|'+(boots<3?'pending|54':'ready|65')+'|17|');
  }
  if(u.pathname==='/live')return send(sample.join('|'));
  if(u.pathname==='/data')return send('WiFi=192.168.4.1 BLE=0 left=300s mode=AP '+(fault?'LoRa FAULT INIT\nFAULT':'\n{"recv":6,"sent":2,"recv_errors":0}\n{}\n869.618,62.5,8,8\n\nRX'));
  if(u.pathname==='/diag')return send(sample.join('|')+'\nE|0 / boot 1\n');
  if(u.pathname==='/energy')return send('S|1000|5000|1000\nH|0|1|1000|0|0|0|5|5|5|100|100|100|0.5|0.5|0.5\nD|0|3600000|10|4|2|1\n');
  if(u.pathname==='/ota'||u.pathname==='/ota/start'){
   if(u.pathname==='/ota/start'){
    assert.equal(req.method(),'POST');assert.equal(req.headers()['x-sq6rt'],'1');
    assert.equal(req.postData(),hash);
    assert.equal(+u.searchParams.get('len'),bin.length);
    if(++starts===1)return route.abort();
    if(failCheck){failCheck=false;missedChecks++;return route.abort()}
    return send('725|'+offset);
   }
   assert.equal(u.searchParams.get('sid'),'725');
   assert.equal(req.headers()['x-sq6rt'],'1');
   assert.equal(+u.searchParams.get('pos'),offset);
   if(u.searchParams.has('finish')){assert.equal(offset,bin.length);done=true;fault=false;return send('OK|1300')}
   const part=Buffer.from(req.postData(),'base64');
   assert(part.equals(bin.subarray(offset,offset+1536)));
   if(!lost && offset/bin.length>.2){lost=true;return route.abort()}
   offset+=part.length;
   if(stops.length&&offset/bin.length>=stops[0]){stops.shift();failCheck=true;return route.abort()}
   return send(offset);
  }
  return send('');
 });
 await p.goto('http://solar.test/'); await p.waitForFunction(()=>document.querySelector('#instant').textContent.includes('2,400'),null,{timeout:3500});
 await p.evaluate(()=>show(2));await p.waitForSelector('#week table',{timeout:3000,state:'attached'});
 assert((await p.innerText('#totals')).includes('10.000'));
 assert((await p.inputValue('#sh2'))==='-50');
 assert.equal(await p.getAttribute('#wire1','data-dir'),'1');
 await p.evaluate(()=>{let d=data.slice();d[42]='-200';d[43]='-0.8';live(d)});
 assert.equal(await p.getAttribute('#wire1','data-dir'),'-1');
 await p.evaluate(()=>{let d=data.slice();d[56]='3500';live(d)});
 assert.equal(await p.getAttribute('#wire1','data-dir'),'0');
 assert.equal(await p.innerText('#batW'),'—');
 await p.evaluate(()=>{let d=data.slice();d[13]='0';live(d)});
 assert.equal(await p.getAttribute('#wire0','data-dir'),'0');
 await p.evaluate(()=>live(data));
 await p.fill('#excess','500');await p.fill('#uncert','20');
 assert((await p.innerText('#packetCost')).includes('100.00 ± 4.00'));
 fault=true;await p.evaluate(()=>refresh());assert(await p.isVisible('#rescue'));
 assert((await p.innerText('#alert66')).includes('Awaria radia'));
 assert((await p.evaluate(()=>report66)).includes('Start RF'));
 await p.evaluate(()=>show(4));p.on('dialog',d=>d.accept());
 assert.equal(await p.innerText('#board'),model);
 assert.equal(await p.textContent('#otaBoard'),model);
 assert.equal(await p.textContent('#busPins'),s3?' · SDA 8 · SCL 9':' · SDA 20 · SCL 21');
 assert.equal(bin[12],s3?9:5);
 const foreign=Buffer.from(bin);foreign[12]=s3?5:9;
 await p.setInputFiles('#file',{name:'other.bin',mimeType:'application/octet-stream',buffer:foreign});
 await p.waitForFunction(m=>document.querySelector('#otaText').textContent.includes(m),model);
 assert(await p.isDisabled('#upload'));
 await p.setInputFiles('#file',{name:'bad.bin',mimeType:'application/octet-stream',buffer:Buffer.alloc(500)});
 await p.waitForFunction(m=>document.querySelector('#otaText').textContent.includes(m),model);
 await p.setInputFiles('#file',{name:'app.bin',mimeType:'application/octet-stream',buffer:bin});
 await p.waitForFunction(hash=>document.querySelector('#approval').textContent.includes(hash),hash);
 assert(!(await p.innerText('#approval')).includes('svc ota'));
 await p.click('#upload');
 await p.waitForFunction(()=>document.querySelector('#progress').value>0.1,null,{timeout:55000});
 assert((await p.innerText('#otaStats')).includes('KiB'));
 await p.waitForFunction(()=>document.querySelector('#stage').textContent.startsWith('Restart za'),null,{timeout:55000});
 await p.waitForFunction(()=>document.querySelector('#stage').textContent.includes('Sprawdzanie radia'));
 await p.waitForFunction(()=>document.querySelector('#stage').textContent.includes('Stacja gotowa'));
 await p.waitForEvent('load',{timeout:6000});
 assert.equal(await p.innerText('#stage'),'Stacja gotowa');
 assert(boots>=3);
 await p.evaluate(()=>reconnect({elf:'wrong',old:'a',slot:16,restart:0}));
 assert((await p.innerText('#otaText')).includes('wycofanie'));
 assert(preboot===2&&missedChecks===3&&done&&lost&&!stops.length);assert.deepEqual(errors,[]);
 console.log('PASS: panel, flow and stale samples, reconnect after reboot, rollback detection, calibration, TX model, fault, app header, SHA, OTA '+offset+' B, dropped boot/start, dropped request and lost ACK + lost position check at 10/34/90%');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
