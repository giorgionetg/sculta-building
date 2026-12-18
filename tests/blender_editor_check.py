"""Integration check. Run in Blender with Node and cached sculta-3d@0.4.7."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

import bpy

package = Path(__file__).resolve().parents[1] / "sculta_building"
spec = importlib.util.spec_from_file_location(
    "sculta_editor_check", package / "__init__.py", submodule_search_locations=[str(package)])
addon = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = addon
spec.loader.exec_module(addon)
cli = next((Path.home() / ".npm/_npx").glob("*/node_modules/sculta-3d/bin/sculta.mjs"))
node = shutil.which("node") or str(next((Path.home() / ".nvm/versions/node").glob("*/bin/node")))


def compile_for_test(context, directory, jobs):
    (directory / "jobs.json").write_text(json.dumps(jobs))
    subprocess.run([node, str(package / "compile_jobs.mjs"), str(directory), node, str(cli)],
                   check=True, capture_output=True, text=True)


addon.compile_jobs = compile_for_test
window = bpy.context.window
original_scene = window.scene
original_objects = set(bpy.data.objects)
original_meshes = set(bpy.data.meshes)
original_materials = set(bpy.data.materials)
original_images = set(bpy.data.images)
scene = bpy.data.scenes.new("Sculta acceptance temporary")
addon.facade_editor.register()
try:
    window.scene = scene
    points = [[0, 0], [20, 0]]
    config = {"style": "roman-umbertine", "wall_thickness": .45,
              "facades": [{"id": f"floor-{i}", "level": i, "z": z, "height": h,
                           "points": points, "segments": {"0": {"bays": 4}}}
                          for i, (z, h) in enumerate(((0, 4.5), (4.5, 4), (8.5, 3.5)))]}
    roots = []
    for name in ("Sculta Facade A", "Sculta Facade B"):
        root = bpy.data.objects.new(name, None)
        scene.collection.objects.link(root)
        root["sculta_facade_root"] = True
        root["sculta_facade_config"] = json.dumps(config)
        roots.append(root)

    def select(root):
        bpy.ops.object.select_all(action="DESELECT")
        root.select_set(True)
        bpy.context.view_layer.objects.active = root

    select(roots[1])
    assert bpy.ops.sculta.editor_load() == {"FINISHED"}
    assert bpy.ops.sculta.editor_generate() == {"FINISHED"}
    other_children = set(roots[1].children_recursive)
    other_config = roots[1]["sculta_facade_config"]
    select(roots[0])
    assert bpy.ops.sculta.editor_load() == {"FINISHED"}
    assert bpy.ops.sculta.editor_generate() == {"FINISHED"}
    component = next(obj for obj in roots[0].children_recursive if obj.type == "MESH")
    select(component)
    assert bpy.ops.sculta.editor_load() == {"FINISHED"}
    editor = scene.sculta_facade_editor
    assert len(editor.floors) == 3
    bpy.ops.sculta.editor_floor(action="ADD")
    editor.index = 0
    editor.floors[0].door = True
    editor.floors[0].door_center = 10
    editor.floors[0].door_width = 2.2
    editor.floors[0].door_height = 3.4
    assert bpy.ops.sculta.editor_generate() == {"FINISHED"}
    updated = json.loads(roots[0]["sculta_facade_config"])
    assert len(updated["facades"]) == 4
    assert any(o.get("kind") == "door" for o in updated["facades"][0]["segments"]["0"]["openings"])
    assert roots[0].children_recursive
    assert set(roots[1].children_recursive) == other_children
    assert roots[1]["sculta_facade_config"] == other_config
    before_failure = set(roots[0].children_recursive)
    saved_config = roots[0]["sculta_facade_config"]
    def fail_compile(*args):
        raise ValueError("Simulated compile failure")
    addon.compile_jobs = fail_compile
    try:
        bpy.ops.sculta.editor_generate()
    except RuntimeError:
        pass
    assert set(roots[0].children_recursive) == before_failure
    assert roots[0]["sculta_facade_config"] == saved_config
    print("SCULTA_EDITOR_ACCEPTANCE_PASS")
finally:
    window.scene = original_scene
    for obj in set(bpy.data.objects) - original_objects:
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.scenes.remove(scene)
    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
        original = {bpy.data.meshes: original_meshes, bpy.data.materials: original_materials,
                    bpy.data.images: original_images}[collection]
        for item in set(collection) - original:
            if item.users == 0:
                collection.remove(item)
    addon.facade_editor.unregister()
