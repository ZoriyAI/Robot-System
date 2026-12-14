"""Bake an original orbital nebula with a feathered edge in Blender Cycles."""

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
plane.name = "Orbital nebula UV bake"
material = bpy.data.materials.new("Orbital filaments and soft dust")
material.use_nodes = True
plane.data.materials.append(material)
nodes, links = material.node_tree.nodes, material.node_tree.links
nodes.clear()
uv = nodes.new("ShaderNodeTexCoord").outputs["UV"]

def ramp(source, stops):
    node = nodes.new("ShaderNodeValToRGB")
    node.color_ramp.interpolation = "EASE"
    for i, (position, value) in enumerate(stops):
        if i == 0:
            element = node.color_ramp.elements[0]
        elif i == len(stops)-1:
            element = node.color_ramp.elements[-1]
        else:
            element = node.color_ramp.elements.new(position)
        element.position, element.color = position, (*value, 1)
    links.new(source, node.inputs["Fac"])
    return node.outputs["Color"]

stretched = nodes.new("ShaderNodeVectorMath")
stretched.operation = "MULTIPLY"
stretched.inputs[1].default_value = (1.25, 3.1, 1)
links.new(uv, stretched.inputs[0])
noise = nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 3.1
noise.inputs["Detail"].default_value = 7
noise.inputs["Roughness"].default_value = .62
noise.inputs["Distortion"].default_value = .37
links.new(stretched.outputs[0], noise.inputs["Vector"])
filaments = ramp(noise.outputs["Fac"], [
    (.24, (.0, .0, .0)), (.45, (.009, .020, .052)),
    (.59, (.055, .105, .162)), (.81, (.26, .165, .25)),
])
distance = nodes.new("ShaderNodeVectorMath")
distance.operation = "DISTANCE"
distance.inputs[1].default_value = (.5, .5, 0)
links.new(uv, distance.inputs[0])
edge = ramp(distance.outputs["Value"], [
    (0, (1, 1, 1)), (.27, (.55, .55, .55)), (.495, (0, 0, 0)),
])
blend = nodes.new("ShaderNodeMixRGB")
blend.blend_type = "MULTIPLY"
blend.inputs[0].default_value = 1
links.new(filaments, blend.inputs[1])
links.new(edge, blend.inputs[2])
emission = nodes.new("ShaderNodeEmission")
links.new(blend.outputs[0], emission.inputs["Color"])
output = nodes.new("ShaderNodeOutputMaterial")
links.new(emission.outputs[0], output.inputs["Surface"])

image = bpy.data.images.new("nebula-dust", width=512, height=256, alpha=False)
image.colorspace_settings.name = "sRGB"
target = nodes.new("ShaderNodeTexImage")
target.image = image
nodes.active = target
bpy.ops.object.bake(type="EMIT", use_clear=True, margin=0)
image.filepath_raw = str(destination / "nebula-dust.png")
image.file_format = "PNG"
image.save()
image.pack()
bpy.ops.wm.save_as_mainfile(filepath=str(destination / "nebula-dust.blend"))
