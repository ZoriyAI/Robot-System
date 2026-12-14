"""Bake original repeating deck and ceramic materials with Cycles CPU.

Usage: blender -b --factory-startup --python-exit-code 1 --python generate.py -- /new/output-dir
The output directory must not already exist.
"""
import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

if '--' not in sys.argv or len(sys.argv[sys.argv.index('--') + 1:]) != 1:
    raise SystemExit('Pass a new output directory after --')
OUT = Path(sys.argv[-1]).resolve()
OUT.mkdir(parents=True, exist_ok=False)
t0 = time.monotonic()
scene = bpy.data.scenes.new('Dock17 original Blender material proof')
bpy.context.window.scene = scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 16
scene.cycles.seed = 17
scene.render.threads_mode = 'FIXED'
scene.render.threads = 8
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.view_settings.exposure = 0
scene.view_settings.gamma = 1
# All harmonics use integer UV frequencies so matching edges are periodic.
SPECS = [
    dict(
        name='graphite-deck-albedo',
        mean=216.2,
        amplitude=6.4,
        metal=0.62,
        rough=0.54,
        tint=(0.038, 0.058, 0.071),
        harmonics=[(3, 17, 0.27, 0.3), (31, 7, 0.2, 1.2), (5, 43, 0.18, 2.7),
                   (73, 2, 0.15, 2.1), (17, 29, 0.2, 0.7)],
    ),
    dict(
        name='warm-ceramic-albedo',
        mean=231.3,
        amplitude=2.4,
        metal=0.16,
        rough=0.62,
        tint=(0.56, 0.51, 0.43),
        harmonics=[(3, 5, 0.3, 0.6), (13, 7, 0.24, 1.6), (17, 31, 0.2, 2.4), (43, 19, 0.26, 1.1)],
    ),
]

def srgb_to_linear(value):
    channel = value / 255
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4

def node(tree, kind, name):
    n = tree.nodes.new(kind)
    n.name = name
    return n

def mathnode(t, op, a, b=None):
    n = node(t, 'ShaderNodeMath', op)
    n.operation = op
    for i, v in enumerate([a, b]):
        if v is None:
            continue
        if isinstance(v, (float, int)):
            n.inputs[i].default_value = v
        else:
            t.links.new(v, n.inputs[i])
    return n.outputs[0]

def material(spec):
    m = bpy.data.materials.new(spec['name'] + ' original periodic')
    m.use_nodes = True
    t = m.node_tree
    uv = node(t, 'ShaderNodeTexCoord', 'Unit UV')
    sep = node(t, 'ShaderNodeSeparateXYZ', 'UV axes')
    t.links.new(uv.outputs['UV'], sep.inputs[0])
    total = None
    for u, v, w, p in spec['harmonics']:
        phase = mathnode(t, 'ADD', mathnode(t, 'MULTIPLY', sep.outputs['X'], u * 2 * math.pi), mathnode(t, 'MULTIPLY', sep.outputs['Y'], v * 2 * math.pi))
        term = mathnode(t, 'MULTIPLY', mathnode(t, 'SINE', mathnode(t, 'ADD', phase, p)), w)
        total = term if total is None else mathnode(t, 'ADD', total, term)
    fac = mathnode(t, 'MULTIPLY_ADD', total, 0.5)
    fac.node.inputs[2].default_value = 0.5
    ramp = node(t, 'ShaderNodeValToRGB', 'Neutral albedo modulation (linear ramp)')
    ramp.color_ramp.interpolation = 'LINEAR'
    for e, c in zip(ramp.color_ramp.elements, [spec['mean'] - spec['amplitude'], spec['mean'] + spec['amplitude']]):
        luminance = srgb_to_linear(c)
        e.color = (luminance, luminance, luminance, 1)
    t.links.new(fac, ramp.inputs[0])
    color = ramp.outputs['Color']
    emit = node(t, 'ShaderNodeEmission', 'Color-only bake path')
    t.links.new(color, emit.inputs['Color'])
    out = t.nodes.get('Material Output')
    t.links.new(emit.outputs[0], out.inputs[0])
    image = bpy.data.images.new(spec['name'] + ' sRGB baked 256', width=256, height=256, alpha=False)
    image.colorspace_settings.name = 'sRGB'
    target = node(t, 'ShaderNodeTexImage', 'Cycles baked target')
    target.image = image
    t.nodes.active = target
    return (m, image, out, color)
