"""Three original editable Dock17 I2V keyframes, native Blender/Cycles, no text.
Uses only authored Dock17 Iskra/ring geometry and newly authored scene meshes.
"""
import argparse,math,random,sys
from pathlib import Path
import bpy
from mathutils import Vector
GARAGE=Path(__file__).resolve().parents[1];EXAMPLE=GARAGE.parents[1]
sys.path.insert(0,str(GARAGE))
from build_garage import scene,mat,mesh,box,beam,loft,empty,coord

def camera(sc,pos,target,lens=42):
    data=bpy.data.cameras.new(sc.name+'_Camera');ob=bpy.data.objects.new(data.name,data);sc.collection.objects.link(ob)
    ob.location=coord(pos);ob.rotation_euler=(Vector(coord(target))-ob.location).to_track_quat('-Z','Y').to_euler();data.lens=lens;sc.camera=ob
    data.clip_end=2000
def light(name,pos,target,power,size,color):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;d.color=color
    ob=bpy.data.objects.new(name,d);bpy.context.scene.collection.objects.link(ob);ob.location=coord(pos);ob.rotation_euler=(Vector(coord(target))-ob.location).to_track_quat('-Z','Y').to_euler()
def sphere(name,p,r,m):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=r,location=coord(p));ob=bpy.context.object;ob.name=name;ob.data.materials.append(m)
    for f in ob.data.polygons:f.use_smooth=True
    return ob
def imported(path,name,p=(0,0,0),scale=1):
    sc=bpy.context.scene;old=set(sc.objects);bpy.ops.import_scene.gltf(filepath=str(path));new=set(sc.objects)-old
    root=empty(name,p);root.scale=(scale,scale,scale)
    for ob in new:
        if ob.parent not in new:ob.parent=root
    return root
def stars():
    m=mat(bpy.context.scene.name+'_Starlight',(.6,.77,1),0,.5,3)
    r=random.Random(317)
    # Fixed native mesh stars, no image or external astronomy data.
    for i in range(130):
        x,y,z=r.uniform(-180,180),r.uniform(-75,120),r.uniform(170,220)
        radius=r.uniform(.025,.11)
        mesh('Distant star',[(x-radius,y-radius,z),(x+radius,y-radius,z),(x,y+radius,z)],[(0,1,2)],m)
def setup(sc,pos,target,lens=42):
    camera(sc,pos,target,lens);sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.002,.005,.013,1);sc.world.node_tree.nodes['Background'].inputs[1].default_value=.15
    sc.render.engine='CYCLES';sc.cycles.samples=48;sc.cycles.use_denoising=True
    sc.render.resolution_x=1536;sc.render.resolution_y=864;sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG';sc.view_settings.look='AgX - Medium High Contrast'
