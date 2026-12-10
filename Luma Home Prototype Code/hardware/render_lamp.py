# Luma lamp, pictures made in Blender from the real printed case (hardware/stl) plus the bought parts, sized from hardware/luma_case.scad.
# Renders product pictures on a transparent ground (shadow catcher) for the white build book.
# No network, no deletes, never overwrites: every output is asserted new.
# r06: the microphone switch is one round button in the middle of the base's underside, with four curved slots round it
#      (the owner, Dec 10: the website's picture of a white top with a button is the lamp upside down). shot=under shows it
#      that way. The computer stands on two rails over the button's well (base 61 mm, deck 6 mm).
# r04: look=finished hides what a moulded lamp hides (the dome's twist-lock towers and the deck screws), for the website's pictures.
# r04: model=mini builds Luma Mini (a Raspberry Pi 5 with its Active Cooler, on the Pi version of the base: pi5=true in luma_case.scad).
# r03: real-world surfaces (fine grain, frosted dome, brushed heatsink), rounded case edges, and two room scenes for the website.
# r02: assembly steps add the computer only at step 4; runs on the Mac (device=METAL) or anywhere on the CPU (device=CPU).
# Usage: Blender -b --factory-startup --python-exit-code 3 -P render_lamp.py -- shot=hero dir=OUT spp=256 pct=100 [stl=DIR] [device=CPU]
#   shots: hero, exploded, inside, back, top, under, part-<computer|drive|mics|glow|sound|button|case|small>, step1..step7,
#          site-<day|dusk>-<wide|tall|detail> (a room; add look=finished), and model=mini for Luma Mini. Needs only Blender.
# License: MIT.
import bpy, bmesh, math, os, sys, json, time
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

ARGS = dict(a.split('=', 1) for a in (sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []) if '=' in a)
STL = ARGS.get('stl') or os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__', 'hardware/x'))), 'stl')
M = 0.001                      # millimetres to metres
R = 84.0                       # case radius
BASE_H, DECK_H, SEAM = 61, 6, 2
DOME_H = 260 - BASE_H - DECK_H - SEAM
LIFT = 11                      # the computer's feet stand on two rails, over the button's well

def at(a, r, z=0):             # a degrees round from the back (+y), towards +x (as in luma_case.scad)
    t = math.radians(90 - a); return Vector((r * math.cos(t), r * math.sin(t), z))

# ------------------------------------------------------------------ materials
def principled(name, col, rough=.5, metal=0., **k):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    for a, v in k.items():
        a = a.replace('_', ' '); s = b.inputs[a]
        s.default_value = ((*v, 1) if len(s.default_value) == 4 else v) if isinstance(v, tuple) else v
    return m
MAT = {}
def detail(m, scale=800., strength=.05, rough=None, var=.05, aniso=0.):
    """No surface is perfect: a fine grain in the normal and a slow drift in the roughness."""
    t = m.node_tree; b = t.nodes['Principled BSDF']; tc = t.nodes.new('ShaderNodeTexCoord')
    n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 8; n.inputs['Roughness'].default_value = .6
    t.links.new(tc.outputs['Object'], n.inputs['Vector'])
    bp = t.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = strength; bp.inputs['Distance'].default_value = .0003
    t.links.new(n.outputs['Fac'], bp.inputs['Height']); t.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    if var:
        r0 = b.inputs['Roughness'].default_value if rough is None else rough
        n2 = t.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 9.; n2.inputs['Detail'].default_value = 3; t.links.new(tc.outputs['Object'], n2.inputs['Vector'])
        mr = t.nodes.new('ShaderNodeMapRange'); mr.inputs[3].default_value = max(0, r0 - var); mr.inputs[4].default_value = r0 + var
        t.links.new(n2.outputs['Fac'], mr.inputs[0]); t.links.new(mr.outputs[0], b.inputs['Roughness'])
    if aniso: b.inputs['Anisotropic'].default_value = aniso
    return m
def mats():
    MAT['white'] = principled('PETG white', (.86, .86, .84), .36, Subsurface_Weight=.12, Subsurface_Radius=(1.0, .9, .8), Subsurface_Scale=.002)
    MAT['frost'] = principled('PETG frosted', (.93, .93, .92), .5, Transmission_Weight=.82, IOR=1.57, Subsurface_Weight=.22, Subsurface_Radius=(1., .95, .9), Subsurface_Scale=.004)
    MAT['pcb'] = principled('PCB dark', (.035, .045, .04), .42, Coat_Weight=.4, Coat_Roughness=.2)
    MAT['pcbgreen'] = principled('PCB green', (.03, .16, .08), .4, Coat_Weight=.5, Coat_Roughness=.2)
    MAT['pcbblue'] = principled('PCB blue', (.02, .05, .16), .4, Coat_Weight=.5, Coat_Roughness=.2)
    MAT['chip'] = principled('Chip', (.018, .018, .02), .55)
    MAT['alu'] = principled('Black anodised', (.025, .025, .028), .38, .8)
    MAT['steel'] = principled('Steel', (.78, .78, .8), .22, 1.)
    MAT['gold'] = principled('Gold', (.95, .72, .38), .25, 1.)
    MAT['brass'] = principled('Brass', (.9, .68, .36), .3, 1.)
    MAT['plastic'] = principled('Black plastic', (.025, .025, .027), .62)
    MAT['grey'] = principled('Grey plastic', (.25, .25, .26), .5)
    MAT['rubber'] = principled('Rubber', (.05, .05, .05), .8)
    MAT['pad'] = principled('Soft rubber, light grey', (.62, .62, .6), .75)
    MAT['grille'] = principled('Speaker grille', (.06, .06, .065), .6, .3)
    MAT['flex'] = principled('LED strip', (.92, .92, .9), .4)
    MAT['ledwarm'] = principled('LED warm', (1., .86, .6), .3, Emission_Color=(1., .66, .34), Emission_Strength=float(ARGS.get('glow', '260')))
    MAT['amber'] = principled('Amber LED', (1., .42, .02), .15, Transmission_Weight=.3, Emission_Color=(1., .36, .02), Emission_Strength=float(ARGS.get('amber', '18')))
    MAT['mic'] = principled('Mic can', (.7, .7, .72), .3, 1.)
    MAT['rgb'] = principled('Ring LED', (.95, .95, .95), .3)
    MAT['sticker'] = principled('Label', (.9, .9, .88), .5)
    MAT['oak'] = oak(); MAT['plaster'] = plaster()
    MAT['glaze'] = detail(principled('Glaze', (.62, .66, .58), .18, Coat_Weight=.6, Coat_Roughness=.08), 300, .02)
    MAT['cover1'] = detail(principled('Cloth cover', (.46, .25, .17), .7), 2200, .25)
    MAT['cover2'] = detail(principled('Cloth cover 2', (.80, .77, .70), .72), 2200, .25)
    MAT['paper'] = detail(principled('Paper edge', (.86, .84, .78), .8), 4000, .4)
    MAT['coffee'] = principled('Coffee', (.08, .04, .02), .05, Coat_Weight=1.)
    detail(MAT['white'], 900, .04, var=.06); detail(MAT['frost'], 2600, .22, rough=.62, var=.06); detail(MAT['plastic'], 500, .08)
    detail(MAT['alu'], 300, .02, aniso=.7); detail(MAT['pcb'], 1500, .02); detail(MAT['pcbgreen'], 1500, .02); detail(MAT['grey'], 600, .05); detail(MAT['rubber'], 900, .2)
    MAT['frost'].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .62

