import bpy, sys, os, json
import nn_booth as nb, nn_mono2 as m2, nn_mono4 as m4
out, views, rx, ry, spp = sys.argv[1], sys.argv[2].split(','), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
os.makedirs(out, exist_ok=True)
sc = m4.setup(rx, ry, spp)
m4.build3(); m4.finish_shading4(); m4.rig4(); m4.collections()
nb.stage()
if 'explode' in views:                                    # designed exploded view, before the animation takes over the locations
    m2.show_only(); m2.set_lights(False)
    m2.set_explode(float(os.environ.get('NN_EXPLODE', '1.3')))
    bpy.data.objects['stage_desk'].scale = (3, 3, 1)
    bpy.data.objects['stage_wall'].location.y = 1.9
    m2.set_cam((-2.5, -3.1, 2.3), (0.0, 0.36, 0.36), 72)
    sc.render.filepath = os.path.join(out, '03_exploded.png')
    bpy.ops.render.render(write_still=True)
    print('SHOT 03_exploded')
    m2.set_explode(0.0)
    bpy.data.objects['stage_wall'].location.y = 0.6
A = m4.anim_setup()
P, J = m4.PARTS, m4.JOINTS
desk, wall = bpy.data.objects['stage_desk'], bpy.data.objects['stage_wall']

def shot(name, frame, cam, tgt, lens, keep=None, rear=False, desk_s=(1, 1, 1), wall_y=None, hide=()):
    if name not in views and 'all' not in views:
        return
    sc.frame_set(int(frame))
    m2.show_only(keep)
    for n in hide:
        P[n]['obj'].hide_render = True
    m2.set_lights(rear)
    desk.scale = desk_s
    if wall_y is not None:
        wall.location.y = wall_y
    m2.set_cam(cam, tgt, lens)
    sc.render.filepath = os.path.join(out, name + '.png')
    bpy.ops.render.render(write_still=True)
    print('SHOT', name)

mech = ['base_L', 'base_R', 'table_gear', 'idler_gear', 'pinion_bevel', 'bevel_drive', 'knob', 'drive_pin', 'button_cap_1', 'button_cap_2',
        'switch_plate', 'plate_keeper', 'tool_square_key', 'tool_square_driver'] + \
       [j['name'] for j in J if j['name'].startswith(('axle', 'retainer')) or (j['thr'] == 'base_L' and j['clr'] == ['base_R'])]
shot('01_front', 1, (-0.92, -1.62, 0.82), (0.0, 0.20, 0.185), 55)
shot('02_rear', 1, (0.86, 1.98, 0.86), (0.0, 0.24, 0.185), 55, rear=True)
shot('04_mechanics', 1, (-0.10, -0.74, 0.74), (-0.02, 0.12, 0.01), 50, keep=mech)
shot('05_drive', 1, (0.02, 0.30, 0.30), (0.175, 0.045, 0.02), 62, keep=mech)
shot('06_buttons', 1, (-0.06, 0.26, 0.26), (-0.18, 0.02, 0.02), 62, keep=mech)
wallset = ['base_L', 'base_R', 'side_R', 'rear_side_R', 'rear_base_R', 'rear_base_L', 'roof_R', 'rear_roof_R', 'floor_L', 'floor_R', 'tool_square_driver'] + \
          [j['name'] for j in J if (j['clr'] and j['clr'][0] in ('side_R',)) or j['thr'] in ('side_R',)]
shot('07_wall_bolts', 1, (-0.62, -0.50, 0.42), (0.20, 0.20, 0.20), 55, keep=wallset)
shot('08_accessories', 1, (-1.05, -0.55, 0.50), (-0.25, 0.17, 0.21), 70)

if 'anim' in views:
    step = int(os.environ.get('NN_STEP', '4'))
    m2.show_only(); m2.set_lights(False)
    desk.scale = (3, 3, 1); wall.location.y = 1.9
    m2.set_cam((-3.3, -4.4, 3.1), (0.0, 0.02, 0.22), 82)
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 92
    frames = [int(f) for f in os.environ['NN_FRAMES'].split(',')] if os.environ.get('NN_FRAMES') else list(range(1, A['f_end'] + 1, step))
    for f in frames:
        p = os.path.join(out, 'f_%04d.jpg' % f)
        if os.path.exists(p):
            continue
        sc.frame_set(f); sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
    print('ANIM_FRAMES', len(frames), A['f_end'])
