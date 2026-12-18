"""Run in isolated Blender: blender -b -t 2 -P tests/blender_shared_presets_check.py.

Registers the workspace add-on in this process only. Does not install it.
"""
import hashlib
import json
from collections import Counter, defaultdict
import os
from pathlib import Path
import sys
import traceback

import addon_utils
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("SCULTA_REVIEW_OUT", "/tmp/sculta010"))
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))
addon_utils.modules_refresh()
addon = addon_utils.enable("sculta_building", default_set=True)
assert addon is not None
from sculta_building import building_editor as editor
from sculta_building import shared_presets

prefs = bpy.context.preferences.addons["sculta_building"].preferences
prefs.node = os.environ.get("SCULTA_NODE", "node")
prefs.sculta_js = os.environ["SCULTA_CLI"]
scene = bpy.context.scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
result = {"blender": bpy.app.version_string, "addon_version": addon.bl_info["version"],
          "loaded_from": str(Path(addon.__file__).resolve()), "steps": []}


def op(operator, **kwargs):
    try:
        return operator(**kwargs)
    except RuntimeError as error:
        return {"ERROR": str(error)}


def regenerate():
    assert op(bpy.ops.sculta.building_regenerate) == {"FINISHED"}
    bpy.context.view_layer.update()


def signature(root, fid):
    points = []
    for group in root.children:
        if group.get("sculta_facade_id") == fid:
            for obj in group.children_recursive:
                if obj.type == "MESH":
                    points.extend(tuple(round(c, 4) for c in obj.matrix_world @ v.co)
                                  for v in obj.data.vertices)
    return hashlib.sha256(repr(sorted(points)).encode()).hexdigest()


def structure(root):
    groups = [o for o in root.children if o.get("sculta_generated")]
    assert len({o.name for o in groups}) == len(groups)
    return len(groups), len(root.children_recursive)


def duplicate_faces(root):
    counts = Counter()
    groups = defaultdict(list)
    for obj in root.children_recursive:
        if obj.type != "MESH":
            continue
        points = [tuple(round(c, 5) for c in obj.matrix_world @ v.co) for v in obj.data.vertices]
        for polygon in obj.data.polygons:
            key = tuple(sorted(points[i] for i in polygon.vertices))
            counts[key] += 1
            groups[key].append(obj.name.split(".")[0])
    return dict(Counter("/".join(sorted(groups[k])) for k, n in counts.items() if n > 1))


def render(root, label):
    s = bpy.context.scene
    s.render.engine = "BLENDER_WORKBENCH"
    s.display.shading.light = "STUDIO"
    s.display.shading.studio_light = "paint.sl"
    s.display.shading.color_type = "MATERIAL"
    s.display.shading.show_shadows = True
    s.display.shading.show_cavity = True
    s.display.shading.cavity_type = "BOTH"
    s.display.shading.show_specular_highlight = True
    s.display.shading.background_type = "WORLD"
    s.view_settings.view_transform = "Standard"
    s.render.resolution_x = s.render.resolution_y = 900
    s.render.resolution_percentage = 100
    cam = bpy.data.objects.new("Review camera", bpy.data.cameras.new("Review camera"))
    s.collection.objects.link(cam)
    s.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 25
    center = Vector((0, 3.32, 9.45))
    for view, offset in (("frontale", (0,-40,0)), ("obliqua", (-24,-40,15))):
        cam.location = center + Vector(offset)
        cam.rotation_euler = (center-cam.location).to_track_quat("-Z","Y").to_euler()
        s.render.filepath = str(OUT / f"{label}-{view}.png")
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.context.view_layer.objects.active = root
    root.select_set(True)


