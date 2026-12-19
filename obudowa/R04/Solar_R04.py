"""SQ6RT Solar R04 v8, mm, CadQuery.
Obrys, rowek uszczelki, prowadnice siodel i rozstaw krzyzaka jak w R03.
Bez insertow: wszystkie otwory pod wkrety to otwory pilotowe.
Uklad pod katem WCz: antena (gniazdo N) u gory, wszystko co czule (ESP, INA, E22P) na dole,
akumulator (element bierny) najblizej anteny. Wspolrzedne korpusu: y=-79 to gorna sciana (N),
x=+100 to sciana masztu."""
from pathlib import Path
import math, json, cadquery as cq
from shapely.geometry import Point, Polygon, box as sbox
from shapely.ops import unary_union
out=Path(__file__).resolve().parent; stl=out/'druk'; stl.mkdir(exist_ok=True)
V=cq.Vector
def box(x,y,z,w,h,t,r=0):
    a=cq.Workplane('XY').box(w,h,t,centered=(True,True,False))
    if r: a=a.edges('|Z').fillet(r)
    return a.translate((x,y,z))
def boxc(x0,x1,y0,y1,z0,z1):
    x0,x1=sorted((x0,x1)); y0,y1=sorted((y0,y1)); return box((x0+x1)/2,(y0+y1)/2,z0,x1-x0,y1-y0,z1-z0)
def cyl(x,y,z,d,t): return cq.Workplane('XY').circle(d/2).extrude(t).translate((x,y,z))
def hcyl(p,d,length,axis): return cq.Workplane('XY').add(cq.Solid.makeCylinder(d/2,length,V(*p),V(*axis)))
def ring(w,h,r,z,t,b): return box(0,0,z,w,h,t,r).cut(box(0,0,z-.2,w-2*b,h-2*b,t+.4,r-b))
def prof(pts,x0,t): return cq.Workplane('YZ',origin=(x0,0,0)).polyline(pts).close().extrude(t)
def disc(y,z,r,x0,t): return cq.Workplane('YZ',origin=(x0,0,0)).center(y,z).circle(r).extrude(t)
def ok(p,n):
    assert len(p.solids().vals())==1 and p.val().isValid(),n
def export(p,name,printable=True):
    ok(p,name); cq.exporters.export(p,str(stl/(name+'.stl')),tolerance=.025,angularTolerance=.09)
def asm(p,name): cq.exporters.export(p,str(out/('asm_'+name+'.stl')),tolerance=.05,angularTolerance=.2)
W,H,Z,floor=200,158,45,4.4
P3,C3=2.6,3.4          # M3: otwor pilotowy (wkret sam robi gwint) / przelotowy
RIBTOP=9.9             # korytka: wysokosc scianek (pod tackami, ktore zaczynaja sie na z=10.5)
# =============== ZAMEK DZWIGNIOWY (kanon: X wzdluz sciany, Y na zewnatrz, Z w gore)
Au,Av=7.5,30.0; a=8.0; th=math.radians(7); Lh=24
d=(-math.sin(th),-math.cos(th)); pp=(math.cos(th),-math.sin(th))
P=(Au+a*d[0],Av+a*d[1]); C=(Au,51.3)
dist=math.hypot(C[0]-P[0],C[1]-P[1]); Lb=dist-0.3
ux,uz=(C[0]-P[0])/dist,(C[1]-P[1])/dist; Cb=(P[0]+Lb*ux,P[1]+Lb*uz)
BW=11.0                # wewnetrzna krawedz ramion kablaka (leb M3 osi dzwigni: 7,4..10,4)
CR=2.1                 # promien poprzeczki kablaka (fi 4,2 - 2,3x sztywniejsza niz fi 3,2); rowek w uchu 2,15
LUGC=Av-Au-3.2          # spod ucha: skos 45 st. v=u+LUGC, drukuje sie bez podpor
print('zamek: dlugosc %.2f, kablak %.2f, luz po otwarciu %.2f, odstep sworznia od skosu %.2f'%(
    dist,Lb,dist-math.hypot(a,C[1]-Av),abs(P[1]-P[0]-LUGC)/math.sqrt(2)-1.5))
