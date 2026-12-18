"""Run inside Blender with --background --python tests/blender_facade_check.py."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

import bpy

package = Path(__file__).resolve().parents[1] / "sculta_building"
spec = importlib.util.spec_from_file_location(
    "sculta_check", package / "__init__.py", submodule_search_locations=[str(package)])
addon = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = addon
spec.loader.exec_module(addon)

for polygon in ((0, 1, 2, 3), (3, 2, 1, 0)):
    mesh = bpy.data.meshes.new("Facade test")
    mesh.from_pydata([(0, 0, 0), (30, 0, 0), (30, 20, 0), (0, 20, 0)], [], [polygon])
    obj = bpy.data.objects.new("Facade test", mesh)
    try:
        config = addon.block_facade_config(obj)
        paths = config["facades"]
        ids = [item.value for item in mesh.attributes["sculta_edge_id"].data]
        assert len(set(ids)) == 4 and min(ids) > 0
        assert ids == [item.value for item in mesh.attributes["sculta_edge_id"].data]
        assert len(paths) == 16
        for path in paths:
            assert isinstance(path["level"], int)
            assert addon.facade.generate({**config, "facades": [path]})
        ground = [path for path in paths if path["level"] == 0]
        assert len(ground) == 4
        for path in ground:
            a, b = path["points"]
            midpoint = ((a[0]+b[0])/2, (a[1]+b[1])/2)
            assert (b[0]-a[0])*(10-midpoint[1]) - (b[1]-a[1])*(15-midpoint[0]) > 0
        edge = {"edge_id": ids[0], "points": ground[0]["points"], "z": 0}
        root = {"sculta_facade_config": addon.json.dumps(
            {**config, "facades": [p for p in paths if p["id"].split("-l")[0] == ground[0]["id"]]})}
        settings = SimpleNamespace(
            facade_loaded_edge_id=ids[0], facade_loaded_height=ground[0]["height"],
            facade_height=ground[0]["height"], facade_bays=4, facade_basement=True,
            facade_basement_height=1.4, facade_basement_bays=4,
            facade_basement_grilles=True, facade_style="roman-umbertine", wall_thickness=.45)
        restored = addon.configured_facade_for_edge(edge, settings, root)
        assert [p["height"] for p in restored["facades"]] == [
            p["height"] for p in addon.json.loads(root["sculta_facade_config"])["facades"]]
    finally:
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(mesh)

print("Sculta Blender facade checks passed")
