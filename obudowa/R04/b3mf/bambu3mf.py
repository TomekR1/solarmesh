"""Projekty 3MF dla Bambu Studio (P1S 0.4) z ustawieniami: format jak zapis Bambu Studio 02.00.02.57.
Konfiguracja projektu: presety systemowe P1S / 0.20mm Standard @BBL X1C / Generic PETG|TPU (profile z tagu v02.00.02.57),
lista different_settings_to_system zawiera nasze zmiany, wiec reszte Bambu Studio bierze ze swoich aktualnych presetow.
"""
import os, sys, json, math, uuid, zipfile, io, numpy as np, trimesh
sys.path.insert(0, os.path.dirname(__file__))
from profiles import flatten, IDX

VERSION = '02.00.02.57'
TEMPLATE = json.load(open(os.path.join(os.path.dirname(__file__), 'template_project_settings.json')))
PRINTER, PROCESS = 'Bambu Lab P1S 0.4 nozzle', '0.20mm Standard @BBL X1C'
BED = 256.0
EXCL = (0, 0, 18, 28)          # bed_exclude_area P1S (x0,y0,x1,y1)

def project_config(filament, colour, proc_over):
    m, p, f = flatten('machine', PRINTER), flatten('process', PROCESS), flatten('filament', filament)
    cfg = {}
    for k, tv in TEMPLATE.items():
        if k in m: v = m[k]
        elif k in p: v = p[k]
        elif k in f: v = f[k]
        elif isinstance(tv, list) and len(tv) == 8: v = [tv[0]]            # wektory na filament (szablon ma 8 filamentow)
        else: v = tv
        cfg[k] = v
    # wektory filamentu z szablonu (PLA na A1), ktorych presety PETG/TPU nie definiuja - usun, zostana wartosci domyslne
    for k in ('extruder_ams_count', 'enable_overhang_bridge_fan', 'enable_pressure_advance', 'filament_change_length', 'filament_printable',
              'first_x_layer_fan_speed', 'overhang_threshold_participating_cooling', 'pressure_advance'):
        if k not in f: cfg.pop(k, None)
    fid = f.get('filament_id') or IDX[('filament', filament)].get('filament_id') or ''
    cfg.update({
        'version': VERSION, 'from': 'project', 'name': 'project_settings',
        'printer_settings_id': PRINTER, 'print_settings_id': PROCESS, 'filament_settings_id': [filament],
        'print_compatible_printers': IDX[('process', PROCESS)]['compatible_printers'],
        'curr_bed_type': 'Textured PEI Plate', 'filament_colour': [colour], 'default_filament_colour': [''],
        'filament_ids': [fid], 'filament_map': ['1'], 'filament_self_index': ['1'], 'filament_extruder_variant': ['Direct Drive Standard'],
        'flush_volumes_matrix': ['0'], 'flush_volumes_vector': ['140', '140'], 'flush_multiplier': ['1'],
        'wipe_tower_x': ['165'], 'wipe_tower_y': ['216'], 'filament_notes': '', 'printer_notes': '', 'process_notes': '',
    })
    for k, v in proc_over.items(): cfg[k] = v
    # roznice wzgledem presetow systemowych: [proces, filament, drukarka]. Klucze o tej samej wartosci co system (layer_height,
    # filament_type, nozzle_diameter) sa po to, zeby kazda sekcja miala liste - wtedy reszte wartosci BS bierze z wlasnych presetow.
    proc_keys = sorted(set(proc_over) | {'layer_height'})
    cfg['different_settings_to_system'] = [';'.join(proc_keys), 'filament_type', 'nozzle_diameter']
    missing = [k for k in ('layer_height', 'filament_type', 'nozzle_diameter') if k not in cfg]
    assert not missing, missing
    return dict(sorted(cfg.items()))

