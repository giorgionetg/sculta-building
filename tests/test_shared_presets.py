import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sculta_building"))
import shared_presets as presets
import parametric_model


class SharedPresetsTest(unittest.TestCase):
    def test_comparison_matches_009(self):
        for variant, name in (("smooth", "pietra-liscia"), ("bossed", "bugnato")):
            model = presets.comparison(variant)
            self.assertEqual(model, json.loads((ROOT / "docs/reviews/009" / (name+".json")).read_text()))
            parametric_model.translate(model)

    def test_scopes_preserve_unrelated_values(self):
        original = presets.comparison("smooth")
        for scope, count in (("SECTION", 1), ("FLOOR", 1), ("FACADE", 4)):
            with self.subTest(scope=scope):
                before = copy.deepcopy(original)
                edited = presets.apply_edit(original, (0, 0, 0, scope), presets.finish_preset("bossed"))
                self.assertEqual(original, before)
                self.assertEqual(edited["facades"][1:], before["facades"][1:])
                for i, detail in enumerate(edited["facades"][0]["floor_details"]):
                    old = before["facades"][0]["floor_details"][i]
                    if i >= count:
                        self.assertEqual(detail, old)
                    else:
                        for section, previous in zip(detail["sections"], old["sections"]):
                            self.assertEqual({k:v for k,v in section.items() if k != "finishes"},
                                             {k:v for k,v in previous.items() if k != "finishes"})
                parametric_model.translate(edited)

    def test_cornice_and_invalid_draft(self):
        model = presets.comparison("smooth")
        with self.assertRaises(ValueError):
            presets.apply_edit(model, (0,0,0,"SECTION"), cornice=presets.cornice_preset("band"), change_cornice=True)
        changed = presets.apply_edit(model, (0,1,0,"FLOOR"), cornice=presets.cornice_preset("crown"), change_cornice=True)
        parametric_model.translate(changed)
        bad = presets.finish_preset("smooth")
        bad[0]["height"] = -1
        draft = presets.apply_edit(model, (0,0,0,"SECTION"), bad)
        with self.assertRaises(ValueError):
            parametric_model.translate(draft)
        self.assertNotEqual(draft, model)

    def test_no_aliases_or_missing_targets(self):
        model = presets.comparison("smooth")
        zones = presets.finish_preset("bossed")
        edited = presets.apply_edit(model, (0,0,0,"FACADE"), zones)
        edited["facades"][0]["floor_details"][0]["sections"][0]["finishes"][0]["color"][0] = 0
        self.assertEqual(zones[0]["color"][0], .86)
        with self.assertRaises(ValueError):
            presets.apply_edit(model, (999,0,0,"SECTION"), zones)

    def test_existing_transition_is_never_silently_removed(self):
        model = presets.comparison("smooth")
        model["facades"][0]["floor_details"][0]["transition"] = {"kind": "single", "at": "base"}
        original = copy.deepcopy(model)
        with self.assertRaisesRegex(ValueError, "existing transition"):
            presets.apply_edit(model, (0,0,0,"FLOOR"),
                               cornice=presets.cornice_preset("band"), change_cornice=True)
        self.assertEqual(model, original)
