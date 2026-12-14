"""Original Blender campaign I2V shots: Relay, Eclipse, rescue epilogue."""
import argparse,math,sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_intro import scene,mat,mesh,box,beam,loft,empty,coord,sphere,imported,stars,setup,light,a_station,EXAMPLE

def relay():
    sc=scene('D RELAY Transmitter');setup(sc,(15,9,-27),(0,5,12),39);stars()
    dark=mat('RelayMast_Graphite',(.025,.04,.06),.7,.38);metal=mat('RelayMast_Titanium',(.25,.34,.4),.85,.3);amber=mat('RelayMast_Transmission',(1,.22,.012),.2,.3,3);cyan=mat('RelayMast_Edge',(.025,.55,.8),.15,.25,2)
    imported(EXAMPLE/'models/iskra-01-r2-baked.glb','Iskra approaches transmitter',(0,.4,-1))
    # Thin ribbon terminates at a small free-standing transmitter island.
    box('Relay transmitter platform',(0,-.35,14),(11,.6,11),dark,.1)
    box('Relay access ribbon',(0,-.1,-5),(5,.18,28),dark,.02)
    for s in [-1,1]:
        beam('Relay runway edge',(s*2.45,.025,-18),(s*2.45,.025,10),.03,cyan,8)
        beam('Comms mast upright',(s*.85,0,15),(s*.85,13,15),.16,metal,8)
        for y in [1,4,7,10]:
            beam('Comms diagonal brace',(s*.85,y,15),(-s*.85,y+2.6,15),.06,metal,8)
        for y in [6,9.5,12.8]:
            beam('Transmitter radial antenna',(0,y,15),(s*3.8,y,15),.07,metal,8)
            beam('Transmitter active line',(s*1.1,y+.1,15),(s*3.5,y+.1,15),.035,amber,8)
    beam('Transmitter luminous mast spine',(0,2,14.86),(0,14.7,14.86),.055,amber,12)
    sphere('Relay transmission beacon',(0,14.7,14.86),.17,amber)
    # Original shallow segmented communications dish faces the approaching bike.
    v=[(0,9,13.7)];segments=40
    for r in [1.1,2.25,3.1]:
        for i in range(segments):
            a=i*math.tau/segments;v.append((math.cos(a)*r,9+math.sin(a)*r,13.7+.085*r*r))
    f=[]
    for i in range(segments):f.append((0,1+i,1+(i+1)%segments))
    for ring in range(2):
        for i in range(segments):
            j=1+ring*segments+i;k=1+ring*segments+(i+1)%segments;f.append((j,j+segments,k+segments,k))
    mesh('Segmented relay dish',v,f,metal)
    beam('Dish active feed',(0,9,13.6),(0,9,12.7),.09,dark,12);sphere('Dish transmission focus',(0,9,12.65),.12,amber)
    light('Relay cold key',(0,18,-10),(0,5,10),14000,18,(.3,.6,1))
    light('Relay warm signal bounce',(-4,10,8),(0,7,15),4500,8,(1,.36,.12))
    return sc
def eclipse():
    sc=scene('E ECLIPSE Navigation Awake');setup(sc,(5,9,-31),(0,5,12),40);stars()
    dark=mat('EclipseVoid',(.007,.01,.022),.05,.85);rim=mat('Eclipse_Atmosphere',(.035,.16,.52),.05,.7,1.2)
    sphere('Eclipsed world',(5,18,115),48,dark)
    # Partial atmospheric arc provides a restrained blue limb in the dark.
    for i in range(48):
        a=.28+i*math.pi/70;b=.28+(i+1)*math.pi/70
        beam('Eclipse thin luminous limb',(5+48.1*math.cos(a),18+48.1*math.sin(a),114),(5+48.1*math.cos(b),18+48.1*math.sin(b),114),.075,rim,6)
    for s in [-1,1]:
        imported(EXAMPLE/'art/space-course/jump-ring.glb','Navigation ring L' if s<0 else 'Navigation ring R',(s*5.1,5.1,12+2*s),1.25)
    metal=mat('EclipseRibbon',(.025,.045,.07),.7,.4);edge=mat('EclipseRouteLumen',(.02,.45,.85),.2,.3,2.3)
    mesh('Thin approach ribbon',[(-2.2,0,-22),(2.2,0,-22),(2.2,0,5),(-2.2,0,5)],[(0,1,2,3)],metal)
    for s in [-1,1]:beam('Approach navigation line',(s*2.2,.03,-22),(s*2.2,.03,5),.025,edge,8)
    light('Eclipse navigation reveal',(0,19,-12),(0,5,12),2200,18,(.18,.4,1))
    light('Eclipse warm rim',(17,20,30),(0,5,12),8000,20,(1,.27,.07))
    return sc
def epilogue():
    # Reuse the authored rescue station: a new warm camera resolves the tug arrival.
    sc=a_station();sc.name='F HOME Warm Dock Arrival'
    sc.camera.location=coord((25,7,-43));target=Vector(coord((10,-7,-9)));sc.camera.rotation_euler=(target-sc.camera.location).to_track_quat('-Z','Y').to_euler();sc.camera.data.lens=38
    gold=mat('Home_HabitatLight',(1,.42,.08),.1,.3,2.2);white=mat('Home_WarmCeramic',(.57,.54,.45),.35,.4);glass=mat('Home_WindowGlass',(.018,.12,.16),.45,.24)
    # Lit docking walkway and small habitat windows imply safe passenger arrival.
    box('Rescue docking walkway',(10,-10,-9),(13,.4,13),white,.08)
    for s in [-1,1]:
        beam('Warm landing guide',(10+s*5,-9.75,-15),(10+s*5,-9.75,-3),.045,gold,8)
        box('Passenger receiving habitat',(10+s*6.7,-6.4,-7),(2.2,5.8,9),white,.12)
        for j in range(5):
            box('Occupied warm habitat window',(10+s*5.55,-5.4,-10+j*1.35),(.045,1,.7),gold,.03)
    # Two soft silhouettes visible in a broad tug window; no facial detail or text.
    box('Tug cabin warm window',(11,-5.8,-14.4),(1.7,.7,.045),gold,.05)
    silhouette=mat('Passenger_Silhouette',(.025,.035,.045),.05,.7)
    for x in [10.65,11.27]:
        sphere('Rescued passenger silhouette head',(x,-5.63,-14.45),.105,silhouette)
        box('Rescued passenger silhouette shoulders',(x,-5.89,-14.46),(.3,.26,.045),silhouette,.06)
    light('Warm safe dock',(10,3,-12),(10,-8,-9),6500,12,(1,.5,.18))
    light('Warm occupied cabin',(11,-4.5,-13),(11,-6,-16),900,3,(1,.55,.24))
    return sc

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--only',default='');a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
    for name,build in [('d-relay-transmitter',relay),('e-eclipse-rings',eclipse),('f-warm-docking',epilogue)]:
        if a.only and a.only!=name:continue
        sc=build();sc.render.resolution_x=1152;sc.render.resolution_y=648;sc.cycles.samples=32;sc.render.filepath=str(a.out/(name+'.png'));bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'campaign-shots-editable.blend'))
