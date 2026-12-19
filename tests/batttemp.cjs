const {chromium}=require('playwright'),assert=require('assert');
// Battery temperature in the panel: d[66] C, d[67] state, d[68] age. Older
// firmware sends 66 fields, the C3 build sends state 1: no row, no alert.
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/chromium'});
 try{
  const p=await b.newPage({viewport:{width:360,height:820}}),errors=[];
  p.on('pageerror',e=>errors.push(String(e)));
  const d=Array(66).fill(0);
  Object.assign(d,{0:7200,11:Date.parse('2026-02-01T08:30Z')/1000,13:1,14:3.95,15:120,25:50,26:3300,27:8,28:60,36:12,37:200,38:2.4,41:3.95,42:120,43:.47,46:5,47:120,48:.6,51:50,52:50,53:1,65:0});
  const cold=[...d,-3.5,0,12];
  await p.route('http://solar.test/**',async route=>{
   const url=new URL(route.request().url());
   if(url.pathname==='/')return route.fulfill({path:'variants/sq6rt/panel.html',contentType:'text/html'});
   const reply={'/data':'WiFi=192.168.4.1 BLE=0 left=680s mode=AP\n{"recv":15,"sent":10,"recv_errors":0}\n{}\n869.618,62.5,8,8\n\nRX',
     '/diag':cold.join('|'),'/energy':'D|1|86000000|18|12|7|9','/live':cold.join('|')};
   return route.fulfill({body:reply[url.pathname]||'',contentType:'text/plain'});
  });
  const val=id=>p.innerText('#'+id);
  await p.goto('http://solar.test/');await p.waitForFunction(()=>document.getElementById('bat').textContent.length>0);
  await p.evaluate(a=>live(a.map(String)),cold);
  assert.match(await val('bat'),/Temperatura\s*-3\.5 °C/);
  assert.match(await val('alert66'),/Ładowanie akumulatora poniżej 0 °C/);
  // Discharging below 0 C is fine.
  await p.evaluate(a=>live(a.map(String)),Object.assign([...cold],{15:-80}));
  assert(!/poniżej 0/.test(await val('alert66')));
  for(const [state,row,alert] of [[2,/brak czujnika/,/Czujnik temperatury aku: brak odpowiedzi/],[3,/błąd odczytu/,/Czujnik temperatury aku: błąd odczytu/],[4,/zasilanie czujnika/,/Czujnik temperatury aku: brak pomiaru/]]){
   await p.evaluate(a=>live(a.map(String)),[...d,0,state,-1]);
   assert.match(await val('bat'),row);assert.match(await val('alert66'),alert);
  }
  for(const a of [d,[...d,0,1,-1],[...d,0,5,-1]]){
   await p.evaluate(a=>live(a.map(String)),a);
   assert(!/Czujnik temperatury/.test(await val('alert66')));
   if(a.length===66||a[67]===1)assert(!/Temperatura/.test(await val('bat')));
  }
  assert.deepEqual(errors,[]);
  console.log('PASS: battery temperature row and alerts, cold charging only while charging, old and C3 firmware without the row');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
