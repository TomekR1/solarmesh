"""Rendery etapow montazu R04 (pyrender, EGL). Nowe czesci w kolorze, wczesniejsze wyszarzone."""
import os, sys, json, math, numpy as np, trimesh
os.environ.setdefault('PYOPENGL_PLATFORM', 'egl')
import pyrender
from PIL import Image
from shapely.geometry import Point, box as sbox
from shapely.ops import unary_union

L = json.load(open('layout.json'))
def ld(n): return trimesh.load(n)
def cyl(r, p0, p1, sec=48):
    p0, p1 = np.array(p0, float), np.array(p1, float); v = p1 - p0; h = np.linalg.norm(v)
    m = trimesh.creation.cylinder(radius=r, height=h, sections=sec)
    m.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], v / h)); m.apply_translation((p0 + p1) / 2); return m
def hexn(r, p0, p1): return cyl(r, p0, p1, sec=6)
def bx(x0, x1, y0, y1, z0, z1):
    m = trimesh.creation.box([x1 - x0, y1 - y0, z1 - z0]); m.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return m
cat = trimesh.util.concatenate

# ---- przepusty na zewnatrz/wewnatrz (uproszczone)
NX, SMAX, GLX = L['NX'], L['SMAX'], L['GLX']
N_out = cat([cyl(8.0, [NX, -96, 26], [NX, -79, 26]), hexn(11.5, [NX, -79.2, 26], [NX, -76.6, 26]), ld('asm_x_Nin.stl')])
SMA = cat([cyl(3.2, [SMAX, 79, 24], [SMAX, 88, 24]), hexn(4.4, [SMAX, 79, 24], [SMAX, 81.5, 24]), ld('asm_x_SMAin.stl')])
GL = cat([cyl(9.0, [GLX, 79, 24], [GLX, 93, 24]), hexn(10.0, [GLX, 79, 24], [GLX, 85, 24]), ld('asm_x_GLin.stl'),
          cyl(1.6, [GLX - 2.2, 93, 24], [GLX - 2.2, 112, 24]), cyl(1.6, [GLX + 2.2, 93, 24], [GLX + 2.2, 112, 24])])

C = dict(body=[.50, .52, .55, 1], lid=[.42, .44, .47, 1], tray=[.95, .52, .15, 1], flex=[.80, .82, .85, 1], cell=[.20, .40, .80, 1],
         tie=[.12, .12, .12, 1], ds=[.08, .08, .08, 1], dsw=[1, .44, .26, 1], e22=[.16, .52, .27, 1], ina=[.45, .25, .65, 1],
         lad=[.12, .37, .66, 1], esp=[.13, .13, .14, 1], pins=[.85, .70, .25, 1], steel=[.74, .76, .79, 1], al=[.86, .88, .91, 1],
         coax=[.86, .64, .10, 1], brass=[.80, .76, .62, 1], lever=[.95, .52, .15, 1], bail=[.98, .84, .25, 1], cross=[.18, .58, .64, 1],
         saddle=[.95, .52, .15, 1], pin=[.98, .84, .25, 1], mast=[.62, .64, .67, 1], clamp=[.80, .82, .85, 1], panel=[.09, .13, .26, 1])
GREY = np.array([.74, .75, .77, 1])
def mute(c): c = np.array(c, float); return list(.45 * c + .55 * GREY)

levers = [(ld('asm_lever%d.stl' % i), C['lever']) for i in range(7)]
bails = [(ld('asm_bail%d.stl' % i), C['bail']) for i in range(7)]
screws = [(ld('asm_x_sruby%d.stl' % i), C['steel']) for i in range(7)]
STEPS = [
 ('K1', [(N_out, C['brass']), (SMA, C['brass']), (GL, C['brass'])]),
 ('K2', [(ld('asm_x_opaski.stl'), C['tie']), (ld('asm_flex.stl'), C['flex']), (ld('asm_cells.stl'), C['cell']),
         (ld('asm_x_DS18B20.stl'), C['ds']), (ld('asm_x_DS18B20nozki.stl'), C['steel']), (ld('asm_x_przewodDS.stl'), C['dsw'])]),
 ('K3', [(ld('asm_tray.stl'), C['tray']), (ld('asm_esp.stl'), C['tray']), (ld('asm_ina.stl'), C['tray']), (ld('asm_lad.stl'), C['tray']),
         (ld('asm_x_E22P.stl'), C['e22']), (ld('asm_x_INAboard.stl'), C['ina']), (ld('asm_x_LADboard.stl'), C['lad']),
         (ld('asm_x_ESPboard.stl'), C['esp']), (ld('asm_x_ESPpins1.stl'), C['pins']), (ld('asm_x_ESPpins3.stl'), C['pins']),
         (ld('asm_x_lbySrub.stl'), C['steel'])]),
 ('K4', [(ld('asm_alA.stl'), C['al']), (ld('asm_alB.stl'), C['al']), (ld('asm_x_coax868.stl'), C['coax']),
         (ld('asm_x_IPEXwtyk.stl'), C['brass']), (ld('asm_x_srubaMasy.stl'), C['steel'])]),
 ('K5', [(ld('asm_alC.stl'), C['al'])]),
]
BODY = (ld('asm_body.stl'), C['body'])

