import importlib.util
import math
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / "sculta_building/connected_perimeter.py"
spec = importlib.util.spec_from_file_location("connected_perimeter", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ConnectedPerimeterTest(unittest.TestCase):
    def test_irregular_quad_has_matching_corners_and_levels(self):
        points = [(0, 0), (24, 0), (20, 15), (-4, 11)]
        template = {"style": "roman-umbertine", "facades": [
            {"points": [[0, 0], [24, 0]], "z": 1.2 + i*4, "height": 4,
             "level": i, "segments": {"0": {"bays": 4}}} for i in range(4)]}
        configs = module.connected_configs(points, template)
        for i, config in enumerate(configs):
            for floor in config["facades"]:
                self.assertEqual(floor["points"], [list(points[i]), list(points[(i+1)%4])])
                self.assertAlmostEqual(floor["neighbors"]["end"]["angle"],
                                       configs[(i+1)%4]["facades"][0]["neighbors"]["start"]["angle"])
                self.assertEqual(floor["neighbors"]["start"]["height"], 17.2)
        self.assertAlmostEqual(sum(c["facades"][0]["neighbors"]["start"]["angle"]
                                   for c in configs), 360)
        self.assertNotAlmostEqual(configs[0]["facades"][0]["neighbors"]["start"]["angle"], 90)

    def test_rejects_reversed_outline(self):
        with self.assertRaises(ValueError):
            module.connected_configs([(0, 0), (0, 2), (2, 0)], {"facades": []})
