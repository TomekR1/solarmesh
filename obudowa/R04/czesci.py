"""Arkusz czesci do druku: miniatury wszystkich STL z druk/ z nazwa i liczba sztuk."""
import os, math, numpy as np, trimesh
os.environ.setdefault('PYOPENGL_PLATFORM', 'egl')
import pyrender
from PIL import Image, ImageDraw, ImageFont
from kroki import look
FB, FR = '/usr/share/fonts/opentype/inter/Inter-Bold.otf', '/usr/share/fonts/opentype/inter/Inter-Regular.otf'
PARTS = [  # plik, nazwa, sztuk, uwaga
 ('00_Proba_zamka_korpus', 'Próba zamka – korpus', '1', 'najpierw, z 1× 11 i 1× 12'),
 ('00_Proba_zamka_pokrywa', 'Próba zamka – pokrywa', '1', 'najpierw'),
 ('01_Korpus_R04', 'Korpus', '1', 'dnem do stołu, 5 obrysów, 30 %'),
 ('02_Pokrywa_R04', 'Pokrywa', '1', 'stroną zewnętrzną na stole'),
 ('11_Dzwignia_x7', 'Dźwignia zamka', '7', 'na boku jak w STL, 100 %'),
 ('12_Kablak_x7', 'Kabłąk zamka', '7', 'jak w STL, 100 %'),
 ('12B_Kablak_luzniejszy', 'Kabłąk +0,3 mm', 'opcja', 'gdy zamek za ciężko'),
 ('05_Tacka_E22P', 'Tacka E22P', '1', 'płasko'),
 ('13_Tacka_ESP32S3', 'Tacka ESP32-S3', '1', 'płasko'),
 ('14_Tacka_INA3221', 'Tacka INA3221', '1', 'płasko'),
 ('15_Tacka_Ladowarka_D', 'Tacka ładowarki (D)', '1', 'płasko'),
 ('06_Flex_3x21700_R04_czujnik', 'Koszyk 3×21700 (R04)', '1', 'okno na DS18B20'),
 ('08_Uszczelka_TPU', 'Uszczelka', '1', 'TPU, stopką do stołu'),
 ('03_Krzyzak', 'Krzyżak panelu', '1', 'z R03'),
 ('04_Dystans_x4', 'Dystans 8 mm', '4', 'z R03'),
 ('09_Siodlo_x2', 'Siodło masztu', '2', 'z R03'),
 ('10_Sworzen_x2', 'Sworzeń siodła', '2', 'z R03'),
]
def thumb(fn, col, size=(520, 360)):
    m = trimesh.load(fn); c = m.bounds.mean(0); r = np.linalg.norm(m.extents) / 2
    sc = pyrender.Scene(bg_color=[255, 255, 255, 255], ambient_light=[.25, .25, .25])
    sc.add(pyrender.Mesh.from_trimesh(m, material=pyrender.MetallicRoughnessMaterial(baseColorFactor=col, metallicFactor=.05, roughnessFactor=.6), smooth=False))
    d = np.array([1.0, -1.25, 1.05]); d /= np.linalg.norm(d); fov = 30
    eye = c + d * r / math.sin(math.radians(fov / 2)) * 1.05
    cp = look(eye, c, (0, 0, 1)); sc.add(pyrender.PerspectiveCamera(yfov=math.radians(fov), aspectRatio=size[0] / size[1]), pose=cp)
    sc.add(pyrender.DirectionalLight(intensity=2.0), pose=cp); sc.add(pyrender.DirectionalLight(intensity=1.4), pose=look(c + np.array([-200, -50, 300]), c, (0, 0, 1)))
    rr = pyrender.OffscreenRenderer(*size); img, _ = rr.render(sc); rr.delete(); return Image.fromarray(img)
cols, cw, ch = 4, 540, 470
rows = math.ceil(len(PARTS) / cols)
S = Image.new('RGB', (cols * cw + 40, rows * ch + 40), (255, 255, 255)); d = ImageDraw.Draw(S)
fb, fr, fn_ = ImageFont.truetype(FB, 30), ImageFont.truetype(FR, 23), ImageFont.truetype(FB, 24)
for k, (f, name, n, note) in enumerate(PARTS):
    x, y = 20 + (k % cols) * cw, 20 + (k // cols) * ch
    tpu = 'TPU' in f
    col = [.16, .16, .17, 1] if tpu else ([.95, .55, .2, 1] if f[:2] in ('11', '12') else [.56, .60, .67, 1])
    d.rounded_rectangle([x + 6, y + 6, x + cw - 6, y + ch - 6], radius=16, outline=(200, 208, 216), width=2, fill=(255, 255, 255))
    S.paste(thumb('druk/%s.stl' % f, col), (x + 10, y + 12))
    d.text((x + 22, y + 378), f.split('_')[0], font=fn_, fill=(214, 59, 59))
    d.text((x + 22 + d.textlength(f.split('_')[0], font=fn_) + 12, y + 375), name, font=fb, fill=(27, 43, 58))
    d.text((x + 22, y + 418), ('×%s · ' % n if n.isdigit() else n + ' · ') + note, font=fr, fill=(91, 107, 123))
S.save('Czesci_druk.png'); print('ok', S.size)