def lug_poly():
    circ=Point(Au,Av).buffer(4.2,64)
    hull=unary_union([circ,sbox(-1,LUGC-1.5,0.5,Av+6.5)]).convex_hull
    half=Polygon([(-1,-1+LUGC-1),(20,20+LUGC),(20,60),(-1,60)])
    return list(hull.intersection(half).exterior.coords)[:-1]
LUG=lug_poly()
def lugs():
    s=None
    for x0,hole in [(-7.4,C3),(4.4,P3)]:
        f=prof(LUG,x0,3).cut(disc(Au,Av,hole/2,x0-1,5))
        s=f if s is None else s.union(f)
    return s
def lever():
    E=(Au+Lh*d[0],Av+Lh*d[1]); q=lambda o,k:(o[0]+k*pp[0],o[1]+k*pp[1])
    l=prof([q((Au,Av),2.6),q(E,2.6),q(E,-4.6),q((Au,Av),-4.6)],-3.8,7.6)
    l=l.union(disc(Au,Av,5.2,-3.8,7.6)).union(disc(P[0],P[1],4.2,-3.8,7.6)).union(disc(*q(E,-1),3.6,-3.8,7.6))
    l=l.cut(disc(Au,Av,C3/2,-5,10)).cut(disc(P[0],P[1],P3/2,-5,10))
    try: return l.edges('|X').fillet(.5)
    except Exception: return l
def bail():
    b=None; n=(-uz,ux); w=3.3
    for x0 in (-BW-3,BW):
        # krawedz od strony sciany zbiega do promienia poprzeczki: lezy plasko na stole razem z poprzeczka (bez mostu)
        arm=prof([(P[0]+w*n[0],P[1]+w*n[1]),(Cb[0]+CR*n[0],Cb[1]+CR*n[1]),(Cb[0]-w*n[0],Cb[1]-w*n[1]),(P[0]-w*n[0],P[1]-w*n[1])],x0,3)
        arm=arm.union(disc(P[0],P[1],3.3,x0,3))
        b=arm if b is None else b.union(arm)
    b=b.union(disc(Cb[0],Cb[1],CR,-BW-3,2*BW+6))
    return b.cut(disc(P[0],P[1],C3/2,-BW-4,2*BW+8))
def ear():
    return box(0,6.6,45,14.4,9,6,1.5).cut(disc(7.5,51.3,CR+.05,-8,16))
stations=[(-30,-79,180),(25,-79,180),(75,-79,180),(-75,79,0),(-25,79,0),(30,79,0),(-100,-35,90)]
def place(s,st):
    x,y,r=st; return s.rotate((0,0,0),(0,0,1),r).translate((x,y,0))
