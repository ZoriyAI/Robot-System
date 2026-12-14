"""Original Dock-17 orbital repair landmark. Blender 5.3 headless authoring.

blender --background --factory-startup --python-exit-code 1 --python art/build_dock_sector.py
Optional -- --render performs a small CPU beauty render. No existing scene/data deleted.
Design units metres. Blender X right, Y rear, Z up -> glTF X right, Y up, Z front.
Origin on deck centre at ground level; gate facade faces glTF +Z. Place outside road.
Editable blend retains individual named parts; GLB batches into seven PBR surfaces.
"""
import bpy
import math
import json
import struct
import hashlib
import sys
from pathlib import Path
from mathutils import Vector

OUT = Path(__file__).resolve().parents[1] / '.runs/aaa-preview/art-sector'
OUT.mkdir(parents=True, exist_ok=True)
bpy.context.window.scene = bpy.data.scenes.new('Dock 17 - Tern repair berth')
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.world = bpy.data.worlds.new('Orbital navy studio')
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.018,.027,.05,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value = .45

def mat(name, color, metal=.4, rough=.4, glow=0):
    m=bpy.data.materials.new(name); m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    p.inputs['Emission Color'].default_value=(*color,1)
    p.inputs['Emission Strength'].default_value=glow
    m.diffuse_color=(*color,1)
    return m

M={
 'shell':mat('01 salt ceramic plating',(.48,.56,.58),.35,.42),
 'frame':mat('02 blue titanium structural',(.055,.105,.14),.7,.36),
 'dark':mat('03 graphite cavities',(.012,.022,.029),.25,.56),
 'steel':mat('04 brushed piping',(.23,.3,.32),.8,.29),
 'paint':mat('05 rescue orange markings',(.95,.22,.025),.2,.42),
 'cyan':mat('06 cyan practical light',(.015,.66,.85),.1,.28,4),
 'amber':mat('07 amber practical light',(1,.32,.025),.1,.3,3),
}
parts={k:[] for k in M}
def finish(o,key,bevel=0):
    o.data.materials.append(M[key]); parts[key].append(o)
    if bevel:
        mod=o.modifiers.new('Edge catch radius','BEVEL'); mod.width=bevel; mod.segments=2
        bpy.context.view_layer.objects.active=o; bpy.ops.object.modifier_apply(modifier=mod.name)
        mod=o.modifiers.new('Weighted surface normals','WEIGHTED_NORMAL')
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return o
def box(n,p,s,key='frame',bevel=.07):
    bpy.ops.mesh.primitive_cube_add(size=1,location=p);o=bpy.context.object;o.name=n;o.scale=s
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return finish(o,key,bevel)
def rod(n,a,b,r,key='steel',vertices=12):
    a,b=Vector(a),Vector(b);d=b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=r,depth=d.length,location=(a+b)/2)
    o=bpy.context.object;o.name=n;o.rotation_euler=d.to_track_quat('Z','Y').to_euler()
    return finish(o,key,.025 if r>.12 else 0)
def label(n,body,p,size,key='shell'):
    bpy.ops.object.text_add(location=p,rotation=(math.pi/2,0,0));o=bpy.context.object;o.name=n
    o.data.body=body;o.data.size=size;o.data.extrude=.012;o.data.align_x='CENTER'
    bpy.ops.object.convert(target='MESH');return finish(bpy.context.object,key)

# Thick cantilevered deck: origin remains deck-centred, top surface at z=0.
box('Pressure deck / keel',(0,1,-1.1),(57,29,2.2),'frame',.35)
box('Raised landing surface',(0,-1,-.16),(49,23,.32),'dark',.08)
for x in [-23,23]:
    box('Inlaid deck runway', (x,-2,.035),(.13,22,.055),'cyan',.01)
for y in range(-10,13,3):
    box('Transverse deck expansion joint',(0,y,.035),(44,.08,.06),'steel',.01)
for x in [-19,19]:
    for y in [-8,-3,2,7]:
        box('Approach painted dash',(x,y,.08),(.65,2,.05),'paint',.01)
for x in [-26,26]:
    for y in [-11,-5,1,7,13]:
        rod('Deck balustrade post',(x,y,0),(x,y,1.4),.055)
    rod('Continuous guardrail',(x,-11,1.4),(x,13,1.4),.055)