def pack(parts):
    """parts: lista (nazwa, mesh, over, filament) juz rozwinieta o sztuki. Zwraca [(.., x, y, rot)] - polka po polce od tylu stolu."""
    if len(parts) == 1:
        return [(parts[0], BED / 2, BED / 2, 0)]
    gap, edge = 7.0, 8.0
    order = sorted(parts, key=lambda q: -max(q[1].extents[0], q[1].extents[1]) * min(q[1].extents[0], q[1].extents[1]))
    out, rows = [], []
    y_top = BED - edge; x = edge + 0.0; row_h = 0.0; row = []
    for q in order:
        ex, ey = q[1].extents[0], q[1].extents[1]
        rot = 90 if ex < ey and ey <= BED - 2 * edge else 0          # dluzszy bok wzdluz X - nizsze polki
        w, h = (ey, ex) if rot else (ex, ey)
        if x + w > BED - edge:                                      # nowa polka
            y_top -= row_h + gap; x = edge; row_h = 0.0
        cx, cy = x + w / 2, y_top - h / 2
        if cx - w / 2 < EXCL[2] + 3 and cy - h / 2 < EXCL[3] + 3:   # nie wchodz w strefe wykluczona (przod-lewo)
            x = EXCL[2] + 3; cx = x + w / 2
        out.append((q, cx, cy, rot)); x += w + gap; row_h = max(row_h, h)
    lo = min(cy - (q[1].extents[0] if r else q[1].extents[1]) / 2 for q, cx, cy, r in out)
    if lo < edge: raise RuntimeError('nie miesci sie na stole')
    # wycentruj calosc w pionie
    hi = max(cy + (q[1].extents[0] if r else q[1].extents[1]) / 2 for q, cx, cy, r in out)
    dy = (BED - hi - lo) / 2 - 0.0
    xs = [(cx - (q[1].extents[1] if r else q[1].extents[0]) / 2, cx + (q[1].extents[1] if r else q[1].extents[0]) / 2) for q, cx, cy, r in out]
    dx = (BED - max(b for a, b in xs) - min(a for a, b in xs)) / 2
    def wh(q, r): return (q[1].extents[1], q[1].extents[0]) if r else (q[1].extents[0], q[1].extents[1])
    def valid(sx, sy):
        for q, cx, cy, r in out:
            w, h = wh(q, r); x0, y0, x1, y1 = cx + sx - w / 2, cy + sy - h / 2, cx + sx + w / 2, cy + sy + h / 2
            if x0 < edge - 1e-6 or y0 < edge - 1e-6 or x1 > BED - edge + 1e-6 or y1 > BED - edge + 1e-6: return False
            if x0 < EXCL[2] + 3 and y0 < EXCL[3] + 3: return False
        return True
    for sx, sy in ((dx, dy), (dx, 0.0), (0.0, dy), (0.0, 0.0)):
        if valid(sx, sy): break
    else:
        raise RuntimeError('uklad poza stolem')
    return [(q, cx + sx, cy + sy, r) for q, cx, cy, r in out]

def fmt(a): return ' '.join(('%.9g' % v) for v in a)