def a_station():
    sc=scene('A ECLIPSE RELAY Distress');setup(sc,(53,30,-110),(0,3,0),43);stars()
    dark=mat('Station_Graphite',(.028,.038,.055),.7,.39);alloy=mat('Station_Alloy',(.19,.25,.3),.8,.3);amber=mat('Station_Amber',(1,.26,.025),.2,.4,4)
    planet=mat('Eclipsed_Planet',(.008,.014,.03),.03,.8)
    sphere('Eclipsed planetary limb',(20,40,155),73,planet)
    # Thin luminous atmospheric limb behind the planet.
    atmospheric=mat('Atmospheric_Rim',(.02,.18,.47),0,.5,1.8)
    for i in range(96):
        a=i*math.tau/96;b=(i+1)*math.tau/96
        beam('Atmospheric crescent',(20+73.35*math.cos(a),40+73.35*math.sin(a),156),(20+73.35*math.cos(b),40+73.35*math.sin(b),156),.13,atmospheric,6)
    imported(EXAMPLE/'art/space-course/jump-ring.glb','Station docking aperture',(0,4,0),8)
    for s in [-1,1]:
        box('Station service spine',(s*28,4,4),(12,7,12),dark,.3)
        box('Station inhabited band',(s*28,7.7,-.5),(11,.5,3),alloy,.08)
        for x in range(4):box('Warm station port',(s*(24+x*2),5.2,-2.1),(.55,1,.08),amber,.02)
        beam('Dock radial load member',(s*19,-5,1),(s*30,-13,5),.4,alloy,8)
        for y in [-13,21]:
            box('Station radiator wing',(s*31,y,10),(15,10,.6),dark,.1)
            for x in range(7):box('Radiator blade',(s*(24.5+x*2),y,9.55),(.2,9,.15),alloy,.02)
    # Original stranded rescue tug, visually distinct from racing bikes.
    tug=empty('Stranded rescue tug',(11,-7,-16))
    before=set(sc.objects)
    orange=mat('Tug_RescueOrange',(.75,.16,.025),.45,.32);glass=mat('Tug_Glass',(.012,.08,.11),.7,.2);ion=mat('Tug_ColdIon',(.01,.45,.75),.2,.4,1.2)
    loft('Tug cargo hull',[(-3,1,-.7,.9,0),(1,1.4,-.8,1.2,0),(3,.8,-.5,1,0)],orange,.08)
    loft('Tug canopy',[(.7,.7,.8,1.6,0),(2,.9,.6,1.5,0),(2.8,.6,.4,1,0)],glass,.05)
    for s in [-1,1]:
        beam('Tug engine pod',(s*1.6,0,-2.3),(s*1.6,0,.4),.52,alloy,12)
        beam('Inactive tug core',(s*1.6,0,-2.35),(s*1.6,0,-2.38),.3,ion,12)
        beam('Tug rescue boom',(s*1.1,.1,1.7),(s*2.5,-.1,3.4),.12,alloy,8)
        beam('Tug claw',(s*2.5,-.1,3.4),(s*1.9,-.1,3.8),.12,alloy,8)
    sphere('Tug distress lamp',(0,1.6,-.9),.2,amber)
    for ob in set(sc.objects)-before:ob.parent=tug
    tug.rotation_euler.y=.2;tug.rotation_euler.z=-.18
    light('Station cold key',(0,45,-40),(0,4,0),90000,45,(.38,.65,1))
    light('Amber sun',(-70,75,80),(0,0,0),300000,60,(1,.43,.16))
    light('Tug rescue fill',(20,2,-25),(11,-7,-16),9000,12,(.36,.65,1))
    return sc
def b_dashboard():
    sc=scene('B ISKRA Distress Console');setup(sc,(.91,1.05,-.7),(0,.59,.12),57)
    imported(EXAMPLE/'models/iskra-01-r2-baked.glb','Iskra cockpit')
    dark=mat('Console_Dark',(.015,.026,.038),.6,.35);alloy=mat('Console_Alloy',(.26,.32,.35),.8,.3);amber=mat('Console_Amber',(1,.19,.005),.2,.3,1.3);red=mat('Distress_Red',(1,.025,.009),.2,.25,2)
    box('Inset mechanical console',(0,.62,.1),(.42,.065,.25),alloy,.025)
    box('Recessed amber instruments',(0,.657,.095),(.37,.014,.2),dark,.012)
    for i in range(4):box('Amber charge bar',(-.151+i*.021,.668,.1),(.009,.008,.04+(.014*i)),amber,.001)
    for x in [.015,.125]:
        beam('Machined analog gauge bezel',(x,.665,.102),(x,.678,.102),.052,alloy,32)
        beam('Recessed analog gauge glass',(x,.679,.102),(x,.680,.102),.045,dark,32)
        for i in range(9):
            angle=(-.8+i*.58)
            beam('Amber radial gauge tick',(x+.034*math.cos(angle),.681,.102+.034*math.sin(angle)),(x+.04*math.cos(angle),.681,.102+.04*math.sin(angle)),.0018,amber,6)
        beam('Amber mechanical needle',(x-.015,.684,.09),(x+.029,.684,.125),.0019,amber,6)
    for s in [-1,1]:
        beam('Machined console toggle',(s*.16,.665,.01),(s*.16,.692,.01),.014,alloy,10)
        sphere('Console fastening',(s*.18,.658,.185),.008,alloy)
    beam('Distress beacon mounting',(.29,.52,.17),(.29,.72,.17),.04,alloy,16)
    beam('Distress beacon glass',(.29,.72,.17),(.29,.81,.17),.038,red,16)
    box('Worn metallic hangar wall',(0,.5,2),(8,4,.3),dark,.05)
    for s in [-1,1]:box('Distant hangar light',(s*1.3,1.3,1.82),(.05,1.5,.05),amber,.01)
    light('Console softbox',(0,2,-1),(0,.6,.1),26,1,(.37,.64,1))
    light('Console warm rim',(-1,1,1),(0,.6,.1),40,1,(1,.4,.12))
    light('Beacon local bounce',(.3,.9,.15),(.1,.6,.1),4,.18,(1,.05,.01))
    return sc
