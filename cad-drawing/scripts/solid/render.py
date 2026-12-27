import bpy,math,json,sys
from mathutils import Vector
from pathlib import Path
base=Path(sys.argv[-1]);work=base/'mesh'
P=json.loads((base/'parameters.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.cycles.samples=20
sc.cycles.max_bounces=5
sc.cycles.use_denoising=False
sc.render.resolution_x=1700
sc.render.resolution_y=1220
sc.render.resolution_percentage=100
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
world=bpy.data.worlds.new('environment')
sc.world=world
world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.65,.71,.8,1)
world.node_tree.nodes['Background'].inputs[1].default_value=.55
def material(n,c,metal,rough):
    mat=bpy.data.materials.new(n)
    mat.use_nodes=True
    bs=mat.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=(*c,1)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    if n in ['cast','edge']:
        noise=mat.node_tree.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value=360
        bump=mat.node_tree.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.22
        bump.inputs['Distance'].default_value=.005
        mat.node_tree.links.new(noise.outputs['Fac'],bump.inputs['Height'])
        mat.node_tree.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
    return mat
mats={n:material(n,[v**1.6 for v in c],.38 if n in ['cast','edge'] else .86,.42 if n in ['cast','edge'] else .34) for n,c in P['materials'].items()}
for d in json.load(open(base/'parts.json')):
    if d['cover']: continue
    n=d['name']
    bpy.ops.wm.stl_import(filepath=str(work/(n+'.stl')),global_scale=.01)
    o=bpy.context.object
    o.location.x-=1.95
    o.data.materials.append(mats[d['mat']])
    be=o.modifiers.new('machined edge','BEVEL')
    be.width=.0035 if 'teeth' in n else .008
    be.segments=3
    be.limit_method='ANGLE'
    be.angle_limit=.5
    be.harden_normals=True
    wn=o.modifiers.new('normal','WEIGHTED_NORMAL')
    wn.keep_sharp=True
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-1.712))
bpy.context.object.data.materials.append(material('floor',(.76,.8,.86),.0,.65))
def aim(o,target=(0,0,0)):
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def light(pos,w,h,energy,color):
    bpy.ops.object.light_add(type='AREA',location=pos)
    o=bpy.context.object
    o.data.energy=energy;o.data.shape='RECTANGLE';o.data.size=w;o.data.size_y=h;o.data.color=color
    aim(o)
light((-4,-4,6),5,4,540,(1,.96,.91))
light((1,4,4),6,2,515,(.85,.94,1))
light((5,-2,2),1,5,330,(1,.98,.91))
light((-2,-6,.4),6,1,245,(.87,.94,1))
bpy.ops.object.camera_add(location=(-4.1,-9,15.8))
cam=bpy.context.object
cam.data.type='ORTHO';cam.data.ortho_scale=8.15
aim(cam,(0,0,-.05))
sc.camera=cam
sc.render.filepath=str(base/'open.png')
bpy.ops.render.render(write_still=True)
