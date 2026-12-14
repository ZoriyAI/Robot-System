"""Original tiny physical Iskra telemetry GLB. Blender 5.3 authoring.
glTF +Y up,+Z forward; origin centre underside. Mount at (0,.84,-1.18),
rotate X=-.25 radians toward rear chase view. BOOST/HEAT left-edge pivots:
scale.x in [0,1] displays current normalized quantity. No animations/textures.
"""
import bpy
import math
import struct
import json
import hashlib
from pathlib import Path
from mathutils import Vector

BASE=Path(__file__).resolve().parents[1];OUT=BASE/'models/iskra-instrument.glb';QA=BASE/'.runs/aaa-preview/instrument'
QA.mkdir(parents=True,exist_ok=True)
bpy.context.window.scene=bpy.data.scenes.new('Iskra physical telemetry')
def c(p):return (p[0],-p[2],p[1])
def mat(n,rgb,metal=.5,rough=.35,glow=0):
 m=bpy.data.materials.new(n);m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF')
 p.inputs['Base Color'].default_value=(*rgb,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
 p.inputs['Emission Color'].default_value=(*rgb,1);p.inputs['Emission Strength'].default_value=glow;return m
M={'frame':mat('Machined graphite surround',(.055,.085,.1),.8),
 'screen':mat('Recessed black ceramic',(.006,.015,.021),.15,.5),
 'cyan':mat('BOOST_CYAN',(.015,.7,.9),.1,.3,3),
 'amber':mat('HEAT_AMBER',(1,.25,.015),.1,.3,3),
 'ink':mat('Engraved pale identifiers',(.35,.49,.53),.3,.4)}
root=bpy.data.objects.new('ISKRA_INSTRUMENT',None);bpy.context.collection.objects.link(root)
def box(n,p,s,key,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=c(p));o=bpy.context.object;o.name=n;o.scale=(s[0],s[2],s[1])
 bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(M[key]);o.parent=root
 if bev:
  b=o.modifiers.new('Small machined edge','BEVEL');b.width=bev;b.segments=2;bpy.ops.object.modifier_apply(modifier=b.name)
  b=o.modifiers.new('Surface normals','WEIGHTED_NORMAL');bpy.ops.object.modifier_apply(modifier=b.name)
 return o
box('SURROUND',(0,.025,0),(.56,.05,.34),'frame',.025)
box('REAR_FAIRING_MOUNT',(0,-.075,.02),(.18,.15,.15),'frame',.01)
box('RECESSED_SCREEN',(0,.052,0),(.5,.012,.28),'screen',.015)
for z in [-.065,.065]:
 box('EMPTY_BAR_TRACK',(0,.062,z),(.35,.008,.03),'ink',.004)
def bar(name,z,key):
 # Local positive X extent, left-edge origin for unambiguous scale animation.
 o=box(name,(0,0,0),(.35,.009,.027),key,.003)
 for v in o.data.vertices:v.co.x+=.175
 o.location=c((-.175,.069,z));o['normalized_fill_axis']='local X; 0 empty, 1 full';return o
bar('BOOST',-.065,'cyan');bar('HEAT',.065,'amber')
for name,body,z in [('BOOST_LABEL','BOOST',-.12),('HEAT_LABEL','HEAT',.015)]:
 bpy.ops.object.text_add(location=c((.175,.07,z)),rotation=(0,0,math.pi))
 o=bpy.context.object;o.name=name;o.data.body=body;o.data.size=.025;o.data.extrude=0;o.data.resolution_u=1
 bpy.ops.object.convert(target='MESH');o=bpy.context.object;o.data.materials.append(M['ink']);o.parent=root
for x in [-.238,.238]:
 for z in [-.12,.12]:box('Captive corner fastener',(x,.063,z),(.018,.01,.018),'ink',.003)
root['axis_contract']='glTF +Y up,+Z bike forward; metres; origin underside centre'
root['mount_position']=[0,.84,-1.18];root['mount_rotation_x']=-.25
root['runtime']='BOOST.scale.x=normalizedBoost; HEAT.scale.x=normalizedHeat; player only; hide outside active race'
bpy.ops.wm.save_as_mainfile(filepath=str(QA/'iskra-instrument.blend'))
bpy.ops.object.select_all(action='DESELECT');root.select_set(True)
for o in root.children:o.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(OUT),export_format='GLB',use_active_scene=True,use_selection=True,
 export_yup=True,export_apply=True,export_extras=True,export_animations=False,export_cameras=False,export_lights=False,export_texcoords=False)
b=OUT.read_bytes();n=struct.unpack_from('<I',b,12)[0];d=json.loads(b[20:20+n]);names=[o.get('name') for o in d['nodes']]
assert 'BOOST' in names and 'HEAT' in names and len(b)<55*1024
prims=[p for m in d['meshes'] for p in m['primitives']]
r={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'triangles':sum(d['accessors'][p['indices']]['count']//3 for p in prims),'nodes':names,
 'materials':[m['name'] for m in d['materials']],'bounds_gltf':{'min':[-.28,-.15,-.17],'max':[.28,.074,.17]},
 'mount':{'position':[0,.84,-1.18],'rotationX':-.25},'axes':'+Y up,+Z forward; metres',
 'runtime':'BOOST and HEAT have left-edge origin; scale.x [0,1] changes full-width bars. Clamp actual Iskra normalized state, show player only, hide menu/inactive.',
 'acceptance':'Container and properties verified; native import/browser integration pending'}
(QA/'receipt.json').write_text(json.dumps(r,indent=2)+'\n');print('INSTRUMENT_RECEIPT '+json.dumps(r))