def oak():
    """Light oak: growth rings stretched along x, broken up by noise, a soft oiled finish."""
    m = bpy.data.materials.new('Oak'); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; L = t.links.new
    tc = t.nodes.new('ShaderNodeTexCoord'); mp = t.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.2, 14., 14.); L(tc.outputs['Object'], mp.inputs['Vector'])
    nd = t.nodes.new('ShaderNodeTexNoise'); nd.inputs['Scale'].default_value = 2.; nd.inputs['Detail'].default_value = 6; L(mp.outputs[0], nd.inputs['Vector'])
    wv = t.nodes.new('ShaderNodeTexWave'); wv.wave_type = 'RINGS'; wv.inputs['Scale'].default_value = 1.6; wv.inputs['Distortion'].default_value = 9.; wv.inputs['Detail'].default_value = 4; L(mp.outputs[0], wv.inputs['Vector'])
    fine = t.nodes.new('ShaderNodeTexNoise'); fine.inputs['Scale'].default_value = 60.; fine.inputs['Detail'].default_value = 8; L(mp.outputs[0], fine.inputs['Vector'])
    mx = t.nodes.new('ShaderNodeMix'); mx.data_type = 'FLOAT'; mx.inputs[0].default_value = .35; L(wv.outputs['Fac'], mx.inputs[2]); L(fine.outputs['Fac'], mx.inputs[3])
    cr = t.nodes.new('ShaderNodeValToRGB'); e = cr.color_ramp.elements; e[0].position = .25; e[0].color = (.42, .27, .15, 1); e[1].position = .85; e[1].color = (.70, .53, .36, 1)
    L(mx.outputs[0], cr.inputs[0]); L(cr.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .42; b.inputs['Coat Weight'].default_value = .25; b.inputs['Coat Roughness'].default_value = .3
    bp = t.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .08; bp.inputs['Distance'].default_value = .0005; L(fine.outputs['Fac'], bp.inputs['Height']); L(bp.outputs['Normal'], b.inputs['Normal'])
    return m
def plaster():
    m = principled('Plaster', (.84, .82, .78), .85); detail(m, 260, .18, var=.04)
    t = m.node_tree; b = t.nodes['Principled BSDF']; tc = t.nodes.new('ShaderNodeTexCoord')
    n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 3.; n.inputs['Detail'].default_value = 5; t.links.new(tc.outputs['Object'], n.inputs['Vector'])
    mx = t.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs[0].default_value = .12; t.links.new(n.outputs['Fac'], mx.inputs[0])
    mx.inputs[6].default_value = (.84, .82, .78, 1); mx.inputs[7].default_value = (.74, .71, .66, 1); t.links.new(mx.outputs[2], b.inputs['Base Color'])
    return m

# ------------------------------------------------------------------ geometry
GROUPS = {}
JETSON = [True]
def link(o, grp):
    bpy.context.scene.collection.objects.link(o); o['grp'] = grp
    if grp in ('computer', 'drive') and JETSON[0]: o['jetson'] = True
    GROUPS.setdefault(grp, []).append(o); return o
def from_bm(name, bm, mat, grp, loc, smooth=False, bevel=0.):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(MAT[mat])
    if smooth: me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(40))
    o = bpy.data.objects.new(name, me); o.location = Vector(loc) * M
    if bevel:
        b = o.modifiers.new('Bevel', 'BEVEL'); b.width = bevel * M; b.segments = 3; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(40); b.harden_normals = True
    return link(o, grp)
def box(name, size, c, mat, grp, bevel=.3, rz=0.):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.)
    bmesh.ops.scale(bm, vec=Vector(size) * M, verts=bm.verts)
    if rz: bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(rz), 3, 'Z'), verts=bm.verts)
    return from_bm(name, bm, mat, grp, c, bevel=bevel)
def cyl(name, r, h, c, mat, grp, seg=48, d=(0, 0, 1), r2=None, bevel=.2, smooth=True):
    """Cylinder of length h along d, its base centred at c."""
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r * M, radius2=(r if r2 is None else r2) * M, depth=h * M)
    bmesh.ops.translate(bm, vec=(0, 0, h * M / 2), verts=bm.verts)
    q = Vector((0, 0, 1)).rotation_difference(Vector(d).normalized())
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=q.to_matrix(), verts=bm.verts)
    return from_bm(name, bm, mat, grp, c, smooth=smooth, bevel=bevel)
def ring(name, r_in, r_out, h, z, mat, grp, seg=96):
    bm = bmesh.new()      # a thin open tube (the strip itself); solidified to its thickness
    bmesh.ops.create_cone(bm, cap_ends=False, segments=seg, radius1=r_out * M, radius2=r_out * M, depth=h * M)
    bmesh.ops.translate(bm, vec=(0, 0, h * M / 2), verts=bm.verts)
    o = from_bm(name, bm, mat, grp, (0, 0, z), smooth=True)
    s = o.modifiers.new('Thick', 'SOLIDIFY'); s.thickness = (r_out - r_in) * M; return o
