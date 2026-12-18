bl_info = {
    "name": "Sculta Building",
    "author": "Sculta Building",
    "version": (0, 6, 9),
    "blender": (4, 2, 0),
    "location": "3D View > Sidebar > Sculta",
    "category": "Add Mesh",
    "description": "Generate buildings and blocks with the Sculta-Pipe recipe",
}

import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import time
import uuid
from tempfile import TemporaryDirectory

import bpy
import bmesh
from mathutils import Vector
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty, StringProperty
from bpy_extras.io_utils import ExportHelper, ImportHelper
from . import facade
from . import facade_editor
from . import building_editor
from .bake import LOD, LOD_MID, SOURCE, generate_lod, show_lod
from .perimeter import cross, difference, generate, set_parameters, import_model

ROOT = Path(__file__).parent
KEY = "sculta_building_root"
PALETTE = ((.75,.43,.29),(.83,.65,.40),(.89,.80,.63),(.74,.51,.45),(.7,.36,.25))


def recipe_text():
    return (ROOT / "building-block.sculta").read_text(encoding="utf-8")


def variation(seed):
    rng = random.Random(seed)
    return {
        "plaster_color": list(rng.choice(PALETTE)),
        "base_type": rng.choice((0,1,2)),
        "stone_base": rng.randrange(2),
        "first_floor_pediment_type": rng.randrange(4),
        "first_floor_balcony_type": rng.randrange(3),
        "first_floor_iron_railing": rng.randrange(2),
        "top_floor_arches": rng.randrange(3),
        "first_floor_shutter_angle": rng.choice((-1,0,145,180)),
        "entrance_arch": rng.randrange(2),
        "entrance_arch_stones": rng.randrange(2),
        "cornice_dentils": rng.randrange(2),
    }


def child_seed(seed, name):
    key = hashlib.sha256(f"{seed}/{name}".encode()).digest()
    return int.from_bytes(key[:4], "big") % 2147483648


def active_building(context):
    obj = context.active_object
    while obj and KEY not in obj:
        obj = obj.parent
    return obj


def hierarchy(obj):
    return [obj, *[item for child in obj.children for item in hierarchy(child)]]


def annotate(group, model, params, seed):
    group[KEY] = True
    group["seed"] = seed
    group["sculta_parameters"] = json.dumps(params, indent=2)
    group["sculta_placement"] = json.dumps(model) if model else ""


def import_single(path, name):
    bpy.ops.import_scene.gltf(filepath=str(path))
    meshes = list(bpy.context.selected_objects)
    group = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(group)
    for mesh in meshes:
        mesh.parent = group
    return group


def import_facade_parts(context, directory, parts, collection, root):
    for output_name, job_name in parts.items():
        before = set(bpy.data.objects)
        imported = import_single(directory / (job_name + ".glb"), output_name)
        created = set(bpy.data.objects) - before
        for obj in created:
            for owner in list(obj.users_collection):
                owner.objects.unlink(obj)
            collection.objects.link(obj)
        imported.name = output_name
        imported.parent = root


def selected_boundary_facades(context, obj):
    if obj.type != "MESH" or obj.mode != "EDIT":
        raise ValueError("Select facade boundary edges in Edit Mode.")
    import bmesh
    bm = bmesh.from_edit_mesh(obj.data)
    bm.edges.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    selected = [edge for edge in bm.edges if edge.select]
    if not selected:
        raise ValueError("Select one or more perimeter edges.")
    if any(not edge.is_boundary for edge in selected):
        raise ValueError("Selected edges must belong to the perimeter boundary.")
    layer = bm.edges.layers.int.get("sculta_edge_id")
    if layer is None:
        layer = bm.edges.layers.int.new("sculta_edge_id")
        # Adding a BMesh custom-data layer invalidates existing edge references.
        selected = [edge for edge in bm.edges if edge.select]
    used = {edge[layer] for edge in bm.edges if edge[layer] > 0}
    next_id = max(used, default=0) + 1
    result = []
    for edge in selected:
        edge_id = edge[layer]
        if edge_id <= 0:
            edge_id = next_id
            edge[layer] = edge_id
            next_id += 1
        # Use the face winding so the facade's local exterior is consistent.
        loop = edge.link_loops[0]
        vertices = (loop.vert, loop.link_loop_next.vert)
        points = [obj.matrix_world @ vertex.co for vertex in vertices]
        a, b = points
        face_points = [obj.matrix_world @ vertex.co for vertex in loop.face.verts]
        signed_area = sum(p.x*q.y-q.x*p.y for p, q in zip(face_points, face_points[1:]+face_points[:1]))
        if signed_area < 0:
            a, b = b, a
        length = math.hypot(b.x-a.x, b.y-a.y)
        if length <= .2:
            raise ValueError(f"Edge {edge_id} is too short to generate a facade.")
        result.append({"edge_id": edge_id, "points": [[a.x,a.y],[b.x,b.y]],
                       "z": (a.z+b.z)/2, "length": length})
    bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)
    return result


def facade_config_for_edge(edge, settings):
    facade_path = {"id": f"edge-{edge['edge_id']}", "points": edge["points"],
                   "z": edge["z"], "height": settings.facade_height,
                   "segments": {"0": {"bays": settings.facade_bays}}}
    if settings.facade_basement:
        facade_path["basement"] = {"height": settings.facade_basement_height,
                                   "bays": settings.facade_basement_bays,
                                   "grilles": settings.facade_basement_grilles}
    return {"style": settings.facade_style, "wall_thickness": settings.wall_thickness,
            "facades": [facade_path]}


def matching_facade_root(source, edge_id):
    return next((obj for obj in bpy.data.objects
                 if obj.get("sculta_facade_root")
                 and obj.get("sculta_facade_edge_id") == edge_id
                 and obj.get("sculta_facade_source") == source.name), None)


def selected_facade_edge(context):
    source = context.edit_object
    edges = selected_boundary_facades(context, source)
    if len(edges) != 1:
        raise ValueError("Select exactly one boundary edge to load or regenerate its facade.")
    return source, edges[0]


def apply_facade_config(settings, config):
    settings.facade_style = config.get("style", "roman-umbertine")
    settings.wall_thickness = config.get("wall_thickness", .45)
    paths = config.get("facades", [{}])
    path = next((item for item in paths if not item.get("basement")), paths[0])
    settings.facade_height = path.get("height", 3.6)
    segments = path.get("segments", {}).get("0", {})
    settings.facade_bays = segments.get("bays", segments.get("composition", {}).get("bays", 4))
    basement_path = next((item for item in paths if item.get("basement")), {})
    basement = basement_path.get("basement", {})
    settings.facade_basement = bool(basement)
    settings.facade_basement_height = basement.get("height", 1.4)
    settings.facade_basement_bays = basement.get("bays", 4)
    settings.facade_basement_grilles = basement.get("grilles", True)


