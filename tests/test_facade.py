import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
PIPE=ROOT/"tmp/examples"
spec=importlib.util.spec_from_file_location("facade_bridge",ROOT/"sculta_building"/"facade.py")
bridge=importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)

class FacadeRecipeTests(unittest.TestCase):
    def test_examples_are_component_recipes(self):
        if not PIPE.is_dir():
            self.skipTest("Local examples are not present")
        for path in sorted(PIPE.glob("example-*.json")):
            if path.name=="example-perimeter.json":
                continue
            with self.subTest(path=path.name):
                parts=bridge.generate(json.loads(path.read_text()))
                self.assertTrue(parts)
                for name,source in parts.items():
                    self.assertIn("def wall_part(",source)
                    self.assertIn("def rust_quoin_zone(",source)
                    self.assertIn("\n"+name.rsplit("_",1)[0]+"=",source)

    def test_shared_axes_reject_different_counts(self):
        config={"facades":[
            {"points":[[0,0],[20,0]],"z":0,"height":5,"segments":{"0":{"bays":3}}},
            {"points":[[0,0],[20,0]],"z":5,"height":4,"segments":{"0":{"bays":4}}}
        ]}
        with self.assertRaisesRegex(ValueError,"share a bay count"):
            bridge.generate(config)

    def test_shared_grid_rejects_duplicate_opening_axes(self):
        config={"axis_grids":{"front":{"bays":3}},"facades":[{
            "points":[[0,0],[20,0]],"z":0,"height":5,"segments":{"0":{
                "axis_grid":"front","openings":[
                    {"axis":1,"width":1,"height":2,"sill":1},
                    {"axis":1,"width":1,"height":2,"sill":1}
                ]}}}]}
        with self.assertRaisesRegex(ValueError,"same axis"):
            bridge.generate(config)

    @unittest.skipUnless((PIPE/"example-setback.json").is_file(), "Local example is not present")
    def test_setback_creates_deck_and_reuses_upper_path(self):
        config=json.loads((PIPE/"example-setback.json").read_text())
        parts=bridge.generate(config)
        self.assertIn("terrace_0",parts)
        self.assertIn("terrace_1",parts)
        self.assertIn("offset_corner(",parts["terrace_0"])
        self.assertIn("offset_endpoint(",parts["terrace_0"])
        self.assertNotIn("terrace_2",parts)

    @unittest.skipUnless((PIPE/"example-setback.json").is_file(), "Local example is not present")
    def test_setback_rejects_duplicate_connection(self):
        config=json.loads((PIPE/"example-setback.json").read_text())
        config["connections"]=[{"lower":"ground","upper":"upper"}]
        with self.assertRaisesRegex(ValueError,"duplicate connection"):
            bridge.generate(config)

    @unittest.skipUnless((PIPE/"example-historic-levels.json").is_file(), "Local example is not present")
    def test_historic_layout_and_variable_levels_are_sculta_rules(self):
        config=json.loads((PIPE/"example-historic-levels.json").read_text())
        parts=bridge.generate(config)
        source=parts["trim_1"]
        self.assertIn("storey_z_list(",source)
        self.assertIn("historic_band(",source)
        self.assertIn("historic_open(",source)
        self.assertIn("_levels=[(0,4.6),(1,4.3),(2,3.8),(3,3.5)]",source)

    @unittest.skipUnless((PIPE/"example-historic-levels.json").is_file(), "Local example is not present")
    def test_variable_levels_reject_invalid_input(self):
        config=json.loads((PIPE/"example-historic-levels.json").read_text())
        config["storeys"]["heights"]=[4.5]
        with self.assertRaisesRegex(ValueError,"outside"):
            bridge.generate(config)
        config["storeys"]["heights"]=[0]
        with self.assertRaisesRegex(ValueError,"exceed"):
            bridge.generate(config)
        config["storeys"]["heights"]=[4.5]
        config["storeys"]["upper_height"]=3.5
        with self.assertRaisesRegex(ValueError,"Use heights"):
            bridge.generate(config)

    @unittest.skipUnless(os.environ.get("SCULTA_CLI"),"Set SCULTA_CLI to compile")
    def test_compile_examples(self):
        if not PIPE.is_dir():
            self.skipTest("Local examples are not present")
        with tempfile.TemporaryDirectory() as tmp:
            script=Path(tmp)/"part.sculta"
            output=Path(tmp)/"part.glb"
            for path in sorted(PIPE.glob("example-*.json")):
                if path.name=="example-perimeter.json":
                    continue
                for name,source in bridge.generate(json.loads(path.read_text())).items():
                    with self.subTest(path=path.name,part=name):
                        script.write_text(source)
                        subprocess.run([os.environ.get("NODE","node"),os.environ["SCULTA_CLI"],
                                        "eval","--strict","--scene","--out",str(output),str(script)],
                                       check=True,capture_output=True)

if __name__=="__main__":
    unittest.main()