def stl(name, mat, grp, flip_z=None, z=0.):
    bpy.ops.wm.stl_import(filepath=f'{STL}/{name}.stl', global_scale=M)
    o = bpy.context.selected_objects[0]; o.name = name; me = o.data
    me.transform(Matrix.Diagonal((*o.scale, 1))); o.scale = (1, 1, 1)      # the importer scales the object; keep metres in the mesh
    if flip_z is not None:
        me.transform(Matrix.Scale(-1, 4, (0, 0, 1))); me.flip_normals(); me.transform(Matrix.Translation((0, 0, flip_z * M)))
    me.materials.clear(); me.materials.append(MAT[mat]); me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(32))
    if ARGS.get('bevel', '1') == '1':
        b = o.modifiers.new('Edge', 'BEVEL'); b.width = .0005; b.segments = 3; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(35); b.harden_normals = True
    o.location.z = z * M
    for c in o.users_collection: c.objects.unlink(o)
    return link(o, grp)

# ------------------------------------------------------------------ the lamp
def warm():
    l = bpy.data.lights.new('inside', 'POINT'); l.energy = float(ARGS.get('inner', '2.4')); l.color = (1, .66, .36); l.shadow_soft_size = .03
    o = bpy.data.objects.new('inside', l); o.location = (0, 0, .085); return link(o, 'glow')
def pi5():
    """Raspberry Pi 5 (85 x 56) with its Active Cooler, on four M2.5 posts, its long edge with power and HDMI to the back window."""
    JETSON[0] = False
    y0 = 20; z0 = 2.4 + LIFT
    box('pi board', (85, 56, 1.4), (0, y0, z0 + .7), 'pcbgreen', 'computer', bevel=.2)
    for x in (-29, 29):
        for y in (-24.5, 24.5):
            cyl(f'pi hole{x}{y}', 1.6, 1.5, (x, y0 + y, z0 + .7), 'gold', 'computer', seg=24, bevel=0)
    box('soc', (16, 16, 1.6), (-8, y0 + 2, z0 + 2.2), 'steel', 'computer', bevel=.2)
    box('ram', (14, 12, 1.2), (12, y0 + 2, z0 + 2), 'chip', 'computer', bevel=.1)
    box('rp1', (9, 9, 1), (18, y0 - 12, z0 + 1.9), 'chip', 'computer', bevel=.1)
    # the Active Cooler: a finned aluminium block with a blower fan
    box('cooler base', (54, 38, 2.2), (-4, y0 + 3, z0 + 4.2), 'steel', 'computer', bevel=.4)
    for i in range(11):
        box(f'cooler fin{i}', (1., 20, 6.5), (-28 + i * 2.5, y0 + 3 - 9, z0 + 8.4), 'steel', 'computer', bevel=.15)
    cyl('blower', 15, 7, (8, y0 + 8, z0 + 5.3), 'plastic', 'computer', seg=64, bevel=.5)
    cyl('blower hub', 6, 7.4, (8, y0 + 8, z0 + 5.3), 'grey', 'computer', seg=48, bevel=.6)
    box('blower label', (8, 8, .15), (8, y0 + 8, z0 + 12.75), 'sticker', 'computer', bevel=0)
    box('fan lead', (14, 2, 1.2), (24, y0 + 14, z0 + 6), 'plastic', 'computer', bevel=.2)
    # the ports: USB and network on the right edge, power and two micro HDMI on the back
    box('pi usb A', (17.5, 13.5, 16), (37.5, y0 + 18, z0 + 9.4), 'steel', 'computer', bevel=.4)
    box('pi usb B', (17.5, 13.5, 16), (37.5, y0 + 1, z0 + 9.4), 'steel', 'computer', bevel=.4)
    box('pi ethernet', (21, 16, 13.5), (35, y0 - 17.5, z0 + 8.1), 'steel', 'computer', bevel=.4)
    box('usb c', (9, 7.5, 3.3), (-31.5, y0 + 26.5, z0 + 3), 'steel', 'computer', bevel=.6)
    box('hdmi 0', (7.5, 7, 3.6), (-17.5, y0 + 26, z0 + 3.2), 'steel', 'computer', bevel=.3)
    box('hdmi 1', (7.5, 7, 3.6), (-4, y0 + 26, z0 + 3.2), 'steel', 'computer', bevel=.3)
    box('pi header', (51, 5, 8.5), (-6, y0 - 24.5, z0 + 5.6), 'plastic', 'computer', bevel=.2)
    for i in range(20):
        for j in range(2):
            box(f'pi pin{i}{j}', (.64, .64, 6), (-30.1 + i * 2.54, y0 - 25.8 + j * 2.54, z0 + 10.8), 'gold', 'computer', bevel=0)
    box('pi button', (3, 2.5, 1.6), (-40, y0 + 22, z0 + 2.2), 'grey', 'computer', bevel=.2)
    box('sd card', (11, 15, 1), (-44, y0, z0 - .6), 'plastic', 'computer', bevel=.2)
    JETSON[0] = True

