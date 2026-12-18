import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sculta_building"))
import facade
import parametric_model as model


def sample():
    return json.loads((ROOT / "docs/reviews/008/candidato.json").read_text())


def finish(**kw):
    return dict(z=0, height=2, profile="smooth", color=[.86,.79,.67],
                projection=.036, **kw)


def crown():
    return {"kind":"crown", "profiles":[
        {"offset":-.52,"height":.15,"projection":.19},
        {"offset":-.31,"height":.14,"projection":.53},
        {"offset":-.15,"height":.15,"projection":.68}],
        "dentils":False,"brackets":False}


class SharedFinishesTest(unittest.TestCase):
    def assert_invalid(self, data, pattern):
        original = copy.deepcopy(data)
        with patch.object(facade, "generate", wraps=facade.generate) as generate:
            with self.assertRaisesRegex(ValueError, pattern):
                model.generate_recipes(data)
            generate.assert_not_called()
        self.assertEqual(data, original)

    def test_smooth_and_crown_are_opt_in(self):
        data = sample()
        old = model.generate_recipes(data)
        data["facades"][0]["floor_details"][0].pop("plinth")
        data["facades"][0]["floor_details"][0]["sections"][0]["finishes"] = [finish()]
        floor = data["facades"][0]["floor_details"][2]
        floor.pop("classic_cornice", None)
        floor["boundary_cornice"] = crown()
        parts = model.generate_recipes(data)
        source = "\n".join(code.split("# Input supplied by the Blender bridge")[-1] for code in parts["facade-1"].values())
        self.assertIn("finish_smooth(", source)
        self.assertIn("boundary_profile(", source)
        self.assertEqual(old["facade-2"], parts["facade-2"])

    def test_profiles_and_independent_color(self):
        for profile in ("smooth","courses","staggered","bossed"):
            with self.subTest(profile=profile):
                data = sample()
                d = data["facades"][0]["floor_details"][1]
                d["finishes"] = [{"z":0,"height":4,"profile":profile,
                                  "color":[.86,.79,.67],"projection":.09,
                                  "course_height":.42,"block_widths":[1.21,.7],"joint":.025}]
                code = "\n".join(code.split("# Input supplied by the Blender bridge")[-1] for code in model.generate_recipes(data)["facade-1"].values())
                self.assertIn("finish_"+profile+"(", code)
                self.assertIn("(0.86,0.79,0.67)", code)

    def test_invalid_last_facade_preflight(self):
        bad = [
            ([{"z":0,"height":99,"profile":"smooth"}], "height"),
            ([{"z":-1,"height":1,"profile":"smooth"}], "z"),
            ([{"z":0,"height":1,"profile":"smooth","color":[1,0,float("nan")]}], "color"),
            ([{"z":0,"height":1,"profile":"smooth","color":[1,0,2]}], "color"),
            ([{"z":0,"height":1,"profile":"smooth","projection":0}], "projection"),
            ([{"z":0,"height":2,"profile":"smooth"},{"z":1,"height":2,"profile":"courses"}], "overlap"),
        ]
        for zones, pattern in bad:
            with self.subTest(pattern=pattern):
                data = sample()
                data["facades"][-1]["floor_details"][-1]["sections"][0]["finishes"] = zones
                self.assert_invalid(data, "facade-4.*floor-4.*section-4-4.*"+pattern)

    def test_boundary_validation_and_single_owner(self):
        data = sample()
        floor = data["facades"][-1]["floor_details"][1]
        floor.pop("transition",None)
        floor["boundary_cornice"] = crown()
        floor["boundary_cornice"]["profiles"][0]["height"] = -1
        self.assert_invalid(data,"facade-4.*floor-2.*cornice")
        data = sample()
        ds = data["facades"][0]["floor_details"]
        ds[1].pop("transition",None)
        ds[1]["boundary_cornice"] = crown()
        ds[2]["transition"] = {"kind":"single","at":"base"}
        self.assert_invalid(data,"facade-1.*floor-2.*cornice")

    def test_vertical_openings_and_wall_colors(self):
        data = sample()
        f = data["facades"][0]
        f["wall_color"] = [.4,.5,.6]
        f["trim_color"] = [.7,.8,.9]
        s = f["floor_details"][0]["sections"][0]
        s["openings"] += [{"center":c,"width":1.13,"height":.99,"sill":.3135} for c in (2.25,11.25)]
        code = "\n".join(model.generate_recipes(data)["facade-1"].values())
        self.assertIn("_wc=(0.4,0.5,0.6)", code)
        self.assertIn("_tc=(0.7,0.8,0.9)", code)
        s["openings"][-1]["sill"] = 2.8
        self.assert_invalid(data,"Overlapping openings")

    def test_rounded_corner_requires_matching_finishes(self):
        zone = {"z":0,"height":3,"profile":"smooth","projection":.04}
        config = {"facades":[{"id":"front","z":0,"height":4,"level":0,
            "points":[[0,0],[8,0],[10,5]],"rounded_corners":{"1":1},
            "segments":{"0":{"openings":[],"finishes":[zone]},
                        "1":{"openings":[],"finishes":[zone]}}}]}
        facade.validate_resolved_facade(config)
        config["facades"][0]["segments"]["1"]["finishes"] = []
        with self.assertRaisesRegex(ValueError, "rounded_corners.*finishes"):
            facade.validate_resolved_facade(config)

    def test_finish_to_top_follows_shared_height(self):
        data = sample()
        floor = data["facades"][0]["floor_details"][1]
        floor["sections"][0]["finishes"] = [
            {"z":0,"profile":"courses","projection":.05}]
        data["floors"][1]["height"] += .4
        code = "\n".join(c.split("# Input supplied by the Blender bridge")[-1]
                         for c in model.generate_recipes(data)["facade-1"].values())
        self.assertIn("finish_courses(0,_p1l0,(6.55+0),(5.05-0)",code)

    @unittest.skipUnless(os.environ.get("SCULTA_CLI"), "Set SCULTA_CLI to compile")
    def test_compile_profiles_and_rounded_joins(self):
        with tempfile.TemporaryDirectory() as tmp:
            for profile in ("smooth","courses","staggered","bossed"):
                zone={"z":0,"height":3,"profile":profile,"projection":.09,
                      "course_height":.42,"joint":.025,"block_widths":[1.2,.7]}
                config={"facades":[{"id":"front","z":0,"height":4,"level":0,
                    "points":[[0,0],[8,0],[10,5]],"rounded_corners":{"1":1},
                    "segments":{"0":{"openings":[],"finishes":[zone]},
                                "1":{"openings":[],"finishes":[zone]}},
                    "boundary_cornice":{"kind":"crown","profiles":[
                        {"offset":-.9,"height":.9,"projection":.3}],
                        "dentils":True,"brackets":True}}]}
                parts=facade.generate(config)
                for name,code in parts.items():
                    if not name.startswith(("trim","relief")):
                        continue
                    src=Path(tmp)/f"{profile}-{name}.sculta"
                    dst=src.with_suffix(".glb")
                    src.write_text(code)
                    result=subprocess.run([os.environ.get("NODE","node"),os.environ["SCULTA_CLI"],
                        "eval","--strict","--scene","--out",str(dst),str(src)],
                        capture_output=True,text=True)
                    self.assertEqual(result.returncode,0,result.stderr)
                    self.assertTrue(dst.is_file())


if __name__ == "__main__":
    unittest.main()