def legacy_facade_config(root, edge, settings):
    """Recover vertical bands from queue-imported GLBs that predate config metadata."""
    levels = sorted((obj for obj in root.children if "sculta_level" in obj),
                    key=lambda obj: obj["sculta_level"])
    if not levels:
        return facade_config_for_edge(edge, settings)
    bays = settings.facade_bays
    glass_objects = [obj for level in levels for obj in hierarchy(level)
                     if obj.type == "MESH"
                     and obj.get("sculta_component", "").endswith("glass_0")]
    for obj in glass_objects:
        adjacency = [set() for _ in obj.data.vertices]
        for mesh_edge in obj.data.edges:
            a, b = mesh_edge.vertices
            adjacency[a].add(b)
            adjacency[b].add(a)
        seen = set()
        islands = 0
        for vertex in range(len(adjacency)):
            if vertex in seen:
                continue
            islands += 1
            stack = [vertex]
            seen.add(vertex)
            while stack:
                for neighbor in adjacency[stack.pop()]:
                    if neighbor not in seen:
                        seen.add(neighbor)
                        stack.append(neighbor)
        if islands >= 6 and islands % 6 == 0:
            bays = islands // 6
            break
    paths = []
    for level_root in levels:
        meshes = [obj for obj in hierarchy(level_root) if obj.type == "MESH"]
        walls = [obj for obj in meshes if obj.get("sculta_component", "").find("_wall_") >= 0]
        if not walls:
            continue
        bounds = []
        for obj in walls:
            points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
            bounds.append((min(point.z for point in points), max(point.z for point in points)))
        # A basement wall ends at the facade datum. The above-ground wall begins there.
        above = [span for span in bounds if span[1] > edge["z"] + .05]
        if not above:
            continue
        z0 = min(span[0] for span in above)
        z1 = max(span[1] for span in above)
        path = {"id": f"edge-{edge['edge_id']}-l{level_root['sculta_level']}",
                "points": edge["points"], "z": z0, "height": max(.21, z1-z0),
                "segments": {"0": {"bays": bays}}}
        basement_bottom = min(span[0] for span in bounds)
        if level_root["sculta_level"] == levels[0]["sculta_level"] and basement_bottom < z0 - .05:
            path["basement"] = {"height": z0-basement_bottom,
                                "bays": bays,
                                "grilles": settings.facade_basement_grilles}
        paths.append(path)
    if not paths:
        return facade_config_for_edge(edge, settings)
    paths.sort(key=lambda item: item["z"])
    return {"style": settings.facade_style, "wall_thickness": settings.wall_thickness,
            "_legacy_level_layout": True, "facades": paths}


def configured_facade_for_edge(edge, settings, root):
    raw = root.get("sculta_facade_config")
    if raw:
        try:
            config = json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            config = legacy_facade_config(root, edge, settings)
    else:
        config = legacy_facade_config(root, edge, settings)
    paths = config.get("facades") or []
    if not paths:
        return facade_config_for_edge(edge, settings)
    paths.sort(key=lambda item: item.get("z", 0))
    z = edge["z"]
    preserve_heights = (
        settings.facade_loaded_edge_id == edge["edge_id"]
        and abs(settings.facade_height - settings.facade_loaded_height) < .001
    )
    for index, path in enumerate(paths):
        old_height = path.get("height", settings.facade_height)
        path["points"] = edge["points"]
        path["z"] = z
        if preserve_heights or index > 0:
            height = old_height
        else:
            height = settings.facade_height
        path["height"] = height
        segments = path.setdefault("segments", {}).setdefault("0", {})
        if "composition" in segments:
            segments["composition"]["bays"] = settings.facade_bays
        else:
            segments["bays"] = settings.facade_bays
        if index == 0:
            if settings.facade_basement:
                path["basement"] = {"height": settings.facade_basement_height,
                                    "bays": settings.facade_basement_bays,
                                    "grilles": settings.facade_basement_grilles}
            else:
                path.pop("basement", None)
        elif "basement" in path:
            path.pop("basement", None)
        z += height
    config["style"] = settings.facade_style
    config["wall_thickness"] = settings.wall_thickness
    return config


def remove_facade_root(root):
    collection = next((collection for collection in bpy.data.collections
                       if root.name in collection.objects), None)
    for obj in hierarchy(root):
        bpy.data.objects.remove(obj, do_unlink=True)
    if collection and not collection.objects and not collection.children:
        bpy.data.collections.remove(collection)


def generate_selected_edge_facades(context):
    source = context.edit_object
    settings = context.scene.sculta_building
    edges = selected_boundary_facades(context, source)
    for edge in edges:
        existing = matching_facade_root(source, edge["edge_id"])
        if existing:
            raise ValueError(f"Facade output already exists for edge ID {edge['edge_id']}; remove it before regenerating.")
    configs = [(edge, facade_config_for_edge(edge, settings)) for edge in edges]
    parts_by_edge = [(edge, config, facade.generate(config)) for edge, config in configs]
    with TemporaryDirectory(prefix="sculta-facades-") as temp:
        directory = Path(temp)
        jobs = [{"id": f"e{edge['edge_id']}_{name}", "code": code}
                for edge, _, parts in parts_by_edge for name, code in parts.items()]
        compile_jobs(context, directory, jobs)
        # GLB import requires Object Mode; the edit mesh itself remains unchanged.
        bpy.ops.object.mode_set(mode="OBJECT")
        source.update_from_editmode()
        for edge, config, parts in parts_by_edge:
            collection_name = f"Sculta Facade {source.name} · {edge['edge_id']:04d}"
            collection = bpy.data.collections.get(collection_name)
            if collection is None:
                collection = bpy.data.collections.new(collection_name)
                context.scene.collection.children.link(collection)
            root = bpy.data.objects.new(collection_name, None)
            collection.objects.link(root)
            root["sculta_facade_root"] = True
            root["sculta_facade_source"] = source.name
            root["sculta_facade_edge_id"] = edge["edge_id"]
            root["sculta_facade_config"] = json.dumps(config, sort_keys=True)
            root["sculta_facade_length"] = edge["length"]
            import_facade_parts(context, directory,
                                {name: f"e{edge['edge_id']}_{name}" for name in parts},
                                collection, root)
    bpy.ops.object.select_all(action="DESELECT")
    context.view_layer.objects.active = source
    source.select_set(True)


