"""Czesci R03 (siodla, sworznie, krzyzak, dystanse) w polozeniu ze zlozenia R03 -> r03asm/*.stl.
R04 ma ten sam obrys, prowadnice siodel i rozstaw krzyzaka, wiec te czesci leza tak samo (sprawdza kroki.py).
Uzycie: python3 r03asm.py /sciezka/do/Zlozenie_R03.step"""
import sys, pathlib, cadquery as cq, trimesh
src = sys.argv[1] if len(sys.argv) > 1 else 'Zlozenie_R03.step'
out = pathlib.Path(__file__).resolve().parent / 'r03asm'; out.mkdir(exist_ok=True)
a = cq.Assembly.importStep(src)
def walk(asm, loc=None):
    for ch in asm.children:
        l = ch.loc if loc is None else loc * ch.loc
        yield ch.name, ch.obj, l
        yield from walk(ch, l)
want = ('Siodlo_0', 'Siodlo_1', 'Sworzen_0', 'Sworzen_1', '03_Krzyzak', '04_Dystans_x4', 'D-90_105.5', 'D90_-105.5', 'D90_105.5', '01_Korpus')
for n, o, l in walk(a):
    if o is None or n not in want: continue
    shp = o.val() if isinstance(o, cq.Workplane) else o
    fn = out / ('%s.stl' % n)
    cq.exporters.export(cq.Workplane().add(shp.moved(l)), str(fn), tolerance=.05, angularTolerance=.2)
    t = trimesh.load(fn); print(n, t.bounds.round(1).tolist(), t.is_watertight)