def build():
    stl('base', 'white', 'base')
    stl('deck', 'white', 'deck', z=BASE_H)
    stl('dome', 'frost', 'dome', flip_z=DOME_H, z=BASE_H + DECK_H + SEAM)
    for i in range(4):          # the feet: four curved strips of rubber just outside the four slots
        bm = bmesh.new(); n = 24; a0 = i * 90 - 30
        ring_ = [(r, k) for k in range(n + 1) for r in (62, 68)]
        for z in (-3.2, .6):
            for r, k in ring_:
                bm.verts.new(at(a0 + 60 * k / n, r, z) * M)
        bm.verts.ensure_lookup_table(); m = (n + 1) * 2
        for k in range(n):
            q = [2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2]
            bm.faces.new([bm.verts[j] for j in q[::-1]]); bm.faces.new([bm.verts[j + m] for j in q])
            for (u, v) in ((q[0], q[3]), (q[2], q[1])):
                bm.faces.new([bm.verts[u], bm.verts[v], bm.verts[v + m], bm.verts[u + m]])
        bm.faces.new([bm.verts[j] for j in (0, 1, 1 + m, m)]); bm.faces.new([bm.verts[j] for j in (2 * n + 1, 2 * n, 2 * n + m, 2 * n + 1 + m)])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        from_bm(f'foot{i}', bm, 'pad', 'feet', (0, 0, 0), bevel=.6)

    if ARGS.get('model', 'home') == 'mini': pi5(); return_after_computer = True
    else: return_after_computer = False
    # the computer: carrier board, module, heatsink with fan, ports on the back edge (+y)
    y0 = 11.75; z0 = 2.4 + LIFT
    if return_after_computer: y0 = -999
    box('carrier', (100, 79, 1.6), (0, y0, z0 + .8), 'pcbgreen', 'computer', bevel=.2)
    for i, (x, y) in enumerate(((-46, y0 - 35), (46, y0 - 35), (-46, y0 + 35), (46, y0 + 35))):
        cyl(f'standoff{i}', 2.6, 4, (x, y, z0 - 4), 'steel', 'computer', seg=6, bevel=.1)
        cyl(f'foot{i}', 3.2, 1, (x, y, z0 - 5), 'rubber', 'computer', seg=24, bevel=.2)
    box('module', (69.6, 45, 1.2), (-4, y0 - 6, z0 + 3.2), 'pcb', 'computer')
    box('sink base', (70, 46, 4), (-4, y0 - 6, z0 + 5.8), 'alu', 'computer', bevel=.6)
    for i in range(16):
        box(f'fin{i}', (1.1, 46, 18), (-37 + i * 4.4, y0 - 6, z0 + 16.8), 'alu', 'computer', bevel=.25)
    cyl('fan frame', 21, 6, (-4, y0 - 6, z0 + 25.8), 'plastic', 'computer', seg=64, bevel=.6)
    cyl('fan hub', 8, 6.6, (-4, y0 - 6, z0 + 25.8), 'grey', 'computer', seg=48, bevel=.8)
    for i in range(9):
        b = box(f'blade{i}', (12, 5, .8), (0, 0, 0), 'plastic', 'computer', bevel=.2)
        a = i * 40; b.location = (Vector((-4, y0 - 6, z0 + 31.2)) + Vector((14 * math.cos(math.radians(a)), 14 * math.sin(math.radians(a)), 0))) * M
        b.rotation_euler = (math.radians(18), 0, math.radians(a))
    box('fan label', (10, 10, .2), (-4, y0 - 6, z0 + 32.45), 'sticker', 'computer', bevel=0)
    py = y0 + 39.5 - 7
    box('usb stack A', (14.5, 14, 15.5), (-34, py, z0 + 9.4), 'steel', 'computer', bevel=.4)
    box('usb stack B', (14.5, 14, 15.5), (-17, py, z0 + 9.4), 'steel', 'computer', bevel=.4)
    box('ethernet', (16, 18, 13.5), (2, py - 2, z0 + 8.4), 'steel', 'computer', bevel=.4)
    box('displayport', (17, 9, 6), (22, py + 2.5, z0 + 4.6), 'steel', 'computer', bevel=.3)
    cyl('barrel jack', 4.5, 13, (40, py - 5, z0 + 6.4), 'plastic', 'computer', d=(0, 1, 0), bevel=.3)
    box('header', (51, 5, 8.5), (12, y0 - 34, z0 + 5.8), 'plastic', 'computer', bevel=.2)
    for i in range(20):
        for j in range(2):
            box(f'pin{i}{j}', (.64, .64, 6), (-12 + i * 2.54, y0 - 35.3 + j * 2.54, z0 + 11), 'gold', 'computer', bevel=0)
    for i, (x, y, s) in enumerate(((30, y0 - 10, 9), (34, y0 + 12, 6), (-40, y0 + 22, 5), (20, y0 - 22, 4))):
        box(f'ic{i}', (s, s, 1.2), (x, y, z0 + 2.2), 'chip', 'computer', bevel=.1)
    # the drive, on the underside
    box('nvme', (22, 80, 1.2), (0, y0, z0 - 1.6), 'pcb', 'drive', bevel=.15)
    box('nvme chip', (14, 26, 1), (0, y0 - 14, z0 - 2.6), 'chip', 'drive', bevel=.1)
    box('nvme chip2', (12, 14, 1), (0, y0 + 14, z0 - 2.6), 'chip', 'drive', bevel=.1)
    box('nvme label', (20, 50, .15), (0, y0 + 6, z0 - .9), 'sticker', 'drive', bevel=0)

    if return_after_computer:
        for g in ('computer', 'drive'):
            for o in [o for o in GROUPS.get(g, []) if o.get('jetson')]:
                bpy.data.objects.remove(o); GROUPS[g].remove(o)
        if not GROUPS.get('drive'): GROUPS.pop('drive', None)
    # sound: the speaker face down in front, the amplifier and USB adapter to the left of the computer
    sy = -52.5
    box('speaker', (70, 31, 17), (0, sy, 2.4 + 3 + 8.5), 'plastic', 'sound', bevel=1.5)
    box('speaker grille', (64, 26, .6), (0, sy, 2.4 + 3 - .1), 'grille', 'sound', bevel=.2)
    for s in (-1, 1):
        box(f'speaker tab{s}', (6, 14, 1), (s * 38, sy, 2.4 + 3 + 16), 'plastic', 'sound', bevel=.3)
    box('amp board', (17.8, 21, 1.6), (-66, -6, 3.4 + .8), 'pcbblue', 'sound', bevel=.2, rz=8)
    box('amp chip', (3, 3, 1), (-66, -6, 5.2), 'chip', 'sound', bevel=0)
    for i in range(2):
        box(f'amp term{i}', (7, 6, 7), (-66 + (i - .5) * 7.5, -14, 7.8), 'grey', 'sound', bevel=.3)
    box('usb audio', (14, 42, 8), (-64, 28, 2.4 + 4), 'grey', 'sound', bevel=2.5, rz=-6)
    cyl('usb audio jack', 3, 4, (-63, 49, 6.4), 'steel', 'sound', d=(0, 1, 0), bevel=.2)

    # the microphone button: a printed cap flush with the underside, a latching switch on a disc of perfboard in its well
    stl('button', 'white', 'button')
    zw = 2.4 + 7 - 1.6
    cyl('switch board', 10, 1.6, (0, 0, zw), 'pcbgreen', 'button', seg=48, bevel=.2)
    box('switch body', (5.8, 5.8, 4.2), (0, 0, zw - 2.1), 'plastic', 'button', bevel=.3)
    cyl('switch stem', 1.4, 1.4, (0, 0, zw - 5.6), 'grey', 'button', seg=24, bevel=.2)
    for i in range(6):
        box(f'switch pin{i}', (.5, .5, 2.6), ((i % 3 - 1) * 2, (i // 3 - .5) * 4.5, zw + 1.6 + 1.3), 'steel', 'button', bevel=0)
    dl = at(120, 1).normalized(); ol = at(120, R + .1, 31)
    cyl('led body', 1.5, 4.5, ol - dl * 4.5, 'amber', 'led', d=dl, seg=32, bevel=0)
    cyl('led tip', 1.5, .5, ol, 'amber', 'led', d=dl, seg=32, r2=1.0, bevel=0)
    cyl('led rim', 1.75, .7, ol - dl * 5.2, 'amber', 'led', d=dl, seg=32, bevel=0)
    for s in (-1, 1):
        cyl(f'led leg{s}', .22, 14, ol - dl * 5.2 + Vector((0, 0, s * .6)), 'steel', 'led', d=-dl, seg=8, bevel=0)

    # four screws and their brass inserts
    pr = R - 2.4 - 4.5 + .6
    for i, a in enumerate((90, 135, 225, 270)):
        p = at(a, pr)
        cyl(f'insert{i}', 2.3, 5, p + Vector((0, 0, BASE_H - 3.3 - 5)), 'brass', 'inserts', seg=12, bevel=.2)
        cyl(f'screw head{i}', 2.75, 2.2, p + Vector((0, 0, BASE_H + DECK_H)), 'steel', 'screws', seg=32, bevel=.4)
        cyl(f'screw{i}', 1.5, 12, p + Vector((0, 0, BASE_H + DECK_H - 12)), 'steel', 'screws', seg=16, bevel=0)

    # the glow: a white LED strip round the raised ring, LEDs facing out
    zg = BASE_H + DECK_H
    ring('strip', 39.5, 40.0, 5, zg + .2, 'flex', 'glow', seg=128); warm()
    for i in range(30):
        a = i * 12; p = at(a, 40.4, zg + 2.7)
        l = box(f'strip led{i}', (3.5, .9, 2.8), (0, 0, 0), 'ledwarm', 'glow', bevel=.15); l.location = p * M; l.rotation_euler = (0, 0, math.radians(-a))
    # the microphone board
    zm = zg + 6
    cyl('mic board', 35, 1.6, (0, 0, zm), 'pcb', 'mics', seg=128, bevel=.3)
    box('mic chip', (9, 9, 1.2), (0, 0, zm + 1.6), 'chip', 'mics', bevel=.15)
    for i in range(4):
        cyl(f'mic{i}', 1.8, 1.3, at(45 + i * 90, 31, zm + 1.6), 'mic', 'mics', seg=24, bevel=.15)
    for i in range(12):
        l = box(f'ring led{i}', (3.2, 3.2, 1), (0, 0, 0), 'rgb', 'mics', bevel=.15); l.location = at(i * 30 + 15, 25, zm + 1.9) * M; l.rotation_euler = (0, 0, math.radians(-i * 30))
    box('mic usb', (8, 6, 3), (0, -31.5, zm - 1.4), 'steel', 'mics', bevel=.3)
    box('mic button', (4, 4, 1.4), (14, 10, zm + 1.6), 'grey', 'mics', bevel=.2)

# ------------------------------------------------------------------ exploded positions (mm, added to assembled)
EXPLODE = {'feet': (0, 0, -42), 'base': (0, 0, 0), 'inserts': (0, 0, 30), 'drive': (0, 0, 58), 'computer': (0, 0, 92),
           'sound': (0, 0, 92), 'button': (0, 0, -78), 'led': 'out45', 'deck': (0, 0, 150), 'screws': (0, 0, 205),
           'glow': (0, 0, 190), 'mics': (0, 0, 222), 'dome': (0, 0, 255)}
def offset(g, k=1.):
    v = EXPLODE.get(g, (0, 0, 0))
    if v == 'out45': v = at(120, 45)
    return Vector(v) * M * k
def place(explode=None, hover=None, k=1.):
    for g, obs in GROUPS.items():
        for o in obs:
            o.location = Vector(o['home']) + (offset(g, k) if explode and g in explode else Vector()) + (Vector(hover[g]) * M if hover and g in hover else Vector())

# ------------------------------------------------------------------ studio
def studio():
    s = bpy.context.scene; w = bpy.data.worlds.new('Studio'); w.use_nodes = True; s.world = w
    bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (1, 1, 1, 1); bg.inputs[1].default_value = float(ARGS.get('world', '.10'))
    def area(n, loc, size, e, look=(0, 0, .12), col=(1, .98, .96)):
        l = bpy.data.lights.new(n, 'AREA'); l.energy = e; l.size = size; l.color = col; l.shape = 'DISK'
        o = bpy.data.objects.new(n, l); o.location = loc; o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        s.collection.objects.link(o); STUDIO.append(o)
    area('key', (-1.1, -.9, .9), .9, 300)
    area('fill', (1.3, -.8, .35), 1.6, 55)
    area('top', (0, .1, 1.6), 1.0, 110)
    area('rim', (.9, 1.1, .55), .5, 220)
    area('rim2', (-1.0, .9, .5), .5, 120)
    g = bpy.data.meshes.new('ground'); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=4.); bm.to_mesh(g); bm.free()
    o = bpy.data.objects.new('ground', g); o.is_shadow_catcher = True; s.collection.objects.link(o); STUDIO.append(o); return o
STUDIO = []; ROOM = []

def room(mode):
    """An oak table against a plaster wall, lit through a window (day) or by the lamp itself (dusk)."""
    s = bpy.context.scene
    def keep(o): s.collection.objects.link(o); ROOM.append(o); return o
    def slab(name, size, c, mat, rz=0., bevel=.002):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        if rz: bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(rz, 3, 'Z'), verts=bm.verts)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(MAT[mat]); o = bpy.data.objects.new(name, me); o.location = c
        if bevel: b = o.modifiers.new('B', 'BEVEL'); b.width = bevel; b.segments = 3; b.harden_normals = True; me.shade_smooth()
        return keep(o)
    top = -.0032
    slab('table', (2.6, 1.5, .04), (0, -.33, top - .02), 'oak', bevel=.003)
    slab('wall', (4., .05, 2.4), (0, .42, top + 1.0), 'plaster', bevel=0)
    # props, left of the lamp: two books and a mug
    slab('book1', (.235, .16, .026), (-.40, .20, top + .013), 'cover1', rz=.18)
    slab('pages1', (.226, .152, .022), (-.402, .198, top + .013), 'paper', rz=.18, bevel=.0005)
    slab('book2', (.21, .145, .022), (-.395, .19, top + .026 + .011), 'cover2', rz=-.10)
    slab('pages2', (.202, .138, .018), (-.397, .188, top + .026 + .011), 'paper', rz=-.10, bevel=.0005)
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=96, radius1=.041, radius2=.044, depth=.092)
    me = bpy.data.meshes.new('mug'); bm.to_mesh(me); bm.free(); me.materials.append(MAT['glaze']); me.shade_smooth()
    mug = keep(bpy.data.objects.new('mug', me)); mug.location = (-.27, .04, top + .046)
    so = mug.modifiers.new('B', 'BEVEL'); so.width = .002; so.segments = 4
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=96, radius1=.037, radius2=.037, depth=.002)
    me = bpy.data.meshes.new('coffee'); bm.to_mesh(me); bm.free(); me.materials.append(MAT['coffee']); me.shade_smooth()
    cof = keep(bpy.data.objects.new('coffee', me)); cof.location = (-.27, .04, top + .084)
    bpy.ops.mesh.primitive_torus_add(major_radius=.026, minor_radius=.0065, major_segments=48, minor_segments=16, location=(-.27 - .046, .04, top + .05), rotation=(math.pi / 2, 0, 0))
    h = bpy.context.active_object; h.data.materials.append(MAT['glaze']); h.data.shade_smooth()
    for c in h.users_collection: c.objects.unlink(h)
    keep(h)
    w = bpy.data.worlds['Studio']; bg = w.node_tree.nodes['Background']
    if mode == 'day':
        bg.inputs[0].default_value = (.62, .70, .86, 1); bg.inputs[1].default_value = .45
        l = bpy.data.lights.new('sun', 'SUN'); l.energy = 4.2; l.angle = math.radians(1.5); l.color = (1, .93, .84)
        sun = keep(bpy.data.objects.new('sun', l)); d = Vector((-1.0, -.55, .62)).normalized(); sun.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        # a window between the sun and the room: its frame and cross bars cast the panes onto the wall and table
        c = Vector((0, 0, .25)) + d * 1.6; u = d.cross(Vector((0, 0, 1))).normalized(); v = u.cross(d).normalized()
        W_, H_, t_ = .55, .75, .03
        def board(a, b, cu, cv):
            bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.); bmesh.ops.scale(bm, vec=(a, b, .02), verts=bm.verts)
            me = bpy.data.meshes.new('gobo'); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('gobo', me)
            o.matrix_world = Matrix.Translation(c + u * cu + v * cv) @ Matrix((u, v, d)).transposed().to_4x4()
            o.visible_camera = False; o.visible_glossy = False; o.visible_diffuse = False; keep(o)
        board(4, 4, -(2 + W_ / 2), 0); board(4, 4, 2 + W_ / 2, 0); board(W_, 4, 0, 2 + H_ / 2); board(W_, 4, 0, -(2 + H_ / 2))
        board(t_, H_, 0, 0); board(W_, t_, 0, .12)
        l2 = bpy.data.lights.new('bounce', 'AREA'); l2.energy = 35; l2.size = 1.6; l2.color = (1, .96, .92)
        o = keep(bpy.data.objects.new('bounce', l2)); o.location = (1.2, -1.0, .45); o.rotation_euler = (Vector((0, 0, .12)) - o.location).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False
    else:
        bg.inputs[0].default_value = (.20, .26, .45, 1); bg.inputs[1].default_value = .05
        l2 = bpy.data.lights.new('window', 'AREA'); l2.energy = 16; l2.size = 1.2; l2.color = (.55, .65, 1.)
        o = keep(bpy.data.objects.new('window', l2)); o.location = (-1.3, -.6, .8); o.rotation_euler = (Vector((0, 0, .1)) - o.location).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False
        for ob in GROUPS['glow']:
            if ob.type == 'LIGHT': ob.data.energy = float(ARGS.get('dusk_inner', '9'))
        MAT['ledwarm'].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = float(ARGS.get('dusk_glow', '900'))
    for o in STUDIO: o.hide_render = True
    bpy.context.scene.render.film_transparent = False

