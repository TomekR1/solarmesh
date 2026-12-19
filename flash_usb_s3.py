#!/usr/bin/env python3
"""USB installer for the R04 board, ESP32-S3 N16R8 with 16 MiB flash.

A private copy of the whole flash is always read first.
- Board without SolarMesh (new board): full image from 0x0
  (bootloader, partition table, otadata and application).
- Board that already runs SolarMesh with the same partition table: only the
  application, into the slot that boots, so settings and node keys stay.
"""
import argparse, datetime, glob, os, pathlib, re, subprocess, sys, tempfile, time
import flash_usb as base

SIZE = 0x1000000
base.SIZE = SIZE  # the shared partition table checks use the flash size
SLOT = 0x640000
ROOT = pathlib.Path(__file__).resolve().parent
BUILD = ROOT / 'firmware'
NAME = 'SolarMesh-6.6-rc25-S3-merged.bin'
PORTS = ('/dev/cu.usbmodem*', '/dev/cu.wchusbserial*', '/dev/cu.usbserial*')
stop, digest = base.stop, base.digest

def application(buf):
    return base.application(buf, chip=9)

def merged(buf):
    """Full image: S3 bootloader, partition table at 0x8000, application at 0x10000."""
    if len(buf) < 0x10000+288 or buf[0] != 0xe9 or buf[12:14] != b'\x09\0':
        stop('To nie jest pełny obraz ESP32-S3.')
    entries = base.table(buf[0x8000:0x9000])
    apps = sorted(p[1:4] for p in entries if p[0] == 0)
    if apps != [(0x10, 0x10000, SLOT), (0x11, 0x10000+SLOT, SLOT)]:
        stop('Nieoczekiwany układ partycji obrazu S3.')
    app = application(buf[0x10000:])
    if buf[0x10000+len(app):].strip(b'\xff'):
        stop('Obraz S3 ma dane za aplikacją.')
    # Only up to the end of the application: the rest of the flash (second slot,
    # SPIFFS with the node keys) is never written by the full image.
    return entries, app, buf[:0x10000+len(app)]

def plan(dump, entries, full=False):
    """None: full image from 0x0. Otherwise (address, name) of the slot for the application."""
    if len(dump) != SIZE:
        stop('Niepełny odczyt 16 MiB')
    if full or b'SQ6RT Solar' not in dump:
        return None
    try:
        same = base.table(dump[0x8000:0x9000]) == entries
    except SystemExit:
        same = False
    if not same:
        stop('Na płytce jest SolarMesh z innym układem pamięci. Bez zapisu. '
             'Pełny zapis (kasuje ustawienia z NVS) tylko z opcją --pelny.')
    _, _, addr, size, name, flags = base.selected(entries, dump)
    if flags or size != SLOT or addr % 65536:
        stop('Nieobsługiwany slot OTA')
    application(dump[addr:addr+size])
    return addr, name

def ports():
    return sorted(set(p for pattern in PORTS for p in glob.glob(pattern)))