# Aperture nested frames, always open and readable at racing distance.
for y in [-3,7]:
    for sign in [-1,1]:
        x=sign*17
        box('Main gate pier',(x,y,12),(7,5,24),'frame',.4)
        box('Pier ceramic face',(x,y-2.61,13),(5.9,.35,20),'shell',.13)
        box('Pier recessed channel',(x,y-2.83,13),(1.15,.12,15),'dark',.015)
        box('Pier guide practical',(x,y-2.92,13),(.18,.1,14),'cyan',.015)
        box('Armoured pier foot',(x,y,2),(9,6,4),'steel',.24)
        for z in [4.5,19.5]:
            box('Safety collar',(x,y-2.9,z),(6.5,.22,.65),'paint',.04)
    box('Gate overhead crown',(0,y,25),(41,5,5),'frame',.4)
    box('Crown ceramic brow',(0,y-2.62,25.3),(38,.45,3.3),'shell',.14)
    box('Crown underside light',(0,y-2.8,22.7),(26,.12,.16),'cyan',.015)
    for x in range(-15,16,3):
        box('Crown cooling inlet',(x,y-2.88,25.5),(1.6,.12,1.2),'dark',.03)
        for z in [25.2,25.6,26]:
            box('Cooling inlet fin',(x,y-2.97,z),(1.5,.12,.055),'steel',.01)
    for sign in [-1,1]:
        rod('Diagonal load transfer',(sign*12,y,22),(sign*17,y,17),.55,'steel')
        rod('Amber brace light',(sign*12,y-2.9,21.8),(sign*15.7,y-2.9,18),.09,'amber')
# Rear hangar ceiling ribs and suspended service gantry.
for y in [-1,2,5]:
    box('Hangar ceiling rib',(0,y,24),(30,.55,1.1),'steel',.1)
box('Gantry transverse beam',(0,2,20.4),(29,1,1.2),'paint',.12)
box('Gantry hoist trolley',(5,2,19),(3.2,2.8,2),'frame',.2)
rod('Hoist cable',(5,2,18),(5,2,11),.07,'steel')
box('Hoist magnetic clamp',(5,2,10.8),(2.6,1.3,.65),'paint',.1)
# Asymmetrical control tower to break box silhouette.
box('Tower structural core',(25,5,17),(8,11,34),'frame',.4)
for z in [4,11,18,25]:
    box('Tower modular ceramic jacket',(25,5,z),(8.5,10.5,5.5),'shell',.24)
    box('Tower orange identity strip',(29.35,5,z),(.16,7,.6),'paint',.03)
    for y in [2,4,6,8]:
        box('Tower radiator slit',(29.4,y,z+1),(.2,.45,2.5),'dark',.02)
box('Observation gallery',(24,-1,29),(10,6,4),'frame',.35)
for x in [20.5,22.2,23.9,25.6,27.3]:
    box('Observation cyan screen',(x,-4.05,29.4),(1.35,.12,1.8),'cyan',.05)
box('Tower top crash frame',(25,5,35),(10,13,1.6),'frame',.22)
rod('Antenna mast',(26,8,35),(26,8,42),.12)
rod('Antenna crossbar',(23,8,39),(29,8,39),.085)
box('Mast warning beacon',(26,8,42),(.42,.42,.6),'amber',.06)
for x in [-25,-22]:
    box('Outboard pump cabinet',(x,7,7),(2.5,10,12),'frame',.2)
    for y in [4,7,10]:
        rod('Coolant reservoir',(x,y,2),(x,y,13),.78,'steel',16)
        rod('Coolant band',(x,y,7),(x,y,7.5),.84,'paint',16)
for x in [-20.5,-19.8]:
    rod('Exposed vertical feed',(x,-6,3),(x,-6,23),.16)
    rod('Horizontal feed return',(x,-6,23),(x,12,23),.16)
    for z in range(4,24,3):
        box('Pipe stand-off bracket',(x,-5.7,z),(.6,.7,.15),'frame',.02)
for z in [6,13]:
    box('Service balcony',(-17,-7,z),(9,3.4,.5),'steel',.1)
    for x in [-20.8,-17,-13.2]:
        rod('Balcony post',(x,-8.5,z),(x,-8.5,z+1.5),.045)
    rod('Balcony handrail',(-20.8,-8.5,z+1.5),(-13.2,-8.5,z+1.5),.05,'paint')
for z in range(1,14):
    rod('Access ladder rung',(-13.2,-8.6,z),(-12.3,-8.6,z),.04)
for x in [-13.2,-12.3]:
    rod('Access ladder rail',(x,-8.6,.3),(x,-8.6,14),.06)