def render_setup(w, h):
    s = bpy.context.scene; s.render.engine = 'CYCLES'; c = s.cycles
    dev = ARGS.get('device', 'METAL')
    if dev != 'CPU':
        p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = dev; p.get_devices()
        for d in p.devices: d.use = d.type == dev
        c.device = 'GPU'
    else: c.device = 'CPU'
    c.samples = int(ARGS.get('spp', '256')); c.use_adaptive_sampling = True; c.adaptive_threshold = .01
    c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.max_bounces = 16; c.transmission_bounces = 16; c.transparent_max_bounces = 32
    c.caustics_reflective = False; c.caustics_refractive = False; c.sample_clamp_indirect = 8.
    r = s.render; r.resolution_x = w; r.resolution_y = h; r.resolution_percentage = int(ARGS.get('pct', '100')); r.film_transparent = True
    r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'; s.view_settings.view_transform = 'AgX'
    for k in ('AgX - Medium High Contrast', 'Medium High Contrast'):
        try: s.view_settings.look = k; break
        except TypeError: pass
    s.view_settings.exposure = float(ARGS.get('ex', '-2.0'))

def visible_corners():
    pts = []
    for o in bpy.context.scene.objects:
        if o.type == 'MESH' and not o.hide_render and o.name != 'ground' and not o.get('cutter') and o not in ROOM:
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    return pts
def frame(cam, direction, lens=85, margin=.06, pts=None):
    s = bpy.context.scene; bpy.context.view_layer.update(); pts = pts or visible_corners()
    lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)]); c = (lo + hi) / 2
    cam.data.lens = lens; d = Vector(direction).normalized(); cam.data.shift_x = cam.data.shift_y = 0
    def fit(D):
        cam.location = c + d * D; cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler(); bpy.context.view_layer.update()
        return [world_to_camera_view(s, cam, p) for p in pts]
    inside = lambda q: all(margin <= v.x <= 1 - margin and margin <= v.y <= 1 - margin and v.z > 0 for v in q)
    lo_d, hi_d = .1, 20.
    for _ in range(40):
        D = (lo_d + hi_d) / 2
        if inside(fit(D)): hi_d = D
        else: lo_d = D
    q = fit(hi_d)
    xs = [v.x for v in q]; ys = [v.y for v in q]; asp = s.render.resolution_x / s.render.resolution_y
    cx, cy = (min(xs) + max(xs)) / 2 - .5, (min(ys) + max(ys)) / 2 - .5
    if asp >= 1: cam.data.shift_x, cam.data.shift_y = cx, cy / asp
    else: cam.data.shift_x, cam.data.shift_y = cx * asp, cy
    for _ in range(30):              # tighten again now that it is centred
        if inside(fit(hi_d * .97)): hi_d *= .97
        else: fit(hi_d); break
    return c

