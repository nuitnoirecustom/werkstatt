import bpy, bmesh, sys, os, json, math, struct, re
import numpy as np
import nn_mono4 as m4
from nn_mono4 import PARTS, JOINTS, S
out = sys.argv[1]
os.makedirs(os.path.join(out, 'stl'), exist_ok=True)
m4.setup(); m4.build3(); bpy.context.view_layer.update()
BED, MARGIN = (340.0, 320.0, 340.0), 5.0
RHO = 1.24                       # g/cm3, PLA
WALL, TOP, BOT, INFILL = 0.84, 1.0, 0.6, 0.15   # 2 walls x 0.42, 5 top layers, 3 bottom layers at 0.2 mm, 15 % infill

def tris(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.triangulate(bm, faces=bm.faces[:])
    mw = ob.matrix_world
    t = np.array([[[c / S for c in (mw @ v.co)] for v in f.verts] for f in bm.faces], dtype=np.float64)
    bm.free(); return t

def group(n):
    if n.startswith(('bolt_', 'axle_', 'retainer_')):
        return n.rsplit('_', 1)[0]
    if n.startswith('button_cap'):
        return 'button_cap'
    m = re.match(r'(acc_[LR]_[a-z]+\d)(_[a-z])?$', n)
    return m.group(1) if m else n

ROT = {  # print "down" direction in the model -> rotation matrix that turns it to -Z
    '-z': np.eye(3), '+z': np.diag([1.0, -1.0, -1.0]),
    '-x': np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float), '+x': np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]], float),
    '-y': np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float), '+y': np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)}
for k, R in ROT.items():
    d = np.array({'x': [1, 0, 0], 'y': [0, 1, 0], 'z': [0, 0, 1]}[k[1]], float) * (1 if k[0] == '+' else -1)
    assert np.allclose(R @ d, [0, 0, -1]) and abs(np.linalg.det(R) - 1) < 1e-9, k

def analyse(t):
    """t: triangles in print coordinates"""
    e1, e2 = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    cr = np.cross(e1, e2); A = np.linalg.norm(cr, axis=1) / 2
    nz = np.divide(cr[:, 2], 2 * A, out=np.zeros_like(A), where=A > 1e-12)
    zmin = t[:, :, 2].min(); zc = t[:, :, 2].mean(axis=1)
    on_bed = (np.abs(t[:, :, 2] - zmin).max(axis=1) < 0.05) & (nz < -0.99)
    over = (nz < -0.72) & ~on_bed
    mn, mx = t.reshape(-1, 3).min(axis=0), t.reshape(-1, 3).max(axis=0)
    vol = abs(np.einsum('ij,ij->i', t[:, 0], np.cross(t[:, 1], t[:, 2])).sum()) / 6
    shell = (A * np.where(nz > 0.5, TOP, np.where(nz < -0.5, BOT, WALL))).sum()
    shell = min(shell, vol)
    ext = shell + INFILL * (vol - shell)
    return dict(size=(mx - mn), contact=A[on_bed].sum(), overhang=A[over].sum(), volume=vol, area=A.sum(), extruded=ext)

def fits(sz):
    return sz[2] <= BED[2] - MARGIN and ((sz[0] <= BED[0] - MARGIN and sz[1] <= BED[1] - MARGIN) or (sz[1] <= BED[0] - MARGIN and sz[0] <= BED[1] - MARGIN))

J = {j['name']: j for j in JOINTS}
groups = {}
for n, p in PARTS.items():
    if p['printed']:
        groups.setdefault(group(n), []).append(n)
