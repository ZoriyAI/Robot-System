"""Fresh-import original GLBs into Blender, render, inspect actual bounds."""
import argparse,json,sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_garage import scene,mat,box,coord
root=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--evidence',type=Path,required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.evidence.mkdir(parents=True,exist_ok=True)
reports=[]
for name in ['vector','manta','upgrade-modules','relay-arch','eclipse-rocks']:
    sc=scene('Native readback '+name);bpy.ops.import_scene.gltf(filepath=str(root/(name+'-source.glb')))
    vertices=[]
    for ob in sc.objects:
        if ob.type=='MESH':
            for v in ob.data.vertices:
                q=ob.matrix_world@v.co;vertices.append((q.x,q.z,-q.y))
    low=[min(p[i] for p in vertices) for i in range(3)];high=[max(p[i] for p in vertices) for i in range(3)]
    reports.append({'asset':name,'nativeImported':True,'blender':bpy.app.version_string,'bounds':{'min':low,'max':high}})
    target=Vector(coord(tuple((low[i]+high[i])/2 for i in range(3))));size=max(high[i]-low[i] for i in range(3))
    c=bpy.data.cameras.new(name+'Camera');ob=bpy.data.objects.new(c.name,c);sc.collection.objects.link(ob);ob.location=target+Vector(coord((size*.83,size*.58,-size*1.28)))
    ob.rotation_euler=(target-ob.location).to_track_quat('-Z','Y').to_euler();c.type='ORTHO';c.ortho_scale=size*1.3;sc.camera=ob
    floor=mat(name+'_StudioFloor',(.024,.034,.05),.45,.35);box(name+'_StudioPlinth',(0,low[1]-.07,0),(size*1.4,.08,size*1.6),floor,.03)
    for suffix,offset,power,color in [('Key',(-.3,1,-1),90,(.65,.8,1)),('Warm',(1,.5,.5),70,(1,.63,.34)),('Fill',(-1,.3,.3),60,(.2,.6,1))]:
        d=bpy.data.lights.new(name+suffix,'AREA');d.energy=power*size*size;d.size=size*.8;d.color=color
        l=bpy.data.objects.new(d.name,d);sc.collection.objects.link(l);l.location=target+Vector(coord(tuple(v*size for v in offset)));l.rotation_euler=(target-l.location).to_track_quat('-Z','Y').to_euler()
    sc.render.engine='CYCLES';sc.cycles.samples=32;sc.cycles.use_denoising=True
    sc.render.resolution_x=768;sc.render.resolution_y=768;sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG';sc.render.filepath=str(a.evidence/(name+'-native.png'));bpy.ops.render.render(write_still=True)
(a.evidence/'native-readback.json').write_text(json.dumps(reports,indent=2)+'\n')
print(json.dumps(reports,indent=2))