def anchors(cam, groups):
    s = bpy.context.scene; bpy.context.view_layer.update(); out = {}
    for g in groups:
        obs = [o for o in GROUPS.get(g, []) if not o.hide_render and o.type == 'MESH']
        if not obs: continue
        pts = [o.matrix_world @ Vector(c) for o in obs for c in o.bound_box]
        lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
        q = [world_to_camera_view(s, cam, p) for p in pts]; c = world_to_camera_view(s, cam, (lo + hi) / 2)
        out[g] = {'x': round(c.x, 4), 'y': round(1 - c.y, 4), 'left': round(min(v.x for v in q), 4), 'right': round(max(v.x for v in q), 4),
                  'top': round(1 - max(v.y for v in q), 4), 'bottom': round(1 - min(v.y for v in q), 4)}
    return out

def cut(groups, on=True):
    """Take a front-left quarter out of the case so the inside shows."""
    s = bpy.context.scene
    if 'cutter' not in bpy.data.objects:
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.); me = bpy.data.meshes.new('cutter'); bm.to_mesh(me); bm.free()
        k = bpy.data.objects.new('cutter', me); k['cutter'] = True; s.collection.objects.link(k)
        k.scale = (.2, .2, .6); k.location = (-.1 - .0005, -.1 - .0005, .1); k.hide_render = True; k.display_type = 'WIRE'
    k = bpy.data.objects['cutter']
    for g in groups:
        for o in GROUPS[g]:
            m = o.modifiers.get('Cut')
            if on and not m:
                m = o.modifiers.new('Cut', 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.object = k; m.solver = 'EXACT'
            elif not on and m: o.modifiers.remove(m)

def show(groups):
    for g, obs in GROUPS.items():
        for o in obs: o.hide_render = g not in groups

def shoot(name, w, h, cam, direction, lens=85, margin=.06, site=None):
    s = bpy.context.scene; render_setup(w, h)
    if ARGS.get('model', 'home') == 'mini': name = 'mini_' + name
    out = os.path.join(ARGS['dir'], f'{name}.png'); assert not os.path.exists(out), out
    if site:            # a room picture: frame the lamp, set it right of centre, focus on it
        s.render.film_transparent = False; s.view_settings.exposure = float(ARGS.get('ex_' + site['mode'], site['ex']))
        c = frame(cam, direction, lens, site['margin'], pts=visible_corners())
        cam.data.shift_x += site.get('dx', 0.); cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = site.get('f', 4.)
        cam.data.dof.focus_distance = (cam.location - c).length - .05
    else:
        cam.data.dof.use_dof = False; frame(cam, direction, lens, margin)
        bpy.context.view_layer.update(); pts = visible_corners(); GROUND.location.z = min(p.z for p in pts)   # the shadow catcher sits under the lowest thing
    a = anchors(cam, [g for g in GROUPS if any(not o.hide_render for o in GROUPS[g])])
    j = os.path.join(ARGS['dir'], f'{name}.json'); assert not os.path.exists(j), j
    json.dump({'w': w, 'h': h, 'anchors': a}, open(j, 'w'), indent=1)
    s.camera = cam; s.render.filepath = out; t = time.time(); bpy.ops.render.render(write_still=True)
    print('SHOT', out, round(time.time() - t), 's', flush=True)

# ------------------------------------------------------------------ main
bpy.ops.wm.read_factory_settings(use_empty=True)
mats(); build()
for obs in GROUPS.values():
    for o in obs: o['home'] = o.location.copy()
LAMP = bpy.data.objects.new('lamp', None); bpy.context.scene.collection.objects.link(LAMP)
for obs in GROUPS.values():
    for o in obs: o.parent = LAMP          # the whole lamp turns as one, about its own axis
GROUND = studio()
cd = bpy.data.cameras.new('cam'); CAM = bpy.data.objects.new('cam', cd); bpy.context.scene.collection.objects.link(CAM)
os.makedirs(ARGS['dir'], exist_ok=True)
ALL = list(GROUPS)
FRONT = (.55, -1, .42)        # front right, a little above
FRONT_L = (-.8, -1, .62)      # front left, looking into the cut
# what each assembly step puts in, in the order of hardware/README.md
INSTALL = [['feet'], ['sound'], ['button', 'led'], ['computer', 'drive'], ['deck', 'screws'], ['mics', 'glow'], ['dome']]
HOVER = {'feet': (0, 0, -24), 'sound': (0, 0, 32), 'button': (0, 0, 40), 'led': tuple(at(120, 30)), 'computer': (0, 0, 46), 'drive': (0, 0, 46),
         'deck': (0, 0, 40), 'screws': (0, 0, 70), 'mics': (0, 0, 34), 'glow': (0, 0, 22), 'dome': (0, 0, 70)}
for sh in ARGS.get('shot', 'hero').split(','):
    show(ALL); place(); cut(['base', 'deck', 'dome'], False)
    if sh == 'hero':
        shoot('hero', 1600, 2000, CAM, FRONT, 85, .07)
    elif sh == 'exploded':
        place(explode=ALL); shoot('exploded', 1400, 2400, CAM, (.62, -1, .30), 100, .04)
    elif sh == 'inside':
        cut(['base', 'deck', 'dome']); shoot('inside', 1800, 1800, CAM, FRONT_L, 70, .06)
    elif sh == 'back':
        shoot('back', 1600, 2000, CAM, (-.5, 1, .38), 85, .07)
    elif sh == 'under':      # upside down, as in the website's picture: the button and the four slots
        LAMP.rotation_euler = (math.pi, 0, math.radians(-20)); LAMP.location.z = .260
        shoot('under', 1600, 2000, CAM, (.25, -.55, 1), 85, .08)
        LAMP.rotation_euler = (0, 0, 0); LAMP.location.z = 0
    elif sh == 'top':
        show([g for g in ALL if g != 'dome']); shoot('top', 1600, 1600, CAM, (.25, -.35, 1), 70, .06)
    elif sh.startswith('site-'):
        mode, shape = (sh[5:].split('-') + ['wide'])[:2]
        if not ROOM: room(mode)
        LAMP.rotation_euler.z = math.radians(float(ARGS.get('spin', '-60')))   # towers to the sides, the amber light to the front
        if ARGS.get('look') == 'finished' and not LAMP.get('finished'):
            # take the twist-lock towers off the deck (their faces above the deck top, out past the microphone ring) and close the holes
            LAMP['finished'] = True
            for o in GROUPS['deck']:
                bm = bmesh.new(); bm.from_mesh(o.data); top = (DECK_H + .3) * M
                gone = [f for f in bm.faces if f.calc_center_median().z > top and all(math.hypot(v.co.x, v.co.y) > .046 for v in f.verts)]
                bmesh.ops.delete(bm, geom=gone, context='FACES')
                loose = [v for v in bm.verts if not v.link_faces]; bmesh.ops.delete(bm, geom=loose, context='VERTS')
                edge = [e for e in bm.edges if e.is_boundary]; bmesh.ops.holes_fill(bm, edges=edge, sides=0)
                bm.to_mesh(o.data); bm.free(); o.data.update()
            pass
        FIN = ARGS.get('look') == 'finished'
        if FIN:
            for o in GROUPS['screws']: o.hide_render = True
        if shape == 'detail':
            show(ALL)
            if FIN:
                for o in GROUPS['screws']: o.hide_render = True
            bpy.context.view_layer.update()
            pts = [o.matrix_world @ Vector(c) for g in ('led',) for o in GROUPS[g] if o.type == 'MESH' for c in o.bound_box]
            render_setup(2400, 1600); s_ = bpy.context.scene; s_.render.film_transparent = False; s_.view_settings.exposure = float(ARGS.get('ex_' + mode, '-1.2' if mode == 'day' else '-.4'))
            out = os.path.join(ARGS['dir'], f'site_{mode}_detail.png'); assert not os.path.exists(out), out
            c = frame(CAM, (.15, -1, .22), 100, .3, pts=pts); CAM.data.dof.use_dof = True; CAM.data.dof.aperture_fstop = 2.2; CAM.data.dof.focus_distance = (CAM.location - c).length
            s_.camera = CAM; s_.render.filepath = out; t = time.time(); bpy.ops.render.render(write_still=True); print('SHOT', out, round(time.time() - t), 's', flush=True); continue
        size = (2400, 1600) if shape == 'wide' else (1600, 2000)
        shoot(f'site_{mode}_{shape}', *size, CAM, (-.30, -1, .16) if shape == 'wide' else (-.25, -1, .2), 70 if shape == 'wide' else 60,
              site={'mode': mode, 'ex': '-1.2' if mode == 'day' else '-.4', 'margin': .27 if shape == 'wide' else .14, 'dx': -.14 if shape == 'wide' else 0., 'f': 3.2})
    elif sh.startswith('part-'):
        p = sh[5:]
        sets = {'computer': ['computer', 'drive'], 'drive': ['drive'], 'mics': ['mics'], 'glow': ['glow'], 'sound': ['sound'],
                'button': ['button', 'led'], 'case': ['base', 'deck', 'dome'], 'small': ['screws', 'inserts', 'feet']}[p]
        show(sets)
        if p == 'case': place(explode=['deck', 'dome'], k=.55)
        if p == 'computer': place(hover={'drive': (0, 0, -18)})
        if p == 'small': place(explode=['feet'], k=.4)
        if p == 'button': place(hover={'led': tuple(-at(120, 84) + Vector((22, 0, -20)))})
        shoot(f'part_{p}', 1600, 1200, CAM, (.5, -1, .75) if p != 'case' else FRONT, 85, .1)
    elif sh.startswith('step'):
        n = int(sh[4:]); have = ['base', 'inserts'] + [g for s in INSTALL[:n] for g in s]; new = INSTALL[n - 1]
        if n == 1:       # step 1 also fits the drive to the computer, on the table
            have += ['computer', 'drive']; hov = {'feet': HOVER['feet'], 'computer': (0, 0, 110), 'drive': (0, 0, 86)}
        else: hov = {g: HOVER[g] for g in new}
        show(set(have)); place(hover=hov)
        cut(['base', 'deck'] if n < 7 else []); shoot(f'step{n}', 1500, 1500, CAM, FRONT_L, 70, .06)
print('DONE', flush=True)