def c_launch():
    sc=scene('C ISKRA Launch Vector');setup(sc,(2.2,2.2,-8),(0,1,8),32);stars()
    dark=mat('Hangar_Graphite',(.024,.033,.05),.65,.38);alloy=mat('Hangar_Titanium',(.16,.22,.28),.8,.32);cyan=mat('Launch_EdgeLight',(.025,.6,.85),.2,.3,3);warm=mat('Launch_Amber',(1,.25,.02),.2,.4,2)
    imported(EXAMPLE/'models/iskra-01-r2-baked.glb','Iskra launch hero',(0,.4,0))
    box('Launch hangar floor',(0,-.2,-4),(15,.3,18),dark,.08)
    for s in [-1,1]:
        box('Hangar structural wall',(s*7,3,-4),(.6,6,18),dark,.06)
        for z in [-10,-5,0,5]:
            box('Hangar rib',(s*6.6,2.8,z),(.35,5.8,.4),alloy,.04)
            box('Hangar rib light',(s*6.39,2.8,z),(.04,3.6,.1),cyan,.01)
        beam('Launch runway edge',(s*2.4,.025,-12),(s*2.4,.025,6),.025,warm,8)
    # Thin unsupported ribbon continues into space, rises, and bends right.
    for i in range(32):
        z=5+i*3;zn=z+3;x=.0017*(z-5)**2;xn=.0017*(zn-5)**2;y=.0012*(z-5)**2;yn=.0012*(zn-5)**2
        mesh('Suspended ribbon deck',[(x-2.4,y,z),(x+2.4,y,z),(xn+2.4,yn,zn),(xn-2.4,yn,zn)],[(0,1,2,3)],alloy)
        for s in [-1,1]:beam('Ribbon edge illumination',(x+s*2.4,y+.045,z),(xn+s*2.4,yn+.045,zn),.025,cyan,6)
    for s in [-1,1]:
        loft('Ignition plume',[(-2.1,.06,.7,.79,s*.6375),(-2.8,.11,.66,.82,s*.6375),(-4.2,.008,.71,.76,s*.6375)],cyan,0)
    light('Hangar hero key',(0,6,-4),(0,.7,0),1700,5,(.5,.72,1))
    light('Launch warm kick',(-5,2,1),(0,.5,0),1000,4,(1,.4,.13))
    sphere('Distant blue world',(-35,18,155),28,mat('DistantWorld',(.015,.08,.14),.05,.7))
    light('World rim',(-70,80,100),(-35,18,155),400000,65,(.4,.65,1))
    return sc

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path(__file__).resolve().parent);p.add_argument('--only',default='');a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []);a.out.mkdir(parents=True,exist_ok=True)
    for name,build in [('a-station-eclipse',a_station),('b-iskra-distress',b_dashboard),('c-hangar-launch',c_launch)]:
        if a.only and a.only!=name:continue
        sc=build();sc.render.filepath=str(a.out/(name+'.png'));bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'dock17-intro-editable.blend'))