label('Dock title','TERN / 17',(0,-5.95,24.1),1.65,'frame')
label('Repair zone plate','REPAIR BERTH',(-17,-5.98,7.5),.6,'frame')
label('Tower unit ID','17',(25,-4.14,31.2),1.7,'paint')
for x in [-10,-6,-2,2,6,10]:
    box('Deck alignment light',(x,-11.9,.04),(1.1,.14,.06),'amber',.01)

root=bpy.data.objects.new('Dock17_Tern_Repair_Landmark',None);scene.collection.objects.link(root)
for objects in parts.values():
    for o in objects:o.parent=root
root['axis_contract']='glTF +Y up, +Z facade/front; metres; origin deck centre'
root['placement']='Outside road; full deck footprint requires 59m x 30m clearance at scale 1'

def area(name,p,color,power,size,target):
    data=bpy.data.lights.new(name,'AREA');data.color=color;data.energy=power;data.shape='DISK';data.size=size
    o=bpy.data.objects.new(name,data);scene.collection.objects.link(o);o.location=p
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Large cold orbital key',(7,-35,58),(.63,.8,1),60000,35,(0,0,15))
area('Warm maintenance fill',(-32,-12,25),(1,.45,.17),26000,20,(0,0,12))
area('Cyan rim',(12,28,39),(.1,.62,1),80000,25,(0,0,17))
camdata=bpy.data.cameras.new('Inspection camera');cam=bpy.data.objects.new('Inspection camera',camdata)
scene.collection.objects.link(cam);cam.location=(64,-80,48)
cam.rotation_euler=(Vector((0,2,17))-cam.location).to_track_quat('-Z','Y').to_euler()
camdata.type='ORTHO';camdata.ortho_scale=76;scene.camera=cam
scene.render.engine='CYCLES';scene.cycles.samples=16;scene.cycles.device='CPU'
scene.render.resolution_x=1100;scene.render.resolution_y=850;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.filepath=str(OUT/'dock-sector-preview.png')
scene.view_settings.view_transform='AgX'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'dock17-tern-repair.blend'))
if '--render' in sys.argv:bpy.ops.render.render(write_still=True)

# Export-only batching after saving original editable authoring scene.
for key,objects in parts.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.object.join();bpy.context.object.name='batch_'+key
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
bpy.ops.object.select_all(action='DESELECT');root.select_set(True)
for o in root.children:o.select_set(True)
glb=OUT/'dock17-tern-repair.glb'
bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True,use_active_scene=True,
 export_yup=True,export_apply=True,export_extras=True,export_cameras=False,export_lights=False,
 export_animations=False,export_texcoords=False,export_normals=True)
b=glb.read_bytes();magic,version,length=struct.unpack_from('<4sII',b)
assert magic==b'glTF' and version==2 and length==len(b)
size,kind=struct.unpack_from('<II',b,12);doc=json.loads(b[20:20+size])
prims=[p for m in doc['meshes'] for p in m['primitives']]
tris=sum(doc['accessors'][p['indices']]['count']//3 for p in prims)
assert len(prims)==7 and not doc.get('cameras')
assert not any('uri' in v for k in ['buffers','images'] for v in doc.get(k,[]))
corners=[o.matrix_world@Vector(v) for o in root.children for v in o.bound_box]
low=[min(p[i] for p in corners) for i in range(3)];high=[max(p[i] for p in corners) for i in range(3)]
receipt=dict(asset='Dock17 Tern orbital repair berth',blender=bpy.app.version_string,
 bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),triangles=tris,meshes=len(doc['meshes']),
 materialBatches=len(prims),materials=len(doc['materials']),textures=0,externalURIs=False,
 blenderBounds=dict(min=low,max=high),gltfBounds=dict(min=[low[0],low[2],-high[1]],max=[high[0],high[2],-low[1]]),
 axes='glTF +Y up, +Z facade/front; 1 unit = 1 metre; origin at deck centre',
 acceptance='Generated GLB container and native authoring scene verified; browser integration and owner visual acceptance pending')
(OUT/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
(OUT/'README.md').write_text('# Tern / 17 orbital repair berth\n\nOriginal geometry and seven PBR material batches. Editable blend retains individual named parts, studio lights and inspection camera; GLB excludes cameras and lights.\n\n'+json.dumps(receipt,indent=2)+'\n\nPlace outside road. glTF +Z is the open facade, +Y up. Scale 1 means metres. Base extends below origin; deck upper surface is approximately y=0. Use runtime scene rotation to face the track. Keep all originals. Render scene via Blender -b dock17-tern-repair.blend -o preview -f 1.\n')
print('DOCK_SECTOR_RECEIPT '+json.dumps(receipt))
