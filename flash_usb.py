#!/usr/bin/env python3
"""USB application-only update for SQ6RT Solar, ESP32-C3 4 MiB."""
import binascii, datetime, glob, hashlib, os, pathlib, struct, subprocess, sys
import argparse, time, re, tempfile
ROOT = pathlib.Path(__file__).resolve().parent
SIZE = 0x400000
BUILD = ROOT / 'firmware'

def stop(message):
    raise SystemExit(message)

def table(raw):
    entries = []
    for i in range(0, 0xc00, 32):
        entry = raw[i:i+32]
        if len(entry)!=32 or entry[:2] == b'\xff\xff': stop('Brak MD5 tablicy partycji')
        if entry[:2] == b'\xeb\xeb':
            if entry[16:32] != hashlib.md5(raw[:i]).digest():
                stop('Blad MD5 tablicy partycji')
            break
        magic, typ, sub, start, size, name, flags = struct.unpack('<HBBII16sI', entry)
        if magic != 0x50aa or start < 0x9000 or not size or start+size > SIZE or start%4096 or size%4096:
            stop('Nieznany uklad partycji — bez zapisu.')
        entries.append((typ, sub, start, size, name.split(b'\0')[0].decode('ascii'), flags))
    else: stop('Brak konca tablicy partycji')
    if not entries: stop('Brak tablicy partycji')
    ranges = sorted((p[2], p[2]+p[3]) for p in entries)
    if any(a[1]>b[0] for a,b in zip(ranges,ranges[1:])): stop('Nakladajace sie partycje')
    return entries

def selected(entries, dump):
    ota = [p for p in entries if p[:2]==(1,0)]
    slots = sorted((p for p in entries if p[0]==0 and 0x10<=p[1]<=0x1f),key=lambda p:p[1])
    factory = [p for p in entries if p[:2]==(0,0)]
    if len(ota)!=1 or ota[0][3]!=0x2000 or [p[1] for p in slots]!=[0x10,0x11] or len(factory)>1:
        stop('Nieoczekiwany uklad OTA — bez zapisu')
    data = dump[ota[0][2]:ota[0][2]+0x2000]
    valid = []
    for start in (0,0x1000):
        seq, = struct.unpack_from('<I',data,start)
        state,crc = struct.unpack_from('<II',data,start+24)
        if data[start:start+32] == b'\xff'*32: continue
        if not 0<seq<0xffffffff or crc!=binascii.crc32(data[start:start+4],0xffffffff)&0xffffffff:
            stop('Uszkodzone metadane OTA')
        if seq:
            if state not in (0,1,2,3,4,0xffffffff): stop('Nieznany stan OTA')
            if state not in (3,4): valid.append((seq,state))
    if valid:
        seq,state=max(valid)
        if state in (0,1): stop('Aplikacja oczekuje weryfikacji OTA. Nie nadpisuje niejednoznacznego slotu.')
        return slots[(seq-1)%len(slots)]
    if data!=b'\xff'*len(data): stop('Niejednoznaczne metadane OTA — bez zapisu')
    return factory[0] if factory else slots[0]

def digest(data):
    return hashlib.sha256(data).hexdigest()

def application(buf, chip=5):
    if (len(buf)<288 or buf[0]!=0xe9 or not 1<=buf[1]<=16 or
        buf[12:14]!=bytes((chip,0)) or buf[23]!=1 or buf[32:36]!=b'2T\xcd\xab'):
        stop('To nie jest obraz aplikacji '+('C3' if chip==5 else 'S3')+' z sumą SHA-256.')
    pos=24
    check=0xef
    for _ in range(buf[1]):
        if pos+8>len(buf): stop('Urwany obraz aplikacji')
        size=struct.unpack_from('<I',buf,pos+4)[0]
        pos+=8
        if pos+size>len(buf): stop('Uszkodzony segment')
        for b in buf[pos:pos+size]: check^=b
        pos+=size
    pos=(pos+16)&~15
    if pos+32>len(buf) or buf[pos-1]!=check or hashlib.sha256(buf[:pos]).digest()!=buf[pos:pos+32]:
        stop('Nieprawidłowa suma aplikacji')
    image=buf[:pos+32]
    if b'E22P OK' not in image or b'SQ6RT Solar' not in image:
        stop('Nie rozpoznano firmware SQ6RT Solar E22P')
    return image

def layout(dump,pt):
    if len(dump)!=SIZE: stop('Niepełny odczyt 4 MiB')
    entries=table(dump[0x8000:0x9000])
    if entries!=table(pt): stop('Niezgodny układ partycji')
    _,_,addr,size,name,flags=selected(entries,dump)
    if flags or size!=0x140000 or addr%65536: stop('Nieobsługiwany slot OTA')
    return addr,size,name

