#!/usr/bin/env python3
"""USB application-only update for SQ6RT Solar, ESP32-C3 4 MiB."""
import binascii, datetime, glob, hashlib, os, pathlib, struct, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parent
SIZE = 0x400000
BUILD = ROOT / '.pio/build/SQ6RT_C3_E22P'

def stop(message):
    raise SystemExit(message)

def table(raw):
    entries = []
    for i in range(0, 0xc00, 32):
        entry = raw[i:i+32]
        if entry[:2] == b'\xff\xff': break
        if entry[:2] == b'\xeb\xeb':
            if entry[16:32] != hashlib.md5(raw[:i]).digest():
                stop('Blad MD5 tablicy partycji')
            break
        magic, typ, sub, start, size, name, flags = struct.unpack('<HBBII16sI', entry)
        if magic != 0x50aa or start < 0x9000 or not size or start+size > SIZE or start%4096 or size%4096:
            stop('Nieznany uklad partycji — bez zapisu.')
        entries.append((typ, sub, start, size, name.split(b'\0')[0].decode('ascii'), flags))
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
        if 0<seq<0xffffffff and crc==binascii.crc32(data[start:start+4],0xffffffff)&0xffffffff:
            if state not in (0,1,2,3,4,0xffffffff): stop('Nieznany stan OTA')
            if state not in (3,4): valid.append((seq,state))
    if valid:
        seq,state=max(valid)
        if state==1: stop('Aplikacja oczekuje weryfikacji OTA. Nie nadpisuje niejednoznacznego slotu.')
        return slots[(seq-1)%len(slots)]
    if data!=b'\xff'*len(data): stop('Niejednoznaczne metadane OTA — bez zapisu')
    return factory[0] if factory else slots[0]

def main():
    fw = BUILD/'firmware.bin'
    pt = BUILD/'partitions.bin'
    if not fw.is_file() or not pt.is_file(): stop('Brak kompletnej kompilacji')
    image = fw.read_bytes()
    if len(image)<24 or image[0]!=0xe9 or image[12:14]!=b'\x05\x00' or len(image)>0x140000:
        stop('Niepoprawny obraz aplikacji C3 lub za duzy')
    ports=glob.glob('/dev/cu.usbmodem*')
    port='/dev/cu.usbmodem114301'
    if port not in ports:
        if len(ports)!=1: stop('Podlacz tylko SQ6RT Solar przez USB. Porty: '+str(ports))
        port=ports[0]
    tool=pathlib.Path(os.environ.get('ESPTOOL_PATH',''))
    if not tool.is_file(): stop('Brak esptool z PlatformIO')
    base=[sys.executable,str(tool),'--chip','esp32c3','--port',port,'--baud','460800']
    def run(*args, after='no_reset'):
        subprocess.run(base+['--after',after]+list(args),check=True)
    backupdir=pathlib.Path.home()/'Documents'/'SQ6RT-USB-backups'
    backupdir.mkdir(mode=0o700,parents=True,exist_ok=True)
    backup=backupdir/('flash-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.bin')
    os.umask(0o077)
    # ROM loader via DTR/RTS. No erase or write until full backup is verified.
    print('Kopia 4 MB z '+port,flush=True)
    run('read_flash','0x0',hex(SIZE),str(backup))
    dump=backup.read_bytes()
    if len(dump)!=SIZE: stop('Niepelna kopia — bez zapisu')
    backup.with_suffix('.sha256').write_text(hashlib.sha256(dump).hexdigest()+'\n')
    device_table=table(dump[0x8000:0x9000])
    if device_table!=table(pt.read_bytes()): stop('Tablica partycji kompilacji nie zgadza sie z urzadzeniem. Bez zapisu.')
    app=selected(device_table,dump)
    _,_,addr,size,name,flags=app
    if flags!=0 or len(image)>size or dump[addr]!=0xe9:
        stop('Niepoprawna lub szyfrowana partycja aplikacji — bez zapisu')
    print(f'Kopia: {backup}\nPartycja: {name} @ {addr:#x}\nSHA256: {hashlib.sha256(image).hexdigest()}',flush=True)
    run('write_flash',hex(addr),str(fw))
    run('verify_flash',hex(addr),str(fw),after='hard_reset')
    print('Wgrano i zweryfikowano aplikacje po USB. NVS, SPIFFS, bootloader i drugi slot pozostaly bez zmian.',flush=True)

if __name__=='__main__': main()
