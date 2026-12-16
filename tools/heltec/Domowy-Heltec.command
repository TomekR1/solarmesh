#!/bin/bash
# Domowy Heltec jako sterownik dachu: USB albo Bluetooth, kontakt, logowanie, Wi-Fi dachu.
# Hasła wpisujesz lokalnie. Nie trafiają do raportu.
set -u
export PYTHONDONTWRITEBYTECODE=1
for P in "$HOME/Heltec-Instalacja/venv/bin/python" "$HOME/.platformio/penv/bin/python" /usr/bin/python3; do
  [ -x "$P" ] && "$P" -c 'import bleak, serial' 2>/dev/null && PY="$P" && break
done
[ -n "${PY:-}" ] || { echo "Brak Pythona z modułem bleak. Nic nie wykonano."; exit 1; }
TMP="$(mktemp -d "${TMPDIR:-/tmp}/mesh.XXXXXX")" || exit 1
trap 'rm -rf "$TMP"' EXIT
echo "Startuję. Python: $PY"
cat > "$TMP/meshtest.py" <<'PYEOF'
import asyncio, datetime, getpass, glob, json, os, re, struct, sys, time, urllib.error, urllib.request
from pathlib import Path
from bleak import BleakClient, BleakScanner
from bleak.exc import BleakError

SERVICE, RX, TX = (f'6e40000{i}-b5a3-f393-e0a9-e50e24dcca9e' for i in (1, 2, 3))
ROOF = bytes.fromhex('65982CA5111B00B010CBDF67A680027348F9BE1B5A2129A46004D81FDAD40C7A')
PROFILE = (869618, 62500, 8)
PROBES = 5
GAP = float(os.environ.get('TEST_GAP', '4'))
report = []

class Stop(Exception):
    pass

def say(text=''):
    print(text, flush=True)
    report.append(str(text))

class Node:
    def __init__(self, client, folder, stamp):
        self.client, self.frames, self.n = client, asyncio.Queue(), 0
        self.log = folder/f'wiadomosci-{stamp}.jsonl'

    def on_frame(self, _, data):
        if data:
            self.frames.put_nowait(bytes(data))

    async def wait(self, codes, timeout):
        end = time.monotonic() + timeout
        while True:
            left = end - time.monotonic()
            if left <= 0:
                raise asyncio.TimeoutError()
            frame = await asyncio.wait_for(self.frames.get(), left)
            if frame[0] in codes:
                return frame

    async def ask(self, payload, *codes, timeout=8):
        await self.client.write_gatt_char(RX, payload, response=True)
        return await self.wait((*codes, 1), timeout)

    # Other people's messages leave the Heltec queue as well. Keep them in a file.
    async def drain(self):
        found = []
        for _ in range(300):
            m = await self.ask(b'\x0a', 10, 7, 8, 16, 17, 27)
            if m[0] in (1, 10):
                break
            if m[0] == 16 and m[4:10] == ROOF[:6]:
                found.append((m[16:].decode('utf-8', 'replace').rstrip('\0'), struct.unpack('b', m[1:2])[0]/4))
            else:
                with open(self.log, 'a') as f:
                    f.write(json.dumps({'czas': datetime.datetime.now().isoformat(), 'ramka': m.hex(),
                                        'tekst': m[16:].decode('utf-8', 'replace') if m[0] == 16 else m[11:].decode('utf-8', 'replace')}, ensure_ascii=False)+'\n')
        return found

    async def command(self, text, timeout=15):
        self.n = self.n % 255 + 1
        tag = f'{self.n:02X}|'
        start = time.monotonic()
        sent = await self.ask(struct.pack('<BBBI', 2, 1, 0, int(time.time()))+ROOF[:6]+(tag+text).encode(), 6)
        if sent[0] == 1:
            return None
        while time.monotonic()-start < timeout:
            try:
                await self.wait((0x83,), min(2, timeout))
            except asyncio.TimeoutError:
                pass
            for reply, snr in await self.drain():
                if reply.startswith(tag):
                    return reply[3:].strip(), time.monotonic()-start, snr, bool(sent[1])
        return None