def write_3mf(path, plate_name, filament, colour, proc_over, items, thumb=None):
    """items: lista (plik_stl, nazwa, sztuk, nadpisania_obiektu)"""
    parts = []
    for stl, name, n, over in items:
        m = trimesh.load(stl); m.merge_vertices()
        for i in range(n):
            parts.append((name if n == 1 else '%s %d' % (name, i + 1), m, over, os.path.basename(stl)))
    placed = pack(parts)
    K = len(placed)
    objs_xml, rels, objfiles, build, ms_objs, plate_inst, assemble = [], [], {}, [], [], [], []
    for k, ((name, m, over, src), cx, cy, rot) in enumerate(placed, 1):
        c = (m.bounds[0] + m.bounds[1]) / 2
        V = m.vertices - c
        if rot:
            V = V @ np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]], float)      # obrot 90 st. wokol Z (w siatce)
        hz = m.extents[2] / 2
        sub_id, top_id = k, K + k
        buf = io.StringIO()
        buf.write('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
                  'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
                  ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n <resources>\n')
        buf.write(f'  <object id="{sub_id}" p:UUID="{uuid.uuid4()}" type="model">\n   <mesh>\n    <vertices>\n')
        for v in V: buf.write(f'     <vertex x="{v[0]:.5f}" y="{v[1]:.5f}" z="{v[2]:.5f}"/>\n')
        buf.write('    </vertices>\n    <triangles>\n')
        for t in m.faces: buf.write(f'     <triangle v1="{t[0]}" v2="{t[1]}" v3="{t[2]}"/>\n')
        buf.write('    </triangles>\n   </mesh>\n  </object>\n </resources>\n <build/>\n</model>\n')
        fpath = f'3D/Objects/object_{k}.model'; objfiles[fpath] = buf.getvalue()
        rels.append(f' <Relationship Target="/{fpath}" Id="rel-{k}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
        objs_xml.append(f'  <object id="{top_id}" p:UUID="{uuid.uuid4()}" type="model">\n   <components>\n'
                        f'    <component p:path="/{fpath}" objectid="{sub_id}" p:UUID="{uuid.uuid4()}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n   </components>\n  </object>')
        tr = f'1 0 0 0 1 0 0 0 1 {cx:.6f} {cy:.6f} {hz:.6f}'
        build.append(f'  <item objectid="{top_id}" p:UUID="{uuid.uuid4()}" transform="{tr}" printable="1"/>')
        md = ''.join(f'    <metadata key="{key}" value="{val}"/>\n' for key, val in over.items())
        ms_objs.append(f'  <object id="{top_id}">\n    <metadata key="name" value="{name}"/>\n    <metadata key="extruder" value="1"/>\n{md}'
                       f'    <metadata face_count="{len(m.faces)}"/>\n    <part id="{sub_id}" subtype="normal_part">\n      <metadata key="name" value="{src}"/>\n'
                       f'      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n      <metadata key="source_file" value="{src}"/>\n'
                       f'      <metadata key="source_object_id" value="0"/>\n      <metadata key="source_volume_id" value="0"/>\n'
                       f'      <metadata key="source_offset_x" value="{c[0]:.6f}"/>\n      <metadata key="source_offset_y" value="{c[1]:.6f}"/>\n      <metadata key="source_offset_z" value="{c[2]:.6f}"/>\n'
                       f'      <mesh_stat face_count="{len(m.faces)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>\n'
                       f'    </part>\n  </object>')
        plate_inst.append(f'    <model_instance>\n      <metadata key="object_id" value="{top_id}"/>\n      <metadata key="instance_id" value="0"/>\n'
                          f'      <metadata key="identify_id" value="{100 + k}"/>\n    </model_instance>')
        assemble.append(f'   <assemble_item object_id="{top_id}" instance_id="0" transform="{tr}" offset="0 0 0" />')
    today = '2026-12-19'
    main = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
            f' <metadata name="Application">BambuStudio-{VERSION}</metadata>\n <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
            f' <metadata name="Copyright"></metadata>\n <metadata name="CreationDate">{today}</metadata>\n <metadata name="Description">SQ6RT Solar R04 - {plate_name}</metadata>\n'
            f' <metadata name="Designer">SQ6RT</metadata>\n <metadata name="DesignerCover"></metadata>\n <metadata name="DesignerUserId"></metadata>\n <metadata name="License"></metadata>\n'
            f' <metadata name="ModificationDate">{today}</metadata>\n <metadata name="Origin"></metadata>\n'
            + (' <metadata name="Thumbnail_Middle">/Metadata/plate_1.png</metadata>\n <metadata name="Thumbnail_Small">/Metadata/plate_1_small.png</metadata>\n' if thumb else '')
            + f' <metadata name="Title">SQ6RT Solar R04 - {plate_name}</metadata>\n <resources>\n' + '\n'.join(objs_xml) + '\n </resources>\n'
            f' <build p:UUID="{uuid.uuid4()}">\n' + '\n'.join(build) + '\n </build>\n</model>\n')
    ms = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + '\n'.join(ms_objs) + '\n  <plate>\n    <metadata key="plater_id" value="1"/>\n'
          f'    <metadata key="plater_name" value="{plate_name}"/>\n    <metadata key="locked" value="false"/>\n'
          + ('    <metadata key="thumbnail_file" value="Metadata/plate_1.png"/>\n' if thumb else '')
          + '\n'.join(plate_inst) + '\n  </plate>\n  <assemble>\n' + '\n'.join(assemble) + '\n  </assemble>\n</config>\n')
    cfg = project_config(filament, colour, proc_over)
    ct = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
          ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
          ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
          ' <Default Extension="png" ContentType="image/png"/>\n <Default Extension="gcode" ContentType="text/x.gcode"/>\n</Types>\n')
    toprels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
               ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
               + (' <Relationship Target="/Metadata/plate_1.png" Id="rel-2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/>\n'
                  ' <Relationship Target="/Metadata/plate_1.png" Id="rel-4" Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-middle"/>\n'
                  ' <Relationship Target="/Metadata/plate_1_small.png" Id="rel-5" Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-small"/>\n' if thumb else '')
               + '</Relationships>\n')
    mrels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n' + '\n'.join(rels) + '\n</Relationships>\n')
    si = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>\n  <header>\n    <header_item key="X-BBL-Client-Type" value="slicer"/>\n'
          f'    <header_item key="X-BBL-Client-Version" value="{VERSION}"/>\n  </header>\n</config>\n')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', ct)
        z.writestr('_rels/.rels', toprels)
        z.writestr('3D/3dmodel.model', main)
        z.writestr('3D/_rels/3dmodel.model.rels', mrels)
        for fp, txt in objfiles.items(): z.writestr(fp, txt)
        z.writestr('Metadata/project_settings.config', json.dumps(cfg, indent=4, ensure_ascii=False))
        z.writestr('Metadata/model_settings.config', ms)
        z.writestr('Metadata/slice_info.config', si)
        if thumb:
            big, small = thumb(placed)
            z.writestr('Metadata/plate_1.png', big); z.writestr('Metadata/plate_1_small.png', small)
    return placed