def load_selected_facade_settings(context):
    source, edge = selected_facade_edge(context)
    root = matching_facade_root(source, edge["edge_id"])
    if not root:
        raise ValueError(f"No generated facade is linked to edge ID {edge['edge_id']}.")
    try:
        config = (json.loads(root["sculta_facade_config"])
                  if root.get("sculta_facade_config")
                  else legacy_facade_config(root, edge, context.scene.sculta_building))
    except (KeyError, TypeError, json.JSONDecodeError) as error:
        raise ValueError("Could not recover parameters from this imported facade.") from error
    settings = context.scene.sculta_building
    apply_facade_config(settings, config)
    settings.facade_loaded_edge_id = edge["edge_id"]
    settings.facade_loaded_height = settings.facade_height
    return edge["edge_id"]


def regenerate_selected_facade(context):
    source, edge = selected_facade_edge(context)
    root = matching_facade_root(source, edge["edge_id"])
    if not root:
        raise ValueError(f"No generated facade is linked to edge ID {edge['edge_id']}.")
    config = configured_facade_for_edge(edge, context.scene.sculta_building, root)
    paths = config.get("facades", [])
    if len(paths) > 1:
        parts = {}
        for index, path in enumerate(paths):
            level_config = {**config, "facades": [path]}
            parts.update({f"l{index}_{name}": code for name, code in facade.generate(level_config).items()})
    else:
        parts = facade.generate(config)
    with TemporaryDirectory(prefix="sculta-facade-regen-") as temp:
        directory = Path(temp)
        jobs = [{"id": f"e{edge['edge_id']}_{name}", "code": code}
                for name, code in parts.items()]
        compile_jobs(context, directory, jobs)
        bpy.ops.object.mode_set(mode="OBJECT")
        source.update_from_editmode()
        collection_name = f"Sculta Facade {source.name} · {edge['edge_id']:04d}"
        collection = bpy.data.collections.new(collection_name + " · staging")
        context.scene.collection.children.link(collection)
        new_root = bpy.data.objects.new(collection.name, None)
        collection.objects.link(new_root)
        new_root["sculta_facade_root"] = True
        new_root["sculta_facade_source"] = source.name
        new_root["sculta_facade_edge_id"] = edge["edge_id"]
        new_root["sculta_facade_config"] = json.dumps(config, sort_keys=True)
        new_root["sculta_facade_length"] = edge["length"]
        import_facade_parts(context, directory,
                            {name: f"e{edge['edge_id']}_{name}" for name in parts},
                            collection, new_root)
        remove_facade_root(root)
        collection.name = collection_name
        new_root.name = collection_name
    bpy.ops.object.select_all(action="DESELECT")
    context.view_layer.objects.active = source
    source.select_set(True)
    return edge["edge_id"]


def block_facade_config(obj, storey_heights=(1.4, 4.2, 4.0, 3.6), bays=4, roof_terrace=False):
    """Build a full-block contract from one horizontal ngon perimeter mesh."""
    if obj.type != "MESH" or obj.mode != "OBJECT":
        raise ValueError("Select one perimeter mesh in Object Mode.")
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    try:
        faces = [face for face in bm.faces if len(face.verts) >= 3]
        if len(faces) != 1:
            raise ValueError("The block outline must be one closed polygon face.")
        face_vertex_indices = [vertex.index for vertex in faces[0].verts]
        points3 = [obj.matrix_world @ obj.data.vertices[index].co for index in face_vertex_indices]
    finally:
        bm.free()
    if max(point.z for point in points3)-min(point.z for point in points3) > .001:
        raise ValueError("The block outline must be horizontal.")
    points = [[point.x, point.y] for point in points3]
    area = sum(points[i][0]*points[(i+1)%len(points)][1] -
               points[(i+1)%len(points)][0]*points[i][1] for i in range(len(points)))
    if abs(area) < 1:
        raise ValueError("The block outline area is too small.")
    if area < 0:
        points.reverse()
        face_vertex_indices.reverse()
    base_z = sum(point.z for point in points3)/len(points3)
    edge_ids = obj.data.attributes.get("sculta_edge_id")
    if edge_ids is None or edge_ids.domain != "EDGE" or edge_ids.data_type != "INT":
        edge_ids = obj.data.attributes.new("sculta_edge_id", "INT", "EDGE")
        for item in edge_ids.data:
            item.value = 0
    heights = list(storey_heights)
    if len(heights) < 2 or any(height <= .2 for height in heights):
        raise ValueError("Provide a basement and at least one facade storey.")
    facades = []
    used_ids = {item.value for item in edge_ids.data if item.value > 0}
    next_id = max(used_ids, default=0) + 1
    assigned_ids = set()
    # Every boundary edge is one independent facade section.
    for run_index in range(len(points)):
        start_idx, end_idx = run_index, run_index+1
        start = points[start_idx]
        end = points[end_idx % len(points)]
        length = math.hypot(end[0]-start[0], end[1]-start[1])
        edge_ids_on_run = []
        for j in range(start_idx, end_idx):
            va = face_vertex_indices[j % len(points)]
            vb = face_vertex_indices[(j+1) % len(points)]
            edge = next((e for e in obj.data.edges if {e.vertices[0],e.vertices[1]}=={va,vb}),None)
            if edge:
                edge_ids_on_run.append(edge_ids.data[edge.index].value)
        edge_id = next((value for value in edge_ids_on_run if value > 0 and value not in assigned_ids), None)
        if edge_id is None:
            edge_id = next_id
            next_id += 1
        assigned_ids.add(edge_id)
        if edge:
            edge_ids.data[edge.index].value = edge_id
        facade_id = f"edge-{edge_id}"
        # Facade treatments and heights vary around the block but repeat consistently across each front.
        pattern = run_index % 4
        front_heights = ([1.4,4.2,4.0,3.6] if pattern == 0 else
                          [1.4,4.6,3.8] if pattern == 1 else
                          [1.4,3.6,3.6,3.2,2.8] if pattern == 2 else
                          [1.4,4.0,3.6,3.0])
        if roof_terrace:
            front_heights = heights
        segments = {"0": {"bays": bays}}
        if pattern == 0:
            segments["0"].pop("bays", None)
            segments["0"].update({"composition": {"vertical_layout": "historic", "opening_profile": "roman-umbertine", "bays": bays, "band": False},
                "rustication": [{"start": 0, "end": min(length, 28), "course_height": .85,
                                 "block_widths": [3.2], "tone": .86}]})
        elif pattern == 1:
            segments["0"].pop("bays", None)
            segments["0"].update({"composition": {"vertical_layout": "historic", "opening_profile": "roman-umbertine", "bays": bays,
                                                    "decoration": "triangular_pediment",
                                                    "shutters": True}})
        elif pattern == 2:
            segments["0"].pop("bays", None)
            segments["0"].update({"composition": {"vertical_layout": "historic", "opening_profile": "roman-umbertine", "bays": bays,
                                                    "decoration": "curved_pediment",
                                                    "shutters": True}})
        else:
            segments["0"].pop("bays", None)
            segments["0"].update({"composition": {"vertical_layout": "historic", "opening_profile": "roman-umbertine", "bays": bays, "band_style": "double"},
                                  "pilasters": [0, *[length*(j+1)/bays for j in range(bays-1)], length],
                                  "pilaster_width": .28})
        for level, height in enumerate(front_heights):
            path = {"id": facade_id if level == 0 else f"{facade_id}-l{level}", "level": level,
                    "points": [start, end], "z": base_z + sum(front_heights[:level]), "height": height,
                    "segments": {"0": dict(segments["0"])}}
            if level == 0:
                path.update({"basement": {"height": 1.4, "bays": bays, "grilles": True},
                             "plinth": {"height": min(.9, .8), "panel_width": 1.4,
                                        "projection": .12, "color": [.74,.67,.54]},
                             "transition": {"kind": "double", "at": "top"},
                             "corner_quoins": {"ends": True, "tone": .84, "course_height": .42}})
            if level == len(front_heights)-1:
                path["classic_cornice"] = True
                path["cornice_brackets"] = True
                if roof_terrace:
                    path["roof_terrace"] = {"parapet_height": 1.2, "thickness": .45,
                                             "deck_inset": .4, "deck_thickness": .24}
                    if run_index == 0:
                        path["roof_terrace"]["footprint"] = points
            if roof_terrace:
                prev, following = points[run_index-1], points[(run_index+2)%len(points)]
                u, v = (start[0]-prev[0], start[1]-prev[1]), (end[0]-start[0], end[1]-start[1])
                w = (following[0]-end[0], following[1]-end[1])
                def interior(a, b):
                    return 180-math.degrees(math.atan2(a[0]*b[1]-a[1]*b[0], a[0]*b[0]+a[1]*b[1]))
                top = base_z+sum(heights)
                path["neighbors"] = {
                    "start": {"angle": interior(u,v), "length": math.hypot(*u), "height": top},
                    "end": {"angle": interior(v,w), "length": math.hypot(*w), "height": top}}
            if level > 0:
                path["segments"]["0"].pop("bays", None)
                path["segments"]["0"]["composition"] = {
                    "vertical_layout": "historic",
                    "opening_profile": "roman-umbertine",
                    "bays": bays,
                    "decoration": ("triangular_pediment" if (run_index+level)%3 == 0 else
                                   "curved_pediment" if (run_index+level)%3 == 1 else "none"),
                    "shutters": True,
                    "band_style": "double" if level == 1 else "single"}
            facades.append(path)
    return {"style": "roman-umbertine", "composition": {"vertical_layout": "historic"},
            "wall_thickness": .45,
            "shutter_seed": 4127,
            "facades": facades}


