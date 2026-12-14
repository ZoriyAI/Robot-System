"""Original physical upgrade modules and modular Blender course scenery.
All geometry created here. No imported content, no deletion. See build_garage.py.
"""
import argparse,math,random,sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_garage import scene,mat,mesh,box,beam,loft,empty,coord,batch_export,render,HERE

def modules():
    sc=scene('Upgrade Modules Original')
    dark=mat('Upgrade_Graphite',(.025,.034,.047),.6,.32)
    alloy=mat('Upgrade_Titanium',(.32,.43,.48),.8,.25)
    cyan=mat('Upgrade_Ion',(.02,.73,.8),.25,.28,1.7)
    warm=mat('Upgrade_Copper',(.65,.2,.045),.7,.28)
    def own(group,fn):
        old=set(sc.objects);fn()
        for ob in set(sc.objects)-old:ob['module_group']=group
    def thruster():
        for s in [-1,1]:
            beam('Booster outer collar',(s*.64,.354,-2.06),(s*.64,.354,-2.25),.19,alloy,16)
            beam('Booster thermal collar',(s*.64,.354,-2.17),(s*.64,.354,-2.23),.193,warm,16)
            beam('Booster cavity',(s*.64,.354,-2.25),(s*.64,.354,-2.26),.15,dark,16)
            beam('Booster lumen',(s*.64,.354,-2.26),(s*.64,.354,-2.265),.1,cyan,16)
    own('Thruster',thruster)
    def stabilizer():
        for s in [-1,1]:
            loft('Outboard stabilizer blade',[(-1.8,.07,.36,.42,s*1.02),(-1.22,.1,.35,.44,s*.83),(-.93,.025,.35,.39,s*.63)],alloy,.009)
            beam('Stabilizer luminous edge',(s*1.03,.42,-1.77),(s*.82,.44,-1.2),.012,cyan,8)
    own('Stabilizer',stabilizer)
    def brake():
        for s in [-1,1]:
            loft('Raised aero brake',[(-.5,.03,.35,.66,s*.63),(-.07,.045,.35,.6,s*.59),(.11,.02,.35,.43,s*.55)],warm,.005)
            for z in [-.37,-.23,-.09]:box('Brake cooling slot',(s*.67,.49,z),(.018,.12,.035),dark,.002)
    own('Brake',brake)
    def capacitor():
        box('Capacitor tray',(0,.69,-1.12),(.36,.08,.44),dark)
        for x in [-.105,0,.105]:
            beam('Capacitor cell',(x,.75,-1.27),(x,.75,-.97),.043,alloy,10)
            beam('Capacitor live cap',(x,.75,-1.29),(x,.75,-1.275),.045,cyan,10)
        box('Capacitor copper bus',(0,.8,-1.17),(.3,.018,.035),warm,.004)
    own('Capacitor',capacitor)
    def cooling():
        for s in [-1,1]:
            box('Radiator insert',(s*.49,.52,-.65),(.23,.06,.45),dark)
            for i in range(7):box('Cooling exposed fin',(s*.49,.565,-.82+i*.056),(.24,.06,.022),alloy,.002)
            beam('Copper heat pipe',(s*.37,.57,-.88),(s*.37,.57,-.41),.018,warm,8)
    own('Cooling',cooling)
    # Material batches within physical groups preserve per-upgrade toggles.
    dg=bpy.context.evaluated_depsgraph_get();groups={}
    for ob in sc.objects:
        if ob.type!='MESH':continue
        data=ob.evaluated_get(dg).data;m=ob.data.materials[0]
        v,f=groups.setdefault((ob['module_group'],m.name),([],[]));off=len(v)
        v.extend([tuple(ob.matrix_world@p.co) for p in data.vertices]);f.extend([tuple(off+i for i in p.vertices) for p in data.polygons])
    delivery=scene('Upgrade Modules Delivery');root=empty('root_modules');parents={g:empty(g,parent=root) for g in ['Thruster','Stabilizer','Brake','Capacitor','Cooling']}
    for (group,name),(v,f) in groups.items():
        d=bpy.data.meshes.new(group+'_'+name);d.from_pydata(v,[],f);d.update();d.materials.append(bpy.data.materials[name])
        ob=bpy.data.objects.new(d.name,d);delivery.collection.objects.link(ob);ob.parent=parents[group]
    bpy.ops.export_scene.gltf(filepath=str(HERE/'upgrade-modules-source.glb'),export_format='GLB',use_active_scene=True,export_yup=True,export_apply=True,export_animations=False,export_cameras=False,export_lights=False)
    return sc

def arch():
    sc=scene('Relay Arch Original');dark=mat('Relay_Alloy',(.035,.055,.075),.75,.32);white=mat('Relay_Ceramic',(.38,.46,.5),.4,.4);cyan=mat('Relay_Emission',(.035,.7,.78),.25,.3,2)
    points=[(-7.6,0,0),(-7.6,7.2,0),(-4.6,10.7,0),(4.6,10.7,0),(7.6,7.2,0),(7.6,0,0)]
    for i,(a,b) in enumerate(zip(points,points[1:])):
        beam('Relay structural arch',a,b,.42,dark,8)
        beam('Relay face inset',(a[0],a[1],-.34),(b[0],b[1],-.34),.12,white,6)
        beam('Relay luminous rail',(a[0],a[1],-.455),(b[0],b[1],-.455),.033,cyan,6)
    for s in [-1,1]:
        box('Relay footing',(s*7.6,.16,0),(1.2,.32,1.7),dark,.035)
        for y in [1.2,3.6,6]:box('Relay leg coupling',(s*7.6,y,0),(.98,.2,.9),white,.02)
    batch_export(sc,HERE/'relay-arch-source.glb',group_name='RelayArch')
    return sc

def rocks():
    sc=scene('Eclipse Rocks Original');stone=mat('Eclipse_Basalt',(.05,.06,.08),.12,.83);ore=mat('Eclipse_Ore',(.13,.17,.23),.4,.6)
    rnd=random.Random(317)
    for j,(x,y,z,sx,sy,sz) in enumerate([(-1.3,1,-.3,1.5,2,1.3),(.65,1.7,.2,1.4,3.4,1.6),(1.95,.65,.5,1.25,1.3,1.5),(-.1,.5,-1,1,.9,1)]):
        # Irregular seven-sided native rock from three staggered contour rings.
        v=[]
        for level,radius in [(0,.8),(.48,1),(1,.38)]:
            for i in range(7):
                a=(i/7+.07*level)*math.tau;r=radius*(.83+rnd.random()*.27)
                v.append((x+math.cos(a)*sx*r/2,max(0,y-sy/2+level*sy),z+math.sin(a)*sz*r/2))
        faces=[tuple(reversed(range(7))),tuple(range(14,21))]
        for ring in range(2):
            for i in range(7):faces.append((ring*7+i,ring*7+(i+1)%7,(ring+1)*7+(i+1)%7,(ring+1)*7+i))
        mesh('Basalt cluster fragment',[(x*8,y*8,z*8) for x,y,z in v],faces,stone if j%2 else ore)
    batch_export(sc,HERE/'eclipse-rocks-source.glb',group_name='EclipseRocks')
    return sc

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--evidence',type=Path,required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.evidence.mkdir(parents=True,exist_ok=True)
    modules();arch();rocks();bpy.ops.wm.save_as_mainfile(filepath=str(a.evidence/'modules-scenery-editable.blend'))
