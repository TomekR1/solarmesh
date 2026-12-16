"""Pack only the application and matching partition reference, no device data."""
import pathlib,hashlib
from flash_usb import application,table,BUILD,ROOT
src=ROOT/'.pio/build/SQ6RT_C3_E22P'
image=(src/'firmware.bin').read_bytes()
pt=(src/'partitions.bin').read_bytes()
slots=[e[3] for e in table(pt) if e[0]==0 and e[1] in (16,17)]
if len(slots)!=2 or len(image)>min(slots) or application(image)!=image:
    raise SystemExit('Invalid application or slot layout')
BUILD.mkdir(exist_ok=True)
for name,data in [('SolarMesh-6.6-rc6-app.bin',image),('partitions.bin',pt)]:
    (BUILD/name).write_bytes(data)
    (BUILD/(name+'.sha256')).write_text(hashlib.sha256(data).hexdigest()+'  '+name+'\n')
    print(name,len(data),hashlib.sha256(data).hexdigest())