try:
    settings = scene.sculta_shared_editor
    roots = []
    for variant, label in (("smooth", "pietra-liscia"), ("bossed", "bugnato")):
        settings.comparison = variant
        assert bpy.ops.sculta.building_comparison() == {"FINISHED"}
        root = bpy.context.active_object
        roots.append(root)
        assert editor.read_draft(root)["facades"] == shared_presets.comparison(variant)["facades"]
        regenerate()
        structure(root)
        duplicates = duplicate_faces(root)
        result.setdefault("coincident_faces", {})[label] = duplicates
        assert all(key == "wall/wall" for key in duplicates), duplicates
        # Hide the previous comparison during rendering.
        for other in roots[:-1]:
            for obj in other.children_recursive:
                obj.hide_render = True
        render(root, label)
        for obj in root.children_recursive:
            obj.hide_render = True
        result["steps"].append(f"{label}: generated and rendered")
    root = roots[-1]
    for obj in root.children_recursive:
        obj.hide_render = False
    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    bpy.context.view_layer.objects.active = root
    original = editor.read_draft(root)
    others = {fid: signature(root, fid) for fid in ("facade-2","facade-3","facade-4")}
    initial_structure = structure(root)
    settings.facade_index = settings.floor_index = settings.section_index = 0
    settings.scope = "SECTION"
    settings.edit_finishes = True
    settings.edit_cornice = False
    assert bpy.ops.sculta.building_finish(action="LOAD") == {"FINISHED"}
    settings.finish_color = (.65, .48, .30)
    assert bpy.ops.sculta.building_finish(action="APPLY") == {"FINISHED"}
    draft = editor.read_draft(root)
    expected = json.loads(json.dumps(original))
    actual_color = draft["facades"][0]["floor_details"][0]["sections"][0]["finishes"][0]["color"]
    expected["facades"][0]["floor_details"][0]["sections"][0]["finishes"][0]["color"] = actual_color
    assert draft == expected
    regenerate()
    assert structure(root) == initial_structure
    assert all(signature(root, fid) == sig for fid, sig in others.items())
    assert duplicate_faces(root) == result["coincident_faces"]["bugnato"]
    result["steps"].append("section color: unrelated model and geometry unchanged")
    saved = root[editor.MODEL]
    old = set(root.children_recursive)
    settings.span_end = "999"
    assert bpy.ops.sculta.building_finish(action="APPLY") == {"FINISHED"}
    invalid = editor.read_draft(root)
    assert op(bpy.ops.sculta.building_regenerate) != {"FINISHED"}
    assert set(root.children_recursive) == old and root[editor.MODEL] == saved
    assert editor.read_draft(root) == invalid
    assert bpy.ops.sculta.building_draft(action="RESET") == {"FINISHED"}
    settings.span_end = ""
    settings.finish_color = (.7, .5, .3)
    assert bpy.ops.sculta.building_finish(action="APPLY") == {"FINISHED"}
    pending = editor.read_draft(root)
    assert pending != json.loads(saved)
    from unittest.mock import patch
    with patch.object(addon, "compile_jobs", side_effect=ValueError("Simulated compiler failure")):
        assert op(bpy.ops.sculta.building_regenerate) != {"FINISHED"}
    assert set(root.children_recursive) == old and root[editor.MODEL] == saved
    assert editor.read_draft(root) == pending
    assert bpy.ops.sculta.building_draft(action="RESET") == {"FINISHED"}
    result["steps"].append("invalid interval and compiler failure preserve geometry and draft")
    settings.floor_index = 1
    settings.height = original["floors"][1]["height"] + .4
    assert bpy.ops.sculta.building_draft(action="HEIGHT") == {"FINISHED"}
    regenerate()
    expected = editor.read_draft(root)
    assert abs(expected["floors"][1]["height"] - original["floors"][1]["height"] - .4) < 1e-5
    assert structure(root) == initial_structure
    # Remove the independent smooth comparison before saving the review copy.
    for obj in reversed([roots[0], *roots[0].children_recursive]):
        bpy.data.objects.remove(obj, do_unlink=True)
    root_name = root.name
    path = OUT / "review-edited.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    root = bpy.data.objects[root_name]
    bpy.context.view_layer.objects.active = root
    root.select_set(True)
    assert editor.read_draft(root) == expected
    assert json.loads(root[editor.MODEL]) == expected
    regenerate()
    assert structure(root) == initial_structure
    assert editor.read_draft(root) == expected
    render(root, "modificato")
    result["steps"].append("shared height +0.40, save, reopen and regenerate")
    result["status"] = "passed"
except Exception:
    result["status"] = "failed"
    result["error"] = traceback.format_exc()
    raise
finally:
    (OUT / "blender-check.json").write_text(json.dumps(result, indent=2))