# =============== POLOZENIA (wspolrzedne korpusu)
NX=-71; SMAX=56; GLX=74
dx,dy=3,-25.4                      # koszyk Flex R03 przesuniety
posts={'RF':[(-85.3,43),(-85.3,66.3)],'ESP':[(-21.5,51.5),(53.5,51.5)],'INA':[(33,4),(80,4)],'LAD':[(25,-46.5),(82,-46.5)]}
feet=[(-20,68),(54,35),(-41,62),(33,-8),(80,16),(25,-68),(82,-28)]
AX=-27; BY=36.8                    # blachy: A pionowa x=-27, B pozioma y=37.5
WIN=(41.5,49.5,20.0)               # okno w blasze A (5V, GND, EN radia): y od-do, gora z
NOTCH=(60,68,20.0)                 # dolne wyciecie w blasze A (SPI)
# korytka: (nazwa, lista scianek x0,x1,y0,y1) - wysokosc RIBTOP
rib=1.2
ribs=[]
def R(x0,x1,y0,y1): ribs.append((x0,x1,y0,y1))
# K1 koncentryk 868 MHz: od gniazda N wzdluz lewej sciany do komory RF
# (koncentryk 868 biegnie szczelina miedzy lewa sciana a koszykiem, przykryta od gory pierscieniem pokrywy)
# K2 zasilanie z dlawika, wzdluz sciany masztu
R(86.8,88.0,-60,60)
# K3 pionowy srodkowy
R(8.4,9.6,-70,-15.2); R(8.4,9.6,-6.8,21.3); R(19,20.2,-70,-24.2); R(19,20.2,-12.8,21.3)
# K4 pod akumulatorem (minus pakietu)
for x0,x1 in [(-84,-53.6),(-46.4,-15.6),(-8.4,8.4)]: R(x0,x1,-15.2,-14); R(x0,x1,-8,-6.8)   # przerwy 7,2 mm na opaski 4,8
# K6 miedzy ladowarka a INA
R(20.2,86.8,-24.2,-23); R(20.2,59.8,-14,-12.8); R(70.2,86.8,-14,-12.8)
# K8 pod INA (5V i GND w dol)
R(59.8,61,-12.8,21.3); R(69,70.2,-12.8,21.3)
# K5 miedzy INA a ESP, K9 przedluzenie do okna w blasze A
R(20.2,59.8,21.3,22.5); R(70.2,86.8,21.3,22.5); R(26,36,30.5,31.5); R(44,86.8,30.5,31.5); R(-23,-6,34.3,35.3); R(-2,8.4,34.3,35.3)   # przerwa x -6..-2: przewod DS18B20 z koszyka do K9; R(-23,-5,38.8,40)
# K7 przewod antenowy Wi-Fi
R(-16,50,65.5,66.7)
# =============== KORPUS
body=box(0,0,0,W,H,Z,14).cut(box(0,0,floor,186,144,Z,7))
body=body.cut(ring(196.4,154.4,12.2,Z-1.9,2.4,3.4))
for st in stations: body=body.union(place(lugs(),st))
body=body.union(box(-104.8,40,0,12,16,36,3)).cut(cyl(-105.7,40,28,3.8,12)).cut(hcyl((-105.7,31,29),4.8,18,(0,1,0)))
def dov(clear,height):
    c=clear
    return cq.Workplane('XY').polyline([(-1,-7.5-c),(12+c,-13.35-1.45*c),(12+c,13.35+1.45*c),(-1,7.5+c)]).close().extrude(height)
runner=dov(0,35).union(box(6.6,0,0,15,34,4.5,1.5)).cut(hcyl((7,-24,21),5.7,48,(0,1,0)))
for y in (-43,43): body=body.union(runner.translate((100,y,0)))
body=body.cut(hcyl((NX,-82,26),16.3,15,(0,1,0))).cut(hcyl((NX,-82,26),30,82-76.5,(0,1,0)))
body=body.cut(hcyl((SMAX,70,24),6.6,12,(0,1,0))).cut(hcyl((GLX,70,24),12.4,12,(0,1,0)))
def tear_pocket(xc,zc,r,ytop,depth,zcap=99):
    # kieszen od srodka sciany y=+72: kolo + daszek 45 st. (druk bez podpor), splaszczony na zcap
    s=math.sqrt(2); wp=lambda: cq.Workplane('XZ',origin=(0,ytop,0))
    c=wp().center(xc,zc).circle(r).extrude(depth)
    rf=wp().polyline([(xc-r/s,zc+r/s),(xc,zc+r*s),(xc+r/s,zc+r/s),(xc,zc)]).close().extrude(depth)
    return c.union(rf).cut(box(xc,ytop-depth/2,zcap,4*r,depth+2,40))
body=body.cut(tear_pocket(SMAX,24,6.0,76,8)).cut(tear_pocket(GLX,24,11.0,76,8,zcap=38))   # zostaje 3 mm (y 76..79)
arms=[(sx*38,sy*38*105.5/90) for sx in (-1,1) for sy in (-1,1)]
for x,y in arms: body=body.union(cyl(x,y,4.2,14,5.3)).cut(cyl(x,y,-.4,P3,8.0))
for x in (-53,-15):
    for y in (-12,48): body=body.union(box(x+dx,y+dy,4.2,14,13,6.3,1).cut(box(x+dx,y+dy,3.9,6.4,16,3.4)))
    for y in (-21.8,57.8):
        for sx in (-1,1): body=body.union(box(x+dx+sx*5,y+dy,4.2,4,3,10.5,.6))   # przerwa 6 mm na opaske
