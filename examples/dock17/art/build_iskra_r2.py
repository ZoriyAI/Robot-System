"""Original Dock-17 Iskra revision 2; deterministic, offline Blender 5.x authoring.
Run: blender --background --factory-startup --python art/build_iskra_r2.py
Coordinates below are glTF metres: +Z forward, +Y up. Export batches by PBR
surface to keep the four-bike race at 32 material draw submissions maximum.
No textures, imports, third-party assets, remote resources or file cleanup.
"""
import bpy
import math
import json
import struct
from pathlib import Path
from mathutils import Vector

OUT = Path(__file__).resolve().parents[1] / 'models' / 'iskra-01-r2.glb'
# Create a separate authoring scene; retain the factory scene and all its data.
bpy.context.window.scene = bpy.data.scenes.new('Iskra R2 authoring')


def coord(p):
    return (p[0], -p[2], p[1])


def material(name, rgb, metallic, roughness, emission=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*rgb, 1)
    m.use_backface_culling = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*rgb, 1)
    p.inputs['Metallic'].default_value = metallic
    p.inputs['Roughness'].default_value = roughness
    if emission:
        p.inputs['Emission Color'].default_value = (*rgb, 1)
        p.inputs['Emission Strength'].default_value = emission
    return m

M = {
    'ceramic': material('01 Warm ceramic armour', (.64, .69, .68), .16, .38),
    'Blue': material('02 Blue slate anodised panels', (.045, .13, .21), .55, .33),
    'frame': material('03 Titanium structure', (.21, .27, .29), .72, .35),
    'graphite': material('04 Graphite radiator substrate', (.018, .025, .032), .3, .59),
    'glass': material('05 Smoke cockpit glass', (.013, .055, .078), .55, .19),
    'cyan': material('06 Ion cyan cores', (.02, .66, .78), .1, .32, 2.0),
    'red': material('07 Vermilion safety tail', (.85, .032, .014), .15, .4, 1.3),
    'amber': material('08 Amber hazard markings', (.95, .31, .025), .15, .5, .35),
}
parts = {key: [] for key in M}


def finish(ob, key, bevel=0):
    ob.data.materials.clear()
    ob.data.materials.append(M[key])
    if bevel:
        bpy.context.view_layer.objects.active = ob
        mod = ob.modifiers.new('Machined edge radius', 'BEVEL')
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
        mod = ob.modifiers.new('Weighted machined normals', 'WEIGHTED_NORMAL')
        mod.keep_sharp = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
    parts[key].append(ob)
    return ob


def box(name, center, size, key, bevel=.018, roll=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=coord(center))
    ob = bpy.context.object
    ob.name = name
    ob.scale = (size[0], size[2], size[1])
    ob.rotation_euler.y = roll
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(ob, key, bevel)


