#!/bin/bash
# Test łączności: Mac -> Bluetooth -> Heltec V3 Companion -> LoRa -> dachowy SQ6RT Solar i z powrotem.
# Nie zmienia ustawień dachu. Hasło wpisujesz lokalnie, nie trafia do raportu.
set -u
export PYTHONDONTWRITEBYTECODE=1
for P in "$HOME/Heltec-Instalacja/venv/bin/python" "$HOME/.platformio/penv/bin/python" /usr/bin/python3; do
  [ -x "$P" ] && "$P" -c 'import bleak' 2>/dev/null && PY="$P" && break
done
[ -n "${PY:-}" ] || { echo "Brak Pythona z modułem bleak. Nic nie wykonano."; exit 1; }
TMP="$(mktemp -d "${TMPDIR:-/tmp}/mesh.XXXXXX")" || exit 1
trap 'rm -rf "$TMP"' EXIT
echo "Startuję. Python: $PY"
cat > "$TMP/meshtest.py" <<'PYEOF'
import asyncio, datetime, getpass, json, os, re, struct, sys, time, urllib.error, urllib.request
from pathlib import Path
from bleak import BleakClient, BleakScanner

SERVICE, RX, TX = (f'6e40000{i}-b5a3-f393-e0a9-e50e24dcca9e' for i in (1, 2, 3))
HELTEC = bytes.fromhex('AEBC6240A859E8BB92F61B504219A915F0A1DDC83D8F8AEEC8A55EE6A4B91B57')
ROOF = bytes.fromhex('65982CA5111B00B010CBDF67A680027348F9BE1B5A2129A46004D81FDAD40C7A')
PROFILE = (869618, 62500, 8)
PROBES = 10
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

async def find():
    say('\n[1/6] Szukam Helteca przez Bluetooth. Rozłącz go najpierw w telefonie.')
    seen = await BleakScanner.discover(timeout=12, return_adv=True)
    rows = [(d, a.local_name or d.name or '') for d, a in seen.values()]
    rows = [(d, n) for d, n in rows if n.startswith('MeshCore-') or SERVICE in (seen[d.address][1].service_uuids or [])]
    rows.sort(key=lambda r: 'dach' not in r[1].lower())
    say('  Widoczne: ' + (', '.join(n or '(bez nazwy)' for _, n in rows) or 'brak'))
    rows = [r for r in rows if 'mobil' not in r[1].lower() and 'solar' not in r[1].lower()]
    if not rows:
        raise Stop('nie widać Helteca. Zamknij aplikację MeshCore w telefonie i sprawdź, czy Heltec ma zasilanie.')
    return rows