def generate_block_facades(context):
    source = context.active_object
    if context.mode != "OBJECT":
        raise ValueError("Generate a complete block from Object Mode.")
    config = block_facade_config(source, roof_terrace=context.scene.sculta_building.roof_terrace)
    output_root = Path(bpy.path.abspath("//sculta_facades")) if bpy.data.filepath else Path.home() / "Documents" / "sculta_facades"
    output_root.mkdir(parents=True, exist_ok=True)
    run_id = time.strftime("%Y%m%d-%H%M%S")
    directory = output_root / f"{source.name}-{run_id}"
    directory.mkdir(parents=True, exist_ok=False)
    status_path = directory / "queue-status.json"
    status = {"source": source.name, "run_id": run_id, "state": "queued", "jobs": []}
    def save_status():
        status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")
    save_status()
    try:
        root_collection = bpy.data.collections.new(f"Sculta Block {source.name}")
        context.scene.collection.children.link(root_collection)
        block_root = bpy.data.objects.new(root_collection.name, None)
        root_collection.objects.link(block_root)
        block_root["sculta_block_source"] = source.name
        block_root["sculta_block_config"] = json.dumps(config, sort_keys=True)
        done = set()
        for path in config["facades"]:
            facade_id = path["id"].split("-l")[0]
            if facade_id in done:
                continue
            done.add(facade_id)
            cid = int(facade_id.split("-")[1])
            output_collection = bpy.data.collections.new(f"Facade {source.name} · {cid:04d}")
            root_collection.children.link(output_collection)
            facade_root = bpy.data.objects.new(output_collection.name, None)
            output_collection.objects.link(facade_root)
            facade_root.parent = block_root
            facade_root["sculta_facade_root"] = True
            facade_root["sculta_facade_source"] = source.name
            facade_root["sculta_facade_edge_id"] = cid
            facade_paths = [p for p in config["facades"] if p["id"].split("-l")[0] == facade_id]
            facade_config = {**config, "facades": facade_paths}
            facade_root["sculta_facade_config"] = json.dumps(facade_config, sort_keys=True)
            for level_path in facade_paths:
                level_config = {**config, "facades": [level_path]}
                level_config.pop("storeys", None)
                per_level = facade.generate(level_config)
                jobs = [{"id": f"{facade_id}_l{level_path['level']}_{name}", "code": code}
                        for name, code in per_level.items()]
                queue_item = {"facade_id": cid, "level": level_path["level"], "state": "compiling",
                              "components": [{"id": j["id"], "state": "queued",
                                              "glb": str(directory / (j["id"] + ".glb"))} for j in jobs]}
                status["jobs"].append(queue_item)
                status["state"] = "running"
                save_status()
                # Synchronous CLI call returns only after Sculta exits. Then validate every GLB.
                compile_jobs(context, directory, jobs)
                for job in jobs:
                    path = directory / f"{job['id']}.glb"
                    if not path.is_file() or path.stat().st_size == 0:
                        raise ValueError(f"Sculta export missing for {job['id']}")
                    component_status = next(c for c in queue_item["components"] if c["id"] == job["id"])
                    component_status.update({"state": "exported", "bytes": path.stat().st_size})
                    save_status()
                    before = set(bpy.data.objects)
                    imported = import_single(path, job["id"])
                    for obj in set(bpy.data.objects)-before:
                        for owner in list(obj.users_collection): owner.objects.unlink(obj)
                        output_collection.objects.link(obj)
                    imported.name = job["id"]
                    imported.parent = facade_root
                    component_status["state"] = "imported"
                    save_status()
                queue_item["state"] = "complete"
                save_status()
        status["state"] = "complete"
        status["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        save_status()
    except Exception as error:
        status["state"] = "failed"
        status["error"] = str(error)
        status["failed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        save_status()
        raise
    select_object(context, block_root)


def compile_jobs(context, directory, jobs):
    prefs = context.preferences.addons[__package__].preferences
    (directory / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
    executable = bpy.path.abspath(prefs.sculta) if prefs.sculta else ""
    cli_script = bpy.path.abspath(prefs.sculta_js) if prefs.sculta_js else ""
    node = bpy.path.abspath(prefs.node)
    if prefs.node == "node":
        node = shutil.which("node") or ""
        if not node:
            candidates = list((Path.home() / ".nvm/versions/node").glob("*/bin/node"))
            candidates.sort(key=lambda p: tuple(int(n) for n in p.parents[1].name.lstrip("v").split(".")
                                                if n.isdigit()), reverse=True)
            node = str(candidates[0]) if candidates else "node"
    if cli_script and not executable:
        executable = bpy.path.abspath(prefs.node)
    try:
        result = subprocess.run(
            [node, str(ROOT / "compile_jobs.mjs"), str(directory),
             executable, cli_script], capture_output=True, text=True, timeout=600,
        )
    except FileNotFoundError as error:
        raise ValueError("Configure the Node.js path in add-on preferences.") from error
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()
        informative = next((line.strip() for line in detail.splitlines()
                            if "Error:" in line or "ERR:" in line), detail[:240])
        raise ValueError(informative or "Sculta execution failed.")


def select_object(context, group):
    bpy.ops.object.select_all(action="DESELECT")
    group.select_set(True)
    context.view_layer.objects.active = group


def panel_shape(options):
    return {
        "width": options.width, "depth": options.depth,
        "front_bays": int(options.bays), "height_scale": options.height_scale,
        "attached_volume": int(not options.facade_only),
        "left_side_visible": int(options.corner),
        "corner_terrace": int(options.corner and options.terrace),
    }


def place_single(context):
    options = context.scene.sculta_building
    params = {**variation(options.seed), **panel_shape(options)}
    source = recipe_text()
    with TemporaryDirectory(prefix="sculta-building-") as temp:
        directory = Path(temp)
        compile_jobs(context, directory, [{"id":"building", "code":set_parameters(source, params)}])
        group = import_single(directory / "building.glb", "Building Sculta")
    group.location = context.scene.cursor.location
    annotate(group, None, params, options.seed)
    select_object(context, group)


def mesh_outline(obj):
    if not obj or obj.type != "MESH":
        raise ValueError("Select a mesh with a single edge loop.")
    neighbors = [[] for _ in obj.data.vertices]
    for edge in obj.data.edges:
        a, b = edge.vertices
        neighbors[a].append(b)
        neighbors[b].append(a)
    if len(neighbors) < 3 or any(len(branch) != 2 for branch in neighbors):
        raise ValueError("The outline must be a closed, unbranched loop.")
    order = [0]
    previous, current = 0, neighbors[0][0]
    while current != 0:
        order.append(current)
        last, other = neighbors[current]
        previous, current = current, other if last == previous else last
    if len(order) != len(neighbors):
        raise ValueError("Use one loop per object.")
    world = [obj.matrix_world @ obj.data.vertices[i].co for i in order]
    if max(v.z for v in world) - min(v.z for v in world) > .001:
        raise ValueError("The outline must be horizontal.")
    vertices = [(v.x,v.y) for v in world]
    area = sum(cross(point, vertices[(i+1)%len(vertices)]) for i,point in enumerate(vertices))
    if area < 0:
        vertices.reverse()
    return vertices, world[0].z


def seeded_layout(vertices, count, seed):
    def item(name):
        building_seed = child_seed(seed, name)
        params = variation(building_seed)
        params["height_scale"] = (.88, .94, 1, 1.07, 1.14)[building_seed % 5]
        return {"parameters": params}

    sides = []
    for i, start in enumerate(vertices):
        length = math.hypot(*difference(vertices[(i+1)%len(vertices)],start))
        parts = min(count, int(length / 8))
        if parts < 2:
            raise ValueError(f"Side {i+1} is {length:.1f} m. At least 16 m is required for two corner fronts.")
        corner = length/parts
        sides.append({"corner_spans": [corner,corner],
                      "fronts": [item(f"side-{i+1:02d}-{j+1:02d}") for j in range(parts-2)]})
    return {"vertices": vertices, "sides": sides,
            "corners": [item(f"corner-{i+1:02d}") for i in range(len(vertices))]}


def place_block(context, config, origin):
    options = context.scene.sculta_building
    _, models = generate(config, recipe_text())
    with TemporaryDirectory(prefix="sculta-block-") as temp:
        directory = Path(temp)
        jobs = [{"id":m["id"], "code":m.pop("code")} for m in models]
        compile_jobs(context, directory, jobs)
        root = bpy.data.objects.new("Block Sculta", None)
        context.collection.objects.link(root)
        root.location = origin
        root["seed"] = options.seed
        for model in models:
            params = model.pop("params")
            group = import_model(directory / f"{model['id']}.glb", model)
            group.parent = root
            annotate(group, model, params, child_seed(options.seed, model["id"]))
    select_object(context, root)


class SCULTA_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    node: StringProperty(name="Node.js", default="node", subtype="FILE_PATH")
    sculta: StringProperty(name="Sculta executable", subtype="FILE_PATH")
    sculta_js: StringProperty(name="Sculta CLI .mjs (optional)", subtype="FILE_PATH")

    def draw(self, context):
        layout = self.layout
        layout.prop(self,"node")
        layout.prop(self,"sculta")
        layout.prop(self,"sculta_js")
        layout.label(text="Leave Sculta empty to use npm 0.4.7 from the cache.")


class SCULTA_Settings(bpy.types.PropertyGroup):
    roof_terrace: BoolProperty(name="Walkable roof terrace", default=True)
    show_presets: BoolProperty(name="Building and block presets", default=False, options={"SKIP_SAVE"})
    show_perimeter: BoolProperty(name="Generate from perimeter", default=False, options={"SKIP_SAVE"})
    show_edge_tools: BoolProperty(name="Boundary edge tools", default=False, options={"SKIP_SAVE"})
    seed: IntProperty(name="Seed", default=42, min=0)
    width: FloatProperty(name="Width", default=13.5, min=8, unit="LENGTH")
    depth: FloatProperty(name="Depth", default=10.2, min=3, unit="LENGTH")
    height_scale: FloatProperty(name="Height scale", default=1, min=.65, max=1.6)
    bays: EnumProperty(name="Bays", items=[(str(n),str(n),"") for n in (3,5,7)])
    facade_only: BoolProperty(name="Facade only", default=False)
    corner: BoolProperty(name="Visible side")
    terrace: BoolProperty(name="Corner terrace")
    fronts: IntProperty(name="Fronts per side", default=4, min=2, max=10)
    facade_height: FloatProperty(name="Facade height", default=3.6, min=.21, unit="LENGTH")
    facade_bays: IntProperty(name="Window bays", default=4, min=0, max=30)
    wall_thickness: FloatProperty(name="Wall thickness", default=.45, min=.05, unit="LENGTH")
    facade_basement: BoolProperty(name="Basement", default=True)
    facade_basement_height: FloatProperty(name="Basement height", default=1.4, min=.21, unit="LENGTH")
    facade_basement_bays: IntProperty(name="Basement windows", default=4, min=0, max=30)
    facade_basement_grilles: BoolProperty(name="Basement grilles", default=True)
    facade_loaded_edge_id: IntProperty(default=0, options={"HIDDEN"})
    facade_loaded_height: FloatProperty(default=0, options={"HIDDEN"})
    facade_style: EnumProperty(name="Style", items=[
        ("roman-umbertine", "Roman Umbertine", ""),
        ("contemporary", "Contemporary", "")])
    atlas: EnumProperty(name="Atlas resolution", default="2048",
                         items=[(str(n), f"{n} px", "") for n in (256,512,1024,2048,4096)])


class ScultaOperation:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def run_safely(self, context, action):
        prior = set(bpy.data.objects)
        selected = list(context.selected_objects)
        active = context.view_layer.objects.active
        try:
            action()
        except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError) as error:
            for obj in set(bpy.data.objects) - prior:
                bpy.data.objects.remove(obj, do_unlink=True)
            for obj in selected:
                obj.select_set(True)
            context.view_layer.objects.active = active
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}


class SCULTA_OT_building(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.building"
    bl_label = "Create building at cursor"

    def execute(self, context):
        return self.run_safely(context, lambda: place_single(context))


class SCULTA_OT_outline(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.outline"
    bl_label = "Create editable outline"

    def execute(self, context):
        width, depth = 60, 45
        mesh = bpy.data.meshes.new("Sculta outline")
        mesh.from_pydata([(0,0,0),(width,0,0),(width,depth,0),(0,depth,0)],
                         [(0,1),(1,2),(2,3),(3,0)], [])
        obj = bpy.data.objects.new("Sculta outline", mesh)
        context.collection.objects.link(obj)
        obj.location = context.scene.cursor.location
        select_object(context, obj)
        return {"FINISHED"}


class SCULTA_OT_block(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.block"
    bl_label = "Generate from selected outline"

    def execute(self, context):
        def action():
            vertices, z = mesh_outline(context.active_object)
            options = context.scene.sculta_building
            place_block(context, seeded_layout(vertices, options.fronts, options.seed), (0,0,z))
        return self.run_safely(context, action)


class SCULTA_OT_json(ScultaOperation, bpy.types.Operator, ImportHelper):
    bl_idname = "sculta.perimeter_json"
    bl_label = "Generate from JSON perimeter"
    filename_ext = ".json"
    filter_glob: StringProperty(default="*.json", options={"HIDDEN"})

    def execute(self, context):
        def action():
            config = json.loads(Path(self.filepath).read_text(encoding="utf-8"))
            place_block(context, config, tuple(context.scene.cursor.location))
        return self.run_safely(context, action)


class SCULTA_OT_facade_json(ScultaOperation, bpy.types.Operator, ImportHelper):
    bl_idname = "sculta.facade_json"
    bl_label = "Generate facade from JSON"
    filename_ext = ".json"
    filter_glob: StringProperty(default="*.json", options={"HIDDEN"})
    builtin_preset: BoolProperty(default=False, options={"HIDDEN"})

    def execute(self, context):
        def action():
            if self.builtin_preset:
                from .facade_presets import three_floor_facade
                config = three_floor_facade()
            else:
                config = json.loads(Path(self.filepath).read_text(encoding="utf-8"))
            parts = facade.generate(config)
            with TemporaryDirectory(prefix="sculta-facade-") as temp:
                directory = Path(temp)
                compile_jobs(context, directory, [
                    {"id":name, "code":code} for name,code in parts.items()
                ])
                root = bpy.data.objects.new("Sculta Facade", None)
                context.collection.objects.link(root)
                root["sculta_facade_editor_id"] = uuid.uuid4().hex
                for name in parts:
                    component = import_single(directory / (name + ".glb"), name)
                    component.parent = root
            root.location = context.scene.cursor.location
            root["sculta_facade_config"] = json.dumps(config)
            select_object(context, root)
        return self.run_safely(context, action)


class SCULTA_OT_facade_selected_edges(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.facade_selected_edges"
    bl_label = "Generate selected facade edges"
    bl_description = "Generate agnostic facades for selected perimeter edges"

    @classmethod
    def poll(cls, context):
        return context.mode == "EDIT_MESH" and context.edit_object and context.edit_object.type == "MESH"

    def execute(self, context):
        def action():
            try:
                generate_selected_edge_facades(context)
            finally:
                if context.mode == "OBJECT" and context.active_object and context.active_object.type == "MESH":
                    bpy.ops.object.mode_set(mode="EDIT")
        return self.run_safely(context, action)


class SCULTA_OT_facade_load_selected(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.facade_load_selected"
    bl_label = "Load selected facade settings"
    bl_description = "Load saved parameters from the facade linked to the selected edge"

    @classmethod
    def poll(cls, context):
        return context.mode == "EDIT_MESH" and context.edit_object and context.edit_object.type == "MESH"

    def execute(self, context):
        edge_id = {"value": None}
        def action():
            edge_id["value"] = load_selected_facade_settings(context)
        result = self.run_safely(context, action)
        if result == {"FINISHED"}:
            self.report({"INFO"}, f"Loaded facade parameters for edge {edge_id['value']}.")
        return result


class SCULTA_OT_facade_regenerate_selected(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.facade_regenerate_selected"
    bl_label = "Regenerate selected facade"
    bl_description = "Replace only the facade linked to the selected boundary edge using the visible parameters"

    @classmethod
    def poll(cls, context):
        return context.mode == "EDIT_MESH" and context.edit_object and context.edit_object.type == "MESH"

    def execute(self, context):
        edge_id = {"value": None}
        def action():
            edge_id["value"] = regenerate_selected_facade(context)
        try:
            result = self.run_safely(context, action)
        finally:
            if context.mode == "OBJECT" and context.active_object and context.active_object.type == "MESH":
                bpy.ops.object.mode_set(mode="EDIT")
        if result == {"FINISHED"}:
            self.report({"INFO"}, f"Regenerated facade for edge {edge_id['value']}.")
        return result


class SCULTA_OT_block_facades(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.block_facades"
    bl_label = "Generate complete block facades"
    bl_description = "Generate basement, storeys and facade details around one polygon outline"

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and context.active_object and context.active_object.type == "MESH"

    def execute(self, context):
        return self.run_safely(context, lambda: generate_block_facades(context))


class SCULTA_OT_load(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.load"
    bl_label = "Load building settings"

    def execute(self, context):
        def action():
            building = active_building(context)
            if building is None:
                raise ValueError("Select a Sculta building.")
            options = context.scene.sculta_building
            params = json.loads(building["sculta_parameters"])
            options.seed = building["seed"]
            options.width = params["width"]
            options.depth = params["depth"]
            options.height_scale = params.get("height_scale", 1)
            options.bays = str(params["front_bays"])
            options.facade_only = not params["attached_volume"]
            options.corner = bool(params["left_side_visible"])
            options.terrace = bool(params.get("corner_terrace", 0))
        return self.run_safely(context, action)


class SCULTA_OT_regenerate(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.regenerate"
    bl_label = "Regenerate with panel seed"
    update_shape: BoolProperty(default=False, options={"HIDDEN"})

    def execute(self, context):
        def action():
            old = active_building(context)
            if old is None:
                raise ValueError("Select a Sculta building or one of its objects.")
            seed = context.scene.sculta_building.seed
            params = {**json.loads(old["sculta_parameters"]), **variation(seed)}
            model = json.loads(old["sculta_placement"]) if old["sculta_placement"] else None
            if self.update_shape:
                if model:
                    raise ValueError("To resize a building in a block, edit the outline and regenerate the block.")
                params.update(panel_shape(context.scene.sculta_building))
            code = set_parameters(recipe_text(), params)
            with TemporaryDirectory(prefix="sculta-variation-") as temp:
                directory = Path(temp)
                compile_jobs(context, directory, [{"id":"building","code":code}])
                path = directory / "building.glb"
                group = import_model(path, model) if model else import_single(path, old.name)
            group.parent = old.parent
            group.matrix_parent_inverse = old.matrix_parent_inverse.copy()
            group.matrix_basis = old.matrix_basis.copy()
            annotate(group, model, params, seed)
            old_name = old.name
            for obj in reversed(hierarchy(old)):
                bpy.data.objects.remove(obj, do_unlink=True)
            group.name = old_name
            select_object(context, group)
        return self.run_safely(context, action)


def _local_variation(path, model, source):
    group = import_model(path, model) if model else import_single(path, "Temporary Sculta")
    group.parent = source.parent
    group.matrix_parent_inverse = source.matrix_parent_inverse.copy()
    group.matrix_basis = source.matrix_basis.copy()
    return group


def _projections(recipe, params):
    script = set_parameters(recipe, params).split("\nsingle =",1)[0]
    args = "width,depth,front_bays,side_bays,left_side_visible"
    result = script + f"\nstone = finish_stone(lod_projections({args}) | scale(1,1,height_scale))\n"
    terrace_enabled = params.get("corner_terrace") and params.get("left_side_visible")
    first_floor_iron = (not terrace_enabled and params.get("first_floor_iron_railing")
                   and params.get("first_floor_balcony_type", 1))
    if params.get("top_floor_small_balcony",1) or first_floor_iron:
        result += "metal = finish_metal(add(lod_railings(width,front_bays,left_side_visible)) | scale(1,1,height_scale))\n"
    return result


def place_mid_lod(context, source, size):
    params = json.loads(source["sculta_parameters"])
    model = json.loads(source["sculta_placement"]) if source["sculta_placement"] else None
    recipe = recipe_text()
    bake_params = {**params,"first_floor_balcony_type":0,"top_floor_small_balcony":0,
                   "corner_terrace":0,"cornice_brackets":0,
                   "cornice_dentils":0,"include_cornice":0}
    original_materials = {obj.name.split(".")[0]: obj.active_material for obj in source.children
                          if obj.type == "MESH" and SOURCE not in obj}
    with TemporaryDirectory(prefix="sculta-lod1-") as temp:
        directory = Path(temp)
        compile_jobs(context, directory, [
            {"id":"surfaces", "code":set_parameters(recipe,bake_params)},
            {"id":"projections", "code":_projections(recipe,params)},
        ])
        high = _local_variation(directory / "surfaces.glb", model, source)
        trim = _local_variation(directory / "projections.glb", model, source)
        surfaces = list(high.children)
        pieces = list(trim.children)
        for obj in surfaces:
            material = original_materials.get(obj.name.split(".")[0])
            if material:
                obj.active_material = material
        for obj in pieces:
            obj.hide_set(True)
            obj.hide_render = True
        context.view_layer.update()
        proxy = generate_lod(context, source, recipe, size, LOD_MID, surfaces)
        for obj in pieces:
            world = obj.matrix_world.copy()
            obj.parent = proxy
            obj.matrix_world = world
        for obj in surfaces:
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if data.users == 0:
                bpy.data.meshes.remove(data)
        for obj in (high,trim):
            bpy.data.objects.remove(obj, do_unlink=True)
        show_lod(source, True, LOD_MID)


class SCULTA_OT_mid_lod(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.generate_mid_lod"
    bl_label = "Generate intermediate LOD"

    def execute(self, context):
        def action():
            building = active_building(context)
            if building is None:
                raise ValueError("Select a Sculta building.")
            place_mid_lod(context, building, int(context.scene.sculta_building.atlas))
        return self.run_safely(context, action)


def active_lod(context, source):
    current = context.active_object
    while current and current != source:
        for key in (LOD_MID,LOD):
            if current == source.get(key):
                return key
        current = current.parent
    return LOD if source.get(LOD) else LOD_MID


class SCULTA_OT_lod(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.generate_lod"
    bl_label = "Generate distant LOD"

    def execute(self, context):
        def action():
            building = active_building(context)
            if building is None:
                raise ValueError("Select a Sculta building.")
            size = int(context.scene.sculta_building.atlas)
            generate_lod(context, building, recipe_text(), size)
        return self.run_safely(context, action)


class SCULTA_OT_show_lod(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.show_lod"
    bl_label = "Show level of detail"
    lod_level: EnumProperty(items=[("AUTO","Toggle",""),("ORIGINAL","Original",""),(LOD_MID,"LOD 1",""),(LOD,"LOD 2","")],default="AUTO")

    def execute(self, context):
        def action():
            building = active_building(context)
            if not building:
                raise ValueError("Select a Sculta building.")
            key = active_lod(context,building) if self.lod_level in ("AUTO","ORIGINAL") else self.lod_level
            obj = building.get(key)
            if not obj:
                raise ValueError("Generate the level of detail first.")
            show_lod = self.lod_level != "ORIGINAL" and (self.lod_level != "AUTO" or obj.hide_get())
            show_lod(building, show_lod, key)
            select_object(context, obj if show_lod else building)
        return self.run_safely(context, action)


class SCULTA_OT_export_lod(ScultaOperation, bpy.types.Operator, ExportHelper):
    bl_idname = "sculta.export_lod"
    bl_label = "Export selected LOD as GLB"
    filename_ext = ".glb"
    filter_glob: StringProperty(default="*.glb", options={"HIDDEN"})

    def execute(self, context):
        def action():
            building = active_building(context)
            if not building:
                raise ValueError("Select a Sculta building.")
            obj = building.get(active_lod(context,building))
            if not obj:
                raise ValueError("Generate the level of detail first.")
            hidden = [(part,part.hide_get()) for part in hierarchy(obj)]
            selected = list(context.selected_objects)
            active = context.view_layer.objects.active
            try:
                bpy.ops.object.select_all(action="DESELECT")
                for part,_ in hidden:
                    part.hide_set(False)
                    part.select_set(True)
                context.view_layer.objects.active = obj
                bpy.ops.export_scene.gltf(filepath=self.filepath, export_format="GLB",
                                          use_selection=True)
            finally:
                bpy.ops.object.select_all(action="DESELECT")
                for part,state in hidden:
                    part.hide_set(state)
                for item in selected:
                    item.select_set(True)
                context.view_layer.objects.active = active
        return self.run_safely(context, action)


class SCULTA_OT_tutorial(bpy.types.Operator):
    bl_idname = "sculta.open_tutorial"
    bl_label = "Open tutorial"
    bl_description = "Read the tutorial in Blender's Text Editor; use Shift F5 to return"

    def execute(self, context):
        if not context.area:
            return {"CANCELLED"}
        path = Path(__file__).with_name("TUTORIAL.md")
        try:
            doc = bpy.data.texts.get("Sculta Building Tutorial")
            if doc is None:
                doc = bpy.data.texts.load(str(path), internal=True)
                doc.name = "Sculta Building Tutorial"
                doc.use_fake_user = True
            context.area.type = "TEXT_EDITOR"
            context.area.spaces.active.text = doc
        except OSError as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}


class SCULTA_PT_panel(bpy.types.Panel):
    bl_label = "Sculta Building"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Sculta"

    def draw(self, context):
        layout = self.layout
        options = context.scene.sculta_building
        layout.operator("sculta.open_tutorial")
        building_editor.draw(layout, context)
        facade_editor.draw_editor(layout, context)

        def disclosure(parent, field):
            parent.prop(options, field, emboss=False,
                        icon="TRIA_DOWN" if getattr(options, field) else "TRIA_RIGHT")

        box = layout.box()
        disclosure(box, "show_perimeter")
        if options.show_perimeter:
            box.prop(options, "roof_terrace")
            box.operator("sculta.block_facades")
            box.operator("sculta.facade_json")
            disclosure(box, "show_edge_tools")
            if options.show_edge_tools:
                box.label(text="Select boundary edges in Edit Mode")
                for field in ("facade_style", "facade_height", "facade_bays", "wall_thickness",
                              "facade_basement", "facade_basement_height", "facade_basement_bays",
                              "facade_basement_grilles"):
                    box.prop(options, field)
                box.operator("sculta.facade_selected_edges", text="Generate selected facade edge")
                # The edge synchronization operators remain available through F3
                # for existing projects. Facade editing uses the facade editor.

        box = layout.box()
        disclosure(box, "show_presets")
        if options.show_presets:
            box.prop(options, "seed")
            for field in ("width","depth","height_scale","bays","facade_only","corner"):
                box.prop(options,field)
            if options.corner:
                box.prop(options,"terrace")
            box.operator("sculta.building")
            box.separator()
            box.prop(options,"fronts")
            box.operator("sculta.outline")
            box.operator("sculta.block")
            box.operator("sculta.perimeter_json")
        building = active_building(context)
        if building:
            layout.label(text=f"Selected building seed: {building['seed']}")
            layout.operator("sculta.load")
            layout.operator("sculta.regenerate")
            lod = layout.box()
            lod.label(text="Levels of detail")
            lod.prop(options, "atlas")
            lod.operator("sculta.generate_mid_lod")
            lod.operator("sculta.generate_lod")
            if building.get(LOD) or building.get(LOD_MID):
                row = lod.row(align=True)
                row.operator("sculta.show_lod",text="Original").lod_level = "ORIGINAL"
                if building.get(LOD_MID):
                    row.operator("sculta.show_lod",text="LOD 1").lod_level = LOD_MID
                if building.get(LOD):
                    row.operator("sculta.show_lod",text="LOD 2").lod_level = LOD
                lod.operator("sculta.export_lod")
            if not building["sculta_placement"]:
                layout.operator("sculta.regenerate",text="Apply seed and dimensions").update_shape = True


CLASSES = (SCULTA_Preferences,SCULTA_Settings,SCULTA_OT_tutorial,
           SCULTA_OT_building,SCULTA_OT_outline,
           SCULTA_OT_block,SCULTA_OT_json,SCULTA_OT_facade_json,SCULTA_OT_facade_selected_edges,SCULTA_OT_facade_load_selected,SCULTA_OT_facade_regenerate_selected,SCULTA_OT_block_facades,SCULTA_OT_load,SCULTA_OT_regenerate,SCULTA_OT_mid_lod,SCULTA_OT_lod,SCULTA_OT_show_lod,SCULTA_OT_export_lod,SCULTA_PT_panel)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.sculta_building = PointerProperty(type=SCULTA_Settings)
    facade_editor.register()
    building_editor.register()


def unregister():
    building_editor.unregister()
    facade_editor.unregister()
    del bpy.types.Scene.sculta_building
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
