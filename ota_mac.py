#!/usr/bin/python3
"""Build a self-contained macOS launcher with python3 ota_mac.py --pack APP.bin OUT.command."""
import base64, getpass, hashlib, ipaddress, re, sys, time, warnings, zlib
from pathlib import Path
from typing import NamedTuple
with warnings.catch_warnings():
    warnings.filterwarnings('ignore', message='urllib3 v2 only supports OpenSSL.*')
    try:
        import requests
    except ImportError:
        import os
        other=Path.home()/'Heltec-Instalacja/venv/bin/python'
        if not other.is_file() or sys.executable==str(other):
            raise SystemExit('Brak modułu requests dla Pythona. Nic nie wykonano.')
        os.execv(str(other),[str(other)]+sys.argv)
    from requests.auth import HTTPDigestAuth

SHA = ''
IMAGE = b''
STEP = 1536
VERSION = '6.6-rc14'

class Stop(Exception):
    pass

class Lost(Exception):
    pass

class Restarted(Exception):
    pass

class Boot(NamedTuple):
    version: str
    nonce: str
    elf: str
    state: str
    slot: int

def check_image(data, sha):
    if (hashlib.sha256(data).hexdigest()!=sha or not 288<=len(data)<=1310720 or
            data[0]!=233 or data[12:14]!=bytes([5,0]) or data[32:36]!=bytes.fromhex('3254cdab')
            or data[23]!=1 or hashlib.sha256(data[:-32]).digest()!=data[-32:]
            or b'SQ6RT Solar' not in data or b'E22P OK' not in data or VERSION.encode() not in data):
        raise Stop('Błędny plik lub suma kontrolna aplikacji rc14.')
    return data[176:208].hex()

def pack(src, dst):
    data=Path(src).read_bytes()
    sha=hashlib.sha256(data).hexdigest()
    check_image(data,sha)
    script=Path(__file__).read_text().replace("SHA = ''","SHA = "+repr(sha),1)
    payload=base64.encodebytes(zlib.compress(data,9)).decode()
    script=script.replace("IMAGE = b''",'IMAGE = b"""\n'+payload+'"""',1)
    Path(dst).write_text(script)
    Path(dst).chmod(0o755)
    print('rc14 SHA-256',sha)

def retry(label, call):
    until=time.monotonic()+150
    for n in range(32):
        try:
            return call()
        except Lost:
            if n==31 or time.monotonic()>=until:
                raise Stop(label+' — brak odpowiedzi. Sprawdź adres przez svc status i po powrocie Wi-Fi ponów próbę.')
            print(f'\n{label} — czekam na Wi-Fi. Próba {n+2}.')
            time.sleep(min(5,n+1))

class Roof:
    def __init__(self, base):
        self.base=base
        self.started=None
        self.logins=0
        self.http=requests.Session()
        self.http.trust_env=False
        self.http.headers.update({'Connection':'close','Cache-Control':'no-store'})
    def raw(self,path,body=None):
        headers={} if body is None else {'Content-Type':'text/plain','X-SQ6RT':'1'}
        try:
            r=self.http.request('GET' if body is None else 'POST',self.base+path,
                                headers=headers,data=body,allow_redirects=False,timeout=(12,22 if 'finish=' in path else 12))
        except requests.RequestException:
            raise Lost()
        if r.status_code in (408,429) or 500<=r.status_code<600:
            raise Lost()
        return r
    def login(self):
        # Arduino WebServer on rc6H2 only supports Digest here with GET.
        r=self.raw('/')
        if r.status_code!=200 or not r.history or r.history[0].status_code!=401:
            raise Stop('Logowanie do panelu nie powiodło się. Sprawdź adres i hasło WWW.')
    def authorize(self, password):
        # Retry transport loss, never retry a rejected password.
        def start():
            self.http.auth=HTTPDigestAuth('admin',password)
            self.login()
        retry('Logowanie do panelu',start)
    def call(self,path,body=None):
        r=self.raw(path,body)
        for _ in range(3):
            if r.status_code not in (401,403) or not self.http.auth:
                break
            # Another browser tab or a reboot replaced the only login challenge of
            # the panel. The refused request was not processed, so repeat it.
            self.logins+=1
            if self.logins>60:
                raise Stop('Inne urządzenie stale otwiera panel. Zamknij panel w telefonie i na innych komputerach.')
            self.http.auth=HTTPDigestAuth('admin',self.http.auth.password)
            self.login()
            if path!='/boot' and self.started:
                now=self.boot()
                if now.nonce!=self.started:
                    raise Restarted()
            r=self.raw(path,body)
        if r.status_code==409:
            raise Stop('Stacja odmówiła kontynuacji (409). Sprawdź rozruch i sesję OTA. Inna sesja wygasa po 5 min bezczynności.')
        if r.status_code in (401,403):
            raise Stop('Logowanie wygasło. Zamknij karty panelu i uruchom aktualizator ponownie.')
        if r.status_code!=200:
            raise Stop(f'Stacja odrzuciła żądanie {path.split("?")[0]} (HTTP {r.status_code}).')
        return r.content.decode('utf-8','replace').strip()
    def boot(self):
        fields=self.call('/boot').split('|')
        if (len(fields)!=7 or not re.fullmatch(r'6\.6-rc[0-9]+(H[0-9]*)?',fields[0])
            or not re.fullmatch('[a-f0-9]{8}',fields[1]) or not re.fullmatch('[a-f0-9]{64}',fields[2])
            or fields[3] not in ('ready','checking','pending','fault') or fields[5] not in ('16','17')):
            raise Stop('Nie rozpoznano odpowiedzi SolarMesh. Sprawdź adres dachu.')
        return Boot(*fields[:4],int(fields[5]))

