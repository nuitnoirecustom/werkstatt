import bpy  # must be first
import bmesh, math, sys, os
from mathutils import Vector
import shapely
from shapely.geometry import Polygon, Point, LineString, box as sbox
from shapely.ops import unary_union
from shapely import affinity

S = 0.001  # mm -> m

# ---------------- parameters (mm) ----------------
W, D, H = 440.0, 300.0, 300.0     # working chamber: width, depth, height
HB = 48.0                         # base height (turntable drive, switches)
DP = 75.0                         # rear plenum depth (filter + fan)
LF = 18.0                         # front lip
Y0, Y1 = -LF, D + DP

M = {}
LED_K = float(os.environ.get('NN_LED', '1.0'))
LIGHT_K = float(os.environ.get('NN_LIGHT', '1.0'))


# ---------------- scene ----------------
def setup_scene(res=(1200, 900), samples=96):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 8
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    try:
        sc.view_settings.view_transform = 'AgX'
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception as e:
        print('view settings:', e)
    w = bpy.data.worlds.new('World')
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    bg = w.node_tree.nodes.get('Background')
    if bg:
        bg.inputs[0].default_value = (0.018, 0.018, 0.02, 1)
        bg.inputs[1].default_value = 1.0
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.length_unit = 'MILLIMETERS'
    return sc


