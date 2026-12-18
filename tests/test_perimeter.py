import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("perimeter", ROOT / "pipe/generate-perimeter.py")
perimeter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(perimeter)


class PerimeterTest(unittest.TestCase):
    @unittest.skipUnless((ROOT / "tmp/examples/example-perimeter.json").is_file(), "Local example is not present")
    def test_example_generates_corners(self):
        config = json.loads((ROOT / "tmp/examples/example-perimeter.json").read_text())
        recipe = (ROOT / "pipe/building-block.sculta").read_text()
        vertices, models = perimeter.generate(config, recipe)
        self.assertEqual(len(vertices), sum(model["corner"] for model in models))
        self.assertTrue(all(model["code"] for model in models))

    def test_bundled_sources_match(self):
        for source, bundled in (("building-block.sculta", "building-block.sculta"),
                                ("generate-perimeter.py", "perimeter.py")):
            self.assertEqual((ROOT / "pipe" / source).read_bytes(),
                             (ROOT / "sculta_building" / bundled).read_bytes())


if __name__ == "__main__":
    unittest.main()
