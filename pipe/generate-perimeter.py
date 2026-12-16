"""Prepare Sculta recipes and assemble modules around a JSON perimeter."""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import sys

EPSILON = 1e-8
RECIPE = Path(__file__).with_name("building-block.sculta")


def vector_add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def vector_scale(a, factor):
    return tuple(x * factor for x in a)


def difference(a, b):
    return vector_add(a, vector_scale(b, -1))


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def segments_touch(a, b, c, d):
    def orientation(p, q, r):
        value = cross(difference(q, p), difference(r, p))
        return 0 if abs(value) < EPSILON else (1 if value > 0 else -1)

    boxes_overlap = all(
        max(min(a[i], b[i]), min(c[i], d[i]))
        <= min(max(a[i], b[i]), max(c[i], d[i])) + EPSILON
        for i in range(2)
    )
    return (boxes_overlap and orientation(a, b, c) * orientation(a, b, d) <= 0
            and orientation(c, d, a) * orientation(c, d, b) <= 0)


def read_perimeter(config):
    vertices = [tuple(point) for point in config["vertices"]]
    if len(vertices) > 1 and vertices[0] == vertices[-1]:
        vertices.pop()
    sides = config["sides"]
    if len(vertices) < 3 or len(vertices) != len(sides):
        raise ValueError("Provide a description for each polygon side.")
    if any(len(point) != 2 or not all(math.isfinite(x) for x in point) for point in vertices):
        raise ValueError("Each vertex must contain two finite coordinates in meters.")
    n = len(vertices)
    vectors = [difference(vertices[(i + 1) % n], v) for i, v in enumerate(vertices)]
    lengths = [math.hypot(*vector) for vector in vectors]
    if min(lengths) <= EPSILON or sum(cross(v, vectors[i]) for i, v in enumerate(vertices)) <= EPSILON:
        raise ValueError("Use distinct vertices in counterclockwise order.")
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            if segments_touch(vertices[i], vertices[(i + 1) % n], vertices[j], vertices[(j + 1) % n]):
                raise ValueError("The perimeter intersects itself.")
    directions = [vector_scale(vector, 1 / length) for vector, length in zip(vectors, lengths)]
    if any(abs(cross(directions[i - 1], directions[i])) < EPSILON for i in range(n)):
        raise ValueError("Remove vertices aligned with their neighbors.")
    return vertices, directions, lengths


def format_value(value):
    if isinstance(value, bool):
        return str(int(value))
    if isinstance(value, (int, float)) and math.isfinite(value):
        return f"{value:.12g}"
    if isinstance(value, list) and len(value) == 3:
        return "(" + ",".join(format_value(x) for x in value) + ")"
    raise ValueError(f"Unsupported Sculta value: {value!r}")


def set_parameters(recipe, params):
    for key, value in params.items():
        pattern = rf"^{re.escape(key)} = [^\n]+$"
        recipe, count = re.subn(pattern, lambda _: f"{key} = {format_value(value)}", recipe, flags=re.M)
        if count != 1:
            raise ValueError(f"Unknown or ambiguous Sculta parameter: {key}")
    return recipe


def generate(config, recipe):
    vertices, directions, lengths = read_perimeter(config)
    n = len(vertices)
    corners = config["corners"]
    if len(corners) != n:
        raise ValueError("Provide a description for each corner building.")
    defaults = config.get("defaults", {})
    styles = config.get("styles", {})
    names = ("basement_height", "raised_floor_height", "first_floor_height", "second_floor_height", "top_floor_height", "height_scale")
    values = {name: float(re.search(rf"^{name} = ([^#\n]+)", recipe, re.M)[1]) for name in names}
    default_scale = values.pop("height_scale")
    profiles = {}

    def add_profile(label, entry):
        params = {**defaults, **styles.get(entry.get("style"), {}), **entry.get("parameters", {})}
        if entry.get("style") and entry["style"] not in styles:
            raise ValueError(f"Unknown style: {entry['style']}")
        h = sum(params.get(k, v) for k, v in values.items()) * params.get("height_scale", default_scale)
        profiles[label] = (params, h)

    for i, corner in enumerate(corners):
        add_profile(f"corner-{i+1:02d}", corner)
    rows = []
    for i, side in enumerate(config["sides"]):
        interior = side.get("fronts", [])
        start, end = side["corner_spans"]
        labels = [f"corner-{i+1:02d}"]
        weights = [entry.get("weight", 1) for entry in interior]
        if start <= 0 or end <= 0 or any(weight <= 0 for weight in weights):
            raise ValueError(f"Side lengths and weights for side {i+1} must be positive.")
        usable = lengths[i] - start - end
        if (interior and usable <= EPSILON) or (not interior and abs(usable) > EPSILON):
            raise ValueError(f"Fronts do not cover side {i+1}.")
        for j, entry in enumerate(interior):
            label = f"side-{i+1:02d}-{j+1:02d}"
            labels.append(label)
            add_profile(label, entry)
        labels.append(f"corner-{(i+1)%n+1:02d}")
        widths = [start, *(usable*w/sum(weights) for w in weights), end]
        rows.append(list(zip(labels, widths)))

    def axes(width):
        return 7 if width >= 25 else 5 if width >= 16 else 3

    models = []
    for i, row in enumerate(rows):
        offset = 0
        u = directions[i]
        for j, (label, width) in enumerate(row[:-1]):
            params, height = profiles[label]
            at = vector_add(vertices[i], vector_scale(u, offset))
            corner = j == 0
            prev = rows[i-1]
            return_width = prev[-1][1] if corner else params.get("blank_return_depth", 8)
            finalized = {
                **params, "width": width, "depth": return_width,
                "front_bays": params.get("front_bays", axes(width)),
                "side_bays": params.get("side_bays", axes(return_width)),
                "attached_volume": 0, "left_side_visible": int(corner),
                "returns_above_neighbors": 1,
                "left_neighbor_height": -1 if corner else profiles[row[j-1][0]][1],
                "right_neighbor_height": profiles[row[j+1][0]][1],
                "side_rear_neighbor_height": profiles[prev[-2][0]][1] if corner else -1,
            }
            if finalized["front_bays"] < 3 or finalized["front_bays"] % 2 != 1:
                raise ValueError(f"{label} requires an odd number of bays, at least 3.")
            v = vector_scale(directions[i-1], -1) if corner else (-u[1], u[0])
            miter = vector_scale(vector_add(u, v), 1 / cross(u, v))
            models.append(dict(id=label, at=at, u=u, v=v, miter=miter, corner=corner,
                               width=width, height=height, params=finalized, code=set_parameters(recipe, finalized)))
            offset += width
    return vertices, models