async def session(client, folder, stamp):
    node = Node(client, folder, stamp)
    say('  Jeśli Mac zapyta o kod, wpisz PIN z ekranu Helteca.')
    await asyncio.wait_for(client.read_gatt_char(TX), 60)
    await client.start_notify(TX, node.on_frame)
    info = await node.ask(bytes((22, 14)), 13)
    me = await node.ask(b'\x01'+bytes(7)+b'Test', 5)
    if me[0] != 5 or me[4:36] != HELTEC:
        return False
    freq, bw, sf, cr = struct.unpack_from('<IIBB', me, 48)
    say(f'\n[2/6] Heltec: „{me[58:].decode("utf-8", "replace")}”, klucz bez zmian')
    say(f'  Radio {freq/1000:.3f} MHz, BW {bw/1000:g}, SF{sf}, CR{cr}, TX {me[2]} dBm')
    if (freq, bw, sf) != PROFILE and (abs(freq-PROFILE[0]) > 1 or (bw, sf) != PROFILE[1:]):
        raise Stop('inne ustawienia radia niż na dachu. Ustaw w aplikacji 869.618 / 62.5 / SF8.')
    if len(info) > 80:
        say('  Przekazywanie: ' + ('WŁĄCZONE, wyłącz je w aplikacji' if info[80] else 'wyłączone, tak ma być'))
    await node.ask(struct.pack('<BI', 6, int(time.time())), 0)

    say('\n[3/6] Dachowy SQ6RT Solar')
    if (await node.ask(b'\x1e'+ROOF, 3))[0] == 1:
        frame = b'\x09'+ROOF+bytes((2, 0, 0xff))+bytes(64)+b'SQ6RT Solar'.ljust(32, b'\0')+bytes(4)
        if (await node.ask(frame, 0))[0] == 1:
            raise Stop('lista kontaktów w Heltecu jest pełna.')
        say('  Dodano do kontaktów Helteca.')
    else:
        say('  Jest w kontaktach Helteca.')
    password = getpass.getpass('  Hasło administratora repeatera (nie WWW, niewidoczne przy pisaniu): ')
    admin = None
    for attempt in range(3):
        await node.ask(b'\x1a'+ROOF+password.encode()[:15], 6)
        try:
            r = await node.wait((0x85, 0x86), 20)
            if r[0] == 0x85:
                admin = bool(r[1] & 1)
                break
        except asyncio.TimeoutError:
            say(f'  Brak odpowiedzi, próba {attempt+1} z 3')
    if admin is None:
        raise Stop('dach nie odpowiedział. Albo hasło jest złe, albo nie ma zasięgu. Dach nie odpowiada na złe hasło.')
    say('  Zalogowano' + (' jako administrator.' if admin else ', ale BEZ praw administratora.'))

    say('\n[4/6] Siła sygnału')
    await node.ask(b'\x1b'+ROOF, 6)
    try:
        s = await node.wait((0x87,), 20)
        bat, _, noise, rssi = struct.unpack_from('<HHhh', s, 8)
        recv, sent, _, up = struct.unpack_from('<IIII', s, 16)
        say(f'  Dach słyszy Helteca: RSSI {rssi} dBm, SNR {struct.unpack_from("<h", s, 50)[0]/4:g} dB, szum {noise} dBm')
        say(f'  Dach od startu: RX {recv}, TX {sent}, praca {up//3600} h {up%3600//60} min' + (f', akumulator {bat/1000:.2f} V' if bat else ', brak pomiaru akumulatora'))
    except asyncio.TimeoutError:
        say('  Brak odpowiedzi na pytanie o stan.')
    if not admin:
        raise Stop('do poleceń potrzebne jest hasło administratora.')

    say('\n[5/6] Polecenia')
    address = None
    for cmd in ('svc rf', 'svc report', 'svc power', 'svc status', 'get repeat'):
        r = await node.command(cmd) or await node.command(cmd)
        say(f'  {cmd:11} ' + (r[0] if r else 'BRAK ODPOWIEDZI'))
        if r and cmd == 'svc status':
            address = re.search(r'WiFi=([\d.]+).*WWW=ready', r[0])
        await asyncio.sleep(GAP/2)

    say(f'\n[6/6] Pewność łącza, {PROBES} pytań po kolei')
    times, snrs = [], []
    for i in range(PROBES):
        r = await node.command('clock', 12)
        print(f'  {i+1:2}: ' + (f'{r[1]:.1f} s, SNR {r[2]:g} dB, {"flood" if r[3] else "direct"}' if r else 'brak'), flush=True)
        if r:
            times.append(r[1]); snrs.append(r[2])
        await asyncio.sleep(GAP)
    say(f'  Odpowiedzi: {len(times)} z {PROBES}' + (f', średnio {sum(times)/len(times):.1f} s. Heltec słyszy dach: SNR średnio {sum(snrs)/len(snrs):.1f}, najgorzej {min(snrs):g} dB' if times else ''))

    if not (address and address.group(1) != '0.0.0.0') and input('\nWi-Fi dachu jest wyłączone. Włączyć je teraz przez radio? [t/n] ').strip().lower() == 't':
        r = await node.command('svc wifi')
        say('  svc wifi    ' + (r[0] if r else 'BRAK ODPOWIEDZI'))
        for _ in range(8):
            await asyncio.sleep(max(GAP, 5) if GAP else 0)
            r = await node.command('svc status')
            address = r and re.search(r'WiFi=([\d.]+).*WWW=ready', r[0])
            if address and address.group(1) != '0.0.0.0':
                break
        say('  svc status  ' + (r[0] if r else 'BRAK ODPOWIEDZI'))
    if address and address.group(1) != '0.0.0.0':
        url = f'http://{address.group(1)}/'
        try:
            code = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=10).status
        except urllib.error.HTTPError as e:
            code = e.code
        except Exception as e:
            code = type(e).__name__
        say(f'  Panel {url} ' + ('odpowiada.' if code in (200, 401) else f'nie odpowiada z Maca ({code}).'))
    ok = len(times)
    say('\nWYNIK: ' + ('łączność dobra.' if ok >= 9 else 'łączność działa, ale gubi pakiety.' if ok else 'logowanie działa, polecenia nie.'))
    return True

async def main(folder, stamp):
    for device, name in await find():
        say(f'  Łączę z {name or "urządzeniem bez nazwy"}')
        async with BleakClient(device, timeout=25) as client:
            if await session(client, folder, stamp):
                return
        say('  To nie ten Heltec. Szukam dalej.')
    raise Stop('żadne z widocznych urządzeń nie ma klucza Twojego Helteca.')

if __name__ == '__main__':
    os.umask(0o077)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    folder = Path.home()/'Documents'/'SQ6RT-Heltec-backups'
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    rc = 1
    try:
        say('Test łączności SQ6RT. ' + stamp)
        asyncio.run(main(folder, stamp))
        rc = 0
    except Stop as e:
        say('STOP: ' + str(e))
    except (KeyboardInterrupt, EOFError):
        say('Przerwano.')
    except asyncio.TimeoutError:
        say('STOP: Heltec przestał odpowiadać przez Bluetooth. Uruchom test ponownie.')
    except Exception as e:
        say(f'STOP: Bluetooth: {type(e).__name__}: {e}')
    out = folder/f'test-{stamp}.txt'
    out.write_text('\n'.join(report)+'\n')
    print(f'\nRaport: {out}')
    sys.exit(rc)
PYEOF
"$PY" "$TMP/meshtest.py"
RC=$?
echo "Koniec, kod $RC."
exit $RC
