import copy
import json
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

    def test_invalid_references(self):
        data = example()
        data["facades"][0]["side_id"] = "missing"
        with self.assertRaisesRegex(ValueError, "Unknown side"):
            model.translate(data)
