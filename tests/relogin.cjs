// Real Chrome against the login rules of SolarServer::challenge().
const http=require('http'),crypto=require('crypto'),assert=require('assert'),{chromium}=require('playwright');
const md5=s=>crypto.createHash('md5').update(s).digest('hex');
let nonce='a1',prompts=0,posts=0;
const srv=http.createServer((q,r)=>{
 const a=q.headers.authorization||'',v=k=>(a.match(new RegExp('\\b'+k+'="?([^",]+)'))||[])[1];
 const good=v('nonce')===nonce&&v('response')===md5([md5('admin:SQ6RT:pw'),nonce,v('nc'),v('cnonce'),'auth',md5(q.method+':'+v('uri'))].join(':'));
 const stale=a.startsWith('Digest')&&v('nonce')!==nonce;
 q.resume();
 if(q.url==='/favicon.ico'){r.statusCode=204;return r.end()}
 if(good){if(q.method==='POST')posts++;return r.end(q.url==='/'?'<title>ok</title>':'fine')}
 if(q.url==='/'||stale){if(!stale)prompts++;r.writeHead(401,{'WWW-Authenticate':`Digest realm="SQ6RT", qop="auth", nonce="${nonce}", opaque="o"${stale?', stale=true':''}`});return r.end()}
 r.statusCode=403;r.end();
});
srv.listen(0,'127.0.0.1',async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/google-chrome'});
 try{
  const p=await b.newPage();await p.goto(`http://admin:pw@127.0.0.1:${srv.address().port}/`);
  await p.goto(`http://127.0.0.1:${srv.address().port}/`);
  const post=()=>p.evaluate(()=>fetch('/ota',{method:'POST',headers:{'X-SQ6RT':'1'},body:'block'}).then(r=>r.status));
  assert.equal(await post(),200);
  for(const n of ['b2','c3']){nonce=n;assert.equal(await post(),200,'silent login after '+n)}
  assert.equal(posts,3);assert.equal(prompts,1);
  console.log('PASS Chrome repeats a refused upload block silently after a reboot changed the login challenge');
 }catch(e){console.error(e);process.exitCode=1}finally{await b.close();srv.close()}
});
