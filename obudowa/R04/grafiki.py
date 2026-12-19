"""Grafiki połączeń R04 (SVG -> PNG przez Chrome): zasilanie, sygnały, mapy pinów."""
import json, html, subprocess, os, math
os.chdir(os.path.dirname(os.path.abspath(__file__)))
W={w['n']:w for w in json.load(open('przewody.json'))}
def col(n): c=W[n]['col']; return '#2b2b2b' if c=='#111111' else c
FONT="Inter, 'Fira Sans', 'DejaVu Sans', sans-serif"; MONO="'DejaVu Sans Mono', monospace"
INK='#1b2b3a'; MUTED='#5b6b7b'
class SVG:
    def __init__(s,w,h): s.w,s.h=w,h; s.o=[]
    def rect(s,x,y,w,h,fill='#fff',stroke='#a9b6c3',r=16,sw=2,dash=None):
        d=f' stroke-dasharray="{dash}"' if dash else ''
        s.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')
    def text(s,x,y,t,size=18,anchor='start',weight=400,fill=INK,family=FONT,rot=None,italic=False):
        tr=f' transform="rotate({rot} {x} {y})"' if rot is not None else ''
        st=' font-style="italic"' if italic else ''
        s.o.append(f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{st}{tr}>{html.escape(t)}</text>')
    def line(s,pts,color,w=5,dash=None,arrow=None):
        d=f' stroke-dasharray="{dash}"' if dash else ''
        p=' '.join(f'{x},{y}' for x,y in pts)
        s.o.append(f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"{d}/>')
    def dot(s,x,y,color,r=6): s.o.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')
    def badge(s,x,y,n,color=None,r=15):
        c=color or col(n)
        s.o.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" stroke="#fff" stroke-width="2.5"/>')
        s.text(x,y+6,str(n),size=16 if n<10 else 14,anchor='middle',weight=800,fill='#fff')
    def part(s,x,y,w,h,label,color,fill='#fff',size=15):
        s.rect(x-w/2,y-h/2,w,h,fill=fill,stroke=color,r=5,sw=2.5)
        s.text(x,y+size*0.36,label,size=size,anchor='middle',weight=700,fill=color)
    def arrow(s,x,y,dx,color,size=11):
        s.o.append(f'<polygon points="{x},{y} {x-dx*size},{y-size*0.6} {x-dx*size},{y+size*0.6}" fill="{color}"/>')
    def title(s,t,sub):
        s.text(60,72,t,size=44,weight=800); s.text(62,110,sub,size=21,fill=MUTED)
    def save(s,name,scale=1.5):
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {s.w} {s.h}" width="{s.w}" height="{s.h}"><rect width="100%" height="100%" fill="#f6f8fa"/>{"".join(s.o)}</svg>'
        open(name+'.svg','w').write(svg)
        subprocess.run(['google-chrome','--headless=new','--disable-gpu','--no-sandbox','--hide-scrollbars',f'--force-device-scale-factor={scale}',
                        f'--window-size={s.w},{s.h}',f'--screenshot={os.path.abspath(name)}.png','file://'+os.path.abspath(name+'.svg')],
                       check=True,capture_output=True)
        return svg

# ---------------------------------------------------------------- 1. zasilanie
def zasilanie():
    s=SVG(2200,1640)
    s.title('SQ6RT Solar R04 · Zasilanie i pomiary','INA3221 (boczniki R100) · Waveshare Solar Power Manager (D) · ESP32-S3 · E22P-868M30S · kółko z numerem = przewód z tabeli długości')
    s.rect(690,150,820,890,fill='#e9f4ec',stroke='#78a585',r=22)
    s.text(1100,200,'INA3221 · trzy niezależne boczniki 0,1 Ω',size=27,anchor='middle',weight=800)
    def side(x,y,t,sub,fill='#fff'):
        s.rect(x,y,480,120,fill=fill,r=16); s.text(x+26,y+46,t,size=26,weight=800); s.text(x+26,y+82,sub,size=19,fill=MUTED)
    def channel(y,ch,name,left,right,nplus_l,nplus_r,nminus,minus_note,fuse=False):
        s.text(1100,y-58,f'{ch} · {name}',size=23,anchor='middle',weight=700)
        side(60,y-40,*left); side(1660,y-40,*right)
        red='#d23b3b'
        s.line([(540,y),(1660,y)],red,6)
        s.rect(980,y-19,240,38,fill='#fff',stroke=red,r=6,sw=2); s.text(1100,y+8,'R = 0,1 Ω',size=19,anchor='middle',weight=700)
        for x,t in ((760,'VIN'+ch[-1]+'+'),(1440,'VIN'+ch[-1]+'−')):
            s.dot(x,y,red,7); s.text(x,y-16,t,size=18,anchor='middle',weight=700,fill='#b02a2a')
        s.badge(640,y,nplus_l);
        if fuse:
            s.part(1565,y,58,30,'F1','#b02a2a'); s.badge(1510,y,nplus_r)
        else: s.badge(1560,y,nplus_r)
        s.line([(540,y+48),(600,y+48),(600,y+100),(1600,y+100),(1600,y+48),(1660,y+48)],'#2b3a48',5)
        s.rect(900,y+82,400,36,fill='#f6f8fa',stroke='none',r=6); s.text(1100,y+107,minus_note,size=18,anchor='middle',weight=700,fill='#2b3a48')
        s.badge(650,y+100,nminus,'#2b3a48')
    channel(330,'CH1','produkcja panelu',('Panel PV','przez dławik M12 · Voc 22,3 V'),('Ładowarka (D)','SOLAR IN + / −'),1,3,2,'minus bezpośrednio, poza INA')
    channel(600,'CH2','bilans akumulatora',('Ładowarka (D)','BAT + / BAT −'),('Akumulator 3×21700','1S3P · koszyk Flex · F1 przy P+'),5,6,7,'minus bezpośrednio, poza INA',fuse=True)
    # CH3: dwa odbiorniki, osobne przewody (gwiazda)
    y=880; red='#d23b3b'
    s.text(1100,y-58,'CH3 · pobór stacji (ESP + radio)',size=23,anchor='middle',weight=700)
    side(60,y-40,'Ładowarka (D)','5V OUT + / − (GND)')
    s.rect(1660,y-20,230,110,fill='#fff',r=16); s.text(1680,y+22,'ESP32-S3',size=23,weight=800); s.text(1680,y+50,'5V: J1-21',size=16,fill=MUTED); s.text(1680,y+74,'GND: J1-22',size=16,fill=MUTED)
    s.rect(1910,y-20,230,110,fill='#fff',r=16); s.text(1930,y+22,'E22P',size=23,weight=800); s.text(1930,y+50,'VCC: pady 9+10',size=16,fill=MUTED); s.text(1930,y+74,'GND: pad 11',size=16,fill=MUTED)
    s.line([(540,y),(1440,y)],red,6)
    s.rect(980,y-19,240,38,fill='#fff',stroke=red,r=6,sw=2); s.text(1100,y+8,'R = 0,1 Ω',size=19,anchor='middle',weight=700)
    s.dot(760,y,red,7); s.text(760,y-16,'VIN3+',size=18,anchor='middle',weight=700,fill='#b02a2a')
    s.dot(1440,y,red,7); s.text(1440,y-16,'VIN3−',size=18,anchor='middle',weight=700,fill='#b02a2a')
    s.badge(640,y,4)
    s.line([(1440,y),(1520,y),(1520,y-50),(1740,y-50),(1740,y-20)],col(8),6); s.badge(1630,y-50,8)
    s.line([(1440,y),(1490,y),(1490,y-86),(1990,y-86),(1990,y-20)],col(10),6); s.badge(1880,y-86,10)
    g='#2b3a48'
    s.line([(540,y+48),(610,y+48),(610,y+190),(1780,y+190),(1780,y+90)],col(9),5); s.badge(1100,y+190,9)
    s.line([(540,y+60),(590,y+60),(590,y+212),(2030,y+212),(2030,y+90)],col(11),5); s.badge(1300,y+212,11)
    s.text(1100,y+250,'dwa osobne przewody GND z zacisku ładowarki („gwiazda”) – nie łącz ich po drodze',size=18,anchor='middle',weight=700,fill=g)
    # I2C
    s.rect(60,1180,1040,200,fill='#fff',r=18)
    s.text(90,1226,'INA3221 → ESP32-S3 · I²C, przewód 12 (4 żyły)',size=24,weight=800)
    for i,(a,b,c) in enumerate((('VS','J1-1 · 3V3','#d23b3b'),('GND','J1-22 · GND','#2b3a48'),('SDA','J1-12 · IO8','#2e7d32'),('SCL','J1-15 · IO9','#1e6fb8'))):
        yy=1270+i*30
        s.text(300,yy+6,a,size=19,anchor='end',weight=800,fill=c); s.line([(318,yy),(760,yy)],c,4); s.dot(318,yy,c,5); s.dot(760,yy,c,5); s.text(778,yy+6,b,size=19,weight=800,fill=c)
    # uwagi
    s.rect(1140,1180,1000,400,fill='#fff6e3',stroke='#d9a94f',r=18)
    s.text(1170,1226,'PRZED WŁĄCZENIEM',size=24,weight=800,fill='#7a4a0c')
    notes=[['VIN1− / VIN2− / VIN3− to wyjścia boczników, NIE masa –','nie łącz kanałów INA ze sobą.'],
           ['Minusy (PV−, BAT−, GND 5 V) idą bezpośrednio, poza INA.'],['F1 przy P+ pakietu (ten sam co w R03).'],
           ['Panel: Voc 22,3 V, na mrozie ok. 25,5 V – INA3221 znosi','26 V, ładowarka nominalnie 24 V (układ CN3791 do 28 V).'],
           ['Montuj bez ogniw, bez panelu i bez USB.'],['ESP przez USB do komputera: najpierw odłącz przewód 8.']]
    yy=1270
    for it in notes:
        for j,t in enumerate(it): s.text(1170,yy,('• ' if j==0 else '   ')+t,size=20,fill='#4a3410'); yy+=32
        yy+=6
    s.rect(60,1410,1040,170,fill='#fff',r=18)
    s.text(90,1456,'Co mierzy panel www',size=24,weight=800)
    for i,t in enumerate(['CH1: prąd i napięcie panelu (produkcja).','CH2: prąd akumulatora: + ładowanie, − rozładowanie.','CH3: całe 5 V stacji – ESP i radio razem.']):
        s.text(90,1496+i*32,'• '+t,size=20,fill=MUTED)
    return s.save('G1_Zasilanie')

# ---------------------------------------------------------------- 2. sygnały
def sygnaly():
    s=SVG(2200,1440)
    s.title('SQ6RT Solar R04 · Sygnały – który pin z którym','Lewa kolumna = złącza ESP32-S3 (J1/J3 jak na płytce YD / DevKitC-1), prawa = moduły · strzałka = kierunek sygnału')
    def block(x,y,w,h,t,sub,fill):
        s.rect(x,y,w,h,fill=fill,r=18); s.text(x+24,y+42,t,size=25,weight=800); s.text(x+24,y+72,sub,size=17,fill=MUTED)
    # ESP <-> E22P
    rows=[('J3-4','IO1','13','DIO1',-1,14),('J3-5','IO2','14','BUSY',-1,14),('J3-6','IO42','16','MISO',-1,14),('J3-7','IO41','17','MOSI',1,14),
          ('J3-8','IO40','18','SCK',1,14),('J3-9','IO39','19','NSS',1,14),('J3-18','IO21','15','NRST',1,15),('J1-4','IO4','6','EN',1,13)]
    top=170
    block(60,top,520,140+len(rows)*62,'ESP32-S3','złącze J3 i J1-4','#e7f0fb')
    block(1620,top,520,140+len(rows)*62,'E22P-868M30S','pady modułu','#fdf6dc')
    for i,(jp,io,pad,fn,dr,n) in enumerate(rows):
        y=top+130+i*62; c=col(n)
        s.text(110,y+7,jp,size=20,weight=700,family=MONO,fill=MUTED); s.text(560,y+7,io,size=22,anchor='end',weight=800,fill=c)
        s.text(1640,y+7,pad,size=22,weight=800,fill=c); s.text(2090,y+7,fn,size=22,anchor='end',weight=800,fill=c,family=MONO)
        s.line([(580,y),(1620,y)],c,5); s.dot(580,y,c,6); s.dot(1620,y,c,6)
        xm=1100; s.arrow(xm+dr*14,y,dr,c,13)
        s.text(xm,y-12,fn,size=16,anchor='middle',weight=700,fill=c)
    for q in range(6): s.badge(760,top+130+q*62,14)
    s.badge(760,top+130+6*62,15); s.badge(760,top+130+7*62,13)
    s.text(1100,top+130+len(rows)*62+4,'SPI i NRST przez dolne wycięcie blachy A, EN przez górne okno',size=18,anchor='middle',fill=MUTED,italic=True)
    # przy E22P
    y0=top+170+len(rows)*62
    s.rect(1180,y0,960,330,fill='#fff',r=18)
    s.text(1206,y0+42,'Na samym module E22P',size=24,weight=800)
    items=[('mostek','pad 7 (T/R CTRL) z padem 8 (DIO2) – kropla cyny lub drucik'),('10 kΩ','między pad 6 (EN) a pad 5 (GND), tuż obok'),
           ('kondensator','470–1000 µF + 2×100 nF między pad 10 (VCC) a pad 11 (GND)'),('przewód 19','pad 12 (GND) → oczko M3 na blasze A (masa ekranu)'),
           ('zasilanie','pady 9+10 ← przewód 10 (CH3), pad 11 ← przewód 11 (GND)'),('antena','IPEX ← koncentryk 16 z gniazda N')]
    for i,(a,b) in enumerate(items):
        s.text(1206,y0+92+i*38,a,size=19,weight=800,fill='#8a5a00'); s.text(1360,y0+92+i*38,b,size=19,fill=INK)
    # INA I2C
    s.rect(60,y0,1080,240,fill='#fff',r=18)
    s.text(86,y0+42,'INA3221 → ESP32-S3 · przewód 12',size=24,weight=800)
    for i,(a,b,c) in enumerate((('VS','J1-1 · 3V3','#d23b3b'),('GND','J1-22 · GND','#2b3a48'),('SDA','J1-12 · IO8','#2e7d32'),('SCL','J1-15 · IO9','#1e6fb8'))):
        yy=y0+86+i*38
        s.text(300,yy+7,a,size=20,anchor='end',weight=800,fill=c); s.line([(320,yy),(780,yy)],c,4); s.dot(320,yy,c,6); s.dot(780,yy,c,6); s.text(800,yy+7,b,size=20,weight=800,fill=c)
    # DS18B20
    y1=y0+270
    s.rect(60,y1,1080,300,fill='#fff',r=18)
    s.text(86,y1+42,'DS18B20 (w koszyku) → ESP32-S3 · przewód 20',size=24,weight=800)
    c=col(20); g='#2b3a48'
    s.line([(660,y1+140),(660,y1+88),(780,y1+88)],'#d23b3b',4); s.dot(660,y1+140,'#d23b3b',6); s.dot(780,y1+88,'#d23b3b',6)
    s.part(660,y1+112,96,32,'4,7 kΩ','#b02a2a',size=16)
    s.text(800,y1+95,'J1-2 · 3V3',size=20,weight=800,fill='#d23b3b')
    s.text(300,y1+147,'nóżka 2 · DQ',size=20,anchor='end',weight=800,fill=c); s.line([(320,y1+140),(780,y1+140)],c,4); s.dot(320,y1+140,c,6); s.dot(780,y1+140,c,6)
    s.text(800,y1+147,'J1-5 · IO5',size=20,weight=800,fill=c)
    s.text(300,y1+197,'nóżki 1 + 3 · GND',size=20,anchor='end',weight=800,fill=g); s.line([(320,y1+190),(780,y1+190)],g,4); s.dot(320,y1+190,g,6); s.dot(780,y1+190,g,6)
    s.text(800,y1+197,'J1-22 · GND',size=20,weight=800,fill=g)
    s.badge(480,y1+140,20)
    s.text(86,y1+250,'Zasilanie pasożytnicze: nóżka 3 (VDD) zwarta z 1 (GND). Rezystor lutuj przy ESP, między J1-5 a J1-2.',size=18,fill=MUTED)
    s.text(86,y1+278,'Panel pokaże „brak pomiaru”? Podróbka bez trybu pasożytniczego – nóżkę 3 daj na 3,3 V (trzecia żyła).',size=18,fill=MUTED)
    # Wi-Fi
    s.rect(1180,y0+360,960,210,fill='#fff',r=18)
    s.text(1206,y0+402,'Wi-Fi · przewód 17',size=24,weight=800)
    c=col(17); s.text(1420,y0+462,'ESP · U.FL',size=20,anchor='end',weight=800,fill=c); s.line([(1440,y0+455),(1860,y0+455)],c,6); s.dot(1440,y0+455,c,6); s.dot(1860,y0+455,c,6)
    s.text(1880,y0+462,'SMA (dół)',size=20,weight=800,fill=c); s.badge(1650,y0+455,17)
    s.text(1206,y0+520,'Na płytce zworka 0 Ω ustawiona na złącze IPEX (U.FL), nie na antenę PCB.',size=18,fill=MUTED)
    return s.save('G2_Sygnaly')

# ---------------------------------------------------------------- 3. mapy pinów
J1=['3V3','3V3','RST','IO4','IO5','IO6','IO7','IO15','IO16','IO17','IO18','IO8','IO3','IO46','IO9','IO10','IO11','IO12','IO13','IO14','5V','GND']
J3=['GND','TX','RX','IO1','IO2','IO42','IO41','IO40','IO39','IO38','IO37','IO36','IO35','IO0','IO45','IO48','IO47','IO21','IO20','IO19','GND','GND']
USE1={1:12,2:'R',4:13,5:20,12:12,15:12,21:8,22:9}
USE3={4:14,5:14,6:14,7:14,8:14,9:14,18:15}
def mapy():
    s=SVG(2200,2170)
    s.title('SQ6RT Solar R04 · Mapy pinów do lutowania','Widok od góry, tak jak leży w obudowie (od strony pokrywy): moduł ESP i IPEX radia po prawej · kolor i numer = przewód z tabeli')
    # ---------------- ESP32-S3 (J1 u góry, pin 1 przy module = po prawej)
    s.rect(60,160,2080,500,fill='#fff',r=18)
    x0,P=210,80; Y1,Y3=300,500
    s.rect(150,Y1-30,1800,Y3-Y1+60,fill='#20262d',stroke='#0d1115',r=14)
    s.rect(1575,Y1+25,330,Y3-Y1-50,fill='#9aa3ad',stroke='#6b737b',r=6)
    s.text(1740,Y1+122,'moduł ESP32-S3',size=22,anchor='middle',weight=800,fill='#20262d'); s.text(1740,Y1+150,'U.FL przy tym końcu',size=16,anchor='middle',fill='#20262d')
    for t,yy in (('USB',Y1+50),('COM',Y1+130)):
        s.rect(108,yy,80,60,fill='#b9c1c9',stroke='#777',r=6); s.text(148,yy+37,t,size=15,anchor='middle',weight=800)
    s.text(860,Y1+108,'ESP32-S3 N16R8 (YD) · widok od góry',size=24,anchor='middle',weight=700,fill='#e8edf2')
    def header(names,use,yp,up):
        for k in range(22):
            n=k+1; x=x0+(21-k)*P; u=use.get(n); c=col(u) if isinstance(u,int) else ('#d23b3b' if u=='R' else None)
            s.o.append(f'<rect x="{x-17}" y="{yp-17}" width="34" height="34" rx="4" fill="{c or "#c8a64b"}" stroke="#fff" stroke-width="2"/>')
            s.text(x,yp+6,str(n),size=15,anchor='middle',weight=800,fill='#fff' if c else '#3b2f10')
            s.text(x,yp-34 if up else yp+48,names[k],size=16,anchor='middle',weight=800 if c else 500,fill=c or MUTED,family=MONO)
            if isinstance(u,int): s.badge(x,yp-70 if up else yp+84,u,r=14)
    s.text(84,Y1-62,'J1',size=28,weight=800); s.text(84,Y3+92,'J3',size=28,weight=800)
    header(J1,USE1,Y1,True); header(J3,USE3,Y3,False)
    xa,xb=x0+(21-1)*P,x0+(21-4)*P
    s.line([(xa,Y1+17),(xa,Y1+48),(xb,Y1+48),(xb,Y1+17)],'#d23b3b',4); s.part((xa+xb)/2,Y1+48,150,30,'4,7 kΩ (spód)','#b02a2a',size=15)
    s.text(1100,640,'4,7 kΩ lutuj od spodu między J1-2 (3V3) a J1-5 (IO5). Na J1-22 (GND) trzy żyły: 9, 12 i 20 – skręć i przylutuj razem. Przewody w dół przez szczeliny tacki.',size=18,anchor='middle',fill=MUTED)
    # ---------------- E22P (IPEX prawy dolny róg, pady 1-11 u góry, 11 po lewej)
    s.rect(60,690,2080,780,fill='#fff',r=18)
    ex,ey,sc=200,820,20.0; L,Wd=38.5,24.0
    s.rect(ex,ey,L*sc,Wd*sc,fill='#2f7d3b',stroke='#1d4f25',r=8)
    s.rect(ex+30,ey+120,L*sc-250,Wd*sc-170,fill='#cfd6dc',stroke='#8d969e',r=6)
    s.text(ex+30+(L*sc-250)/2,ey+Wd*sc/2+40,'E22P-868M30S (ekran)',size=22,anchor='middle',weight=800,fill='#2f3b45')
    s.rect(ex+L*sc-140,ey+Wd*sc-130,90,90,fill='#d8c27a',stroke='#8a7430',r=8); s.text(ex+L*sc-95,ey+Wd*sc-78,'IPEX',size=18,anchor='middle',weight=800,fill='#4a3a08')
    def padx(k):
        if 4<=k<=11: return 2.61+(11-k)*2.54
        if k<=3: return 2.61+7*2.54+7.60+(3-k)*2.54
        if 12<=k<=19: return 2.61+(k-12)*2.54
        return 2.61+7*2.54+7.60+(k-20)*2.54
    names={1:'GND',2:'GND',3:'GND',4:'GND',5:'GND',6:'EN',7:'T/R',8:'DIO2',9:'VCC',10:'VCC',11:'GND',12:'GND',13:'DIO1',14:'BUSY',15:'NRST',16:'MISO',17:'MOSI',18:'SCK',19:'NSS',20:'GND',21:'ANT',22:'GND'}
    use={6:13,9:10,10:10,11:11,12:19,13:14,14:14,15:15,16:14,17:14,18:14,19:14}
    X=lambda k: ex+padx(k)*sc
    for k in range(1,23):
        x=X(k); top=k<=11; y=ey if top else ey+Wd*sc; u=use.get(k); c=col(u) if u else None
        s.o.append(f'<rect x="{x-11}" y="{y-14}" width="22" height="28" rx="3" fill="{c or "#d9b84c"}" stroke="#fff" stroke-width="1.5"/>')
        s.text(x,(y-26) if top else (y+44),str(k),size=16,anchor='middle',weight=800,fill=c or '#6b5a20')
        s.text(x,(y-48) if top else (y+68),names[k],size=14,anchor='middle',weight=700 if c else 400,fill=c or MUTED,family=MONO)
        if u and k not in (9,10): s.badge(x,(y-90) if top else (y+100),u,r=13)
    s.line([(X(9),ey-62),(X(9),ey-70),(X(10),ey-70),(X(10),ey-62)],col(10),3); s.badge((X(9)+X(10))/2,ey-90,10,r=13)
    s.line([(X(7),ey),(X(8),ey)],'#e0e0e0',8); s.text((X(7)+X(8))/2,ey+36,'mostek 7–8',size=15,anchor='middle',weight=800,fill='#f4f4f4')
    s.line([(X(6),ey+14),(X(6),ey+62),(X(5),ey+62),(X(5),ey+14)],'#f0c8c8',3); s.part((X(5)+X(6))/2,ey+62,70,26,'10 kΩ','#b02a2a',size=14)
    s.line([(X(11),ey+14),(X(11),ey+96),(X(10),ey+96),(X(10),ey+14)],'#c8d8f0',3); s.part((X(10)+X(11))/2+20,ey+96,150,28,'470–1000 µF','#1e4f8f',size=14)
    s.text((X(12)+X(19))/2,ey+Wd*sc+140,'przewody 14 (SPI, 6 żył) i 15 (NRST) – dolne wycięcie blachy A',size=17,anchor='middle',fill=MUTED)
    tx=1040
    for k,(t,w8,cl) in enumerate((('Pady 11 i 12: 2,61 mm od końca bez IPEX – ten koniec przy blasze A.',700,INK),
        ('4–11 i 12–19 co 2,54 mm, potem przerwa 7,6 mm; 1–3 i 20–22 przy IPEX',400,MUTED),('– tych nie lutujesz (masa ekranu idzie przez pad 12 i blachę A).',400,MUTED),
        ('10 kΩ: pad 6 (EN) ↔ pad 5 (GND).',700,INK),('Kondensator 470–1000 µF: pad 10 (VCC) ↔ pad 11 (GND),',700,INK),
        ('położony na ekranie; 2×100 nF obok na tych samych padach.',400,MUTED),('Mostek: pad 7 (T/R CTRL) ↔ pad 8 (DIO2).',700,INK),
        ('Przewody: 10 → pady 9+10, 11 → pad 11, 13 → pad 6, 19 → pad 12.',400,MUTED),
        ('Przed lutowaniem sprawdź na module, gdzie jest pin 1.',800,'#b02a2a'))):
        s.text(tx,ey-20+k*46,t,size=20,weight=w8,fill=cl)
    # ---------------- INA3221, ładowarka, DS18B20
    by,bh=1500,640
    for x,t in ((60,'INA3221 (fioletowa płytka)'),(760,'Ładowarka Waveshare (D)'),(1460,'DS18B20 (TO-92)')):
        s.rect(x,by,680,bh,fill='#fff',r=18); s.text(x+26,by+44,t,size=24,weight=800)
    P_INA=dict(V1m=(40.2,-8.35),V1p=(42.9,-8.35),V2m=(53.5,-8.35),V2p=(56.15,-8.35),V3m=(65.8,-8.35),V3p=(68.5,-8.35),SDA=(55.6,19.7),SCL=(58.1,19.7),GND=(60.6,19.7),VS=(63.1,19.7))
    ix,iy,isc=210,by+130,10.0
    s.rect(ix,iy,38.3*isc,34.3*isc,fill='#6b3fa0',stroke='#43256a',r=8)
    ina=lambda xb,yb:(ix+(-xb+56.5+19.15)*isc, iy+(yb-4+17.15)*isc)
    def pin(x,y): s.dot(x,y,'#e9d27a',9); s.dot(x,y,'#43256a',3.5)
    for ch,m,p,nm,np in (('CH3','V3m','V3p',(8,10),4),('CH2','V2m','V2p',(6,),5),('CH1','V1m','V1p',(3,),1)):
        xm,ym=ina(*P_INA[m]); xp,yp=ina(*P_INA[p])
        pin(xm,ym); pin(xp,yp); s.text(xm,ym-16,'−',size=18,anchor='middle',weight=800,fill='#fff'); s.text(xp,yp-16,'+',size=18,anchor='middle',weight=800,fill='#fff')
        s.text((xm+xp)/2,ym+44,ch,size=16,anchor='middle',weight=800,fill='#e6d9f5')
        s.line([(xp,yp-9),(xp-16,iy-27)],col(np),2.5); s.badge(xp-16,iy-40,np,r=13)
        for q,n in enumerate(nm):
            bx=xm+16+28*q; s.line([(xm,ym-9),(bx,iy-27)],col(n),2.5); s.badge(bx,iy-40,n,r=13)
    for key in ('SDA','SCL','GND','VS'):
        x,y=ina(*P_INA[key]); pin(x,y); s.text(x+5,y+22,key,size=15,weight=800,fill=INK,rot=90)
    xv,yv=ina(*P_INA['VS']); s.badge(xv-34,yv,12,r=13)
    s.text(86,by+bh-30,'Kanał: + od źródła, − do odbiornika. Dół: I²C do ESP (przewód 12).',size=16,fill=MUTED)
    P_LAD=dict(INp=(33.5,-57),INm=(33.5,-51.5),USB=(33.5,-33.9),V5=(40.5,-24),G5=(45,-24),Bp=(61.5,-24),Bm=(66.5,-24))
    lx,ly,lsc=880,by+100,7.0
    s.rect(lx,ly,40*lsc,45*lsc,fill='#1f5fa8',stroke='#123a66',r=8)
    lad=lambda xb,yb:(lx+(-xb+53.5+20)*lsc, ly+(yb+46.5+22.5)*lsc)
    def lpin(x,y): s.dot(x,y,'#e9d27a',9); s.dot(x,y,'#123a66',3.5)
    for lab,key,wn in (('SOLAR +','INp',3),('SOLAR −','INm',2),('USB-C (opcja)','USB',18)):
        x,y=lad(*P_LAD[key]); lpin(x,y); s.text(x+24,y+6,lab,size=16,weight=800); s.badge(x+190,y,wn,r=13)
    for lab,key,wn in (('5V +','V5',4),('GND','G5','9+11'),('BAT +','Bp',5),('BAT −','Bm',7)):
        x,y=lad(*P_LAD[key]); lpin(x,y); s.text(x+5,y+22,lab,size=15,weight=800,rot=90)
        if isinstance(wn,int): s.badge(x,y+112,wn,r=13)
        else: s.badge(x,y+112,9,r=13); s.badge(x,y+142,11,r=13)
    s.text(786,by+bh-30,'Widok od góry, tak jak leży na tacce. GND: przewody 9 i 11.',size=16,fill=MUTED)
    cx,cy=1800,by+200
    s.o.append(f'<path d="M {cx-60} {cy+40} L {cx-60} {cy-52} Q {cx-60} {cy-82} {cx-30} {cy-82} L {cx+30} {cy-82} Q {cx+60} {cy-82} {cx+60} {cy-52} L {cx+60} {cy+40} Z" fill="#222" stroke="#000" stroke-width="2"/>')
    s.text(cx,cy-38,'18B20',size=18,anchor='middle',weight=800,fill='#ddd',family=MONO); s.text(cx,cy-8,'płaska strona',size=14,anchor='middle',fill='#bbb'); s.text(cx,cy+12,'(napis) do ciebie',size=14,anchor='middle',fill='#bbb')
    for i,(a,b,c) in enumerate((('1','GND','#2b3a48'),('2','DQ',col(20)),('3','VDD','#2b3a48'))):
        x=cx-40+i*40; s.line([(x,cy+40),(x,cy+170)],'#9aa0a6',6)
        s.text(x,cy+200,a,size=18,anchor='middle',weight=800,fill=c); s.text(x,cy+222,b,size=14,anchor='middle',weight=700,fill=c)
    s.line([(cx-40,cy+232),(cx-40,cy+262),(cx+40,cy+262),(cx+40,cy+232)],'#2b3a48',4)
    s.text(cx,cy+294,'1 i 3 razem → GND (J1-22)',size=17,anchor='middle',weight=800,fill='#2b3a48')
    s.text(cx,cy+322,'2 → IO5 (J1-5), przewód 20',size=17,anchor='middle',weight=800,fill=col(20))
    s.text(1486,by+bh-30,'Wkładasz nóżkami do góry w okno przegrody koszyka.',size=16,fill=MUTED)
    return s.save('G3_Mapy_pinow')

if __name__=='__main__':
    zasilanie(); sygnaly(); mapy(); print('ok')
