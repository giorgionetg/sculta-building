"""Generate and regenerate an irregular building through Sculta, inside Blender."""
import bpy
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from mathutils import Vector
import sculta_building as addon
from sculta_building import parametric_model

ROOT = Path("/home/giorgionetg/Scrivania/Progetti Web/sculta-building")
xy = [(0,0),(24,0),(29,10),(19,22),(2,19),(-4,9)]
model = {"schema_version":1,"id":"palazzo","base_z":0,
    "floors":[{"id":f"floor-{i}","height":h} for i,h in enumerate((4.5,4.2,3.6,4.9))],
    "perimeter":{"vertices":{f"v{i}":list(p) for i,p in enumerate(xy)},
                 "sides":[{"id":f"s{i}","from":f"v{i}","to":f"v{(i+1)%len(xy)}"} for i in range(len(xy))]},
    "facades":[{"id":f"front-{i}","side_id":f"s{i}","wall_thickness":.45}
               for i in range(len(xy))],
    "corners":[{"incoming_facade_id":f"front-{i}","outgoing_facade_id":f"front-{(i+1)%len(xy)}"}
               for i in range(len(xy))],
    "roof_terrace":{"parapet_height":1.2,"thickness":.45,"deck_inset":.4,
                    "deck_thickness":.24,"deck_color":[.22,.29,.30]}}
for i, facade in enumerate(model["facades"]):
    length = math.dist(xy[i],xy[(i+1)%len(xy)])
    facade["floor_details"] = [
        {"floor_id":f"floor-{j}","sections":[{"id":f"section-{j}","start":0,"end":length,
          "composition":{"bays":max(2,round(length/4.5)),"vertical_layout":"historic",
                         "decoration":"triangular_pediment" if j==1 else "none","shutters":j>0}}]}
        for j in range(4)]

scene=bpy.data.scenes.new("Sculta · Tetto calpestabile")
bpy.context.window.scene=scene
generated=bpy.data.collections.new("Edificio rigenerabile")
scene.collection.children.link(generated)

def rebuild():
    for obj in list(generated.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    configs=parametric_model.translate(model)
    with TemporaryDirectory(prefix="sculta-roof-") as tmp:
        directory=Path(tmp)
        jobs=[]
        pieces=[]
        for fid,config in configs.items():
            parts=addon.facade.generate(config)
            names={}
            for name,code in parts.items():
                job=f"{fid}_{name}"
                jobs.append({"id":job,"code":code})
                names[name]=job
            pieces.append((fid,names))
        addon.compile_jobs(bpy.context,directory,jobs)
        deck_bounds=[]
        for fid,names in pieces:
            root=bpy.data.objects.new(fid,None)
            generated.objects.link(root)
            root["sculta_facade_root"]=True
            root["sculta_facade_config"]=json.dumps(configs[fid])
            before=set(bpy.data.objects)
            addon.import_facade_parts(bpy.context,directory,names,generated,root)
            if "terrace_0" in names:
                bpy.context.view_layer.update()
                deck=next(o for o in root.children if o.name.startswith("terrace_0"))
                verts=[o.matrix_world @ v.co for o in deck.children_recursive if o.type=="MESH" for v in o.data.vertices]
                deck_bounds=[min(v.z for v in verts),max(v.z for v in verts)]
        return deck_bounds

first=rebuild()
model["floors"][1]["height"]+=.4
second=rebuild()
assert abs(second[1]-first[1]-.4)<.002,(first,second)
scene["regeneration_check"]=json.dumps({"before":first,"after":second,"delta_m":.4})
scene["sculta_building_model"]=json.dumps(model)

def aim(obj, point):
    obj.rotation_euler=(Vector(point)-obj.location).to_track_quat("-Z","Y").to_euler()
cam_data=bpy.data.cameras.new("Vista tetto")
cam=bpy.data.objects.new("Vista tetto",cam_data)
scene.collection.objects.link(cam)
cam.location=(49,-53,43)
aim(cam,(11,9,10))
cam_data.type="ORTHO"
cam_data.ortho_scale=57
scene.camera=cam
for name,loc,power,size in [("Sole",(0,-25,40),65000,20),("Riempimento",(38,20,30),40000,18)]:
    data=bpy.data.lights.new(name,"AREA")
    data.energy,data.shape,data.size=power,"DISK",size
    obj=bpy.data.objects.new(name,data)
    scene.collection.objects.link(obj)
    obj.location=loc
    aim(obj,(10,9,8))
bpy.ops.mesh.primitive_plane_add(size=160,location=(10,9,-.05))
ground=bpy.context.object
ground.name="Piazza"
mat=bpy.data.materials.new("Pietra")
mat.diffuse_color=(.22,.25,.27,1)
ground.data.materials.append(mat)
scene.world=bpy.data.worlds.new("Cielo")
scene.world.color=(.3,.3,.3)
scene.render.resolution_x=1600
scene.render.resolution_y=1100
scene.render.resolution_percentage=100
for area in bpy.context.screen.areas:
    if area.type=="VIEW_3D":
        area.spaces.active.region_3d.view_perspective="CAMERA"
        area.spaces.active.shading.color_type="MATERIAL"
        area.spaces.active.overlay.show_overlays=False
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/"palazzo-tetto-procedurale.blend"))
