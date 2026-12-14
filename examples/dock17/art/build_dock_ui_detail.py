"""Original Blender detail UI: individually authored physical pieces, RGBA.
Run Blender --background --factory-startup --python-exit-code 1 --python art/build_dock_ui_detail.py
Reuses the same graphite/cyan/amber material design as build_dock_ui.py.
"""
import bpy
import math
import json
from pathlib import Path
from mathutils import Vector
BASE=Path(__file__).resolve().parents[1];OUT=BASE/'art/ui';QA=BASE/'.runs/aaa-preview/ui-detail'
QA.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
def material(n,c,metal=.7,glow=0):
 m=bpy.data.materials.new(n);m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF')
 p.inputs['Base Color'].default_value=(*c,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=.3
 p.inputs['Emission Color'].default_value=(*c,1);p.inputs['Emission Strength'].default_value=glow;return m
M={'alloy':material('Graphite machined alloy',(.06,.085,.1)),
 'steel':material('Bright bevel titanium',(.4,.53,.59)),
 'white':material('Logo pale ceramic',(.78,.91,.95),.35,.2),
 'dark':material('Recessed graphite',(.008,.016,.023),.2),
 'cyan':material('Boost cyan',(.015,.67,.86),.2,1.5),
 'amber':material('Heat amber',(.95,.25,.025),.2,1.2),
 'mint':material('Cooling mint',(.12,.87,.5),.2,1.2),
 'red':material('Rival red',(.95,.11,.055),.2,1.2)}
def finish(o,key,bev=0):
 o.data.materials.append(M[key])
 if bev:
  m=o.modifiers.new('Machined edges','BEVEL');m.width=bev;m.segments=3;bpy.context.view_layer.objects.active=o;bpy.ops.object.modifier_apply(modifier=m.name)
  m=o.modifiers.new('Weighted normals','WEIGHTED_NORMAL');bpy.ops.object.modifier_apply(modifier=m.name)
 return o
def box(n,p,s,key='alloy',bev=.04):
 bpy.ops.mesh.primitive_cube_add(size=1,location=p);o=bpy.context.object;o.name=n;o.scale=s
 bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);return finish(o,key,bev)
def disk(n,p,r,depth,key):
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=r,depth=depth,location=p);return finish(bpy.context.object,key,.025)
def mesh(n,verts,key):
 d=bpy.data.meshes.new(n);d.from_pydata(verts,[],[tuple(range(len(verts)))]);d.update();o=bpy.data.objects.new(n,d);bpy.context.collection.objects.link(o)
 m=o.modifiers.new('Solid badge thickness','SOLIDIFY');m.thickness=.1;bpy.context.view_layer.objects.active=o;bpy.ops.object.modifier_apply(modifier=m.name);return finish(o,key,.025)
def frame(w,h,key='cyan',t=.12):
 for s in [-1,1]:
  box('Bevelled horizontal cowl rail',(0,s*(h/2-t/2),0),(w,t,.14),'alloy',.035)
  box('Side structural rib',(s*(w/2-t/2),0,0),(t,h-.1,.14),'steel',.035)
  box('Practical highlight',(0,s*(h/2-.055),.08),(w-.45,.018,.018),key,.006)
def chevron(x,y,scale=1,key='cyan'):
 for s in [-1,1]:
  o=box('Chevron machined blade',(x,y+s*.2*scale,.04),(.12*scale,.55*scale,.11),key,.025*scale);o.rotation_euler.z=s*.75
assets=[('wordmark',320,72,5.2),('speed-cowl',256,96,3.6),('map-cowl',128,128,2.2),('stats-rail',256,48,4.2),
 ('toggle-track',128,48,2.7),('toggle-knob',48,48,1.5),('pause-icon',32,32,1.3),('utility-arrow',32,32,1.3),('result-sash',256,32,5),
 ('meter-boost-track',128,16,4),('meter-boost-fill',128,16,4),('meter-heat-track',128,16,4),('meter-heat-fill',128,16,4),
 ('marker-player',32,32,1.4),('marker-rival',32,32,1.4),('marker-cooling',32,32,1.4),
 ('map-player',24,24,1.4),('map-rival',24,24,1.4)]