def monitor(path,port):
    import serial
    deadline=time.monotonic()+27
    rows=[]
    with path.open('x') as out:
        while time.monotonic()<deadline:
            try:
                with serial.Serial(port,115200,timeout=.25) as dev:
                    started=time.monotonic()
                    sent=0
                    commands=['svc rf','svc status','get radio','svc power','svc report','svc status','svc power']
                    times=[4,5,6,9,13,17,20]
                    while time.monotonic()<deadline:
                        if sent<len(commands) and time.monotonic()-started>times[sent]:
                            dev.write((commands[sent]+'\r').encode())
                            sent+=1
                        line=dev.readline().decode('utf-8','replace').strip()
                        if re.match(r'^(SolarMesh |E22P |RF #|Repeater ID: |-> (6\.6-rc25 |WiFi=|INA3221 |PV |RX |RF disabled|> [0-9]))',line):
                            rows.append(line)
                            print(line,flush=True)
                            print(line,file=out,flush=True)
                    break
            except serial.SerialException:
                time.sleep(.5)
    print('Raport USB:',path)
    if not any('6.6-rc25' in x for x in rows): print('Nie potwierdzono startu 6.6-rc25. Sprawdź konsolę USB.')
    if any('LoRa FAULT' in x for x in rows): print('Awaria RF lub pamięci. Sprawdź raport USB.')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--restore',type=pathlib.Path,help='prywatna kopia 4 MiB z tego modułu')
    parser.add_argument('--check',action='store_true',help='tylko pliki, bez USB')
    args=parser.parse_args()
    fw=BUILD/'SolarMesh-6.6-rc25-app.bin'
    pt=(BUILD/'partitions.bin').read_bytes()
    image=fw.read_bytes()
    for name in (fw.name,'partitions.bin'):
        if (BUILD/(name+'.sha256')).read_text().split()[0]!=digest((BUILD/name).read_bytes()):
            stop('Błąd SHA-256 '+name)
    if application(image)!=image or len(image)>0x140000: stop('Nieprawidłowy rozmiar')
    table(pt)
    print('Sprawdzono aplikację ESP32-C3 i tablicę. SHA-256',digest(image))
    if args.check: return
    ports=glob.glob('/dev/cu.usbmodem*')
    if len(ports)!=1: stop('Podłącz tylko SQ6RT Solar i zamknij terminal szeregowy. Porty: '+str(ports))
    port=ports[0]
    tool=os.environ.get('ESPTOOL_PATH')
    base=[sys.executable]+([tool] if tool else ['-m','esptool'])+['--chip','esp32c3','--port',port,'--baud','460800']
    def run(*cmd,after='no_reset'):
        subprocess.run(base+['--after',after]+list(cmd),check=True)
    os.umask(0o077)
    directory=pathlib.Path.home()/'Documents'/'SQ6RT-USB-backups'
    directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    backup=directory/('flash-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.bin')
    print('Kopia 4 MiB z',port,flush=True)
    run('read_flash','0x0',hex(SIZE),str(backup))
    dump=backup.read_bytes()
    if len(dump)!=SIZE: stop('Niepełna kopia')
    backup.with_suffix('.sha256').write_text(digest(dump)+'\n')
    print('Prywatna kopia:',backup,flush=True)
    addr,size,name=layout(dump,pt)
    if args.restore:
        old=args.restore.read_bytes()
        if digest(old)!=args.restore.with_suffix('.sha256').read_text().strip(): stop('Błędna kopia')
        if layout(old,pt)!=(addr,size,name) or dump[:0x9000]!=old[:0x9000]:
            stop('Układ, bootloader lub slot zmienił się. Przerwano.')
        image=application(old[addr:addr+size])
    else:
        application(dump[addr:addr+size])
    if len(image)>size: stop('Za mało miejsca')
    print(f'Zapis samej aplikacji {name} @ {addr:#x}, {len(image)} B, SHA-256 {digest(image)}')
    if input('Sprawdź antenę, zasilanie i właściwy moduł. Wpisz TAK, aby zapisać aplikację: ').strip()!='TAK':
        stop('Bez zapisu. Zresetuj moduł.')
    with tempfile.TemporaryDirectory() as tmp:
        app=pathlib.Path(tmp)/'app.bin'
        app.write_bytes(image)
        run('write_flash',hex(addr),str(app))
        run('verify_flash',hex(addr),str(app),after='hard_reset')
    print('Zapis zweryfikowany. Test pracy radia wymaga drugiego węzła.')
    if not args.restore: monitor(backup.with_suffix('.txt'),port)

if __name__=='__main__': main()
