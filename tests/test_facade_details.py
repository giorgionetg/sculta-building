import importlib.util
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("facade_details",ROOT/"sculta_building"/"facade.py")
bridge=importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)

@unittest.skipUnless((ROOT/"tmp/examples/example-rounded-corner.json").is_file(), "Local examples are not present")
class DetailTests(unittest.TestCase):
    def test_examples_emit_modular_geometry(self):
        for path in sorted((ROOT/"tmp/examples").glob("example-detail-*.json")):
            with self.subTest(path=path.name):
                parts=bridge.generate(json.loads(path.read_text()))
                self.assertTrue(any("place(order_pilaster(" in s for s in parts.values()))

    def test_bossed_and_balcony_supports(self):
        for filename,needle in (("example-detail-bugnato.json","place(bossed_zone("),
                                ("example-detail-balconi.json","place(balcony_supports(")):
            parts=bridge.generate(json.loads((ROOT/"tmp/examples"/filename).read_text()))
            self.assertTrue(any(needle in s for s in parts.values()))

    def test_rounded_corner(self):
        cfg=json.loads((ROOT/"tmp/examples"/"example-rounded-corner.json").read_text())
        parts=bridge.generate(cfg)
        self.assertTrue(any("corner_strip(" in s.split("# Input supplied by the Blender bridge")[-1] for s in parts.values()))
        cfg["facades"][0]["rounded_corners"]={"1":0.1}
        with self.assertRaisesRegex(ValueError,"radius"):
            bridge.generate(cfg)

if __name__=="__main__":
    unittest.main()