def transfer(roof,data,sha):
    for n in range(4):
        try:
            return send(roof,data,sha)
        except Restarted:
            if n==3:
                raise Stop('Stacja zrestartowała się 4 razy w trakcie zapisu. Sprawdź zasilanie i akumulator. Działa na niej poprzednia wersja.')
            print('\nStacja zrestartowała się w trakcie zapisu. Zaczynam zapis od początku.')
            time.sleep(20)
            now=retry('Odczyt stacji po restarcie',roof.boot)
            roof.started=now.nonce

def send(roof,data,sha):
    total=len(data)
    sid=None
    def position():
        nonlocal sid
        reply=roof.call('/ota/start?len='+str(total),sha)
        if not re.fullmatch(r'[1-9][0-9]{0,9}\|[0-9]{1,7}',reply):
            raise Stop('Nieprawidłowa odpowiedź o pozycji zapisu.')
        key,pos=map(int,reply.split('|'))
        if (sid is not None and key!=sid) or key>4294967295 or pos>total or (pos!=total and pos%STEP):
            raise Stop('Sesja lub pozycja zapisu zmieniła się. Sprawdź stan stacji.')
        sid=key
        return pos
    def reset():
        # A lost answer may hide a reboot. Only a changed boot id proves it.
        started=getattr(roof,'started',None)
        return started and retry('Odczyt stacji',roof.boot).nonce!=started
    i=retry('Otwarcie sesji OTA',position)
    fails=0
    while i<total:
        end=min(total,i+STEP)
        try:
            ack=roof.call(f'/ota?sid={sid}&pos={i}',base64.b64encode(data[i:end]))
            if ack!=str(end):
                raise Stop('Stacja odesłała nieprawidłowe potwierdzenie bloku.')
        except Lost:
            print(f'\nUtracono odpowiedź. Sprawdzam pozycję zapisu po {i} B.')
            time.sleep(1)
            if reset():
                raise Restarted()
            pos=retry('Odczyt pozycji',position)
            if pos==i:
                fails+=1
                if fails>=6:
                    raise Stop('Brak postępu. Po odzyskaniu Wi-Fi uruchom ponownie ten sam aktualizator.')
                continue
            if pos!=end:
                raise Stop('Niespójna pozycja zapisu. Sprawdź stan OTA.')
        i=end
        fails=0
        print(f'\rPotwierdzono {i} / {total} B  ({100*i/total:.1f}%)',end='',flush=True)
    print('\nKontrola obrazu i restart. Nie odłączaj zasilania.')
    try:
        result=roof.call(f'/ota?sid={sid}&pos={total}&finish=1','done')
        if re.fullmatch(r'OK\|[0-9]+',result):
            return True
    except Lost:
        pass
    print('Brak potwierdzenia końcowego. Sprawdzam rozruch bez ponawiania zapisu.')
    return False

