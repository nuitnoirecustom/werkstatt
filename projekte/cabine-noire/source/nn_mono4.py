import bpy  # must be first
import bmesh, math, sys, os, json
from math import sin, cos, tan, acos, pi, radians, sqrt
from mathutils import Vector, Matrix
import shapely
from shapely.geometry import Polygon, Point, box as sbox
from shapely.ops import unary_union
from shapely import affinity

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nn_booth as nb
import nn_mono2 as m2
from nn_booth import extrude_poly, box, boolean, shade, obj_from_bm, area, M, S
from nn_mono2 import (cyl, cut, inter, union, copy_obj, mirror, split_lr, reg, stadium_v, spur_poly, bevel_gear, mate_phase,
                      circle_intersections, make_envelope, make_frustum, PARTS, REPORT, GEO, build_accessories, world_bbox,
                      XO, XI, HB, ZC, ZT, DB, DR, DT, R_OUT, CH, LIN, CEIL, BED, FAN, FAN_T, FAN_HOLES, LED_W, LED_CH_W, LED_CH_D,
                      SLOT_W, SLOT_H, SLOT_PX, SLOT_PZ, MOD, FACE, Z_P, Z_I, Z_T, XK, YV, TX, TY, GZ0, ACC_LAYOUT)

# ---- v2.3/v2.4 changes of the mechanics: smaller mitre gears let the knob sit lower; bigger knob
m2.ZS = 26.5
m2.Z_BEV = 12
ZS, Z_BEV = m2.ZS, m2.Z_BEV
BEV_FACE, BEV_FAN_L, BEV_FAN_S = 5.5, 15.0, 10.0
KNOB_R, SHAFT_R = 18.0, 5.0

# ---- printed fastener system "NN-10": 10 mm thread, pitch 2.5, 45 deg flanks, square drive
TH_RMAJ, TH_RMIN, TH_PITCH = 5.0, 4.0, 2.5
TH_CLR = 0.35                  # radial clearance of the nut thread (to be tuned on a test coupon)
CLR_R, HEAD_R, HEAD_H, CB_R = 5.4, 8.0, 5.0, 8.5
SQ, SQ_D = 6.2, 3.5            # square recess
JOINTS = []


def stadium_h(x, y0, y1, w):
    return sbox(x - 0.001, y0 + w / 2, x + 0.001, y1 - w / 2).buffer(w / 2, 6)


