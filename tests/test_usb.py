import os,sys,pathlib,unittest,struct,binascii,hashlib,tempfile
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import flash_usb as usb
pt=(usb.BUILD/'partitions.bin').read_bytes()
app=(usb.BUILD/'SolarMesh-6.6-rc13-app.bin').read_bytes()
def ota(seq,state):
    b=struct.pack('<I',seq)
    return b+bytes(20)+struct.pack('<II',state,binascii.crc32(b,0xffffffff)&0xffffffff)
def dump():
    data=bytearray(b'\xff'*usb.SIZE)
    data[0x8000:0x8000+len(pt)]=pt
    data[0xe000:0xe020]=ota(1,2)
    data[0xf000:0xf020]=ota(2,2)
    data[0x150000:0x150000+len(app)]=app
    return data
class Checks(unittest.TestCase):
    def test_application(self):
        self.assertEqual(usb.application(app+bytes(128)),app)
        for pos in [0,1,12,23,32,456,65536,len(app)-1]:
            x=bytearray(app);x[pos]^=1
            self.assertRaises(SystemExit,usb.application,x)
        self.assertRaises(SystemExit,usb.application,app[:-1])
    def test_metadata(self):
        d=dump()
        self.assertEqual(usb.layout(d,pt)[0],0x150000)
        d[0xf000:0xf020]=ota(2,4)
        self.assertEqual(usb.layout(d,pt)[0],0x10000)
        for state in [0,1,5]:
            d[0xf000:0xf020]=ota(2,state)
            self.assertRaises(SystemExit,usb.layout,d,pt)
        d[0xf000:0xf020]=ota(2,2)
        d[0xf01f]^=8
        self.assertRaises(SystemExit,usb.layout,d,pt)
        d[0xe000:0x10000]=b'\xff'*8192
        self.assertEqual(usb.layout(d,pt)[0],0x10000)
        d[0x8010]^=1
        self.assertRaises(SystemExit,usb.layout,d,pt)
        self.assertRaises(SystemExit,usb.layout,d[:-1],pt)
    def test_installer(self):
        d=dump()
        calls=[]
        def fake(cmd,check):
            op=cmd[cmd.index('--after')+2:]
            calls.append(op[0])
            if op[0]=='read_flash':
                pathlib.Path(op[3]).write_bytes(d)
            else:
                self.assertEqual(op[1],'0x150000')
                self.assertEqual(pathlib.Path(op[2]).read_bytes(),app)
                self.assertTrue(list((root/'Documents'/'SQ6RT-USB-backups').glob('*.sha256')))
        with tempfile.TemporaryDirectory() as home, patch('pathlib.Path.home',return_value=pathlib.Path(home)),patch('glob.glob',return_value=['/dev/cu.usbmodem-test']),patch('subprocess.run',side_effect=fake),patch('builtins.input',return_value='TAK'),patch.object(usb,'monitor'):
            root=pathlib.Path(home)
            with patch.object(sys,'argv',['test']):
                usb.main()
            self.assertEqual(calls,['read_flash','write_flash','verify_flash'])
            backup=next(root.rglob('flash-*.bin'))
            self.assertEqual(backup.read_bytes(),d)
            self.assertEqual(backup.stat().st_mode&0o077,0)
            self.assertEqual(backup.with_suffix('.sha256').read_text().strip(),hashlib.sha256(d).hexdigest())
            calls.clear()
            d[0x150000]=0
            with patch.object(sys,'argv',['test','--restore',str(backup)]):
                usb.main()
            self.assertEqual(calls,['read_flash','write_flash','verify_flash'])
            calls.clear()
            with patch.object(sys,'argv',['test']):
                self.assertRaises(SystemExit,usb.main)
            self.assertEqual(calls,['read_flash'])
    def test_ports(self):
        for ports in [[],['a','b']]:
            with patch('glob.glob',return_value=ports),patch.object(sys,'argv',['test']),patch('subprocess.run') as run:
                self.assertRaises(SystemExit,usb.main)
                run.assert_not_called()
if __name__=='__main__':unittest.main()