from PIL import ImageDraw, ImageFont
FB = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'
def annotate(im, labels, proj):
    d = ImageDraw.Draw(im); f = ImageFont.truetype(FB, 33)
    items = []
    for text, p, side, dy in labels:
        ax, ay = proj(p); lines = text.split('\n'); w = max(d.textlength(l, font=f) for l in lines); h = 42 * len(lines) + 16
        items.append(dict(lines=lines, ax=ax, ay=ay, side=side, w=w, h=h, ly=ay + dy - h / 2))
    for sd in ('L', 'R'):                      # rozsun etykiety po jednej stronie, zeby sie nie nakladaly
        g = sorted([i for i in items if i['side'] == sd], key=lambda i: i['ly'])
        for k, i in enumerate(g):
            i['ly'] = max(i['ly'], 10 if k == 0 else g[k - 1]['ly'] + g[k - 1]['h'] + 14)
        if g and g[-1]['ly'] + g[-1]['h'] > im.height - 10:
            sh = g[-1]['ly'] + g[-1]['h'] - (im.height - 10)
            for i in g: i['ly'] -= sh
            for k, i in enumerate(g): i['ly'] = max(i['ly'], 10 if k == 0 else g[k - 1]['ly'] + g[k - 1]['h'] + 14)
    for i in items:
        lines, ax, ay, side, w, h, ly = i['lines'], i['ax'], i['ay'], i['side'], i['w'], i['h'], i['ly']
        lx = 20 if side == 'L' else im.width - 20 - w - 28
        ex = lx + w + 28 if side == 'L' else lx
        d.line([(ex, ly + h / 2), (ax, ay)], fill=(40, 52, 66), width=3)
        d.ellipse([ax - 7, ay - 7, ax + 7, ay + 7], fill=(214, 59, 59), outline=(255, 255, 255), width=2)
        d.rounded_rectangle([lx, ly, lx + w + 28, ly + h], radius=10, fill=(255, 255, 255), outline=(40, 52, 66), width=2)
        for i, l in enumerate(lines): d.text((lx + 14, ly + 8 + 42 * i), l, font=f, fill=(27, 43, 58))
def look(eye, target, up):
    eye, target, up = [np.array(v, float) for v in (eye, target, up)]; f = target - eye; f /= np.linalg.norm(f)
    s = np.cross(f, up); s /= np.linalg.norm(s); u = np.cross(s, f)
    m = np.eye(4); m[:3, 0] = s; m[:3, 1] = u; m[:3, 2] = -f; m[:3, 3] = eye; return m

