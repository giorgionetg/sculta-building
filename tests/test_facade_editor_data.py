import copy
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "facade_editor_data", ROOT / "sculta_building/facade_editor_data.py")
data = importlib.util.module_from_spec(spec)
spec.loader.exec_module(data)


def fixture():
    points = [[0, 0], [20, 0]]
    floors = [{"id": f"floor-{i}", "level": i, "z": z, "height": h,
               "points": points, "segments": {"0": {"bays": 4}}}
              for i, (z, h) in enumerate(((0, 4.5), (4.5, 4), (8.5, 3.5)))]
    return {"style": "roman-umbertine", "wall_thickness": .45, "facades": floors}


class FacadeEditorAcceptance(unittest.TestCase):
    def test_three_to_four_floors_and_ground_door(self):
        source = fixture()
        original = copy.deepcopy(source)
        header, floors = data.split_floors(source)
        floors.append({**copy.deepcopy(floors[-1]), "id": "floor-4"})
        floors[0] = data.update_door(floors[0], (True, 10, 2.2, 3.4, "round_arch"))
        result = data.join_floors(header, floors)
        self.assertEqual(len(result["facades"]), 4)
        self.assertEqual([p["z"] for p in result["facades"]], [0, 4.5, 8.5, 12])
        doors = [o for o in result["facades"][0]["segments"]["0"]["openings"]
                 if o.get("kind") == "door"]
        self.assertEqual(doors[0]["width"], 2.2)
        self.assertEqual(source, original)

    def test_unchanged_automatic_layout_is_preserved(self):
        path = fixture()["facades"][0]
        self.assertEqual(data.update_door(path, (False, 10, 2, 3, "round_arch")), path)

    def test_invalid_door_rejected(self):
        with self.assertRaises(ValueError):
            data.update_door(fixture()["facades"][0], (True, 1, 4, 3, "round_arch"))

    def test_floor_height_repositions_upper_floors(self):
        header, floors = data.split_floors(fixture())
        floors[0]["height"] = 5
        self.assertEqual([p["z"] for p in data.join_floors(header, floors)["facades"]],
                         [0, 5, 9])


if __name__ == "__main__":
    unittest.main()
