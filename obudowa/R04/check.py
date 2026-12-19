import trimesh,numpy as np,json,itertools,math
L=lambda n:trimesh.load('asm_%s.stl'%n)
lay=json.load(open('layout.json'))
B=trimesh.creation.box
def bx(x0,x1,y0,y1,z0,z1):
    m=B([x1-x0,y1-y0,z1-z0]); m.apply_translation([(x0+x1)/2,(y0+y1)/2,(z0+z1)/2]); return m
def cy(c,r,p0,p1):
    p0,p1=np.array(p0,float),np.array(p1,float); v=p1-p0; h=np.linalg.norm(v)
    m=trimesh.creation.cylinder(radius=r,height=h,sections=40)
    T=trimesh.geometry.align_vectors([0,0,1],v/h); m.apply_transform(T); m.apply_translation((p0+p1)/2); return m
f=trimesh.load('druk/06_Flex_3x21700_R04_czujnik.stl'); b=f.bounds   # koszyk R04: komory +0,5 mm, okno DS18B20
f.apply_translation([-84.4-b[0][0],-45.7-b[0][1],10.5-b[0][2]]); f.export('asm_flex.stl')
# ogniwa 21700: komory koszyka 21,4 x 69 mm (zmierzone na STL), leza na dnie (z 12,5)
cells=[cy(None,10.7,[-71.5,yc,23.2],[-1.5,yc,23.2]) for yc in (-32.76,-8.0,16.76)]   # komory koszyka 21,4 mm, dno z 12,5
trimesh.util.concatenate(cells).export('asm_cells.stl')
def station(st,parts):
    x,y,r=st; a=math.radians(r); T=np.eye(4); T[:2,:2]=[[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]]; T[0,3]=x; T[1,3]=y
    m=trimesh.util.concatenate(parts); m.apply_transform(T); return m
stations=[(-30,-79,180),(25,-79,180),(75,-79,180),(-75,79,0),(-25,79,0),(30,79,0),(-100,-35,90)]
Au,Av=lay['Au'],lay['Av']; P=lay['P']; BW=lay['BW']
# os dzwigni M3x16 (leb DIN912 fi5,5x3 przy uchu 1), os kablaka M3x30 (leb na zewnatrz ramienia)
axle=[cy(None,2.75,[-10.4,Au,Av],[-7.4,Au,Av]),cy(None,1.5,[-7.4,Au,Av],[8.6,Au,Av])]
pin=[cy(None,2.75,[-BW-6,P[0],P[1]],[-BW-3,P[0],P[1]]),cy(None,1.5,[-BW-3,P[0],P[1]],[-BW-3+30,P[0],P[1]])]
parts={
 'E22P':bx(-79.25,-40.75,42.65,66.65,13,16.6),'IPEXwtyk':cy(None,1.4,[-76.5,63.5,16.6],[-76.5,63.5,19.4]),
 'INAboard':bx(56.5-19.15,56.5+19.15,4-17.15,4+17.15,18.3,19.9),
 'LADboard':bx(53.5-20,53.5+20,-46.5-22.5,-46.5+22.5,18.5,28.6),
 'ESPboard':bx(16-31.75,16+31.75,51.5-14,51.5+14,28.6,33.3),'ESPpins1':bx(16-29,16+29,38.8-1.3,38.8+1.3,22.5,28.5),'ESPpins3':bx(16-29,16+29,64.2-1.3,64.2+1.3,22.5,28.5),
 'Nin':cy(None,11,[-71,-72,26],[-71,-54,26]),
 'SMAin':trimesh.util.concatenate([cy(None,4.6,[56,76,24],[56,73,24]),cy(None,3,[56,73,24],[56,64,24])]),
 'GLin':trimesh.util.concatenate([cy(None,10.4,[74,76,24],[74,71,24]),cy(None,4,[74,71,24],[74,62,24])]),
 'USBplug':bx(47.75,75,45.5,57.5,28.6,35),
 'srubaMasy':cy(None,3.2,[-31.6,lay['GH'][0],lay['GH'][1]],[-24.0,lay['GH'][0],lay['GH'][1]]),
 # DS18B20 TO-92 w oknie przegrody miedzy ogniwem 1 i 2 (koszyk x 35,4 -> korpus -36,19; przegroda y -20,38)
 'DS18B20':bx(-36.19-2.3,-36.19+2.3,-20.38-1.85,-20.38+1.85,20.7,25.7),
 'DS18B20nozki':bx(-36.19-1.4,-36.19+1.4,-20.38-0.3,-20.38+0.3,25.7,30.2),
}
# przewod czujnika (2 zyly w koszulce, fi 2): rowek nad przegroda -> koniec koszyka -> nad ogniwami 2 i 3 -> K9 -> J1-5
troute=[(-36.19,-20.38,30.4),(-4,-20.38,30.4),(-4,-20.38,35.1),(-4,31.4,35.1),(-4,31.4,6),(-4,37.0,6),(-1.78,38.8,6),(-1.78,38.8,21.5)]
parts['przewodDS']=trimesh.boolean.union([cy(None,1.0,troute[i],troute[i+1]) for i in range(len(troute)-1)]+[trimesh.creation.icosphere(2,1.0).apply_translation(p) for p in troute[1:-1]],engine='manifold')
# lby srub tacek M3x8 (fi5,5x3) i M2x6 INA (fi3,8x1,6)
heads=[]
for k,v in lay['posts'].items():
    z0=13.0 if k=='RF' else 13.5
    heads+=[cy(None,2.75,[x,y,z0],[x,y,z0+3]) for x,y in v]
