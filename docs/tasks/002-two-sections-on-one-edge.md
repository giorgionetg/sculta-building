# 002 — Two sections on one edge

## Objective
Verify that the parametric model produces two different sections on the same
edge through the existing Sculta recipe generator.

## Files
Read `sculta_building/parametric_model.py`, `sculta_building/facade.py`,
`tests/test_parametric_model.py` and `docs/proposals/parametric-model.md`.

Only modify `tests/test_parametric_model.py` for the implementation.

## Acceptance
- [x] Exercise model → translator → Sculta recipes with two distinct sections.
- [x] Verify section positions and opening dimensions in generated recipes.
- [x] Run the existing test suite successfully.

## Result
34 tests ran, 2 skipped, no failures. The new test checks both section spans,
their opening dimensions and placement in the generated glass recipes.

## Boundary
Stop before modifying the Blender editor, edge regeneration or the existing
generator. This task checks recipe source output, not Blender geometry.

## Blender UI review

See the [shared-building branch guide](../branch-agnostic-face.md) and
[task 004](004-blender-building-editor-sync.md) for the manual verification
steps. Operator integration passed in Blender 5.3.1. Visual review remains
tracked under task 004.
