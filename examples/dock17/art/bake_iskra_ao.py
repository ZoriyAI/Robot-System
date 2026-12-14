"""True Cycles AO atlas for the original Iskra R2; no source asset edits.
Run from any cwd: blender --background --factory-startup --python-exit-code 1
 --python /path/to/art/bake_iskra_ao.py [-- --size 256 --samples 64 --device CPU]
Default CPU avoids changing host preferences or competing with GPU workloads.
The common atlas is consumed only by glTF's red occlusion channel; source
Principled colour, metallic, roughness, emission and authored normals remain.
"""
import argparse, hashlib, json, math, struct, sys, time
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--size', type=int, default=256, choices=[256,512])
p.add_argument('--samples', type=int, default=64)
p.add_argument('--device', choices=['CPU','OPTIX'], default='CPU')
a = p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
SRC = ROOT/'models/iskra-01-r2.glb'
OUT = ROOT/'models/iskra-01-r2-baked.glb'
PROOF = ROOT/'.runs/aaa-preview/cycles-bake'
PROOF.mkdir(parents=True, exist_ok=True)

def glb(path):
    b=path.read_bytes(); n,t=struct.unpack_from('<II',b,12)
    return json.loads(b[20:20+n]), b

def metrics(objects):
    obs=[o for o in objects if o.type=='MESH']
    pts=[o.matrix_world@Vector(c) for o in obs for c in o.bound_box]
    return dict(meshes=len(obs), triangles=sum(len(o.data.polygons) for o in obs),
      bounds=[[min(v[k] for v in pts) for k in range(3)], [max(v[k] for v in pts) for k in range(3)]],
      nodes=sorted(o.name for o in objects),
      materials=sorted({m.name for o in obs for m in o.data.materials}))

start=time.time()
# New scene only; factory data and original files are retained.
bpy.context.window.scene=bpy.data.scenes.new('Iskra original AO bake')
before=set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=str(SRC))
objects=list(set(bpy.data.objects)-before)
for existing in before:
    existing.hide_render=True
    existing.select_set(False)
snapshot=metrics(objects)
meshes=[o for o in objects if o.type=='MESH']
bpy.ops.object.select_all(action='DESELECT')
for ob in meshes:
    ob.select_set(True)
    if not ob.data.uv_layers:
        ob.data.uv_layers.new(name='IskraAO')
    ob.data.uv_layers.active.name='IskraAO'
bpy.context.view_layer.objects.active=meshes[0]
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=0.002, margin_method='FRACTION', area_weight=0.3, scale_to_bounds=True)
bpy.ops.object.mode_set(mode='OBJECT')
uvs=[v.uv for o in meshes for v in o.data.uv_layers.active.data]
assert all(-1e-5<=v[k]<=1.00001 for v in uvs for k in (0,1)), 'UV atlas outside unit tile'
image=bpy.data.images.new('Iskra R2 Cycles AO',width=a.size,height=a.size,alpha=False)
image.generated_color=(1,1,1,1)
image.colorspace_settings.name='Non-Color'
materials={m for ob in meshes for m in ob.data.materials}
for mat in materials:
    mat.use_nodes=True
    node=mat.node_tree.nodes.new('ShaderNodeTexImage')
    node.name='Cycles baked AO atlas'
    node.image=image
    mat.node_tree.nodes.active=node
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.samples=a.samples
scene.cycles.seed=17
scene.cycles.device='CPU'
if a.device=='OPTIX':
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='OPTIX'
    pref.get_devices()
    chosen=[d for d in pref.devices if d.type=='OPTIX' and '5090' in d.name]
    if not chosen: raise RuntimeError('Requested RTX 5090 OptiX device unavailable')
    for d in pref.devices: d.use=d in chosen
    scene.cycles.device='GPU'
print('BAKE_DIAG', [(o.name,o.hide_render,o.visible_get(),len(o.data.uv_layers.active.data), list(o.data.uv_layers.active.data[0].uv)) for o in meshes],scene.name,[(o.name,o.type) for o in scene.objects])
scene.render.bake.use_clear=False
bpy.ops.object.bake(type='AO',margin=2,use_clear=False)
image.filepath_raw=str(PROOF/'iskra-r2-cycles-ao.png')
image.file_format='PNG'
image.save()
from io_scene_gltf2.blender.com.material_helpers import create_settings_group
settings=create_settings_group('glTF Material Output')
for mat in materials:
    group=mat.node_tree.nodes.new('ShaderNodeGroup'); group.node_tree=settings
    tex=mat.node_tree.nodes.get('Cycles baked AO atlas')
    mat.node_tree.links.new(tex.outputs['Color'],group.inputs['Occlusion'])