for y in (0,36): body=body.union(box(3.6+dx,y+dy,4.2,3,15,10.5,1))
for y in (-17.2,53.2): body=body.union(box(-88.8+dx,y+dy,4.2,2.8,6,9,1))
for v in posts.values():
    for x,y in v: body=body.union(cyl(x,y,4.2,8,6.3)).cut(cyl(x,y,3.4,P3,7.5))     # 7,1 mm glebokosci, dno zostaje 3,4 mm
for x,y in feet: body=body.union(cyl(x,y,4.2,6,6.3))
for x0,x1,y0,y1 in ribs: body=body.union(boxc(x0-.15,x1+.15,y0-.15,y1+.15,4.2,RIBTOP))
# ekran Al: rowki, slupek naroznikowy, polki pod daszek
g=0.7
cp=box(AX,BY,4.2,7,7,38-4.2,1).cut(boxc(AX-g,AX+g,BY,BY+3.6,4.3,40)).cut(boxc(AX-3.6,AX,BY-g,BY+g,4.3,40))
body=body.union(cp)
for s in (-1,1):
    body=body.union(boxc(AX+s*g,AX+s*(g+1.6),WIN[1],NOTCH[0],4.2,7.2))      # szyny A na dnie (przerwy = okno i dolne wyciecie)
    body=body.union(boxc(AX+s*g,AX+s*(g+2),68.6,72.2,4.2,38))                # rowek A w dolnej scianie
    body=body.union(boxc(-86.5,AX-3.6,BY+s*g,BY+s*(g+1.6),4.2,7.2))          # szyny B
def ledge_x(x0,x1,y_wall,dirn):   # polka wzdluz sciany y=y_wall (dirn +1: polka w strone +y)
    pr=cq.Workplane('YZ',origin=(x0,0,0)).polyline([(y_wall,35-4),(y_wall,38),(y_wall+dirn*4,38),(y_wall+dirn*4,35)]).close().extrude(x1-x0)
    return pr
def ledge_y(y0,y1,x_wall,dirn):
    pr=cq.Workplane('XZ',origin=(0,y1,0)).polyline([(x_wall,35-4),(x_wall,38),(x_wall+dirn*4,38),(x_wall+dirn*4,35)]).close().extrude(y1-y0)
    return pr
# slupek konca blachy B, 3 mm od sciany (przelot koncentryka), polaczony ze sciana mostkiem u gory
pB=box(-88.25,BY,4.2,3.5,6,38-4.2,.6).cut(boxc(-88.8,-86.4,BY-g,BY+g,4.3,40))
br=cq.Workplane('XZ',origin=(0,BY+2.5,0)).polyline([(-93.2,31),(-90,31),(-90,38),(-93.2,38)]).close().extrude(5)
body=body.union(pB).union(br)
body=body.union(ledge_x(-84,-31,72.2,-1)).union(ledge_y(BY+4,58,-93.2,1))
ok(body,'body')
export(body,'01_Korpus_R04'); asm(body,'body'); print('korpus ok')
# =============== POKRYWA
lid=box(0,0,Z,204.8,162.8,6,16.4)
lid=lid.union(ring(204.8,162.8,16.4,41.4,3.7,1.8)).union(ring(184.6,142.6,6.3,39.9,5.2,2.8))
for x in (-65,0,65): lid=lid.union(box(x,0,41.4,2.5,139,3.7))
for x,y in [(-78,48),(-40,48),(-78,64),(-40,64)]: lid=lid.union(cyl(x,y,39.3,6,5.8))
for x in (-65,-25):
    for y in (-32.76,-8.0,16.76): lid=lid.union(cyl(x,y,35.5,8,9.6))     # osie przegrodek koszyka Flex (komory 21,4 mm), 1,6 mm nad ogniwem