def render(items, eye, target, fn, up=(0, 0, 1), fov=34, size=(1600, 1100), metal=(), labels=None):
    sc = pyrender.Scene(bg_color=[255, 255, 255, 255], ambient_light=[.22, .22, .22])
    for m, col in items:
        met = .55 if col in metal else .05
        mat = pyrender.MetallicRoughnessMaterial(baseColorFactor=col, metallicFactor=met, roughnessFactor=.62)
        sc.add(pyrender.Mesh.from_trimesh(m, material=mat, smooth=False))
    cp = look(eye, target, up); sc.add(pyrender.PerspectiveCamera(yfov=math.radians(fov)), pose=cp)
    sc.add(pyrender.DirectionalLight(intensity=1.7), pose=cp)
    sc.add(pyrender.DirectionalLight(intensity=1.5), pose=look((-250, 150, 420), (0, 0, 0), (0, 0, 1)))
    sc.add(pyrender.DirectionalLight(intensity=0.7), pose=look((300, -300, 150), (0, 0, 0), (0, 0, 1)))
    r = pyrender.OffscreenRenderer(*size); c, _ = r.render(sc); r.delete()
    im = Image.fromarray(c); diff = Image.eval(im.convert('L'), lambda v: 255 if v < 250 else 0)
    bb = diff.getbbox() or (0, 0, im.width, im.height)
    pad = (330, 40, 330, 40) if labels else (30, 30, 30, 30)
    box_ = (bb[0] - pad[0], bb[1] - pad[1], bb[2] + pad[2], bb[3] + pad[3])
    canvas = Image.new('RGB', (box_[2] - box_[0], box_[3] - box_[1]), (255, 255, 255))
    canvas.paste(im, (-box_[0], -box_[1]))
    inv = np.linalg.inv(cp); t = math.tan(math.radians(fov) / 2); asp = size[0] / size[1]
    def proj(p):
        q = inv @ np.array([*p, 1.0]); x = (q[0] / -q[2]) / (t * asp); y = (q[1] / -q[2]) / t
        return ((x + 1) / 2 * size[0] - box_[0], (1 - y) / 2 * size[1] - box_[1])
    if labels: annotate(canvas, labels, proj)
    canvas.save(fn); print('ok', fn, canvas.size)

EYE, TGT = (35, 235, 300), (0, 2, 12)
LAB = {
 'K1': [('gniazdo N\nnakrętka z zewnątrz', (NX, -92, 34), 'R', -40), ('dławik M12 (panel)\nnakrętka w kieszeni od środka', (GLX, 92, 30), 'L', 60),
        ('SMA Wi-Fi\nnakrętka z zewnątrz', (SMAX, 86, 28), 'L', 160)],
 'K2': [('koszyk 06 + 3 × 21700', (-30, -40, 30), 'R', -60), ('2 opaski 4,8 mm\npod mostkami', (-50, 31, 34), 'R', 120),
        ('DS18B20 w oknie przegrody\n(nóżki do góry)', (-36.2, -20.4, 30), 'R', 20), ('przewód 20 → K9', (-4, 20, 35), 'L', 40)],
 'K3': [('ładowarka (D) · tacka 15', (53.5, -46.5, 28.6), 'L', -40), ('INA3221 · tacka 14', (56.5, 4, 19.9), 'L', 40),
        ('ESP32-S3 · tacka 13\n(zatrzask)', (16, 51.5, 33.3), 'L', 120), ('E22P · tacka 05', (-60, 54.6, 16.6), 'R', 80),
        ('tacki: M3 × 8 (×8)', (-85.3, 66, 16), 'R', 160)],
 'K4': [('blacha A', (-27, 50, 38), 'R', -60), ('blacha B', (-60, 36.8, 38), 'R', -150), ('koncentryk 868 → IPEX', (-91.3, 0, 28), 'R', -250),
        ('śruba masy M3 × 8\n+ oczko przewodu 19', (-28, 64, 30), 'R', 60)],
 'K5': [('daszek C na półkach', (-60, 54, 39), 'R', -60)],
}
def steps(view=None):
    done = []
    for k, (name, new) in enumerate(STEPS):
        items = [BODY] + [(m, mute(c)) for m, c in done] + new
        render(items, EYE, TGT, 'krok_%s.png' % name, labels=LAB.get(name))
        done += new
    return done

def cover():
    allp = sum((n for _, n in STEPS[:4]), [])
    render([BODY] + allp, (35, 235, 300), (0, 2, 12), 'okladka_wnetrze.png', size=(1800, 1240))
    items = [BODY, (ld('asm_lid.stl'), C['lid'])] + levers + bails + screws + [(N_out, C['brass']), (SMA, C['brass']), (GL, C['brass'])]
    render(items, (250, 300, 230), (10, 0, 22), 'okladka_zamknieta.png', fov=36, size=(1800, 1240))