bpy.ops.object.select_all(action='DESELECT')
for ob in objects: ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(OUT),export_format='GLB',use_selection=True,use_active_scene=True,export_extras=True,export_yup=True,export_animations=False)
source,source_raw=glb(SRC); output,raw=glb(OUT)
# Blender's import/export may renormalize custom normals. Restore the exact
# source normal float triplets at matching material/position vertices.
def attribute_data(document, payload, index):
    ac=document['accessors'][index]; view=document['bufferViews'][ac['bufferView']]
    assert ac['componentType']==5126 and ac['type']=='VEC3'
    chunk=20+struct.unpack_from('<I',payload,12)[0]+8
    offset=chunk+view.get('byteOffset',0)+ac.get('byteOffset',0)
    stride=view.get('byteStride',12)
    return [(offset+i*stride,struct.unpack_from('<3f',payload,offset+i*stride)) for i in range(ac['count'])]
source_normals={}
for mesh in source['meshes']:
    for prim in mesh['primitives']:
        name=source['materials'][prim['material']]['name']
        for (_,pos),(_,normal) in zip(attribute_data(source,source_raw,prim['attributes']['POSITION']),attribute_data(source,source_raw,prim['attributes']['NORMAL'])):
            source_normals.setdefault((name,pos),set()).add(normal)
patched=bytearray(raw); normal_max_correction=0.0
for mesh in output['meshes']:
    for prim in mesh['primitives']:
        name=output['materials'][prim['material']]['name']
        for (_,pos),(offset,normal) in zip(attribute_data(output,raw,prim['attributes']['POSITION']),attribute_data(output,raw,prim['attributes']['NORMAL'])):
            choices=source_normals[(name,pos)]
            exact=min(choices,key=lambda v:sum((v[k]-normal[k])**2 for k in range(3)))
            delta=max(abs(exact[k]-normal[k]) for k in range(3))
            assert delta<0.002,'Unexpected authored normal change'
            normal_max_correction=max(normal_max_correction,delta)
            struct.pack_into('<3f',patched,offset,*exact)
raw=bytes(patched); OUT.write_bytes(raw)

assert len(raw)<=520000, f'Output budget exceeded: {len(raw)}'
assert {n.get('name') for n in source['nodes']}=={n.get('name') for n in output['nodes']}, 'Node identity changed'
sm={m['name']:m for m in source['materials']}; om={m['name']:m for m in output['materials']}
assert set(sm)==set(om),'Material identity changed'
for name,mat in om.items():
    assert 'occlusionTexture' in mat, name
    assert mat.get('pbrMetallicRoughness')==sm[name].get('pbrMetallicRoughness'), name+' PBR changed'
for mesh in output['meshes']:
    for prim in mesh['primitives']: assert 'TEXCOORD_0' in prim['attributes']
# Native Blender import verification uses a new scene; names can gain .001
# globally, so compare stripped material names through source JSON above.
bpy.context.window.scene=bpy.data.scenes.new('Iskra baked native reimport')
before=set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=str(OUT))
reimport=metrics(list(set(bpy.data.objects)-before))
assert snapshot['triangles']==reimport['triangles']
for aa,bb in zip(sum(snapshot['bounds'],[]),sum(reimport['bounds'],[])): assert abs(aa-bb)<1e-5
pixels=list(image.pixels)[::4]
assert min(pixels)<0.95, 'AO image has no occlusion; reject all-white bake'
receipt=dict(engine='Cycles',blender=bpy.app.version_string,device=a.device,samples=a.samples,seed=17,
 size=a.size,seconds=round(time.time()-start,2),source_sha256=hashlib.sha256(SRC.read_bytes()).hexdigest(),
 output_sha256=hashlib.sha256(raw).hexdigest(),output_bytes=len(raw),source_bytes=SRC.stat().st_size,
 original=snapshot,native_reimport=reimport,occlusion_materials=sorted(om),
 image_count=len(output.get('images',[])),texture_count=len(output.get('textures',[])),
 ao_pixel_min=min(pixels),ao_pixel_max=max(pixels),ao_pixel_mean=sum(pixels)/len(pixels),
 normal_max_export_correction=normal_max_correction,authored_normals_restored=True,
 primitive_count=sum(len(m['primitives']) for m in output['meshes']),
 verification='Real Cycles AO; all material occlusionTexture and primitive TEXCOORD_0; identical node/material identities and scalar PBR; native import triangles and bounds preserved')
(PROOF/'receipt.json').write_text(json.dumps(receipt,indent=2))
print('CYCLES_AO_RECEIPT '+json.dumps(receipt))
