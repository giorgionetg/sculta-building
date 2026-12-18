# 005 — Share composition grids across floors on a multi-section facade

## Status
Complete for model and recipe checks · [Roadmap phase 1](../architecture-roadmap.md) · Independent of [004](004-blender-building-editor-sync.md)

## Objective
Define a vertical axis layout once per section of a straight facade and reuse
it across floors. Two adjacent sections can have different layouts. Editing
one layout must leave the other section and all other facades unchanged.

## Starting point and files
Read [002](002-two-sections-on-one-edge.md), the [model example](../proposals/parametric-model.md),
[facade contract](../../pipe/FACADE-BLENDER-CONTRACT.md) and sculta_building/facade.py.
The translator already splits sections. composition_grid.resolve_grid currently
requires one segment, while facade.generate already accepts named axis_grids.

Limit implementation to sculta_building/composition_grid.py and
sculta_building/parametric_model.py, their tests in tests/test_composition_grid.py
and tests/test_parametric_model.py, and a documented example in the model proposal.
Keep the first JSON example usable by the existing tests.

## Work
1. Add a failing test based on task 002. Use two or more floors with matching
   section boundaries. Give sections different IDs on each floor to prove that
   sharing does not depend on list order or floor-specific IDs.
2. Document an optional version 1 building-level collection of named grids.
   Bind each grid to a persistent facade ID and a directed interval in metres
   along that facade. Match sections by span within the existing tolerance.
   Use section-local distances for axes and opening centers. Apply the offset once.
3. Reuse plan_axes and existing opening checks. Resolve each layout once before
   splitting work by floor. Pass named axis_grids and segment axis_grid references
   to the generator. Preserve explicit openings, empty opening lists and doors.
   Keep the existing ground-anchor and opt-in snapping behavior.
4. Reject unknown or duplicate bindings, incompatible spans, off-grid openings
   without snapping, duplicate axes, insufficient margins and pier violations.
   Identify the affected facade, grid and floor where applicable. Never silently
   merge sections or move an opening to another section.

## Acceptance
- [x] On a 20 m front split at 8 m, use manual axes [3] and [4, 9].
  With openings on those axes, verify centers at 3, 12 and 17 m from the
  facade start on both floors in translated data and generated recipes.
- [x] Change only the second grid to [4, 10] using axis-bound openings or
  explicitly enabled snapping. Verify 3, 12 and 18 m on both floors and
  unchanged first-section data and unrelated facade recipes.
- [x] Test automatic ground anchors, fixed count and manual placement.
  Cover a short section, a conflicting door and a mismatch on an upper floor.
- [x] Confirm identical results on repeated translation, unchanged input on
  success and failure, and no regression for models without grids, existing
  single-section layouts, basement bay counts or tasks 002 and 003.
- [x] Run the suite below. Record the command, totals, skips with reasons and
  observed positions in this task. Distinguish recipe checks from compilation.

## Verification and boundary
Run `python3 -B -m unittest discover -s tests -v` from the repository root.
Use the configured Sculta CLI when available. Stop after the model and recipe
checks. Defer changing section boundaries between floors, grids across corners,
Blender UI, LODs and whole-building validation. Leave task 004 open.

## Result

Ran `SCULTA_CLI=/home/giorgionetg/.npm/_npx/3f9c04760337c47f/node_modules/sculta-3d/bin/sculta.mjs python3 -B -m unittest discover -s tests -v`.
40 tests passed, zero skipped. Existing CLI compilation tests ran successfully.
The new multi-section tests inspect translated data and generated recipe
source. They do not compile the new building example or inspect Blender meshes.

On both floors the 20 m facade produced centers at 3, 12 and 17 m.
Changing only the second grid to [4, 10] produced 3, 12 and 18 m.
The first section and the unrelated facade recipes remained unchanged.
Tests also cover automatic ground anchors, fixed count, manual axes,
empty openings, doors, minimum piers, incompatible upper-floor spans,
duplicate and unknown bindings, snapping and input preservation.

Bound grids currently require matching explicit sections on every floor.
Changing section boundaries between floors remains deferred. No generator
or Blender UI changes were needed.

## Blender UI review

See the [shared-building branch guide](../branch-agnostic-face.md) and
[task 004](004-blender-building-editor-sync.md) for the manual verification
steps. Operator integration passed in Blender 5.3.1. Visual review remains
tracked under task 004.