class Usb:
    """MeshCore companion frames on a serial port, with the same calls as BleakClient."""
    def __init__(self, port):
        self.name = port

    async def __aenter__(self):
        import serial
        self.port = serial.Serial(None, 115200, timeout=0, exclusive=True)
        self.port.port = self.name
        self.port.dtr = self.port.rts = False
        self.port.open()
        self.buf, self.notify = b'', lambda *a: None
        self.task = asyncio.ensure_future(self.pump())
        return self

    async def __aexit__(self, *a):
        self.task.cancel()
        self.port.close()

    async def pump(self):
        while True:
            self.buf += self.port.read(4096)
            while True:
                i = self.buf.find(b'>')
                if i < 0:
                    self.buf = b''
                    break
                self.buf = self.buf[i:]
                if len(self.buf) < 3:
                    break
                n = self.buf[1] | self.buf[2] << 8
                if not 0 < n <= 300:
                    self.buf = self.buf[1:]
                    continue
                if len(self.buf) < 3+n:
                    break
                frame, self.buf = self.buf[3:3+n], self.buf[3+n:]
                self.notify(None, frame)
            await asyncio.sleep(.03)

    async def read_gatt_char(self, _):
        return b''

    async def start_notify(self, _, call):
        self.notify = call

    async def write_gatt_char(self, _, data, response=True):
        self.port.write(b'<'+struct.pack('<H', len(data))+bytes(data))

def yes(text):
    return input(text+' [t/n] ').strip().lower() in ('t', 'tak', 'y')

async def hello(node):
    await pair(node.client)
    await node.client.start_notify(TX, node.on_frame)
    for attempt in range(3):
        try:
            info = await node.ask(bytes((22, 14)), 13, timeout=6)
            me = await node.ask(b'\x01'+bytes(7)+b'Dom', 5, timeout=6)
            return info, me
        except asyncio.TimeoutError:
            if attempt == 2 or isinstance(node.client, Usb):
                raise
            print('  Czekam na odpowiedź Helteca...', flush=True)

# One read waits only 20 s, less than it takes to find and type the PIN.
async def pair(client):
    if isinstance(client, Usb):
        return
    end, shown = time.monotonic()+180, False
    while True:
        try:
            await client.read_gatt_char(TX)
            print('  Bluetooth połączony.', flush=True)
            await asyncio.sleep(1.2)
            return
        except (asyncio.TimeoutError, BleakError) as e:
            if time.monotonic() > end:
                raise Stop('nie wpisano PIN-u albo był zły. Uruchom program ponownie.')
            if not shown:
                print('  Czekam na PIN. Masz 3 minuty. Okienko może być schowane za innymi oknami.', flush=True)
                shown = True
            await asyncio.sleep(1)
            if not client.is_connected:
                print('  Heltec się rozłączył. Łączę ponownie.', flush=True)
                try:
                    await client.connect()
                except (asyncio.TimeoutError, BleakError):
                    await asyncio.sleep(3)

