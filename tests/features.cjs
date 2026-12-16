const {chromium}=require('playwright'),assert=require('assert'),fs=require('fs');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/chromium'});
 try{
  const p=await b.newPage({viewport:{width:320,height:820}}),errors=[];
  p.on('pageerror',e=>errors.push(String(e)));
  const d=Array(66).fill(0);
  Object.assign(d,{0:7200,11:Date.parse('2026-02-01T10:30Z')/1000,13:1,25:50,26:3300,27:8,28:60,36:12,37:200,38:2.4,41:4.04,42:350,43:1.41,46:5,47:120,48:.6,51:50,52:50,53:1,65:0});
  const peers=['P|DE3AB1F2|Las|20|4|-81|2|51000000|17000000','P|007FFAF0|Most|350|50|-94|-2.25','P|A1234567|Inny|80|3|-96|1|91000000|17000000'];
  const records=[];
  for(let i=23;i>=0;i--)records.push(['H',i,1,4,2,-80-i,i,-108,3530,3.8,500,-.5,i===1||i===2?0:1,.45,10,5,351,168,0,i===1?.5:4,i===2?10000:3600000]);
  const diag=[d.join('|'),...records.map(r=>r.join('|')),...peers].join('\n');
  await p.route('http://solar.test/**',async route=>{
   const url=new URL(route.request().url());
   if(url.pathname==='/')return route.fulfill({path:'variants/sq6rt/panel.html',contentType:'text/html'});
   const reply={'/data':'WiFi=192.168.4.1 BLE=0 left=680s mode=AP\n{"recv":150,"sent":100,"direct_rx":50,"flood_rx":100,"direct_tx":40,"flood_tx":60,"recv_errors":10}\n{}\n869.618,62.5,8,8\n\nRX',
     '/diag':diag,'/energy':'D|1|86000000|18|12|7|9','/live':d.join('|')};
   return route.fulfill({body:reply[url.pathname]||'',contentType:'text/plain'});
  });
  const val=id=>p.innerText('#'+id);
  await p.goto('http://solar.test/');await p.waitForSelector('#diff>div');
  assert.match(await val('alert66'),/produkcja PV/);
  await p.evaluate(()=>{staleAt=lastValid=Date.now()-35000;document.dispatchEvent(new Event('visibilitychange'))});
  await p.waitForFunction(()=>!reading);
  assert(!/Utracono/.test(await val('log66')));
  await p.evaluate(()=>{busy=true;show(4)});
  const [report]=await Promise.all([p.waitForEvent('download'),p.click('#report66')]);
  const txt=fs.readFileSync(await report.path(),'utf8');
  assert.match(txt,/RX \/ TX \/ FWD/);assert.match(txt,/Akumulator/);
  assert(!/192\.168|DE3AB1F2|51000000|Most|Las/.test(txt));
  await p.evaluate(()=>{const x=data.slice();x[11]=0;live(x)});
  assert(!await p.isVisible('#alert66'));
  await p.evaluate(()=>{const x=data.slice();x[21]=1;live(x)});
  assert.match(await val('alert66'),/Niskie/);
  await p.evaluate(()=>stale());assert.match(await val('alert66'),/Utracono/);
  await p.evaluate(()=>{live(data);show(1)});
  assert.equal(await val('count66'),'1 z 3');
  await p.click('#geo66 summary');await p.fill('#lat66','50');await p.fill('#lon66','17');
  assert.match(await val('spot66'),/111,19 km/);assert.match(await val('spot66'),/0°/);
  const [f]=await Promise.all([p.waitForEvent('download'),p.click('#peerExport')]);
  const csv=fs.readFileSync(await f.path(),'utf8');assert(!csv.includes('51000000'));
  await p.fill('#peerQ','Most');assert(!await p.isVisible('#field66'));
  await p.evaluate(()=>show(2));assert.equal(await val('hours66'),'—');
  await p.fill('#wh66','12');assert.equal(await val('hours66'),'24,0 h');
  await p.evaluate(()=>{data[53]='0';estimate66()});assert.equal(await val('hours66'),'—');
  await p.selectOption('#source66',{index:1});await p.fill('#watts66','2');assert.equal(await val('hours66'),'6,0 h');
  await p.fill('#wh66','-1');assert.equal(await val('hours66'),'—');
  const load=async days=>p.setInputFiles('#history66',{name:'historia.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({version:1,end:'2026-02-01',days}))});
  const day=['2026-01-12',3600000,4,.5,.5,.2];
  await load([day,['2025-12-19',7200000,7,1,1,.4]]);
  await p.waitForSelector('#bars66');assert.match(await val('totals66'),/1 \/ 30/);
  await p.selectOption('#range66','365');assert.match(await val('totals66'),/2 \/ 365/);assert.match(await val('totals66'),/11,0/);
  await p.focus('#bars66');await p.keyboard.press('ArrowLeft');assert.match(await val('read66'),/2025-12/);
  for(const width of [320,390,720,780,800,1024,1440]){
   await p.setViewportSize({width,height:820});
   for(const i of [0,1,2,3,4]){
    await p.evaluate(i=>{el('peerQ').value='';show(i)},i);
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0,'width '+width+' tab '+i);
   }
  }
  await p.evaluate(()=>show(2));await load([day,day]);
  await p.waitForSelector('#chart66',{state:'hidden',timeout:3000});assert.match(await val('result66'),/Nieprawidłowe/);
  assert.deepEqual(errors,[]);
  console.log('PASS: diagnostic download, tab resume, offline map, privacy of CSV, distance, alarms, runtime, shunt state, 30 and 365 days, import and responsive layouts');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
