const {chromium}=require('playwright'),assert=require('assert');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/chromium'});
 try{
  for(const status of [401,403]){
   const p=await b.newPage({viewport:{width:360,height:720}});
   let logged=false,polls=0,posts=0;
   const errors=[];
   p.on('pageerror',e=>errors.push(String(e)));
   await p.route('http://solar.test/**',r=>{
    const url=new URL(r.request().url());
    if(url.pathname==='/')return r.fulfill({body:require('child_process').execFileSync('node',['small.cjs']),contentType:'text/html'});
    if(r.request().method()==='POST')posts++;
    if(!logged){polls++;return r.fulfill({status,body:'Login'})}
    const mock={'/boot':'6.6-rc24|b|'+'a'.repeat(64)+'|ready|69|17|','/data':'WiFi=192.168.0.111 BLE=0 left=650s mode=STA policy=3\n{}\n{}\n869.618,62.5,8,8\n\nRX','/diag':Array(66).fill(0).join('|')};
    return r.fulfill({body:mock[url.pathname]||''});
   });
   await p.goto('http://solar.test/');
   await p.waitForSelector('#login6[open]',{timeout:3000});
   await p.evaluate(()=>{for(let i=0;i<20;i++)scheduled();document.dispatchEvent(new Event('visibilitychange'))});
   await p.waitForTimeout(1000);assert.equal(polls,status===403?2:1);
   logged=true;await p.click('#login6 button');await p.waitForFunction(()=>typeof data!=='undefined'&&data.length===66);
   logged=false;polls=0;
   await p.evaluate(()=>reconnect({old:'a',elf:'a'.repeat(64),slot:16,at:Date.now(),restart:0}));
   await p.waitForSelector('#login6[open]',{timeout:3000});
   await p.waitForTimeout(4200);assert.equal(polls,status===403?2:1);
   logged=true;await p.click('#login6 button');
   await p.waitForFunction(()=>document.querySelector('#stage')?.textContent==='Stacja gotowa');
   await p.waitForTimeout(1600);
   assert.equal(await p.innerText('#stage'),'Stacja gotowa');
   assert.equal(posts,0);assert.deepEqual(errors,[]);
   await p.close();
  }
  console.log('PASS: 401/403 pause polling, single login prompt, OTA result recovered without retransmission');
 }finally{await b.close()}
})().catch(err=>{console.error(err);process.exit(1)});
