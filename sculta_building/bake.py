"""Bake Sculta facades onto a low-poly proxy."""
import json
import re

import bpy
from mathutils import Vector

LOD = "sculta_lod"
LOD_MID = "sculta_mid_lod"
SOURCE = "sculta_source"


def _height(params, recipe):
    names = ("basement_height", "raised_floor_height", "first_floor_height", "second_floor_height", "top_floor_height")
    levels = (params[name] if name in params else
              float(re.search(rf"^{name} = ([^#\n]+)", recipe, re.M)[1])
              for name in names)
    return sum(levels) * params.get("height_scale", 1)


def _faces(params, model, height):
    width, depth = params["width"], params["depth"]
    if model:
        origin = (0, 0)
        right = tuple(width*x for x in model["u"])
        left = tuple(depth*x for x in model["v"])
    else:
        origin = (-width/2, 0)
        right = (width/2, 0)
        left = (-width/2, depth)
    front = [(origin, right)]
    if params.get("attached_volume"):
        far = (width/2, depth)
        front.extend(((right, far), (far, left), (left, origin)))
    elif params.get("left_side_visible"):
        front.append((left, origin))
    faces = [[(*a, 0), (*b, 0), (*b, height), (*a, height)] for a,b in front]
    if params.get("attached_volume"):
        faces.extend(([(*p, height) for p in (origin,right,far,left)],
                      [(*p, 0) for p in (left,far,right,origin)]))
    return faces


def _proxy(collection, root, size, faces):
    vertices = [point for face in faces for point in face]
    polygons = [tuple(range(i,i+4)) for i in range(0,len(vertices),4)]
    mesh = bpy.data.meshes.new(root.name + " · distant volume")
    mesh.from_pydata(vertices, [], polygons)
    mesh.update()
    uv = mesh.uv_layers.new(name="Facade atlas")
    columns, rows = (3, 2) if len(faces) > 2 else (len(faces), 1)
    padding = 12/size
    for polygon, face in zip(mesh.polygons, faces):
        cell_x, cell_y = polygon.index % columns, polygon.index // columns
        width = (Vector(face[1])-Vector(face[0])).length
        height = (Vector(face[3])-Vector(face[0])).length
        scale = min((1/columns-2*padding)/width, (1/rows-2*padding)/height)
        du, dv = width*scale/2, height*scale/2
        u, v = (cell_x+.5)/columns, (cell_y+.5)/rows
        for loop, coord in zip(polygon.loop_indices, ((u-du,v-dv),(u+du,v-dv),(u+du,v+dv),(u-du,v+dv))):
            uv.data[loop].uv = coord
    obj = bpy.data.objects.new(mesh.name, mesh)
    collection.objects.link(obj)
    obj.parent = root
    return obj


def _cage(collection, proxy, extrusion):
    cage = bpy.data.objects.new("Sculta · temporary cage", proxy.data.copy())
    collection.objects.link(cage)
    cage.parent = proxy.parent
    for polygon in cage.data.polygons:
        offset = polygon.normal * extrusion
        for index in polygon.vertices:
            cage.data.vertices[index].co += offset
    cage.data.update()
    return cage


def _image(nodes, name, size, non_color):
    image = bpy.data.images.new(name, size, size, alpha=False)
    if non_color:
        image.colorspace_settings.name = "Non-Color"
    node = nodes.new("ShaderNodeTexImage")
    node.image = image
    node.label = name
    return node


