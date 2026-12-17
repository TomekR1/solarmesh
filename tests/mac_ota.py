"""Loopback integration test for the packaged launcher. No actual device involved."""
import base64, contextlib, hashlib, io, re, runpy, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit, parse_qs
from pathlib import Path
from unittest.mock import patch
m=runpy.run_path(sys.argv[1])
data=Path('.pio/build/SQ6RT_C3_E22P/firmware.bin').read_bytes()
sha=hashlib.sha256(data).hexdigest()
elf=m['check_image'](data,sha)
assert m['zlib'].decompress(base64.b64decode(m['IMAGE']))==data and sha==m['SHA']
try:m['check_image'](data[:-1],sha);raise AssertionError()
except m['Stop']:pass
class Panel(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def answer(self,body='',code=200):
        self.send_response(code)
        if code==401:self.send_header('WWW-Authenticate',f'Digest realm="SQ6RT", qop="auth", nonce="test{state.done}", opaque="local"')
        self.end_headers()
        self.wfile.write(str(body).encode())
    def do_GET(self):
        a=self.headers.get('Authorization','')
        if not (a.startswith('Digest ') and f'nonce="test{state.done}"' in a and f'uri="{self.path}"' in a):
            return self.answer('',401 if self.path=='/' else 403)
        if self.path=='/':
            assert self.command=='GET'
            return self.answer()
        if state.done:
            state.boots+=1
            return self.answer('6.6-rc21|a0000002|'+elf+'|'+('pending' if state.boots==1 else 'ready')+'|72|17|')
        return self.answer('6.6-rc6H2|a0000001|'+'1'*64+'|ready|72|16|')
    def do_POST(self):
        u=urlsplit(self.path);q=parse_qs(u.query)
        a=self.headers.get('Authorization','')
        assert f'uri="{self.path}"' in a and 'nonce="test0"' in a
        assert self.headers['X-SQ6RT']=='1' and self.headers['Content-Type']=='text/plain'
        body=self.rfile.read(int(self.headers['Content-Length']))
        if u.path=='/ota/start':
            assert q['len']==[str(len(data))] and body.decode()==sha
            state.starts+=1
            if state.starts<=17 or state.starts==19:return
            return self.answer(f'85|{state.pos}')
        assert q['sid']==['85'] and q['pos']==[str(state.pos)]
        if 'finish' in q:
            assert body==b'done' and state.pos==len(data)
            state.done+=1
            return
        assert base64.b64decode(body)==data[state.pos:state.pos+1536]
        if state.pos==6144 and not state.lost:
            state.lost=True
            return
        state.pos+=len(base64.b64decode(body))
        if state.pos in (3072,153600,len(data)):return
        return self.answer(state.pos)
class state:
    pos=1536
    lost=False
    starts=done=boots=0
with HTTPServer(('127.0.0.1',0),Panel) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        roof=m['Roof']('http://127.0.0.1:'+str(server.server_port))
        with patch('time.sleep',lambda s:None),contextlib.redirect_stdout(io.StringIO()):
            m['connectivity'](roof)
            ok=roof.raw('/boot')
            with patch.object(roof,'raw',side_effect=[m['Lost'](),ok,ok,m['Lost'](),ok,ok,ok]) as probe:
                m['connectivity'](roof)
                assert probe.call_count==7 and all(c.args==('/boot',) for c in probe.call_args_list)
            with patch.object(roof,'raw',side_effect=m['Lost']()),patch('time.monotonic',side_effect=range(500)):
                try:m['connectivity'](roof,wait=10);raise AssertionError()
                except m['Stop'] as e:assert 'Brak stabilnego' in str(e)
            with patch.object(roof,'raw',return_value=ok) as probe,patch('time.monotonic',side_effect=range(0,2000,5)):
                try:m['connectivity'](roof,wait=40);raise AssertionError()
                except m['Stop'] as e:assert 'Brak stabilnego' in str(e)
        assert not state.starts
        roof.authorize('local-mock')
        old=roof.boot()
        with patch('time.sleep',lambda s:None),contextlib.redirect_stdout(io.StringIO()):
            assert not m['transfer'](roof,data,sha)
            m['verify'](roof,old,elf)
        assert state.done==1 and state.boots==2 and state.lost and state.pos==len(data)
    finally:
        server.shutdown()
class Broken:
    def __init__(self):self.n=0
    def call(self,path,body):
        self.n+=1
        if self.n==1:return '1|0'
        if self.n==2:raise m['Lost']()
        if self.n==3:return '2|0'
        raise AssertionError('continued after SID change')
with patch('time.sleep',lambda s:None),contextlib.redirect_stdout(io.StringIO()):
    try:m['transfer'](Broken(),data,sha);raise AssertionError()
    except m['Stop'] as e:assert 'Sesja' in str(e)
# A second tab takes the login away, then the station reboots during the upload.
class Shared(BaseHTTPRequestHandler):
    nonce=1;boot=1;pos=0;sid=70;hits=0;loops=False;restarts=0
    def log_message(self,*a):pass
    def reply(self,body='',code=200,head=False):
        self.send_response(code)
        if head:self.send_header('WWW-Authenticate',f'Digest realm="SQ6RT", qop="auth", nonce="n{Shared.nonce}", opaque="x"')
        self.send_header('Content-Length',str(len(str(body))));self.end_headers();self.wfile.write(str(body).encode())
    def ok(self):return f'nonce="n{Shared.nonce}"' in self.headers.get('Authorization','')
    def do_GET(self):
        if not self.ok():
            if self.path=='/':Shared.nonce+=1;return self.reply('',401,True)
            return self.reply('',403)
        self.reply('' if self.path=='/' else f'6.6-rc6H2|{Shared.boot:08x}|'+'1'*64+'|ready|72|16|')
    def do_POST(self):
        body=self.rfile.read(int(self.headers['Content-Length']));S=Shared;S.hits+=1
        if S.hits in (40,41,90):S.nonce+=1
        if S.hits==200 or (S.loops and S.hits%50==0):S.nonce+=1;S.boot+=1;S.pos=0;S.sid=0;S.restarts+=1
        if not self.ok():return self.reply('',403)
        u=urlsplit(self.path);q=parse_qs(u.query)
        if u.path=='/ota/start':
            S.sid=S.sid or 70+S.boot;return self.reply(f'{S.sid}|{S.pos}')
        if not S.sid or q['sid']!=[str(S.sid)]:return self.reply('',409)
        if 'finish' in q:assert S.pos==len(data);return self.reply('OK|4000')
        assert q['pos']==[str(S.pos)] and base64.b64decode(body)==data[S.pos:S.pos+1536]
        S.pos=min(len(data),S.pos+1536);self.reply(S.pos)
for loops in (False,True):
    Shared.hits=Shared.pos=Shared.restarts=0;Shared.sid=70;Shared.loops=loops
    with HTTPServer(('127.0.0.1',0),Shared) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        roof=m['Roof']('http://127.0.0.1:'+str(server.server_port))
        with patch('time.sleep',lambda s:None),contextlib.redirect_stdout(io.StringIO()) as text:
            roof.authorize('local-mock');roof.started=roof.boot().nonce
            try:
                assert m['transfer'](roof,data,sha) and not loops
                assert Shared.restarts==1 and roof.logins>=4
            except m['Stop'] as e:assert loops and '4 razy' in str(e),e
        server.shutdown()
print('PASS upload survives a stolen login and one reboot, repeated reboots are reported')
print('PASS Mac packaged image, HTTP loopback, offline, slow and intermittent preflight, recovery after missed probes, Digest challenge, resume, lost request, lost ACK and status, SID change, lost finish, one finalization, new login, slot and ELF verification')
