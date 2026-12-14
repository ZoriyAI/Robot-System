"""Original Dock17 garage bikes. Native Blender geometry, no imported bike assets.
All design coordinates are glTF metres (+Y up, +Z forward). Run in Blender 5.x:
blender -b --python-exit-code 1 --python build_garage.py -- --evidence ABS_DIR
"""
import argparse
import math
import sys
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

HERE=Path(__file__).resolve().parent
def coord(p):return (p[0],-p[2],p[1])
def scene(name):
    sc=bpy.data.scenes.new(name);bpy.context.window.scene=sc
    sc.world=bpy.data.worlds.new(name+'_World');sc.world.use_nodes=True
    sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.016,.025,.045,1)
    sc.world.node_tree.nodes['Background'].inputs[1].default_value=.3
    return sc
def mat(name,rgb,metal=.5,rough=.3,emission=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*rgb,1);m.use_nodes=True
    n=m.node_tree.nodes.get('Principled BSDF')
    for key,value in [('Base Color',(*rgb,1)),('Metallic',metal),('Roughness',rough),('Emission Color',(*rgb,1)),('Emission Strength',emission)]:n.inputs[key].default_value=value
    return m
def mesh(name,vertices,faces,material,bevel=0):
    data=bpy.data.meshes.new(name);data.from_pydata([coord(v) for v in vertices],[],faces);data.update()
    bm=bmesh.new();bm.from_mesh(data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(data);bm.free()
    ob=bpy.data.objects.new(name,data);bpy.context.scene.collection.objects.link(ob);data.materials.append(material)
    if bevel:
        m=ob.modifiers.new('Machined radii','BEVEL');m.width=bevel;m.segments=1
        m=ob.modifiers.new('Area weighted normals','WEIGHTED_NORMAL');m.keep_sharp=True
    return ob
def box(name,p,size,m,b=.015):
    x,y,z=p;w,h,d=(s/2 for s in size)
    return mesh(name,[(x+sx*w,y+sy*h,z+sz*d) for sx,sy,sz in [(-1,-1,-1),(-1,-1,1),(-1,1,-1),(-1,1,1),(1,-1,-1),(1,-1,1),(1,1,-1),(1,1,1)]],[(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3),(0,2,3,1),(4,5,7,6)],m,b)
def loft(name,rings,m,bevel=.009):
    # z, halfwidth, lowerY, upperY, centerX. Clipped octagonal cross sections.
    v=[]
    for z,w,lo,hi,x in rings:
        h=hi-lo
        v.extend([(x-w*.7,lo,z),(x+w*.7,lo,z),(x+w,lo+h*.24,z),(x+w,hi-h*.24,z),(x+w*.7,hi,z),(x-w*.7,hi,z),(x-w,hi-h*.24,z),(x-w,lo+h*.24,z)])
    faces=[tuple(reversed(range(8)))]
    for i in range(len(rings)-1):
        for j in range(8):faces.append((i*8+j,i*8+(j+1)%8,(i+1)*8+(j+1)%8,(i+1)*8+j))
    faces.append(tuple(range((len(rings)-1)*8,len(rings)*8)))
    return mesh(name,v,faces,m,bevel)
def beam(name,a,b,r,m,sides=12):
    av,bv=Vector(coord(a)),Vector(coord(b));axis=(bv-av).normalized()
    tangent=axis.cross(Vector((0,0,1)))
    if tangent.length<.01:tangent=axis.cross(Vector((0,1,0)))
    tangent.normalize();bitangent=axis.cross(tangent)
    v=[]
    for p in [av,bv]:
        for i in range(sides):
            q=p+r*(tangent*math.cos(i*math.tau/sides)+bitangent*math.sin(i*math.tau/sides))
            v.append((q.x,q.z,-q.y))
    faces=[tuple(reversed(range(sides))),tuple(range(sides,2*sides))]
    faces.extend([(i,(i+1)%sides,(i+1)%sides+sides,i+sides) for i in range(sides)])
    return mesh(name,v,faces,m)
def empty(name,p=(0,0,0),parent=None):
    previous=bpy.data.objects.get(name)
    if previous:previous.name=name+'_RetainedPreviousScene'
    ob=bpy.data.objects.new(name,None);bpy.context.scene.collection.objects.link(ob);ob.location=coord(p);ob.parent=parent
    return ob
def palette(id):
    amber=id=='vector'
    return {'body':mat(id+'_Armor',(.8,.32,.035) if amber else (.028,.095,.47),.65,.28),
        'accent':mat(id+'_Accent',(.018,.31,.29) if amber else (.65,.025,.035),.55,.3),
        'alloy':mat(id+'_Titanium',(.31,.4,.44),.83,.27),'dark':mat(id+'_Graphite',(.015,.022,.032),.4,.48),
        'glass':mat(id+'_Canopy',(.012,.055,.065),.65,.16),'light':mat(id+'_Ion',(.05,.8,.73) if amber else (.12,.4,1),.2,.24,2.5),
        'tail':mat(id+'_Tail',(1,.095,.02),.25,.3,1.5),'pilot':mat(id+'_Pilot',(.045,.052,.065),.25,.48)}
def cockpit(m,offset=.05):
    loft('Recessed saddle',[(-.95,.16,.42,.53,0),(-.55,.23,.4,.52,0),(.05,.17,.44,.51,0)],m['dark'])
    loft('Low flight canopy',[(offset,.18,.48,.57,0),(.4+offset,.24,.5,.79,0),(.83+offset,.16,.44,.63,0),(1.05+offset,.02,.39,.43,0)],m['glass'])
    beam('Handle yoke',(-.3,.56,.12),(.3,.56,.12),.027,m['alloy'])
    # Original crouched pilot: low recognisable helmet, torso and arms, no rig.
    loft('Pilot torso',[(-.78,.14,.51,.72,0),(-.39,.19,.58,.87,0),(-.08,.14,.7,.9,0)],m['pilot'],.018)
    loft('Pilot helmet',[(-.19,.11,.8,.98,0),(-.04,.14,.8,1.045,0),(.1,.1,.8,.99,0)],m['body'],.015)
    box('Helmet visor',(0,.956,.085),(.2,.045,.045),m['glass'],.01)
    for s in [-1,1]:
        beam('Pilot upper arm',(s*.15,.79,-.25),(s*.25,.65,-.02),.058,m['pilot'])
        beam('Pilot forearm',(s*.25,.65,-.02),(s*.28,.56,.15),.045,m['pilot'])
        beam('Pilot folded thigh',(s*.11,.56,-.74),(s*.22,.32,-.38),.077,m['pilot'])
        beam('Pilot calf',(s*.22,.32,-.38),(s*.26,.24,-.83),.052,m['pilot'])
        box('Control grip',(s*.28,.56,.12),(.13,.065,.075),m['dark'])
def exhaust(m,s,x,y,z,r=.15):
    beam('Armoured exhaust bell',(s*x,y,z+.14),(s*x,y,z),r*1.24,m['alloy'],16)
    beam('Recessed nozzle',(s*x,y,z-.002),(s*x,y,z-.012),r,m['dark'],16)
    beam('Ion engine core',(s*x,y,z-.013),(s*x,y,z-.018),r*.66,m['light'],16)
def vector():
    sc=scene('VECTOR Original authoring');m=palette('vector')
    loft('Narrow central keel',[(-1.85,.12,.17,.35,0),(-.7,.22,.13,.43,0),(.9,.17,.18,.44,0),(2.13,.018,.23,.29,0)],m['dark'])
    loft('Blade amber nose',[(.62,.2,.3,.52,0),(1.22,.26,.26,.48,0),(1.92,.1,.25,.37,0),(2.22,.015,.26,.29,0)],m['body'])
    loft('Nose racing stripe',[(.9,.048,.505,.521,0),(1.23,.06,.477,.49,0),(1.95,.018,.346,.356,0)],m['accent'],0)
    loft('Raised short tail',[(-1.72,.1,.44,.69,0),(-1.15,.23,.4,.7,0),(-.85,.19,.42,.52,0)],m['body'])
    cockpit(m)
    for s in [-1,1]:
        x=s*.49
        loft('Compact rear engine',[(-1.98,.18,.22,.51,x),(-1.28,.21,.19,.55,x),(-.6,.16,.22,.42,x),(-.31,.09,.26,.35,x)],m['accent'])
        loft('Engine amber shoulder',[(-1.76,.14,.46,.56,x),(-1.23,.2,.44,.61,x),(-.85,.16,.42,.52,x)],m['body'])
        for a,b in [((s*.16,.25,-1.5),(s*.49,.31,-.68)),((s*.49,.31,-.68),(s*.13,.26,.62)),((s*.49,.31,-.68),(s*.15,.46,-.1))]:beam('Open triangular titanium frame',a,b,.033,m['alloy'])
        loft('Independent steering ski',[(.43,.12,.14,.29,s*.36),(1.1,.1,.14,.31,s*.35),(1.55,.025,.2,.25,s*.28)],m['accent'])
        beam('Ski leading ion',(s*.36,.304,.93),(s*.29,.26,1.43),.013,m['light'],8)
        box('Foot rest',(s*.28,.23,-.78),(.15,.05,.41),m['alloy'])
        for z in [-1.48,-1.35,-1.22,-1.09]:box('Rear cooling fin',(x,.555,z),(.24,.035,.035),m['alloy'],.003)
        # Tall inboard stabilizer and V tail distinguish Vector from wide Manta.
        loft('Upright split V tail',[(-1.84,.027,.48,.92,s*.28),(-1.34,.035,.48,.76,s*.24),(-1.11,.025,.45,.54,s*.2)],m['accent'],.005)
        beam('Split tail lamp',(s*.27,.84,-1.78),(s*.23,.7,-1.35),.018,m['tail'],8)
        exhaust(m,s,.49,.355,-2.015,.135)
    return sc,{ 'socket_thruster_L':(-.49,.355,-2.035),'socket_thruster_R':(.49,.355,-2.035)}
def manta():
    sc=scene('MANTA Original authoring');m=palette('manta')
    loft('Long pressure keel',[(-2.29,.2,.17,.4,0),(-.8,.28,.14,.46,0),(.85,.24,.16,.48,0),(2.5,.025,.22,.33,0)],m['dark'])
    loft('Cobalt arrowhead nose',[(.57,.31,.3,.58,0),(1.35,.39,.27,.54,0),(2.18,.19,.24,.4,0),(2.57,.025,.25,.3,0)],m['body'])
    loft('Crimson nose inset',[(.94,.055,.565,.58,0),(1.48,.065,.51,.525,0),(2.38,.018,.335,.35,0)],m['accent'],0)
    loft('Long dorsal tail',[(-2.28,.1,.43,.6,0),(-1.54,.29,.38,.69,0),(-.95,.23,.42,.6,0)],m['body'])
    cockpit(m,.07)
    for s in [-1,1]:
        x=s*.77
        loft('Swept broad stabilizer',[(-1.99,.12,.29,.43,s*.89),(-1.25,.32,.27,.43,s*.65),(.16,.16,.26,.39,s*.4),(.57,.035,.27,.32,s*.28)],m['body'])
        loft('Long outer pontoon',[(-2.32,.19,.21,.54,x),(-1.45,.27,.18,.59,x),(-.4,.22,.2,.48,x),(.7,.1,.24,.39,x),(1.12,.024,.26,.32,x)],m['dark'])
        loft('Pontoon cobalt armour',[(-2.1,.15,.47,.59,x),(-1.38,.26,.43,.66,x),(-.35,.21,.39,.55,x),(.38,.1,.34,.45,x)],m['body'])
        loft('Side crimson slash',[(-2.19,.035,.33,.49,s*1.002),(-1.47,.04,.29,.5,s*1.027),(-.58,.025,.3,.44,s*.975)],m['accent'],.003)
        loft('Outboard horizontal tail blade',[(-2.13,.035,.48,.56,s*1.08),(-1.58,.08,.46,.58,s*1.02),(-.97,.035,.42,.48,s*.93)],m['alloy'],.005)
        for z in [-1.75,-1.58,-1.41,-1.24,-1.07]:box('Heat exchanger lamella',(x,.612,z),(.3,.032,.06),m['alloy'],.004)
        beam('Wide horizontal tail lamp',(s*.33,.59,-2.15),(s*.88,.59,-2.15),.022,m['tail'],8)
        beam('Outer edge ion tracing',(s*.82,.46,-.52),(s*.79,.39,.52),.016,m['light'],8)
        beam('Pontoon load brace',(s*.2,.26,-1.5),(s*.78,.32,-1.2),.055,m['alloy'])
        box('Low aero footrest',(s*.38,.24,-.65),(.27,.06,.65),m['accent'])
        exhaust(m,s,.77,.365,-2.35,.17)
    return sc,{'socket_thruster_L':(-.77,.365,-2.37),'socket_thruster_R':(.77,.365,-2.37)}
def batch_export(sc,out,sockets=None,group_name=None):
    bpy.context.window.scene=sc;dg=bpy.context.evaluated_depsgraph_get();groups={}
    for ob in sc.objects:
        if ob.type!='MESH':continue
        ev=ob.evaluated_get(dg);data=ev.data;mat=ob.data.materials[0];v,f=groups.setdefault(mat.name,([],[]));offset=len(v)
        v.extend([tuple(ob.matrix_world@p.co) for p in data.vertices]);f.extend([tuple(offset+i for i in p.vertices) for p in data.polygons])
    target=scene(sc.name+'_Delivery');root=empty('root_bike' if sockets else group_name or 'root_modules')
    for name,(v,f) in groups.items():
        data=bpy.data.meshes.new(name+'_Batch');data.from_pydata(v,[],f);data.update();data.materials.append(bpy.data.materials[name])
        ob=bpy.data.objects.new(name+'_Batch',data);target.collection.objects.link(ob);ob.parent=root
    for name,p in (sockets or {}).items():
        ob=empty(name,p,root);ob.rotation_euler.z=math.pi
    if sockets:
        empty('socket_cam_anchor',(0,.95,-1.3),root);empty('socket_pilot',(0,.47,.15),root)
    bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',use_active_scene=True,export_yup=True,export_apply=True,export_animations=False,export_cameras=False,export_lights=False,export_extras=True)
    bpy.context.window.scene=sc
def render(sc,path,angle='hero'):
    bpy.context.window.scene=sc
    floor=mat(sc.name+'_StudioFloor',(.027,.036,.052),.5,.32)
    box('Studio plinth',(0,-.075,0),(4.2,.1,6.2),floor,.08)
    camera=bpy.data.cameras.new(sc.name+'_Camera');ob=bpy.data.objects.new(camera.name,camera);sc.collection.objects.link(ob)
    ob.location=coord((4.2,3.1,-6.5) if angle=='hero' else (0,1.8,-7.5));target=Vector(coord((0,.45,0)))
    ob.rotation_euler=(target-ob.location).to_track_quat('-Z','Y').to_euler();camera.type='ORTHO';camera.ortho_scale=6.0;sc.camera=ob
    for name,p,power,size,color in [('Key',(0,6,-2),1600,6,(.74,.85,1)),('Strip',(-4,2,1),1300,4,(.24,.72,1)),('Warm',(4,2,3),1800,4,(1,.64,.35))]:
        d=bpy.data.lights.new(sc.name+name,'AREA');d.energy=power;d.shape='DISK';d.size=size;d.color=color
        light=bpy.data.objects.new(d.name,d);sc.collection.objects.link(light);light.location=coord(p);light.rotation_euler=(target-light.location).to_track_quat('-Z','Y').to_euler()
    sc.render.engine='CYCLES';sc.cycles.samples=48;sc.render.resolution_x=768;sc.render.resolution_y=768;sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG';sc.render.filepath=str(path);bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--evidence',type=Path,required=True);args=ap.parse_args(sys.argv[sys.argv.index('--')+1:]);args.evidence.mkdir(parents=True,exist_ok=True)
    for id,build in [('vector',vector),('manta',manta)]:
        sc,sockets=build();batch_export(sc,HERE/(id+'-source.glb'),sockets)
        render(sc,args.evidence/(id+'-cycles.png'))
    bpy.ops.wm.save_as_mainfile(filepath=str(args.evidence/'garage-editable.blend'))
