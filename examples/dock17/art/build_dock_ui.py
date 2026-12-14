"""Original Dock17 physical UI kit, real transparent Blender Cycles renders.
Run blender --background --factory-startup --python-exit-code 1 --python art/build_dock_ui.py
Separate retained editable scenes per image, no labels and no third-party asset input.
"""
import bpy
import math
import json
from pathlib import Path
from mathutils import Vector

BASE=Path(__file__).resolve().parents[1]
OUT=BASE/'art/ui'; QA=BASE/'.runs/aaa-preview/ui-art'
OUT.mkdir(parents=True,exist_ok=True); QA.mkdir(parents=True,exist_ok=True)

def material(name,color,metal=.7,rough=.32,emission=0,texture=False):
    m=bpy.data.materials.new(name);m.use_nodes=True
    n=m.node_tree.nodes;p=n.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1);p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    p.inputs['Emission Color'].default_value=(*color,1);p.inputs['Emission Strength'].default_value=emission
    if texture:
        noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=100
        bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.17;bump.inputs['Distance'].default_value=.025
        m.node_tree.links.new(noise.outputs['Fac'],bump.inputs['Height']);m.node_tree.links.new(bump.outputs['Normal'],p.inputs['Normal'])
    m.diffuse_color=(*color,1);return m

M={'alloy':material('Graphite machined alloy',(.055,.075,.09),texture=True),
   'edge':material('Brushed titanium edge',(.23,.3,.33),.8,.27),
   'black':material('Soft touch recessed rubber',(.009,.015,.02),.1,.59,texture=True),
   'cyan':material('Ice cyan practical',(.025,.65,.83),.25,.25,1.7),
   'amber':material('Warm amber practical',(.95,.26,.025),.25,.3,1.5),
   'paint':material('Amber safety ceramic',(.55,.15,.018),.3,.36,texture=True)}

def finish(o,key,bev=0):
    o.data.materials.append(M[key])
    if bev:
        mod=o.modifiers.new('Precision edge bevel','BEVEL');mod.width=bev;mod.segments=3
        bpy.context.view_layer.objects.active=o;bpy.ops.object.modifier_apply(modifier=mod.name)
        mod=o.modifiers.new('Weighted normals','WEIGHTED_NORMAL');bpy.ops.object.modifier_apply(modifier=mod.name)
    return o
def box(name,p,s,key='alloy',bev=.04):
    bpy.ops.mesh.primitive_cube_add(size=1,location=p);o=bpy.context.object;o.name=name;o.scale=s
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);return finish(o,key,bev)
def disk(name,p,r,depth,key='alloy',verts=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=depth,location=p)
    o=bpy.context.object;o.name=name;return finish(o,key,.025)
def ring(name,p,r,t,key='edge'):
    bpy.ops.mesh.primitive_torus_add(major_segments=96,minor_segments=12,location=p,major_radius=r,minor_radius=t)
    o=bpy.context.object;o.name=name
    for f in o.data.polygons:f.use_smooth=True
    return finish(o,key)
def screw(x,y,z):
    disk('Captive titanium fastener',(x,y,z),.045,.02,'edge',24)
    box('Fastener slot',(x,y,z+.015),(.052,.012,.008),'black',.003)
def frame(w,h,t=.12):
    for s in [-1,1]:
        box('Horizontal structural rail',(0,s*(h/2-t/2),0),(w,t,.12),'alloy',.04)
        box('Vertical structural rail',(s*(w/2-t/2),0,0),(t,h-.12,.12),'alloy',.04)
        box('Inlaid upper lower luminous trim',(0,s*(h/2-.045),.072),(w-.38,.015,.014),'cyan',.005)
    for x in [-w/2+.095,w/2-.095]:
        for y in [-h/2+.095,h/2-.095]:screw(x,y,.08)
def plate(w,h,key='alloy'):
    box('Brushed plate outer rim',(0,0,0),(w,h,.17),'edge',.1)
    box('Recessed dark operating face',(0,0,.06),(w-.1,h-.1,.14),key,.08)
    for x in [-w/2+.16,w/2-.16]:
        screw(x,0,.15)
    for s in [-1,1]:
        box('Practical edge',(0,s*(h/2-.11),.145),(w-.5,.025,.025),'cyan',.01)

assets=[('button-frame',256,96,3.6),('panel-frame',256,192,3.6),('stick-base',192,192,2.6),
        ('stick-cap',128,128,2.2),('brake-button',128,128,2.2),('boost-button',256,96,3.6),('hud-trim',256,96,3.6)]