for st in stations: lid=lid.union(place(ear(),st))
lid=lid.union(box(-105.5,40,45,13,16,6,3)).cut(cyl(-106,40,44,3.8,8))
ok(lid,'lid'); asm(lid,'lid')
export(lid.rotate((0,0,0),(1,0,0),180).translate((0,0,51)),'02_Pokrywa_R04'); print('pokrywa ok')
lv,bl=lever(),bail()
export(lv.rotate((0,0,0),(0,1,0),90).translate((0,0,3.8)),'11_Dzwignia_x7')
def bail_print(b):   # zwezona krawedz (strona sciany) na stol: ramiona i poprzeczka leza na stole
    n=(-uz,ux); e=(Cb[0]+CR*n[0]-P[0]-3.3*n[0], Cb[1]+CR*n[1]-P[1]-3.3*n[1])
    bp=b.rotate((0,0,0),(1,0,0),180-math.degrees(math.atan2(e[1],e[0]))); bb=bp.val().BoundingBox()
    return bp.translate((0,0,-bb.zmin))
export(bail_print(bl),'12_Kablak_x7')
# wariant o 0,3 mm dluzszy - gdyby zamek domykal sie za ciezko (jak 07B w R03)
Lb0=Lb; Lb=Lb0+0.3; Cb=(P[0]+Lb*ux,P[1]+Lb*uz)
export(bail_print(bail()),'12B_Kablak_luzniejszy')
Lb=Lb0; Cb=(P[0]+Lb*ux,P[1]+Lb*uz)
for i,s in enumerate(stations): asm(place(lv,s),'lever%d'%i); asm(place(bl,s),'bail%d'%i)
# =============== TACKI
# E22P-868M30S (38.5 x 24 mm, pady na DLUGICH krawedziach) - krawedzie wolne do lutowania.
# Polozenie: 4 naroznikowe katowniki (nie siegaja padow), docisk: opaska/gumka WZDLUZ modulu przez otwory na koncach.
mc=(-60,54.65); mw,mh=38.5+0.6,24+0.6
tr=box(-61.75,mc[1],0,53.5,28,2.5,3)
for x,y in posts['RF']: tr=tr.cut(cyl(x,y,-1,C3,5))
for sx in (-1,1):
    for sy in (-1,1):
        cx=mc[0]+sx*(mw/2+0.8); cyy=mc[1]+sy*(mh/2+0.8)
        tr=tr.union(box(cx,mc[1]+sy*(mh/2-1.2),2.5,1.6,4.0+1.6,1.8,.3))          # noga wzdluz krotkiego boku
        if sx<0: tr=tr.union(box(mc[0]+sx*(mw/2-1.6),cyy,2.5,4.8,1.6,1.8,.3))     # noga wzdluz dlugiego boku tylko od strony IPEX (tam brak padow)
for x in (mc[0]-mw/2-3.3, mc[0]+mw/2+3.3): tr=tr.cut(box(x,mc[1],-1,2.0,4.4,6,.3))   # otwory na opaske wzdluz modulu
export(tr,'05_Tacka_E22P'); asm(tr.translate((0,0,10.5)),'tray')
# ESP32-S3 (YD-ESP32-S3 63.5 x 28): USB-C w strone masztu (+x), modul w strone komory RF
ex,ey=16,51.5; bw,bl_,bt=28.6,64.1,1.6; hz=3+15
esp=box(16.25,ey,0,81.5,34.6,3,3)
for x,y in posts['ESP']: esp=esp.cut(cyl(x,y,-1,C3,5))
esp=esp.cut(boxc(-30,AX+4.2,20,BY+4.2,-1,5))          # wyciecie na slupek naroznikowy ekranu
for s in (-1,1):
    esp=esp.union(box(ex+s*(bl_/2-0.875),ey,3,1.75,bw+6,hz-3,.4))           # polka 1,75 mm: nie siega plastiku listew
    for t in (-1,1):
        esp=esp.union(boxc(ex+s*bl_/2,ex+s*(bl_/2+1.8),ey+t*13.0,ey+t*15.9,3,hz+bt+1.5))   # naroznik za koncem plytki, od |y|=13 (gniazda USB-C mieszcza sie miedzy)
        esp=esp.union(boxc(ex+s*(bl_/2-4),ex+s*bl_/2,ey+t*bw/2,ey+t*(bw/2+1.6),3,hz+bt+1.5)) # noga wzdluz dluzszego boku
