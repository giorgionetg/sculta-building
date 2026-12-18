import ast
import copy
import json
import math
import re
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sculta_building"))
import parametric_model as model


def example():
    doc = (ROOT / "docs/proposals/parametric-model.md").read_text()
    return json.loads(doc.split("```json\n", 1)[1].split("```", 1)[0])


def recipe_centers(source, level, section):
    def binding(name):
        return next(line.split("=", 1)[1] for line in source.splitlines() if line.startswith(name+"="))
    axes = dict(ast.literal_eval(binding(f"_p{level}axes{section}")))
    openings = binding(f"_p{level}opraw{section}")
    def position(match):
        return str(axes[int(match.group(1))])
    openings = re.sub(rf"axis_position\(_p{level}axes{section},(\d+)\)", position, openings)
    return [o[0] for o in ast.literal_eval(openings)]


class ParametricModelTest(unittest.TestCase):
    def test_neighbor_tops_follow_shared_building_height(self):
        baseline_geometry = None
        for case, floor_height, base, expected_top in (
            ("original", 3.8, 0, 15.3),
            ("raised floor", 4.2, 0, 15.7),
            ("raised base", 3.8, 2, 17.3),
        ):
            with self.subTest(case=case):
                data = example()
                data["floors"][1]["height"] = floor_height
                data["base_z"] = base
                configs = model.translate(data)
                vertices = data["perimeter"]["vertices"]
                sides = data["perimeter"]["sides"]
                lengths = [math.dist(vertices[s["from"]], vertices[s["to"]]) for s in sides]
                geometry = []
                heights = [f["height"] for f in data["floors"]]
                for i, facade in enumerate(data["facades"]):
                    paths = configs[facade["id"]]["facades"]
                    self.assertEqual(len(paths), 4)
                    for j, path in enumerate(paths):
                        self.assertAlmostEqual(path["z"], base + sum(heights[:j]))
                        self.assertAlmostEqual(path["height"], heights[j])
                        for end, neighbor_index in (("start", (i-1) % 4), ("end", (i+1) % 4)):
                            neighbor = path["neighbors"][end]
                            self.assertAlmostEqual(neighbor["height"], expected_top)
                            self.assertAlmostEqual(neighbor["length"], lengths[neighbor_index])
                            geometry.append((neighbor["angle"], neighbor["length"]))
                if baseline_geometry is None:
                    baseline_geometry = geometry
                else:
                    self.assertEqual(geometry, baseline_geometry)

    def test_document_example_translates_and_generates(self):
        data = example()
        original = copy.deepcopy(data)
        configs = model.translate(data)
        self.assertEqual(data, original)
        paths = configs["facade-1"]["facades"]
        for path, z in zip(paths, [0, 4.5, 8.3, 11.9]):
            self.assertAlmostEqual(path["z"], z)
        self.assertIn("end", paths[0]["neighbors"])
        self.assertEqual(paths[0]["segments"]["0"]["openings"][1]["kind"], "door")
        recipes = model.generate_recipes(data)
        self.assertTrue(recipes["facade-1"])

    def test_two_sections_and_overlap(self):
        data = example()
        sections = data["facades"][0]["floor_details"][0]["sections"]
        sections[:] = [{"id": "a", "start": 0, "end": 10, "openings": [
            {"center": 4, "width": 2, "height": 2}]},
            {"id": "b", "start": 10, "end": 20, "openings": [
            {"center": 5, "width": 2, "height": 2}]}]
        path = model.translate(data)["facade-1"]["facades"][0]
        self.assertEqual(len(path["points"]), 3)
        self.assertEqual(set(path["segments"]), {"0", "1"})
        sections[0]["openings"].append({"center": 4.5, "width": 2, "height": 2})
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            model.translate(data)

    def test_two_sections_generate_distinct_recipe_positions(self):
        data = example()
        data["facades"][0]["floor_details"][0]["sections"] = [
            {"id": "a", "start": 0, "end": 8, "openings": [
                {"center": 3, "width": 2, "height": 2, "sill": .8}]},
            {"id": "b", "start": 8, "end": 20, "openings": [
                {"center": 4, "width": 1, "height": 2.5, "sill": .7},
                {"center": 9, "width": 1.5, "height": 2, "sill": .8}]},
        ]
        config = model.translate(data)["facade-1"]
        self.assertEqual(config["facades"][0]["points"], [[0, 0], [8, 0], [20, 0]])
        recipes = model.generate_recipes(data)["facade-1"]
        for component in ("wall_0", "glass_0"):
            with self.subTest(component=component):
                source = recipes[component]
                bindings = dict(line.split("=", 1) for line in source.splitlines()
                                if line.startswith(("_p0v0=", "_p0v1=", "_p0v2=",
                                                    "_p0opraw0=", "_p0opraw1=")))
                vertices = [ast.literal_eval(bindings[f"_p0v{i}"]) for i in range(3)]
                self.assertEqual(vertices, [(0, 0), (8, 0), (20, 0)])
                first = ast.literal_eval(bindings["_p0opraw0"])
                second = ast.literal_eval(bindings["_p0opraw1"])
                self.assertEqual([o[:4] for o in first], [(3, 2, 2, .8)])
                self.assertEqual([o[:4] for o in second], [(4, 1, 2.5, .7), (9, 1.5, 2, .8)])
                self.assertEqual([vertices[1][0] + o[0] for o in second], [12, 17])
        for component, start, end in (("glass_0", 0, 1), ("glass_1", 1, 2)):
            source = recipes[component]
            glass_line = next(line for line in source.splitlines() if line.startswith("glass="))
            self.assertIn(f"_p0v{start},_p0v{end})", glass_line)
            self.assertIn(f"in _p0glass{start}]", glass_line)
            glass_binding = next(line for line in source.splitlines()
                                 if line.startswith(f"_p0glass{start}="))
            self.assertEqual(ast.literal_eval(glass_binding.split("=", 1)[1]),
                             first if start == 0 else second)

    def test_shared_section_grids(self):
        data = example()
        data["floors"] = data["floors"][:2]
        facade = data["facades"][0]
        facade["floor_details"] = []
        for floor in data["floors"][:2]:
            fid = floor["id"]
            facade["floor_details"].append({"floor_id": fid, "sections": [
                {"id": fid+"-a", "start": 0, "end": 8, "openings": [
                    {"center": 3, "width": 1.5, "height": 2}]},
                {"id": fid+"-b", "start": 8, "end": 20, "openings": [
                    {"center": 4, "width": 1.5, "height": 2},
                    {"axis": 1, "width": 1.5, "height": 2}]}]})
        data["composition_grids"] = [
            {"id": "west", "facade_id": facade["id"], "start": 0, "end": 8,
             "layout": {"mode": "manual", "positions": [3]}},
            {"id": "east", "facade_id": facade["id"], "start": 8, "end": 20,
             "layout": {"mode": "manual", "positions": [4, 9]}}]
        original = copy.deepcopy(data)
        before = model.translate(data)
        recipes = model.generate_recipes(data)
        self.assertEqual(data, original)
        self.assertEqual(before, model.translate(data))
        for path in before[facade["id"]]["facades"][:2]:
            self.assertEqual(path["segments"]["0"]["axis_grid"], "west")
            self.assertEqual(path["segments"]["1"]["axis_grid"], "east")
            self.assertEqual([o["axis"] for o in path["segments"]["1"]["openings"]], [0, 1])
        for level in range(2):
            source = recipes[facade["id"]][f"glass_{level}"]
            self.assertEqual(recipe_centers(source, level, 0), [3])
            self.assertEqual([8+x for x in recipe_centers(source, level, 1)], [12, 17])
        data["composition_grids"][1]["layout"]["positions"] = [4, 10]
        after = model.translate(data)
        changed_recipes = model.generate_recipes(data)
        self.assertEqual(before["facade-2"], after["facade-2"])
        self.assertEqual(recipes["facade-2"], changed_recipes["facade-2"])
        self.assertEqual(before[facade["id"]]["facades"][0]["segments"]["0"],
                         after[facade["id"]]["facades"][0]["segments"]["0"])
        self.assertEqual(before[facade["id"]]["axis_grids"]["west"],
                         after[facade["id"]]["axis_grids"]["west"])
        self.assertEqual(after[facade["id"]]["axis_grids"]["east"]["positions"], [4, 10])
        for level in range(2):
            source = changed_recipes[facade["id"]][f"glass_{level}"]
            self.assertEqual([8+x for x in recipe_centers(source, level, 1)], [12, 18])

    def test_section_grid_modes_and_errors(self):
        def fixture():
            data = example()
            data["floors"] = data["floors"][:2]
            details = []
            for floor in data["floors"]:
                details.append({"floor_id": floor["id"], "sections": [
                    {"id": floor["id"]+"-a", "start": 0, "end": 8, "openings": [
                        {"center": 3, "width": 1.5, "height": 2, "kind": "door", "sill": .1}]},
                    {"id": floor["id"]+"-b", "start": 8, "end": 20, "openings": []}]})
            data["facades"][0]["floor_details"] = details
            data["composition_grids"] = [
                {"id": "a", "facade_id": "facade-1", "start": 0, "end": 8,
                 "layout": {"mode": "auto"}},
                {"id": "b", "facade_id": "facade-1", "start": 8, "end": 20,
                 "layout": {"mode": "count", "count": 2}}]
            return data
        data = fixture()
        original = copy.deepcopy(data)
        config = model.translate(data)["facade-1"]
        self.assertEqual(config["axis_grids"]["a"]["positions"], [3])
        self.assertEqual(config["axis_grids"]["b"]["bays"], 2)
        self.assertEqual(config["facades"][0]["segments"]["0"]["openings"][0]["kind"], "door")
        self.assertEqual(config["facades"][1]["segments"]["1"]["openings"], [])
        self.assertTrue(model.generate_recipes(data)["facade-1"])
        self.assertEqual(data, original)

        cases = []
        bad = fixture()
        bad["composition_grids"][0]["end"] = 2
        cases.append((bad, "grid a"))
        bad = fixture()
        bad["composition_grids"][0]["layout"] = {"mode": "manual", "positions": [3]}
        bad["facades"][0]["floor_details"][1]["sections"][0]["openings"][0]["width"] = 5
        cases.append((bad, "grid a, floor floor-2"))
        bad = fixture()
        bad["facades"][0]["floor_details"][1]["sections"][0]["end"] = 7
        bad["facades"][0]["floor_details"][1]["sections"][1]["start"] = 7
        cases.append((bad, "grid a, floor floor-2"))
        bad = fixture()
        bad["composition_grids"].append(copy.deepcopy(bad["composition_grids"][0]))
        cases.append((bad, "duplicate"))
        bad = fixture()
        bad["composition_grids"][0]["facade_id"] = "missing"
        cases.append((bad, "unknown facade"))
        bad = fixture()
        bad["composition_grids"][0]["layout"] = {"mode": "manual", "positions": [4]}
        cases.append((bad, "off-grid"))
        for bad, message in cases:
            with self.subTest(message=message):
                original = copy.deepcopy(bad)
                with self.assertRaisesRegex(ValueError, message):
                    model.translate(bad)
                self.assertEqual(bad, original)
        bad = fixture()
        bad["composition_grids"][0]["layout"] = {"mode": "manual", "positions": [3, 5.5]}
        bad["facades"][0]["floor_details"][1]["sections"][0]["openings"] = [
            {"axis": 0, "width": 2.2, "height": 2, "kind": "door", "sill": .1},
            {"axis": 1, "width": 2.2, "height": 2}]
        with self.assertRaisesRegex(ValueError, "grid a, floor floor-2.*pier"):
            model.translate(bad)
        bad = fixture()
        bad["composition_grids"][0]["layout"] = {"mode": "manual", "positions": [4], "snap_explicit": True}
        bad["facades"][0]["floor_details"][1]["sections"][0]["openings"][0]["center"] = 8.5
        with self.assertRaisesRegex(ValueError, "section boundary"):
            model.translate(bad)
        data = fixture()
        data["composition_grids"][0]["layout"] = {
            "mode": "manual", "positions": [4], "snap_explicit": True}
        config = model.translate(data)["facade-1"]
        self.assertEqual(config["axis_grids"]["a"]["positions"], [4])
        self.assertEqual(config["facades"][0]["segments"]["0"]["openings"][0]["axis"], 0)

    def test_invalid_references(self):
        data = example()
        data["facades"][0]["side_id"] = "missing"
        with self.assertRaisesRegex(ValueError, "Unknown side"):
            model.translate(data)
