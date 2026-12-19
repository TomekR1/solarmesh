"""Splaszczanie presetow systemowych Bambu Studio (resources/profiles/BBL)."""
import json, glob, os
import os
BBL = os.environ.get('BBL', '/home/claude/bambulab/bs200/resources/profiles/BBL')
IDX = {}
for kind in ('machine', 'process', 'filament'):
    for f in glob.glob(f'{BBL}/{kind}/**/*.json', recursive=True):
        try: d = json.load(open(f))
        except Exception: continue
        if d.get('name'): IDX[(kind, d['name'])] = d
META = {'name', 'inherits', 'from', 'instantiation', 'setting_id', 'type', 'filament_id', 'compatible_printers', 'compatible_printers_condition',
        'compatible_prints', 'compatible_prints_condition', 'version', 'description', 'renamed_from', 'include'}
def flatten(kind, name):
    d = IDX[(kind, name)]
    out = flatten(kind, d['inherits']) if d.get('inherits') else {}
    for k, v in d.items():
        if k in ('inherits', 'name', 'from', 'instantiation', 'setting_id', 'type', 'description', 'renamed_from'): continue
        out[k] = v
    return out
