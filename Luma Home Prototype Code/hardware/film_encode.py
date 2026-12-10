# Lays the film's transparent frames (from film_lamp.py) on one flat colour and writes an MP4, with nothing but Blender.
#
#   Blender -b --factory-startup --python-exit-code 3 -P film_encode.py -- frames=DIR out=FILE.mp4 [bg=f6f6f6] [fps=30]
# License: MIT.
import bpy, os, sys

A = dict(a.split('=', 1) for a in (sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []) if '=' in a)
FR, OUT = A['frames'], A['out']; assert not os.path.exists(OUT), OUT
names = sorted(n for n in os.listdir(FR) if n.endswith('.png'))
assert names, 'no frames'
bg = A.get('bg', 'f6f6f6'); rgb = [int(bg[i:i + 2], 16) / 255 for i in (0, 2, 4)]

s = bpy.context.scene
img = bpy.data.images.load(os.path.join(FR, names[0])); w, h = img.size; bpy.data.images.remove(img)
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
s.render.fps = int(A.get('fps', '30')); s.frame_start, s.frame_end = 1, len(names)
s.view_settings.view_transform = 'Standard'; s.view_settings.look = 'None'
se = s.sequence_editor_create()
strips = se.strips if hasattr(se, 'strips') else se.sequences
col = strips.new_effect('paper', type='COLOR', channel=1, frame_start=1, length=len(names)); col.color = rgb
pic = strips.new_image('lamp', os.path.join(FR, names[0]), channel=2, frame_start=1)
for n in names[1:]: pic.elements.append(n)
pic.blend_type = 'ALPHA_OVER'
im = s.render.image_settings
if hasattr(im, 'media_type'): im.media_type = 'VIDEO'
im.file_format = 'FFMPEG'
f = s.render.ffmpeg; f.format = 'MPEG4'; f.codec = 'H264'; f.constant_rate_factor = 'HIGH'; f.ffmpeg_preset = 'GOOD'
f.audio_codec = 'NONE'
s.render.use_sequencer = True; s.render.filepath = OUT
bpy.ops.render.render(animation=True)
print('ENCODED', OUT, flush=True)