def closed():
    items = [BODY, (ld('asm_lid.stl'), C['lid'])] + levers + bails + screws + [(N_out, C['brass']), (SMA, C['brass']), (GL, C['brass'])]
    render(items, (250, 300, 230), (10, 0, 22), 'krok_K6.png', fov=36,
           labels=[('dźwignia 11 + kabłąk 12\n(7 zamków)', (30, 86, 30), 'L', -20), ('pokrywa 02 (uszczelka 08\nw rowku korpusu)', (-20, -20, 51), 'R', -40),
                   ('prowadnice siodeł', (113, 43, 30), 'R', 60), ('dławik M12', (GLX, 95, 24), 'L', 120), ('SMA Wi-Fi', (SMAX, 88, 24), 'L', 200)])
    # zamek z bliska (stacja x=30, y=+79), od strony lbow srub
    P0, P1 = L['P']; Au, Av = L['Au'], L['Av']; BW = L['BW']
    render([BODY, (ld('asm_lid.stl'), C['lid'])] + levers + bails + screws + [(SMA, C['brass']), (GL, C['brass'])], (-30, 178, 62), (30, 84, 30), 'krok_zamek.png', fov=26,
           labels=[('oś dźwigni: M3 × 16', (30 - 9, 79 + Au, Av), 'L', -60), ('oś kabłąka: M3 × 30', (30 - BW - 4.5, 79 + P0, P1), 'L', 60),
                   ('dźwignia 11', (30, 79 + 5.5, 12), 'R', 80), ('kabłąk 12', (30 + BW + 1.5, 79 + 7, 40), 'R', -40),
                   ('zaczep pokrywy', (30, 79 + Au, 51), 'R', -150)])

def mount():
    sad = [(ld('r03asm/Siodlo_%d.stl' % i), C['saddle']) for i in (0, 1)]
    pins = [(ld('r03asm/Sworzen_%d.stl' % i), C['pin']) for i in (0, 1)]
    cross = [(ld('r03asm/03_Krzyzak.stl'), C['cross'])] + [(ld('r03asm/%s.stl' % n), C['cross']) for n in ('04_Dystans_x4', 'D-90_105.5', 'D90_-105.5', 'D90_105.5')]
    r = 20.0; mx = 130 + r / math.sin(math.radians(60)); mz = 42
    mast = cyl(r, [mx, -330, mz], [mx, 330, mz], 64)
    clamps = []
    for yc in (-43, 43):
        hull = unary_union([Point(mx, mz).buffer(r + 1.0, 64), sbox(118.0, 3.0, 124.0, 80.0)]).convex_hull
        ring = hull.difference(hull.buffer(-1.0))
        m = trimesh.creation.extrude_polygon(ring, 12.0)     # w XY, wyciagniete w Z -> obrot do XZ
        T = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float); m.apply_transform(T); m.apply_translation([0, yc - 6, 0])
        clamps.append((m, C['clamp']))
    panel = [(bx(-170, 170, -116, 116, -33, -16), C['panel']), (bx(-170, 170, -116, 116, -33.2, -31), [.80, .82, .85, 1])]
    bolts = [(cyl(2.5, [sx * 90, sy * 105.5, -36], [sx * 90, sy * 105.5, 4]), C['steel']) for sx in (-1, 1) for sy in (-1, 1)]
    box_ = [BODY, (ld('asm_lid.stl'), C['lid'])] + levers + bails + screws + [(N_out, C['brass']), (SMA, C['brass']), (GL, C['brass'])]
    render(box_ + sad + pins + cross + clamps + panel + bolts + [(mast, C['mast'])], (420, 120, 360), (40, 0, 5), 'krok_K7.png', up=(0, -1, 0), fov=40,
           labels=[('siodło 09 + sworzeń 10\n(×2, przed pokrywą)', (128, -40, 66), 'R', -80), ('obejma ślimakowa\nprzez kanał siodła', (122, 43, 78), 'R', 90),
                   ('maszt Ø 30–40', (mx, 110, mz + r), 'R', 60), ('krzyżak 03: 4 × M3 × 14\n+ podkładka (od spodu)', (-80, 93.7, -4), 'L', -40),
                   ('dystanse 04 (×4), M5 × 25\nz nakrętką samohamowną', (-90, 105.5, -12), 'L', 60), ('panel 18 V 10 W', (165, -60, -16), 'L', -120)])
    # kontrola: maszt dotyka siodel, nie wchodzi w korpus
    for m, _ in sad:
        i = trimesh.boolean.intersection([m, mast], engine='manifold'); print('maszt∩siodlo %.2f mm3' % (0 if i.is_empty else i.volume))
    i = trimesh.boolean.intersection([BODY[0], mast], engine='manifold'); print('maszt∩korpus %.2f' % (0 if i.is_empty else i.volume))

if __name__ == '__main__':
    what = sys.argv[1:] or ['steps', 'closed', 'mount', 'cover']
    if 'steps' in what: steps()
    if 'closed' in what: closed()
    if 'mount' in what: mount()
    if 'cover' in what: cover()