manifest=[]
for name,width,height,view_width in assets:
    scene=bpy.data.scenes.new('Dock17 UI '+name);bpy.context.window.scene=scene
    scene.world=bpy.data.worlds.new(name+' soft studio');scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.09,.13,.17,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=.6
    if name=='panel-frame':frame(3.25,2.35,.16)
    elif name=='button-frame':frame(3.25,1.03,.13)
    elif name=='stick-base':
        disk('Solid recessed gimbal body',(0,0,0),1.12,.18,'alloy')
        disk('Gimbal rubber diaphragm',(0,0,.08),.92,.11,'black')
        ring('Bright machined outer rim',(0,0,.095),1.08,.035,'edge')
        ring('Cyan gimbal practical',(0,0,.13),.98,.018,'cyan')
        ring('Internal concentric grip groove',(0,0,.15),.69,.025,'alloy')
        for i in range(48):
            a=i*math.tau/48;r=1.04
            o=box('Engraved radial index',(r*math.sin(a),r*math.cos(a),.12),(.014,.065 if i%4 else .1,.012),'edge' if i%4 else 'cyan',.004)
            o.rotation_euler.z=-a
    elif name=='stick-cap':
        disk('Thumb cap knurled body',(0,0,0),.87,.24,'alloy')
        disk('Soft touch cap crown',(0,0,.13),.73,.12,'black')
        ring('Cyan thumb rim',(0,0,.17),.8,.027,'cyan')
        for i in range(32):
            a=i*math.tau/32;r=.82
            o=box('Machined thumb grip',(r*math.sin(a),r*math.cos(a),.16),(.025,.095,.045),'edge',.01);o.rotation_euler.z=-a
        for x in [-.23,0,.23]:box('Tactile centre groove',(x,0,.2),(.045,.42,.025),'alloy',.02)
    elif name=='brake-button':
        box('Pedal steel backing',(0,0,0),(1.75,1.85,.15),'edge',.15)
        box('Recessed amber pedal',(0,0,.07),(1.58,1.67,.16),'paint',.12)
        for y in [-.6,-.35,-.1,.15,.4,.65]:box('Horizontal antislip tread',(0,y,.17),(1.22,.07,.06),'black',.025)
        for x in [-.72,.72]:box('Amber pedal status edge',(x,0,.17),(.035,1.25,.025),'amber',.01)
    elif name=='boost-button':
        plate(3.25,1.03)
        for x in [-1.17,1.17]:
            for s in [-1,1]:
                o=box('Boost directional luminous chevron',(x,s*.12,.18),(.05,.32,.04),'cyan',.014);o.rotation_euler.z=s*.6
    else:
        for s in [-1,1]:
            box('Telemetry floating end bracket',(s*1.5,0,0),(.15,.9,.12),'edge',.045)
            box('Telemetry side practical',(s*1.48,0,.08),(.028,.55,.02),'cyan',.01)
            box('Telemetry top corner',(s*1.29,.42,0),(.52,.12,.12),'alloy',.035)
            box('Telemetry bottom corner',(s*1.29,-.42,0),(.52,.12,.12),'alloy',.035)
    for idx,(p,color,power,size) in enumerate([((-3,-4,7),(.65,.85,1),500,5),((3,2,6),(1,.72,.43),350,4)]):
        data=bpy.data.lights.new(name+' studio '+str(idx),'AREA');data.energy=power;data.color=color;data.shape='DISK';data.size=size
        o=bpy.data.objects.new(data.name,data);scene.collection.objects.link(o);o.location=p;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
    data=bpy.data.cameras.new(name+' orthographic');cam=bpy.data.objects.new(data.name,data);scene.collection.objects.link(cam)
    cam.location=(0,0,8);data.type='ORTHO';data.ortho_scale=view_width;scene.camera=cam
    scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=16
    scene.render.film_transparent=True;scene.render.resolution_x=width;scene.render.resolution_y=height;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.render.image_settings.color_depth='8';scene.render.image_settings.compression=100
    scene.render.filepath=str(OUT/(name+'.png'));scene.view_settings.view_transform='AgX'
    bpy.ops.render.render(write_still=True)
    manifest.append({'name':name,'path':'art/ui/'+name+'.png','width':width,'height':height,'bytes':(OUT/(name+'.png')).stat().st_size})
bpy.ops.wm.save_as_mainfile(filepath=str(QA/'dock17-machined-ui.blend'))
(QA/'manifest.json').write_text(json.dumps({'renderer':'Blender '+bpy.app.version_string+' Cycles CPU 16 samples','assets':manifest,'totalBytes':sum(x['bytes'] for x in manifest),'acceptance':'Rendered assets; alpha crop and integration inspection pending'},indent=2)+'\n')
print('UI_ART_RECEIPT '+json.dumps(manifest))
