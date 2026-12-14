"""Cycles CPU AO bake of the exact static runtime station. Originals retained.
Run: blender -b --factory-startup --python-exit-code 1 --python art/bake_tern_light.py
AO is light-independent; studio lights are deliberately excluded. The PNG is a
shared UV atlas, exported as core glTF occlusionTexture, never Base Color.
"""
import bpy, json, struct, time, hashlib
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'.runs/aaa-preview/tern-light'; OUT.mkdir(parents=True,exist_ok=True)
SOURCE=ROOT/'models/dock17-tern-repair.glb'
t0=time.monotonic()
bpy.context.window.scene=bpy.data.scenes.new('Tern exact runtime AO bake')
scene=bpy.context.scene
bpy.ops.import_scene.gltf(filepath=str(SOURCE))
objects=[o for o in scene.objects if o.type=='MESH']
def signature():
    points=[tuple(o.matrix_world@v.co) for o in objects for v in o.data.vertices]
    return dict(vertices=len(points),polygons=sum(len(o.data.polygons) for o in objects),bounds=[[min(p[i] for p in points) for i in range(3)],[max(p[i] for p in points) for i in range(3)]])
before=signature()
bpy.ops.object.select_all(action='DESELECT')
for o in objects:o.select_set(True)
bpy.context.view_layer.objects.active=objects[0]
bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=1.15192,island_margin=.004,margin_method='FRACTION')
bpy.ops.object.mode_set(mode='OBJECT')
image=bpy.data.images.new('Tern real Cycles AO 512',width=512,height=512,alpha=False)
image.generated_color=(1,1,1,1);image.colorspace_settings.name='Non-Color'
for o in objects:
    for mat in o.data.materials:
        nodes=mat.node_tree.nodes
        node=nodes.new('ShaderNodeTexImage');node.image=image;node.name='Cycles AO bake target';nodes.active=node
scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=16
scene.render.threads_mode='FIXED';scene.render.threads=12
scene.world=bpy.data.worlds.new('AO light-independent world');scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
scene.render.bake.margin=2
bpy.ops.object.bake(type='AO',use_clear=True,margin=2)
image.filepath_raw=str(OUT/'tern-berth-ao.png');image.file_format='PNG';image.save()
# Official glTF exporter recognition hook, verified in installed 5.3 source.
from io_scene_gltf2.blender.com.material_helpers import create_settings_group,get_gltf_node_name
group=create_settings_group(get_gltf_node_name())
for o in objects:
    for mat in o.data.materials:
        tree=mat.node_tree;target=tree.nodes.get('Cycles AO bake target')
        hook=tree.nodes.new('ShaderNodeGroup');hook.node_tree=group
        tree.links.new(target.outputs['Color'],hook.inputs['Occlusion'])
assert before==signature(),'Geometry changed during UV authoring'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'tern-ao-baked.blend'))
candidate=OUT/'dock17-tern-repair-baked.glb'
bpy.ops.export_scene.gltf(filepath=str(candidate),export_format='GLB',use_selection=True,use_active_scene=True,export_yup=True,export_apply=False,export_extras=True,export_cameras=False,export_lights=False,export_animations=False,export_texcoords=True,export_normals=True,export_image_format='AUTO')
b=candidate.read_bytes();jlen=struct.unpack_from('<I',b,12)[0];gltf=json.loads(b[20:20+jlen])
values=list(image.pixels)[::4]
report=dict(blender=bpy.app.version_string,engine=scene.render.engine,device=scene.cycles.device,samples=scene.cycles.samples,resolution=[512,512],elapsed_seconds=time.monotonic()-t0,source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),source_bytes=SOURCE.stat().st_size,candidate_bytes=len(b),extra_bytes=len(b)-SOURCE.stat().st_size,geometry_before=before,geometry_after=signature(),materials=[dict(name=m.get('name'),occlusionTexture=m.get('occlusionTexture')) for m in gltf['materials']],image_min=min(values),image_max=max(values),image_mean=sum(values)/len(values),images=gltf.get('images'),scope='Static exact-runtime station AO only. No studio direct light; no whole-world bake. Runtime visual acceptance pending.')
assert all(m.get('occlusionTexture') for m in gltf['materials']), 'Missing glTF AO'
(OUT/'receipt.json').write_text(json.dumps(report,indent=2))
print('TERN_AO_RECEIPT '+json.dumps(report),flush=True)
# Compact core PNG and accessor encodings. Positions and indices remain byte-exact.
import zlib, binascii, math
raw=bytearray()
pixels=list(image.pixels)
for y in range(511,-1,-1):
    raw.append(0)
    raw.extend(round(max(0,min(1,pixels[(y*512+x)*4]))*255) for x in range(512))
