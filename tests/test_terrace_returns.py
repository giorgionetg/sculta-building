import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / "sculta_building/facade.py"
spec = importlib.util.spec_from_file_location("facade_returns", path)
facade = importlib.util.module_from_spec(spec)
spec.loader.exec_module(facade)


class TerraceReturnsTest(unittest.TestCase):
    def test_interior_terrace_has_returns_even_on_connected_front(self):
        config = {"facades": [{"id": "front", "points": [[0, 0], [20, 0]],
            "z": 4, "height": 4, "level": 1,
            "neighbors": {"start": {"angle": 90, "length": 10, "height": 12},
                          "end": {"angle": 90, "length": 10, "height": 12}},
            "segments": {"0": {"bays": 4}},
            "terraces": [{"segment": 0, "start": 2, "end": 18, "depth": 1.5}]}]}
        parts = facade.generate(config)
        rail = "".join(v for k, v in parts.items() if k.startswith("rail"))
        self.assertRegex(rail, r"terrace_join_guard\(2,18,1\.5,.*?,1,1\)")