def verify(roof,old,elf):
    deadline=time.monotonic()+180
    time.sleep(6)
    while time.monotonic()<deadline:
        try:
            b=roof.boot()
            if b.nonce!=old.nonce:
                if b.slot==old.slot or b.elf!=elf or b.version!=VERSION:
                    raise Stop('Uruchomił się inny obraz lub poprzednia partycja. Sprawdź stan dachu.')
                if b.state=='fault':
                    raise Stop('rc14 wystartował, ale stacja zgłasza błąd radia.')
                if b.state=='ready':
                    print('Gotowe. Potwierdzono rc14, nową partycję i gotowość radia.')
                    return
        except Lost:
            pass
        time.sleep(3)
    raise Stop('Brak potwierdzenia rozruchu. Sprawdź svc status i adres. Po powrocie Wi-Fi ponownie uruchom program, by sprawdzić wersję.')

def connectivity(roof,wait=300):
    print('Sprawdzam połączenie. Czekam na 3 kolejne odpowiedzi do 3,5 s każda.')
    print('Przez około 5 min ponawiam sam test. Ctrl+C przerywa oczekiwanie.')
    deadline=time.monotonic()+wait
    consecutive=0
    count=0
    while time.monotonic()<deadline:
        count+=1
        start=time.monotonic()
        try:
            if roof.raw('/boot').status_code!=403:
                raise Stop('Nie rozpoznano panelu stacji. Sprawdź adres.')
            elapsed=time.monotonic()-start
            consecutive=consecutive+1 if elapsed<=3.5 else 0
            status=f'odpowiedź w {elapsed:.2f} s'
        except Lost:
            status='brak odpowiedzi'
            consecutive=0
        print(f'Próba {count} · {status} · seria {consecutive}/3',flush=True)
        if consecutive>=3:
            print('Test połączenia zakończony. Można sprawdzić wersję stacji.')
            return
        left=deadline-time.monotonic()
        if left<=0:
            break
        time.sleep(min(left,2 if consecutive else 6))
    raise Stop('Brak stabilnego połączenia z panelem. Nie rozpoczęto zapisu. Sprawdź svc status i sieć dachu.')

def run():
    data=zlib.decompress(base64.b64decode(IMAGE))
    elf=check_image(data,SHA)
    print('SolarMesh rc14 · SQ6RT C3 E22P · przez Wi-Fi\nZamknij karty panelu na czas aktualizacji. Użyj zaufanej sieci lokalnej.')
    ip=ipaddress.IPv4Address(input('Adres IP z svc status [192.168.0.111] → ').strip() or '192.168.0.111')
    if not any(ip in ipaddress.ip_network(n) for n in ('192.168.0.0/16','10.0.0.0/8','172.16.0.0/12')):
        raise Stop('Wymagany jest lokalny adres IPv4 stacji.')
    roof=Roof('http://'+str(ip))
    connectivity(roof)
    if not sys.stdin.isatty():
        raise Stop('Otwórz aktualizator w Terminalu.')
    print('Nie otwieraj panelu w przeglądarce ani w telefonie do końca aktualizacji.')
    roof.authorize(getpass.getpass('Hasło WWW użytkownika admin (ukryte) → '))
    old=retry('Odczyt wersji',roof.boot)
    print('Na stacji',old.version,'·',old.state)
    if old.elf==elf:
        print('rc14 jest już uruchomiony. Bez ponownego zapisu.' if old.state=='ready' else 'Obraz rc14 działa, ale radio nie potwierdziło gotowości. Sprawdź stan stacji.')
        return
    if old.state!='ready' or not re.match(r'6\.6-rc\d',old.version):
        raise Stop('Nie rozpoczęto zapisu. Sprawdź gotowość i wersję stacji.')
    print('Obraz',VERSION,'· SHA-256',SHA)
    if input('Wgrać rc14 na '+str(ip)+' i uruchomić stację ponownie? Wpisz TAK → ').strip()!='TAK':
        print('Anulowano przed zapisem.')
        return
    roof.started=old.nonce
    transfer(roof,data,SHA)
    verify(roof,old,elf)

if __name__=='__main__':
    if not SHA and len(sys.argv)==4 and sys.argv[1]=='--pack':
        pack(*sys.argv[2:])
    elif SHA:
        try:
            run()
        except (Stop,ValueError,zlib.error) as error:
            print('\n'+str(error))
        except (KeyboardInterrupt,EOFError):
            print('\nPrzerwano. Przed kolejną próbą sprawdź stan stacji.')
        if sys.stdin.isatty():
            try:
                input('\nEnter zamyka okno.')
            except (KeyboardInterrupt,EOFError):
                pass
