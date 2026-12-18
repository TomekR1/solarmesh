import json, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch, Circle
lay=json.load(open('layout.json')); BY=lay['BY']; AX=lay['AX']; WIN=lay['WIN']; NOTCH=lay['NOTCH']; GH=lay['GH']
fig,ax=plt.subplots(figsize=(15.1,6.9)); ax.set_aspect('equal'); ax.axis('off')
fc='#cfd4dc'
def dim(x0,y0,x1,y1,t,off=(0,0),**k):
    t=t.replace('.',',')
    ax.annotate('',(x0,y0),(x1,y1),arrowprops=dict(arrowstyle='<->',lw=1))
    ax.text((x0+x1)/2+off[0],(y0+y1)/2+off[1],t,ha='center',va='center',fontsize=11,bbox=dict(fc='w',ec='none',pad=1),**k)
# A: dlugosc od slupka (y=BY+0.3) do sciany (72), wysokosc 4.4..38
LA=72-(BY+0.3); HA=38-4.4; ox,oy=0,0
ax.add_patch(Rectangle((ox,oy),LA,HA,fc=fc,ec='k',lw=1.2))
for y0,y1,_ in (WIN,NOTCH):
    ax.add_patch(Rectangle((ox+y0-(BY+0.3),oy),y1-y0,WIN[2]-4.4,fc='w',ec='k',lw=1.2))
hx=GH[0]-(BY+0.3); hz=GH[1]-4.4
ax.add_patch(Circle((ox+hx,oy+hz),1.6,fc='w',ec='k',lw=1.2))
dim(ox,oy-3,ox+LA,oy-3,'%.1f'%LA); dim(ox-3,oy,ox-3,oy+HA,'%.1f'%HA,off=(-2.5,0))
w0=WIN[0]-(BY+0.3); n0=NOTCH[0]-(BY+0.3)
dim(ox,oy+HA*0.36,ox+w0,oy+HA*0.36,'%.1f'%w0,off=(0,-2.4)); dim(ox+w0,oy+WIN[2]-4.4+1.6,ox+w0+8,oy+WIN[2]-4.4+1.6,'8')
dim(ox+n0,oy+WIN[2]-4.4+1.6,ox+n0+8,oy+WIN[2]-4.4+1.6,'8'); dim(ox+LA+2.2,oy,ox+LA+2.2,oy+WIN[2]-4.4,'%.1f'%(WIN[2]-4.4),off=(2.6,0))
dim(ox+w0+8,oy+HA*0.58,ox+n0,oy+HA*0.58,'%.1f'%(n0-w0-8),off=(0,2.2))
dim(ox,oy+hz+3.2,ox+hx,oy+hz+3.2,'%.1f'%hx,off=(0,1.8)); dim(ox+hx+2.6,oy+hz,ox+hx+2.6,oy+HA,'%.1f'%(HA-hz),off=(2.4,0))
ax.text(ox+hx,oy+hz-3.3,'Ø3,2 masa',ha='center',fontsize=9)
ax.text(ox+LA/2,oy+HA+9,'A  pionowa ×1',ha='center',fontsize=13); ax.text(ox+LA/2,oy+HA+5.5,'okno: 5V/GND/EN radia  ·  wycięcie: SPI',ha='center',fontsize=10.5)
ax.text(ox,oy+HA+1.5,'lewa krawędź = przy słupku, dół = dno',fontsize=8.5)
# B
LB=(AX-0.3)-(-88.5); ox=70
ax.add_patch(Rectangle((ox,oy),LB,HA,fc=fc,ec='k',lw=1.2)); dim(ox,oy-3,ox+LB,oy-3,'%.1f'%LB); dim(ox-3,oy,ox-3,oy+HA,'%.1f'%HA,off=(-2.5,0))
ax.text(ox+LB/2,oy+HA+9,'B  pozioma ×1',ha='center',fontsize=13); ax.text(ox,oy+HA+1.5,'końce w słupkach; przy ścianie zostaje 3 mm na koncentryk',fontsize=8.5)
# C
LC,HC=66.2,71.7-BY+0.5; ox=150
ax.add_patch(FancyBboxPatch((ox,oy),LC,HC,boxstyle='round,pad=0,rounding_size=6',fc=fc,ec='k',lw=1.2))
dim(ox,oy-3,ox+LC,oy-3,'%.1f'%LC); dim(ox-3,oy,ox-3,oy+HC,'%.1f'%HC,off=(-2.5,0))
ax.text(ox+LC/2,oy+HC/2,'narożniki R6\n(albo ścięte 5×5)',ha='center',va='center',fontsize=10)
ax.text(ox+LC/2,oy+HA+9,'C  daszek komory ×1',ha='center',fontsize=13)
ax.set_xlim(-12,222); ax.set_ylim(-26,58)
ax.text(105,55,'R04 – ekran komory radiowej: blacha Al 1,0 mm albo laminat FR4 1,0 mm (mm, tolerancja −0,5/+0)',ha='center',fontsize=14)
ax.text(105,-15,'Masa: Al się nie lutuje → w otwór Ø3,2 blachy A śruba M3×8, nakrętka, 2 podkładki ząbkowane, oczko przewodu 19 (pin 12 E22P).',ha='center',fontsize=10.5)
ax.text(105,-19.5,'Daszek C leży na krawędziach A i B (dociska go pokrywa) – pewniej: pasek taśmy miedzianej na styku C–A. Laminat FR4: wszystko lutujesz. Zadziory usunąć.',ha='center',fontsize=10.5)
plt.savefig('Blachy_Al_R04.png',dpi=100,bbox_inches='tight')
