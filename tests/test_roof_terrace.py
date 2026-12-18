import importlib.util
from pathlib import Path
import unittest

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("roof_facade", root / "sculta_building/facade.py")
facade = importlib.util.module_from_spec(spec)
spec.loader.exec_module(facade)


class RoofTerraceTest(unittest.TestCase):
    def test_deck_parapet_and_cornice_have_separate_elevations(self):
        config = {"facades": [{"id": "top", "points": [[0, 0], [12, 0]],
            "z": 12, "height": 3.5, "level": 3, "classic_cornice": True,
            "roof_terrace": {"parapet_height": 1.1, "thickness": .35,
                "deck_thickness": .24, "footprint": [[0, 0], [12, 0], [12, 8], [0, 8]]},
            "segments": {"0": {"composition": {"bays": 3}}}}]}
        parts = facade.generate(config)
        self.assertIn("slab([(0,0),(12,0),(12,8),(0,8)]", "\n".join(parts.values()))
        wall = "\n".join(v for k, v in parts.items() if k.startswith("wall"))
        trim = "\n".join(v for k, v in parts.items() if k.startswith("trim"))
        self.assertIn(",0.35,", wall)
        self.assertIn("+1.1)", trim)

    def test_roof_requires_cornice(self):
        with self.assertRaises(ValueError):
            facade.generate({"facades": [{"points": [[0, 0], [8, 0]], "z": 0,
                "height": 4, "roof_terrace": {"parapet_height": 1.1}}]})
