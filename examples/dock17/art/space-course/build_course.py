"""Original Dock17 course hardware. Run with Blender --background --python-exit-code 1 --python this_file -- --out DIR --evidence DIR.

No scene/data is deleted. Each asset has an isolated scene. Coordinates in all
geometry helpers use the delivered glTF basis: X right, Y up, Z forward.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def xyz(p):
    return (p[0], -p[2], p[1])


def material(name, rgb, metallic=0, roughness=.35, emission=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    bs = m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*rgb, 1)
    bs.inputs['Metallic'].default_value = metallic
    bs.inputs['Roughness'].default_value = roughness
    bs.inputs['Emission Color'].default_value = (*rgb, 1)
    bs.inputs['Emission Strength'].default_value = emission
    return m


def mesh(name, vertices, faces, mat, bevel=0):
    data = bpy.data.meshes.new(name)
    data.from_pydata([xyz(v) for v in vertices], [], faces)
    data.update()
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    data.materials.append(mat)
    if bevel:
        mod = ob.modifiers.new('Machined edge radius', 'BEVEL')
        mod.width = bevel
        mod.segments = 2
        mod = ob.modifiers.new('Weighted surface normals', 'WEIGHTED_NORMAL')
        mod.keep_sharp = True
    return ob


def box(name, center, size, mat, bevel=.02):
    x,y,z = center
    a,b,c = (v/2 for v in size)
    vertices = [(x+sx*a,y+sy*b,z+sz*c) for sx,sy,sz in
                [(-1,-1,-1),(-1,-1,1),(-1,1,-1),(-1,1,1),(1,-1,-1),(1,-1,1),(1,1,-1),(1,1,1)]]
    faces = [(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3),(0,2,3,1),(4,5,7,6)]
    return mesh(name, vertices, faces, mat, bevel)


def arc(name, ri, ro, z0, z1, start, stop, mat, bevel=.012, steps=12):
    vertices=[]
    for i in range(steps+1):
        a=start+(stop-start)*i/steps
        for r,z in [(ri,z0),(ro,z0),(ri,z1),(ro,z1)]:
            vertices.append((r*math.cos(a),r*math.sin(a),z))
    faces=[]
    for i in range(steps):
        j=i*4; k=j+4
        faces.extend([(j,k,k+1,j+1),(j+2,j+3,k+3,k+2),(j,j+2,k+2,k),(j+1,k+1,k+3,j+3)])
    faces.extend([(0,1,3,2),(steps*4,steps*4+2,steps*4+3,steps*4+1)])
    # Arc segmentation already supplies its silhouette. Keep a deliberately lean
    # shell: micro bevel topology is invisible at course shot scale.
    return mesh(name,vertices,faces,mat,0)


def new_scene(name):
    sc=bpy.data.scenes.new(name)
    bpy.context.window.scene=sc
    sc.world=bpy.data.worlds.new(name+'_World')
    sc.world.use_nodes=True
    sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.015,.022,.045,1)
    sc.world.node_tree.nodes['Background'].inputs[1].default_value=.35
    return sc


def ring():
    new_scene('DOCK17_JumpRing')
    dark=material('Gate_Carbon',(.022,.033,.051),.72,.3)
    silver=material('Gate_Titanium',(.44,.53,.61),.82,.26)
    ceramic=material('Gate_Ceramic',(.62,.67,.67),.4,.32)
    emit=material('Gate_Emission',(.18,.85,1),.25,.23,3.2)
    warm=material('Gate_IndexAmber',(1,.35,.06),.35,.3,1.7)
    # 4.7m clear opening. The inner guide rail remains continuous; shell seams are visible.
    arc('InnerGuide',2.35,2.405,-.115,.115,0,math.tau,silver,.012,96)
    for i in range(12):
        start=i*math.tau/12+.018
        stop=(i+1)*math.tau/12-.018
        arc(f'OuterShell_{i:02}',2.48,2.87,-.17,.17,start,stop,dark,.025,6)
        arc(f'ArmorPlate_{i:02}',2.64,2.9,-.19,-.08,start+.025,stop-.025,ceramic if i%3==0 else silver,.018,6)
        arc(f'LuminousGuide_{i:02}',2.42,2.485,-.2,-.14,start+.03,stop-.03,emit,.006,6)
        arc(f'RearGuide_{i:02}',2.42,2.475,.14,.19,start+.03,stop-.03,emit,.006,6)
        # Radial stanchions connect a thin bright inner rail to the hard shell.
        a=(start+stop)/2
        for z in [-.20,.20]:
            arc(f'Latch_{i:02}_{z}',2.39,2.7,z-.025,z+.025,a-.024,a+.024,dark,.008,2)
        if i in [2,5,8,11]:
            arc(f'Index_{i:02}',2.76,2.905,-.222,-.191,a-.065,a+.065,warm,.005,3)
    return bpy.context.scene


def ramp():
    new_scene('DOCK17_SplitRamp')
    dark=material('Ramp_Carbon',(.023,.036,.054),.65,.32)
    top=material('Ramp_Deck',(.21,.29,.35),.7,.4)
    white=material('Ramp_EdgeCeramic',(.67,.71,.68),.45,.3)
    emit=material('Ramp_Emission',(.22,.9,1),.2,.28,2.4)
    amber=material('Ramp_Amber',(1,.37,.07),.3,.32,1.4)
    # Paired inclined deck, shallow central split; usable as a jump lip or landing edge.
    for side in [-1,1]:
        lo,hi=sorted([side*.13,side*2.85])
        v=[(lo,0,-2.1),(hi,0,-2.1),(hi,0,2.1),(lo,0,2.1),
           (lo,.14,-2.1),(hi,.14,-2.1),(hi,1.05,2.1),(lo,1.05,2.1)]
        mesh(f'DeckHalf_{side}',v,[(0,3,2,1),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],dark,.035)
        mesh(f'InclinedSurface_{side}',[v[4],v[5],v[6],v[7]],[(0,1,2,3)],top)
        # Edge strips follow exact slope and make the lip readable at game scale.
        for x in [side*.21,side*2.75]:
            mesh(f'GuideRail_{side}_{x}',[(x-.025,.155,-2.03),(x+.025,.155,-2.03),(x+.025,1.067,2.03),(x-.025,1.067,2.03)],[(0,1,2,3)],emit)
        box(f'LandingLip_{side}',(side*1.49,1.015,2.12),(2.69,.15,.18),white,.025)
        for j in range(5):
            z=-1.7+j*.72
            y=.14+(z+2.1)*.91/4.2+.006
            box(f'TractionInset_{side}_{j}',(side*1.48,y,z),(2.25,.016,.032),dark,.003)
        for j in range(3):
            box(f'LipIndex_{side}_{j}',(side*(.6+j*.72),1.102,2.13),(.25,.018,.13),amber,.006)
        for z in [-1.5,.1,1.5]:
            h=.14+(z+2.1)*.91/4.2
            box(f'SideBrace_{side}_{z}',(side*2.87,h*.42,z),(.12,h*.65,.17),white,.012)
    return bpy.context.scene


def export(sc,path):
    # Preserve every editable source piece. Build new evaluated material batches in
    # a separate scene without join/delete operators, for five runtime draw calls.
    bpy.context.window.scene=sc
    dg=bpy.context.evaluated_depsgraph_get()
    groups={}
    for ob in sc.objects:
        if ob.type!='MESH': continue
        evaluated=ob.evaluated_get(dg)
        data=evaluated.data
        mat=ob.data.materials[0]
        vertices,faces=groups.setdefault(mat.name,([],[]))
        offset=len(vertices)
        vertices.extend([tuple(ob.matrix_world@v.co) for v in data.vertices])
        faces.extend([tuple(offset+i for i in face.vertices) for face in data.polygons])
    delivery=bpy.data.scenes.new(sc.name+'_Delivery')
    bpy.context.window.scene=delivery
    for name,(vertices,faces) in groups.items():
        data=bpy.data.meshes.new(name+'_Batch')
        data.from_pydata(vertices,[],faces);data.update()
        data.materials.append(bpy.data.materials[name])
        ob=bpy.data.objects.new(name+'_Batch',data)
        delivery.collection.objects.link(ob)
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,use_active_scene=True,export_apply=True,export_yup=True)
    bpy.context.window.scene=sc


def preview(sc,path):
    bpy.context.window.scene=sc
    cam_data=bpy.data.cameras.new(sc.name+'_Camera')
    cam=bpy.data.objects.new(sc.name+'_Camera',cam_data)
    sc.collection.objects.link(cam)
    cam.location=xyz((7,5,10))
    target=Vector(xyz((0,.2,0)))
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    cam_data.type='ORTHO';cam_data.ortho_scale=8.8
    sc.camera=cam
    for name,pos,power,size in [('Key',(1,7,6),1700,7),('Rim',(-5,1,-4),2100,5),('Fill',(4,0,2),700,4)]:
        data=bpy.data.lights.new(sc.name+'_'+name,'AREA');data.energy=power;data.shape='DISK';data.size=size
        ob=bpy.data.objects.new(data.name,data);sc.collection.objects.link(ob);ob.location=xyz(pos)
        ob.rotation_euler=(target-ob.location).to_track_quat('-Z','Y').to_euler()
    sc.render.engine='CYCLES';sc.cycles.samples=32
    sc.render.resolution_x=900;sc.render.resolution_y=900;sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG';sc.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,default=Path(__file__).resolve().parent);parser.add_argument('--evidence',type=Path,required=True);parser.add_argument('--render',action='store_true')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    args.out.mkdir(parents=True,exist_ok=True);args.evidence.mkdir(parents=True,exist_ok=True)
    for name,build in [('jump-ring',ring),('split-ramp',ramp)]:
        sc=build();export(sc,args.out/(name+'.glb'))
        if args.render: preview(sc,args.evidence/(name+'.png'))
    bpy.ops.wm.save_as_mainfile(filepath=str(args.evidence/'course-editable.blend'))