def _normal_relief(proxy, source, meshes, image, projection):
    from mathutils.bvhtree import BVHTree
    import numpy as np
    points, polygons = [], []
    inverse = source.matrix_world.inverted()
    for obj in meshes:
        transform = inverse @ obj.matrix_world
        offset = len(points)
        points.extend(transform @ v.co for v in obj.data.vertices)
        polygons.extend(tuple(offset+i for i in face.vertices) for face in obj.data.polygons)
    tree = BVHTree.FromPolygons(points, polygons)
    width, height = image.size
    pixels = np.empty(width*height*4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    pixels = pixels.reshape((height,width,4))
    uv_layer = proxy.data.uv_layers.active.data

    for face in proxy.data.polygons:
        a,b,_,d = [proxy.data.vertices[i].co for i in face.vertices]
        u0,v0 = uv_layer[face.loop_indices[0]].uv
        u1,v1 = uv_layer[face.loop_indices[2]].uv
        left,right = int(np.ceil(u0*width-.5)),int(np.ceil(u1*width-.5))
        bottom,top = int(np.ceil(v0*height-.5)),int(np.ceil(v1*height-.5))
        if min(right-left,top-bottom) < 3:
            continue
        x_axis,y_axis = b-a,d-a
        outward = face.normal
        start = a + outward*projection
        direction = -outward
        rays_x = [x_axis*((x+.5)/width-u0)/(u1-u0) for x in range(left,right)]
        relief = np.zeros((top-bottom,right-left),dtype=np.float32)
        for j,y in enumerate(range(bottom,top)):
            row = start+y_axis*((y+.5)/height-v0)/(v1-v0)
            for i,step in enumerate(rays_x):
                _,_,_,distance = tree.ray_cast(row+step,direction,projection+1.25)
                if distance is not None:
                    relief[j,i] = projection-distance
        padded = np.pad(relief, 1, mode="edge")
        smooth = (padded[1:-1,:-2]+2*padded[1:-1,1:-1]+padded[1:-1,2:])*.25
        padded = np.pad(smooth, 1, mode="edge")
        smooth = (padded[:-2,1:-1]+2*padded[1:-1,1:-1]+padded[2:,1:-1])*.25
        dy,dx = np.gradient(smooth, y_axis.length/((v1-v0)*height),
                            x_axis.length/((u1-u0)*width))
        target = pixels[bottom:top,left:right,:3]
        normal = target*2-1
        normal[:,:,0] -= np.clip(dx,-.95,.95)
        normal[:,:,1] -= np.clip(dy,-.95,.95)
        normal /= np.maximum(np.linalg.norm(normal,axis=2,keepdims=True),1e-6)
        target[:] = (normal+1)*.5
    image.pixels.foreach_set(pixels.reshape(-1))
    image.update()


def _available(source):
    return [child for child in source.children if child.type == "MESH" and SOURCE not in child]


def show_lod(source, distante, lod_level=LOD):
    if not source.get(lod_level):
        raise ValueError("Generate the level of detail first.")
    for obj in _available(source):
        obj.hide_set(distante)
        obj.hide_render = distante
    for key in (LOD, LOD_MID):
        obj = source.get(key)
        if obj:
            hidden = not distante or key != lod_level
            for part in (obj, *obj.children_recursive):
                part.hide_set(hidden)
                part.hide_render = hidden


def _remove_proxy(proxy):
    for child in list(proxy.children):
        if child.type == "MESH":
            mesh = child.data
            bpy.data.objects.remove(child, do_unlink=True)
            if mesh.users == 0:
                bpy.data.meshes.remove(mesh)
    mesh = proxy.data
    material = proxy.active_material
    bpy.data.objects.remove(proxy, do_unlink=True)
    if mesh.users == 0:
        bpy.data.meshes.remove(mesh)
    if material and material.users == 0:
        images = [node.image for node in material.node_tree.nodes
                  if node.type == "TEX_IMAGE" and node.image]
        bpy.data.materials.remove(material)
        for image in set(images):
            if image.users == 0:
                bpy.data.images.remove(image)


def generate_lod(context, source, recipe, size, lod_level=LOD, surfaces=None):
    params = json.loads(source["sculta_parameters"])
    model = json.loads(source["sculta_placement"]) if source["sculta_placement"] else None
    faces = _faces(params, model, _height(params, recipe))
    meshes = _available(source) if surfaces is None else surfaces
    if not meshes:
        raise ValueError("The selected building contains no meshes to bake.")
    scene = context.scene
    previous_engine = scene.render.engine
    bake = scene.render.bake
    saved_settings = {key:getattr(bake,key) for key in
                      ("use_pass_direct","use_pass_indirect","use_pass_color",
                       "use_selected_to_active","use_cage","cage_object",
                       "max_ray_distance","margin","use_clear","normal_space")}
    saved_hidden = [(obj,obj.hide_get(),obj.hide_render) for obj in meshes]
    proxy = _proxy(context.collection, source, size, faces)
    projection = max(1.0, params.get("balcony_projection",1.12), params.get("terrace_projection",1.28))+.25
    cage = _cage(context.collection, proxy, projection)
    if lod_level == LOD_MID:
        proxy.name = source.name + " · LOD 1"
    cage_mesh = cage.data
    material = bpy.data.materials.new(source.name + " · baked facades")
    material.use_nodes = True
    proxy.data.materials.append(material)
    nodes = material.node_tree.nodes
    shader = nodes.get("Principled BSDF")
    base = _image(nodes, source.name + " · color", size, False)
    normal = _image(nodes, source.name + " · normals", size, True)
    roughness = _image(nodes, source.name + " · roughness", size, True)
    complete = False
    try:
        bpy.ops.object.select_all(action="DESELECT")
        for obj in meshes:
            obj.hide_set(False)
            obj.hide_render = False
            obj.select_set(True)
        proxy.select_set(True)
        context.view_layer.objects.active = proxy
        scene.render.engine = "CYCLES"
        bake.use_pass_direct = False
        bake.use_pass_indirect = False
        bake.use_pass_color = True
        bake.use_selected_to_active = True
        bake.use_cage = True
        bake.cage_object = cage
        bake.max_ray_distance = projection+1.25
        bake.margin = 8
        bake.use_clear = True
        bake.normal_space = "TANGENT"
        for mode, node in (("DIFFUSE",base),("NORMAL",normal),("ROUGHNESS",roughness)):
            nodes.active = node
            if bpy.ops.object.bake(type=mode) != {"FINISHED"}:
                raise RuntimeError(f"Bake interrupted for {mode}.")
            if mode == "NORMAL":
                _normal_relief(proxy, source, meshes, node.image, projection)
            node.image.pack()
        normal_map = nodes.new("ShaderNodeNormalMap")
        links = material.node_tree.links
        links.new(base.outputs["Color"], shader.inputs["Base Color"])
        links.new(normal.outputs["Color"], normal_map.inputs["Color"])
        links.new(normal_map.outputs["Normal"], shader.inputs["Normal"])
        links.new(roughness.outputs["Color"], shader.inputs["Roughness"])
        complete = True
    finally:
        for key,value in saved_settings.items():
            setattr(bake,key,value)
        scene.render.engine = previous_engine
        bpy.data.objects.remove(cage, do_unlink=True)
        bpy.data.meshes.remove(cage_mesh)
        for obj,hidden,hidden_render in saved_hidden:
            obj.hide_set(hidden)
            obj.hide_render = hidden_render
        if not complete:
            proxy_mesh = proxy.data
            bpy.data.objects.remove(proxy, do_unlink=True)
            bpy.data.meshes.remove(proxy_mesh)
            images = [node.image for node in (base,normal,roughness)]
            bpy.data.materials.remove(material)
            for image in images:
                bpy.data.images.remove(image)
    previous = source.get(lod_level)
    source[lod_level] = proxy
    proxy[SOURCE] = source
    if previous:
        _remove_proxy(previous)
    show_lod(source, True, lod_level)
    bpy.ops.object.select_all(action="DESELECT")
    proxy.select_set(True)
    context.view_layer.objects.active = proxy
    return proxy
