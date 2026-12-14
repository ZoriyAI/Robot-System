"""Bake the original deck-edge light falloff with Blender Cycles."""

from pathlib import Path
import sys

import bpy


destination = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
destination.mkdir(parents=True, exist_ok=False)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.render.threads_mode = "FIXED"
scene.render.threads = 4
scene.cycles.device = "CPU"
scene.cycles.samples = 8
scene.view_settings.view_transform = "Standard"

bpy.ops.mesh.primitive_plane_add(size=2)
plane = bpy.context.object
plane.name = "Deck edge spill bake"
material = bpy.data.materials.new("Runway reflector falloff")
material.use_nodes = True
plane.data.materials.append(material)
nodes, links = material.node_tree.nodes, material.node_tree.links
nodes.clear()

coordinates = nodes.new("ShaderNodeTexCoord")
distance = nodes.new("ShaderNodeVectorMath")
distance.operation = "DISTANCE"
distance.inputs[1].default_value = (.5, .5, 0)
links.new(coordinates.outputs["UV"], distance.inputs[0])
ramp = nodes.new("ShaderNodeValToRGB")
ramp.label = "Core, feathered penumbra, black outside"
ramp.color_ramp.interpolation = "EASE"
for index, (position, level) in enumerate(((0, 1), (.12, .45), (.30, .095), (.47, 0))):
    if index == 0:
        element = ramp.color_ramp.elements[0]
    elif index == 3:
        element = ramp.color_ramp.elements[-1]
    else:
        element = ramp.color_ramp.elements.new(position)
    element.position = position
    element.color = (level, level, level, 1)
links.new(distance.outputs["Value"], ramp.inputs["Fac"])
emission = nodes.new("ShaderNodeEmission")
links.new(ramp.outputs["Color"], emission.inputs["Color"])
output = nodes.new("ShaderNodeOutputMaterial")
links.new(emission.outputs[0], output.inputs["Surface"])

image = bpy.data.images.new("runway-pool", width=128, height=128, alpha=False)
image.colorspace_settings.name = "sRGB"
bake_target = nodes.new("ShaderNodeTexImage")
bake_target.image = image
nodes.active = bake_target
bpy.ops.object.bake(type="EMIT", use_clear=True, margin=0)
image.filepath_raw = str(destination / "runway-pool.png")
image.file_format = "PNG"
image.save()
image.pack()
bpy.ops.wm.save_as_mainfile(filepath=str(destination / "runway-pool.blend"))