rows = []
for g, members in groups.items():
    n = members[0]
    t = tris(PARTS[n]['obj'])
    cands = {}
    if n in J:
        ax = J[n]['axis']
        key = ('-' if max(ax) > 0.5 else '+') + 'xyz'[int(np.argmax(np.abs(ax)))]     # head on the bed
        cands[key] = analyse(t @ ROT[key].T)
    else:
        for k, R in ROT.items():
            a = analyse(t @ R.T)
            if fits(a['size']):
                cands[k] = a
    assert cands, g
    best = min(cands, key=lambda k: (round(cands[k]['overhang'] / 50.0), -round(cands[k]['contact'] / 100.0), cands[k]['size'][2]))
    best = {'bevel_drive': '-y'}.get(g, best)                 # hub on the bed
    a = cands[best]
    tp = t @ ROT[best].T
    mn = tp.reshape(-1, 3).min(axis=0); mx = tp.reshape(-1, 3).max(axis=0)
    tp = tp - np.array([(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]])
    fn = g + (f'_x{len(members)}' if len(members) > 1 else '') + '.stl'
    with open(os.path.join(out, 'stl', fn), 'wb') as f:
        f.write(b'Nuit Noire - Cabine Noire Monolith - mm - print orientation'.ljust(80, b' '))
        f.write(struct.pack('<I', len(tp)))
        for tri in tp:
            nrm = np.cross(tri[1] - tri[0], tri[2] - tri[0]); L = np.linalg.norm(nrm)
            nrm = nrm / L if L > 0 else nrm
            f.write(struct.pack('<12fH', *nrm, *tri[0], *tri[1], *tri[2], 0))
    rows.append(dict(file=fn, part=g, qty=len(members), group=PARTS[n]['group'], down=best,
                     size=[round(float(x), 1) for x in a['size']], volume_cm3=round(a['volume'] / 1000, 1),
                     extruded_cm3=round(a['extruded'] / 1000, 1), mass_g=round(a['extruded'] / 1000 * RHO, 1),
                     contact_cm2=round(a['contact'] / 100, 1), overhang_cm2=round(a['overhang'] / 100, 1), tris=len(tp)))
# plates: first-fit shelf packing of the footprints
items = []
for r in rows:
    for i in range(r['qty']):
        w, d = sorted(r['size'][:2], reverse=True)
        items.append((w + 6, d + 6, r['part']))
items.sort(key=lambda x: -x[0] * x[1])
plates = []
for w, d, name in items:
    placed = False
    for pl in plates:
        for sh in pl['shelves']:
            if sh['h'] >= d and sh['x'] + w <= BED[0]:
                sh['x'] += w; pl['parts'].append(name); placed = True; break
        if placed:
            break
        if pl['y'] + d <= BED[1] and w <= BED[0]:
            pl['shelves'].append(dict(x=w, h=d)); pl['y'] += d; pl['parts'].append(name); placed = True; break
    if not placed:
        plates.append(dict(shelves=[dict(x=w, h=d)], y=d, parts=[name]))
tot = dict(files=len(rows), pieces=sum(r['qty'] for r in rows), mass_g=round(sum(r['mass_g'] * r['qty'] for r in rows)),
           extruded_cm3=round(sum(r['extruded_cm3'] * r['qty'] for r in rows)), volume_cm3=round(sum(r['volume_cm3'] * r['qty'] for r in rows)),
           plates=len(plates), plate_parts=[sorted(set(p['parts']), key=p['parts'].index) for p in plates],
           assumptions=dict(density=RHO, wall_mm=WALL, top_mm=TOP, bottom_mm=BOT, infill=INFILL))
json.dump(dict(rows=rows, total=tot), open(os.path.join(out, 'printset.json'), 'w'), ensure_ascii=False, indent=1)
print('TOTAL', {k: v for k, v in tot.items() if k != 'plate_parts'})
for r in sorted(rows, key=lambda r: -r['mass_g'] * r['qty']):
    print('ROW', r['file'], 'x%d' % r['qty'], r['down'], r['size'], 'g', r['mass_g'], 'ovh', r['overhang_cm2'], 'contact', r['contact_cm2'])
for i, p in enumerate(plates):
    from collections import Counter
    print('PLATE', i + 1, dict(Counter(p['parts'])))
