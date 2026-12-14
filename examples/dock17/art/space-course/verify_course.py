"""Fresh native GLB roundtrip evidence; never modifies the exports."""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_course import new_scene, preview

parser=argparse.ArgumentParser()
parser.add_argument('--assets',type=Path,default=Path(__file__).resolve().parent)
parser.add_argument('--evidence',type=Path,required=True)
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
args.evidence.mkdir(parents=True,exist_ok=True)
reports=[]
for name in ['jump-ring','split-ramp']:
    path=args.assets/(name+'.glb');raw=path.read_bytes()
    assert raw[:4]==b'glTF'
    length=struct.unpack_from('<I',raw,12)[0]
    document=json.loads(raw[20:20+length])
    sc=new_scene('Readback_'+name)
    bpy.ops.import_scene.gltf(filepath=str(path))
    vertices=[]
    for ob in sc.objects:
        if ob.type=='MESH':
            for v in ob.data.vertices:
                p=ob.matrix_world@v.co
                vertices.append((p.x,p.z,-p.y))
    bounds={'min':[min(v[i] for v in vertices) for i in range(3)],'max':[max(v[i] for v in vertices) for i in range(3)]}
    primitives=[p for m in document['meshes'] for p in m['primitives']]
    report={'asset':name,'blender':bpy.app.version_string,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
            'meshNodes':len(document['meshes']),'primitives':len(primitives),
            'triangles':sum(document['accessors'][p['indices']]['count']//3 for p in primitives),
            'materials':[m['name'] for m in document['materials']],
            'boundsGLTF':bounds,'nativeReimport':True,'noTexturesRequired':True}
    assert report['meshNodes']==5, report
    assert len(report['materials'])==5, report
    assert 'Cube' not in [n.get('name') for n in document.get('nodes',[])]
    if name=='jump-ring':
        inner=min((x*x+y*y)**.5 for x,y,z in vertices)
        report['clearInnerDiameter']=inner*2
        assert 4.69<inner*2<4.72,inner
        assert bounds['max'][2]<.3 and bounds['min'][2]>-.3,bounds
    preview(sc,args.evidence/(name+'-roundtrip.png'))
    reports.append(report)
(args.evidence/'technical-readback.json').write_text(json.dumps(reports,indent=2)+'\n')
print(json.dumps(reports,indent=2))
