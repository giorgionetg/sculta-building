import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sculta_building"))
import composition_grid as grid
import facade
from facade_presets import three_floor_facade


class CompositionGridTest(unittest.TestCase):
    def test_short_front_and_limits(self):
        self.assertEqual(grid.plan_axes(4), [2])
        with self.assertRaisesRegex(ValueError, "too short"):
            grid.plan_axes(2)
        with self.assertRaisesRegex(ValueError, "count"):
            grid.plan_axes(4, {"mode": "count", "count": 7})
        packed = grid.plan_axes(4.5, {"mode": "count", "count": 2})
        self.assertAlmostEqual(packed[1]-packed[0], 1.8)

    def test_ground_anchors_all_floors_and_basement(self):
        config = three_floor_facade()
        config["facades"][0]["basement"] = {"height": 1.4, "grilles": True}
        config["composition_grid"] = {"mode": "auto"}
        original = copy.deepcopy(config)
        resolved = grid.resolve_grid(config)
        self.assertEqual(config, original)
        self.assertEqual(resolved["axis_grids"]["composition"]["positions"], [2.5, 6, 10, 14, 17.5])
        for path in resolved["facades"]:
            self.assertEqual(path["segments"]["0"]["axis_grid"], "composition")
        self.assertEqual(resolved["facades"][0]["basement"]["bays"], 5)
        self.assertEqual(resolved["facades"][0]["segments"]["0"]["openings"][2]["axis"], 2)
        self.assertTrue(facade.generate(resolved))

    def test_manual_positions_and_explicit_conflicts(self):
        self.assertEqual(grid.plan_axes(12, {"mode": "manual", "positions": [2, 5, 9]}), [2, 5, 9])
        with self.assertRaises(ValueError):
            grid.plan_axes(12, {"mode": "manual", "positions": [2, 2.5]})
        config = three_floor_facade()
        config["composition_grid"] = {"mode": "count", "count": 2}
        with self.assertRaisesRegex(ValueError, "off-grid|duplicate"):
            grid.resolve_grid(config)

    @unittest.skipUnless(os.environ.get("SCULTA_CLI"), "Set SCULTA_CLI to compile")
    def test_compile_shared_axes(self):
        config = three_floor_facade()
        config["composition_grid"] = {"mode": "auto"}
        config["facades"][0]["basement"] = {"height": 1.4, "grilles": True}
        with tempfile.TemporaryDirectory() as temp:
            parts = facade.generate(config)
            directory = Path(temp)
            (directory / "jobs.json").write_text(json.dumps(
                [{"id": name, "code": code} for name, code in parts.items()]))
            run = subprocess.run(["node", str(ROOT / "sculta_building/compile_jobs.mjs"), temp,
                                  "node", os.environ["SCULTA_CLI"]], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(len(list(directory.glob("*.glb"))), len(parts))
