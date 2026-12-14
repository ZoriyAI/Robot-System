"""Non-destructive assembly of inspected native shots into one editable snapshot."""
import argparse,hashlib,json,shutil,sys
from pathlib import Path
import bpy
p=argparse.ArgumentParser()
for k in ['source-a','source-b','source-c','out']:p.add_argument('--'+k,type=Path,required=True)
p.add_argument('--campaign',action='store_true')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
rows=[]
shots=[('D',a.source_a,'d-relay-transmitter'),('E',a.source_b,'e-eclipse-rings'),('F',a.source_c,'f-warm-docking')] if a.campaign else [('A',a.source_a,'a-station-eclipse'),('B',a.source_b,'b-iskra-distress'),('C',a.source_c,'c-hangar-launch')]
blend_name='campaign-shots-editable.blend' if a.campaign else 'dock17-intro-editable.blend'
for letter,folder,stem in shots:
    image=folder/(stem+'.png');blend=folder/blend_name
    with bpy.data.libraries.load(str(blend),link=False) as (src,dst):
        matched=[n for n in src.scenes if n.startswith(letter+' ')]
        if len(matched)!=1:raise ValueError(f'{letter} scene match: {matched}')
        dst.scenes=matched
    sc=dst.scenes[0];sc.name='FINAL '+letter+' '+stem;sc.render.filepath=str(a.out/(stem+'.png'))
    bpy.context.window.scene=sc
    shutil.copy2(image,a.out/image.name)
    raw=image.read_bytes();rows.append({'shot':letter,'file':image.name,'sha256':hashlib.sha256(raw).hexdigest(),'width':sc.render.resolution_x,'height':sc.render.resolution_y,'scene':sc.name,'source':'native Blender Cycles','text':False})
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/blend_name))
(a.out/'frames.json').write_text(json.dumps(rows,indent=2)+'\n')
print(json.dumps(rows,indent=2))
