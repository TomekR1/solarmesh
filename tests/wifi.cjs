const {chromium}=require('playwright'),assert=require('assert');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/chromium'});
 try{
 const p=await b.newPage({viewport:{width:360,height:800}});
 let policy='',sent='',count=0;
 await p.route('http://solar.test/**',r=>{
  const u=new URL(r.request().url()),body=r.request().postData();
  if(u.pathname==='/')return r.fulfill({path:'variants/sq6rt/panel.html',contentType:'text/html'});
  if(u.pathname==='/wifi-list')return r.fulfill({body:body==='start'?'wait':count++?'':'-70|Dom\n-62|Las\n-45|Dom\n'});
  if(u.pathname==='/data')return r.fulfill({body:'WiFi=192.168.4.1 BLE=0 left=680s mode=AP policy=6\n{}\n{}\n869.618,62.5,8,8\n\nRX'});
  if(u.pathname==='/diag')return r.fulfill({body:Array(66).fill(0).join('|')});
  if(u.pathname==='/cmd')policy=body;
  if(u.pathname==='/network')sent=body;
  return r.fulfill({body:'OK'});
 });
 await p.goto('http://solar.test/');
 await p.evaluate(()=>{show(4)});
  await p.waitForSelector('#scan');assert(await p.isChecked('#auto4'));assert.equal(await p.inputValue('#win4'),'15 min');await p.selectOption('#win4',{index:4});await p.click('#save4');await p.waitForFunction(()=>!busy);assert.equal(policy,'window 9');
 await p.click('#scan',{timeout:3000});
 await p.waitForSelector('#wifiRows button',{timeout:4000});
 assert.equal(await p.locator('#wifiRows button').count(),2);
 await p.locator('#wifiRows button').first().click();
 assert.equal(await p.inputValue('#ssid'),'Dom');
 await p.fill('#pass','12345678');await p.click('#cancelNet');await p.waitForTimeout(100);
 assert.equal(await p.inputValue('#pass'),'');assert(!sent);
 await p.click('#scan');await p.waitForTimeout(950);
 assert.match(await p.innerText('#scanMsg'),/Brak/);
 await p.click('#manual');await p.fill('#ssid','Ukryta');await p.fill('#pass','test1234');await p.click('#save');
 await p.waitForTimeout(200);assert.equal(sent,'Ukryta|test1234');assert.equal(await p.inputValue('#pass'),'');
 console.log('PASS WiFi selection, sorting, duplicates, cancel, empty results and manual save');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