def keys(port):
    """Show the first login data on this screen only, like 'svc keys' in a serial terminal."""
    import serial
    try:
        with serial.Serial(port, 115200, timeout=.25) as dev:
            dev.write(b'svc keys\r')
            end = time.monotonic()+4
            while time.monotonic() < end:
                line = dev.readline().decode('utf-8', 'replace').strip()
                if 'admin ' in line and '| AP ' in line:
                    print('Sieć SQ6RT-Solar, http://192.168.4.1, login admin:', line.split('-> ')[-1])
                    print('Nie zapisuję tego do raportu. Nie wysyłaj nikomu.')
                    return
    except serial.SerialException:
        pass
    print('Brak odpowiedzi na svc keys. Wpisz je w terminalu szeregowym.')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true', help='tylko pliki, bez USB')
    parser.add_argument('--port', help='port płytki, gdy podłączonych jest kilka urządzeń')
    parser.add_argument('--pelny', action='store_true', help='pełny obraz od 0x0 także na płytce z SolarMesh (kasuje NVS)')
    parser.add_argument('--przywroc', type=pathlib.Path, help='zapisz z powrotem prywatną kopię 16 MiB z tej płytki')
    args = parser.parse_args()
    image = (BUILD/NAME).read_bytes()
    if (BUILD/(NAME+'.sha256')).read_text().split()[0] != digest(image):
        stop('Błąd SHA-256 '+NAME)
    entries, app, image = merged(image)
    print('Sprawdzono pełny obraz ESP32-S3 16 MiB. SHA-256 aplikacji', digest(app))
    if args.check:
        return
    found = ports()
    if args.port:
        if args.port not in found:
            stop('Nie ma portu '+args.port+'. Porty: '+str(found))
        port = args.port
    elif len(found) == 1:
        port = found[0]
    else:
        stop('Podłącz tylko płytkę R04 (złącze USB) i zamknij terminal szeregowy, albo podaj --port. Porty: '+str(found))
    tool = os.environ.get('ESPTOOL_PATH')
    cmd = [sys.executable]+([tool] if tool else ['-m', 'esptool'])+['--chip', 'esp32s3', '--port', port, '--baud', '460800']
    def run(*op, after='no_reset'):
        subprocess.run(cmd+['--after', after]+list(op), check=True)
    print('Sprawdzam płytkę na', port, flush=True)
    probe = subprocess.run(cmd+['--after', 'no_reset', 'flash_id'], capture_output=True, text=True)
    text = (probe.stdout or '')+(probe.stderr or '')
    for line in text.splitlines():
        if line.startswith(('Chip is', 'Features:', 'Detected flash size:')):
            print(' ', line)
    if probe.returncode:
        stop('To nie jest ESP32-S3 w trybie zapisu. Gdy płytka nie odpowiada: przytrzymaj BOOT, naciśnij RST, puść BOOT.')
    if not re.search(r'^Detected flash size: 16MB$', text, re.M):
        stop('Pamięć inna niż 16 MB. To nie jest płytka R04 (N16R8). Bez zapisu.')
    os.umask(0o077)
    directory = pathlib.Path.home()/'Documents'/'SQ6RT-USB-backups'
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    backup = directory/('S3-flash-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.bin')
    print('Kopia całej pamięci 16 MiB (do kilku minut)', flush=True)
    run('read_flash', '0x0', hex(SIZE), str(backup))
    dump = backup.read_bytes()
    if len(dump) != SIZE:
        stop('Niepełna kopia')
    backup.with_suffix('.sha256').write_text(digest(dump)+'\n')
    print('Prywatna kopia:', backup, flush=True)
    if args.przywroc:
        old = args.przywroc.read_bytes()
        if len(old) != SIZE or digest(old) != args.przywroc.with_suffix('.sha256').read_text().strip():
            stop('Błędna kopia')
        addr, data, what = 0, old, 'Przywrócenie całej kopii 16 MiB'
    else:
        target = plan(dump, entries, args.pelny)
        if target is None:
            addr, data, what = 0, image, 'Pełny obraz od 0x0 (bootloader, partycje, aplikacja). Kasuje ustawienia z NVS'
        else:
            addr, name = target
            data, what = app, 'Sama aplikacja '+name+'. Ustawienia i klucze zostają'
    print(f'{what}: {len(data)} B @ {addr:#x}, SHA-256 {digest(data)}')
    if input('Sprawdź płytkę i antenę, jeśli E22P jest podłączony. Wpisz TAK, aby zapisać: ').strip() != 'TAK':
        stop('Bez zapisu. Zresetuj płytkę.')
    with tempfile.TemporaryDirectory() as tmp:
        part = pathlib.Path(tmp)/'part.bin'
        part.write_bytes(data)
        run('write_flash', hex(addr), str(part))
        run('verify_flash', hex(addr), str(part), after='hard_reset')
    print('Zapis zweryfikowany.')
    if args.przywroc:
        return
    print('Start firmware. Bez modułu E22P płytka zgłosi awarię radia, to normalne.', flush=True)
    for _ in range(16):  # native USB comes back after the reset, sometimes under a new name
        time.sleep(.5)
        again = ports()
        if args.port or len(again) == 1:
            port = again[0] if not args.port else port
            break
    base.monitor(backup.with_suffix('.txt'), port)
    if target is None and input('Pokazać dane pierwszego logowania (svc keys)? [t/N] ').strip().lower() == 't':
        keys(port)

if __name__ == '__main__':
    main()