async def control(node, info, me):
    key = me[4:36]
    freq, bw, sf, cr = struct.unpack_from('<IIBB', me, 48)
    say(f'  „{me[58:].decode("utf-8", "replace")}”, klucz {key.hex()[:12]}…')
    say(f'  Radio {freq/1000:.3f} MHz, BW {bw/1000:g}, SF{sf}, CR{cr}, TX {me[2]} dBm')
    if key == ROOF or not yes('  Czy to jest domowy Heltec?'):
        return False
    if abs(freq-PROFILE[0]) > 1 or (bw, sf) != PROFILE[1:]:
        if not yes('  Dach ma 869.618 MHz, BW 62.5, SF8, CR8. Ustawić tak samo w domowym?'):
            raise Stop('przy innych ustawieniach radia urządzenia się nie usłyszą.')
        repeat = info[80] if len(info) > 80 else 0
        r = await node.ask(struct.pack('<BIIBBB', 11, 869618, 62500, 8, 8, repeat), 0)
        if r[0] == 1:
            raise Stop('domowy nie przyjął ustawień radia. Zmień je w aplikacji MeshCore.')
        say('  Ustawiono radio jak na dachu.')
        await asyncio.sleep(1)
    await node.ask(struct.pack('<BI', 6, int(time.time())), 0)

    say('\n[2/5] Dopisuję dachowy SQ6RT Solar')
    if (await node.ask(b'\x1e'+ROOF, 3))[0] == 1:
        frame = b'\x09'+ROOF+bytes((2, 0, 0xff))+bytes(64)+b'SQ6RT Solar'.ljust(32, b'\0')+bytes(4)
        if (await node.ask(frame, 0))[0] == 1:
            raise Stop('lista kontaktów w domowym jest pełna.')
        say('  Dopisano klucz dachowego.')
    else:
        say('  Klucz dachowego już tam jest.')

    say('\n[3/5] Logowanie do dachu przez LoRa')
    async def login(password, tries):
        for attempt in range(tries):
            if (await node.ask(b'\x1a'+ROOF+password.encode()[:15], 6))[0] == 1:
                continue
            try:
                r = await node.wait((0x85, 0x86), 18)
                if r[0] == 0x85:
                    return bool(r[1] & 1)
            except asyncio.TimeoutError:
                print(f'  Brak odpowiedzi, próba {attempt+1} z {tries}', flush=True)
        return None
    say('  Sprawdzam, czy dach zna już ten Heltec.')
    admin = await login('', 2)
    if not admin:
        say('  Jeszcze nie ma praw administratora.')
        for _ in range(3):
            password = getpass.getpass('  Hasło administratora repeatera (nie WWW, nie widać go przy pisaniu): ')
            if not password:
                break
            admin = await login(password, 3)
            if admin:
                break
            say('  Bez odpowiedzi. Dach milczy przy złym haśle i przy braku zasięgu.')
        if not admin:
            raise Stop('nie udało się zalogować. Nic na dachu nie zmieniono.')
        await asyncio.sleep(GAP)
        kept = await login('', 2)
        say('  Dach zapamiętał ten Heltec jako administratora. Następnym razem hasło nie będzie potrzebne.' if kept
            else '  Zalogowano. Dach nie potwierdził logowania bez hasła, więc może o nie pytać ponownie.')
    else:
        say('  Dach zna ten Heltec jako administratora.')

    say('\n[4/5] Stan dachu')
    async def cmd(text, show=True):
        r = await node.command(text) or await node.command(text) or await node.command(text)
        if show:
            say(f'  {text:11} ' + (r[0] if r else 'BRAK ODPOWIEDZI'))
        await asyncio.sleep(GAP/4)
        return r[0] if r else ''
    await cmd('svc rf')
    await cmd('svc report')
    await cmd('svc power')
    await cmd('svc status')
    times, snrs = [], []
    for _ in range(PROBES):
        r = await node.command('clock', 12)
        if r:
            times.append(r[1]); snrs.append(r[2])
        await asyncio.sleep(GAP/2)
    say(f'  Łącze: {len(times)} z {PROBES} odpowiedzi' + (f', średnio {sum(times)/len(times):.1f} s, SNR najgorzej {min(snrs):g} dB' if times else ''))

    say('\n[5/5] Wi-Fi dachu')
    print('  1 = dach włącza własną sieć SQ6RT-Solar. Działa wszędzie, gdzie jest w zasięgu.\n'
          '  2 = dach łączy się z siecią, którą ma zapisaną.')
    if input('  Wybierz 1 lub 2: ').strip() == '2':
        await cmd('svc wifi')
        for _ in range(9):
            await asyncio.sleep(GAP*2)
            s = await cmd('svc status', False)
            hit = re.search(r'WiFi=([\d.]+).*mode=STA.*WWW=ready', s)
            if hit and hit.group(1) != '0.0.0.0':
                say('  ' + s)
                url = f'http://{hit.group(1)}/'
                try:
                    code = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=10).status
                except urllib.error.HTTPError as e:
                    code = e.code
                except Exception as e:
                    code = type(e).__name__
                say(f'  Panel {url} ' + ('odpowiada z tego Maca. Możesz uruchomić aktualizację.' if code in (200, 401)
                    else 'nie odpowiada z tego Maca. Mac jest pewnie w innej sieci. Uruchom program ponownie i wybierz 1.'))
                return True
        say('  Dach nie dostał adresu w zapisanej sieci. Uruchom program ponownie i wybierz 1.')
        return True
    # The reply holds the access point password: screen only, never the report.
    reply = await cmd('svc setup', False)
    hit = re.match(r'SQ6RT-Solar (\S+) / http://([\d.]+) / admin (\S+)', reply)
    if not hit:
        say('  Dach nie potwierdził włączenia własnej sieci. Spróbuj ponownie.')
        return True
    say('  Dach włącza własną sieć SQ6RT-Solar.')
    print(f'\n  Sieć Wi-Fi:   SQ6RT-Solar\n  Hasło sieci:  {hit.group(1)}\n  Panel:        http://{hit.group(2)}/  login admin, hasło '
          + ('to, które sam ustawiłeś' if hit.group(3) == '[custom]' else hit.group(3))
          + '\n\n  Zapisz te dane. W sieci SQ6RT-Solar Mac nie ma internetu, więc czat wtedy nie działa.')
    return True

