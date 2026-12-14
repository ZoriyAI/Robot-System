"""Understated solid Blender UI faces: no nested frame or inset border.
Run Blender --background --factory-startup --python-exit-code 1 --python art/build_dock_ui_faces.py
"""
import bpy
import math
import json
from pathlib import Path
from mathutils import Vector
BASE=Path(__file__).resolve().parents[1];OUT=BASE/'art/ui';QA=BASE/'.runs/aaa-preview/ui-faces'
OUT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
def mat(n,c,metal=.55,rough=.44,glow=0):
 m=bpy.data.materials.new(n);m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF')
 p.inputs['Base Color'].default_value=(*c,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
 p.inputs['Emission Color'].default_value=(*c,1);p.inputs['Emission Strength'].default_value=glow;return m
M={'graphite':mat('Quiet graphite front plate',(.035,.055,.066)),
 'warm':mat('Warm primary graphite',(.055,.069,.071)),
 'cyan':mat('Cyan practical slash',(.015,.66,.84),.2,.3,1.3),
 'steel':mat('Soft titanium notch',(.19,.28,.31),.7,.4),
 'glyph':mat('Pale illuminated pause glyph',(.46,.75,.81),.2,.4,.45)}
def finish(o,key,width=.025):
 o.data.materials.append(M[key]);b=o.modifiers.new('Single restrained edge radius','BEVEL');b.width=width;b.segments=2
 bpy.context.view_layer.objects.active=o;bpy.ops.object.modifier_apply(modifier=b.name)
 b=o.modifiers.new('Weighted normals','WEIGHTED_NORMAL');bpy.ops.object.modifier_apply(modifier=b.name);return o
def box(n,p,size,key,width=.025):
 bpy.ops.mesh.primitive_cube_add(size=1,location=p);o=bpy.context.object;o.name=n;o.scale=size;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 return finish(o,key,width)
assets=[('button-face',256,80,3.5),('button-face-primary',256,80,3.5),('pause-face',64,64,1.4),('gauge-notch',128,16,3.5)]
manifest=[]
for name,w,h,view in assets:
 s=bpy.data.scenes.new('Quiet physical UI '+name);bpy.context.window.scene=s
 s.world=bpy.data.worlds.new('Soft neutral studio '+name);s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[1].default_value=.45
 if name.startswith('button-face'):
  box('Single solid shallow operating face',(0,0,0),(3.25,.83,.075),'warm' if name.endswith('primary') else 'graphite',.055)
  if name.endswith('primary'):
   o=box('One asymmetrical luminous identity slash',(-1.37,.03,.046),(.034,.3,.012),'cyan',.009);o.rotation_euler.z=-.35
 elif name=='pause-face':
  bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.57,depth=.075);o=bpy.context.object;o.name='Low profile solid pause puck';finish(o,'graphite',.025)
  for x in [-.13,.13]:box('Actual machined pause blade',(x,0,.045),(.09,.43,.035),'glyph',.018)
 else:
  box('Single quiet metallic instrument notch',(0,0,0),(3.1,.075,.06),'steel',.025)
  box('Short cyan identity highlight',(-1.35,0,.036),(.12,.027,.012),'cyan',.007)
 for idx,(pos,power,col) in enumerate([((-3,-4,6),320,(.7,.86,1)),((2,3,5),180,(1,.82,.65))]):
  d=bpy.data.lights.new('Broad face light '+str(idx),'AREA');d.energy=power;d.size=5;d.color=col;o=bpy.data.objects.new(d.name,d);s.collection.objects.link(o);o.location=pos;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
 d=bpy.data.cameras.new('Front orthographic');o=bpy.data.objects.new('Front orthographic',d);s.collection.objects.link(o);o.location=(0,0,7);d.type='ORTHO';d.ortho_scale=view;s.camera=o
 s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.render.film_transparent=True
 s.render.resolution_x=w;s.render.resolution_y=h;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.render.image_settings.compression=100
 s.view_settings.view_transform='AgX';s.render.filepath=str(OUT/(name+'.png'));bpy.ops.render.render(write_still=True)
 manifest.append({'name':name,'path':'art/ui/'+name+'.png','size':[w,h],'bytes':(OUT/(name+'.png')).stat().st_size})
bpy.ops.wm.save_as_mainfile(filepath=str(QA/'dock17-solid-ui-faces.blend'))
total=sum(x['bytes'] for x in manifest);assert total<45000
(QA/'manifest.json').write_text(json.dumps({'renderer':'Blender '+bpy.app.version_string+' Cycles CPU 8 samples','assets':manifest,'totalBytes':total},indent=2)+'\n');print('QUIET_UI_FACES '+json.dumps({'assets':manifest,'totalBytes':total}))
