"""Render the Iskra's soft near-field shadow to a transparent ground decal."""
from pathlib import Path
import sys

import bpy


def bake(bike_path, output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=str(bike_path))
    bike_parts = [obj for obj in scene.objects if obj.type == "MESH"]

    shell = bpy.data.materials.new("Opaque shadow proxy")
    for part in bike_parts:
        # The surface composition has no bearing on occlusion. Make the proxy opaque.
        part.data.materials.clear()
        part.data.materials.append(shell)
        part.visible_camera = False
    for obj in tuple(scene.objects):
        if obj.parent is None:
            obj.location.z += .30

    bpy.ops.mesh.primitive_plane_add(size=10)
    catcher = bpy.context.object
    catcher.name = "Contact shadow receiver"
    catcher.is_shadow_catcher = True

    bpy.ops.object.light_add(type="AREA", location=(0, 0, 4))
    light = bpy.context.object
    light.name = "Near-field diffuse sky"
    light.data.energy = 450
    light.data.shape = "DISK"
    light.data.size = 3.7

    bpy.ops.object.camera_add(location=(0, 0, 10))
    camera = bpy.context.object
    camera.rotation_euler = (0, 0, 0)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 6.8
    scene.camera = camera

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 10
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = 160
    scene.render.resolution_percentage = 100
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(output / "iskra-contact.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "iskra-contact.blend"))
    bpy.ops.render.render(write_still=True)


args = sys.argv[sys.argv.index("--") + 1 :]
bake(Path(args[0]).resolve(), Path(args[1]).resolve())
