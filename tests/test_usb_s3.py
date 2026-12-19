"""USB installer for the R04 board (ESP32-S3). Usage: python3 tests/test_usb_s3.py firmware-merged.bin"""
import hashlib, pathlib, struct, sys, tempfile, types, unittest
from unittest.mock import patch
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import flash_usb_s3 as s3
IMAGE = pathlib.Path(sys.argv.pop(1) if len(sys.argv) > 1 else '.pio/build/SQ6RT_S3_E22P/firmware-merged.bin').read_bytes()
ENTRIES, APP, FULL = s3.merged(IMAGE)
PORT = '/dev/cu.usbmodem-test'

def ota(seq, state):
    b = struct.pack('<I', seq)
    import binascii
    return b+bytes(20)+struct.pack('<II', state, binascii.crc32(b, 0xffffffff) & 0xffffffff)

def installed(slot=0):
    d = bytearray(b'\xff'*s3.SIZE)
    d[:len(FULL)] = FULL
    d[0xe000:0x10000] = b'\xff'*0x2000
    if slot:
        d[0xe000:0xe020] = ota(2, 2)
        d[0x650000:0x650000+len(APP)] = APP
    return d

class Image(unittest.TestCase):
    def test_merged(self):
        self.assertEqual(FULL[0x10000:], APP)
        self.assertEqual(s3.merged(IMAGE+b'\xff'*4096)[2], FULL)
        for pos in [0, 12, 0x8010, 0x10000, 0x10000+12, 0x10000+456, len(IMAGE)-1]:
            x = bytearray(IMAGE); x[pos] ^= 1
            self.assertRaises(SystemExit, s3.merged, x)
        self.assertRaises(SystemExit, s3.merged, IMAGE+b'\0')
        self.assertRaises(SystemExit, s3.application, bytearray(APP[:12])+b'\x05'+APP[13:])

    def test_plan(self):
        self.assertIsNone(s3.plan(b'\xff'*s3.SIZE, ENTRIES))
        self.assertIsNone(s3.plan(bytes(range(256))*(s3.SIZE//256), ENTRIES))
        self.assertEqual(s3.plan(installed(), ENTRIES), (0x10000, 'app0'))
        self.assertEqual(s3.plan(installed(1), ENTRIES), (0x650000, 'app1'))
        self.assertIsNone(s3.plan(installed(), ENTRIES, full=True))
        d = installed(); d[0x10000+100] ^= 1
        self.assertRaises(SystemExit, s3.plan, d, ENTRIES)       # never a silent full write over SolarMesh
        d = installed(); d[0x8000:0x9000] = b'\xff'*0x1000
        self.assertRaises(SystemExit, s3.plan, d, ENTRIES)
        self.assertRaises(SystemExit, s3.plan, installed()[:-1], ENTRIES)

class Installer(unittest.TestCase):
    def run_main(self, dump, argv=(), flash='16MB', code=0, ports=(PORT,), answers=('TAK', 'n')):
        calls, written = [], []
        def fake(cmd, check=False, capture_output=False, text=False):
            op = cmd[cmd.index('--after')+2:]
            self.assertEqual(cmd[cmd.index('--chip')+1], 'esp32s3')
            calls.append(op[0])
            if op[0] == 'flash_id':
                return types.SimpleNamespace(returncode=code, stderr='',
                    stdout='Chip is ESP32-S3 (QFN56) (revision v0.2)\nFeatures: WiFi, BLE, Embedded PSRAM 8MB (AP_3v3)\nDetected flash size: '+flash+'\n')
            if op[0] == 'read_flash':
                self.assertEqual(op[1:3], ['0x0', '0x1000000'])
                pathlib.Path(op[3]).write_bytes(dump)
            elif op[0] in ('write_flash', 'verify_flash'):
                written.append((op[0], int(op[1], 16), pathlib.Path(op[2]).read_bytes()))
                self.assertTrue(list(root.glob('Documents/SQ6RT-USB-backups/S3-flash-*.sha256')))
            return types.SimpleNamespace(returncode=0)
        with tempfile.TemporaryDirectory() as home:
            root = pathlib.Path(home)
            build = root/'firmware'; build.mkdir()
            (build/s3.NAME).write_bytes(IMAGE)
            (build/(s3.NAME+'.sha256')).write_text(hashlib.sha256(IMAGE).hexdigest()+'\n')
            glob = lambda pattern: [p for p in ports if p.startswith(pattern[:-1])]
            with patch.object(s3, 'BUILD', build), patch('pathlib.Path.home', return_value=root), \
                 patch('glob.glob', side_effect=glob), patch('subprocess.run', side_effect=fake), \
                 patch('builtins.input', side_effect=list(answers)), patch.object(s3.base, 'monitor'), \
                 patch('time.sleep'), patch.object(sys, 'argv', ['test', *argv]):
                try:
                    s3.main()
                    result = None
                except SystemExit as e:
                    result = e
            backups = sorted(root.glob('Documents/SQ6RT-USB-backups/S3-flash-*.bin'))
            if backups:
                self.assertEqual(backups[0].read_bytes(), dump)
                self.assertEqual(backups[0].stat().st_mode & 0o077, 0)
                self.assertEqual(backups[0].with_suffix('.sha256').read_text().strip(), hashlib.sha256(dump).hexdigest())
            return calls, written, result, backups

    def test_new_board(self):
        calls, written, result, _ = self.run_main(b'\xff'*s3.SIZE)
        self.assertIsNone(result)
        self.assertEqual(calls, ['flash_id', 'read_flash', 'write_flash', 'verify_flash'])
        self.assertEqual(written, [('write_flash', 0, FULL), ('verify_flash', 0, FULL)])

    def test_update_keeps_settings(self):
        calls, written, result, _ = self.run_main(bytes(installed(1)), answers=('TAK',))
        self.assertIsNone(result)
        self.assertEqual(written, [('write_flash', 0x650000, APP), ('verify_flash', 0x650000, APP)])
        calls, written, result, _ = self.run_main(bytes(installed()), argv=('--pelny',))
        self.assertEqual(written[0][:2], ('write_flash', 0))

    def test_refusals(self):
        for kw in [dict(flash='8MB'), dict(code=2)]:
            calls, written, result, backups = self.run_main(b'\xff'*s3.SIZE, **kw)
            self.assertIsInstance(result, SystemExit)
            self.assertEqual((calls, backups), (['flash_id'], []))
        for ports in [(), (PORT, '/dev/cu.usbserial-0001')]:
            calls, _, result, _ = self.run_main(b'\xff'*s3.SIZE, ports=ports)
            self.assertIsInstance(result, SystemExit)
            self.assertEqual(calls, [])
        calls, written, result, _ = self.run_main(b'\xff'*s3.SIZE, argv=('--port', PORT), ports=(PORT, '/dev/cu.usbserial-0001'))
        self.assertIsNone(result)
        calls, written, result, backups = self.run_main(b'\xff'*s3.SIZE, answers=('nie',))
        self.assertIsInstance(result, SystemExit)
        self.assertEqual((calls, len(backups)), (['flash_id', 'read_flash'], 1))
        calls, _, result, _ = self.run_main(b'\xff'*s3.SIZE, argv=('--check',))
        self.assertEqual((calls, result), ([], None))

    def test_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = pathlib.Path(tmp)/'S3-flash-old.bin'
            data = bytes(installed())
            old.write_bytes(data); old.with_suffix('.sha256').write_text(hashlib.sha256(data).hexdigest()+'\n')
            calls, written, result, _ = self.run_main(b'\xff'*s3.SIZE, argv=('--przywroc', str(old)), answers=('TAK',))
            self.assertIsNone(result)
            self.assertEqual(written, [('write_flash', 0, data), ('verify_flash', 0, data)])
            old.with_suffix('.sha256').write_text('0'*64+'\n')
            calls, written, result, _ = self.run_main(b'\xff'*s3.SIZE, argv=('--przywroc', str(old)), answers=('TAK',))
            self.assertIsInstance(result, SystemExit)
            self.assertEqual(written, [])

if __name__ == '__main__':
    unittest.main()