def loft(name, sections, key, bevel=.015):
    # Each transverse ring is (z, half-width, low-y, high-y, x-offset).
    verts = []
    for z, w, low, high, x in sections:
        verts += [coord((x-w, low, z)), coord((x+w, low, z)),
                  coord((x+w*.82, high, z)), coord((x-w*.82, high, z))]
    faces = [(3, 2, 1, 0)]
    for i in range(len(sections)-1):
        for j in range(4):
            a = i*4+j
            faces.append((a, i*4+(j+1)%4, (i+1)*4+(j+1)%4, a+4))
    faces.append(tuple(range((len(sections)-1)*4, len(sections)*4)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    # Recalculate the closed shell's winding before bevel/export.
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    return finish(ob, key, bevel)


def strut(name, a, b, radius, key, vertices=10):
    av, bv = Vector(coord(a)), Vector(coord(b))
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius,
                                      depth=(bv-av).length, location=(av+bv)/2)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = (bv-av).to_track_quat('Z', 'Y')
    for p in ob.data.polygons:
        p.use_smooth = len(p.vertices) == 4
    return finish(ob, key)


# Thin exposed load-bearing keel and stepped, jointed ceramic nose.
loft('Monocoque keel', [(-1.65,.19,.17,.37,0),(-.7,.29,.14,.4,0),
                       (.65,.27,.16,.4,0),(1.91,.08,.23,.34,0)], 'graphite')
loft('Dorsal nose armour',[(.61,.22,.32,.57,0),(1.22,.28,.3,.51,0),
                           (1.83,.13,.27,.38,0),(2.12,.025,.28,.32,0)],'ceramic')
loft('Nose inset',[(.67,.055,.573,.588,0),(1.2,.07,.513,.527,0),
                   (1.79,.035,.384,.397,0)],'Blue',.004)
loft('Forward layered shoulder',[(.25,.32,.27,.49,0),(.64,.36,.26,.5,0),
                                (1.16,.27,.26,.39,0)],'Blue')
# Saddle / rear fairing stands above the negative-space frame.
loft('Rear ceramic spine',[(-1.67,.13,.43,.63,0),(-1.23,.28,.42,.67,0),
                          (-.65,.27,.4,.55,0)],'ceramic')
loft('Recessed saddle',[(-.84,.18,.48,.57,0),(-.27,.22,.43,.51,0),
                       (.1,.17,.43,.49,0)],'graphite')
loft('Cockpit rim',[(.02,.21,.41,.55,0),(.3,.25,.43,.76,0),
                    (.67,.18,.43,.64,0),(.87,.05,.4,.46,0)],'frame',.012)
loft('Low polarised windscreen',[(.1,.17,.54,.56,0),(.3,.21,.56,.755,0),
                                 (.64,.15,.5,.65,0),(.8,.04,.45,.47,0)],'glass',.01)
box('Instrument amber dash',(0,.58,.16),(.18,.025,.045),'amber',.006)
strut('Handlebar',(-.37,.51,.02),(.37,.51,.02),.025,'frame')
for s in (-1,1):
    # Open triangular frame carries the propulsion nacelles rather than floating decoration.
    for a,b in [((s*.2,.25,-1.2),(s*.62,.31,-.72)),
                ((s*.2,.3,.5),(s*.64,.3,.2)),
                ((s*.2,.26,-1.2),(s*.2,.27,.6))]:
        strut('Exposed titanium truss',a,b,.037,'frame')
    box('Grip',(s*.32,.51,.02),(.15,.064,.077),'graphite',.015)
    box('Foot plate',(s*.33,.19,-.45),(.18,.065,.45),'frame',.02)
    # Separated long nacelles have a clearly tapered intake and stepped rear shoulders.
    x = s*.64
    loft('Hover nacelle substrate',[(-2.08,.16,.23,.43,x),(-1.45,.21,.18,.49,x),
                                    (-.52,.19,.19,.49,x),(.46,.13,.23,.4,x),
                                    (.72,.05,.26,.34,x)],'graphite')
    loft('Nacelle ceramic rear shoulder',[(-1.9,.16,.39,.48,x),(-1.48,.21,.4,.58,x),
                                        (-.72,.17,.4,.55,x)],'ceramic')
    loft('Nacelle Blue front cowl',[(-.59,.19,.34,.51,x),(.18,.15,.31,.47,x),
                                    (.61,.055,.28,.35,x)],'Blue')
    box('Shoulder safety band',(x,.569,-1.38),(.25,.024,.075),'amber',.006)
    # Recessed radiator lamellae remain small enough to read as dark grooves at chase distance.
    for z in (-1.05,-.93,-.81,-.69):
        box('Radiator slat',(x,.405,z),(.25,.026,.045),'frame',.004)
    # Rear exhaust collar / core aligned with the preserved runtime flame sockets.
    strut('Exhaust collar',(x,.354,-1.97),(x,.354,-2.095),.145,'frame',16)
    strut('Exhaust dark cavity',(x,.354,-2.097),(x,.354,-2.105),.112,'graphite',16)
    strut('Ion exhaust core',(x,.354,-2.106),(x,.354,-2.11),.077,'cyan',16)
    strut('Ion intake slit',(x-s*.08,.31,.51),(x+s*.08,.31,.51),.017,'cyan')
    # Raised tail fins make the aft view recognisable and visually frame the saddle.
    loft('Canted tail fin',[(-1.92,.032,.44,.78,s*.47),
                            (-1.45,.043,.43,.71,s*.41),
                            (-1.13,.035,.42,.49,s*.36)],'Blue',.009)
    strut('Tail red blade',(s*.47,.7,-1.88),(s*.42,.65,-1.54),.022,'red')
    box('Rear ceramic chevron',(s*.18,.639,-1.5),(.19,.025,.065),'red',.008)
    box('Side amber index',(s*.823,.36,-1.5),(.018,.055,.17),'amber',.004)
    strut('Forward navigation bar',(s*.11,.32,1.84),(s*.035,.32,2.02),.012,'cyan')

root = bpy.data.objects.new('root_bike', None)
bpy.context.collection.objects.link(root)
root['meters_per_unit'] = 1
root['front_axis'] = '+Z in glTF'
root['bank_axis'] = 'local Z in glTF'
root['design'] = 'Original Dock-17 Iskra 01 R2: split nacelles, stepped ceramic, exposed truss'
# One material per static mesh: deliberate eight-draw budget with readable PBR distinctions.
for key, objects in parts.items():
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    if len(objects) > 1:
        bpy.ops.object.join()
    ob = bpy.context.object
    ob.name = 'batch_' + key
    ob.parent = root
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

for name, p in {
    'socket_cam_anchor': (0,.95,-1.302),
    'socket_fin_L': (-.411,.397,.903), 'socket_fin_R': (.411,.397,.903),
    'socket_pilot': (0,.47,.189),
    'socket_thruster_L': (-.6375,.354,-2.1),
    'socket_thruster_R': (.6375,.354,-2.1),
}.items():
    ob = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(ob)
    ob.location = coord(p)
    ob.parent = root
    if 'thruster' in name:
        ob.rotation_euler.z = math.pi

bpy.ops.export_scene.gltf(filepath=str(OUT), export_format='GLB',
    export_yup=True, export_apply=True, export_extras=True,
    export_animations=False, export_cameras=False, export_lights=False,
    use_active_scene=True,
    export_texcoords=False, export_normals=True, export_materials='EXPORT')
# Container readback and budget gate are part of the reproducible authoring command.
b = OUT.read_bytes()
magic, version, length = struct.unpack_from('<4sII', b)
assert magic == b'glTF' and version == 2 and length == len(b)
chunks=[]
offset=12
while offset<len(b):
    size, kind=struct.unpack_from('<II',b,offset)
    chunks.append((kind,size))
    if kind==0x4e4f534a:
        doc=json.loads(b[offset+8:offset+8+size])
    offset+=8+size
assert offset==len(b)
assert not any('uri' in x for k in ('buffers','images') for x in doc.get(k,[]))
primitives=[p for m in doc['meshes'] for p in m['primitives']]
triangles=sum(doc['accessors'][p['indices']]['count']//3 for p in primitives)
assert len(primitives)==8 and triangles<16000
assert all(n in [x['name'] for x in doc['nodes']] for n in ('root_bike','socket_thruster_L','socket_thruster_R','batch_Blue'))
print('ISKRA_R2_RECEIPT '+json.dumps(dict(bytes=len(b),meshes=len(doc['meshes']),
    draws=len(primitives),materials=len(doc['materials']),triangles=triangles,
    chunks=chunks,extensionsUsed=doc.get('extensionsUsed',[]),
    extensionsRequired=doc.get('extensionsRequired',[]),externalURIs=False)))