heads+=[cy(None,1.9,[56.5+hx,4+hy,19.9],[56.5+hx,4+hy,21.5]) for hx,hy in [(-16.98,-3.57),(16.27,-2.61),(-16.98,14.26)]]
parts['lbySrub']=trimesh.util.concatenate(heads)
# opaski koszyka 4,8 mm (pod mostkami, przez przerwy w ogranicznikach, nad ogniwami)
ties=[]
for xc in (-50,-12):
    ties+=[bx(xc-2.4,xc+2.4,-47.0,31.0,4.45,5.75),bx(xc-2.4,xc+2.4,-47.0,-45.75,4.45,35.6),bx(xc-2.4,xc+2.4,29.75,31.0,4.45,35.6),bx(xc-2.4,xc+2.4,-47.0,31.0,34.3,35.6)]
parts['opaski']=trimesh.boolean.union(ties,engine='manifold')
route=[(-71,-56,26),(-71,-51,26),(-77,-46,31),(-84,-42,33.6),(-91.3,-34,30),(-91.3,40,26),(-91.3,58,20),(-84,63,19.5),(-77,65,19.5)]
parts['coax868']=trimesh.util.concatenate([cy(None,0.95,route[i],route[i+1]) for i in range(len(route)-1)])
for i,st in enumerate(stations): parts['sruby%d'%i]=station(st,axle+pin)
for n,m in parts.items(): m.export('asm_x_%s.stl'%n)
EXPECT={('DS18B20','cells'),('lbySrub','esp'),('lbySrub','ina'),('lbySrub','lad')}   # leb lezy na tacce/plytce
if __name__=='__main__':
    P_={n:L(n) for n in ['body','lid','tray','esp','ina','lad','alA','alB','alC','flex','cells']}
    P_.update({n:L('x_'+n) for n in parts})
    for i in range(7): P_['lever%d'%i]=L('lever%d'%i); P_['bail%d'%i]=L('bail%d'%i)
    names=list(P_); bad=[]
    for a,c in itertools.combinations(names,2):
        A,C=P_[a],P_[c]
        if (A.bounds[0]>C.bounds[1]).any() or (C.bounds[0]>A.bounds[1]).any(): continue
        try: v=A.intersection(C,engine='manifold').volume
        except Exception as e: v=-1
        if abs(v)>0.02: bad.append((a,c,round(v,2)))
    for x in bad: print(x)
    print('pary sprawdzone:',len(names)*(len(names)-1)//2)
