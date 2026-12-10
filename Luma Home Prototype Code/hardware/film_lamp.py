# Luma lamp, a short film made in Blender from the real printed case: the lamp turns, bursts into shards, the shards and
# the parts hang in the air, then the shards fly back together into the case's parts and the parts slam together into the
# lamp, which glows. Everything is the real geometry (hardware/stl) and the bought parts drawn to their makers' sizes, lit
# like the product pictures; nothing is generated. Frames come out as transparent PNGs with a soft shadow, to lay on any
# background (the website's light grey) and encode.
#
#   Blender -b --factory-startup --python-exit-code 3 -P film_lamp.py -- dir=OUT spp=64 res=1920x1080 [pct=100]
#           [device=CPU|METAL] [frames=1-270] [stl=DIR]
# License: MIT.
import bpy, bmesh, math, os, random, sys
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
_argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
_args = dict(a.split('=', 1) for a in _argv if '=' in a)
OUT = _args['dir']; assert not os.path.exists(os.path.join(OUT, 'frames')) or _args.get('frames'), 'frames already there'
sys.argv = [sys.argv[0], '--'] + _argv + ['shot=none']
_g = {'__file__': os.path.join(HERE, 'render_lamp.py'), '__name__': 'lamp'}
exec(compile(open(_g['__file__']).read(), _g['__file__'], 'exec'), _g)      # builds the lamp, the studio and the camera
globals().update({k: v for k, v in _g.items() if not k.startswith('__')})

FPS, END = 30, 270
BURST, HANG, BACK = 40, 112, 150          # the shards fly out, hang, and are back together by BACK
rng = random.Random(7)
s = bpy.context.scene; s.frame_start, s.frame_end = 1, END; s.render.fps = FPS
for o in [o for obs in GROUPS.values() for o in obs]: o.location = Vector(o['home'])

# ------------------------------------------------------------------ shards (a Voronoi cut of the printed parts)
def sample(bm, n):
    tri = [f for f in bm.faces]; w = [f.calc_area() for f in tri]; out = []
    for f in rng.choices(tri, weights=w, k=n):
        a, b, c = (v.co for v in f.verts[:3]); u, v = rng.random(), rng.random()
        if u + v > 1: u, v = 1 - u, 1 - v
        out.append(a + (b - a) * u + (c - a) * v)
    return out

CRACK = bpy.data.materials.new('Crack, inside the glass'); CRACK.use_nodes = True
_t = CRACK.node_tree; _t.nodes.remove(_t.nodes['Principled BSDF'])
_t.links.new(_t.nodes.new('ShaderNodeBsdfTransparent').outputs[0], _t.nodes['Material Output'].inputs[0])

def shatter(o, n, glass=False):
    """Cut a part into n pieces. On the frosted glass the new crack faces are see-through, so the pieces put back together
    look exactly like the whole dome (two crack faces inside frosted plastic would scatter light and show as blotches)."""
    bm0 = bmesh.new(); bm0.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm0, verts=bm0.verts, dist=1e-7); bmesh.ops.triangulate(bm0, faces=bm0.faces)
    orig = bm0.faces.layers.int.new('orig')
    for f in bm0.faces: f[orig] = 1
    seeds = sample(bm0, n); shards = []
    for i, si in enumerate(seeds):
        bm = bm0.copy()
        near = sorted((sj for j, sj in enumerate(seeds) if j != i), key=lambda p: (p - si).length)   # every other cell: no overlaps
        for sj in near:
            nrm = (sj - si).normalized()
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(si + sj) / 2, plane_no=nrm, clear_outer=True)
            edges = [e for e in bm.edges if e.is_boundary]
            if edges:
                lay = bm.faces.layers.int['orig']
                for f in bmesh.ops.holes_fill(bm, edges=edges, sides=0)['faces']: f[lay] = 0   # a crack face
            if not bm.faces: break
        if len(bm.faces) < 4: bm.free(); continue
        bmesh.ops.triangulate(bm, faces=bm.faces)
        lay = bm.faces.layers.int['orig']
        if glass:
            for f in bm.faces:
                if not f[lay]: f.material_index = 1
        c = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
        bmesh.ops.translate(bm, vec=-c, verts=bm.verts)
        me = bpy.data.meshes.new(f'{o.name} shard{i}'); bm.to_mesh(me); bm.free()
        for m in o.data.materials: me.materials.append(m)
        if glass: me.materials.append(CRACK)
        me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(30))
        sh = bpy.data.objects.new(me.name, me); s.collection.objects.link(sh); sh.parent = LAMP
        sh['home'] = Vector(o['home']) + c; sh['from'] = o['grp']; shards.append(sh)
    bm0.free(); return shards

