import json, math
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch, Circle, Polygon
lay=json.load(open('layout.json'))
T=lambda x,y:(-x,-y)          # widok od pokrywy: N u gory, maszt po lewej
# E22P (dok. Ebyte + zdjecie modulu): pady co 2,54; 11 i 12 sa 2,61 mm od konca BEZ IPEX (przy blasze A),
# 4-11 / 12-19 jedna grupa, potem przerwa 7,6 mm, 1-3 / 20-22 przy IPEX (5,46 mm od konca)
EP=lambda k:-43.36-(11-k)*2.54 if k>=4 else -68.74-(3-k)*2.54     # krawedz zasilania y 42.65
ES=lambda k:-43.36-(k-12)*2.54 if k<=19 else -68.74-(k-20)*2.54   # krawedz sygnalow y 66.65
fig=plt.figure(figsize=(23,13.2)); ax=fig.add_axes([0.01,0.04,0.56,0.9]); tx=fig.add_axes([0.575,0.04,0.415,0.9]); tx.axis('off')
def rect(x0,x1,y0,y1,**k):
    a=T(x0,y0); b=T(x1,y1); ax.add_patch(Rectangle((min(a[0],b[0]),min(a[1],b[1])),abs(a[0]-b[0]),abs(a[1]-b[1]),**k))
def label(x,y,s,**k): X,Y=T(x,y); ax.text(X,Y,s,ha='center',va='center',**k)
# obrys wnetrza
ax.add_patch(FancyBboxPatch((-93,-72),186,144,boxstyle='round,pad=0,rounding_size=7',fc='#f4f4f2',ec='#333',lw=2))
ax.add_patch(FancyBboxPatch((-100,-79),200,158,boxstyle='round,pad=0,rounding_size=14',fc='none',ec='#999',lw=1))
# korytka
for x0,x1,y0,y1 in lay['ribs']: rect(x0,x1,y0,y1,fc='#9a9a9a',ec='none')
# moduly
rect(-84.4,2.7,-45.7,29.7,fc='#dfe6f5',ec='#3b5aa0',lw=1.5); label(-41,-2,'AKUMULATOR 3×21700 (Flex)',fontsize=11,color='#3b5aa0',weight='bold')
rect(-38.5,-33.9,-22.2,-18.6,fc='#ff7043',ec='#bf360c',lw=1); label(-36.2,-26.5,'DS18B20',fontsize=6.5,color='#bf360c')
label(-41,6,'element bierny – najbliżej anteny',fontsize=8.5,color='#3b5aa0')
label(-80,-22,'P−',fontsize=12,weight='bold',color='#1d3c8f'); label(-1,-22,'P+',fontsize=12,weight='bold',color='#b00')
rect(33.5,73.5,-69,-24,fc='#d9eef8',ec='#1f6f9c',lw=1.5); label(53.5,-50,'ŁADOWARKA (D)',fontsize=10,color='#1f6f9c',weight='bold')
label(53.5,-44,'SOLAR IN →  strona aku',fontsize=7.5,color='#1f6f9c'); label(53.5,-39.5,'5V / BAT ↓  do INA',fontsize=7.5,color='#1f6f9c')
rect(37.35,75.65,-13.15,21.15,fc='#efe0f5',ec='#7a2f9c',lw=1.5); label(56.5,4,'INA3221',fontsize=10,color='#7a2f9c',weight='bold')
for nm,x in [('CH1',41.5),('CH2',54.8),('CH3',67.2)]: label(x,-4.5,nm,fontsize=7,color='#7a2f9c')
rect(-15.75,47.75,37.5,65.5,fc='#e3e3e3',ec='#222',lw=1.5); label(16,51.5,'ESP32-S3 (YD)',fontsize=10,weight='bold')
label(40,51.5,'USB-C →',fontsize=7.5); label(-8,51.5,'moduł',fontsize=7.5); label(16,41.5,'J1',fontsize=7); label(16,61.5,'J3',fontsize=7)
rect(-93,lay['AX'],lay['BY'],72,fc='#fff2cc',ec='none')
rect(lay['AX']-.6,lay['AX']+.6,lay['BY'],72,fc='#8c8c8c',ec='k',lw=.5); rect(-88.5,lay['AX'],lay['BY']-.6,lay['BY']+.6,fc='#8c8c8c',ec='k',lw=.5)
rect(lay['AX']-1.2,lay['AX']+1.2,lay['WIN'][0],lay['WIN'][1],fc='#fff2cc',ec='#c00',lw=1); rect(lay['AX']-1.2,lay['AX']+1.2,lay['NOTCH'][0],lay['NOTCH'][1],fc='#fff2cc',ec='#c00',lw=1)
label(-60,70.6,'KOMORA RF – ekran Al (A, B + daszek C)',fontsize=8,color='#8a6d00')
rect(-79.25,-40.75,42.65,66.65,fc='#cfe8cf',ec='#2e7d32',lw=1.5); label(-60,55.5,'E22P (napis prosto)',fontsize=9.5,color='#2e7d32',weight='bold')
label(-60,47,'zasilanie: piny 11 … 4  |  3 2 1',fontsize=6.5,color='#2e7d32'); label(-60,62.5,'sygnały 12 … 19  |  20 21 22   IPEX →',fontsize=6.5,color='#2e7d32')
for k in range(1,12): rect(EP(k)-.5,EP(k)+.5,42.65,44.0,fc='#c9a400',ec='none')
for k in range(12,23): rect(ES(k)-.5,ES(k)+.5,65.3,66.65,fc='#c9a400',ec='none')
for k in (11,10,9,6,4,1): label(EP(k),45.6,str(k),fontsize=5.5,color='#5d4300')
for k in (12,13,15,19,20,22): label(ES(k),63.9,str(k),fontsize=5.5,color='#5d4300')
X,Y=T(lay['AX']-2,lay['GH'][0]); ax.plot([X],[Y],'o',ms=6,mfc='w',mec='#795548',mew=2,zorder=6)
# przepusty
X,Y=T(lay['NX'],-79); ax.add_patch(Rectangle((X-8,Y-2),16,10,fc='#ffd54f',ec='k')); ax.text(X,Y+13,'gniazdo N\nantena 868 MHz',ha='center',fontsize=9,weight='bold')
X,Y=T(lay['SMAX'],79); ax.add_patch(Rectangle((X-4,Y-8),8,10,fc='#90caf9',ec='k')); ax.text(X,Y-15,'SMA Wi-Fi',ha='center',fontsize=8.5,weight='bold')
X,Y=T(lay['GLX'],79); ax.add_patch(Rectangle((X-7,Y-8),14,10,fc='#bbb',ec='k')); ax.text(X,Y-15,'dławik M12\npanel + zasil.',ha='center',fontsize=8.5,weight='bold')
X,Y=T(100,0); ax.text(X-4,Y,'S T R O N A   M A S Z T U',rotation=90,ha='center',va='center',fontsize=9,color='#666')
# przewody
INA=dict(V1m=(40.2,-8.35),V1p=(42.9,-8.35),V2m=(53.5,-8.35),V2p=(56.15,-8.35),V3m=(65.8,-8.35),V3p=(68.5,-8.35),
         SDA=(55.6,19.7),SCL=(58.1,19.7),GND=(60.6,19.7),VS=(63.1,19.7))
