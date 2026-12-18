import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / "sculta_building/facade.py"
spec = importlib.util.spec_from_file_location("facade_clearance", path)
facade = importlib.util.module_from_spec(spec)
spec.loader.exec_module(facade)


class ClearanceTest(unittest.TestCase):
    def test_classic_cornice_reserves_headroom_for_legacy_layout(self):
        config = {"style": "roman-umbertine", "facades": [
            {"id": "top", "points": [[0, 0], [18, 0]], "z": 12,
             "height": 3.4, "level": 3, "classic_cornice": True,
             "segments": {"0": {"composition": {"bays": 4}}}}]}
        source = "\n".join(facade.generate(config).values())
        self.assertRegex(source, r"profile_open\([^\n]*,1\.9,j\)")

    def test_pediment_reserves_more_space_than_plain_window(self):
        config = {"style": "roman-umbertine", "facades": [
            {"id": "front", "points": [[0, 0], [18, 0]], "z": 0,
             "height": 4, "level": 1, "segments": {
                 "0": {"composition": {"bays": 4, "decoration": "triangular_pediment",
                                       "pediment_rise": 0.5}}}}]}
        parts = facade.generate(config)
        source = "\n".join(parts.values())
        self.assertRegex(source, r"profile_open\([^\n]*,1\.2,j\)")

    def test_plain_layout_keeps_minimum_clearance(self):
        config = {"facades": [
            {"id": "front", "points": [[0, 0], [18, 0]], "z": 0,
             "height": 4, "level": 1, "segments": {
                 "0": {"composition": {"bays": 4}}}}]}
        self.assertIn(",0.75,j)", "\n".join(facade.generate(config).values()))
