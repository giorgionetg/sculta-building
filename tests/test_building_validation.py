import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sculta_building"))
import parametric_model as model
import facade
from test_parametric_model import example


class BuildingValidationTest(unittest.TestCase):
    def assert_invalid(self, data, message):
        original = copy.deepcopy(data)
        with patch.object(facade, "generate", wraps=facade.generate) as generate:
            with self.assertRaisesRegex(ValueError, message):
                model.generate_recipes(data)
            generate.assert_not_called()
        self.assertEqual(data, original)

    def test_last_facade_preflight(self):
        data = example()
        data["facades"][-1]["style"] = "missing"
        self.assert_invalid(data, "facade-4.*style")

    def test_identity_and_floors(self):
        mutations = [
            (lambda d: d.update(schema_version=True), "version"),
            (lambda d: d.update(id=""), "ID"),
            (lambda d: d["floors"][1].update(id="floor-1"), "duplicate floor"),
            (lambda d: d["floors"][1].update(height=float("inf")), "floor-1|floor-2"),
            (lambda d: d["floors"][1].update(height=0), "floor-2.*height"),
            (lambda d: d["facades"][-1].update(floor_details=[{"floor_id": "missing"}]), "facade-4.*floor_id"),
            (lambda d: d["facades"][-1].update(floor_details=[{"floor_id": "floor-1", "height": 9}]), "facade-4.*floor-1"),
            (lambda d: d["perimeter"]["vertices"].update({"vertex-1": [float("inf"), 0]}), "vertex-1.*coordinate"),
        ]
        for change, message in mutations:
            with self.subTest(message=message):
                data = example()
                change(data)
                self.assert_invalid(data, message)

    def test_perimeter(self):
        cases = [
            ({"vertex-3": [20, 0]}, "side-2.*length"),
            ({"vertex-3": [0, 0]}, "repeated"),
            ({"vertex-2": [20, 20], "vertex-3": [0, 20], "vertex-4": [20, 0]}, "intersection"),
            ({"vertex-3": [5, 5]}, "convex"),
        ]
        for coords, message in cases:
            with self.subTest(coords=coords):
                data = example()
                data["perimeter"]["vertices"].update(coords)
                self.assert_invalid(data, message)
        data = example()
        for xy in data["perimeter"]["vertices"].values():
            xy[0] = -xy[0]
        self.assert_invalid(data, "counterclockwise")
        data = example()
        data["perimeter"]["sides"][0]["to"] = "missing"
        self.assert_invalid(data, "side-1.*closed")

    def test_coverage_and_corners(self):
        cases = [
            (lambda d: d["facades"].pop(), "coverage"),
            (lambda d: d["facades"][-1].update(side_id="side-1"), "duplicate side"),
            (lambda d: d["corners"].pop(), "missing joins"),
            (lambda d: d["corners"].append(copy.deepcopy(d["corners"][0])), "duplicate join"),
            (lambda d: d["corners"][0].update(outgoing_facade_id="facade-3"), "corner 0.*directed vertex"),
        ]
        for change, message in cases:
            with self.subTest(message=message):
                data = example()
                change(data)
                self.assert_invalid(data, message)

    def test_last_upper_section_and_grid(self):
        data = example()
        data["facades"][-1]["floor_details"] = [{"floor_id": "floor-4", "sections": [
            {"id": "bad", "start": 0, "end": 1, "openings": []}]}]
        self.assert_invalid(data, "facade-4.*floor-4.*section end")
        data = example()
        length = __import__("math").dist(*[data["perimeter"]["vertices"][v] for v in ("vertex-4", "vertex-1")])
        data["facades"][-1]["floor_details"] = [
            {"floor_id": f["id"], "sections": [{"id": f["id"]+"-s", "start": 0,
             "end": length, "openings": [{"center": 4, "width": 2, "height": 2}]}]}
            for f in data["floors"]]
        data["composition_grids"] = [{"id": "g", "facade_id": "facade-4", "start": 0,
            "end": length, "layout": {"mode": "manual", "positions": [4], "snap_explicit": True}}]
        data["facades"][-1]["floor_details"][-1]["sections"][0]["openings"].append(
            {"center": 7, "width": 2, "height": 2})
        self.assert_invalid(data, "facade-4.*grid g, floor floor-4.*Duplicate")

    def test_terrace_preflight(self):
        data = example()
        data["roof_terrace"] = {"thickness": .45, "deck_inset": .5}
        self.assert_invalid(data, "facade-1.*inset")
        data = example()
        data["perimeter"]["vertices"] = {
            "vertex-1": [0, 0], "vertex-2": [.5, 0],
            "vertex-3": [.5, .5], "vertex-4": [0, .5]}
        for facade_data in data["facades"]:
            facade_data.pop("floor_details", None)
        data["roof_terrace"] = {"thickness": .4, "deck_inset": .35}
        self.assert_invalid(data, "facade-1.*collapses")

    def test_positive_buildings_and_partial(self):
        import math
        for hexagon in (False, True):
            for terrace in (False, True):
                for grids in (False, True):
                    with self.subTest(hexagon=hexagon, terrace=terrace, grids=grids):
                        data = example()
                        data["base_z"] = 2
                        data["floors"][1]["height"] = 4.2
                        if hexagon:
                            n = 6
                            vertices = {f"v{i}": [12*math.cos(i*math.tau/n), 12*math.sin(i*math.tau/n)]
                                        for i in range(n)}
                            data["perimeter"] = {"vertices": vertices, "sides": [
                                {"id": f"s{i}", "from": f"v{i}", "to": f"v{(i+1)%n}"} for i in range(n)]}
                            data["facades"] = [{"id": f"f{i}", "side_id": f"s{i}"} for i in range(n)]
                            data["corners"] = [{"incoming_facade_id": f"f{i}", "outgoing_facade_id": f"f{(i+1)%n}"}
                                               for i in range(n)]
                        if terrace:
                            data["roof_terrace"] = {"parapet_height": 1.1, "deck_inset": .3}
                        if grids:
                            first = data["facades"][0]
                            if hexagon:
                                a, b = list(data["perimeter"]["vertices"].values())[:2]
                                length = math.dist(a, b)
                            else:
                                length = 20
                            first["floor_details"] = [{"floor_id": f["id"], "sections": [
                                {"id": f["id"]+"-s", "start": 0, "end": length,
                                 "openings": [{"axis": 0, "width": 1.5, "height": 2}]}]} for f in data["floors"]]
                            data["composition_grids"] = [{"id": "g", "facade_id": first["id"], "start": 0,
                                "end": length, "layout": {"mode": "manual", "positions": [3]}}]
                        original = copy.deepcopy(data)
                        configs = model.translate(data)
                        with patch.object(facade, "generate", wraps=facade.generate) as generate:
                            recipes = model.generate_recipes(data)
                            self.assertEqual(generate.call_count, len(data["facades"]))
                            self.assertEqual([c.args[0] for c in generate.call_args_list], list(configs.values()))
                        self.assertEqual(recipes, model.generate_recipes(data))
                        self.assertEqual(configs, model.translate(data))
                        self.assertEqual(data, original)
        partial = {"schema_version": 1, "id": "front", "floors": [{"id": "f", "height": 4}],
                   "facades": [{"id": "a", "points": [[0, 0], [10, 0]]}]}
        self.assert_invalid(partial, "perimeter")
        self.assertTrue(model.generate_recipes(partial, complete=False)["a"])

    def test_plinth_on_last_facade_upper_floor(self):
        data = example()
        data["facades"][-1]["floor_details"] = [
            {"floor_id": "floor-2", "plinth": {"height": 1.0}}]
        self.assert_invalid(data, "facade-4.*floor-2.*Plinth")

    def test_resolved_path_and_section_options(self):
        import math
        def last_floor(**options):
            data = example()
            data["facades"][-1]["floor_details"] = [{"floor_id": "floor-4", **options}]
            return data
        length = math.dist([2, 21], [0, 0])
        def section(**options):
            return [{"id": "s", "start": 0, "end": length, **options}]
        cases = [
            (last_floor(plinth={"height": 1}), "facade-4.*floor-4.*Plinth"),
            (last_floor(cornice_profile="invalid"), "facade-4.*cornice"),
            (last_floor(transition={"kind": "invalid"}), "facade-4.*transition"),
            (last_floor(basement={"height": 1, "opening_profile": "invalid"}), "facade-4.*basement"),
            (last_floor(rounded_corners={"1": 2}), "facade-4.*rounded_corners"),
            (last_floor(sections=section(composition={"shape": "invalid"})), "facade-4.*shape"),
            (last_floor(sections=section(openings=[{"center": 4, "width": 1, "height": 2,
                                                    "shutter_angles": [0, 200]}])), "facade-4.*shutter_angles"),
            (last_floor(sections=section(details=[{"kind": "frieze", "start": 1}])), "facade-4.*frieze"),
            (last_floor(sections=section(vertical_bands=[{"start": 1}])), "facade-4.*vertical band"),
            (last_floor(sections=section(rustication=[{"block_widths": [0]}])), "facade-4.*block_widths"),
        ]
        for data, message in cases:
            with self.subTest(message=message):
                self.assert_invalid(data, message)

    def test_inconsistent_automatic_bays(self):
        import math
        data = example()
        length = math.dist([2, 21], [0, 0])
        data["facades"][-1]["floor_details"] = [
            {"floor_id": floor, "sections": [{"id": floor+"-s", "start": 0, "end": length,
                                                "composition": {"bays": count}}]}
            for floor, count in (("floor-1", 3), ("floor-4", 4))]
        self.assert_invalid(data, "facade-4.*automatic storeys")

    def test_ground_plinth_dimensions(self):
        for plinth, basement, message in (
            ({"height": 5}, None, "Plinth must be lower"),
            ({"height": 2}, {"height": 1}, "Plinth height must fit"),
            ({"joint": 0}, None, "Plinth joint"),
            ({"height": float("inf")}, None, "finite"),
        ):
            with self.subTest(plinth=plinth):
                data = example()
                detail = {"floor_id": "floor-1", "plinth": plinth}
                if basement:
                    detail["basement"] = basement
                data["facades"][-1]["floor_details"] = [detail]
                self.assert_invalid(data, "facade-4.*" + message)

    def test_basement_grid_mismatch_and_valid_plinth(self):
        import math
        data = example()
        length = math.dist([2, 21], [0, 0])
        data["facades"][-1]["floor_details"] = [
            {"floor_id": f["id"], "sections": [{"id": f["id"]+"-s", "start": 0,
                "end": length, "openings": [{"axis": 0, "width": 1.5, "height": 2}]}]}
            for f in data["floors"]]
        data["composition_grids"] = [{"id": "g", "facade_id": "facade-4", "start": 0,
            "end": length, "layout": {"mode": "manual", "positions": [3]}}]
        ground = data["facades"][-1]["floor_details"][0]
        ground.update(plinth={"height": 1}, basement={"height": 1.5, "bays": 2})
        self.assert_invalid(data, "facade-4.*floor-1.*basement bay count")
        ground["basement"]["bays"] = 1
        self.assertTrue(model.generate_recipes(data)["facade-4"])