for yr in (ey-12.7,ey+12.7): esp=esp.cut(boxc(ex-29.6,ex+27.4,yr-1.7,yr+1.7,-1,5))  # szczeliny pod listwami: przewody w dol do korytek
xs=ex-bl_/2-1.45; tz=hz+bt+.15; edge=ex-bl_/2+1.2
lipw=cq.Workplane('XZ').polyline([(xs+.9,3),(xs-.9,3),(xs-.9,tz+2.6),(edge,tz+.7),(edge,tz),(xs+.9,tz)]).close().extrude(5,both=True).translate((0,ey,0))
esp=esp.union(lipw)
export(esp,'13_Tacka_ESP32S3'); asm(esp.translate((0,0,10.5)),'esp')
# INA3221 (CJMCU, fioletowa) zaciski CH w gore (do ladowarki), zlacze I2C w dol (do ESP)
ic=(56.5,4)
ina=box(56.5,4,0,53,36,3,3)
for x,y in posts['INA']: ina=ina.cut(cyl(x,y,-1,C3,5))
# 3 otwory plytki zmierzone ze zdjecia (M2 w otworze ~3 mm daje +-0,5 mm luzu)
for hx,hy in [(-16.98,-3.57),(16.27,-2.61),(-16.98,14.26)]: ina=ina.union(cyl(ic[0]+hx,ic[1]+hy,3,6.5,4.8)).cut(cyl(ic[0]+hx,ic[1]+hy,0.8,1.7,8))
ina=ina.union(cyl(ic[0]+10.85,ic[1]+14.15,3,5,4.8))
export(ina,'14_Tacka_INA3221'); asm(ina.translate((0,0,10.5)),'ina')
# Waveshare Solar Power Manager (D) 45 x 40, otwory M2.5 40 x 35; obrocona: SOLAR IN w strone akumulatora
lc=(53.5,-46.5)
lad=box(53.5,-46.5,0,63,50,3,3)
for x,y in posts['LAD']: lad=lad.cut(cyl(x,y,-1,C3,5))
for hx in (-17.5,17.5):
    for hy in (-20,20): lad=lad.union(cyl(lc[0]+hx,lc[1]+hy,3,6,5)).cut(cyl(lc[0]+hx,lc[1]+hy,0.8,2.1,8))
export(lad,'15_Tacka_Ladowarka_D'); asm(lad.translate((0,0,10.5)),'lad')
# =============== BLACHY Al 1 mm (do podgladu)
A=boxc(AX-.5,AX+.5,BY+.3,72,4.4,38).cut(boxc(AX-2,AX+2,WIN[0],WIN[1],4,WIN[2])).cut(boxc(AX-2,AX+2,NOTCH[0],NOTCH[1],4,NOTCH[2]))
GH=(64,30)                         # otwor masy w blasze A (y,z): oczko M3
A=A.cut(hcyl((AX-2,GH[0],GH[1]),3.2,4,(1,0,0)))
B=boxc(-88.5,AX-0.3,BY-.5,BY+.5,4.4,38)
Cv=cq.Workplane('XY').box(66.2,71.7-BY+.5,1,centered=(True,True,False)).edges('|Z').fillet(6).translate(((-92.7+AX+0.5)/2,(BY-.5+71.7)/2,38))
for n,s in [('alA',A),('alB',B),('alC',Cv)]: asm(s,n)
json.dump({'GH':GH,'CR':CR,'BW':BW,'P':P,'Au':Au,'Av':Av,'NOTCH':NOTCH,'ribs':ribs,'posts':posts,'feet':feet,'NX':NX,'SMAX':SMAX,'GLX':GLX,'AX':AX,'BY':BY,'WIN':WIN,'dx':dx,'dy':dy},open(out/'layout.json','w'))
print('gotowe')
# =============== PROBKA ZAMKA (wycinek sciany + pokrywy) do sprawdzenia przed dlugim drukiem
cb=box(30,79,0,44,34,60)
pk=body.intersect(cb); pl=lid.intersect(cb)
export(pk.translate((-30,-79,0)),'00_Proba_zamka_korpus')
export(pl.rotate((0,0,0),(1,0,0),180).translate((-30,79,51)),'00_Proba_zamka_pokrywa')
print('probka ok')
