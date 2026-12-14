from pathlib import Path
import gzip
root=Path(__file__).parent/'variants/sq6rt'
data=gzip.compress((root/'panel.html').read_bytes(),compresslevel=9,mtime=0)
(root/'Panel.h').write_text('#pragma once\nstatic const unsigned char panel[] PROGMEM = {\n'+'\n'.join(','.join(map(str,data[i:i+32]))+',' for i in range(0,len(data),32))+'\n};\n')