records = []
for i, s in enumerate(SPECS):
    bpy.ops.mesh.primitive_plane_add(size=2)
    plane = bpy.context.object
    plane.name = s['name'] + ' unit UV bake'
    m, image, out, color = material(s)
    plane.data.materials.append(m)
    uv = [tuple(v.uv) for v in plane.data.uv_layers.active.data]
    assert all((0 <= c <= 1 for v in uv for c in v))
    bpy.ops.object.bake(type='EMIT', use_clear=True, margin=0)
    image.filepath_raw = str(OUT / (s['name'] + '.png'))
    image.file_format = 'PNG'
    image.save()
    t = m.node_tree
    tex = node(t, 'ShaderNodeTexImage', 'Actual saved bake for preview')
    tex.image = image
    mix = node(t, 'ShaderNodeMixRGB', 'Authored representative material tint')
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = 1
    mix.inputs[2].default_value = (*s['tint'], 1)
    t.links.new(tex.outputs['Color'], mix.inputs[1])
    p = t.nodes.get('Principled BSDF')
    t.links.new(mix.outputs[0], p.inputs['Base Color'])
    p.inputs['Metallic'].default_value = s['metal']
    p.inputs['Roughness'].default_value = s['rough']
    t.links.new(p.outputs[0], out.inputs[0])
    plane.location = (i * 3 - 1.5, 0, 0)
    plane.scale = (1.4, 2.2, 1)
    for loop in plane.data.uv_layers.active.data:
        loop.uv *= 3
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, radius=0.66, location=(i * 3 - 1.5, 0.3, 0.68))
    ball = bpy.context.object
    ball.name = s['name'] + ' material sphere'
    ball.data.materials.append(m)
    for poly in ball.data.polygons:
        poly.use_smooth = True
    bpy.ops.object.select_all(action='DESELECT')
    records.append(dict(name=s['name'], bake='EMIT', size=[256, 256], neutral_srgb_mean_target=s['mean'], procedural=s))
world = bpy.data.worlds.new('restrained neutral studio')
scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.1, 0.12, 0.15, 1)
world.node_tree.nodes['Background'].inputs[1].default_value = 0.4
for name, pos, col, power, size in [('neutral key', (-3, -3, 7), (1, 0.94, 0.86), 850, 6), ('cool fill', (4, 2, 5), (0.75, 0.86, 1), 350, 5)]:
    d = bpy.data.lights.new(name, 'AREA')
    d.energy = power
    d.color = col
    d.shape = 'DISK'
    d.size = size
    o = bpy.data.objects.new(name, d)
    scene.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = (Vector((0, 0, 0)) - o.location).to_track_quat('-Z', 'Y').to_euler()
d = bpy.data.cameras.new('material proof camera')
cam = bpy.data.objects.new('material proof camera', d)
scene.collection.objects.link(cam)
cam.location = (0, -7, 8)
cam.rotation_euler = (Vector((0, 0, 0)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
d.type = 'ORTHO'
d.ortho_scale = 7.8
scene.camera = cam
scene.render.resolution_x = 720
scene.render.resolution_y = 540
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = str(OUT / 'blender-preview.png')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'materials-proof.blend'))
(OUT / 'bake-receipt.json').write_text(json.dumps(dict(blender=bpy.app.version_string, engine='CYCLES', device='CPU', samples=16, records=records, bake_elapsed_seconds=time.monotonic() - t0, scope='Original Blender procedural materials. EMIT bakes exclude light/shadows. Preview uses actual bake and representative tints, not exact runtime scene.'), indent=2))
print('BAKES_READY', flush=True)
bpy.ops.render.render(write_still=True)
print('PREVIEW_READY', time.monotonic() - t0, flush=True)
