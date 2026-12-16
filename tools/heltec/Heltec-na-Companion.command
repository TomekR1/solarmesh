#!/bin/bash
# Heltec V3: MeshCore Repeater -> Companion Bluetooth. Najpierw pełna kopia, zapis dopiero po wpisaniu TAK.
# Powrót do stanu z kopii:  bash Heltec-na-Companion.command --powrot ŚCIEŻKA/heltec-....bin
set -u
export PYTHONDONTWRITEBYTECODE=1
for P in "$HOME/.platformio/penv/bin/python" "$HOME/Heltec-Instalacja/venv/bin/python" /usr/bin/python3; do
  [ -x "$P" ] && "$P" -c 'import serial' 2>/dev/null && PY="$P" && break
done
[ -n "${PY:-}" ] || { echo "Brak Pythona z modułem pyserial. Nic nie wykonano."; exit 1; }
TMP="$(mktemp -d "${TMPDIR:-/tmp}/heltec.XXXXXX")" || { echo "Nie można utworzyć katalogu tymczasowego."; exit 1; }
trap 'rm -rf "$TMP"' EXIT
echo "Startuję. Python: $PY"
cat > "$TMP/heltec.py" <<'PYEOF'
import datetime, glob, hashlib, os, re, struct, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

PORT = os.environ.get('HELTEC_PORT', '/dev/cu.usbserial-0001')
URL = os.environ.get('FW_URL', 'https://github.com/meshcore-dev/MeshCore/releases/download/companion-v1.19.0/Heltec_v3_companion_radio_ble-v1.19.0-a292187.bin')
FW_SHA = os.environ.get('FW_SHA', '0ebb7e7d1cafed50c44c987bddc26311242685ee3e2a5c5e56f8a76a47968f9a')
SIZE = 0x800000
OLD = 'AEBC6240A859E8BB92F61B504219A915F0A1DDC83D8F8AEEC8A55EE6A4B91B57'
SOLAR = '65982CA5111B00B010CBDF67A680027348F9BE1B5A2129A46004D81FDAD40C7A'
# Układ partycji kompilacji Heltec_v3_companion_radio_ble 1.19.0
WANT = [(1,2,0x9000,0x5000),(1,0,0xe000,0x2000),(0,0x10,0x10000,0x330000),
        (0,0x11,0x340000,0x330000),(1,0x82,0x670000,0x180000),(1,3,0x7f0000,0x10000)]
report = []

def say(text=''):
    print(text, flush=True)
    report.append(str(text))

def stop(text):
    say('STOP: ' + text)
    raise SystemExit(1)

def table(raw):
    rows = []
    for i in range(0, 0xc00, 32):
        e = raw[i:i+32]
        if e[:2] != b'\xaa\x50':
            break
        _, typ, sub, start, size, name, _ = struct.unpack('<HBBII16sI', e)
        rows.append((typ, sub, start, size, name.split(b'\0')[0].decode('ascii', 'replace')))
    return rows

def talk(commands):
    import serial
    port = serial.Serial(None, 115200, timeout=.3, exclusive=True)
    port.port = PORT
    port.dtr = False
    port.rts = False
    answers = {}
    with port:
        # RTS = EN. Normal restart, also when esptool left the chip in its loader.
        try:
            port.rts = True
            time.sleep(.2)
            port.rts = False
        except OSError:
            pass
        time.sleep(7)
        port.reset_input_buffer()
        for cmd in commands:
            for _ in range(3):
                port.write((cmd + '\r').encode())
                time.sleep(1)
                hit = re.findall(r'->\s*(.*)', port.read(4096).decode('utf-8', 'replace'))
                if hit:
                    break
            answers[cmd] = hit[-1].strip() if hit else ''
            say(f"  {cmd:15} {answers[cmd] or '(brak odpowiedzi)'}")
    return answers

