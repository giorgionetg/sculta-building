import ast
import copy
import json
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sculta_building"))
import parametric_model as model


def example():
    doc = (ROOT / "docs/proposals/parametric-model.md").read_text()
    return json.loads(doc.split("```json\n", 1)[1].split("```", 1)[0])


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

    def test_invalid_references(self):
        data = example()
        data["facades"][0]["side_id"] = "missing"
        with self.assertRaisesRegex(ValueError, "Unknown side"):
            model.translate(data)
