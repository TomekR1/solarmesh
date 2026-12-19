#!/usr/bin/env python3
"""One-file USB installer for the R04 board (ESP32-S3): python3 pack_usb_s3.py MERGED.bin OUT.command"""
import base64,hashlib,io,sys,tarfile
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import flash_usb_s3
image=Path(sys.argv[1]).read_bytes()
flash_usb_s3.merged(image)
buf=io.BytesIO()
with tarfile.open(fileobj=buf,mode='w:gz') as tar:
    def add(name,data,mode=0o600):
        info=tarfile.TarInfo(name);info.size=len(data);info.mode=mode;tar.addfile(info,io.BytesIO(data))
    for name in ('flash_usb.py','flash_usb_s3.py'):
        add(name,(root/name).read_bytes())
    add('Wgraj-USB.command',(root/'Wgraj-USB.command').read_bytes(),0o700)
    add('firmware/'+flash_usb_s3.NAME,image)
    add('firmware/'+flash_usb_s3.NAME+'.sha256',(hashlib.sha256(image).hexdigest()+'\n').encode())
head="""#!/bin/bash
# SolarMesh rc25 dla SQ6RT Solar R04 (ESP32-S3 N16R8) przez USB. Najpierw kopia 16 MB, zapis po wpisaniu TAK.
# Nowa plytka: pelny obraz od 0x0. Plytka z SolarMesh: sama aplikacja, ustawienia i klucze zostaja.
set -uo pipefail
TMP="$(mktemp -d "${TMPDIR:-/tmp}/solar.XXXXXX")" || exit 1
trap 'rm -rf "$TMP"' EXIT
export PYTHONDONTWRITEBYTECODE=1 SOLAR_TOOL=flash_usb_s3.py
sed '1,/^__DANE__$/d' "$0" | /usr/bin/base64 -d 2>/dev/null | tar -xzf - -C "$TMP" || { echo 'Plik uszkodzony. Pobierz go ponownie.'; exit 1; }
bash "$TMP/Wgraj-USB.command" "$@"
code=$?
[ "$code" = 0 ] && echo 'KONIEC. Mozesz zamknac to okno.' || echo 'PRZERWANO. Przeslij tresc tego okna.'
exit $code
__DANE__
"""
out=Path(sys.argv[2])
out.write_text(head+base64.encodebytes(buf.getvalue()).decode())
out.chmod(0o755)
