# A tiny Blender scene covering what a user would do: rotated/scaled object, modifier, two materials, textures,
# invisible collider, empties for spawn/exit/chest, custom props. Prints what the .glb holds.
import bpy, math, json, struct, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
C=bpy.context
def img(n,c):
    i=bpy.data.images.new(n,64,64); i.pixels=[*c,1]*4096; i.pack(); return i
def mat(n,c,**p):
    m=bpy.data.materials.new(n); m.use_nodes=True
    t=m.node_tree; b=next(x for x in t.nodes if x.type=="BSDF_PRINCIPLED")
    x=t.nodes.new("ShaderNodeTexImage"); x.image=img(n+"_alb",c); t.links.new(x.outputs[0],b.inputs["Base Color"])
    b.inputs["Roughness"].default_value=.65
    for k,v in p.items(): m[k]=v
    return m
g=mat("Grass Green",(.1,.5,.1),oot_surface="grass"); w=mat("wood.001",(.5,.3,.1),oot_surface="wood")
bpy.ops.mesh.primitive_plane_add(size=40,location=(0,10,0)); f=C.object; f.name="floor"; f.data.materials.append(g)
f.modifiers.new("sub","SUBSURF").subdivision_type="SIMPLE"
bpy.ops.mesh.primitive_cube_add(size=1,location=(3,12,.5)); r=C.object; r.name="ramp"; r.scale=(2,6,.3); r.rotation_euler=(math.radians(20),0,math.radians(30)); r.data.materials.append(w)
bpy.ops.mesh.primitive_cube_add(size=1,location=(-3,12,1)); c=C.object; c.name="mirrored"; c.scale=(-1,1,2); c.data.materials.append(w)
bpy.ops.mesh.primitive_cube_add(size=2,location=(0,20,1)); c=C.object; c.name="wall-colonly"; c["oot_visible"]=False
def empty(n,loc,rz,**p):
    bpy.ops.object.empty_add(type="SINGLE_ARROW",location=loc,rotation=(0,0,rz)); o=C.object; o.name=n
    for k,v in p.items(): o[k]=v
empty("oot_spawn",(6,3,0),math.radians(90)); empty("oot_exit",(0,-5,0),math.pi,oot_size=[6.,6.,3.]); empty("oot_chest",(2,5,0),math.pi/2,oot_actor="Obj_TBox_A_02")
bpy.ops.wm.save_as_mainfile(filepath="/tmp/w/spike/t.blend")
bpy.ops.export_scene.gltf(filepath="/tmp/w/spike/t.glb",export_extras=True,export_apply=True,export_yup=True)
