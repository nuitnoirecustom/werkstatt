import bpy  # must be first
import bmesh, math, sys, os, json
from math import sin, cos, tan, acos, pi, radians, sqrt
from mathutils import Vector
import shapely
from shapely.geometry import Polygon, Point, box as sbox
from shapely.ops import unary_union
from shapely import affinity

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nn_booth as nb
from nn_booth import extrude_poly, box, boolean, shade, obj_from_bm, area, M, S

# ================= parameters (mm) =================
XO, XI = 250.0, 220.0          # outer half width, chamber half width
HB, ZC, ZT = 58.0, 358.0, 388.0  # base top, roof bottom, total height
DB, DR = 330.0, 110.0          # body depth, rear module depth
DT = DB + DR
R_OUT, CH = 14.0, 10.0         # outer rounding, portal chamfer
LIN, CEIL = 4.0, 8.0           # liner thickness, ceiling panel thickness
BED = (340.0, 320.0, 340.0)

# hardware (sources: Noctua spec sheet, LED strip width guides, heat-set insert charts, Skadis accessory guides)
FAN, FAN_T, FAN_HOLES = 120.0, 25.0, 105.0
LED_W, LED_CH_W, LED_CH_D = 10.0, 10.6, 6.0
D_CLR, D_INS, L_INS = 3.4, 4.0, 6.7       # M3 clearance, M3 insert hole, insert hole depth
SLOT_W, SLOT_H = 5.0, 15.0                # Skadis slot
SLOT_PX, SLOT_PZ = 20.0, 40.0             # column pitch, slot pitch in a column (to verify on a real board)
MAG_D, MAG_T = 6.2, 2.2                   # pocket for 6x2 magnet

# mechanics
MOD, FACE = 2.0, 6.0
Z_P, Z_I, Z_T, Z_BEV = 16, 64, 80, 16
XK, YV, ZS = 190.0, 56.0, 33.0            # knob x, vertical axis y, knob shaft height
TX, TY = 0.0, 165.0                       # turntable centre
GZ0 = 6.0                                 # spur gears bottom plane
BACKLASH = 0.25

PARTS = {}
REPORT = {}
GEO = {}