def clean(ob, dist=1e-6):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.dissolve_degenerate(bm, dist=dist, edges=bm.edges[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(ob.data)
    bm.free()


def mesh_volume(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    v = bm.calc_volume(signed=True)
    bm.free()
    return v


FALLBACKS = []


def cutm(a, b, keep=False):
    """difference with the Manifold solver; falls back to Exact when the input is refused"""
    clean(a)
    v0 = mesh_volume(a.data)
    me = None
    for solver in ('MANIFOLD', 'EXACT'):
        md = a.modifiers.new('bool', 'BOOLEAN')
        md.operation = 'DIFFERENCE'
        md.object = b
        try:
            md.solver = solver
        except Exception:
            a.modifiers.remove(md)
            continue
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(a.evaluated_get(dg))
        a.modifiers.remove(md)
        if abs(mesh_volume(me) - v0) > 1e-12:
            break
        FALLBACKS.append((a.name, solver))
        bpy.data.meshes.remove(me)
        me = None
    if me is not None:
        old = a.data
        a.data = me
        bpy.data.meshes.remove(old)
    else:
        FALLBACKS.append((a.name, 'NO CUT'))
    if not keep:
        bpy.data.objects.remove(b, do_unlink=True)


# ================= threads and bolts =================
def thread_solid(name, rmaj, rmin, z0, z1, pitch=TH_PITCH, n=24, per_pitch=8):
    """helical thread as a stack of rings; phase depends on absolute z so bolt and nut cutters match"""
    layers = max(2, int(math.ceil((z1 - z0) / (pitch / per_pitch))))
    dz = (z1 - z0) / layers

    def prof(u):
        u %= 1.0
        if u < 0.1:
            return rmaj
        if u < 0.5:
            return rmaj - (rmaj - rmin) * (u - 0.1) / 0.4
        if u < 0.6:
            return rmin
        return rmin + (rmaj - rmin) * (u - 0.6) / 0.4

    bm = bmesh.new()
    rings = []
    for k in range(layers + 1):
        z = z0 + k * dz
        ring = []
        for j in range(n):
            th = 2 * pi * j / n
            r = prof(z / pitch - th / (2 * pi))
            ring.append(bm.verts.new((r * cos(th) * S, r * sin(th) * S, z * S)))
        rings.append(ring)
    for k in range(layers):
        for j in range(n):
            a, b = rings[k][j], rings[k][(j + 1) % n]
            c, d = rings[k + 1][(j + 1) % n], rings[k + 1][j]
            bm.faces.new((a, b, c))
            bm.faces.new((a, c, d))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return obj_from_bm(name, bm)


_BOLT = {}


def bolt_template(L, head_r=HEAD_R, head_h=HEAD_H, sq_d=SQ_D):
    key = (L, head_r, head_h)
    if key not in _BOLT:
        b = thread_solid('bolt_tpl', TH_RMAJ, TH_RMIN, -1.0, L)
        union(b, cyl('p', 'Z', 0, 0, head_r, -head_h, 0.0, 32))
        cut(b, box('c', -SQ / 2, SQ / 2, -SQ / 2, SQ / 2, -head_h - 0.1, -head_h + sq_d))
        b.hide_render = b.hide_viewport = True
        _BOLT[key] = b
    return _BOLT[key]


def placement(pos, axis):
    ax = Vector(axis).normalized()
    rot = Vector((0, 0, 1)).rotation_difference(ax).to_matrix().to_4x4()
    return Matrix.Translation(Vector(pos) * S) @ rot


def bake(ob):
    """apply the object matrix to the mesh (keeps booleans and exports simple)"""
    ob.data.transform(ob.matrix_world)
    ob.matrix_world = Matrix.Identity(4)
    return ob


def joint(L, pos, axis, clr, thr, lc, cbore=None, head_r=HEAD_R, head_h=HEAD_H, sq_d=SQ_D, tag='bolt'):
    """one printed bolt: clearance through `clr` parts for the first lc mm, thread in part `thr`"""
    mw = placement(pos, axis)
    for name in clr:
        c = cyl('c', 'Z', 0, 0, CLR_R, -1.0, lc + 1.0, 24)
        c.matrix_world = mw
        cutm(PARTS[name]['obj'], bake(c))
    if cbore:
        c = cyl('c', 'Z', 0, 0, max(CB_R, head_r + 0.5), -head_h - 1.0, 0.0, 32)
        c.matrix_world = mw
        cutm(PARTS[cbore]['obj'], bake(c))
    t = thread_solid('c', TH_RMAJ + TH_CLR, TH_RMIN + TH_CLR, lc - 0.6, L + 1.5)
    t.matrix_world = mw
    cutm(PARTS[thr]['obj'], bake(t))
    tpl = bolt_template(L, head_r, head_h, sq_d)
    b = copy_obj(tpl, 'bolt')
    b.hide_render = b.hide_viewport = False
    b.matrix_world = mw
    bake(b)
    i = len(JOINTS) + 1
    name = f'{tag}_{int(L)}_{i:02d}'
    e0 = PARTS[clr[0]]['explode'] if clr else PARTS[thr]['explode']
    ax = Vector(axis).normalized()
    reg(b, name, '9 крепёж', 'ext', (e0[0] - ax.x * 60, e0[1] - ax.y * 60, e0[2] - ax.z * 60))
    JOINTS.append(dict(name=name, L=L, pos=pos, axis=tuple(ax), clr=list(clr), thr=thr, lc=lc, head_r=head_r, head_h=head_h, sq_d=sq_d))
    return name


# ================= build =================
def build3():
    env = make_envelope()
    fr = make_frustum()
    seam_w = sbox(-4, -100, 4, 1000)
    side_ys = (40.0, 165.0, 290.0)
    zs3 = (110.0, 208.0, 306.0)
    BTN_X, BTN_Z = (-196.0, -168.0), 26.0

    # ---------- gear layout ----------
    rP, rI, rT = MOD * Z_P / 2, MOD * Z_I / 2, MOD * Z_T / 2
    cP, cT = (XK, YV), (TX, TY)
    cands = circle_intersections(cP, rP + rI + 0.1, cT, rI + rT + 0.1)
    ok = [c for c in cands if c[0] + rI + MOD <= 208 and c[1] - rI - MOD >= 12 and c[1] + rI + MOD <= 318]
    cI = max(ok, key=lambda c: c[1])
    GEO['cI'] = cI
    REPORT['gears'] = dict(pinion=Z_P, idler=Z_I, table=Z_T, bevel=Z_BEV, module=MOD, knob_height=ZS, knob_d=2 * KNOB_R,
                           dist_PI=round(math.dist(cP, cI), 3), dist_IT=round(math.dist(cI, cT), 3), ratio=Z_T / Z_P)

    # ---------- BASE ----------
    base = box('base', -XO, XO, 0, DB, 0, HB)
    inter(base, env)
    cut(base, fr, keep=True)
    seam_base = unary_union([sbox(-4, 8, 4, 70), sbox(-4, 260, 4, 322)])
    cut(base, extrude_poly('c', sbox(-212, 8, 212, 322).difference(seam_base), 4, 40, 'Z'))
    cut(base, extrude_poly('c', sbox(-212, 22, 212, 308).difference(seam_base), 40, 54, 'Z'))
    cut(base, box('c', -XI, XI, 4, DB + 1, 54, HB + 1))                      # floor panel seat
    for sx in (-1, 1):
        cut(base, box('c', min(sx * 219.8, sx * 224.2), max(sx * 219.8, sx * 224.2), 1, DB + 1, 55, HB + 1))   # groove for the side liner
    for (cx, cy, rr, top, col) in ((TX, TY, 9.0, 44.0, 13.0), (XK, YV, 4.0, ZS - 6.5, 8.0), (cI[0], cI[1], 7.0, GZ0 + FACE + 0.6, 11.0)):
        union(base, cyl('p', 'Z', cx, cy, rr, 3.5, top))                        # axle posts
        union(base, cyl('p', 'Z', cx, cy, col, 3.5, GZ0 - 0.4))                 # thrust collars
    union(base, box('p', XK - 10, XK + 10, 10, 24, 3.5, ZS + 9))              # pillow block for the knob shaft
    for y in (40.0, 290.0):
        union(base, box('p', -16, -3.9, y - 11, y + 11, 3.5, 36))             # seam bolt boss (left half)
    for x in (-180.0, -60.0, 60.0, 180.0):
        union(base, box('p', x - 11, x + 11, 308, 322.1, 3.5, 36))            # bosses for bolts from the rear module
    # push-buttons: thin front panel, two square openings, guide posts for the switch plate
    cut(base, box('c', -211, -153, 2.5, 8.5, 12, 40))
    for cx in BTN_X:
        cut(base, box('c', cx - 8.2, cx + 8.2, -1, 3, BTN_Z - 8.2, BTN_Z + 8.2))
    for x0, x1 in ((-212.1, -204.0), (-186.0, -178.0), (-160.0, -150.0)):
        union(base, box('p', x0, x1, 16.5, 19.9, 3.5, 12.0))                  # low front stops for the switch plate
    union(base, box('p', -153.6, -147.0, 21.0, 29.0, 3.5, 41.0))             # post with a groove for the plate keeper
    cut(base, box('c', -153.7, -150.5, 23.0, 26.8, 4.2, 42.0))
    cut(base, box('c', -216.2, -211.9, 23.0, 26.8, 4.2, 54.5))               # keeper groove in the left wall
    for x0 in (-196.0, -166.0):
        union(base, box('p', x0, x0 + 3.0, 50.0, 70.0, 3.5, 9.0))            # cradles for the straight driver
    cut(base, cyl('c', 'X', 60.0, 13.3, 8.8, -200.0, -160.0, 32))
    cut(base, cyl('c', 'Y', -200, 28, 6.0, 318, 331, 24))                     # wires from the rear module (power jack, fans)
    cut(base, box('c', -240, -205, 298, 312, 42, HB + 1))                     # wire drop from the left wall
    cut(base, cyl('c', 'Y', XK, ZS, SHAFT_R + 0.2, -1, 25, 32))               # knob shaft bearing (wall + pillow block)

    # ---------- REAR BASE ----------
    rbase = box('rear_base', -XO, XO, DB, DT, 0, HB)
    inter(rbase, env)
    cut(rbase, extrude_poly('c', sbox(-216, DB + 4, 216, DT - 4).difference(seam_w), -1, 54, 'Z'))
    union(rbase, box('p', -214, 214, DT - 16, DT - 6, HB - 2, HB + 10))       # seat lip for the back panel
    union(rbase, box('p', -16, -3.9, 374, 396, 14, 54.1))                     # seam bolt boss
    for sx in (-1, 1):
        union(rbase, box('p', min(sx * 99, sx * 121), max(sx * 99, sx * 121), DT - 26, DT - 6, 54, 79))   # back panel bolt boss
    cut(rbase, cyl('c', 'Y', -200, 28, 4.1, DT - 5, DT + 1, 24))              # DC jack
    cut(rbase, cyl('c', 'Y', -200, 28, 6.0, 329, 335, 24))                    # wires on to the base
    cut(rbase, cyl('c', 'Z', -200, 400, 6.0, 53, 59, 24))                     # fan wires down into the rear base

    # ---------- SIDE WALL (right, mirrored later) ----------
    side = box('side', 224, XO, 0, DB, HB, ZC)
    inter(side, env)
    cut(side, fr, keep=True)
    cut(side, box('c', 223, 245, 16, 314, 72, 344))
    slots, ncol, y = [], 0, 35.0
    while y <= 295.0:
        z = 100.0 + (SLOT_PZ / 2 if ncol % 2 else 0)
        while z <= 332.0:
            slots.append(stadium_v(y, z - SLOT_H / 2, z + SLOT_H / 2, SLOT_W))
            z += SLOT_PZ
        y += SLOT_PX
        ncol += 1
    cut(side, extrude_poly('c', unary_union(slots), 240, 262, 'X'))
    for z0, z1 in ((HB - 1, 73), (343, ZC + 1)):
        cut(side, cyl('c', 'Z', 235, 305, 5.0, z0, z1, 24))                   # wire pass

    # ---------- ROOF (skin 5 mm, perforated like the walls) ----------
    roof = box('roof', -XO, XO, 0, DB, ZC, ZT)
    inter(roof, env)
    cut(roof, fr, keep=True)
    cut(roof, extrude_poly('c', sbox(-XI, 16, XI, 314).difference(seam_w), ZC - 1, ZT - 5, 'Z'))
    cut(roof, box('c', -240, -214, 298, 312, ZC - 1, ZC + 16))                # wire notch to the left wall
    ceil_b = [(sx * 110.0, y) for sx in (-1, 1) for y in (90.0, 240.0)]
    for (bx, by) in ceil_b:
        union(roof, cyl('p', 'Z', bx, by, 11.0, ZC, ZT - 4.9, 32))            # bosses for the ceiling bolts
    for y in (60.0, 165.0, 270.0):
        union(roof, box('p', -16, -3.9, y - 11, y + 11, ZC, ZT - 4.9))        # seam bolt bosses
    rslots = []
    for sx in (-1, 1):
        for i in range(9):
            x = sx * (30.0 + 20.0 * i)
            yc = 50.0 + (20.0 if i % 2 else 0.0)
            while yc <= 290.0:
                if not any(abs(x - bx) <= 17 and abs(yc - by) <= 23 for (bx, by) in ceil_b):
                    rslots.append(stadium_h(x, yc - SLOT_H / 2, yc + SLOT_H / 2, SLOT_W))
                yc += SLOT_PZ
    cut(roof, extrude_poly('c', unary_union(rslots), ZT - 6, ZT + 1, 'Z'))
    REPORT['pegboard'] = dict(slots_per_side=len(slots), slots_roof=len(rslots), slot=[SLOT_W, SLOT_H], skin=5.0,
                              cavity_side=21.0, cavity_roof=ZT - 5 - ZC)

    # ---------- REAR ROOF ----------
    rroof = box('rear_roof', -XO, XO, DB, DT, ZC, ZT)
    inter(rroof, env)
    cut(rroof, extrude_poly('c', sbox(-XI, DB + 6, XI, DT - 6).difference(seam_w), ZC - 1, ZT - 4, 'Z'))
    union(rroof, box('p', -214, 214, DT - 16, DT - 6, ZC - 10, ZT - 3))       # seat lip: a rib from the roof skin down
    union(rroof, box('p', -16, -3.9, 374, 396, ZC, ZT - 3.9))                 # seam bolt boss
    for sx in (-1, 1):
        union(rroof, box('p', min(sx * 99, sx * 121), max(sx * 99, sx * 121), DT - 26, DT - 6, ZC - 21, ZT - 3.9))

    # ---------- REAR SIDE (right, mirrored later) ----------
    rside = box('rear_side', 224, XO, DB, DT, HB, ZC)
    inter(rside, env)
    cut(rside, box('c', 223, 245, DB + 6, DT - 6, HB + 6, ZC - 6))
    union(rside, box('p', 216, 245.5, 347.2, 352, HB, ZC))                    # seat for the grille cassette
    union(rside, box('p', 216, 245.5, 362, 366, HB, ZC))                      # front rib of the filter-support slot
    union(rside, box('p', 206, 245.5, 369.4, 379, HB, ZC))                    # rear rib of the filter-support slot
    union(rside, box('p', 214, 245.5, DT - 16, DT - 6, HB, ZC))               # seat lip for the back panel
    for z in zs3:
        union(rside, box('p', 204, 245.5, DT - 26, DT - 6, z - 11, z + 11))   # back panel bolt bosses
        union(rside, box('p', 224, 245.5, 336, 347.3, z - 11, z + 11))        # thread bosses for the bolts from the main side walls

    # ---------- LINERS ----------
    ceil = box('ceiling', -219.6, 219.6, 2, DB, ZC - CEIL, ZC)
    led_ys = (50.0, 165.0, 280.0)
    for y in led_ys:
        cut(ceil, box('c', -214, 214, y - LED_CH_W / 2, y + LED_CH_W / 2, ZC - CEIL - 1, ZC - CEIL + LED_CH_D))
        cut(ceil, cyl('c', 'Z', -209, y, 3.0, ZC - 3, ZC + 1, 16))
    cut(ceil, fr, keep=True)

    floor = box('floor', -XI, XI, 4, DB, 54, HB)
    cut(floor, cyl('c', 'Z', TX, TY, 107.0, 50, 62, 96))
    cut(floor, fr, keep=True)
    union(floor, box('p', -214, 214, 326.6, 329.8, HB - 0.1, HB + 3))         # lip that traps the grille cassette

    sliner = box('side_liner', XI, 224, 2, DB, 55.2, ZC - 4.5)
    cut(sliner, fr, keep=True)

    # ---------- GRILLE CASSETTE: two thin slotted walls, a thin frame and tie shelves in one printed part ----------
    pitch, gap_f, gap_r = 16.0, 9.0, 5.0
    xs = [-208.0 + pitch * i for i in range(27)]
    zg0, zg1 = HB + 18, ZC - CEIL - 14
    ztop = ZC - 6.0
    T_PL, T_FR = 1.6, 2.4
    bars = ((zg0 + 83.0, zg0 + 88.0), (zg0 + 172.0, zg0 + 177.0))            # tie bars split every slot in three
    segs = [(zg0, bars[0][0]), (bars[0][1], bars[1][0]), (bars[1][1], zg1)]
    f_slots = unary_union([stadium_v(x, a, b, gap_f) for x in xs for (a, b) in segs])
    r_slots = unary_union([stadium_v(x + pitch / 2, a, b, gap_r) for x in xs[:-1] for (a, b) in segs])
    plate = sbox(-219.5, HB, 219.5, ztop)
    cas = extrude_poly('cassette', plate.difference(f_slots), DB, DB + T_PL, 'Y')
    union(cas, extrude_poly('p', plate.difference(r_slots), DB + 16 - T_PL, DB + 16, 'Y'))
    union(cas, extrude_poly('p', plate.difference(sbox(-219.5 + T_FR, HB + T_FR, 219.5 - T_FR, ztop - T_FR)), DB + T_PL - 0.1, DB + 16 - T_PL + 0.1, 'Y'))
    for (a, b) in bars:
        union(cas, box('p', -219.0, 219.0, DB + T_PL - 0.1, DB + 16 - T_PL + 0.1, (a + b) / 2 - 0.6, (a + b) / 2 + 0.6))
    window = sbox(-216, zg0, 216, zg1)
    REPORT['grille'] = dict(straight_through_open_mm2=round(window.intersection(f_slots).intersection(r_slots).area, 3),
                            front_open_cm2=round(f_slots.area / 100, 1), rear_open_cm2=round(r_slots.area / 100, 1),
                            fan_swept_cm2_two=round(2 * pi * (57 ** 2 - 20 ** 2) / 100, 1))

    # ---------- FILTER SUPPORT (slides into the slot, no fasteners) ----------
    wins = []
    for i in range(6):
        for j in range(4):
            x0, z0 = -207 + i * 69.5, HB + 12 + j * 69.5
            wins.append(sbox(x0, z0, x0 + 62, z0 + 62).buffer(-5).buffer(5, 4))
    fsup = extrude_poly('filter_support', sbox(-223.6, HB + 0.3, 223.6, ZC - 0.3).difference(unary_union(wins)), 366.2, 369.2, 'Y')

    # ---------- BACK PANEL ----------
    fan_c = [(-112.0, 208.0), (112.0, 208.0)]
    ex = []
    for (fx, fz) in fan_c:
        for k in range(-6, 7):
            dx = k * 9.0
            h = sqrt(max(0.0, 57.0 ** 2 - dx ** 2))
            if h > 6:
                ex.append(stadium_v(fx + dx, fz - h, fz + h, 6.0))
    ex = unary_union(ex)
    back = extrude_poly('back_panel', sbox(-224, HB, 224, ZC).difference(ex), DT - 6, DT, 'Y')
    for (fx, fz) in fan_c:
        for sx in (-1, 1):
            for sz in (-1, 1):
                cut(back, cyl('c', 'Y', fx + sx * FAN_HOLES / 2, fz + sz * FAN_HOLES / 2, 2.25, DT - 7, DT + 1, 16))

    # ---------- split left / right, register ----------
    foot_r = unary_union([sbox(0, -3000, 3000, 3000), sbox(-22, 130, 0, 200)])
    bl, br = split_lr(base, 'base_L', 'base_R', foot_r)
    reg(bl, 'base_L', '1 основание', 'ext', (-25, 0, 0))
    reg(br, 'base_R', '1 основание', 'ext', (25, 0, 0))
    for (ob, nm, grp, mt, ex_) in ((rbase, 'rear_base', '6 задний модуль', 'ext', (25, 190, 0)), (roof, 'roof', '3 корпус', 'ext', (25, 0, 190)),
                                   (rroof, 'rear_roof', '6 задний модуль', 'ext', (25, 190, 190)), (ceil, 'ceiling', '4 вкладыши', 'liner', (12, 0, 95)),
                                   (floor, 'floor', '4 вкладыши', 'liner', (12, 0, 60)), (cas, 'cassette', '5 решётка и фильтр', 'liner', (12, 60, 0)),
                                   (fsup, 'filter_support', '5 решётка и фильтр', 'dark', (12, 150, 0)),
                                   (back, 'back_panel', '6 задний модуль', 'ext', (12, 330, 0))):
        a, b = split_lr(ob, nm + '_L', nm + '_R')
        reg(a, nm + '_L', grp, mt, (-ex_[0], ex_[1], ex_[2]))
        reg(b, nm + '_R', grp, mt, ex_)
    reg(mirror(side, 'side_L'), 'side_L', '3 корпус', 'ext', (-190, 0, 0))
    reg(side, 'side_R', '3 корпус', 'ext', (190, 0, 0))
    reg(mirror(rside, 'rear_side_L'), 'rear_side_L', '6 задний модуль', 'ext', (-190, 190, 0))
    reg(rside, 'rear_side_R', '6 задний модуль', 'ext', (190, 190, 0))
    reg(mirror(sliner, 'side_liner_L'), 'side_liner_L', '4 вкладыши', 'liner', (-95, 0, 0))
    reg(sliner, 'side_liner_R', '4 вкладыши', 'liner', (95, 0, 0))

    # ---------- bought parts (reference bodies) ----------
    reg(box('ref_filter_mat', -216, 216, 346, 366, HB, ZC), 'ref_filter_mat', '7 покупное', 'filter', (0, 118, 0), printed=False)
    for i, (fx, fz) in enumerate(fan_c):
        fan = box('fan', fx - FAN / 2, fx + FAN / 2, DT - 6 - FAN_T, DT - 6, fz - FAN / 2, fz + FAN / 2)
        cut(fan, cyl('c', 'Y', fx, fz, 57.0, DT - 40, DT, 64))
        union(fan, cyl('p', 'Y', fx, fz, 20.0, DT - 6 - FAN_T + 2, DT - 8, 32))
        for k in range(7):
            a0 = 2 * pi * k / 7
            blade = Polygon([(fx + 19 * cos(a0), fz + 19 * sin(a0)), (fx + 55 * cos(a0 + 0.55), fz + 55 * sin(a0 + 0.55)),
                             (fx + 55 * cos(a0 + 0.95), fz + 55 * sin(a0 + 0.95)), (fx + 19 * cos(a0 + 0.5), fz + 19 * sin(a0 + 0.5))])
            union(fan, extrude_poly('p', blade, DT - 6 - FAN_T + 8, DT - 14, 'Y'))
        reg(fan, f'ref_fan_120_{"LR"[i]}', '7 покупное', 'dark', ((-12, 12)[i], 250, 0), printed=False)
    for i, y in enumerate(led_ys):
        reg(box('led', -212, 212, y - LED_W / 2, y + LED_W / 2, ZC - CEIL + LED_CH_D - 2.0, ZC - CEIL + LED_CH_D),
            f'ref_led_strip_{i + 1}', '7 покупное', 'led', (0, 0, 70), printed=False)

    # ---------- mechanics ----------
    ph_p = 0.0
    ph_i = mate_phase(ph_p, Z_P, cP, Z_I, cI)
    ph_t = mate_phase(ph_i, Z_I, cI, Z_T, cT)

    tg = extrude_poly('table_gear', affinity.translate(spur_poly(Z_T, phase=ph_t), TX, TY), GZ0, GZ0 + FACE, 'Z')
    union(tg, cyl('p', 'Z', TX, TY, 18.0, GZ0 + FACE - 0.01, 55.0, 48))
    wins = unary_union([Point(TX + 50 * cos(2 * pi * k / 6), TY + 50 * sin(2 * pi * k / 6)).buffer(19, 8) for k in range(6)])
    cut(tg, extrude_poly('c', wins, 0, 30, 'Z'))
    cut(tg, cyl('c', 'Z', TX, TY, 9.2, GZ0 - 1, 45.0, 48))                    # bore for the 18 mm post
    pin_pts = [(TX + 13.5 * cos(2 * pi * k / 3 + 0.5), TY + 13.5 * sin(2 * pi * k / 3 + 0.5)) for k in range(3)]
    for (px, py) in pin_pts:
        cut(tg, cyl('c', 'Z', px, py, 2.7, 50.6, 56, 16))                     # sockets for the disc drive pins
    reg(tg, 'table_gear', '2 механика', 'gear', (0, 0, 28))

    ig = extrude_poly('idler_gear', affinity.translate(spur_poly(Z_I, phase=ph_i), cI[0], cI[1]), GZ0, GZ0 + FACE, 'Z')
    wins = unary_union([Point(cI[0] + 38 * cos(2 * pi * k / 5), cI[1] + 38 * sin(2 * pi * k / 5)).buffer(15, 8) for k in range(5)])
    cut(ig, extrude_poly('c', wins, 0, 30, 'Z'))
    cut(ig, cyl('c', 'Z', cI[0], cI[1], 7.2, 0, 30, 32))
    reg(ig, 'idler_gear', '2 механика', 'gear', (0, 0, 28))

    apex = (XK, YV, ZS)
    pin = extrude_poly('pinion_bevel', affinity.translate(spur_poly(Z_P, phase=ph_p), XK, YV), GZ0, GZ0 + FACE, 'Z')
    union(pin, bevel_gear('bev_b', Z_BEV, apex, (0, 0, -1), (1, 0, 0), (0, 1, 0), phase=pi / Z_BEV, face=BEV_FACE,
                          fan_large=BEV_FAN_L, fan_small=BEV_FAN_S))
    union(pin, cyl('p', 'Z', XK, YV, 7.0, GZ0 + FACE - 0.05, ZS - BEV_FAN_L + 1.0, 32))
    cut(pin, cyl('c', 'Z', XK, YV, 4.2, 0, 40, 32))
    reg(pin, 'pinion_bevel', '2 механика', 'gear', (0, 0, 28))

    PIN_Y = 32.0
    bd = bevel_gear('bevel_drive', Z_BEV, apex, (0, -1, 0), (1, 0, 0), (0, 0, 1), phase=0.0, face=BEV_FACE,
                    fan_large=BEV_FAN_L, fan_small=BEV_FAN_S)
    union(bd, cyl('p', 'Y', XK, ZS, 8.0, 24.3, YV - BEV_FAN_L + 2.0, 32))     # hub: thrust face against the pillow block
    bmc = bmesh.new()                                                          # 45 deg cone under the gear back: prints hub-down without support
    bmesh.ops.create_cone(bmc, cap_ends=True, cap_tris=True, segments=32, radius1=8.0 * S, radius2=10.0 * S, depth=2.0 * S)
    bmesh.ops.transform(bmc, matrix=Matrix.Translation(Vector((XK, 41.0, ZS)) * S) @ Matrix.Rotation(-pi / 2, 4, 'X'), verts=bmc.verts)
    bmesh.ops.recalc_face_normals(bmc, faces=bmc.faces[:])
    union(bd, obj_from_bm('p', bmc))
    cutm(bd, cyl('c', 'Y', XK, ZS, SHAFT_R + 0.15, 20.0, 60.0, 32))           # bore for the knob shaft
    cutm(bd, cyl('c', 'Z', XK + 0.013, PIN_Y, 2.1, ZS - 30, ZS + 30, 20))     # cross pin
    clean(bd)
    reg(bd, 'bevel_drive', '2 механика', 'gear', (0, 0, 40))

    knob = cyl('knob', 'Y', XK, ZS, KNOB_R, -15.0, -0.6, 64)
    cutm(knob, box('c', XK - 1.3, XK + 1.3, -16, -13.0, ZS + 5, ZS + 19))     # pointer groove
    union(knob, cyl('p', 'Y', XK, ZS, SHAFT_R, -1.0, 45.5, 32))               # shaft in one piece with the knob
    cutm(knob, cyl('c', 'Z', XK + 0.013, PIN_Y, 2.02, ZS - 30, ZS + 30, 20))
    clean(knob)
    reg(knob, 'knob', '2 механика', 'metal', (0, -75, 0))
    reg(cyl('drive_pin', 'Z', XK + 0.013, PIN_Y, 2.0, ZS - 8.0, ZS + 8.0, 20), 'drive_pin', '2 механика', 'acc', (0, 0, 60))

    disc = cyl('turntable_disc', 'Z', TX, TY, 105.0, 55.0, 60.5, 96)
    for (px, py) in pin_pts:
        union(disc, cyl('p', 'Z', px, py, 2.5, 51.0, 55.05, 16))              # drive pins (disc lifts off without tools)
    marks = []
    for k in range(12):
        r0 = 82.0 if k == 0 else 92.0
        marks.append(affinity.rotate(sbox(TX + r0, TY - 0.7, TX + 101.0, TY + 0.7), 30.0 * k, origin=(TX, TY)))
    cut(disc, extrude_poly('c', unary_union(marks), 59.9, 62, 'Z'))
    reg(disc, 'turntable_disc', '2 механика', 'liner2', (0, 0, 115))

    # ---------- printed push-buttons ----------
    for i, cx in enumerate(BTN_X):
        cap = extrude_poly('cap', sbox(cx - 8, BTN_Z - 8, cx + 8, BTN_Z + 8).buffer(-1.5).buffer(1.5, 6), -1.5, 3.0, 'Y')
        fl = sbox(cx - 13, BTN_Z - 13, cx + 13, BTN_Z + 13)
        holes = unary_union([Point(cx + sx * 9.5, BTN_Z + sz * 9.5).buffer(2.3, 6) for sx in (-1, 1) for sz in (-1, 1)])
        union(cap, extrude_poly('p', fl.difference(holes), 2.9, 5.9, 'Y'))
        union(cap, cyl('p', 'Y', cx, BTN_Z, 3.5, 5.8, 13.5, 24))
        reg(cap, f'button_cap_{i + 1}', '2 механика', 'metal', (0, -45, 0))
    pl = sbox(-210.0, 4.2, -154.0, 39.0)
    grid = [Point(x, z).buffer(1.6, 6) for z in (9.0, 43.0 - 26.0 + 1.0, 26.0) for x in (-182.0,)]   # placeholder, replaced below
    grid = []
    for z in (9.5,):
        grid += [Point(x, z).buffer(1.6, 6) for x in (-204, -196, -188, -182, -176, -168, -160)]
    for cx in BTN_X:
        grid += [Point(cx + dx, BTN_Z + dz).buffer(1.6, 6) for dx in (-5.08, 5.08) for dz in (-5.08, 5.08)]
    plate_ = extrude_poly('switch_plate', pl.difference(unary_union(grid)), 20.0, 23.0, 'Y')
    for cx in BTN_X:
        for sx in (-1, 1):
            for sz in (-1, 1):
                union(plate_, cyl('p', 'Y', cx + sx * 9.5, BTN_Z + sz * 9.5, 2.0, 3.4, 20.05, 16))   # guide pins
    reg(plate_, 'switch_plate', '2 механика', 'acc', (0, 0, 70))
    kp = box('plate_keeper', -215.8, -206.5, 23.3, 26.5, 4.5, 40.0)
    union(kp, box('p', -157.5, -150.8, 23.3, 26.5, 4.5, 40.0))
    union(kp, box('p', -215.8, -150.8, 23.3, 26.5, 34.0, 40.0))
    reg(kp, 'plate_keeper', '2 механика', 'acc', (0, 0, 60))

    # square key, parked inside the base
    key = box('tool_square_key', -112, -42, 251.1, 256.9, 4.3, 10.1)
    union(key, box('p', -120, -111.9, 234, 274, 4.3, 12.3))
    reg(key, 'tool_square_key', '9 крепёж', 'acc', (0, 0, 60))
    drv = cyl('tool_square_driver', 'X', 60.0, 13.3, 8.5, -200.0, -160.0, 32)  # straight driver: fits inside the wall cavities
    for k in range(8):
        cut(drv, cyl('c', 'X', 60.0 + 9.4 * cos(pi * k / 4), 13.3 + 9.4 * sin(pi * k / 4), 1.9, -201.0, -159.0, 12))
    union(drv, box('p', -160.1, -130.0, 60.0 - 2.9, 60.0 + 2.9, 13.3 - 2.9, 13.3 + 2.9))
    reg(drv, 'tool_square_driver', '9 крепёж', 'acc', (0, 0, 60))

    build_accessories()
    for o in (env, fr):
        bpy.data.objects.remove(o, do_unlink=True)

    # ---------- printed bolts ----------
    for sx, sd in ((-1, 'L'), (1, 'R')):
        for y in side_ys:
            joint(26, (sx * 235, y, 72), (0, 0, -1), [f'side_{sd}'], f'base_{sd}', 14)
            joint(26, (sx * 235, y, 344), (0, 0, 1), [f'side_{sd}'], f'roof_{sd}', 14)
        joint(18, (sx * 235, 396, 64), (0, 0, -1), [f'rear_side_{sd}'], f'rear_base_{sd}', 6)
        joint(18, (sx * 235, 396, 352), (0, 0, 1), [f'rear_side_{sd}'], f'rear_roof_{sd}', 6)
        for z in zs3:
            joint(26, (sx * 235, 314, z), (0, 1, 0), [f'side_{sd}'], f'rear_side_{sd}', 16)
            joint(18, (sx * 214, DT, z), (0, -1, 0), [f'back_panel_{sd}'], f'rear_side_{sd}', 6)
        for x in (60.0, 180.0):
            joint(18, (sx * x, 334, 24), (0, -1, 0), [f'rear_base_{sd}'], f'base_{sd}', 4)
        for x in (60.0, 170.0):
            joint(18, (sx * x, 336, 373), (0, -1, 0), [f'rear_roof_{sd}'], f'roof_{sd}', 6)
        joint(18, (sx * 110, DT, ZC - 10), (0, -1, 0), [f'back_panel_{sd}'], f'rear_roof_{sd}', 6)
        joint(18, (sx * 110, DT, HB + 10), (0, -1, 0), [f'back_panel_{sd}'], f'rear_base_{sd}', 6)
        for y in (90.0, 240.0):
            joint(18, (sx * 110, y, ZC - CEIL + 5), (0, 0, 1), [f'ceiling_{sd}'], f'roof_{sd}', 3, cbore=f'ceiling_{sd}')
    for y in (40.0, 290.0):
        joint(18, (4, y, 24), (-1, 0, 0), ['base_R'], 'base_L', 4)
    for y in (60.0, 165.0, 270.0):
        joint(18, (4, y, 371), (-1, 0, 0), ['roof_R'], 'roof_L', 4)
    joint(18, (4, 385, 27), (-1, 0, 0), ['rear_base_R'], 'rear_base_L', 4)
    joint(18, (4, 385, 371), (-1, 0, 0), ['rear_roof_R'], 'rear_roof_L', 4)
    # gear retainers
    cutm(PARTS['table_gear']['obj'], cyl('c', 'Z', TX, TY, CB_R, 49.0, 56.0, 32))
    joint(18, (TX, TY, 49.0), (0, 0, -1), ['table_gear'], 'base_R', 5, tag='axle')
    joint(9, (cI[0], cI[1], GZ0 + FACE + 0.6), (0, 0, -1), [], 'base_R', 0, head_r=11.0, head_h=3.0, sq_d=2.2, tag='retainer')

    for b in _BOLT.values():
        bpy.data.objects.remove(b, do_unlink=True)
    REPORT['led'] = dict(strip_width=LED_W, channel_width=LED_CH_W, channel_depth=LED_CH_D, channels=len(led_ys))
    REPORT['bolts'] = {}
    for j in JOINTS:
        k = j['name'].rsplit('_', 1)[0]
        REPORT['bolts'][k] = REPORT['bolts'].get(k, 0) + 1
    return PARTS


# ================= checks =================
def to_manifold(ob):
    import manifold3d as m3
    import numpy as np
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    mw = ob.matrix_world
    v = np.array([[c / S for c in (mw @ vert.co)] for vert in bm.verts], dtype=np.float32)
    t = np.array([[vv.index for vv in f.verts] for f in bm.faces], dtype=np.uint32)
    bm.free()
    return m3.Manifold(m3.Mesh(vert_properties=v, tri_verts=t))


def orient(man, d):
    """turn a solid built along +z so that it points along the axis-aligned unit vector d"""
    d = tuple(int(round(c)) for c in d)
    rot = {(0, 0, 1): None, (0, 0, -1): [180, 0, 0], (1, 0, 0): [0, 90, 0], (-1, 0, 0): [0, -90, 0],
           (0, 1, 0): [-90, 0, 0], (0, -1, 0): [90, 0, 0]}[d]
    return man if rot is None else man.rotate(rot)


def bolt_proxy(j):
    """bolt without the thread relief (shank thinner than the nut thread), for path checks"""
    import manifold3d as m3
    head = m3.Manifold.cylinder(j['head_h'], j['head_r'] - 0.05, j['head_r'] - 0.05, 32).translate([0, 0, -j['head_h']])
    shank = m3.Manifold.cylinder(j['L'], 4.3, 4.3, 24)
    return orient(head + shank, j['axis']).translate(list(j['pos']))


DRV_SHAFT, DRV_GRIP, DRV_R = 30.0, 40.0, 8.5


def driver_solid(j):
    """the straight driver sitting in the bolt head: square shaft, then the round grip (0.5 mm margin)"""
    import manifold3d as m3
    r = tuple(-c for c in j['axis'])
    top = [j['pos'][i] - j['axis'][i] * j['head_h'] for i in range(3)]
    shaft = m3.Manifold.cylinder(DRV_SHAFT, 4.3, 4.3, 24).translate([0, 0, -j['sq_d']])
    grip = m3.Manifold.cylinder(DRV_GRIP, DRV_R + 0.5, DRV_R + 0.5, 32).translate([0, 0, DRV_SHAFT - j['sq_d']])
    return orient(shaft + grip, r).translate(top)


def sgn(n):
    if n.endswith('_L') or '_L_' in n:
        return -1
    if n.endswith('_R') or '_R_' in n:
        return 1
    return 0


CAS_POSES = None


def cassette_poses():
    """removal path of a grille half: (y of the bottom rear edge, z of it, tilt in degrees)"""
    hc, tk = 294.0, 16.0

    def pose(z_floor, phi):
        zb = z_floor + tk * sin(radians(phi))
        return (330.05 - (350.0 - zb) * tan(radians(phi)), zb, phi)

    poses = [(330.0, 58.0, 0.0), (330.0, 61.6, 0.0)]
    poses += [pose(61.6, p) for p in (1.0, 2.0, 3.0, 4.0)]            # lifted 3.6 mm, bottom swings forward over the lip
    poses += [pose(58.05, p) for p in (4.0, 6.0, 8.0, 10.0, 11.2)]    # standing on the floor in front of the lip, sliding forward
    for yb, phi in ((255.0, 14.0), (240.0, 16.0), (190.0, 16.0), (140.0, 16.0), (40.0, 16.0), (-120.0, 16.0)):
        poses.append((yb, 58.05 + tk * sin(radians(phi)), phi))
    return poses


def asm_plan():
    """assembly order and the real path of every part.
    Returns [(name, waypoints)]: waypoints are offsets from the home position in mm, the last one is where the part comes from.
    The grille halves use 'tilt' (see cassette_poses)."""
    J = {j['name']: j for j in JOINTS}
    seq = []

    def bsel(clr, thr):
        return [j['name'] for j in JOINTS if j['clr'] and j['clr'][0].startswith(clr) and j['thr'].startswith(thr)]

    def part(n, *wps):
        assert n in PARTS, n
        seq.append((n, [tuple(float(c) for c in w) for w in wps]))

    def bolts(names, d1, side=None):
        assert names
        for n in names:
            j = J[n]
            r = [-c for c in j['axis']]
            p1 = tuple(r[i] * d1 for i in range(3))
            wps = [p1]
            if side is not None:
                sd = side(1 if j['pos'][0] > 0 else -1)
                wps.append(tuple(p1[i] + sd[i] for i in range(3)))
            seq.append((n, wps))

    def inward(sx):
        return (-sx * 45.0, 0.0, 0.0)

    def up(sx):
        return (0.0, 0.0, 70.0)

    def down(sx):
        return (0.0, 0.0, -85.0)

    for n in ('base_L', 'base_R'):
        part(n, (sgn(n) * 60, 0, 0))
    bolts(bsel('base_R', 'base_L'), 30, up)
    for n in ('rear_base_L', 'rear_base_R'):
        part(n, (0, 170, 0), (sgn(n) * 40, 170, 0))
    bolts(bsel('rear_base_R', 'rear_base_L'), 30, down)
    bolts(bsel('rear_base_', 'base_'), 30, down)
    for n in ('button_cap_1', 'button_cap_2'):
        part(n, (0, 24, 0), (0, 24, 70))
    part('switch_plate', (0, 19, 0), (0, 19, 70))
    part('plate_keeper', (0, 0, 60))
    part('table_gear', (0, 0, 120))
    bolts([n for n in J if n.startswith('axle')], 60)
    part('idler_gear', (0, 0, 100))
    bolts([n for n in J if n.startswith('retainer')], 50)
    part('pinion_bevel', (0, 0, 90))
    part('bevel_drive', (0, 0, 70))
    part('knob', (0, -110, 0))
    part('drive_pin', (0, 0, 45))
    part('tool_square_key', (0, 0, 110))
    part('tool_square_driver', (0, 0, 95))
    for n in ('side_L', 'side_R'):
        part(n, (0, 0, 80), (sgn(n) * 70, 0, 80))
    bolts(bsel('side_', 'base_'), 30, inward)
    for n in ('floor_L', 'floor_R'):
        part(n, (0, 0, 170))
    for n in ('rear_side_L', 'rear_side_R'):
        part(n, (0, 0, 80), (sgn(n) * 70, 0, 80))
    bolts(bsel('rear_side_', 'rear_base_'), 30, inward)
    bolts(bsel('side_', 'rear_side_'), 30, inward)
    for n in ('filter_support_L', 'filter_support_R'):
        part(n, (0, 0, 330))
    for n in ('roof_L', 'roof_R'):
        part(n, (0, 0, 90), (sgn(n) * 50, 0, 90))
    bolts(bsel('roof_R', 'roof_L'), 30, down)
    bolts(bsel('side_', 'roof_'), 30, inward)
    for n in ('rear_roof_L', 'rear_roof_R'):
        part(n, (0, 0, 90), (sgn(n) * 50, 0, 90))
    bolts(bsel('rear_roof_R', 'rear_roof_L'), 30, down)
    bolts(bsel('rear_side_', 'rear_roof_'), 30, inward)
    bolts(bsel('rear_roof_', 'roof_'), 24, down)
    for n in ('side_liner_L', 'side_liner_R'):
        part(n, (0, 0, 3), (-sgn(n) * 5, 0, 3), (-sgn(n) * 5, -430, 3))
    for n in ('ceiling_L', 'ceiling_R'):
        part(n, (0, 0, -70), (0, -430, -70))
    bolts(bsel('ceiling_', 'roof_'), 50)
    for i in (1, 2, 3):
        part(f'ref_led_strip_{i}', (0, 0, -40), (0, -430, -40))
    part('ref_filter_mat', (0, -30, 10), (0, -430, 10))
    for n in ('cassette_L', 'cassette_R'):
        seq.append((n, 'tilt'))
    part('turntable_disc', (0, 0, 40), (0, -430, 40))                 # last inside: it lifts off again without tools
    for n in ('ref_fan_120_L', 'ref_fan_120_R'):
        part(n, (0, 110, 0))
    for n in ('back_panel_L', 'back_panel_R'):
        part(n, (0, 150, 0))
    bolts(bsel('back_panel_', 'rear_side_'), 60)
    bolts(bsel('back_panel_', 'rear_roof_'), 60)
    bolts(bsel('back_panel_', 'rear_base_'), 60)
    for n in PARTS:
        if n.startswith('acc_'):
            part(n, (0, 0, 5), (sgn(n) * 70, 0, 5))
    names = [n for n, _ in seq]
    assert len(names) == len(set(names)), [n for n in names if names.count(n) > 1]
    missing = [n for n in PARTS if n not in names]
    assert not missing, missing
    return seq


def path_samples(wps, size):
    """points along the polyline home -> wps; step never larger than the part's own extent along the motion"""
    pts, prev = [], (0.0, 0.0, 0.0)
    for w in wps:
        d = [w[i] - prev[i] for i in range(3)]
        L = math.sqrt(sum(c * c for c in d))
        if L < 1e-9:
            continue
        u = [c / L for c in d]
        ext = sum(abs(u[i]) * size[i] for i in range(3))
        smax = max(1.0, min(0.8 * ext, 30.0))
        s, step, ds = 0.0, 0.5, []
        while True:
            s += step
            if s >= L:
                break
            ds.append(s)
            step = min(step * 1.6, smax)
        ds.append(L)
        for s in ds:
            pts.append(tuple(prev[i] + u[i] * s for i in range(3)))
        prev = w
    return pts


def asm_check(mans, seq):
    """serial assembly: every part travels its path with all earlier parts in place; every bolt can be reached by the driver"""
    J = {j['name']: j for j in JOINTS}
    order = [n for n, _ in seq if PARTS[n]['printed']]
    paths = dict(seq)

    def bbox(m):
        b = m.bounding_box()
        return b[:3], b[3:]

    def apart(a, b):
        return any(a[1][k] < b[0][k] - 1e-6 or b[1][k] < a[0][k] - 1e-6 for k in range(3))

    boxes = {n: bbox(mans[n]) for n in order}
    fails, drv_fail, n_samples = [], [], 0
    for i, n in enumerate(order):
        if paths[n] == 'tilt':
            continue
        pred = order[:i]
        body = bolt_proxy(J[n]) if n in J else mans[n]
        b0 = bbox(body)
        size = [b0[1][k] - b0[0][k] for k in range(3)]
        worst = (0.0, None, None)
        for off in path_samples(paths[n], size):
            n_samples += 1
            bb = ([b0[0][k] + off[k] for k in range(3)], [b0[1][k] + off[k] for k in range(3)])
            moved = None
            for m in pred:
                if apart(bb, boxes[m]):
                    continue
                if moved is None:
                    moved = body.translate(list(off))
                v = (moved ^ mans[m]).volume()
                if v > worst[0]:
                    worst = (v, m, tuple(round(c, 1) for c in off))
        if worst[0] > 1.0:
            fails.append((n, round(worst[0], 1), worst[1], worst[2]))
        if n in J:
            d = driver_solid(J[n])
            db = bbox(d)
            hit = [(m, round((d ^ mans[m]).volume(), 1)) for m in pred if not apart(db, boxes[m]) and (d ^ mans[m]).volume() > 1.0]
            if hit:
                drv_fail.append((n, hit))
    return dict(asm_parts_checked=len(order), asm_samples=n_samples, asm_path_fail=fails, asm_driver_fail=drv_fail)


MOVERS = None


def movers():
    cI = GEO['cI']
    return {'knob': ((XK, 0, ZS), 'Y', 1.0), 'bevel_drive': ((XK, 0, ZS), 'Y', 1.0), 'drive_pin': ((XK, 0, ZS), 'Y', 1.0),
            'pinion_bevel': ((XK, YV, 0), 'Z', -1.0), 'idler_gear': ((cI[0], cI[1], 0), 'Z', Z_P / Z_I),
            'table_gear': ((TX, TY, 0), 'Z', -Z_P / Z_T), 'turntable_disc': ((TX, TY, 0), 'Z', -Z_P / Z_T)}


def check_motion4(mans):
    """fine sweep over two tooth pitches for the gear meshes, then a full turn of the table against everything around"""
    import numpy as np
    mv = movers()
    groups = [{'knob', 'bevel_drive', 'drive_pin'}, {'table_gear', 'turntable_disc'}]

    def rot(n, th):
        c, axis, k = mv[n]
        r = [0, 0, 0]
        r['XYZ'.index(axis)] = k * th
        return mans[n].translate([-c[0], -c[1], -c[2]]).rotate(r).translate(list(c))

    def same(a, b):
        return any(a in g and b in g for g in groups)

    worst = {}
    for th in np.arange(0.0, 45.01, 2.5):
        cur = {n: rot(n, th) for n in ('bevel_drive', 'pinion_bevel', 'idler_gear', 'table_gear')}
        for a, b in (('bevel_drive', 'pinion_bevel'), ('pinion_bevel', 'idler_gear'), ('idler_gear', 'table_gear')):
            worst[a + '|' + b] = max(worst.get(a + '|' + b, 0.0), (cur[a] ^ cur[b]).volume())
    statics = [n for n in mans if n not in mv and PARTS[n]['printed'] and not n.startswith('acc_')]
    sbox_ = {n: mans[n].bounding_box() for n in statics}

    def apart(a, b):
        return any(a[3 + k] < b[k] or b[3 + k] < a[k] for k in range(3))

    poses = 0
    names = list(mv)
    for th in np.arange(0.0, 1800.0, 15.0):
        poses += 1
        cur = {n: rot(n, th) for n in names}
        cb = {n: cur[n].bounding_box() for n in names}
        for n in names:
            for s_ in statics:
                if apart(cb[n], sbox_[s_]):
                    continue
                v = (cur[n] ^ mans[s_]).volume()
                if v > 0.01:
                    worst[n + '|' + s_] = max(worst.get(n + '|' + s_, 0.0), v)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if same(a, b) or apart(cb[a], cb[b]):
                    continue
                v = (cur[a] ^ cur[b]).volume()
                if v > 0.01:
                    worst[a + '|' + b] = max(worst.get(a + '|' + b, 0.0), v)
    c, axis, k = mv['pinion_bevel']
    wrong = (rot('bevel_drive', 10.0) ^ mans['pinion_bevel'].translate([-c[0], -c[1], 0]).rotate([0, 0, 10.0]).translate([c[0], c[1], 0])).volume()
    return {k_: round(v, 2) for k_, v in worst.items()}, round(wrong, 1), poses


def run_checks4():
    import manifold3d as m3
    import numpy as np
    bpy.context.view_layer.update()
    res = {}
    mn, mx = [1e9] * 3, [-1e9] * 3
    for n, p in PARTS.items():
        if n in ('knob', 'drive_pin') or n.startswith(('acc_', 'button_cap')):
            continue
        a, b = world_bbox(p['obj'])
        mn = [min(mn[i], a[i]) for i in range(3)]
        mx = [max(mx[i], b[i]) for i in range(3)]
    res['overall_mm'] = [round(mx[i] - mn[i], 1) for i in range(3)]
    bed = sorted(BED, reverse=True)
    res['bed_fail'] = []
    for n, p in PARTS.items():
        if p['printed']:
            a, b = world_bbox(p['obj'])
            dims = sorted([b[i] - a[i] for i in range(3)], reverse=True)
            if not all(dims[i] <= bed[i] - 5 for i in range(3)):
                res['bed_fail'].append((n, [round(d, 1) for d in dims]))
    mans, bad = {}, []
    for n, p in PARTS.items():
        try:
            mm = to_manifold(p['obj'])
            if mm.status() != m3.Error.NoError or mm.volume() <= 0:
                bad.append((n, str(mm.status())))
            else:
                mans[n] = mm
        except Exception as e:
            bad.append((n, repr(e)))
    res['not_manifold'] = bad
    names = sorted(mans)
    boxes = {n: world_bbox(PARTS[n]['obj']) for n in names}
    hits, pairs = [], 0
    for i, n1 in enumerate(names):
        for n2 in names[i + 1:]:
            (a0, a1), (b0, b1) = boxes[n1], boxes[n2]
            if any(a1[k] < b0[k] or b1[k] < a0[k] for k in range(3)):
                continue
            pairs += 1
            vol_ = (mans[n1] ^ mans[n2]).volume()
            if vol_ > 1.0:
                hits.append((n1, n2, round(vol_, 1)))
    res['pairs_checked'] = pairs
    res['interference'] = hits
    a = m3.Manifold.cube([10, 10, 10])
    res['selftest_overlap_mm3'] = round((a ^ a.translate([5, 0, 0])).volume(), 1)
    if bad:
        return res, mans

    def vol(a_, b_):
        return round((a_ ^ b_).volume(), 2)

    eng = {}
    for j in JOINTS:
        b = mans[j['name']]
        ax = j['axis']
        eng[j['name']] = vol(b.translate([-ax[0] * 0.8, -ax[1] * 0.8, -ax[2] * 0.8]), mans[j['thr']])
    res['bolts_total'] = len(JOINTS)
    res['bolts_not_engaged'] = [n for n, v in eng.items() if v <= 0.5]
    res['bolt_pull_min_mm3'] = min(eng.values())
    res['retention'] = dict(
        idler_lift2=vol(mans['idler_gear'].translate([0, 0, 2]), [mans[j['name']] for j in JOINTS if j['name'].startswith('retainer')][0]),
        table_lift2=vol(mans['table_gear'].translate([0, 0, 2]), [mans[j['name']] for j in JOINTS if j['name'].startswith('axle')][0]),
        pinion_lift3=max(vol(mans['pinion_bevel'].translate([0, 0, 3]), mans[k]) for k in ('knob', 'bevel_drive')),
        knob_pull2_gear_on_block=vol(mans['bevel_drive'].translate([0, -2, 0]), mans['base_R']),
        knob_pull2_pin=vol(mans['knob'].translate([0, -2, 0]), mans['drive_pin']),
        knob_push2_wall=vol(mans['knob'].translate([0, 2, 0]), mans['base_R']),
        disc_lift_free=vol(mans['turntable_disc'].translate([0, 0, 6]), mans['table_gear']))
    btn = {}
    for n in ('button_cap_1', 'button_cap_2'):
        c = mans[n]
        others = [mans[k] for k in ('base_L', 'switch_plate', 'floor_L', 'plate_keeper') if k in mans]
        btn[n] = dict(pressed=max(vol(c.translate([0, 1.5, 0]), o) for o in others),
                      seated=max(vol(c, o) for o in others),
                      pull_blocked=vol(c.translate([0, -1.5, 0]), mans['base_L']))
    btn['plate_back1_blocked_by_keeper'] = vol(mans['switch_plate'].translate([0, 1.0, 0]), mans['plate_keeper'])
    btn['plate_forward1_blocked_by_stops'] = vol(mans['switch_plate'].translate([0, -1.0, 0]), mans['base_L'])
    btn['keeper_back1_blocked'] = vol(mans['plate_keeper'].translate([0, 1.0, 0]), mans['base_L'])
    res['buttons'] = btn
    # grille halves: tool-less removal
    worst = 0.0
    obst = [k for k in names if k.startswith(('floor_', 'ceiling_', 'rear_roof_', 'rear_side_', 'rear_base_', 'side_liner_', 'base_', 'roof_',
                                              'side_', 'filter_support_'))]
    poses = cassette_poses()
    REPORT['cassette_poses'] = len(poses)
    for cn in ('cassette_L', 'cassette_R'):
        c0 = mans[cn]
        for (yb, zb, phi) in poses[1:]:
            c = c0.translate([0, -330.0, -58.0]).rotate([-phi, 0, 0]).translate([0, yb, zb])
            for k in obst:
                worst = max(worst, (c ^ mans[k]).volume())
    res['cassette_removal_worst_mm3'] = round(worst, 2)
    res['cassette_straight_pull_blocked_mm3'] = max(vol(mans[cn].translate([0, -6, 0]), mans[k]) for cn in ('cassette_L', 'cassette_R') for k in obst)
    res['motion_worst_mm3'], res['motion_wrong_dir_selftest_mm3'], res['motion_poses_full_turn'] = check_motion4(mans)
    res['accessories_bad'] = [n for n, d in m2.check_accessories(mans).items() if d['seated'] > 0.5 or d['pull_blocked'] <= 0.5 or d['insert_path'] > 0.5]

    def probe(path):
        pr = None
        for a_, b_ in zip(path[:-1], path[1:]):
            lo = [min(a_[i], b_[i]) - 2 for i in range(3)]
            hi = [max(a_[i], b_[i]) + 2 for i in range(3)]
            seg = m3.Manifold.cube([hi[i] - lo[i] for i in range(3)]).translate(lo)
            pr = seg if pr is None else pr + seg
        return [(n, round((mans[n] ^ pr).volume(), 1)) for n in names if (mans[n] ^ pr).volume() > 0.5]

    res['wire_path_led_hits'] = probe([(-209, 165, 357), (-209, 165, 370), (-209, 305, 370), (-235, 305, 368), (-235, 305, 46), (-150, 305, 46),
                                       (-150, 300, 30), (-150, 34, 30), (-182, 34, 30)])
    res['wire_path_jack_hits'] = probe([(-200, 432, 28), (-200, 36, 28), (-182, 36, 28)])
    res['wire_path_fans_hits'] = probe([(-200, 400, 75), (-200, 400, 28)])
    res['wire_probe_selftest_hits'] = len(probe([(-200, 200, 28), (-260, 200, 28)]))
    seq = asm_plan()
    res.update(asm_check(mans, seq))
    bad_seq = [(n, ([(0.0, -90.0, 0.0)] if n == 'button_cap_1' else [(0.0, 110.0, 0.0)] if n == 'knob' else w)) for n, w in seq]
    res['asm_selftest_caught'] = sorted(f[0] for f in asm_check(mans, bad_seq)['asm_path_fail'])
    global DRV_R
    keep = DRV_R
    DRV_R = 19.5                                             # a T-handle 40 mm wide needs this much room to turn
    res['bolts_where_T_handle_cannot_turn'] = len(asm_check(mans, seq)['asm_driver_fail'])
    DRV_R = keep
    res['printed_parts'] = sum(1 for p in PARTS.values() if p['printed'])
    res['volume_cm3'] = round(sum(mans[n].volume() for n in names if PARTS[n]['printed']) / 1000)
    res['area_cm2'] = round(sum(mans[n].surface_area() for n in names if PARTS[n]['printed']) / 100)
    return res, mans


# ================= animation: disassembly and assembly along the checked paths =================
F_DIS0, F_HOLD, F_MOVE, F_SPIN = 16, 24, 330, 72
A_SPAN = None


def anim_times(seq):
    J = {j['name'] for j in JOINTS}
    t, times, prev = 0.0, {}, None
    for n, wps in seq:
        base = n.rsplit('_', 1)[0]
        pair = prev is not None and prev.rsplit('_', 1)[0] == base and n[-2:] in ('_L', '_R') and prev[-2:] in ('_L', '_R')
        if n in J:
            dur, adv = 12.0, 1.5
        elif wps == 'tilt':
            dur, adv = 44.0, 0.0 if pair else 10.0
        else:
            dur, adv = 22.0, 0.0 if pair else 8.0
        if prev is not None:
            t += adv
        times[n] = (t, t + dur)
        prev = n
    return times, max(b for a, b in times.values())


def anim_setup():
    global A_SPAN
    sc = bpy.context.scene
    seq = asm_plan()
    times, A_SPAN = anim_times(seq)
    k_t = F_MOVE / A_SPAN
    f_dis1 = F_DIS0 + F_MOVE
    f_asm0 = f_dis1 + F_HOLD
    f_asm1 = f_asm0 + F_MOVE
    f_end = f_asm1 + F_SPIN
    for n in ('cassette_L', 'cassette_R'):
        m2.set_origin(n, (0, 330.0, 58.0))
    poses = cassette_poses()
    far = {}
    for n, wps in seq:
        ob = PARTS[n]['obj']
        l0 = Vector(PARTS[n].get('loc0', (0, 0, 0)))
        t0, t1 = times[n]
        if n == 'knob':
            ob.animation_data_clear()
        if wps == 'tilt':
            keys = [(Vector((0, (yb - 330.0) * S, (zb - 58.0) * S)), -radians(phi)) for (yb, zb, phi) in poses]
            fr_ = [i / (len(keys) - 1) for i in range(len(keys))]
        else:
            pts = [Vector((0, 0, 0))] + [Vector(w) * S for w in wps]
            lens = [(pts[i + 1] - pts[i]).length for i in range(len(pts) - 1)]
            tot = sum(lens)
            fr_, acc = [0.0], 0.0
            for L in lens:
                acc += L
                fr_.append(acc / tot)
            keys = [(p, None) for p in pts]
        far[n] = keys[-1]
        frames = [(1, keys[0]), (f_end, keys[0])]
        for f, k in zip(fr_, keys):                       # f = 0 at home, 1 far away
            t_asm = t1 - (t1 - t0) * f                    # assembly: far at t0, home at t1
            frames.append((f_asm0 + t_asm * k_t, k))
            frames.append((F_DIS0 + (A_SPAN - t_asm) * k_t, k))
        for f, (off, ang) in frames:
            ob.location = l0 + off
            ob.keyframe_insert('location', frame=f)
            if ang is not None:
                ob.rotation_euler[0] = ang
                ob.keyframe_insert('rotation_euler', index=0, frame=f)
        for fc in m2.fcurves_of(ob):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    knob = PARTS['knob']['obj']
    for f, ang in ((1, 0.0), (f_asm1, 0.0), (f_end, 2 * pi * 2)):
        knob.rotation_euler[1] = ang
        knob.keyframe_insert('rotation_euler', index=1, frame=f)
    for fc in m2.fcurves_of(knob):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    sc.frame_start, sc.frame_end = 1, int(f_end)
    sc.render.fps = 24
    sc.frame_set(1)
    return dict(seq=seq, far=far, f_dis1=f_dis1, f_asm0=f_asm0, f_asm1=f_asm1, f_end=int(f_end), f_mid=int(f_dis1 + F_HOLD // 2))


def anim_verify(A):
    sc = bpy.context.scene
    bad = []
    for f, home in ((1, True), (A['f_mid'], False), (int(A['f_asm1']), True), (A['f_end'], True)):
        sc.frame_set(int(f))
        for n, wps in A['seq']:
            ob = PARTS[n]['obj']
            l0 = Vector(PARTS[n].get('loc0', (0, 0, 0)))
            want = l0 if home else l0 + A['far'][n][0]
            if (ob.location - want).length > 1e-6:
                bad.append((n, int(f)))
    sc.frame_set(1)
    return bad


def rig4():
    cI = GEO['cI']
    for n in ('knob', 'bevel_drive', 'drive_pin'):
        m2.set_origin(n, (XK, 0, ZS))
    m2.set_origin('pinion_bevel', (XK, YV, 0))
    m2.set_origin('idler_gear', (cI[0], cI[1], 0))
    m2.set_origin('table_gear', (TX, TY, 0))
    m2.set_origin('turntable_disc', (TX, TY, 0))
    knob = PARTS['knob']['obj']
    for n in ('bevel_drive', 'drive_pin'):
        m2.add_driver(n, 1, 'a', knob)
    m2.add_driver('pinion_bevel', 2, '-a', knob)
    m2.add_driver('idler_gear', 2, 'a*%d/%d' % (Z_P, Z_I), knob)
    m2.add_driver('table_gear', 2, '-a*%d/%d' % (Z_P, Z_T), knob)
    m2.add_driver('turntable_disc', 2, '-a*%d/%d' % (Z_P, Z_T), knob)


def finish_shading4():
    for n, p in PARTS.items():
        ob = p['obj']
        if p['material'] == 'ext' and not n.startswith(('bolt_', 'axle_', 'retainer_')):
            shade(ob, bevel=0.7, seg=1)
        else:
            shade(ob)


def setup(rx=800, ry=600, spp=20):
    sc = nb.setup_scene((rx, ry), spp)
    nb.make_materials()
    M['gear'] = nb.mat('NN_gear', (0.55, 0.30, 0.08), rough=0.45)
    M['acc'] = nb.mat('NN_accessory', (0.075, 0.078, 0.085), rough=0.42)
    return sc


GROUP_NAMES = {'1 основание': '1 Base · основание', '2 механика': '2 Mechanics · механика', '3 корпус': '3 Body · корпус',
               '4 вкладыши': '4 Liners · вкладыши', '5 решётка и фильтр': '5 Grille and filter · решётка и фильтр',
               '6 задний модуль': '6 Rear module · задний модуль', '7 покупное': '7 Bought parts · покупное',
               '8 аксессуары': '8 Holders · аксессуары', '9 крепёж': '9 Fasteners and tools · крепёж'}


def collections():
    sc = bpy.context.scene
    for n, p in PARTS.items():
        cname = GROUP_NAMES.get(p['group'], p['group'])
        col = bpy.data.collections.get(cname)
        if not col:
            col = bpy.data.collections.new(cname)
            sc.collection.children.link(col)
        for cc in list(p['obj'].users_collection):
            cc.objects.unlink(p['obj'])
        col.objects.link(p['obj'])


VERSION = 'v2_5'

if __name__ == '__main__':
    out = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else 'check'
    rx, ry, spp = (int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 else (800, 600, 20)
    os.makedirs(out, exist_ok=True)
    sc = setup(rx, ry, spp)
    build3()
    views = mode.split(',')
    if 'nocheck' not in views:
        REPORT['checks'], _ = run_checks4()
        c = REPORT['checks']
        json.dump(REPORT, open(os.path.join(out, 'report.json'), 'w'), ensure_ascii=False, indent=1, default=str)
        for k, v in c.items():
            print(k.upper(), v)
        from collections import Counter
        print('FALLBACKS', dict(Counter(FALLBACKS)))
        print('BOLTS', REPORT['bolts'])
    if mode == 'check':
        sys.exit(0)
    finish_shading4()
    rig4()
    collections()
    A = anim_setup()
    print('ANIM_BAD', anim_verify(A), 'FRAMES', A['f_end'], 'DIS', F_DIS0, A['f_dis1'], 'ASM', A['f_asm0'], A['f_asm1'])
    json.dump({k: A[k] for k in ('f_dis1', 'f_asm0', 'f_asm1', 'f_end', 'f_mid')}, open(os.path.join(out, 'anim.json'), 'w'))
    if 'save' in views:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, f'NN_monolith_{VERSION}.blend'))
