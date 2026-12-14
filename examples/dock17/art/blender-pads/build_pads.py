"""Original Blender-authored Dock17 pad candidates, no game imports changed.
Run Blender --background --factory-startup --python-exit-code 1 --python THIS_FILE.
Local Blender XY deck, Z up; exporter produces glTF +Y up. No external textures.
Existing scenes and files are retained. Output files must not already exist.
"""
import bpy, json, struct, hashlib
from pathlib import Path
from mathutils import Vector
OUT=Path(__file__).resolve().parent
scene=bpy.data.scenes.new('Dock17 original road pad prototypes')
bpy.context.window.scene=scene
scene.unit_settings.system='METRIC'
scene.world=bpy.data.worlds.new('Navy pad studio')
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.055,.075,.105,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.6

def material(name,c,metal,rough,emission=None):
 m=bpy.data.materials.new(name);m.use_nodes=True;p=m.node_tree.nodes['Principled BSDF']
 p.inputs['Base Color'].default_value=(*c,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
 if emission:p.inputs['Emission Color'].default_value=(*emission,1);p.inputs['Emission Strength'].default_value=1
 return m
base=material('Mat_Pad_Base',(.14,.17,.22),.75,.35)
metrics=[]
for kind,root,glow,c,ec in [('boost','BoostPad','Mat_BoostPad_Glow',(.05,.95,1),(0,.95,1)),('cooling','RepairPad','Mat_RepairPad_Glow',(.15,.95,.45),(.1,.9,.4))]:
 verts=[];faces=[];slots=[]
 def prism(poly,z0,z1,slot):
  # polygon is CCW in Blender XY, preserving outward normals.
  n=len(poly);s=len(verts);verts.extend((x,y,z) for z in (z0,z1) for x,y in poly)
  faces.extend([tuple(s+i for i in reversed(range(n))),tuple(s+n+i for i in range(n))]);slots.extend([slot,slot])
  for i in range(n):j=(i+1)%n;faces.append((s+i,s+j,s+n+j,s+n+i));slots.append(slot)
 def box(x,y,w,l,z0,z1,slot):prism([(x-w/2,y-l/2),(x+w/2,y-l/2),(x+w/2,y+l/2),(x-w/2,y+l/2)],z0,z1,slot)
 # Exact original bounds including .105 high glyphs; chamfered silhouette catches light.
 prism([(-1.48,-3),(1.48,-3),(1.7,-2.78),(1.7,2.78),(1.48,3),(-1.48,3),(-1.7,2.78),(-1.7,-2.78)],0,.08,0)
 for x in (-1.48,1.48):
  for y in (-2.2,0,2.2):box(x,y,.055,1.1,.081,.105,1)
 if kind=='boost':
  # Three broad chevrons point toward glTF +Z (Blender -Y).
  for y in (-1.65,0,1.65):
   poly=[(-1.15,y+.53),(0,y-.35),(1.15,y+.53),(1.15,y+.08),(0,y-.8),(-1.15,y+.08)]
   prism(list(reversed(poly)),.081,.105,1)
 else:
  # Paired cooling louvers, recognisable without relying on colour alone.
  for y in (-2.2,-1.32,-.44,.44,1.32,2.2):
   for x in (-.66,.66):box(x,y,.93,.24,.081,.105,1)
 mesh=bpy.data.meshes.new(root+'_Mesh');mesh.from_pydata(verts,[],faces);mesh.validate();mesh.update()
 obj=bpy.data.objects.new(root,mesh);scene.collection.objects.link(obj)
 obj.data.materials.append(base);obj.data.materials.append(material(glow,c,.1,.2,ec))
 for p,i in zip(mesh.polygons,slots):p.material_index=i
 bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
 path=OUT/('boost_pad_blender.glb' if kind=='boost' else 'cooling_pad_blender.glb')
 assert not path.exists(),f'Preserve existing output: {path}'
 bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,use_active_scene=True,export_animations=False)
 data=path.read_bytes();n=struct.unpack_from('<I',data,12)[0];g=json.loads(data[20:20+n]);prim=[p for m in g['meshes'] for p in m['primitives']]
 positions=[g['accessors'][p['attributes']['POSITION']] for p in prim]
 bounds=[[min(a['min'][i] for a in positions) for i in range(3)],[max(a['max'][i] for a in positions) for i in range(3)]]
 tris=sum(g['accessors'][p['indices']]['count']//3 for p in prim)
 assert len(prim)==2 and tris<500 and abs(bounds[1][1]-.105)<1e-6
 metrics.append(dict(kind=kind,file=path.name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),triangles=tris,primitives=len(prim),bounds=bounds,materials=[m['name'] for m in g['materials']]))
 obj.hide_render=True;obj.hide_set(True)
# Fresh-import exported assets to review the actual GLB, using the exact game stretch.
for index,item in enumerate(metrics):
 before=set(scene.objects)
 bpy.ops.import_scene.gltf(filepath=str(OUT/item['file']))
 added=set(scene.objects)-before
 for obj in added:
  if obj.type=='MESH':obj.location.x=(-2.25 if index==0 else 2.25);obj.scale.y=14/6
  obj.select_set(False)
# Soft CPU studio lighting and elevated approach view, no GPU.
for pos,power,size in [((0,-7,12),1800,9),((7,3,7),1100,7)]:
 d=bpy.data.lights.new('Pad studio area','AREA');d.energy=power;d.shape='DISK';d.size=size;o=bpy.data.objects.new(d.name,d);scene.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,0,0))-o.location).to_track_quat('-Z','Y').to_euler()
d=bpy.data.cameras.new('Pad review camera');o=bpy.data.objects.new(d.name,d);scene.collection.objects.link(o);o.location=(12,-17,20);o.rotation_euler=(Vector((0,0,0))-o.location).to_track_quat('-Z','Y').to_euler();d.type='ORTHO';d.ortho_scale=21;scene.camera=o
scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=16
scene.render.resolution_x=1100;scene.render.resolution_y=1000;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.film_transparent=False
scene.render.filepath=str(OUT/'pads-game-footprint-preview.png')
scene.view_settings.view_transform='AgX'
assert not (OUT/'pads-source.blend').exists()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'pads-source.blend'))
bpy.ops.render.render(write_still=True)
(OUT/'metrics.json').write_text(json.dumps({'blender':bpy.app.version_string,'render_device':'CPU','game_placement':'placePads normalizes X/Z to 3.4 x 14; +.021 deck lift; unchanged source','assets':metrics},indent=2)+'\n')
print('PAD_PROTOTYPES_READY',json.dumps(metrics))
