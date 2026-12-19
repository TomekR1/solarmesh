const {chromium}=require('playwright'),assert=require('assert'),fs=require('fs');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/chromium'});
 try{
  const page=await b.newPage({viewport:{width:390,height:844},hasTouch:true}),errors=[];
  page.on('pageerror',e=>errors.push(String(e)));
  const d=Array(66).fill(0);
  Object.assign(d,{0:2400,13:1,25:50,26:3300,27:8,28:60,36:12,37:200,38:2.4,41:4.04,42:350,43:1.41,46:5,47:120,48:.6,51:50,52:50,53:1,65:1200000});
  const peers=['P|DE3AB1F2|Las|20|4|-81|2','P|007FFAF0|Stacja, północ|350|50|-94|-2.25'];
  const records=[];
  for(let i=23;i>=0;i--)records.push(['H',i,i===0?999:i<=3?i:1,4,2,-80-i,i,-108,3530,3.8,500,.3,i<=3?1.5:.5,.45,10,5,351,168,.4,.1,i?3600000:600000]);
  await page.route('http://solar.test/**',async route=>{
   const url=new URL(route.request().url());
   if(url.pathname==='/')return route.fulfill({path:'variants/sq6rt/panel.html',contentType:'text/html'});
   const reply={'/data':'WiFi=192.168.4.1 BLE=0 left=680s mode=AP\n{"recv":150,"sent":100,"direct_rx":50,"flood_rx":100,"direct_tx":40,"flood_tx":60,"recv_errors":10}\n{}\n869.618,62.5,8,8\n\nRX',
   '/diag':[d.join('|'),...records.map(r=>r.join('|')),...peers].join('\n'),
   '/energy':'D|1|86000000|18|12|7|9\nD|0|48000000|13|7|5|3',
   '/live':d.join('|')};
   return route.fulfill({body:reply[url.pathname]||'',contentType:'text/plain'});
  });
  const val=id=>page.innerText('#'+id);
  await page.goto('http://solar.test/');await page.waitForSelector('#diff>div');
  assert.match(await val('probe'),/50,0%/);
  assert.match(await val('circle'),/33,3%/);assert.match(await val('errorShare'),/6,25%/);
  await page.selectOption('#pair','3');
  const diff=()=>page.evaluate(()=>Array.from(document.querySelectorAll('#diff>div'),x=>Array.from(x.children,c=>c.textContent)));
  let table=await diff();
  assert.deepEqual(table[1],['RX','6','3','+3']);
  assert.deepEqual(table[4],['RSSI · dBm','-82,3','-85,0','+2,7']);
  assert.equal(table[5][1],'2,3');
  assert.deepEqual(table[6],['PV · Wh','4,50','1,50','+3,00']);
  await page.click('#span button');await page.focus('#graph');await page.keyboard.press('Home');
  assert.match(await val('probe'),/−5 h/);
  await page.keyboard.press('ArrowRight');assert.match(await val('probe'),/−4 h/);
  await page.click('#legend button');assert.equal(await page.getAttribute('#legend button','aria-pressed'),'false');
  const download=async selector=>{
   const file=page.waitForEvent('download');await page.click(selector);
   return fs.readFileSync(await (await file).path(),'utf8').trim().split(/\r?\n/);
  };
  const csv=await download('#csv');assert.equal(csv.length,7);
  assert.equal(csv[0].split(',').length,20);assert.equal(csv.at(-1).split(',').at(-1),'600000');
  records[22][20]=0;await page.evaluate(()=>refresh());table=await diff();
  assert.equal(table[6][1],'—');assert.equal(table[6][3],'—');assert.equal(table[9][1],'66,7');
  await page.click('#powerTop');await page.selectOption('#peerOrder','4');
  assert.equal(await page.innerText('#peers tr:nth-child(2) td:first-child'),'Stacja, północ');
  await page.fill('#peerQ','pół');assert.equal(await val('peerNum'),'1 / 2');
  const file=await download('#peerExport');assert.equal(file.length,2);assert.match(file[1],/"Stacja, północ"/);
  await page.fill('#peerQ','de3a');assert.match(await val('peers'),/Las/);
  await page.fill('#peerQ','none');assert(await page.isDisabled('#peerExport'));
  await page.evaluate(()=>show(2));await page.waitForSelector('#sunChart button:enabled');
  await page.click('#sunChart button:nth-child(6)');assert.match(await val('dayDetail'),/18,00 Wh/);
  await page.fill('#rated','10');assert.match(await val('equivalent'),/1,30 h/);
  await page.selectOption('#when',{index:2});assert.match(await val('equivalent'),/3,10 h/);
  await page.reload();await page.waitForSelector('#sunChart button:enabled');
  assert.equal(await page.inputValue('#rated'),'10');await page.evaluate(()=>show(0));
  assert.equal(await page.getAttribute('#span button','aria-pressed'),'true');
  assert.equal(await page.inputValue('#pair'),'3');
  d[13]=0;records.length=0;peers.length=0;await page.evaluate(()=>refresh());
  assert.match(await val('quickState'),/Brak/);assert.match(await val('comNote'),/Za mało/);
  assert.equal((await diff())[1][1],'—');
  // Simulate browser controls changing the viewport in the middle of a long tab.
  await page.evaluate(()=>show(2));await page.waitForSelector('#plant');
  await page.evaluate(()=>scrollTo(0,(document.scrollingElement.scrollHeight-innerHeight)/2));
  await page.setViewportSize({width:390,height:680});
  await page.waitForFunction(()=>innerHeight===680&&scrollY>100,null,{timeout:3000});
  const service=await page.locator('#tabs button').nth(4).boundingBox();
  assert(service&&service.y>=0&&service.y<1&&service.height>=44,'service tab pinned at top');
  // Tap by coordinates so Playwright cannot scroll an obscured tab into view.
  await page.touchscreen.tap(service.x+service.width/2,service.y+service.height/2);
  await page.waitForSelector('#update',{timeout:3000});
  for(const w of [320,390,720,780,800,1024,1440]){
   await page.setViewportSize({width:w,height:820});
   for(const i of [0,1,2,3,4]){
    const issue=await page.evaluate(i=>{
     const tabs=document.getElementById('tabs');
     tabs.children[i].click();
     if(tabs.children[i].getAttribute('aria-current')!=='true')return 'tab';
     for(const link of document.querySelectorAll('section:not([hidden]) [data-jump]')){
      link.click();
      const card=document.getElementById(link.dataset.jump).closest('article');
      const top=card.getBoundingClientRect().top,nav=tabs.getBoundingClientRect();
      if(document.activeElement!==card||top<0||top+44>innerHeight||
         (nav.top<top+44&&nav.bottom>top+1))return link.dataset.jump;
     }
     return '';
    },i);
    assert(!issue,'navigation '+issue+' at '+w);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+w+' tab '+i);
   }
  }
  assert.deepEqual(errors,[]);
  console.log('PASS: weighted RSSI/SNR, periods, incomplete data, chart, airtime metrics, CSV, peer filter and order, daily energy, Wp, offline sensor, display preferences, touch navigation after resize, 7 widths');
 }finally{await b.close()}
})().catch(err=>{console.error(err);process.exit(1)});
