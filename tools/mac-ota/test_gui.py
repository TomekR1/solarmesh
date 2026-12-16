from pathlib import Path
import sys
import json
sys.path.insert(0,str(Path('../../outputs/SolarMesh OTA.app/Contents/Resources').resolve()))
import worker as w
import ota_mac as ota
import base64,contextlib,hashlib,threading,io,runpy
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit, parse_qs
from unittest.mock import patch
src=Path('../six/tests/mac_ota.py').read_text()
data=Path(w.__file__).with_name('firmware.bin').read_bytes()
sha=w.image_sha
elf=ota.check_image(data,sha)
exec(src[src.index('class Panel('):src.index('with HTTPServer(')])
with HTTPServer(('127.0.0.1',0),Panel) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        roof=ota.Roof('http://127.0.0.1:'+str(server.server_port))
        out=io.StringIO()
        with patch('time.sleep',lambda s:None),contextlib.redirect_stdout(out),patch.object(w,'receive',side_effect=[dict(action='login',password='mock'),dict(action='install')]):
            w.update(roof,data,elf)
        events=[json.loads(line) for line in out.getvalue().splitlines()]
        assert events[-1]['kind']=='done' and events[-1]['version']=='6.6-rc6H5' and events[2]['kind']=='password'
        assert [x['kind'] for x in events if x['kind'] not in ('progress','log')]==['password','version','confirm','done']
        assert [x['value'] for x in events if x['kind']=='progress'][-1]==len(data)
        assert state.done==1 and state.boots==2 and state.lost and state.pos==len(data)
        print('PASS H2 to H5 GUI transport incl dropped requests, ACKs and finish',len(data))
    finally: server.shutdown()