# ================= helpers =================
def cyl(name, axis, c1, c2, r, a0, a1, n=32):
    return extrude_poly(name, Point(c1, c2).buffer(r, max(4, n // 4)), a0, a1, axis)


def cut(a, b, keep=False):
    boolean(a, b, 'DIFFERENCE', keep)


def inter(a, b, keep=True):
    boolean(a, b, 'INTERSECT', keep)


def union(a, b):
    boolean(a, b, 'UNION')


def drill(targets, axis, c1, c2, d, a0, a1):
    for t in targets:
        REPORT.setdefault('holes', {})
        REPORT['holes'][str(d)] = REPORT['holes'].get(str(d), 0) + (2 if t.name in ('side', 'rear_side', 'side_liner') else 1)
        cut(t, cyl('drill', axis, c1, c2, d / 2, a0, a1, 24))


def copy_obj(ob, name):
    cp = ob.copy()
    cp.data = ob.data.copy()
    cp.name = name
    bpy.context.scene.collection.objects.link(cp)
    return cp


def mirror(ob, name):
    cp = copy_obj(ob, name)
    bm = bmesh.new()
    bm.from_mesh(cp.data)
    for v in bm.verts:
        v.co.x = -v.co.x
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(cp.data)
    bm.free()
    return cp


def split_lr(ob, name_l, name_r, foot_r=None):
    big = 3000
    if foot_r is None:
        foot_r = sbox(0, -big, big, big)
    foot_l = sbox(-big, -big, big, big).difference(foot_r)
    r = copy_obj(ob, name_r)
    inter(r, extrude_poly('foot', foot_r, -big, big, 'Z'), keep=False)
    ob.name = name_l
    inter(ob, extrude_poly('foot', foot_l, -big, big, 'Z'), keep=False)
    return ob, r


def reg(ob, name, group, material, explode=(0, 0, 0), printed=True):
    ob.name = name
    ob.data.name = name
    ob.data.materials.clear()
    ob.data.materials.append(M[material])
    PARTS[name] = dict(obj=ob, group=group, explode=explode, printed=printed, material=material)
    return ob


def stadium_v(c, z0, z1, w):
    """vertical slot of width w centred at c, spanning z0..z1 (profile coords u=c, v=z)"""
    return sbox(c - 0.001, z0 + w / 2, c + 0.001, z1 - w / 2).buffer(w / 2, 6)


# ================= gears =================
def inv(a):
    return tan(a) - a


def tooth_profile(rp, m, backlash, n=7, pa=radians(20)):
    """one tooth in polar (radius, half-angle offsets), tooth centred on angle 0"""
    rb, ra, rf = rp * cos(pa), rp + m, rp - 1.25 * m
    psi_b = (pi * m / 2 - backlash) / (2 * rp) + inv(pa)
    r0 = max(rb, rf)
    flank = []
    for i in range(n + 1):
        rr = r0 + (ra - r0) * i / n
        flank.append((rr, psi_b - inv(acos(min(1.0, rb / rr)))))
    seq = []
    if rf < rb:
        seq.append((rf, -flank[0][1]))
    seq += [(rr, -th) for rr, th in flank]
    seq += [(rr, th) for rr, th in reversed(flank)]
    if rf < rb:
        seq.append((rf, flank[0][1]))
    return seq


def spur_poly(z, m=MOD, backlash=BACKLASH, phase=0.0):
    prof = tooth_profile(m * z / 2, m, backlash)
    pts = []
    for k in range(z):
        c = 2 * pi * k / z + phase
        pts += [(rr * cos(c + th), rr * sin(c + th)) for rr, th in prof]
    return Polygon(pts)


def bevel_gear(name, z, apex, axis, u, v, phase=0.0, m=MOD, face=8.0, backlash=BACKLASH, fan_large=20.0, fan_small=12.0):
    """straight mitre bevel gear (pitch cone 45 deg), Tredgold approximation.
    apex: pitch cone apex (mm), axis: unit vector from apex towards the gear, u/v: unit vectors spanning the rotation plane"""
    d = radians(45)
    r = m * z / 2
    re = r / sin(d)
    rv = r / cos(d)
    prof = tooth_profile(rv, m, backlash)
    ring = []
    for k in range(z):
        c = 2 * pi * k / z + phase
        for rho, thv in prof:
            th = c + thv * rv / r
            rad = r + (rho - rv) * cos(d)
            ax = r / tan(d) - (rho - rv) * sin(d)
            ring.append((rad, ax, th))
    ks = (re - face) / re
    apex, axis, u, v = Vector(apex), Vector(axis), Vector(u), Vector(v)
    bm = bmesh.new()

    def P(rad, ax, th, k=1.0):
        p = apex + axis * (ax * k) + (u * cos(th) + v * sin(th)) * (rad * k)
        return bm.verts.new(p * S)

    big = [P(*q) for q in ring]
    small = [P(*q, k=ks) for q in ring]
    cb = bm.verts.new((apex + axis * fan_large) * S)
    cs = bm.verts.new((apex + axis * fan_small) * S)
    n = len(ring)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((big[i], big[j], small[j], small[i]))
        bm.faces.new((cb, big[j], big[i]))
        bm.faces.new((cs, small[i], small[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return obj_from_bm(name, bm)


def frac(theta, phase, z):
    return ((theta - phase) * z / (2 * pi)) % 1.0


def mate_phase(phase1, z1, c1, z2, c2):
    """phase of gear 2 so that it meshes with gear 1 (centres c1, c2)"""
    beta = math.atan2(c2[1] - c1[1], c2[0] - c1[0])
    f1 = frac(beta, phase1, z1)
    f2 = (0.5 - f1) % 1.0
    return (beta + pi) - f2 * 2 * pi / z2


def circle_intersections(c1, r1, c2, r2):
    dx, dy = c2[0] - c1[0], c2[1] - c1[1]
    d = sqrt(dx * dx + dy * dy)
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h = sqrt(max(0.0, r1 * r1 - a * a))
    mx, my = c1[0] + a * dx / d, c1[1] + a * dy / d
    return [(mx + h * dy / d, my - h * dx / d), (mx - h * dy / d, my + h * dx / d)]


# ================= shared cutters =================
def make_envelope():
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(2 * XO * S, DT * S, ZT * S), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, DT / 2 * S, ZT / 2 * S), verts=bm.verts)
    upper = [e for e in bm.edges if not all(v.co.z < 1e-6 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=upper, offset=R_OUT * S, segments=6, profile=0.5, affect='EDGES')
    lower = [e for e in bm.edges if all(v.co.z < 1e-6 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=lower, offset=2.0 * S, segments=1, profile=0.5, affect='EDGES')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return obj_from_bm('cut_envelope', bm)


def make_frustum():
    e = CH + 12
    z0, z1 = HB, ZC - CEIL
    bm = bmesh.new()
    f = [bm.verts.new((sx * (XI + e) * S, -12 * S, z * S)) for sx, z in ((-1, z0 - e), (1, z0 - e), (1, z1 + e), (-1, z1 + e))]
    b = [bm.verts.new((sx * XI * S, CH * S, z * S)) for sx, z in ((-1, z0), (1, z0), (1, z1), (-1, z1))]
    bm.faces.new(f)
    bm.faces.new(b[::-1])
    for i in range(4):
        bm.faces.new((f[i], b[i], b[(i + 1) % 4], f[(i + 1) % 4]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return obj_from_bm('cut_portal', bm)


# ================= build =================
def build():
    env = make_envelope()
    fr = make_frustum()
    seam_w = sbox(-4, -100, 4, 1000)
    side_ys = (40.0, 165.0, 290.0)
    rear_ys = (360.0, 410.0)
    zs3 = (110.0, 208.0, 306.0)

    # ---------- gear layout ----------
    rP, rI, rT = MOD * Z_P / 2, MOD * Z_I / 2, MOD * Z_T / 2
    cP, cT = (XK, YV), (TX, TY)
    cands = circle_intersections(cP, rP + rI + 0.1, cT, rI + rT + 0.1)
    ok = [c for c in cands if c[0] + rI + MOD <= 208 and c[1] - rI - MOD >= 12 and c[1] + rI + MOD <= 318]
    cI = max(ok, key=lambda c: c[1])
    GEO['cI'] = cI
    REPORT['gears'] = dict(pinion=dict(z=Z_P, c=cP), idler=dict(z=Z_I, c=[round(v, 2) for v in cI]), table=dict(z=Z_T, c=cT),
                           dist_PI=round(math.dist(cP, cI), 3), nominal_PI=rP + rI,
                           dist_IT=round(math.dist(cI, cT), 3), nominal_IT=rI + rT,
                           ratio_knob_to_table=Z_T / Z_P, module=MOD)

    # ---------- BASE (body) ----------
    base = box('base', -XO, XO, 0, DB, 0, HB)
    inter(base, env)
    cut(base, fr, keep=True)
    seam_base = unary_union([sbox(-4, 8, 4, 70), sbox(-4, 260, 4, 322)])
    cut(base, extrude_poly('c', sbox(-212, 8, 212, 322).difference(seam_base), 4, 40, 'Z'))
    cut(base, extrude_poly('c', sbox(-212, 22, 212, 308).difference(seam_base), 40, 54, 'Z'))
    cut(base, box('c', -XI, XI, 4, DB + 1, 54, HB + 1))                      # floor panel seat
    for (cx, cy, rr, top) in ((TX, TY, 5.0, 52.0), (XK, YV, 4.0, 26.0), (cI[0], cI[1], 4.0, 14.0)):
        union(base, cyl('p', 'Z', cx, cy, rr, 3.5, top))                        # axle posts
        union(base, cyl('p', 'Z', cx, cy, rr + 4.0, 3.5, GZ0 - 0.4))            # thrust collars
    union(base, box('p', XK - 9, XK + 9, 10, 24, 3.5, ZS + 8))                # pillow block for the knob shaft
    cut(base, box('c', -232, -160, 2.5, 8.5, 14, 38))                         # thin panel behind the switches
    for cx in (-212.0, -186.0):
        cut(base, box('c', cx - 9.7, cx + 9.7, -1, 3, 26 - 6.6, 26 + 6.6))    # rocker switch cut-outs 19.4 x 13.2
    cut(base, box('c', -240, -205, 298, 312, 30, HB + 1))                     # wire drop from the left wall
    drill([base], 'Y', XK, ZS, 8.4, -1, 25)                                   # knob shaft bearing (wall + pillow block)
    for sx in (-1, 1):
        for y in side_ys:
            drill([base], 'Z', sx * 235, y, D_INS, HB - L_INS, HB + 1)        # inserts for side walls
        for x in (60.0, 180.0):
            drill([base], 'Y', sx * x, 24, D_CLR, 321, 331)                   # bolts to the rear module
    for y in (40.0, 290.0):
        drill([base], 'X', y, 24, D_CLR, -5, 5)                               # seam bolts L-R

    # ---------- REAR BASE ----------
    rbase = box('rear_base', -XO, XO, DB, DT, 0, HB)
    inter(rbase, env)
    cut(rbase, extrude_poly('c', sbox(-216, DB + 4, 216, DT - 4).difference(seam_w), -1, 54, 'Z'))
    union(rbase, box('p', -214, 214, DT - 16, DT - 6, HB - 2, HB + 10))       # seat lip for the back panel
    drill([rbase], 'Y', -200, 28, 8.2, DT - 5, DT + 1)                        # DC jack
    drill([rbase], 'X', DB + 55, 27, D_CLR, -5, 5)
    for sx in (-1, 1):
        for x in (60.0, 180.0):
            drill([rbase], 'Y', sx * x, 24, D_CLR, DB - 1, DB + 5)
        for y in rear_ys:
            drill([rbase], 'Z', sx * 235, y, D_INS, HB - L_INS, HB + 1)
        drill([rbase], 'Y', sx * 110, HB + 5, D_INS, DT - 6 - L_INS, DT - 5.9)

    # ---------- SIDE WALL (right, mirrored later) ----------
    side = box('side', 224, XO, 0, DB, HB, ZC)
    inter(side, env)
    cut(side, fr, keep=True)
    cut(side, box('c', 223, 245, 16, 314, 72, 344))
    slots = []
    ncol = 0
    y = 35.0
    while y <= 295.0:
        z = 100.0 + (SLOT_PZ / 2 if ncol % 2 else 0)
        while z <= 332.0:
            slots.append(stadium_v(y, z - SLOT_H / 2, z + SLOT_H / 2, SLOT_W))
            z += SLOT_PZ
        y += SLOT_PX
        ncol += 1
    cut(side, extrude_poly('c', unary_union(slots), 240, 262, 'X'))
    REPORT['pegboard'] = dict(slots_per_side=len(slots), slot=[SLOT_W, SLOT_H], column_pitch=SLOT_PX, slot_pitch=SLOT_PZ,
                              skin_thickness=XO - 245, cavity_depth=245 - 224)
    for y in side_ys:
        drill([side], 'Z', 235, y, D_CLR, HB - 1, 73)
        drill([side], 'Z', 235, y, D_CLR, 343, ZC + 1)
    for z0, z1 in ((HB - 1, 73), (343, ZC + 1)):
        drill([side], 'Z', 235, 305, 10.0, z0, z1)                            # wire pass
    for z in zs3:
        drill([side], 'Y', 235, z, D_INS, DB - L_INS, DB + 1)                 # inserts for the rear module
    mags_side = [(8.0, 100.0), (8.0, 316.0), (322.0, 100.0), (322.0, 316.0)]
    for (y, z) in mags_side:
        drill([side], 'X', y, z, MAG_D, 224 - 0.01, 224 + MAG_T)

    # ---------- ROOF ----------
    roof = box('roof', -XO, XO, 0, DB, ZC, ZT)
    inter(roof, env)
    cut(roof, fr, keep=True)
    cut(roof, extrude_poly('c', sbox(-XI, 16, XI, 314).difference(seam_w), ZC - 1, ZT - 4, 'Z'))
    cut(roof, box('c', -240, -214, 298, 312, ZC - 1, ZC + 16))                # wire notch to the left wall
    for y in (60.0, 165.0, 270.0):
        drill([roof], 'X', y, 371, D_CLR, -5, 5)
    for sx in (-1, 1):
        for y in side_ys:
            drill([roof], 'Z', sx * 235, y, D_INS, ZC - 1, ZC + L_INS)
        for x in (60.0, 170.0):
            drill([roof], 'Y', sx * x, 373, D_INS, DB - L_INS, DB + 1)        # inserts for the rear roof
            for y in (12.0, 322.0):
                drill([roof], 'Z', sx * x, y, D_INS, ZC - 1, ZC + L_INS)      # inserts for the ceiling panel

    # ---------- REAR ROOF ----------
    rroof = box('rear_roof', -XO, XO, DB, DT, ZC, ZT)
    inter(rroof, env)
    cut(rroof, extrude_poly('c', sbox(-XI, DB + 6, XI, DT - 6).difference(seam_w), ZC - 1, ZT - 4, 'Z'))
    union(rroof, box('p', -214, 214, DT - 16, DT - 6, ZC - 10, ZT - 3))       # seat lip: a rib from the roof skin down
    drill([rroof], 'X', DB + 55, 371, D_CLR, -5, 5)
    for sx in (-1, 1):
        for x in (60.0, 170.0):
            drill([rroof], 'Y', sx * x, 373, D_CLR, DB - 1, DB + 7)
        for y in rear_ys:
            drill([rroof], 'Z', sx * 235, y, D_INS, ZC - 1, ZC + L_INS)
        drill([rroof], 'Y', sx * 110, ZC - 5, D_INS, DT - 6 - L_INS, DT - 5.9)

    # ---------- REAR SIDE (right, mirrored later) ----------
    rside = box('rear_side', 224, XO, DB, DT, HB, ZC)
    inter(rside, env)
    cut(rside, box('c', 223, 245, DB + 6, DT - 6, HB + 6, ZC - 6))
    union(rside, box('p', 216, 245.5, 346, 352, HB, ZC))                      # seat for the grille cassette (rib to the skin)
    union(rside, box('p', 214, 245.5, 369, 379, HB, ZC))                      # rail for the filter support
    union(rside, box('p', 214, 245.5, DT - 16, DT - 6, HB, ZC))               # seat lip for the back panel
    for z in zs3:
        drill([rside], 'Y', 235, z, D_CLR, DB - 1, DB + 7)
        drill([rside], 'Y', 219, z, D_INS, 369 - 0.01, 369 + L_INS)
        drill([rside], 'Y', 219, z, D_INS, DT - 6 - L_INS, DT - 5.9)
        drill([rside], 'Y', 220, z, MAG_D, 346 - 0.01, 346 + MAG_T)
    for y in rear_ys:
        drill([rside], 'Z', 235, y, D_CLR, HB - 1, HB + 7)
        drill([rside], 'Z', 235, y, D_CLR, ZC - 7, ZC + 1)

    # ---------- LINERS ----------
    ceil = box('ceiling', -224, 224, 2, DB, ZC - CEIL, ZC)
    led_ys = (50.0, 165.0, 280.0)
    for y in led_ys:
        cut(ceil, box('c', -214, 214, y - LED_CH_W / 2, y + LED_CH_W / 2, ZC - CEIL - 1, ZC - CEIL + LED_CH_D))
        drill([ceil], 'Z', -209, y, 6.0, ZC - 3, ZC + 1)
    cut(ceil, fr, keep=True)
    for sx in (-1, 1):
        for x in (60.0, 170.0):
            for y in (12.0, 322.0):
                drill([ceil], 'Z', sx * x, y, D_CLR, ZC - CEIL - 1, ZC + 1)

    floor = box('floor', -XI, XI, 4, DB, 54, HB)
    cut(floor, cyl('c', 'Z', TX, TY, 107.0, 50, 62, 96))
    cut(floor, fr, keep=True)

    sliner = box('side_liner', XI, 224, 2, DB, HB, ZC - CEIL)
    cut(sliner, fr, keep=True)
    for (y, z) in mags_side:
        drill([sliner], 'X', y, z, MAG_D, 224 - MAG_T, 224.01)

    # ---------- GRILLE CASSETTE (two layers, labyrinth) ----------
    pitch, gap_f, gap_r = 16.0, 9.0, 5.0
    xs = [-208.0 + pitch * i for i in range(27)]
    zg0, zg1 = HB + 18, ZC - CEIL - 14
    f_slots = unary_union([stadium_v(x, zg0, zg1, gap_f) for x in xs])
    r_slots = unary_union([stadium_v(x + pitch / 2, zg0, zg1, gap_r) for x in xs[:-1]])
    plate = sbox(-224, HB, 224, ZC)
    gfront = extrude_poly('grille_front', plate.difference(f_slots), DB, DB + 4, 'Y')
    grear = extrude_poly('grille_rear', plate.difference(r_slots), DB + 12, DB + 16, 'Y')
    rim = plate.difference(sbox(-216, HB + 8, 216, ZC - 8))
    union(grear, extrude_poly('p', rim, DB + 4, DB + 12.01, 'Y'))
    for sx in (-1, 1):
        for z in zs3:
            drill([grear], 'Y', sx * 220, z, MAG_D, DB + 16 - MAG_T, DB + 16.01)
    window = sbox(-216, zg0, 216, zg1)
    open_straight = window.intersection(f_slots).intersection(r_slots).area
    REPORT['grille'] = dict(pitch=pitch, front_gap=gap_f, front_bar=pitch - gap_f, rear_gap=gap_r, rear_bar=pitch - gap_r,
                            layer_spacing=8.0, straight_through_open_mm2=round(open_straight, 3),
                            front_open_cm2=round(f_slots.area / 100, 1), rear_open_cm2=round(r_slots.area / 100, 1),
                            fan_swept_cm2_two=round(2 * pi * (57 ** 2 - 20 ** 2) / 100, 1))

    # ---------- FILTER SUPPORT ----------
    wins = []
    for i in range(6):
        for j in range(4):
            x0 = -207 + i * 69.5
            z0 = HB + 12 + j * 69.5
            wins.append(sbox(x0, z0, x0 + 62, z0 + 62).buffer(-5).buffer(5, 4))
    fsup = extrude_poly('filter_support', plate.difference(unary_union(wins)), 366, 369, 'Y')
    for sx in (-1, 1):
        for z in zs3:
            drill([fsup], 'Y', sx * 219, z, D_CLR, 365, 370)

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
    back = extrude_poly('back_panel', plate.difference(ex), DT - 6, DT, 'Y')
    REPORT['exhaust'] = dict(open_cm2_per_fan=round(ex.area / 200, 1), fan_swept_cm2=round(pi * (57 ** 2 - 20 ** 2) / 100, 1))
    for (fx, fz) in fan_c:
        for sx in (-1, 1):
            for sz in (-1, 1):
                drill([back], 'Y', fx + sx * FAN_HOLES / 2, fz + sz * FAN_HOLES / 2, 4.5, DT - 7, DT + 1)
    for sx in (-1, 1):
        for z in zs3:
            drill([back], 'Y', sx * 219, z, D_CLR, DT - 7, DT + 1)
        for z in (HB + 5, ZC - 5):
            drill([back], 'Y', sx * 110, z, D_CLR, DT - 7, DT + 1)

    # ---------- split left / right, register ----------
    foot_r = unary_union([sbox(0, -3000, 3000, 3000), sbox(-22, 130, 0, 200)])
    bl, br = split_lr(base, 'base_L', 'base_R', foot_r)
    reg(bl, 'base_L', '1 основание', 'ext', (-25, 0, 0))
    reg(br, 'base_R', '1 основание', 'ext', (25, 0, 0))
    a, b = split_lr(rbase, 'rear_base_L', 'rear_base_R')
    reg(a, 'rear_base_L', '6 задний модуль', 'ext', (-25, 190, 0))
    reg(b, 'rear_base_R', '6 задний модуль', 'ext', (25, 190, 0))
    a, b = split_lr(roof, 'roof_L', 'roof_R')
    reg(a, 'roof_L', '3 корпус', 'ext', (-25, 0, 190))
    reg(b, 'roof_R', '3 корпус', 'ext', (25, 0, 190))
    a, b = split_lr(rroof, 'rear_roof_L', 'rear_roof_R')
    reg(a, 'rear_roof_L', '6 задний модуль', 'ext', (-25, 190, 190))
    reg(b, 'rear_roof_R', '6 задний модуль', 'ext', (25, 190, 190))
    reg(mirror(side, 'side_L'), 'side_L', '3 корпус', 'ext', (-190, 0, 0))
    reg(side, 'side_R', '3 корпус', 'ext', (190, 0, 0))
    reg(mirror(rside, 'rear_side_L'), 'rear_side_L', '6 задний модуль', 'ext', (-190, 190, 0))
    reg(rside, 'rear_side_R', '6 задний модуль', 'ext', (190, 190, 0))
    a, b = split_lr(ceil, 'ceiling_L', 'ceiling_R')
    reg(a, 'ceiling_L', '4 вкладыши', 'liner', (-12, 0, 95))
    reg(b, 'ceiling_R', '4 вкладыши', 'liner', (12, 0, 95))
    a, b = split_lr(floor, 'floor_L', 'floor_R')
    reg(a, 'floor_L', '4 вкладыши', 'liner', (-12, 0, 60))
    reg(b, 'floor_R', '4 вкладыши', 'liner', (12, 0, 60))
    reg(mirror(sliner, 'side_liner_L'), 'side_liner_L', '4 вкладыши', 'liner', (-95, 0, 0))
    reg(sliner, 'side_liner_R', '4 вкладыши', 'liner', (95, 0, 0))
    a, b = split_lr(gfront, 'grille_front_L', 'grille_front_R')
    reg(a, 'grille_front_L', '5 решётка и фильтр', 'liner', (-12, 45, 0))
    reg(b, 'grille_front_R', '5 решётка и фильтр', 'liner', (12, 45, 0))
    a, b = split_lr(grear, 'grille_rear_L', 'grille_rear_R')
    reg(a, 'grille_rear_L', '5 решётка и фильтр', 'dark', (-12, 85, 0))
    reg(b, 'grille_rear_R', '5 решётка и фильтр', 'dark', (12, 85, 0))
    a, b = split_lr(fsup, 'filter_support_L', 'filter_support_R')
    reg(a, 'filter_support_L', '5 решётка и фильтр', 'dark', (-12, 150, 0))
    reg(b, 'filter_support_R', '5 решётка и фильтр', 'dark', (12, 150, 0))
    a, b = split_lr(back, 'back_panel_L', 'back_panel_R')
    reg(a, 'back_panel_L', '6 задний модуль', 'ext', (-12, 330, 0))
    reg(b, 'back_panel_R', '6 задний модуль', 'ext', (12, 330, 0))

    # ---------- reference bodies (bought parts) ----------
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
    for i, cx in enumerate((-212.0, -186.0)):
        reg(box('sw', cx - 9.5, cx + 9.5, -2.5, 2.4, 26 - 6.4, 26 + 6.4), f'ref_switch_{i + 1}', '7 покупное', 'gloss', (0, -40, 0), printed=False)
    for i, y in enumerate(led_ys):
        reg(box('led', -212, 212, y - LED_W / 2, y + LED_W / 2, ZC - CEIL + LED_CH_D - 2.0, ZC - CEIL + LED_CH_D),
            f'ref_led_strip_{i + 1}', '7 покупное', 'led', (0, 0, 70), printed=False)

    # ---------- mechanics ----------
    ph_p = 0.0
    ph_i = mate_phase(ph_p, Z_P, cP, Z_I, cI)
    ph_t = mate_phase(ph_i, Z_I, cI, Z_T, cT)

    tg = extrude_poly('table_gear', affinity.translate(spur_poly(Z_T, phase=ph_t), TX, TY), GZ0, GZ0 + FACE, 'Z')
    union(tg, cyl('p', 'Z', TX, TY, 15.0, GZ0 + FACE - 0.01, 55.0, 48))
    wins = unary_union([Point(TX + 50 * cos(2 * pi * k / 6), TY + 50 * sin(2 * pi * k / 6)).buffer(19, 8) for k in range(6)])
    cut(tg, extrude_poly('c', wins, 0, 30, 'Z'))
    drill([tg], 'Z', TX, TY, 10.4, GZ0 - 1, 53.0)
    for k in range(3):
        drill([tg], 'Z', TX + 10 * cos(2 * pi * k / 3 + 0.5), TY + 10 * sin(2 * pi * k / 3 + 0.5), D_INS, 55.0 - L_INS, 55.5)
    reg(tg, 'table_gear', '2 механика', 'gear', (0, 0, 28))

    ig = extrude_poly('idler_gear', affinity.translate(spur_poly(Z_I, phase=ph_i), cI[0], cI[1]), GZ0, GZ0 + FACE, 'Z')
    wins = unary_union([Point(cI[0] + 38 * cos(2 * pi * k / 5), cI[1] + 38 * sin(2 * pi * k / 5)).buffer(15, 8) for k in range(5)])
    cut(ig, extrude_poly('c', wins, 0, 30, 'Z'))
    drill([ig], 'Z', cI[0], cI[1], 8.4, 0, 30)
    reg(ig, 'idler_gear', '2 механика', 'gear', (0, 0, 28))

    apex = (XK, YV, ZS)
    pin = extrude_poly('pinion_bevel', affinity.translate(spur_poly(Z_P, phase=ph_p), XK, YV), GZ0, GZ0 + FACE, 'Z')
    bev_b = bevel_gear('bev_b', Z_BEV, apex, (0, 0, -1), (1, 0, 0), (0, 1, 0), phase=pi / Z_BEV)
    union(pin, bev_b)
    union(pin, cyl('p', 'Z', XK, YV, 7.0, GZ0 + FACE - 0.01, ZS - 19.0, 32))
    drill([pin], 'Z', XK, YV, 8.4, 0, 30)
    reg(pin, 'pinion_bevel', '2 механика', 'gear', (0, 0, 28))

    sh = bevel_gear('knob_shaft', Z_BEV, apex, (0, -1, 0), (1, 0, 0), (0, 0, 1), phase=0.0)
    union(sh, cyl('p', 'Y', XK, ZS, 4.0, -8.8, YV - 18.0, 32))
    reg(sh, 'knob_shaft', '2 механика', 'gear', (0, -35, 0))

    ring = Point(XK, ZS).buffer(7.0, 12).difference(Point(XK, ZS).buffer(4.15, 12)).difference(sbox(XK - 3.3, ZS, XK + 3.3, ZS + 9))
    reg(extrude_poly('shaft_spacer', ring, 24.2, YV - 20.2, 'Y'), 'shaft_spacer', '2 механика', 'metal', (0, -18, 45))

    knob = cyl('knob', 'Y', XK, ZS, 13.0, -14.0, -0.6, 48)
    drill([knob], 'Y', XK, ZS, 8.2, -9.0, 0)
    cut(knob, box('c', XK - 1.1, XK + 1.1, -15, -12.6, ZS + 3.5, ZS + 14))   # pointer groove
    reg(knob, 'knob', '2 механика', 'metal', (0, -75, 0))

    disc = cyl('turntable_disc', 'Z', TX, TY, 105.0, 55.0, 60.5, 96)
    for k in range(3):
        drill([disc], 'Z', TX + 10 * cos(2 * pi * k / 3 + 0.5), TY + 10 * sin(2 * pi * k / 3 + 0.5), D_CLR, 54, 61)
    marks = []
    for k in range(12):
        r0 = 82.0 if k == 0 else 92.0
        m_ = sbox(TX + r0, TY - 0.7, TX + 101.0, TY + 0.7)
        marks.append(affinity.rotate(m_, 30.0 * k, origin=(TX, TY)))
    cut(disc, extrude_poly('c', unary_union(marks), 59.9, 62, 'Z'))
    reg(disc, 'turntable_disc', '2 механика', 'liner2', (0, 0, 115))

    build_accessories()

    for o in (env, fr):
        bpy.data.objects.remove(o, do_unlink=True)
    REPORT['led'] = dict(strip_width=LED_W, channel_width=LED_CH_W, channel_depth=LED_CH_D, channels=len(led_ys), length_each=428)
    REPORT['fasteners'] = dict(clearance=D_CLR, insert_hole=D_INS, insert_depth=L_INS)
    return PARTS



# ================= wall accessories (canonical: left wall, outside is x < -XO) =================
XP0, XP1 = -XO - 4.0, -XO - 0.3     # back plate of an accessory


def _tooth(sh, y, z):
    union(sh, extrude_poly('p', stadium_v(y, z - 7.3, z + 1.7, 4.6), -XO - 0.4, -243.0, 'X'))     # stem through the slot
    union(sh, extrude_poly('p', stadium_v(y, z - 12.3, z + 1.7, 4.6), -244.6, -241.6, 'X'))       # lip that drops behind the skin


def _peg(sh, y, zc):
    union(sh, extrude_poly('p', stadium_v(y, zc - 7.3, zc + 2.3, 4.6), -XO - 0.4, -244.0, 'X'))   # steady peg


def _rib(sh, y0, y1, z, reach=46.0, drop=18.0):
    union(sh, extrude_poly('p', Polygon([(XP0 + 0.1, z), (XP0 - reach, z), (XP0 + 0.1, z - drop)]), y0, y1, 'Y'))


def acc_hook1(y, z):
    sh = box('acc', XP0, XP1, y - 9, y + 9, z - 50, z + 10)
    prof = Polygon([(XP0 + 0.1, z - 34), (XP0 - 36, z - 34), (XP0 - 36, z - 14), (XP0 - 30, z - 14), (XP0 - 30, z - 28), (XP0 + 0.1, z - 28)])
    union(sh, extrude_poly('p', prof, y - 6, y + 6, 'Y'))
    _tooth(sh, y, z)
    _peg(sh, y, z - 40)
    return sh, 1


def acc_airbrush2(y, z):
    sh = box('acc', XP0, XP1, y - 8, y + 48, z - 32, z + 10)
    union(sh, box('p', XP0 - 52, XP0 + 0.1, y + 8, y + 32, z - 12, z - 4))
    cut(sh, box('c', XP0 - 53, XP0 - 22, y + 14, y + 26, z - 13, z - 3))
    cut(sh, cyl('c', 'Z', XP0 - 22, y + 20, 6.0, z - 13, z - 3, 24))
    _rib(sh, y + 8, y + 11, z - 12, reach=20.0, drop=16.0)
    _rib(sh, y + 29, y + 32, z - 12, reach=20.0, drop=16.0)
    for ty in (y, y + 40):
        _tooth(sh, ty, z)
    _peg(sh, y + 20, z - 20)
    return sh, 2


def acc_tools3(y, z):
    sh = box('acc', XP0, XP1, y - 8, y + 88, z - 32, z + 10)
    union(sh, box('p', XP0 - 32, XP0 + 0.1, y - 8, y + 88, z - 12, z - 5))
    holes = unary_union([Point(XP0 - 16, y + 16 * i).buffer(5.5, 6) for i in range(6)])
    cut(sh, extrude_poly('c', holes, z - 14, z - 3, 'Z'))
    for ty in (y, y + 40, y + 80):
        _tooth(sh, ty, z)
    for py in (y + 20, y + 60):
        _peg(sh, py, z - 20)
    return sh, 3


def acc_bottles4(y, z):
    sh = box('acc', XP0, XP1, y - 8, y + 128, z - 52, z + 10)
    union(sh, box('p', XP0 - 46, XP0 + 0.1, y - 8, y + 128, z - 10, z - 5))
    holes = unary_union([Point(XP0 - 23, y + 9 + 34 * i).buffer(13.5, 10) for i in range(4)])
    cut(sh, extrude_poly('c', holes, z - 12, z - 3, 'Z'))
    union(sh, box('p', XP0 - 46, XP0 + 0.1, y - 8, y + 128, z - 50, z - 46))
    for (a, b) in ((y - 8, y - 5), (y + 125, y + 128)):
        union(sh, box('p', XP0 - 46, XP0 + 0.1, a, b, z - 50, z - 5))
    for ty in (y, y + 40, y + 80, y + 120):
        _tooth(sh, ty, z)
    for py in (y + 20, y + 100):
        _peg(sh, py, z - 20)
    return sh, 4


def acc_shelf5(y, z):
    sh = box('acc', XP0, XP1, y - 8, y + 168, z - 32, z + 10)
    union(sh, box('p', XP0 - 62, XP0 + 0.1, y - 8, y + 168, z - 12, z - 8))
    union(sh, box('p', XP0 - 62, XP0 - 59, y - 8, y + 168, z - 8.1, z + 2))
    for (a, b) in ((y - 8, y - 5), (y + 165, y + 168)):
        union(sh, box('p', XP0 - 62, XP0 + 0.1, a, b, z - 8.1, z + 2))
    for ry in (y + 38, y + 118):
        _rib(sh, ry, ry + 4, z - 12)
    for k in range(5):
        _tooth(sh, y + 40 * k, z)
    for py in (y + 20, y + 140):
        _peg(sh, py, z - 20)
    return sh, 5


ACC_LAYOUT = [  # name, builder, wall, first tooth y, tooth row z
    ('acc_L_shelf5', acc_shelf5, 'L', 75.0, 300.0),
    ('acc_L_bottles4', acc_bottles4, 'L', 75.0, 220.0),
    ('acc_L_tools3', acc_tools3, 'L', 115.0, 140.0),
    ('acc_L_hook1_a', acc_hook1, 'L', 35.0, 220.0),
    ('acc_L_hook1_b', acc_hook1, 'L', 275.0, 220.0),
    ('acc_L_hook1_c', acc_hook1, 'L', 275.0, 140.0),
    ('acc_R_airbrush2_a', acc_airbrush2, 'R', 75.0, 300.0),
    ('acc_R_airbrush2_b', acc_airbrush2, 'R', 155.0, 300.0),
    ('acc_R_hook1', acc_hook1, 'R', 275.0, 300.0),
    ('acc_R_shelf5', acc_shelf5, 'R', 75.0, 140.0),
]


def build_accessories():
    pts = {}
    for name, fn, wall, y, z in ACC_LAYOUT:
        sh, n = fn(y, z)
        if wall == 'R':
            m_ = mirror(sh, name)
            bpy.data.objects.remove(sh, do_unlink=True)
            sh = m_
        reg(sh, name, '8 аксессуары', 'acc', ((-120, 0, 0) if wall == 'L' else (120, 0, 0)))
        pts[name] = n
    REPORT['accessories'] = pts



# ================= STL export (mm, assembly coordinates) =================
def export_stl(folder):
    import struct
    os.makedirs(folder, exist_ok=True)
    n_files = 0
    for name, p in PARTS.items():
        if not p['printed']:
            continue
        ob = p['obj']
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        mw = ob.matrix_world
        with open(os.path.join(folder, name + '.stl'), 'wb') as f:
            f.write(b'Nuit Noire Monolith booth - mm'.ljust(80, b' '))
            f.write(struct.pack('<I', len(bm.faces)))
            for face in bm.faces:
                vs = [(mw @ v.co) / S for v in face.verts]
                nrm = (vs[1] - vs[0]).cross(vs[2] - vs[0])
                if nrm.length > 0:
                    nrm.normalize()
                f.write(struct.pack('<12fH', *nrm, *vs[0], *vs[1], *vs[2], 0))
        bm.free()
        n_files += 1
    return n_files


# ================= assembly film =================
def fcurves_of(ob):
    act = ob.animation_data.action if ob.animation_data else None
    if not act:
        return []
    fcs = list(getattr(act, 'fcurves', []) or [])
    if not fcs:
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    fcs += list(cb.fcurves)
    return fcs


def film_plan():
    P = {}

    def sg(n):
        if n.endswith('_L') or '_L_' in n:
            return -1
        if n.endswith('_R') or '_R_' in n or n == 'acc_R_hook1':
            return 1
        return 0

    def add(prefix, f0, f1, vec):
        for n in PARTS:
            if n == prefix or n.startswith(prefix):
                k = sg(n)
                P[n] = (f0, f1, (vec[0] * k if vec[3] else vec[0], vec[1], vec[2]))

    #      name prefix        from  to   (dx, dy, dz, mirror dx by side)
    add('base_', 20, 44, (60, 0, 0, True))
    add('table_gear', 36, 60, (0, 0, 150, False))
    add('idler_gear', 41, 65, (0, 0, 130, False))
    add('pinion_bevel', 46, 70, (0, 0, 110, False))
    add('knob_shaft', 52, 74, (0, -150, 0, False))
    add('shaft_spacer', 56, 78, (0, -40, 90, False))
    add('knob', 60, 82, (0, -220, 0, False))
    add('ref_switch', 54, 76, (0, -120, 0, False))
    add('floor_', 66, 90, (40, 0, 220, True))
    add('turntable_disc', 76, 98, (0, 0, 300, False))
    add('side_L', 88, 114, (150, 0, 50, True))
    add('side_R', 88, 114, (150, 0, 50, True))
    add('side_liner_', 100, 124, (75, 0, 50, True))
    add('ref_led_strip', 114, 138, (0, 0, 270, False))
    add('ceiling_', 118, 142, (30, 0, 330, True))
    add('roof_', 132, 158, (40, 0, 470, True))
    add('rear_base_', 150, 176, (40, 230, 0, True))
    add('rear_side_', 154, 180, (150, 230, 0, True))
    add('rear_roof_', 158, 184, (40, 230, 150, True))
    add('filter_support_', 168, 190, (20, 170, 0, True))
    add('ref_filter_mat', 174, 196, (0, 130, 0, False))
    add('grille_rear_', 180, 202, (20, 92, 0, True))
    add('grille_front_', 186, 208, (20, 52, 0, True))
    add('ref_fan_120', 198, 218, (0, 300, 0, False))
    add('back_panel_', 208, 230, (20, 360, 0, True))
    for i, n in enumerate([n for n in PARTS if n.startswith('acc_')]):
        P[n] = (224 + 2 * i, 246 + 2 * i, (190 * sg(n), 0, 0))
    missing = [n for n in PARTS if n not in P]
    assert not missing, missing
    return P


FILM_END, SPIN_FROM = 300, 250


def film_setup():
    sc = bpy.context.scene
    try:
        bpy.context.preferences.edit.keyframe_new_interpolation_type = 'BEZIER'
    except Exception as e:
        print('interp pref:', e)
    plan = film_plan()
    for n, (f0, f1, vec) in plan.items():
        ob = PARTS[n]['obj']
        l0 = Vector(PARTS[n].get('loc0', (0, 0, 0)))
        if n == 'knob':
            ob.animation_data_clear()
        ob.location = l0 + Vector(vec) * S
        ob.keyframe_insert('location', frame=1)
        ob.keyframe_insert('location', frame=f0)
        ob.location = l0
        ob.keyframe_insert('location', frame=f1)
    knob = PARTS['knob']['obj']
    for fr_, ang in ((1, 0.0), (SPIN_FROM, 0.0), (FILM_END, 2 * pi * 2)):
        knob.rotation_euler[1] = ang
        knob.keyframe_insert('rotation_euler', index=1, frame=fr_)
    for fc in fcurves_of(knob):
        if fc.data_path == 'rotation_euler':
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    # camera on a target
    tgt = bpy.data.objects.new('film_target', None)
    sc.collection.objects.link(tgt)
    cam = sc.camera
    cam.data.lens = 50
    cam.rotation_euler = (0, 0, 0)
    con = cam.constraints.new('TRACK_TO')
    con.target = tgt
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'
    for fr_, cl, tl in ((1, (-2.0, -3.3, 2.0), (0.0, 0.33, 0.43)), (30, (-2.0, -3.3, 2.0), (0.0, 0.33, 0.43)),
                        (246, (-1.05, -2.0, 0.85), (0.0, 0.20, 0.20)), (FILM_END, (-0.80, -2.12, 0.82), (0.0, 0.20, 0.20))):
        cam.location = cl
        cam.keyframe_insert('location', frame=fr_)
        tgt.location = tl
        tgt.keyframe_insert('location', frame=fr_)
    d = bpy.data.objects['stage_desk']
    d.scale = (3, 3, 1)
    bpy.data.objects['stage_wall'].location.y = 1.4
    bpy.data.objects['stage_wall'].scale = (3, 1, 2)
    sc.frame_start, sc.frame_end = 1, FILM_END
    sc.render.fps = 24
    sc.frame_set(1)
    return plan


def film_verify(plan):
    """every part must be exploded at frame 1 and exactly home at the last frame"""
    sc = bpy.context.scene
    bad = []
    sc.frame_set(FILM_END)
    for n in plan:
        ob = PARTS[n]['obj']
        l0 = Vector(PARTS[n].get('loc0', (0, 0, 0)))
        if (ob.location - l0).length > 1e-6:
            bad.append((n, 'end'))
    sc.frame_set(1)
    for n, (f0, f1, vec) in plan.items():
        ob = PARTS[n]['obj']
        l0 = Vector(PARTS[n].get('loc0', (0, 0, 0)))
        if abs((ob.location - l0).length - Vector(vec).length * S) > 1e-6:
            bad.append((n, 'start'))
    return bad


# ================= rig =================
def set_origin(name, c):
    ob = PARTS[name]['obj']
    off = Vector((c[0] * S, c[1] * S, c[2] * S))
    for v in ob.data.vertices:
        v.co -= off
    ob.location = off
    PARTS[name]['loc0'] = tuple(off)


def add_driver(name, idx, expr, src):
    ob = PARTS[name]['obj']
    fc = ob.driver_add('rotation_euler', idx)
    d = fc.driver
    d.type = 'SCRIPTED'
    v = d.variables.new()
    v.name = 'a'
    v.type = 'SINGLE_PROP'
    v.targets[0].id = src
    v.targets[0].data_path = 'rotation_euler[1]'
    d.expression = expr


RATIOS = dict(pinion_bevel=-1.0, idler_gear=Z_P / Z_I, table_gear=-Z_P / Z_T, turntable_disc=-Z_P / Z_T)


def rig(frames=240, knob_turns=5):
    cI = GEO['cI']
    for n in ('knob', 'knob_shaft', 'shaft_spacer'):
        set_origin(n, (XK, 0, ZS))
    set_origin('pinion_bevel', (XK, YV, 0))
    set_origin('idler_gear', (cI[0], cI[1], 0))
    set_origin('table_gear', (TX, TY, 0))
    set_origin('turntable_disc', (TX, TY, 0))
    knob = PARTS['knob']['obj']
    for n in ('knob_shaft', 'shaft_spacer'):
        add_driver(n, 1, 'a', knob)
    add_driver('pinion_bevel', 2, '-a', knob)
    add_driver('idler_gear', 2, 'a*%d/%d' % (Z_P, Z_I), knob)
    add_driver('table_gear', 2, '-a*%d/%d' % (Z_P, Z_T), knob)
    add_driver('turntable_disc', 2, '-a*%d/%d' % (Z_P, Z_T), knob)
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 1, frames
    try:
        bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
    except Exception as e:
        print('interp pref:', e)
    knob.rotation_euler[1] = 0.0
    knob.keyframe_insert('rotation_euler', index=1, frame=1)
    knob.rotation_euler[1] = 2 * pi * knob_turns
    knob.keyframe_insert('rotation_euler', index=1, frame=frames + 1)
    act = knob.animation_data.action
    fcs = list(getattr(act, 'fcurves', []) or [])
    if not fcs:
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    fcs += list(cb.fcurves)
    for fc in fcs:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
        fc.extrapolation = 'LINEAR'
    REPORT['anim_fcurves'] = len(fcs)
    sc.frame_set(1)


def check_motion(mans):
    """rotate the gear train through two pinion tooth pitches and look for collisions"""
    import numpy as np
    cI = GEO['cI']

    def rot(man, c, axis, deg):
        r = [0, 0, 0]
        r['XYZ'.index(axis)] = deg
        return man.translate([-c[0], -c[1], -c[2]]).rotate(r).translate(list(c))

    worst = {}
    for th in np.arange(0.0, 45.01, 2.5):
        a = rot(mans['knob_shaft'], (XK, 0, ZS), 'Y', th)
        b = rot(mans['pinion_bevel'], (XK, YV, 0), 'Z', RATIOS['pinion_bevel'] * th)
        i = rot(mans['idler_gear'], (cI[0], cI[1], 0), 'Z', RATIOS['idler_gear'] * th)
        t = rot(mans['table_gear'], (TX, TY, 0), 'Z', RATIOS['table_gear'] * th)
        for key, (p, q) in dict(bevel=(a, b), pinion_idler=(b, i), idler_table=(i, t)).items():
            worst[key] = max(worst.get(key, 0.0), (p ^ q).volume())
        for key, (p, q) in dict(pinion_base=(b, mans['base_R']), idler_base=(i, mans['base_R']), shaft_base=(a, mans['base_R'])).items():
            worst[key] = max(worst.get(key, 0.0), (p ^ q).volume())
    # wrong-direction self test: pinion turning the same way as the shaft must collide
    a = rot(mans['knob_shaft'], (XK, 0, ZS), 'Y', 10.0)
    b = rot(mans['pinion_bevel'], (XK, YV, 0), 'Z', +10.0)
    return {k: round(v, 2) for k, v in worst.items()}, round((a ^ b).volume(), 1)


def check_accessories(mans):
    out = {}
    for name, fn, wall, y, z in ACC_LAYOUT:
        sh, wl = mans[name], mans['side_' + wall]
        sx = -1 if wall == 'L' else 1
        seated = (sh ^ wl).volume()
        pulled = (sh.translate([sx * 3, 0, 0]) ^ wl).volume()                     # pull straight out: must be blocked
        path = max((sh.translate([sx * dx, 0, 5.0]) ^ wl).volume() for dx in (0, 2, 4, 6, 8, 10, 12))   # lift 5 mm, then out
        out[name] = dict(seated=round(seated, 2), pull_blocked=round(pulled, 1), insert_path=round(path, 2))
    return out


# ================= checks =================
def world_bbox(ob):
    xs = [(ob.matrix_world @ v.co) for v in ob.data.vertices]
    mn = [min(p[i] for p in xs) / S for i in range(3)]
    mx = [max(p[i] for p in xs) / S for i in range(3)]
    return mn, mx


def to_manifold(ob):
    import manifold3d as m3
    import numpy as np
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    v = np.array([[c / S for c in vert.co] for vert in bm.verts], dtype=np.float32)
    t = np.array([[vv.index for vv in f.verts] for f in bm.faces], dtype=np.uint32)
    bm.free()
    man = m3.Manifold(m3.Mesh(vert_properties=v, tri_verts=t))
    return man


def run_checks():
    import manifold3d as m3
    res = {}
    # G1 overall size
    mn = [1e9] * 3
    mx = [-1e9] * 3
    for n, p in PARTS.items():
        if n in ('knob', 'knob_shaft') or n.startswith('acc_'):
            continue
        a, b = world_bbox(p['obj'])
        mn = [min(mn[i], a[i]) for i in range(3)]
        mx = [max(mx[i], b[i]) for i in range(3)]
    res['overall_mm'] = [round(mx[i] - mn[i], 1) for i in range(3)]
    res['chamber_mm'] = [2 * XI, DB - 2, ZC - CEIL - HB]
    # G2 bed fit
    bed = sorted(BED, reverse=True)
    fit = {}
    for n, p in PARTS.items():
        if not p['printed']:
            continue
        a, b = world_bbox(p['obj'])
        dims = sorted([b[i] - a[i] for i in range(3)], reverse=True)
        fit[n] = dict(dims=[round(d, 1) for d in dims], ok=all(dims[i] <= bed[i] - 5 for i in range(3)))
    res['bed_fit'] = fit
    res['bed_fail'] = [n for n, f in fit.items() if not f['ok']]
    # G3 interference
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
    a = m3.Manifold.cube([10, 10, 10])
    b = m3.Manifold.cube([10, 10, 10]).translate([5, 0, 0])
    res['selftest_overlap_mm3'] = round((a ^ b).volume(), 2)
    names = sorted(mans)
    boxes = {n: world_bbox(PARTS[n]['obj']) for n in names}
    hits, pairs = [], 0
    for i, n1 in enumerate(names):
        for n2 in names[i + 1:]:
            (a0, a1), (b0, b1) = boxes[n1], boxes[n2]
            if any(a1[k] < b0[k] or b1[k] < a0[k] for k in range(3)):
                continue
            pairs += 1
            vol = (mans[n1] ^ mans[n2]).volume()
            if vol > 1.0:
                hits.append((n1, n2, round(vol, 1)))
    res['pairs_checked'] = pairs
    res['interference'] = hits
    res['volume_cm3'] = {n: round(mans[n].volume() / 1000, 1) for n in names}
    # G6 LED channel measured on the mesh
    c = PARTS['ceiling_R']['obj']
    zt = ZC - CEIL + LED_CH_D
    ys = sorted({round((c.matrix_world @ v.co).y / S, 2) for v in c.data.vertices if abs((c.matrix_world @ v.co).z / S - zt) < 0.01})
    res['led_channel_edges_y'] = ys
    path = [(-209, 165, 357), (-209, 165, 370), (-209, 305, 370), (-235, 305, 368), (-235, 305, 34), (-180, 305, 34),
            (-180, 30, 34), (-186, 12, 26)]
    probe = None
    for a, b in zip(path[:-1], path[1:]):
        lo = [min(a[i], b[i]) - 2 for i in range(3)]
        hi = [max(a[i], b[i]) + 2 for i in range(3)]
        seg = m3.Manifold.cube([hi[i] - lo[i] for i in range(3)]).translate(lo)
        probe = seg if probe is None else probe + seg
    res['wire_path_hits'] = [(n, round((mans[n] ^ probe).volume(), 1)) for n in names if (mans[n] ^ probe).volume() > 0.5]
    res['wire_path_len_mm'] = round(sum(math.dist(a, b) for a, b in zip(path[:-1], path[1:])))
    blocked = m3.Manifold.cube([4, 4, 40]).translate([-152, 163, 340])
    res['wire_probe_selftest_mm3'] = round(sum((mans[n] ^ blocked).volume() for n in names), 1)
    res['motion_worst_mm3'], res['motion_wrong_dir_selftest_mm3'] = check_motion(mans)
    res['accessories'] = check_accessories(mans)
    res['printed_parts'] = sum(1 for p in PARTS.values() if p['printed'])
    return res


# ================= stage & render =================
def finish_shading():
    for n, p in PARTS.items():
        ob = p['obj']
        if p['material'] == 'ext' or n in ('knob',):
            shade(ob, bevel=0.7, seg=1)
        else:
            shade(ob)
    nb.M['gear'] = M['gear']


def set_explode(k):
    for n, p in PARTS.items():
        e = p['explode']
        l0 = p.get('loc0', (0, 0, 0))
        p['obj'].location = (l0[0] + e[0] * k * S, l0[1] + e[1] * k * S, l0[2] + e[2] * k * S)


def show_only(names=None):
    for n, p in PARTS.items():
        p['obj'].hide_render = bool(names) and n not in names
        p['obj'].hide_viewport = p['obj'].hide_render


def set_cam(loc, target, lens=55):
    cam = bpy.context.scene.camera
    cam.location = loc
    cam.data.lens = lens
    nb.look_at(cam, target)


def set_lights(rear=False):
    pos = dict(light_key=(-1.4, -1.2, 1.6), light_rim=(1.3, 1.2, 1.2), light_top=(0.0, 0.2, 1.9), light_fill=(1.0, -1.4, 0.6))
    if rear:
        pos = dict(light_key=(1.4, 1.7, 1.6), light_rim=(-1.3, -0.8, 1.2), light_top=(0.0, 0.2, 1.9), light_fill=(-1.0, 1.9, 0.6))
    for n, loc in pos.items():
        o = bpy.data.objects[n]
        o.location = loc
        nb.look_at(o, (0, 0.22, 0.2))
    bpy.data.objects['stage_wall'].location.y = -3.9 if rear else 0.6


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    out = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else 'check'
    rx, ry, spp = (int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 else (800, 600, 20)
    os.makedirs(out, exist_ok=True)
    sc = nb.setup_scene((rx, ry), spp)
    nb.make_materials()
    M['gear'] = nb.mat('NN_gear', (0.55, 0.30, 0.08), rough=0.45)
    M['acc'] = nb.mat('NN_accessory', (0.075, 0.078, 0.085), rough=0.42)
    build()
    REPORT['checks'] = run_checks()
    json.dump(REPORT, open(os.path.join(out, 'report.json'), 'w'), ensure_ascii=False, indent=1, default=str)
    c = REPORT['checks']
    print('OVERALL', c['overall_mm'], 'CHAMBER', c['chamber_mm'], 'PRINTED', c['printed_parts'])
    print('BED_FAIL', c['bed_fail'])
    print('NOT_MANIFOLD', c['not_manifold'])
    print('SELFTEST', c['selftest_overlap_mm3'], 'PAIRS', c['pairs_checked'])
    print('INTERFERENCE', c['interference'])
    print('GEARS', REPORT['gears'])
    print('GRILLE', REPORT['grille'])
    print('EXHAUST', REPORT['exhaust'])
    print('PEG', REPORT['pegboard'])
    print('HOLES', REPORT.get('holes'))
    print('LED_Y', c['led_channel_edges_y'])
    print('MOTION', c['motion_worst_mm3'], 'wrong-dir', c['motion_wrong_dir_selftest_mm3'])
    print('ACC', c['accessories'])
    print('WIRE', c['wire_path_hits'], c['wire_path_len_mm'], 'selftest', c['wire_probe_selftest_mm3'])
    if mode == 'check':
        sys.exit(0)
    if 'stl' in mode.split(','):
        print('STL_FILES', export_stl(os.path.join(out, 'stl')))
    finish_shading()
    rig()
    # collections by group for the .blend
    for n, p in PARTS.items():
        col = bpy.data.collections.get(p['group'])
        if not col:
            col = bpy.data.collections.new(p['group'])
            sc.collection.children.link(col)
        for cc in list(p['obj'].users_collection):
            cc.objects.unlink(p['obj'])
        col.objects.link(p['obj'])
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'NN_monolith_v2_1.blend'))   # clean: model only
    views = mode.split(',')
    nb.stage()
    if 'front' in views:
        set_explode(0); show_only(); set_lights(False)
        set_cam((-0.70, -1.45, 0.72), (0.0, 0.20, 0.185), 55)
        render(os.path.join(out, 'v2_front.png'))
    if 'rear' in views:
        set_explode(0); show_only(); set_lights(True)
        set_cam((0.80, 1.95, 0.74), (0.0, 0.24, 0.185), 55)
        render(os.path.join(out, 'v2_rear.png'))
    if 'explode' in views:
        set_explode(1.0); show_only(); set_lights(False)
        set_cam((-1.95, -2.35, 1.95), (0.0, 0.36, 0.25), 82)
        render(os.path.join(out, 'v2_exploded.png'))
    if 'mech' in views:
        set_explode(0)
        show_only(['base_L', 'base_R', 'table_gear', 'idler_gear', 'pinion_bevel', 'knob_shaft', 'knob',
                   'ref_switch_1', 'ref_switch_2'])
        set_lights(False)
        set_cam((0.56, -0.50, 0.66), (0.08, 0.13, 0.01), 50)
        render(os.path.join(out, 'v2_mechanics.png'))

    if 'section' in views:
        set_explode(0); show_only(); set_lights(False)
        ycut = 75.0
        M['cutface'] = nb.mat('NN_section', (0.30, 0.31, 0.33), rough=0.7)
        for n in ('side_L', 'side_liner_L', 'accessory_shelf_demo', 'roof_L', 'ceiling_L', 'base_L', 'floor_L'):
            src = PARTS[n]['obj']
            cp = copy_obj(src, n + '_cut')
            for md in list(cp.modifiers):
                cp.modifiers.remove(md)
            inter(cp, box('half', -600, 600, ycut, 900, -50, 900), keep=False)
            if n in ('side_L', 'base_L', 'roof_L'):
                cp.data.materials.clear(); cp.data.materials.append(M['cutface'])
            shade(cp)
            src.hide_render = True
        area('light_sec', (-0.30, -0.9, 0.35), 0.8, 40, target=(-0.262, 0.075, 0.212))
        cam = bpy.context.scene.camera
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = 0.13
        cam.location = (-0.262, -1.0, 0.212)
        nb.look_at(cam, (-0.262, 0.075, 0.212))
        render(os.path.join(out, 'v2_1_section_hook.png'))
    if 'anim' in views:
        n_frames = int(os.environ.get('NN_FRAMES', '60'))
        set_explode(0)
        show_only(['base_L', 'base_R', 'table_gear', 'idler_gear', 'pinion_bevel', 'knob_shaft', 'knob', 'shaft_spacer',
                   'ref_switch_1', 'ref_switch_2'])
        set_lights(False)
        show_only(['base_L', 'base_R', 'table_gear', 'idler_gear', 'pinion_bevel', 'knob_shaft', 'knob', 'shaft_spacer',
                   'ref_switch_1', 'ref_switch_2', 'turntable_disc'])
        PARTS['turntable_disc']['obj'].location.z += 0.075
        set_cam((0.60, -0.58, 0.74), (0.07, 0.13, 0.04), 50)
        os.makedirs(os.path.join(out, 'frames'), exist_ok=True)
        for f in range(1, n_frames + 1):
            sc.frame_set(f)
            render(os.path.join(out, 'frames', 'f_%03d.png' % f))

    if 'still' in views:
        set_explode(0); show_only(); set_lights(False)
        set_cam((-0.92, -1.62, 0.82), (0.0, 0.20, 0.185), 55)
        render(os.path.join(out, 'v2_2_front_left.png'))
        set_cam((0.92, -1.62, 0.82), (0.0, 0.20, 0.185), 55)
        bpy.data.objects['light_key'].location = (1.4, -1.2, 1.6)
        nb.look_at(bpy.data.objects['light_key'], (0, 0.22, 0.2))
        render(os.path.join(out, 'v2_2_front_right.png'))
    if 'film' in views:
        set_explode(0); show_only(); set_lights(False)
        plan = film_setup()
        print('FILM_BAD', film_verify(plan), 'PARTS', len(plan), 'FRAMES', FILM_END)
        # final-quality settings stored in the file (to be rendered on the Mac), then low-res preview here
        sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
        sc.cycles.samples = 64
        try:
            sc.cycles.device = 'GPU'
        except Exception as e:
            print('gpu:', e)
        try:
            if hasattr(sc.render.image_settings, 'media_type'):
                sc.render.image_settings.media_type = 'VIDEO'
            sc.render.image_settings.file_format = 'FFMPEG'
            sc.render.ffmpeg.format = 'MPEG4'
            sc.render.ffmpeg.codec = 'H264'
            sc.render.ffmpeg.constant_rate_factor = 'HIGH'
            sc.render.filepath = '//NN_monolith_assembly'
            print('VIDEO_SETTINGS ok')
        except Exception as e:
            print('VIDEO_SETTINGS failed:', e)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'NN_monolith_film.blend'))
        if os.environ.get('NN_FILM_PREVIEW', '1') == '1':
            try:
                if hasattr(sc.render.image_settings, 'media_type'):
                    sc.render.image_settings.media_type = 'IMAGE'
                sc.render.image_settings.file_format = 'PNG'
            except Exception as e:
                print('png:', e)
            sc.cycles.device = 'CPU'
            sc.render.resolution_x, sc.render.resolution_y = rx, ry
            sc.cycles.samples = spp
            step = int(os.environ.get('NN_FILM_STEP', '3'))
            os.makedirs(os.path.join(out, 'film'), exist_ok=True)
            k = 0
            for f in range(1, FILM_END + 1, step):
                sc.frame_set(f)
                k += 1
                render(os.path.join(out, 'film', 'f_%04d.png' % k))
                print('FILM_FRAME', k, f, flush=True)
