// A browser that never sends its login unasked (as phones may) and a station
// that restarts: the panel must keep working without the login window.
const http=require('http'),crypto=require('crypto'),assert=require('assert'),{chromium}=require('playwright');
const md5=s=>crypto.createHash('md5').update(s).digest('hex'),nonce='a1';
const page=require('child_process').execFileSync('node',['small.cjs']);
let unasked=0,asked=0,never=false;
const srv=http.createServer((q,r)=>{
 const a=q.headers.authorization||'',v=k=>(a.match(new RegExp('\\b'+k+'="?([^",]+)'))||[])[1];
 const path=q.url.split('?')[0],ask=path==='/'||q.headers['x-login']==='1';
 let good=v('nonce')===nonce&&v('response')===md5([md5('admin:SQ6RT:pw'),nonce,v('nc'),v('cnonce'),'auth',md5(q.method+':'+v('uri'))].join(':'));
 q.resume();
 if(path==='/favicon.ico'){r.statusCode=204;return r.end()}
 if(good&&!ask){unasked++;good=false}          // the phone would not have sent it
 if(good){
  if(path==='/')return r.end(page);
  asked++;
  return r.end({'/boot':'6.6-rc22|b|'+'a'.repeat(64)+'|ready|69|17|','/data':'WiFi=192.168.0.111 BLE=0 left=650s mode=STA policy=3\n{}\n{}\n869.618,62.5,8,8\n\nRX','/diag':Array(66).fill(0).join('|')}[path]||'');
 }
 if(ask){r.writeHead(401,{'WWW-Authenticate':`Digest realm="SQ6RT", qop="auth", nonce="${nonce}", opaque="o"`});return r.end()}
 r.statusCode=403;r.end();
});
srv.listen(0,'127.0.0.1',async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/google-chrome'});
 try{
  const p=await b.newPage(),host=`127.0.0.1:${srv.address().port}`;
  await p.goto(`http://admin:pw@${host}/`);await p.goto(`http://${host}/`);
  await p.waitForFunction(()=>typeof data!=='undefined'&&data.length===66,null,{timeout:15000});
  assert.equal(await p.locator('#login6[open]').count(),0);
  assert(asked>=2);
  console.log('PASS a browser that sends the login only when asked stays in the panel');
 }catch(e){console.error(e);process.exitCode=1}finally{await b.close();srv.close()}
});