LAD=dict(INp=(33.5,-57),INm=(33.5,-51.5),USB=(33.5,-33.9),V5=(40.5,-24),G5=(45,-24),Bp=(61.5,-24),Bm=(66.5,-24))
J1=lambda n:(-11.94+2.54*(n-1),38.8); J3=lambda n:(-11.94+2.54*(n-1),64.2)
GL=(74,66); K2=90.4; K3=14.3; K4=-10.9; K6=-18.6; K8=65.1; K5=26.4; K9=37.0; K7=68.3
W=[]
def w(n,name,col,pts,rise,gauge,ls='-',lw=2.6,dx=0,dy=0,extra=0): W.append(dict(n=n,name=name,col=col,pts=pts,rise=rise,g=gauge,ls=ls,lw=lw,dx=dx,dy=dy,extra=extra))
w(1,'PV+  dławik → INA VIN1+','#e53935',[GL,(K2,66),(K2,K6),(42.9,K6),INA['V1p']],17+13,'0,5 mm²',dx=-1)
w(2,'PV−  dławik → SOLAR IN− ładowarki','#111111',[GL,(K2+1.5,66),(K2+1.5,K6+1.5),(K3-1.5,K6+1.5),(K3-1.5,-51.5),LAD['INm']],17+17,'0,5 mm²')
w(3,'INA VIN1− → SOLAR IN+','#fb8c00',[INA['V1m'],(40.2,K6-1.5),(K3+1.5,K6-1.5),(K3+1.5,-57),LAD['INp']],13+17,'0,5 mm²')
w(4,'5V OUT+ → INA VIN3+','#ec407a',[LAD['V5'],(40.5,K6+2.5),(68.5,K6+2.5),INA['V3p']],17+13,'0,5 mm²')
w(5,'BAT+ ładowarki → INA VIN2+','#8d6e63',[LAD['Bp'],(61.5,K6-2.5),(56.15,K6-2.5),INA['V2p']],17+13,'0,5 mm²')
w(6,'INA VIN2− → bezpiecznik F1 → P+ pakietu','#b71c1c',[INA['V2m'],(53.5,K6+.8),(K3,K6+.8),(K3,K4),(2,K4)],13+14,'0,5 mm²')
w(7,'BAT− ładowarki → P− pakietu (pod koszykiem)','#1a237e',[LAD['Bm'],(66.5,K6-.8),(K3+.8,K6-.8),(K3+.8,K4+1.5),(-82,K4+1.5)],17+14,'0,5 mm²')
w(8,'INA VIN3− → ESP 5V (J1-21)','#8e24aa',[INA['V3m'],(K8-1,-12),(K8-1,K5-1),(38.9,K5-1),J1(21)],13+15.5,'0,35 mm²')
w(9,'GND ładowarki → ESP GND (J1-22)','#616161',[LAD['G5'],(45,K6+1.6),(K8+1,K6+1.6),(K8+1,K5+1),(41.4,K5+1),J1(22)],17+15.5,'0,35 mm²')
w(10,'INA VIN3− → E22P VCC 9+10 (górne okno)','#ce93d8',[INA['V3m'],(K8-2,-12),(K8-2,K5-2.5),(K3+1,K5-2.5),(K3+1,K9-.8),(-23.5,K9-.8),(-27,42.2),(-30,39.6),(EP(10),39.6),(EP(10),42.65)],13+8,'0,5 mm², skręć z 11',lw=2.2)
w(11,'GND ładowarki → E22P GND 11 (górne okno)','#9e9e9e',[LAD['G5'],(46.5,K6+3),(K8+2,K6+3),(K8+2,K5+2.5),(K3-1,K5+2.5),(K3-1,K9+.8),(-23.5,K9+.8),(-27,43.4),(-30,40.8),(EP(11),40.8),(EP(11),42.65)],17+8,'0,5 mm², skręć z 10',lw=2.2)
w(12,'I²C: SDA→IO8, SCL→IO9, GND, VS→3V3 (J1)','#2e7d32',[INA['VS'],(63.1,K5),(-11.9,K5),(-11.9,K9),J1(1)],12+15.5,'4 × 0,14 mm²',lw=3.2)
w(13,'EN: IO4 (J1-4) → E22P EN 6 (górne okno)','#00bcd4',[J1(4),(-4.3,K9),(-23.5,K9),(-27,44.6),(-30,38.4),(EP(6),38.4),(EP(6),42.65)],15+8,'0,14 mm²',lw=2)
w(14,'SPI (6 przew.) J3 → E22P 13–19 (dolne wycięcie)','#00897b',[J3(9),(8.4,62.5),(-27,63),(ES(19),68.5),(ES(19),66.65)],15+8,'6 × 0,14 mm², najdłuższy NSS',lw=4.2)
w(15,'NRST: IO21 (J3-18) → E22P 15 (dolne wycięcie)','#26a69a',[J3(18),(31.2,61.8),(-27,61.8),(ES(15),68.5),(ES(15),66.65)],15+8,'0,14 mm²',lw=1.8)
w(16,'koncentryk 868: N → IPEX E22P (szczelina przy ścianie)','#c9a400',[(-71,-56),(-71,-51),(-78,-44),(-88,-36),(-91.3,-30),(-91.3,58),(-84,63),(-77,65)],0,'Twój dłuższy pigtail',lw=3.4,extra=19)
w(17,'koncentryk Wi-Fi: U.FL ESP → SMA','#42a5f5',[(-13,60),(-13,K7),(50,K7),(56,68)],20+17,'pigtail U.FL–SMA',lw=3)
w(18,'zasilanie zewn. (opcja): dławik → USB-C ładowarki','#43a047',[GL,(K2-1.5,64),(K2-1.5,K6-3),(K3-3,K6-3),(K3-3,-33.9),(8,-33.9)],17+10,'kabel USB-C',ls='--',lw=2)
w(19,'masa ekranu: E22P pin 12 (GND) → oczko M3 na blasze A','#795548',[(ES(12),66.65),(ES(12),68.6),(-33,68.6),(-28.5,64)],17,'0,5 mm² + oczko M3',lw=2)
w(20,'DS18B20 w koszyku → IO5 (J1-5) + GND (J1-22)','#ff7043',[(-36.19,-20.38),(-4,-20.38),(-4,31.4),(-4,37.0),(-1.78,38.8)],57,'2 × 0,14 mm² w koszulce',lw=2)
def plen(pts): return sum(math.dist(pts[i],pts[i+1]) for i in range(len(pts)-1))
rows=[]
for r in W:
    pts=[T(x+r['dx'],y+r['dy']) for x,y in r['pts']]
    ax.plot([p[0] for p in pts],[p[1] for p in pts],color=r['col'],lw=r['lw'],ls=r['ls'],solid_capstyle='round',zorder=5)
    m=pts[len(pts)//2]; mm=((pts[len(pts)//2-1][0]+m[0])/2,(pts[len(pts)//2-1][1]+m[1])/2)
    ax.text(*mm,str(r['n']),fontsize=8,weight='bold',color='w',ha='center',va='center',zorder=7,
            bbox=dict(boxstyle='circle,pad=0.18',fc=r['col'] if r['col']!='#111111' else '#333',ec='none'))
    L=plen(r['pts'])+r['rise']+r['extra']+20; L=int(math.ceil(L/5)*5)
    if r['n']==16: L='≥ 150'
    rows.append((r['n'],r['name'],r['g'],L,r['col']))
ax.set_xlim(-108,108); ax.set_ylim(-92,96); ax.set_aspect('equal'); ax.axis('off')
ax.set_title('SQ6RT Solar R04 – prowadzenie przewodów   (widok od strony pokrywy, gniazdo N u góry, maszt po lewej)',fontsize=13,weight='bold',loc='left')
# tabela
tx.text(0,1.0,'Przewody – długość do ucięcia (z zapasem 2 cm; koncentryk: minimalna długość)',fontsize=13,weight='bold',va='top')
y=0.955
for n,name,g,L,col in rows:
    tx.add_patch(Circle((0.012,y-0.006),0.009,color=col if col!='#111111' else '#333',transform=tx.transAxes))
    tx.text(0.012,y-0.006,str(n),fontsize=7.5,color='w',ha='center',va='center',weight='bold')
    tx.text(0.035,y,name,fontsize=9.3,va='top'); tx.text(0.74,y,g,fontsize=8.5,va='top',color='#555'); tx.text(0.995,y,'%s mm'%L,fontsize=10,va='top',ha='right',weight='bold')
    y-=0.031
y-=0.01
notes=['Kolejność: najpierw przewody w korytkach (biegną POD tackami), potem przykręć tacki.',
'16 – trasa koncentryka 14 cm (od tulejki gniazda N do IPEX): wychodzi z gniazda, przechodzi łukiem',
'      nad narożnikiem koszyka do szczeliny przy ścianie, w dół do komory. Szczelinę od góry zamyka',
'      pokrywa. Twój dłuższy pigtail (szacuję ok. 19–20 cm) starcza z zapasem 4–5 cm – zwiń go w komorze.',
'14/15 – piny ESP32-S3 do portu (J3, od strony modułu): IO1←DIO1, IO2←BUSY, IO42←MISO, IO41→MOSI,',
'      IO40→SCK, IO39→NSS, IO21→NRST. 13: IO4→EN. Kolejność bez krzyżowania. Firmware 6.6-rc23: SQ6RT_S3_E22P.',
'      Przy E22P jak w R03: EN 10 kΩ do GND, mostek DIO2(8)–T/R(7), 470–1000 µF + 2×100 nF przy VCC 9/10.',
'12 – VS do 3V3 (J1-1), GND do J1-22, SDA→IO8 (J1-12), SCL→IO9 (J1-15).',
'10+11 – osobna para 5V/GND do radia (gwiazda), skręcona; razem z EN przez górne okno blachy A.',
'Sygnały SPI tylko przez dolne wycięcie, zasilanie radia tylko przez górne okno – nic innego do komory.',
'19 – masa ekranu: Al się nie lutuje → oczko M3 w otworze blachy A + podkładki ząbkowane po obu stronach.',
'      Daszek C dociśnięty do krawędzi A i B; pewniej: pasek taśmy miedzianej na styku C–A. Laminat FR4 1 mm = lutujesz.',
'E22P: pady 11/12 przy blasze A (2,61 mm od końca), 4–11 i 12–19 co 2,54, przerwa 7,6 mm, 1–3 i 20–22 przy IPEX.',
'20 – DS18B20 w oknie przegrody koszyka (między górnym i środkowym ogniwem), nóżkami do góry. Zasilanie pasożytnicze:',
'      nóżki 1 (GND) i 3 (VDD) razem do GND (J1-22), nóżka 2 (DQ) do IO5. Rezystor 4,7 kΩ między J1-5 a J1-2 (3V3), przy ESP.',
'      Przewód rowkiem nad przegrodą, przy końcu koszyka w dół i przez przerwę w żebrze K9. Panel „brak pomiaru” = daj VDD na 3,3 V.']
for s in notes: tx.text(0,y,s,fontsize=9,va="top"); y-=0.0255
plt.savefig('Przewody_R04.png',dpi=110,bbox_inches='tight',pad_inches=0.25)
for r in rows: print(r[0],r[3],r[1])
import json
json.dump([dict(n=r[0],name=r[1],g=r[2],L=r[3],col=r[4]) for r in rows],open('przewody.json','w'),ensure_ascii=False,indent=0)