def console():
    say('\n[1/5] Rozpoznanie: ' + PORT)
    got = talk(('ver', 'get role', 'get name', 'get public.key', 'get radio', 'get tx', 'get repeat'))
    key = re.search(r'[0-9A-Fa-f]{64}', got['get public.key'])
    if not key:
        stop('urządzenie nie odpowiada jak MeshCore Repeater. Nic nie zapisano.')
    if key.group().upper() == SOLAR:
        stop('to jest NOWY dachowy SQ6RT Solar, a nie Heltec. Nic nie zapisano.')
    say('  Klucz ' + ('zgodny ze starym dachowym Heltekiem.' if key.group().upper() == OLD else 'inny niż w starych notatkach.'))

def esptool():
    home = Path.home()
    cands = [[sys.executable, '-m', 'esptool']]
    cands += [[sys.executable, p] for p in sorted(glob.glob(str(home/'.platformio/packages/tool-esptoolpy*/esptool.py')))]
    cands += [[p, '-m', 'esptool'] for p in sorted(glob.glob(str(home/'faze-esptool/**/bin/python3'), recursive=True))]
    for c in cands:
        try:
            if subprocess.run(c + ['version'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30).returncode == 0:
                return c
        except Exception:
            pass
    env = home/'Documents/SQ6RT-Heltec-backups/narzedzia'
    confirm('Nie znaleziono esptool. Zainstalować esptool 4.8.1 w ' + str(env) + '?')
    import venv
    venv.create(env, with_pip=True)
    py = str(env/'bin/python')
    if subprocess.run([py, '-m', 'pip', 'install', '-q', 'esptool==4.8.1']).returncode:
        stop('instalacja esptool nie powiodła się.')
    return [py, '-m', 'esptool']

def check(base):
    info = subprocess.run(base + ['--after', 'no_reset', 'flash_id'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    size = re.search(r'Detected flash size:\s*(\S+)', info.stdout)
    if info.returncode or not size:
        print(info.stdout)
        stop('nie rozpoznano ESP32-S3.')
    say('  Flash: ' + size.group(1))
    if size.group(1) != '8MB':
        stop('Heltec V3 ma 8 MB. To inna płytka.')

def backup(base, folder, stamp):
    say('\n[2/5] Kopia całej pamięci (8 MB, ok. 7–15 minut). Nie odłączaj USB.')
    check(base)
    file = folder/f'heltec-{stamp}.bin'
    part = folder/f'.czesc-{stamp}'
    step, data, speed = 0x40000, b'', '230400'
    for start in range(0, SIZE, step):
        print(f'\n  Kopia {start*100//SIZE}%  (część {start//step+1} z {SIZE//step}, {speed} b/s)', flush=True)
        for attempt in range(8):
            if attempt == 2:
                speed = '115200'
            part.unlink() if part.exists() else None
            run = subprocess.run(base[:-1] + [speed, '--after', 'no_reset', 'read_flash', hex(start), hex(step), str(part)])
            if run.returncode == 0 and part.is_file() and part.stat().st_size == step:
                data += part.read_bytes()
                break
            print(f'  Zakłócenia na USB. Powtarzam tę część, próba {attempt+2}.', flush=True)
            time.sleep(1)
        else:
            stop('zakłócenia na USB nie ustępują. Nic nie zapisano. Zmień kabel lub gniazdo i pomiń hub.')
    part.unlink()
    file.write_bytes(data)
    rows = table(data[0x8000:0x9000])
    if not rows:
        stop('brak tablicy partycji w kopii.')
    say(f'  Kopia: {file}\n  SHA-256: {hashlib.sha256(data).hexdigest()}')
    for typ, sub, start, size, name in rows:
        say(f'  partycja {name:9} {typ}/{sub:#04x} @ {start:#08x} {size:#08x}')
    same = [r[:4] for r in rows] == WANT
    if not same:
        stop('układ partycji inny niż w Companion 1.19.0. Nic nie zapisano. Wklej raport do czatu.')
    say('  Układ partycji zgodny z Companion 1.19.0.')
    return file

def firmware(folder):
    say('\n[3/5] Oficjalny Companion BLE 1.19.0 dla Heltec V3')
    file = folder/'Heltec_v3_companion_radio_ble-v1.19.0-a292187.bin'
    ok = lambda: file.is_file() and hashlib.sha256(file.read_bytes()).hexdigest() == FW_SHA
    if not ok():
        if subprocess.run(['curl', '-fL', '--retry', '3', '-o', str(file), URL]).returncode:
            stop('nie udało się pobrać firmware. Nic nie zapisano do Helteca.')
    if not ok():
        stop('zła suma SHA-256 pobranego pliku. Nic nie zapisano do Helteca.')
    data = file.read_bytes()
    if data[0] != 0xe9 or data[12:14] != b'\x09\x00' or len(data) > 0x330000:
        stop('plik nie jest obrazem aplikacji ESP32-S3.')
    say('  Suma SHA-256 zgodna z wydaniem na GitHubie.')
    return file

def confirm(text):
    say('\n' + text)
    if input('Wpisz TAK, aby kontynuować: ').strip() != 'TAK':
        stop('anulowano. Nic nie zapisano.')

def restore(base, name):
    file = Path(name).expanduser()
    if not file.is_file() or file.stat().st_size != SIZE or not table(file.read_bytes()[0x8000:0x9000]):
        stop('to nie jest pełna kopia 8 MB.')
    check(base)
    confirm('Cała pamięć płytki na ' + PORT + ' zostanie zastąpiona kopią ' + file.name + '.')
    if subprocess.run(base + ['--after', 'hard_reset', 'write_flash', '0x0', str(file)]).returncode:
        stop('zapis przerwany. Uruchom powrót ponownie.')
    say('Przywrócono stan z kopii.')

def install(base, app, copy):
    say('\n[4/5] Wyłączam przekazywanie. Companion przejmie to ustawienie.')
    got = talk(('set repeat off', 'get repeat'))
    if 'off' not in got['get repeat'].lower():
        stop('nie potwierdzono wyłączenia przekazywania. Firmware bez zmian.')
    say('\n[5/5] Zapis aplikacji. Nie odłączaj USB.')
    hint = f'Powrót: bash Heltec-na-Companion.command --powrot "{copy}"'
    for args in (['--after', 'no_reset', 'write_flash', '0x10000', str(app)],
                 ['--after', 'no_reset', 'verify_flash', '0x10000', str(app)],
                 ['--after', 'hard_reset', 'erase_region', '0xe000', '0x2000']):
        if subprocess.run(base + args).returncode:
            stop('operacja ' + args[2] + ' nie powiodła się. ' + hint)
    say('\nGOTOWE. Heltec startuje jako Companion Bluetooth.\n'
        'W aplikacji MeshCore na telefonie wybierz urządzenie MeshCore-... i wpisz PIN z ekranu Helteca.\n' + hint)

def main():
    os.umask(0o077)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    folder = Path.home()/'Documents'/'SQ6RT-Heltec-backups'
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        say('Heltec V3 na Companion. ' + stamp)
        if not os.path.exists(PORT):
            stop('brak portu ' + PORT + '. Widoczne: ' + str(glob.glob('/dev/cu.usb*')))
        try:
            base = esptool() + ['--chip', 'esp32s3', '--port', PORT, '--baud', '115200']
            if len(sys.argv) == 3 and sys.argv[1] == '--powrot':
                return restore(base, sys.argv[2])
            if len(sys.argv) != 1:
                stop('nieznane argumenty.')
            console()
            copy = backup(base, folder, stamp)
            app = firmware(folder)
            confirm('Kopia gotowa. Wgrać Companion zamiast Repeatera na ' + PORT + '?\n'
                    'Klucz i ustawienia w pamięci zostają. Antena ma być podłączona.')
            install(base, app, copy)
        except OSError as e:
            stop(f'błąd portu lub pliku ({e}). Zamknij monitor portu i kartę z konsolą.')
    finally:
        out = folder/f'raport-{stamp}.txt'
        out.write_text('\n'.join(report) + '\n')
        print(f'\nRaport: {out}\nPlik .bin zawiera klucz prywatny. Nie wysyłaj go. Raport można wkleić do czatu.')

if __name__ == '__main__':
    main()
PYEOF
[ -s "$TMP/heltec.py" ] || { echo "Pusty program. Nic nie wykonano."; exit 1; }
"$PY" "$TMP/heltec.py" "$@"
RC=$?
echo
echo "Koniec, kod $RC."
exit $RC
