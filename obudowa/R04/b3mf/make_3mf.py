"""Projekty Bambu Studio dla R04 -> ../druk_3mf/*.3mf"""
import os, sys, io, math, numpy as np, trimesh
os.environ.setdefault('PYOPENGL_PLATFORM', 'egl')
import pyrender
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
from bambu3mf import write_3mf, BED
D = '/home/claude/r04/druk/'
OUT = '/home/claude/r04/druk_3mf'; os.makedirs(OUT, exist_ok=True)
PETG, TPU = ('Generic PETG', '#8A8F96'), ('Generic TPU', '#202020')
FULL = {'sparse_infill_density': '100%'}

def look(eye, target, up=(0, 0, 1)):
    eye, target, up = [np.array(v, float) for v in (eye, target, up)]; f = target - eye; f /= np.linalg.norm(f)
    s = np.cross(f, up); s /= np.linalg.norm(s); u = np.cross(s, f)
    M = np.eye(4); M[:3, 0] = s; M[:3, 1] = u; M[:3, 2] = -f; M[:3, 3] = eye; return M

def thumb(col):
    def f(placed):
        sc = pyrender.Scene(bg_color=[0, 0, 0, 0], ambient_light=[.3, .3, .3])
        bed = trimesh.creation.box([BED, BED, 1]); bed.apply_translation([BED / 2, BED / 2, -0.5])
        sc.add(pyrender.Mesh.from_trimesh(bed, material=pyrender.MetallicRoughnessMaterial(baseColorFactor=[.25, .27, .3, 1], roughnessFactor=.9)))
        for (name, m, over, src), cx, cy, rot in placed:
            mm = m.copy(); c = (mm.bounds[0] + mm.bounds[1]) / 2; mm.apply_translation(-c)
            if rot: mm.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 0, 1]))
            mm.apply_translation([cx, cy, m.extents[2] / 2])
            cc = [1.0, .62, .2, 1] if over else col
            sc.add(pyrender.Mesh.from_trimesh(mm, material=pyrender.MetallicRoughnessMaterial(baseColorFactor=cc, roughnessFactor=.6), smooth=False))
        cp = look((128, -150, 330), (128, 118, 0)); sc.add(pyrender.PerspectiveCamera(yfov=math.radians(42)), pose=cp)
        sc.add(pyrender.DirectionalLight(intensity=2.2), pose=cp); sc.add(pyrender.DirectionalLight(intensity=1.2), pose=look((-100, 100, 300), (128, 128, 0)))
        r = pyrender.OffscreenRenderer(512, 512); img, _ = r.render(sc, flags=pyrender.RenderFlags.RGBA); r.delete()
        im = Image.fromarray(img); a, b = io.BytesIO(), io.BytesIO(); im.save(a, 'PNG'); im.resize((128, 128), Image.LANCZOS).save(b, 'PNG')
        return a.getvalue(), b.getvalue()
    return f

GRAY = [.62, .65, .70, 1]
JOBS = [
 ('SQ6RT_R04_1_Proba_zamka.3mf', '1 Proba zamka', PETG, {'wall_loops': '5', 'sparse_infill_density': '30%'},
  [(D + '00_Proba_zamka_korpus.stl', '00 Proba zamka - korpus', 1, {}), (D + '00_Proba_zamka_pokrywa.stl', '00 Proba zamka - pokrywa', 1, {}),
   (D + '11_Dzwignia_x7.stl', '11 Dzwignia', 1, FULL), (D + '12_Kablak_x7.stl', '12 Kablak', 1, FULL), (D + '12B_Kablak_luzniejszy.stl', '12B Kablak luzniejszy', 1, FULL)]),
 ('SQ6RT_R04_2_Korpus.3mf', '2 Korpus', PETG, {'wall_loops': '5', 'sparse_infill_density': '30%'}, [(D + '01_Korpus_R04.stl', '01 Korpus', 1, {})]),
 ('SQ6RT_R04_3_Pokrywa.3mf', '3 Pokrywa', PETG, {'wall_loops': '3', 'sparse_infill_density': '25%'}, [(D + '02_Pokrywa_R04.stl', '02 Pokrywa', 1, {})]),
 ('SQ6RT_R04_4_Tacki_koszyk_zamki.3mf', '4 Tacki, koszyk, zamki', PETG, {'wall_loops': '3', 'sparse_infill_density': '25%'},
  [(D + '06_Flex_3x21700_R04_czujnik.stl', '06 Koszyk 3x21700', 1, {}), (D + '13_Tacka_ESP32S3.stl', '13 Tacka ESP32-S3', 1, {}),
   (D + '15_Tacka_Ladowarka_D.stl', '15 Tacka ladowarki', 1, {}), (D + '14_Tacka_INA3221.stl', '14 Tacka INA3221', 1, {}),
   (D + '05_Tacka_E22P.stl', '05 Tacka E22P', 1, {}), (D + '12_Kablak_x7.stl', '12 Kablak', 7, FULL), (D + '11_Dzwignia_x7.stl', '11 Dzwignia', 7, FULL)]),
 ('SQ6RT_R04_5_Uszczelka_TPU.3mf', '5 Uszczelka TPU', TPU, {}, [(D + '08_Uszczelka_TPU.stl', '08 Uszczelka', 1, {})]),
 ('SQ6RT_R03_6_Krzyzak_opcja.3mf', '6 Krzyzak (R03)', PETG, {'wall_loops': '4', 'sparse_infill_density': '30%'}, [(D + '03_Krzyzak.stl', '03 Krzyzak', 1, {})]),
 ('SQ6RT_R03_7_Siodla_sworznie_dystanse_opcja.3mf', '7 Siodla, sworznie, dystanse (R03)', PETG, {'wall_loops': '4', 'sparse_infill_density': '40%'},
  [(D + '09_Siodlo_x2.stl', '09 Siodlo', 2, {}), (D + '10_Sworzen_x2.stl', '10 Sworzen', 2, {}), (D + '04_Dystans_x4.stl', '04 Dystans', 4, {})]),
]
if __name__ == '__main__':
    for fn, name, (fil, colour), over, items in JOBS:
        placed = write_3mf(os.path.join(OUT, fn), name, fil, colour, over, items, thumb=thumb(GRAY if fil != 'Generic TPU' else [.15, .15, .16, 1]))
        print('ok', fn, len(placed), 'obiektow', os.path.getsize(os.path.join(OUT, fn)) // 1024, 'kB')
