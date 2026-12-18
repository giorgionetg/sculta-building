"""Verify real GLB opening centers on a nonuniform grid in a temporary scene."""
import json

import bpy
from sculta_building import composition_grid

window = bpy.context.window
old_scene = window.scene
old = {name: set(getattr(bpy.data, name)) for name in
       ("objects", "collections", "meshes", "materials", "images")}
scene = bpy.data.scenes.new("Sculta grid integration temporary")
try:
    window.scene = scene
    expected = [2, 6, 11]
    for style in ("roman-umbertine", "contemporary"):
        config = {
            "style": style, "composition_grid": {"mode": "manual", "positions": expected},
            "facades": [
                {"id": f"floor-{i}", "level": i, "points": [[0, 0], [14, 0]],
                 "z": i*4, "height": 4,
                 "segments": {"0": {"composition": {"shutters": False}}},
                 **({"basement": {"height": 1.4, "grilles": True}} if i == 0 else {})}
                for i in range(3)]}
        root = bpy.data.objects.new("Grid test " + style, None)
        scene.collection.objects.link(root)
        root["sculta_facade_root"] = True
        root["sculta_facade_config"] = json.dumps(config)
        bpy.ops.object.select_all(action="DESELECT")
        root.select_set(True)
        bpy.context.view_layer.objects.active = root
        bpy.ops.sculta.editor_load()
        assert bpy.ops.sculta.editor_generate() == {"FINISHED"}
        bpy.context.view_layer.update()
        assert composition_grid.resolve_grid(config)["axis_grids"]["composition"]["positions"] == expected
        for floor in range(3):
            group = next(o for o in root.children if o.name.startswith(f"floor{floor}_glass"))
            intervals = []
            for obj in group.children_recursive:
                if obj.type != "MESH":
                    continue
                # Each pane's vertices are grouped by its nearest axis.
                buckets = {x: [] for x in expected}
                for vertex in obj.data.vertices:
                    x = (obj.matrix_world @ vertex.co).x
                    buckets[min(expected, key=lambda a: abs(a-x))].append(x)
                for axis, xs in buckets.items():
                    if xs:
                        center = (min(xs)+max(xs))/2
                        assert abs(center-axis) < .02, (style, floor, axis, center)
                        intervals.append(axis)
            assert set(intervals) == set(expected), (style, floor, intervals)
    print("SCULTA_GRID_GEOMETRY_PASS")
finally:
    window.scene = old_scene
    for obj in set(bpy.data.objects)-old["objects"]:
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.scenes.remove(scene)
    for name in ("collections", "meshes", "materials", "images"):
        collection = getattr(bpy.data, name)
        for item in set(collection)-old[name]:
            if item.users == 0:
                collection.remove(item)
