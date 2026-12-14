"""Make the packed height and roughness response of the original Dock-17 deck."""

from pathlib import Path
import sys

import bpy


out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.render.threads_mode = "FIXED"
scene.render.threads = 4
scene.cycles.device = "CPU"
scene.cycles.samples = 8

bpy.ops.mesh.primitive_plane_add(size=2)
deck = bpy.context.object
material = bpy.data.materials.new("Dock-17 brushed panels and lapped joints")
material.use_nodes = True
deck.data.materials.append(material)
nodes, links = material.node_tree.nodes, material.node_tree.links
nodes.clear()

def math(op, a, b=None):
    node = nodes.new("ShaderNodeMath")
    node.operation = op
    for input_socket, value in zip(node.inputs, (a, b)):
        if isinstance(value, (float, int)):
            input_socket.default_value = value
        elif value is not None:
            links.new(value, input_socket)
    return node.outputs[0]

uv = nodes.new("ShaderNodeTexCoord").outputs["UV"]
axes = nodes.new("ShaderNodeSeparateXYZ")
links.new(uv, axes.inputs[0])
u, v = axes.outputs["X"], axes.outputs["Y"]
column = math("MULTIPLY", u, 5)
stagger = math("MULTIPLY", math("MODULO", math("FLOOR", column), 2), .5)
tile = math("FRACT", math("ADD", v, stagger))

def edge(value):
    f = math("FRACT", value)
    return math("MINIMUM", f, math("SUBTRACT", 1, f))

seam = math("MINIMUM", edge(column), edge(tile))
relief = nodes.new("ShaderNodeMapRange")
relief.interpolation_type = "SMOOTHERSTEP"
for name, value in [("From Min",0),("From Max",.038),("To Min",.31),("To Max",.57)]:
    relief.inputs[name].default_value = value
links.new(seam, relief.inputs["Value"])

noise = nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 51
noise.inputs["Detail"].default_value = 2
links.new(uv, noise.inputs["Vector"])
height = math("ADD", relief.outputs[0], math("MULTIPLY", noise.outputs["Fac"], .035))
roughness = math("ADD", math("MULTIPLY", math("SUBTRACT", .62, relief.outputs[0]), .28), .68)
curve = math("ADD", math("MULTIPLY", math("SINE", math("MULTIPLY", u, 6.28318)), .028), roughness)

packed = nodes.new("ShaderNodeCombineColor")
links.new(height, packed.inputs[0])
links.new(curve, packed.inputs[1])
emission = nodes.new("ShaderNodeEmission")
links.new(packed.outputs[0], emission.inputs["Color"])
output = nodes.new("ShaderNodeOutputMaterial")
links.new(emission.outputs[0], output.inputs["Surface"])

image = bpy.data.images.new("deck-response", 128, 128, alpha=False)
image.colorspace_settings.name = "Non-Color"
target = nodes.new("ShaderNodeTexImage")
target.image = image
nodes.active = target
bpy.ops.object.bake(type="EMIT", use_clear=True, margin=0)
image.filepath_raw = str(out / "deck-response.png")
image.file_format = "PNG"
image.save()
image.pack()
bpy.ops.wm.save_as_mainfile(filepath=str(out / "deck-response.blend"))
