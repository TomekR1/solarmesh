import zipfile, json, glob, os, numpy as np, xml.etree.ElementTree as ET, lib3mf
from shapely.geometry import MultiPoint, box
NS = {'m': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02', 'p': 'http://schemas.microsoft.com/3dmanufacturing/production/2015/06'}
wrapper = lib3mf.get_wrapper()
bad = 0
for f in sorted(glob.glob('/home/claude/r04/druk_3mf/*.3mf')):
    z = zipfile.ZipFile(f); names = z.namelist()
    for n in names:
        if n.endswith(('.model', '.config', '.rels', '.xml')) and not n.endswith('project_settings.config'):
            ET.fromstring(z.read(n))
    cfg = json.loads(z.read('Metadata/project_settings.config'))
    nf = len(cfg['filament_colour'])
    lens = {k: len(v) for k, v in cfg.items() if isinstance(v, list) and k.startswith('filament_') and k not in ('filament_retraction_length',)}
    odd = {k: l for k, l in lens.items() if l != nf}
    # lib3mf: odczyt i walidacja
    model = wrapper.CreateModel(); rd = model.QueryReader('3mf'); rd.SetStrictModeActive(False); rd.ReadFromFile(f)
    warns = [rd.GetWarning(i) for i in range(rd.GetWarningCount())]
    nmesh = 0; it = model.GetMeshObjects()
    while it.MoveNext(): nmesh += 1
    nbuild = 0; bi = model.GetBuildItems()
    # geometria z wlasnego parsera: pozycje elementow budowania
    main = ET.fromstring(z.read('3D/3dmodel.model'))
    comp = {o.get('id'): o.find('m:components/m:component', NS).get('{%s}path' % NS['p']) for o in main.find('m:resources', NS)}
    foot = []; zmin = []
    for item in main.find('m:build', NS):
        nbuild += 1
        t = [float(v) for v in item.get('transform').split()]; tx, ty, tz = t[9:12]
        sub = ET.fromstring(z.read(comp[item.get('objectid')].lstrip('/')))
        V = np.array([[float(v.get('x')), float(v.get('y')), float(v.get('z'))] for v in sub.iter('{%s}vertex' % NS['m'])])
        V = V + [tx, ty, tz]; zmin.append(V[:, 2].min())
        foot.append(MultiPoint(V[:, :2]).convex_hull)
    out = [i for i, p in enumerate(foot) if not box(0.5, 0.5, 255.5, 255.5).contains(p)]
    excl = [i for i, p in enumerate(foot) if p.intersects(box(0, 0, 18, 28))]
    ov = [(i, j) for i in range(len(foot)) for j in range(i + 1, len(foot)) if foot[i].buffer(1.5).intersects(foot[j])]
    ms = ET.fromstring(z.read('Metadata/model_settings.config'))
    objmeta = {o.get('id'): {m.get('key'): m.get('value') for m in o.findall('metadata') if m.get('key')} for o in ms.findall('object')}
    over = {v['name']: {k: x for k, x in v.items() if k not in ('name', 'extruder')} for v in objmeta.values() if len(v) > 2}
    ok = not odd and not out and not excl and not ov and abs(min(zmin)) < 1e-3 and abs(max(zmin)) < 1e-3 and nmesh == nbuild and set(objmeta) == set(comp)
    bad += not ok
    print(os.path.basename(f), '| meshes', nmesh, 'items', nbuild, '| lib3mf warnings', len(warns), warns[:2], '| poza stolem', out, '| strefa', excl, '| kolizje', ov,
          '| z0 %.4f..%.4f' % (min(zmin), max(zmin)), '| filamenty', nf, cfg['filament_settings_id'], odd or '', '| diff', cfg['different_settings_to_system'], '| obiektowe', over or '', '| OK' if ok else '| BLAD')
print('BLEDOW', bad)