# the finished look: the moulded lamp has no twist-lock towers to see through the dome, and the deck's screws are hidden
for o in GROUPS['deck']:
    bm = bmesh.new(); bm.from_mesh(o.data); top = (DECK_H + .3) * M
    gone = [f for f in bm.faces if f.calc_center_median().z > top and all(math.hypot(v.co.x, v.co.y) > .046 for v in f.verts)]
    bmesh.ops.delete(bm, geom=gone, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bm.to_mesh(o.data); bm.free(); o.data.update()
for o in GROUPS['screws']: o.hide_render = True

SHARDS = []
for g, n in (('dome', 110), ('base', 48), ('deck', 24)):
    for o in GROUPS[g]: SHARDS += shatter(o, n, glass=(g == 'dome'))
print('shards', len(SHARDS), flush=True)

# ------------------------------------------------------------------ where everything goes (mm)
LIFT = {'base': (0, 0, 0), 'feet': (0, 0, 0), 'button': (0, 0, 0), 'inserts': (0, 0, 34), 'drive': (0, 0, 62), 'computer': (0, 0, 96),
        'sound': (0, -46, 70), 'led': tuple(at(120, 58, 42)), 'deck': (0, 0, 156), 'screws': (0, 0, 206), 'glow': (0, 0, 190), 'mics': (0, 0, 232),
        'dome': (0, 0, 282)}
CENTRE = Vector((0, 0, .13))
def burst_of(sh):
    h = Vector(sh['home']); d = h - CENTRE; d.z = abs(d.z) * .5 + .12 * d.length; d.normalize()
    out = d * rng.uniform(.10, .24) + Vector((rng.gauss(0, .02), rng.gauss(0, .02), rng.uniform(.0, .05)))
    out += Vector(LIFT[sh['from']]) * M * .8
    if h.z + out.z < .006: out.z = .006 - h.z + rng.uniform(0, .02)
    return out

def key(o, f, loc=None, rot=None, interp=None, easing=None):
    if loc is not None: o.location = loc; o.keyframe_insert('location', frame=f)
    if rot is not None: o.rotation_euler = rot; o.keyframe_insert('rotation_euler', frame=f)
    if interp and o.animation_data and o.animation_data.action:
        for fc in _curves(o):
            for kp in fc.keyframe_points:
                if int(round(kp.co.x)) == f: kp.interpolation = interp; kp.easing = easing or 'AUTO'

def _curves(o):
    a = o.animation_data.action
    if hasattr(a, 'fcurves'): return a.fcurves
    out = []                                   # Blender 5: an action's curves live in its layers and slots
    for layer in a.layers:
        for strip in layer.strips:
            for bag in strip.channelbags: out += list(bag.fcurves)
    return out

def visible(o, f, on):
    o.hide_render = not on; o.keyframe_insert('hide_render', frame=f)

# the shards: hidden until the burst, out fast and drifting, back with a rush, gone when the whole part takes their place
for sh in SHARDS:
    h = Vector(sh['home']); out = burst_of(sh); spin = Euler([rng.uniform(-2.4, 2.4) for _ in range(3)])
    drift = Euler([a * .25 for a in spin]); part = h + Vector(LIFT[sh['from']]) * M
    visible(sh, 1, False); visible(sh, BURST, True); visible(sh, BACK + 1, False)
    key(sh, BURST, h, Euler((0, 0, 0)), 'EXPO', 'EASE_OUT')
    key(sh, HANG, h + out, spin, 'QUART', 'EASE_IN')
    key(sh, BACK - rng.randint(4, 9), part, Euler((0, 0, 0)))     # every piece is home and still before the whole part takes over
    key(sh, BACK, part, Euler((0, 0, 0)))

# the whole printed parts: gone at the burst, back where their shards meet, then down into place
SHATTERED = ('dome', 'base', 'deck')
for g in SHATTERED:
    for o in GROUPS[g]:
        visible(o, 1, True); visible(o, BURST, False); visible(o, BACK + 1, True)

LAND = {'base': 160, 'feet': 160, 'button': 160, 'inserts': 168, 'drive': 174, 'computer': 176, 'sound': 178, 'led': 182,
        'deck': 188, 'screws': 194, 'glow': 197, 'mics': 202, 'dome': 214}
for g, obs in GROUPS.items():
    off = Vector(LIFT.get(g, (0, 0, 0))) * M; t1 = LAND.get(g, 200); t0 = t1 - 16
    for o in obs:
        h = Vector(o['home'])
        if g not in SHATTERED:
            key(o, BURST, h, interp='EXPO', easing='EASE_OUT'); key(o, BURST + 34, h + off * .92); key(o, HANG, h + off)
        else:                                     # hidden while it's shards; it comes back where they meet
            key(o, 1, h); key(o, BURST, h, interp='CONSTANT'); key(o, BACK, h + off, interp='CONSTANT')
        key(o, t0, h + off, interp='QUART', easing='EASE_IN')
        key(o, t1, h, interp='SINE', easing='EASE_OUT')
        if off.length > 0:                        # it lands, and gives a little
            key(o, t1 + 3, h + Vector((0, 0, .0012)), interp='SINE', easing='EASE_IN_OUT'); key(o, t1 + 7, h)

# ------------------------------------------------------------------ the lamp turns; the glow comes up at the end
LAMP.rotation_euler = (0, 0, math.radians(-30)); LAMP.keyframe_insert('rotation_euler', frame=1)
LAMP.rotation_euler = (0, 0, math.radians(40)); LAMP.keyframe_insert('rotation_euler', frame=END)
for fc in _curves(LAMP):
    for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
em = MAT['ledwarm'].node_tree.nodes['Principled BSDF'].inputs['Emission Strength']; base_em = em.default_value
for f, v in ((1, base_em), (214, base_em * .6), (232, base_em * 1.5), (END, base_em * 1.5)):
    em.default_value = v; em.keyframe_insert('default_value', frame=f)
inside = [o for o in GROUPS['glow'] if o.type == 'LIGHT']
for l in inside:
    e0 = l.data.energy
    for f, v in ((1, e0), (214, e0 * .6), (232, e0 * 1.8), (END, e0 * 1.8)):
        l.data.energy = v; l.data.keyframe_insert('energy', frame=f)

# ------------------------------------------------------------------ camera: close on the lamp, wide for the burst, close again
W, H = (int(v) for v in _args.get('res', '1920x1080').split('x'))
render_setup(W, H); s.render.film_transparent = True
s.render.use_motion_blur = True; s.render.motion_blur_shutter = .5
GROUND.location.z = -.0034
DIR, LENS = (.62, -1, .30), 70
def corners():
    bpy.context.view_layer.update()
    return [o.matrix_world @ Vector(c) for o in s.objects if o.type == 'MESH' and not o.hide_render and o.name != 'ground' and not o.get('cutter') for c in o.bound_box]
s.frame_set(1); close = (frame(CAM, DIR, LENS, .12), CAM.location.copy(), CAM.data.shift_x, CAM.data.shift_y)
wide_pts = []
for f in (HANG - 20, HANG, BACK + 2):
    s.frame_set(f); wide_pts += corners()
frame(CAM, DIR, LENS, .05, pts=wide_pts); wide = (CAM.location.copy(), CAM.data.shift_x, CAM.data.shift_y)
def cam_key(f, loc, sx, sy, interp='SINE', easing='EASE_IN_OUT'):
    CAM.location = loc; CAM.data.shift_x = sx; CAM.data.shift_y = sy
    CAM.keyframe_insert('location', frame=f); CAM.data.keyframe_insert('shift_x', frame=f); CAM.data.keyframe_insert('shift_y', frame=f)
    for o in (CAM, CAM.data):
        if o.animation_data:
            for fc in _curves(o):
                for kp in fc.keyframe_points:
                    if int(round(kp.co.x)) == f: kp.interpolation = interp; kp.easing = easing
c0, l0, sx0, sy0 = close; lw, sxw, syw = wide
d = (l0 - c0)
cam_key(1, c0 + d * 1.06, sx0, sy0); cam_key(BURST - 2, l0, sx0, sy0)
cam_key(BURST + 22, lw, sxw, syw); cam_key(206, lw, sxw, syw)
cam_key(240, l0, sx0, sy0); cam_key(END, c0 + d * .95, sx0, sy0)
s.camera = CAM; CAM.data.dof.use_dof = False

# ------------------------------------------------------------------ render the frames
a, b = (int(v) for v in _args.get('frames', f'1-{END}').split('-'))
os.makedirs(os.path.join(OUT, 'frames'), exist_ok=True)
for f in ([int(v) for v in _args['pick'].split(',')] if 'pick' in _args else range(a, b + 1)):
    out = os.path.join(OUT, 'frames', f'{f:04d}.png')
    if os.path.exists(out): continue
    s.frame_set(f); s.render.filepath = out; bpy.ops.render.render(write_still=True); print('FRAME', f, flush=True)
print('FILM DONE', flush=True)