route_path=QA/'minimap-circuit.json'
if route_path.exists():assets.append(('map-route',344,220,172))
manifest=[]
for name,w,h,view in assets:
 scene=bpy.data.scenes.new('UI detail '+name);bpy.context.window.scene=scene
 scene.world=bpy.data.worlds.new('Soft orbital studio '+name);scene.world.use_nodes=True
 scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.13,.18,.23,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.6
 if name=='wordmark':
  bpy.ops.object.text_add(location=(0,-.4,0));o=bpy.context.object;o.name='Solid bevelled DOCK-17 wordmark';o.data.body='DOCK-17';o.data.align_x='CENTER';o.data.size=1.1;o.data.extrude=.055;o.data.bevel_depth=.016;o.data.bevel_resolution=2;o.data.space_character=1.1;o.data.resolution_u=4
  finish(o,'white');box('Logo amber identity notch',(-2.23,.36,.05),(.08,.34,.1),'amber',.02)
 elif name=='speed-cowl':
  frame(3.25,1.02)
  for s in [-1,1]:
   box('Speed housing stepped shoulder',(s*1.47,-.32,.04),(.26,.24,.18),'steel',.04)
 elif name=='map-cowl':
  frame(1.9,1.9,'mint',.13)
  for s in [-1,1]:
   box('Map compass pin',(s*.8,.83,.1),(.2,.06,.04),'white',.015)
 elif name=='stats-rail':
  box('Telemetry lower spine',(0,-.23,0),(3.8,.12,.13),'alloy',.04)
  box('Telemetry cyan inset',(0,-.22,.08),(3.25,.02,.03),'cyan',.006)
  for x in [-1.85,-.6,.6,1.85]:box('Telemetry end divider',(x,0,0),(.08,.48,.12),'steel',.025)
 elif name=='toggle-track':
  box('Mechanical switch track',(0,0,0),(2.4,.65,.16),'steel',.16)
  box('Recessed slide channel',(0,0,.09),(2.24,.49,.12),'dark',.12)
  for x in [-.85,.85]:box('Switch endpoint practical',(x,0,.17),(.06,.2,.02),'cyan' if x>0 else 'amber',.015)
 elif name=='toggle-knob':
  disk('Machined slider knob',(0,0,0),.58,.19,'alloy');disk('Slider titanium crown',(0,0,.11),.48,.1,'steel')
  for x in [-.18,0,.18]:box('Slider grip groove',(x,0,.18),(.035,.48,.025),'dark',.015)
 elif name=='pause-icon':
  for x in [-.22,.22]:box('Solid pause blade',(x,0,0),(.2,.85,.12),'white',.04)
 elif name=='utility-arrow':chevron(-.05,0,1.25,'white')
 elif name=='result-sash':
  box('Result lower signature rail',(0,0,0),(4.4,.16,.13),'steel',.045)
  for x in [-1.8,-1.6,1.6,1.8]:
   o=box('Result angled safety index',(x,0,.08),(.08,.3,.05),'amber',.015);o.rotation_euler.z=-.6
 elif name.startswith('meter-'):
  key='cyan' if 'boost' in name else 'amber'
  if name.endswith('track'):
   box('Meter recessed carrier',(0,0,0),(3.7,.25,.1),'alloy',.06)
   box('Meter dark trough',(0,0,.06),(3.5,.13,.04),'dark',.035)
   for x in [-1.7,1.7]:box('Meter colour identity',(x,0,.09),(.04,.1,.02),key,.006)
  else:
   box('Physical luminous meter rod',(0,0,.02),(3.5,.13,.1),key,.035)
   for x in [-1.5,-1,-.5,0,.5,1,1.5]:box('Meter engraved index',(x,0,.08),(.018,.1,.015),'steel',.004)
 elif name=='map-route':
  route=json.loads(route_path.read_text());points=route['points'];assert route['width']==172 and route['height']==110
  data=bpy.data.curves.new('Exact runtime minimap course','CURVE');data.dimensions='3D';data.resolution_u=1;data.bevel_depth=1.05;data.bevel_resolution=2
  spline=data.splines.new('POLY');spline.points.add(len(points)-1)
  for p,(x,y) in zip(spline.points,points):p.co=(x-86,55-y,0,1)
  o=bpy.data.objects.new('Exact race circuit projected course',data);scene.collection.objects.link(o)
  route_mat=material('Minimap translucent titanium cyan',(.15,.4,.48),.35,.45);route_mat.node_tree.nodes.get('Principled BSDF').inputs['Alpha'].default_value=.78;data.materials.append(route_mat)
 elif name in ('marker-player','map-player'):mesh('Player pointed hull',[(-.39,-.4,0),(.39,-.4,0),(0,.5,0)],'cyan')
 elif name in ('marker-rival','map-rival'):mesh('Rival diamond',[(0,-.48,0),(.38,0,0),(0,.48,0),(-.38,0,0)],'red')
 else:
  disk('Cooling marker outer disc',(0,0,0),.46,.1,'alloy')
  box('Cooling mint cross vertical',(0,0,.08),(.13,.64,.06),'mint',.025)
  box('Cooling mint cross horizontal',(0,0,.08),(.64,.13,.06),'mint',.025)
 for idx,(loc,col,power) in enumerate([((-3,-4,6),(.65,.83,1),380),((3,3,5),(1,.75,.46),260)]):
  d=bpy.data.lights.new('Detail area '+str(idx),'AREA');d.energy=power;d.color=col;d.size=4;o=bpy.data.objects.new(d.name,d);scene.collection.objects.link(o);o.location=loc;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
 d=bpy.data.cameras.new('Detail orthographic');o=bpy.data.objects.new('Detail orthographic',d);scene.collection.objects.link(o);o.location=(0,0,200 if name=='map-route' else 7);d.type='ORTHO';d.ortho_scale=view;d.clip_end=1000;scene.camera=o
 scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=8;scene.render.film_transparent=True
 scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.resolution_percentage=100
 scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.render.image_settings.compression=100
 scene.view_settings.view_transform='AgX';scene.render.filepath=str(OUT/(name+'.png'));bpy.ops.render.render(write_still=True)
 manifest.append({'name':name,'path':'art/ui/'+name+'.png','width':w,'height':h,'bytes':(OUT/(name+'.png')).stat().st_size})
bpy.ops.wm.save_as_mainfile(filepath=str(QA/'dock17-ui-details.blend'))
total=sum(a['bytes'] for a in manifest);assert total<=140*1024
(QA/'manifest.json').write_text(json.dumps({'renderer':'Blender '+bpy.app.version_string+' Cycles CPU 8 samples','assets':manifest,'totalBytes':total,'acceptance':'Real rendered pieces; alpha and visual proof pending'},indent=2)+'\n')
print('UI_DETAILS_RECEIPT '+json.dumps({'totalBytes':total,'assets':manifest}))
