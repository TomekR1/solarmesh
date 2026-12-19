"""Koszyk 3x21700 Flex (enif, Thingiverse 456900, plik uzytkownika z R03) -> wersja R04:
komory szersze o 0,5 mm, dluzsze o 0,5 mm (mniejszy docisk sprezyny przy wkladaniu),
okno na DS18B20 TO-92 w przegrodzie miedzy ogniwem 1 i 2 + szczelina na nozki."""
import trimesh,numpy as np,sys
B=trimesh.creation.box
def bx(x0,x1,y0,y1,z0,z1):
    b=B([x1-x0,y1-y0,z1-z0]); b.apply_translation([(x0+x1)/2,(y0+y1)/2,(z0+z1)/2]); return b
m=trimesh.load(sys.argv[1] if len(sys.argv)>1 else 'flex_orig.stl')
assert m.is_watertight
W=10.95; XS=35.4; DL=0.5; XC=50.0
cuts=[]
for yc in (0.0,24.76,49.52):
    cuts.append(bx(1.6,69.8,yc-W,yc+W,2.05,25))              # sciany komory: -0,25 mm z kazdej strony
    for s in (-1,1):
        y0,y1=sorted((yc+s*10.69,yc+s*W)); cuts.append(bx(-0.3,1.6,y0,y1,2.05,25))
cuts.append(bx(XS-2.7,XS+2.7,10.5,14.3,9.7,15.9))   # okno TO-92 (5,4 x 6,2) w przegrodzie 1-2, na wysokosci osi ogniw
cuts.append(bx(XS-1.7,XS+1.7,10.5,14.3,15.8,25))    # szczelina 3,4 mm na nozki do gory
m=m.difference(trimesh.boolean.union(cuts,engine='manifold'),engine='manifold')
b=m.bounds
p1=m.intersection(bx(b[0][0]-1,XC,b[0][1]-1,b[1][1]+1,-1,30),engine='manifold')
p2=m.intersection(bx(XC,b[1][0]+1,b[0][1]-1,b[1][1]+1,-1,30),engine='manifold'); p2.apply_translation([DL,0,0])
sl=m.intersection(bx(XC-0.5,XC+0.5,b[0][1]-1,b[1][1]+1,-1,30),engine='manifold'); sl.apply_translation([DL/2,0,0])
m=trimesh.boolean.union([p1,p2,sl],engine='manifold')
assert m.is_watertight and len(m.split(only_watertight=False))==1
m.export('06_Flex_3x21700_R04_czujnik.stl')
print('ok',np.round(m.bounds,3),'%.0f mm3'%m.volume)
