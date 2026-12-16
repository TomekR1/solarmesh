from pathlib import Path
import gzip
root=Path(__file__).parent/'variants/sq6rt'
import subprocess
raw=subprocess.check_output(['node','small.cjs'],cwd=root.parent.parent)
try:
    from zopfli.gzip import compress
    data=compress(raw,numiterations=12)
except ImportError:
    data=gzip.compress(raw,compresslevel=9,mtime=0)
assert gzip.decompress(data)==raw
(root/'Panel.h').write_text('#pragma once\nstatic const unsigned char panel[] PROGMEM = {\n'+'\n'.join(','.join(map(str,data[i:i+32]))+',' for i in range(0,len(data),32))+'\n};\n')
