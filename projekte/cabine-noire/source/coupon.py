import bpy, bmesh, sys, os, struct
import numpy as np
from mathutils import Matrix, Vector
import nn_mono4 as m4
from nn_mono4 import box, cut, cutm, cyl, union, thread_solid, bake, clean, extrude_poly, S, TH_RMAJ, TH_RMIN
from nn_mono2 import stadium_v
out = sys.argv[1]
m4.setup()
blk = box('test_coupon', 0, 66, 0, 22, 0, 22)
union(blk, box('p', 65.9, 100, 0, 22, 0, 5))                      # 5 mm tab like the wall skin, one hook slot
cut(blk, extrude_poly('c', stadium_v(83.0, 3.5, 18.5, 5.0), -1, 6, 'Z'))
for i, clr in enumerate((0.25, 0.35, 0.45)):
    x = 11.0 + 22.0 * i
    t = thread_solid('c', TH_RMAJ + clr, TH_RMIN + clr, -1.0, 23.0)
    t.matrix_world = Matrix.Translation(Vector((x, 11.0, 0.0)) * S)
    cutm(blk, bake(t))
    for k in range(i + 1):                                        # 1, 2, 3 notches mark the clearance
        cut(blk, cyl('c', 'Z', x - 3.0 + 3.0 * k, 0.0, 1.0, 19.0, 23.0, 12))
for x, r in ((22.0, 2.02), (44.0, 2.10)):                         # pin holes: press fit and sliding fit as in the model
    cut(blk, cyl('c', 'Z', x, 11.0, r, -1, 23, 20))
clean(blk)
man = m4.to_manifold(blk)
import manifold3d as m3
print('COUPON status', man.status(), 'volume_cm3', round(man.volume() / 1000, 1), 'bbox', [round(v, 1) for v in man.bounding_box()])
bm = bmesh.new(); bm.from_mesh(blk.data); bmesh.ops.triangulate(bm, faces=bm.faces[:])
with open(os.path.join(out, 'test_coupon.stl'), 'wb') as f:
    f.write(b'Nuit Noire - Cabine Noire - test coupon - mm'.ljust(80, b' '))
    f.write(struct.pack('<I', len(bm.faces)))
    for face in bm.faces:
        vs = [np.array(v.co) / S for v in face.verts]
        n = np.cross(vs[1] - vs[0], vs[2] - vs[0]); L = np.linalg.norm(n); n = n / L if L > 0 else n
        f.write(struct.pack('<12fH', *n, *vs[0], *vs[1], *vs[2], 0))
print('COUPON tris', len(bm.faces))
