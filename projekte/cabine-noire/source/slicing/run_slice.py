import subprocess, json, re, sys, os, glob
from concurrent.futures import ThreadPoolExecutor
stl_dir, out_json = sys.argv[1], sys.argv[2]
profiles = sys.argv[3].split(',')
BASE = open('base.ini').read()
PROF = {
 'standard':  "perimeters = 2\ntop_solid_layers = 5\nbottom_solid_layers = 3\nfill_density = 15%\nfill_pattern = grid\n",
 'light':     "perimeters = 2\ntop_solid_layers = 4\nbottom_solid_layers = 3\nfill_density = 10%\nfill_pattern = rectilinear\n",
 'lightning': "perimeters = 2\ntop_solid_layers = 4\nbottom_solid_layers = 3\nfill_density = 12%\nfill_pattern = lightning\n",
 'light3':    "perimeters = 2\ntop_solid_layers = 3\nbottom_solid_layers = 3\nfill_density = 10%\nfill_pattern = rectilinear\n",
 'lightning3': "perimeters = 2\ntop_solid_layers = 3\nbottom_solid_layers = 3\nfill_density = 12%\nfill_pattern = lightning\n",
}
STRONG = "perimeters = 4\ntop_solid_layers = 5\nbottom_solid_layers = 4\nfill_density = 30%\nfill_pattern = grid\n"   # gears, bolts, tools, knob
strong_parts = ('bolt_', 'axle_', 'retainer_', 'table_gear', 'idler_gear', 'pinion_bevel', 'bevel_drive', 'knob', 'drive_pin', 'tool_', 'button_cap', 'switch_plate', 'plate_keeper', 'test_coupon')
os.makedirs('cfg', exist_ok=True); os.makedirs('g', exist_ok=True)
for p, extra in PROF.items():
    for sup in (0, 1):
        open(f'cfg/{p}_s{sup}.ini', 'w').write(BASE + extra + f"support_material = {sup}\nsupport_material_auto = 1\nsupport_material_threshold = 40\nsupport_material_buildplate_only = 0\nsupport_material_style = organic\n")
for sup in (0, 1):
    open(f'cfg/strong_s{sup}.ini', 'w').write(BASE + STRONG + f"support_material = {sup}\nsupport_material_auto = 1\nsupport_material_threshold = 40\nsupport_material_style = organic\n")
def tsec(s):
    t = 0
    for v, u in re.findall(r'(\d+)([dhms])', s):
        t += int(v) * dict(d=86400, h=3600, m=60, s=1)[u]
    return t
def one(job):
    f, prof, sup = job
    name = os.path.basename(f)[:-4]
    cfg = f'cfg/strong_s{sup}.ini' if name.startswith(strong_parts) else f'cfg/{prof}_s{sup}.ini'
    g = f'g/{name}_{prof}_s{sup}.gcode'
    r = subprocess.run(['prusa-slicer', '--export-gcode', '--load', cfg, '-o', g, f], capture_output=True, text=True)
    if not os.path.exists(g):
        return (name, prof, sup, None, None, (r.stdout + r.stderr)[-300:])
    txt = subprocess.run(['grep', '-E', '^; (filament used \\[g\\]|estimated printing time \\(normal)', g], capture_output=True, text=True).stdout
    grams = float(re.search(r'filament used \[g\] = ([\d.]+)', txt).group(1))
    secs = tsec(re.search(r'estimated printing time \(normal mode\) = (.+)', txt).group(1))
    os.remove(g)
    return (name, prof, sup, grams, secs, '')
files = sorted(glob.glob(os.path.join(stl_dir, '*.stl')))
sups = [int(x) for x in (sys.argv[4].split(',') if len(sys.argv) > 4 else ['0'])]
jobs = [(f, p, s) for f in files for p in profiles for s in sups]
with ThreadPoolExecutor(2) as ex:
    res = list(ex.map(one, jobs))
out = {}
for name, prof, sup, grams, secs, err in res:
    m = re.search(r'_x(\d+)$', name)
    qty = int(m.group(1)) if m else 1
    out.setdefault(name, dict(qty=qty))[f'{prof}_s{sup}'] = dict(g=grams, s=secs, err=err)
json.dump(out, open(out_json, 'w'), indent=1)
for prof in profiles:
    for sup in sups:
        k = f'{prof}_s{sup}'
        ok = [(n, d) for n, d in out.items() if d[k]['g'] is not None and n != 'test_coupon']
        bad = [n for n, d in out.items() if d[k]['g'] is None]
        print('TOTAL', k, 'kg', round(sum(d[k]['g'] * d['qty'] for n, d in ok) / 1000, 2), 'hours', round(sum(d[k]['s'] * d['qty'] for n, d in ok) / 3600, 1), 'failed', bad)
