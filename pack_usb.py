#!/usr/bin/env python3
"""One-file USB updater: python3 pack_usb.py APP.bin PARTITIONS.bin OUT.command"""
import base64,hashlib,io,sys,tarfile
from pathlib import Path
root=Path(__file__).resolve().parent
app,pt=Path(sys.argv[1]).read_bytes(),Path(sys.argv[2]).read_bytes()
NAME='SolarMesh-6.6-rc19-app.bin'
buf=io.BytesIO()
with tarfile.open(fileobj=buf,mode='w:gz') as tar:
    def add(name,data,mode=0o600):
        info=tarfile.TarInfo(name);info.size=len(data);info.mode=mode;tar.addfile(info,io.BytesIO(data))
    add('flash_usb.py',(root/'flash_usb.py').read_bytes())
    add('Wgraj-USB.command',(root/'Wgraj-USB.command').read_bytes(),0o700)
    for name,data in ((NAME,app),('partitions.bin',pt)):
        add('firmware/'+name,data)
        add('firmware/'+name+'.sha256',(hashlib.sha256(data).hexdigest()+'\n').encode())
head="""#!/bin/bash
# SolarMesh rc19 dla SQ6RT Solar (ESP32-C3) przez USB. Najpierw kopia 4 MB, zapis po wpisaniu TAK.
# Zapisuje tylko aplikacje. Klucze, hasla i ustawienia zostaja.
set -uo pipefail
TMP="$(mktemp -d "${TMPDIR:-/tmp}/solar.XXXXXX")" || exit 1
trap 'rm -rf "$TMP"' EXIT
export PYTHONDONTWRITEBYTECODE=1
sed '1,/^__DANE__$/d' "$0" | /usr/bin/base64 -d 2>/dev/null | tar -xzf - -C "$TMP" || { echo 'Plik uszkodzony. Pobierz go ponownie.'; exit 1; }
bash "$TMP/Wgraj-USB.command" "$@"
code=$?
[ "$code" = 0 ] && echo 'KONIEC. Mozesz zamknac to okno.' || echo 'PRZERWANO. Przeslij tresc tego okna.'
exit $code
__DANE__
"""
out=Path(sys.argv[3])
out.write_text(head+base64.encodebytes(buf.getvalue()).decode())
out.chmod(0o755)
