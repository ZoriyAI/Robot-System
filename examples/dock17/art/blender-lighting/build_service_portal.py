"""Author the Dock-17 service portal and bake its real Cycles light on the deck."""

from pathlib import Path
import sys

import bpy
from mathutils import Vector


out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.render.threads_mode = "FIXED"
scene.render.threads = 6
scene.cycles.device = "CPU"
scene.cycles.samples = 24
scene.view_settings.view_transform = "Standard"
scene.world = bpy.data.worlds.new("Orbital shadow")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0

def surface(name, color, metal, rough, emission=0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    node = material.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value = (*color, 1)
    node.inputs["Metallic"].default_value = metal
    node.inputs["Roughness"].default_value = rough
    if emission:
        node.inputs["Emission Color"].default_value = (*color, 1)
        node.inputs["Emission Strength"].default_value = emission
    return material

frame = surface("Portal frame · graphite", (.047, .065, .086), .64, .43)
plates = surface("Portal shoulders · anodised alloy", (.17, .20, .24), .54, .46)
lamp = surface("Portal lamp diffuser", (.96, .83, .62), .04, .34, 2.2)
batches = {mat: [] for mat in (frame, plates, lamp)}

def box(name, location, size, mat, tilt=0, chamfer=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    part = bpy.context.object
    part.name, part.dimensions = name, size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if chamfer:
        modifier = part.modifiers.new("Machined edges", "BEVEL")
        modifier.width, modifier.segments = chamfer, 1
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    part.rotation_euler.y = tilt
    part.data.materials.append(mat)
    batches[mat].append(part)

for side in (-1, 1):
    x = side * 8.85
    box("Anchored foot", (x, 0, .31), (1.50, 3.0, .62), frame)
    box("Outside load column", (x, 0, 3.45), (.82, 1.48, 6.30), frame, chamfer=.08)
    box("Machined shoulder", (side*7.95, 0, 7.05), (1.18, 1.68, 2.85), plates,
        tilt=-side*.68, chamfer=.12)
    box("Vertical approach light", (side*8.40, .75, 3.3), (.16, .14, 3.78), lamp, tilt=side*.027)
box("Recessed upper beam", (0, .10, 8.47), (15.7, 2.10, .86), frame, chamfer=.11)
box("Alloy front lip", (0, .99, 8.23), (15.0, .23, .39), plates)
box("Front light bar port", (-3.85, 1.115, 8.19), (6.16, .08, .13), lamp)
box("Front light bar starboard", (3.85, 1.115, 8.19), (6.16, .08, .13), lamp)
box("Port underside diffuser", (-3.30, -.23, 8.02), (4.90, 1.08, .08), lamp)
box("Starboard underside diffuser", (3.30, -.23, 8.02), (4.90, 1.08, .08), lamp)
box("Cross beam spine", (0, -.24, 8.02), (.94, 1.27, .29), frame)

export_parts = []
for mat, parts in batches.items():
    bpy.ops.object.select_all(action="DESELECT")
    for piece in parts:
        piece.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    joined = bpy.context.object
    joined.name = mat.name
    export_parts.append(joined)

# The moving light in Three.js uses the same physical aiming points.
key_position = Vector((-.9, -.28, 7.89))
key_target = Vector((.35, -2.60, .05))
for name, position in (("LightOrigin", key_position), ("LightAim", key_target)):
    empty = bpy.data.objects.new(name, None)
    scene.collection.objects.link(empty)
    empty.location = position
    export_parts.append(empty)
bpy.ops.object.select_all(action="DESELECT")
for obj in export_parts:
    obj.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out / "service-portal.glb"), export_format="GLB",
                         use_selection=True, export_animations=False)

deck = surface("Neutral light capture surface", (1, 1, 1), 0, .8)
bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0, 0))
floor = bpy.context.object
floor.name, floor.scale = "Irradiance receiver · 14 × 30 m", (7, 15, 1)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
floor.data.materials.append(deck)
key = bpy.data.lights.new("Ceiling practical · soft white bake", "AREA")
key.shape, key.size, key.size_y, key.energy = "RECTANGLE", 5.7, 1.4, 3100
fixture = bpy.data.objects.new(key.name, key)
scene.collection.objects.link(fixture)
fixture.location = key_position
fixture.rotation_euler = (key_target - key_position).to_track_quat("-Z", "Y").to_euler()

image = bpy.data.images.new("service-portal-diffuse", 128, 256, alpha=False)
image.colorspace_settings.name = "sRGB"
target = deck.node_tree.nodes.new("ShaderNodeTexImage")
target.image = image
deck.node_tree.nodes.active = target
scene.render.bake.use_pass_direct = True
scene.render.bake.use_pass_indirect = True
scene.render.bake.use_pass_color = False
bpy.ops.object.bake(type="DIFFUSE", use_clear=True, margin=0)
image.filepath_raw = str(out / "service-portal-diffuse.png")
image.file_format = "PNG"
image.save()
image.pack()
bpy.ops.wm.save_as_mainfile(filepath=str(out / "service-portal.blend"))