async def main(folder, stamp):
    say('\n[1/5] Szukam domowego Helteca')
    for port in sorted(glob.glob('/dev/cu.usbserial*')+glob.glob('/dev/cu.SLAB*')):
        try:
            async with Usb(port) as client:
                node = Node(client, folder, stamp)
                await asyncio.sleep(2)
                info, me = await hello(node)
                say('  Znaleziony przez USB: '+port)
                if await control(node, info, me):
                    return
        except asyncio.TimeoutError:
            say(f'  {port}: nie odpowiada przez USB. Próbuję Bluetooth.')
        except OSError as e:
            say(f'  {port}: {e}')
    say('  Bluetooth. Rozłącz domowy w telefonie, bo przyjmuje tylko jedno połączenie.')
    seen = await BleakScanner.discover(timeout=12, return_adv=True)
    rows = []
    for d, a in seen.values():
        name = a.local_name or d.name or ''
        if name.startswith('MeshCore-') or SERVICE in (a.service_uuids or []):
            rows.append((a.rssi if hasattr(a, 'rssi') else 0, d, name))
    rows.sort(key=lambda r: -r[0])
    if not rows:
        raise Stop('nie widać żadnego urządzenia MeshCore. Zamknij aplikację w telefonie. Domowy musi mieć firmware Companion.')
    for i, (rssi, _, name) in enumerate(rows, 1):
        print(f'  {i}. {name or "(bez nazwy)"}   {rssi} dBm')
    pick = input('  Numer domowego Helteca: ').strip()
    if not pick.isdigit() or not 1 <= int(pick) <= len(rows):
        raise Stop('nie wybrano urządzenia.')
    say('  Łączę z '+rows[int(pick)-1][2])
    print('  Jeśli Mac zapyta o kod, wpisz PIN z ekranu Helteca.')
    async with BleakClient(rows[int(pick)-1][1], timeout=25) as client:
        node = Node(client, folder, stamp)
        info, me = await hello(node)
        if not await control(node, info, me):
            raise Stop('to nie to urządzenie. Uruchom program ponownie.')

if __name__ == '__main__':
    os.umask(0o077)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    folder = Path.home()/'Documents'/'SQ6RT-Heltec-backups'
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    rc = 1
    try:
        say('Domowy Heltec i dach. ' + stamp)
        asyncio.run(main(folder, stamp))
        rc = 0
    except Stop as e:
        say('STOP: ' + str(e))
    except (KeyboardInterrupt, EOFError):
        say('Przerwano.')
    except asyncio.TimeoutError:
        say('STOP: Heltec przestał odpowiadać. Uruchom program ponownie.')
    except Exception as e:
        say(f'STOP: {type(e).__name__}: {e}')
    out = folder/f'dom-{stamp}.txt'
    out.write_text('\n'.join(report)+'\n')
    print(f'\nRaport: {out}')
    sys.exit(rc)
PYEOF
"$PY" "$TMP/meshtest.py"
RC=$?
echo "Koniec, kod $RC."
exit $RC