def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',binascii.crc32(kind+data)&0xffffffff)
png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',512,512,8,0,0,0,0))+chunk(b'IDAT',zlib.compress(bytes(raw),9))+chunk(b'IEND',b'')
(OUT/'tern-berth-ao-gray.png').write_bytes(png)
binstart=20+jlen+8
oldbin=b[binstart:]
newbin=bytearray();views=[]
normal_indices={p['attributes']['NORMAL'] for m in gltf['meshes'] for p in m['primitives']}
uv_indices={p['attributes']['TEXCOORD_0'] for m in gltf['meshes'] for p in m['primitives']}
view_accessors={a['bufferView']:i for i,a in enumerate(gltf['accessors'])}
image_views={i['bufferView'] for i in gltf['images']}
max_normal_error=0;max_uv_error=0
for vi,v in enumerate(gltf['bufferViews']):
    data=oldbin[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']]
    ai=view_accessors.get(vi)
    if vi in image_views:data=png
    elif ai in normal_indices|uv_indices:
        a=gltf['accessors'][ai];floats=struct.unpack('<'+'f'*(len(data)//4),data)
        if ai in normal_indices:
            vals=[round(max(-1,min(1,f))*32767) for f in floats]
            data=b''.join(struct.pack('<hhhxx',*vals[i:i+3]) for i in range(0,len(vals),3));a['componentType']=5122
            max_normal_error=max(max_normal_error,max(abs(f-v/32767) for f,v in zip(floats,vals)))
        else:
            assert min(floats)>=0 and max(floats)<=1
            vals=[round(f*65535) for f in floats]
            data=struct.pack('<'+'H'*len(vals),*vals);a['componentType']=5123
            max_uv_error=max(max_uv_error,max(abs(f-v/65535) for f,v in zip(floats,vals)))
        a['normalized']=True
        a.pop('min',None);a.pop('max',None)
    while len(newbin)%4:newbin.append(0)
    nv=dict(v)
    if ai in normal_indices:nv['byteStride']=8
    nv['byteOffset']=len(newbin);nv['byteLength']=len(data);newbin.extend(data);views.append(nv)
gltf['bufferViews']=views;gltf['buffers'][0]['byteLength']=len(newbin)
for key in ('extensionsUsed','extensionsRequired'):
    gltf.setdefault(key,[])
    if 'KHR_mesh_quantization' not in gltf[key]:gltf[key].append('KHR_mesh_quantization')
js=json.dumps(gltf,separators=(',',':')).encode();js+=b' '*((-len(js))%4);newbin.extend(b'\0'*((-len(newbin))%4))
packed=struct.pack('<4sII',b'glTF',2,12+8+len(js)+8+len(newbin))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(newbin),b'BIN\0')+newbin
compact=OUT/'dock17-tern-repair-baked-compact.glb';compact.write_bytes(packed)
report.update(compact_bytes=len(packed),compact_extra_bytes=len(packed)-SOURCE.stat().st_size,compact_normal_max_component_error=max_normal_error,compact_uv_max_error=max_uv_error,compact_png_bytes=len(png),compact_positions='unchanged float32 bytes',compact_indices='unchanged original index bytes')
assert report['compact_extra_bytes']<600000,report['compact_extra_bytes']
(OUT/'receipt.json').write_text(json.dumps(report,indent=2));print('TERN_COMPACT_RECEIPT '+json.dumps(report),flush=True)
# Optional separate true static irradiance map. Never exported as base colour or AO.
import sys
if '--lightmap' in sys.argv:
    original=ROOT/'.runs/aaa-preview/art-sector/dock17-tern-repair.blend'
    with bpy.data.libraries.load(str(original),link=False) as (available,loaded):
        loaded.objects=[n for n in available.objects if n in ['Large cold orbital key','Warm maintenance fill','Cyan rim']]
    for lamp in loaded.objects:
        if lamp and lamp.type=='LIGHT':scene.collection.objects.link(lamp)
    light=bpy.data.images.new('Tern static irradiance DIRECT INDIRECT',width=512,height=512,alpha=False,float_buffer=True)
    light.colorspace_settings.name='Non-Color'
    for o in objects:
        for mat in o.data.materials:
            node=mat.node_tree.nodes.new('ShaderNodeTexImage');node.image=light;mat.node_tree.nodes.active=node
    bpy.ops.object.bake(type='DIFFUSE',pass_filter={'DIRECT','INDIRECT'},use_clear=True,margin=2)
    light.filepath_raw=str(OUT/'tern-static-irradiance.exr');light.file_format='OPEN_EXR';light.save()
    scene.view_settings.view_transform='Standard';scene.render.image_settings.file_format='PNG'
    light.save_render(str(OUT/'tern-static-irradiance-preview.png'),scene=scene)
    (OUT/'lightmap-receipt.json').write_text(json.dumps(dict(engine='CYCLES',device='CPU',samples=16,resolution=[512,512],pass_type='DIFFUSE',pass_filter=['DIRECT','INDIRECT'],color_pass=False,lights=[o.name for o in scene.objects if o.type=='LIGHT'],elapsed_total=time.monotonic()-t0,scope='Optional static station irradiance only, original studio setup. EXR linear HDR, PNG display preview. Integrate only if station/world light direction matches; no whole-world replacement.'),indent=2))
