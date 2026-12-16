"""Private line-oriented interface between AppKit and the existing updater."""
import sys, json, time, re, ipaddress
from pathlib import Path
import ota_mac as ota

image_sha='912f4e97488411d9b65e6ec6b6f1a12460672aa91b5f14b9f5f7045fce958e18'
def event(kind,text='',**data):
    print(json.dumps(dict(kind=kind,text=text,**data)),flush=True)
def receive():
    line=sys.stdin.readline()
    if not line:raise EOFError
    return json.loads(line)

def ui(*parts,**opts):
    msg=' '.join(map(str,parts)).strip()
    if msg.startswith('Potwierdzono '):
        event('progress',msg,value=int(msg.split()[1]))
    elif msg.startswith('Gotowe.'):
        event('done','Potwierdzono nowy obraz, zmianę partycji i gotowość radia.',version=ota.VERSION)
    elif msg:
        event('log',msg)
ota.print=ui

def wait_link(roof,timeout=900):
    start=time.monotonic()
    hits=0
    while time.monotonic()-start<timeout:
        before=time.monotonic()
        try:
            r=roof.raw('/boot')
            if r.status_code!=403:raise ota.Stop('Nie rozpoznano panelu stacji. Sprawdź adres z svc status.')
            delta=time.monotonic()-before
            hits=hits+1 if delta<=10 else 0
            status=f'Odpowiedź po {delta:.1f} s. Odpowiedzi do 10 s z rzędu {hits}/3.'
        except ota.Lost:
            hits=0
            status='Stacja jest niedostępna przez Wi-Fi. Automatycznie ponawiam połączenie.'
        if hits>=3:return
        left=max(0,int(timeout-time.monotonic()+start))
        event('log',status+f' Czekam jeszcze {left} s.')
        time.sleep(min(left,2 if hits else 6))
    raise ota.Stop('Brak stabilnego połączenia. Sprawdź adres przez svc status. Nie wysłano pliku.')

def update(roof,data,elf):
    wait_link(roof)
    event('password','Panel odpowiada. Zamknij karty panelu i wpisz hasło WWW użytkownika admin.')
    cmd=receive()
    if cmd.get('action')!='login' or not cmd.get('password'):return
    roof.authorize(cmd.pop('password'))
    old=ota.retry('Odczyt wersji',roof.boot)
    event('version','Odczytano wersję z ESP.',version=old.version)
    if old.elf==elf:
        if old.state=='ready':
            event('done','Na dachu już działa ten sam obraz. Nie trzeba go wgrywać.',version=old.version)
            return
        raise ota.Stop('Stacja ma już ten obraz, ale radio nie potwierdziło gotowości.')
    if old.version not in ('6.6-rc6H','6.6-rc6H1','6.6-rc6H2','6.6-rc6H3','6.6-rc6H4'):
        raise ota.Stop('Wersja spoza listy obsługiwanych aktualizacji. Wgrywanie zablokowane.')
    if old.state!='ready':raise ota.Stop('Radio nie potwierdziło gotowości. Sprawdź stan stacji.')
    event('confirm','Wersja sprawdzona. Po wgraniu stacja uruchomi się ponownie.',size=len(data))
    if receive()!={'action':'install'}:return
    event('log','Sprawdzam połączenie przed zapisem…')
    current=ota.retry('Ponowne sprawdzenie wersji',roof.boot)
    if current!=old:raise ota.Stop('Stan stacji zmienił się. Ponownie odczytaj wersję.')
    ota.transfer(roof,data,image_sha)
    event('log','Sprawdzam rozruch i gotowość radia. Może to potrwać do 3 minut.')
    ota.verify(roof,old,elf)

def run():
    data=Path(__file__).with_name('firmware.bin').read_bytes()
    elf=ota.check_image(data,image_sha)
    addr=ipaddress.IPv4Address(sys.argv[1])
    if not any(addr in ipaddress.ip_network(n) for n in ('192.168.0.0/16','10.0.0.0/8','172.16.0.0/12')):
        raise ota.Stop('Użyj lokalnego adresu IPv4 dachu.')
    update(ota.Roof('http://'+str(addr)),data,elf)

if __name__=='__main__':
    try: run()
    except ota.Stop as e:event('error',str(e))
    except ValueError:event('error','Sprawdź adres IP stacji.')
    except (KeyboardInterrupt,EOFError,BrokenPipeError):pass
    except Exception:event('error','Błąd aktualizatora. Sprawdź stan dachu przed ponowieniem.')
