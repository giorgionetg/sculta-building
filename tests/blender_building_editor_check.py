"""Integration check for the shared-building UI operators in Blender.

Run with the workspace add-on enabled in a disposable Blender session.
This script uses a temporary scene and restores the previous scene.
"""
import json
import math
import tempfile
from pathlib import Path

import bpy


def check(editor):
    win = bpy.context.window
    previous = win.scene
    scene = bpy.data.scenes.new("Sculta shared building checks")
    old_objects = set(bpy.data.objects)
    old_texts = set(bpy.data.texts)
    try:
        win.scene = scene
        assert bpy.ops.sculta.building_example() == {"FINISHED"}
        root = bpy.context.active_object
        settings = scene.sculta_shared_editor
        assert bpy.ops.sculta.building_regenerate() == {"FINISHED"}
        bpy.context.view_layer.update()
        assert {o.get("sculta_facade_id") for o in root.children} == {
            "facade-1", "facade-2", "facade-3", "facade-4"}

        def bounds(obj):
            points = [o.matrix_world @ v.co for o in obj.children_recursive
                      if o.type == "MESH" for v in o.data.vertices]
            return tuple((min(p[i] for p in points), max(p[i] for p in points))
                         for i in range(3))

        def roof_bounds():
            return bounds(next(o for o in root.children if o.name.startswith("f0_terrace")))

        def signature(fid):
            result = []
            for group in root.children:
                if group.get("sculta_facade_id") != fid:
                    continue
                points = sorted(tuple(round(c, 4) for c in (o.matrix_world @ v.co))
                                for o in group.children_recursive if o.type == "MESH"
                                for v in o.data.vertices)
                result.append((group.name.split(".")[0], points))
            return sorted(result)

        initial_roof = roof_bounds()
        model = editor.read_draft(root)
        assert len(model["floors"]) == 4
        assert math.isclose(model["roof_terrace"]["parapet_height"], 1.2)
        assert math.isclose(model["roof_terrace"]["deck_inset"], .4)
        settings.floor_index = 1
        settings.height = model["floors"][1]["height"] + .4
        assert bpy.ops.sculta.building_draft(action="HEIGHT") == {"FINISHED"}
        assert bpy.ops.sculta.building_regenerate() == {"FINISHED"}
        bpy.context.view_layer.update()
        assert abs(roof_bounds()[2][1] - initial_roof[2][1] - .4) < .02
        configs = editor.parametric_model.translate(editor.read_draft(root))
        top = sum(f["height"] for f in editor.read_draft(root)["floors"])
        for config in configs.values():
            for path in config["facades"]:
                assert all(abs(n["height"]-top) < 1e-6 for n in path["neighbors"].values())
        # Exercise the add and remove buttons with shared grid coverage.
        assert bpy.ops.sculta.building_draft(action="ADD") == {"FINISHED"}
        assert bpy.ops.sculta.building_regenerate() == {"FINISHED"}
        assert len(editor.read_draft(root)["floors"]) == 5
        assert bpy.ops.sculta.building_draft(action="REMOVE") == {"FINISHED"}
        assert bpy.ops.sculta.building_regenerate() == {"FINISHED"}
        bpy.context.view_layer.update()
        unchanged = signature("facade-2")
        settings.grid_index = 1
        settings.positions = "4, 10"
        assert bpy.ops.sculta.building_draft(action="GRID") == {"FINISHED"}
        assert bpy.ops.sculta.building_regenerate() == {"FINISHED"}
        bpy.context.view_layer.update()
        assert signature("facade-2") == unchanged
        assert editor.read_draft(root)["composition_grids"][1]["layout"]["positions"] == [4, 10]
        # An invalid model must retain the previous objects and committed model.
        saved = root[editor.MODEL]
        children = set(root.children_recursive)
        model = editor.read_draft(root)
        model["floors"][0]["height"] = -1
        editor.write_draft(root, model)
        try:
            outcome = bpy.ops.sculta.building_regenerate()
        except RuntimeError:
            outcome = {"CANCELLED"}
        assert outcome == {"CANCELLED"}
        assert set(root.children_recursive) == children and root[editor.MODEL] == saved
        assert bpy.ops.sculta.building_draft(action="RESET") == {"FINISHED"}
        # Write and reload the building and text as Blender datablocks.
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "building.blend")
            text = bpy.data.texts[root[editor.DRAFT]]
            bpy.data.libraries.write(path, {root, *root.children_recursive, text}, fake_user=True)
            with bpy.data.libraries.load(path, link=False) as (source, target):
                target.objects = [root.name]
                target.texts = [text.name]
            loaded_root = target.objects[0]
            loaded_text = target.texts[0]
            assert json.loads(loaded_root[editor.MODEL]) == json.loads(saved)
            assert json.loads(loaded_text.as_string()) == json.loads(saved)
        return {"floors": 4, "facades": 4, "roof_delta": .4,
                "grid_edit": [4, 10], "failure_preserved": True,
                "blend_datablocks_reloaded": True}
    finally:
        win.scene = previous
        for obj in set(bpy.data.objects)-old_objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        for text in set(bpy.data.texts)-old_texts:
            bpy.data.texts.remove(text)
        bpy.data.scenes.remove(scene)