def mat(name, color, rough=0.5, metal=0.0, emit=None, strength=0.0, trans=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = strength
    if trans:
        b.inputs['Transmission Weight'].default_value = trans
    if coat:
        b.inputs['Coat Weight'].default_value = coat
    return m


def make_materials():
    M['ext'] = mat('NN_exterior_black', (0.022, 0.022, 0.025), rough=0.36, coat=0.25)
    M['liner'] = mat('NN_liner_light', (0.74, 0.74, 0.72), rough=0.62)
    M['liner2'] = mat('NN_turntable', (0.62, 0.62, 0.61), rough=0.5)
    M['dark'] = mat('NN_dark', (0.03, 0.03, 0.03), rough=0.7)
    M['filter'] = mat('NN_filter_mat', (0.30, 0.36, 0.43), rough=1.0)
    M['metal'] = mat('NN_metal', (0.72, 0.72, 0.74), rough=0.28, metal=1.0)
    M['gloss'] = mat('NN_switch', (0.01, 0.01, 0.01), rough=0.15)
    M['glass'] = mat('NN_glass_smoke', (0.42, 0.50, 0.55), rough=0.03, trans=1.0)
    M['led'] = mat('NN_led', (1, 1, 1), emit=(1.0, 0.96, 0.9), strength=LED_K * 14.0)
    M['led_soft'] = mat('NN_led_panel', (1, 1, 1), emit=(1.0, 0.96, 0.9), strength=LED_K * 2.2)
    M['green'] = mat('NN_led_green', (0, 1, 0.2), emit=(0.1, 1.0, 0.3), strength=4.0)
    M['desk'] = mat('NN_desk', (0.10, 0.10, 0.105), rough=0.38)
    M['wall'] = mat('NN_wall', (0.16, 0.16, 0.17), rough=0.9)


# ---------------- mesh helpers ----------------
def obj_from_bm(name, bm, m=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if m:
        me.materials.append(m)
    return ob


def ring_coords(r):
    c = list(r.coords)
    if c[0] == c[-1]:
        c = c[:-1]
    return c


def extrude_poly(name, poly, a0, a1, axis='Y', m=None):
    """Extrude a shapely polygon (holes allowed) between a0..a1 along axis.
    axis X: profile (y,z); axis Y: profile (x,z); axis Z: profile (x,y)."""
    polys = list(poly.geoms) if poly.geom_type == 'MultiPolygon' else [poly]
    bm = bmesh.new()

    def P(a, u, v):
        if axis == 'X':
            return (a * S, u * S, v * S)
        if axis == 'Y':
            return (u * S, a * S, v * S)
        return (u * S, v * S, a * S)

    vmap = {}

    def V(a, u, v):
        k = (round(a, 4), round(u, 4), round(v, 4))
        if k not in vmap:
            vmap[k] = bm.verts.new(P(a, u, v))
        return vmap[k]

    for pg in polys:
        if pg.is_empty or pg.area < 1e-6:
            continue
        tris = shapely.constrained_delaunay_triangles(pg)
        for t in tris.geoms:
            c = ring_coords(t.exterior)
            for a in (a0, a1):
                try:
                    bm.faces.new([V(a, u, v) for u, v in c])
                except ValueError:
                    pass
        for r in [pg.exterior] + list(pg.interiors):
            c = ring_coords(r)
            n = len(c)
            for i in range(n):
                u0, v0 = c[i]
                u1, v1 = c[(i + 1) % n]
                try:
                    bm.faces.new((V(a0, u0, v0), V(a1, u0, v0), V(a1, u1, v1), V(a0, u1, v1)))
                except ValueError:
                    pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return obj_from_bm(name, bm, m)


def box(name, x0, x1, y0, y1, z0, z1, m=None):
    return extrude_poly(name, sbox(x0, y0, x1, y1), z0, z1, 'Z', m)


def boolean(a, b, op='DIFFERENCE', keep=False):
    md = a.modifiers.new('bool', 'BOOLEAN')
    md.operation = op
    md.object = b
    md.solver = 'EXACT'
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(a.evaluated_get(dg))
    a.modifiers.remove(md)
    old = a.data
    a.data = me
    bpy.data.meshes.remove(old)
    if not keep:
        bpy.data.objects.remove(b, do_unlink=True)


def shade(ob, angle=30, bevel=0.0, seg=3):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    th = math.radians(angle)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < th
        else:
            e.smooth = False
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    if bevel > 0:
        md = ob.modifiers.new('bevel', 'BEVEL')
        md.width = bevel * S
        md.segments = seg
        md.limit_method = 'ANGLE'
        md.angle_limit = th
        wn = ob.modifiers.new('wn', 'WEIGHTED_NORMAL')
        wn.keep_sharp = False


def mirror_x(ob, name):
    cp = ob.copy()
    cp.data = ob.data.copy()
    cp.name = name
    bpy.context.scene.collection.objects.link(cp)
    bm = bmesh.new()
    bm.from_mesh(cp.data)
    for v in bm.verts:
        v.co.x = -v.co.x
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(cp.data)
    bm.free()
    return cp


def circle(cx, cz, r, n=64):
    return Point(cx, cz).buffer(r, n // 4)


# ---------------- shared parts ----------------
def turntable(cy=None):
    cy = D / 2 if cy is None else cy
    disc = extrude_poly('turntable_disc', Point(0, cy).buffer(105, 16), HB + 2.0, HB + 4.5, 'Z', M['liner2'])
    shade(disc)
    gap = extrude_poly('turntable_gap',
                       Point(0, cy).buffer(108.5, 16).difference(Point(0, cy).buffer(105.2, 16)),
                       HB + 1.8, HB + 2.25, 'Z', M['dark'])
    return disc, gap


def controls(y_face, z_c, x_knob=185.0, x_sw=-200.0):
    knob = extrude_poly('knob_fan_speed', circle(x_knob, z_c, 13, 48), y_face - 13, y_face + 1, 'Y', M['metal'])
    shade(knob, bevel=1.2)
    collar = extrude_poly('knob_collar', circle(x_knob, z_c, 16, 48), y_face - 2.0, y_face + 1, 'Y', M['dark'])
    shade(collar)
    for i, dx in enumerate((0.0, 27.0)):
        sw = extrude_poly(f'switch_{i + 1}', sbox(x_sw + dx - 9, z_c - 6, x_sw + dx + 9, z_c + 6).buffer(1.5, 4),
                          y_face - 2.5, y_face + 1, 'Y', M['gloss'])
        shade(sw)
    led = extrude_poly('status_led', circle(x_sw + 50, z_c, 2.4, 16), y_face - 1.0, y_face + 1, 'Y', M['green'])
    return knob


def split_groove(shell, footprint, z=HB, depth=2.5, width=3.0):
    """Shut line around the body at floor level: the base and the hood are separate modules."""
    big = sbox(-600, -600, 600, 900)
    ring = big.difference(footprint.buffer(-depth, 8))
    cut = extrude_poly('cut_groove', ring, z - width / 2, z + width / 2, 'Z')
    boolean(shell, cut)


# ---------------- variant A: Monolith ----------------
def build_A():
    TS, TR, RND, CH = 30.0, 28.0, 14.0, 10.0
    XO = W / 2 + TS
    ZT = HB + H + TR
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(2 * XO * S, (Y1 - Y0) * S, ZT * S), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, (Y0 + Y1) / 2 * S, ZT / 2 * S), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=RND * S, segments=7, profile=0.5, affect='EDGES')
    shell = obj_from_bm('A_shell', bm, M['ext'])
    boolean(shell, box('cut_cavity', -W / 2, W / 2, -80, D, HB, HB + H))
    # chamfered portal around the opening
    e = CH + 12
    bm = bmesh.new()
    f = [bm.verts.new(((sx * (W / 2 + e)) * S, (Y0 - 12) * S, z * S))
         for sx, z in ((-1, HB - e), (1, HB - e), (1, HB + H + e), (-1, HB + H + e))]
    b = [bm.verts.new(((sx * (W / 2)) * S, (Y0 + CH) * S, z * S))
         for sx, z in ((-1, HB), (1, HB), (1, HB + H), (-1, HB + H))]
    bm.faces.new(f)
    bm.faces.new(b[::-1])
    for i in range(4):
        bm.faces.new((f[i], b[i], b[(i + 1) % 4], f[(i + 1) % 4]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    boolean(shell, obj_from_bm('cut_portal', bm))
    # plenum behind the grille
    gx, gz0, gz1 = 204.0, HB + 16, HB + H - 16
    boolean(shell, box('cut_plenum', -gx, gx, D - 1, D + 55, gz0, gz1))
    foot = sbox(-XO + RND, Y0 + RND, XO - RND, Y1 - RND).buffer(RND, 8)
    split_groove(shell, foot)
    rail = sbox(Y0 + 45, 228, Y1 - 45, 228.02).buffer(3.5, 6)
    boolean(shell, extrude_poly('cut_rail_R', rail, XO - 3.5, XO + 10, 'X'))
    boolean(shell, extrude_poly('cut_rail_L', rail, -XO - 10, -XO + 3.5, 'X'))
    shade(shell, bevel=1.2)

    liner = box('A_liner', -W / 2, W / 2, Y0 + CH, D, HB, HB + H, M['liner'])
    boolean(liner, box('cut', -W / 2 + 2, W / 2 - 2, -80, D - 2, HB + 2, HB + H - 2))
    boolean(liner, box('cut', -gx, gx, D - 3, D + 1, gz0, gz1))
    shade(liner)

    # full-width grille of vertical bars
    panel = sbox(-gx, gz0, gx, gz1)
    slots = []
    pitch, sw = 14.0, 9.0
    n = int((2 * gx - 10) // pitch)
    x_start = -(n * pitch - (pitch - sw)) / 2
    for i in range(n):
        x = x_start + i * pitch
        slots.append(sbox(x + sw / 2 - 0.01, gz0 + 8 + sw / 2, x + sw / 2 + 0.01, gz1 - 8 - sw / 2).buffer(sw / 2, 6))
    grille = extrude_poly('A_grille_bars', panel.difference(unary_union(slots)), D - 6, D, 'Y', M['liner'])
    shade(grille)
    box('A_filter_mat', -gx, gx, D + 10, D + 12, gz0, gz1, M['filter'])

    # light ceiling
    lp = extrude_poly('A_light_ceiling', sbox(-175, 40, 175, 250).buffer(8, 6), HB + H - 5.5, HB + H - 2.5, 'Z', M['led_soft'])
    fr = extrude_poly('A_light_frame', sbox(-175, 40, 175, 250).buffer(13, 6).difference(sbox(-175, 40, 175, 250).buffer(8, 6)),
                      HB + H - 6.5, HB + H - 2.0, 'Z', M['dark'])
    turntable()
    controls(Y0, 26.0)
    return dict(name='A', title='Монолит', size=(2 * XO, Y1 - Y0, ZT))


# ---------------- variant B: Fastback ----------------
def bezier(p0, c, p1, n=28):
    pts = []
    for i in range(n + 1):
        t = i / n
        pts.append(((1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * c[0] + t * t * p1[0],
                    (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * c[1] + t * t * p1[1]))
    return pts


def build_B():
    TS, T = 22.0, 24.0
    XO = W / 2 + TS
    P2, C, F = (Y1, 222.0), (255.0, 396.0), (46.0, 386.0)
    roof = bezier(P2, C, F)
    core = Polygon([(-20, 0), (Y1, 0)] + roof + [(-20, HB)])
    nose = Polygon([(-30, 0), (-19.9, 0), (-19.9, HB), (-30, 40)])
    outer = unary_union([core, nose])
    inner = core.buffer(-T, join_style='mitre')
    cav = inner.intersection(sbox(-500, HB, D, 900))
    sweep = lambda p: unary_union([p, affinity.translate(p, -150, 0)]).convex_hull

    shell = extrude_poly('B_shell', outer, -XO, XO, 'X', M['ext'])
    boolean(shell, extrude_poly('cut_cavity', sweep(cav), -W / 2, W / 2, 'X'))

    liner = extrude_poly('B_liner', cav, -W / 2, W / 2, 'X', M['liner'])
    cav2 = cav.buffer(-2, join_style='mitre')
    boolean(liner, extrude_poly('cut', sweep(cav2), -W / 2 + 2, W / 2 - 2, 'X'))

    # side glass: follows the roofline, straight beltline
    win = core.buffer(-(T + 20), join_style='mitre').intersection(sbox(-200, 200, 282, 900))
    win = win.buffer(-10, 6).buffer(10, 6)
    boolean(shell, extrude_poly('cut_win', win, -300, 300, 'X'))
    boolean(liner, extrude_poly('cut_win', win, -300, 300, 'X'))
    g = extrude_poly('B_glass_R', win.buffer(3, 4), XO - 8, XO - 5, 'X', M['glass'])
    mirror_x(g, 'B_glass_L')

    # honeycomb grille on the back wall
    op = sbox(-165, 80, 165, 236).buffer(-14, 6).buffer(14, 6)
    boolean(liner, extrude_poly('cut', op, D - 3, D + 1, 'Y'))
    boolean(shell, extrude_poly('cut_plenum', op.buffer(5), D - 1, D + 55, 'Y'))
    s, wl = 21.0, 3.2
    R = (s - wl) / math.sqrt(3)
    hexes = []
    row = 0
    z = 80 - s
    while z < 236 + s:
        x = -165 - s + (s / 2 if row % 2 else 0)
        while x < 165 + s:
            hexes.append(Polygon([(x + R * math.cos(math.radians(30 + 60 * k)),
                                   z + R * math.sin(math.radians(30 + 60 * k))) for k in range(6)]))
            x += s
        z += s * math.sqrt(3) / 2
        row += 1
    holes = unary_union(hexes).intersection(op.buffer(-4, 6))
    comb = extrude_poly('B_grille_honeycomb', op.difference(holes), D - 6, D, 'Y', M['ext'])
    shade(comb)
    extrude_poly('B_filter_mat', op.buffer(5), D + 10, D + 12, 'Y', M['filter'])

    # light lines along the roof
    ceil = core.buffer(-(T + 3.6), join_style='mitre').exterior
    band = ceil.buffer(1.5, cap_style='flat').intersection(sbox(-500, HB + 14, 286, 900))
    led = extrude_poly('B_led_R', band, W / 2 - 9, W / 2 - 2, 'X', M['led'])
    mirror_x(led, 'B_led_L')

    shade(shell, bevel=1.2)
    shade(liner)
    turntable()
    controls(-30.0, 20.0)
    return dict(name='B', title='Фастбэк', size=(2 * XO, Y1 + 30, 392))


# ---------------- variant C: Tunnel ----------------
def arch(half_w, z_base, z_spring, rise, n=40):
    pts = [(-half_w, z_base), (half_w, z_base)]
    for i in range(n + 1):
        a = math.pi * i / n
        pts.append((half_w * math.cos(a), z_spring + rise * math.sin(a)))
    return Polygon(pts)


def build_C():
    TS = 22.0
    XO = W / 2 + TS
    ZS = HB + 170.0
    outer = arch(XO, 0, ZS, 130 + TS)
    inner = arch(W / 2, HB, ZS, 130)
    shell = extrude_poly('C_shell', outer, Y0, Y1, 'Y', M['ext'])
    boolean(shell, extrude_poly('cut_cavity', inner, -80, D, 'Y'))
    cz, r = HB + 142.0, 112.0
    boolean(shell, extrude_poly('cut_plenum', circle(0, cz, r + 6), D - 1, D + 55, 'Y'))
    split_groove(shell, sbox(-XO, Y0, XO, Y1))
    shade(shell, bevel=1.2)

    liner = extrude_poly('C_liner', inner, Y0 + 8, D, 'Y', M['liner'])
    boolean(liner, extrude_poly('cut', inner.buffer(-2, join_style='mitre'), -80, D - 2, 'Y'))
    boolean(liner, extrude_poly('cut', circle(0, cz, r), D - 3, D + 1, 'Y'))
    shade(liner)

    # light portals
    strip = inner.buffer(-2.2).difference(inner.buffer(-7.5)).intersection(sbox(-500, HB + 10, 500, 900))
    extrude_poly('C_led_portal_front', strip, 14, 20, 'Y', M['led'])
    strip2 = inner.buffer(-2.2).difference(inner.buffer(-6.0)).intersection(sbox(-500, HB + 10, 500, 900))
    extrude_poly('C_led_portal_mid', strip2, 168, 172, 'Y', M['led'])

    # turbine grille
    ring = extrude_poly('C_turbine_ring', circle(0, cz, r + 1).difference(circle(0, cz, r - 9)), D - 7, D + 1, 'Y', M['ext'])
    shade(ring)
    hub = extrude_poly('C_turbine_hub', circle(0, cz, 27, 48), D - 12, D + 2, 'Y', M['ext'])
    shade(hub, bevel=2.0)
    cap = extrude_poly('C_turbine_cap', circle(0, cz, 11, 32), D - 14, D - 11.5, 'Y', M['metal'])
    shade(cap)
    N, r0, r1 = 13, 24.0, r - 5
    pitch, sweep_a, th = math.radians(34), math.radians(20), 2.4
    bm = bmesh.new()
    for k in range(N):
        base = 2 * math.pi * k / N
        quads = []
        for rr, da, ch in ((r0, 0.0, 22.0), (r1, sweep_a, 40.0)):
            a = base + da
            er = Vector((math.cos(a), 0, math.sin(a)))
            et = Vector((-math.sin(a), 0, math.cos(a)))
            ey = Vector((0, 1, 0))
            c = math.cos(pitch) * et + math.sin(pitch) * ey
            nrm = -math.sin(pitch) * et + math.cos(pitch) * ey
            ctr = er * rr + Vector((0, D - 4, cz))
            quads.append([bm.verts.new(((ctr + c * ch / 2 * sc_ + nrm * th / 2 * sn_) * S))
                          for sc_, sn_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        q0, q1 = quads
        bm.faces.new(q0)
        bm.faces.new(q1[::-1])
        for i in range(4):
            bm.faces.new((q0[i], q1[i], q1[(i + 1) % 4], q0[(i + 1) % 4]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    blades = obj_from_bm('C_turbine_blades', bm, M['ext'])
    shade(blades)
    extrude_poly('C_filter_mat', circle(0, cz, r + 6), D + 16, D + 18, 'Y', M['filter'])

    turntable()
    controls(Y0, 24.0)
    return dict(name='C', title='Аэротруба', size=(2 * XO, Y1 - Y0, ZS + 130 + TS))


# ---------------- stage ----------------
def look_at(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def area(name, loc, size, power, target=(0, 0.17, 0.2), color=(1, 1, 1)):
    l = bpy.data.lights.new(name, 'AREA')
    l.size = size
    l.energy = power
    l.color = color
    o = bpy.data.objects.new(name, l)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    look_at(o, target)
    return o


def stage(cam_loc=(-0.56, -1.30, 0.60), target=(0.0, 0.16, 0.185), lens=60):
    box('stage_desk', -3000, 3000, -2500, 1600, -20, 0, M['desk'])
    box('stage_wall', -3000, 3000, 1600, 1620, 0, 2600, M['wall'])
    cam = bpy.data.cameras.new('cam')
    cam.lens = lens
    co = bpy.data.objects.new('camera', cam)
    bpy.context.scene.collection.objects.link(co)
    co.location = cam_loc
    look_at(co, target)
    bpy.context.scene.camera = co
    k = LIGHT_K
    area('light_key', (-1.3, -1.1, 1.5), 1.4, 34 * k)
    area('light_rim', (1.2, 0.9, 1.1), 1.2, 46 * k)
    area('light_top', (0.0, 0.1, 1.7), 1.6, 14 * k)
    area('light_fill', (0.9, -1.3, 0.5), 1.0, 8 * k)


BUILDERS = {'A': build_A, 'B': build_B, 'C': build_C}

if __name__ == '__main__':
    variant = sys.argv[1]
    out = sys.argv[2]
    rx, ry, spp = int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    blend = sys.argv[6] if len(sys.argv) > 6 and sys.argv[6] != '-' else None
    sc = setup_scene((rx, ry), spp)
    make_materials()
    info = BUILDERS[variant]()
    stage()
    if len(sys.argv) > 7 and sys.argv[7] == 'side':
        cam = bpy.context.scene.camera
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = 0.66
        cam.location = (2.5, 0.18, 0.2)
        look_at(cam, (0.0, 0.18, 0.2))
    sc.render.filepath = out
    if blend:
        bpy.ops.wm.save_as_mainfile(filepath=blend)
    bpy.ops.render.render(write_still=True)
    print('INFO', info)
