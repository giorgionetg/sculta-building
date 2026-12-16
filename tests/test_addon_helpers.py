import ast
import hashlib
import math
from pathlib import Path
import random
import unittest

from test_perimeter import ROOT, perimeter


def load_helpers():
    source = (ROOT / "sculta_building/__init__.py").read_text()
    tree = ast.parse(source)
    names = {"variation", "child_seed", "seeded_layout", "_projections"}
    nodes = [node for node in tree.body
             if isinstance(node, ast.FunctionDef) and node.name in names]
    env = {"random": random, "hashlib": hashlib, "math": math,
           "difference": perimeter.difference, "set_parameters": perimeter.set_parameters,
           "PALETTE": ((.75,.43,.29),(.83,.65,.40),(.89,.80,.63))}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<addon helpers>", "exec"), env)
    return env


class AddonHelpersTest(unittest.TestCase):
    def test_seeded_layout_is_repeatable(self):
        helpers = load_helpers()
        vertices = [(0, 0), (48, 0), (48, 32), (0, 32)]
        layout = helpers["seeded_layout"](vertices, 4, 42)
        self.assertEqual(layout, helpers["seeded_layout"](vertices, 4, 42))
        recipe = (ROOT / "pipe/building-block.sculta").read_text()
        _, buildings = perimeter.generate(layout, recipe)
        self.assertTrue(any(building["corner"] for building in buildings))

    def test_intermediate_recipe_has_only_projection_outputs(self):
        recipe = (ROOT / "pipe/building-block.sculta").read_text()
        result = load_helpers()["_projections"](recipe, {"corner_terrace": 1})
        self.assertIn("stone = finish_stone(lod_projections(", result)
        self.assertNotIn("\nbody = finish_body(", result)


if __name__ == "__main__":
    unittest.main()
