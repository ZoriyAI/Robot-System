"""Render Iskra as the Dock-17 Home Screen icon in Blender."""

from pathlib import Path
import sys

import bpy
from mathutils import Vector


root = Path(__file__).resolve().parents[1]
destination = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
destination.mkdir(parents=True, exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.render.threads_mode = "FIXED"
scene.render.threads = 6
scene.cycles.device = "CPU"
scene.cycles.samples = 12
scene.view_settings.view_transform = "AgX"

bpy.ops.import_scene.gltf(filepath=str(root / "models" / "iskra-01-r2-baked.glb"))
meshes = [obj for obj in scene.objects if obj.type == "MESH"]
points = [obj.matrix_world @ Vector(point) for obj in meshes for point in obj.bound_box]
minimum = Vector(min(point[i] for point in points) for i in range(3))
maximum = Vector(max(point[i] for point in points) for i in range(3))
center = (minimum + maximum) / 2

world = bpy.data.worlds.new("Orbital navy")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (.015, .030, .059, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = .65
scene.world = world

def face_target(obj):
    obj.rotation_euler = (center - obj.location).to_track_quat("-Z", "Y").to_euler()

for name, offset, strength, tint in (
    ("Warm key", (-3, -4, 5), 1000, (1, .82, .63)),
    ("Cyan rim", (4, 3, 3), 1300, (.23, .79, 1)),
    ("Cool fill", (-1, 3, 6), 450, (.57, .77, 1)),
):
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.energy, lamp.color, lamp.size = strength, tint, 4
    source = bpy.data.objects.new(name, lamp)
    scene.collection.objects.link(source)
    source.location = center + Vector(offset)
    face_target(source)

camera = bpy.data.cameras.new("Iskra icon camera")
camera.type = "ORTHO"
view = bpy.data.objects.new("Iskra icon camera", camera)
scene.collection.objects.link(view)
view.location = center + Vector((3.4, -5, 7.8))
face_target(view)
scene.camera = view
bpy.context.view_layer.update()
camera_space = [view.matrix_world.inverted() @ point for point in points]
camera.ortho_scale = 2.6 * max(max(abs(v.x), abs(v.y)) for v in camera_space)

scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.compression = 90
for size in (180, 192, 512):
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(destination / f"icon-{size}.png")
    bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(destination / "dock17-app-icon.blend"))