def import_model(path, model):
    import bmesh
    import bpy

    bpy.ops.import_scene.gltf(filepath=str(path))
    pieces = list(bpy.context.selected_objects)
    group = bpy.data.objects.new(model["id"], None)
    bpy.context.collection.objects.link(group)
    group.location = (*model["at"], 0)
    u, v, miter = model["u"], model["v"], model["miter"]
    normal_front = (-u[1], u[0])
    normal_side = (v[1], -v[0])
    blend_distance = 4.0
    for piece in pieces:
        if piece.type != "MESH":
            continue
        world = piece.matrix_world.copy()
        mesh = bmesh.new()
        mesh.from_mesh(piece.data)
        mesh.transform(world)
        half = model["width"] / 2
        if model["corner"]:
            for cut in (-blend_distance, 0, blend_distance):
                bmesh.ops.bisect_plane(
                    mesh, geom=[*mesh.verts, *mesh.edges, *mesh.faces], dist=1e-6,
                    plane_co=(-half+cut, 0, 0), plane_no=(1, -1, 0),
                )
        for vertex in mesh.verts:
            x, y, z = vertex.co
            x += half
            if x >= y:
                along, depth, axis, normal = x, y, u, normal_front
            else:
                along, depth, axis, normal = y, x, v, normal_side
            weight = max(0, 1-abs(x-y)/blend_distance)
            shear = difference(miter, vector_add(axis, normal))
            projected_normal = vector_add(normal, vector_scale(shear, weight))
            xy = vector_add(vector_scale(axis, along), vector_scale(projected_normal, depth))
            vertex.co = (*xy, z)
        mesh.normal_update()
        mesh.to_mesh(piece.data)
        mesh.free()
        piece.parent = group
        piece.matrix_parent_inverse.identity()
        piece.matrix_basis.identity()
        piece.data.update()
    return group


def assemble(workdir, output, preview):
    import bpy

    layout = json.loads((workdir / "assembly.json").read_text())
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    for model in layout["models"]:
        import_model(workdir / f"{model['id']}.glb", model)

    bpy.ops.export_scene.gltf(filepath=str(output), export_format="GLB")
    if preview:
        render(scene, layout["vertices"], preview)


def render(scene, vertices, output):
    import bpy
    from mathutils import Vector

    xmin, ymin = map(min, zip(*vertices))
    xmax, ymax = map(max, zip(*vertices))
    cx, cy = (xmin+xmax)/2, (ymin+ymax)/2
    distance = math.hypot(xmax-xmin, ymax-ymin)
    bpy.ops.mesh.primitive_plane_add(size=distance*20, location=(cx,cy,-.03))
    floor = bpy.context.object
    floor.name = "Suolo anteprima"
    mat = bpy.data.materials.new("Suolo")
    mat.diffuse_color = (.30,.32,.34,1)
    floor.data.materials.append(mat)
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.object
    sun.rotation_euler = Vector((-.55,.66,-1)).to_track_quat("-Z","Y").to_euler()
    sun.data.energy = 2.1
    sun.data.angle = .12
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes["Background"]
    sky.inputs["Color"].default_value = (.77,.83,1.0,1.0)
    sky.inputs["Strength"].default_value = .55
    bpy.ops.object.camera_add(location=(cx+.76*distance,cy-.84*distance,distance*.98))
    camera = bpy.context.object
    camera.rotation_euler = (Vector((cx,cy,6))-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = distance*1.12
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 20
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1550
    scene.render.resolution_y = 1400
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("workdir", type=Path)
    parser.add_argument("--sculta", help="Path to the Sculta CLI to compile recipes")
    args = parser.parse_args(argv)
    recipe = RECIPE.read_text()
    vertices, models = generate(json.loads(args.config.read_text()), recipe)
    args.workdir.mkdir(parents=True, exist_ok=True)
    for model in models:
        path = args.workdir / f"{model['id']}.sculta"
        path.write_text(model.pop("code"))
        if args.sculta:
            subprocess.run([args.sculta, "eval", "--strict", "--scene", "--out",
                            str(path.with_suffix(".glb")), str(path)], check=True)
    (args.workdir / "assembly.json").write_text(json.dumps({"vertices": vertices, "models": models}, indent=2))
    print(f"{len(models)} buildings, including {len(vertices)} corner buildings.")


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--" in args and args[args.index("--")+1:][:1] == ["assemble"]:
        paths = [Path(arg).resolve() for arg in args[args.index("--")+2:]]
        if len(paths) not in (2, 3):
            raise SystemExit("assemble DIRECTORY OUTPUT.glb [PREVIEW.png]")
        assemble(paths[0], paths[1], paths[2] if len(paths) == 3 else None)
    else:
        main(args)
