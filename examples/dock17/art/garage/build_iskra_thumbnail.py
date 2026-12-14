"""True Iskra R2 thumbnail with exactly the Vector/Manta Cycles studio setup."""
import argparse,sys
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_garage import scene,render
p=argparse.ArgumentParser();p.add_argument('--evidence',type=Path,required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.evidence.mkdir(parents=True,exist_ok=True)
root=Path(__file__).resolve().parents[2]
sc=scene('ISKRA Original R2 Garage Hero')
bpy.ops.import_scene.gltf(filepath=str(root/'models/iskra-01-r2-baked.glb'))
render(sc,a.evidence/'iskra-cycles.png')
bpy.ops.wm.save_as_mainfile(filepath=str(a.evidence/'iskra-thumbnail-editable.blend'))
