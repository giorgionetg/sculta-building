import importlib.util
from pathlib import Path
import unittest
import json
import sys

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("roof_facade", root / "sculta_building/facade.py")
facade = importlib.util.module_from_spec(spec)
spec.loader.exec_module(facade)
sys.path.insert(0, str(root / "sculta_building"))
import parametric_model


class RoofTerraceTest(unittest.TestCase):
    def test_shared_roof_follows_floor_changes_once(self):
        doc = (root / "docs/proposals/parametric-model.md").read_text()
        model = json.loads(doc.split("```json\n", 1)[1].split("```", 1)[0])
        model["roof_terrace"] = {"parapet_height": 1.2, "deck_inset": .4}
        for delta in (0, .4):
            model["floors"][1]["height"] = 3.8 + delta
            configs = parametric_model.translate(model)
            roofs = [c["facades"][-1]["roof_terrace"] for c in configs.values()]
            self.assertEqual(sum("footprint" in r for r in roofs), 1)
            tops = [c["facades"][-1]["z"] + c["facades"][-1]["height"] for c in configs.values()]
            for top in tops:
                self.assertAlmostEqual(top, 15.3 + delta)
            recipes = [facade.generate(c) for c in configs.values()]
            self.assertEqual(sum("terrace_0" in r for r in recipes), 1)

    def test_deck_parapet_and_cornice_have_separate_elevations(self):
        config = {"facades": [{"id": "top", "points": [[0, 0], [12, 0]],
            "z": 12, "height": 3.5, "level": 3, "classic_cornice": True,
            "roof_terrace": {"parapet_height": 1.1, "thickness": .35,
                "deck_thickness": .24, "footprint": [[0, 0], [12, 0], [12, 8], [0, 8]]},
            "segments": {"0": {"composition": {"bays": 3}}}}]}
        parts = facade.generate(config)
        self.assertIn("roof_terrace_deck([", "\n".join(parts.values()))
        wall = "\n".join(v for k, v in parts.items() if k.startswith("wall"))
        trim = "\n".join(v for k, v in parts.items() if k.startswith("trim"))
        self.assertIn(",0.35,", wall)
        self.assertIn("+1.1)", trim)

    def test_roof_requires_cornice(self):
        with self.assertRaises(ValueError):
            facade.generate({"facades": [{"points": [[0, 0], [8, 0]], "z": 0,
                "height": 4, "roof_terrace": {"parapet_height": 1.1}}]})

    def test_inset_rejects_exterior_or_collapsed_deck(self):
        for inset, footprint in ((0, [[0,0],[12,0],[12,8],[0,8]]),
                                 (.4, [[0,0],[.5,0],[.5,.5],[0,.5]])):
            with self.subTest(inset=inset), self.assertRaises(ValueError):
                facade.generate({"facades": [{"points": [[0,0],[12,0]], "z": 0,
                    "height": 4, "classic_cornice": True, "roof_terrace": {
                        "thickness": .45, "deck_inset": inset, "footprint": footprint}}]})
