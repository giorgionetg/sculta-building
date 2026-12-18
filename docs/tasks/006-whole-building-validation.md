# 006 — Validate the complete building before generating any facade

## Status
Complete · [Roadmap phase 1](../architecture-roadmap.md) · After [005](005-shared-section-grids.md)
for grid integration. Independent of [004](004-blender-building-editor-sync.md).

## Objective
Resolve and validate one complete convex building before the first call to
facade.generate. An error on the last facade must prevent work on every facade.
Return an actionable error and preserve the original editable model.

## Starting point and files
Read [the model proposal](../proposals/parametric-model.md), the
[facade contract](../../pipe/FACADE-BLENDER-CONTRACT.md), tasks 003 and 005,
sculta_building/composition_grid.py and tests/test_roof_terrace.py.
translate already checks many local constraints. Complete side coverage is
currently checked for terraces, and some constraints are checked in facade.generate.

Work in sculta_building/parametric_model.py and tests/test_parametric_model.py
or tests/test_building_validation.py. Extract reusable pure checks from
sculta_building/facade.py only where necessary. Document the complete-building
entry point and compatibility rules in docs/proposals/parametric-model.md.

## Work
1. Inventory callers and existing checks. Define an explicit complete-building
   path and route whole-building recipe generation through it. Preserve valid
   standalone fronts and partial edge workflows. An incomplete building submitted
   in complete mode must never silently fall back to partial mode.
2. Start with a regression test that spies on facade.generate. Corrupt only the
   last facade of an otherwise valid building using a constraint currently
   checked during generation. Assert a validation error and zero generator calls.
3. Resolve the entire model in memory, including grids from 005, then validate
   the resolved contracts together. Reuse existing checks. Pass the same validated
   configurations to generation without recalculating layouts per facade.
4. Report invalid input as ValueError with the offending field, reason and
   relevant IDs or collection index. Do not leak raw lookup errors, mutate
   input, emit partial recipes, invoke the CLI or write files during validation.

## Acceptance
Add one independently failing example per rule group. Check the error context
and zero generator calls for each invalid building.

- [x] **Identity and floors.** Check version, required IDs, uniqueness within
  scope, finite coordinates and elevations, positive valid dimensions, valid
  floor references and consistent shared levels. Include a nonzero base.
- [x] **Perimeter.** Require a closed, simple, counterclockwise, strictly convex
  ring with at least three distinct vertices. Cover repeated coordinates,
  intersections, zero-length sides, reversed winding and a concave turn.
- [x] **Coverage and corners.** Require exactly one facade per side even without
  a terrace and one directed join per vertex. Reject missing, duplicate and
  nonadjacent joins. Verify both neighbor ends, angles, lengths and absolute
  tops after the floor-height change from task 003.
- [x] **Sections and grids.** Check continuous coverage, opening dimensions,
  overlaps, grid references and spacing after resolution, including snapping.
  Include an invalid upper-floor section on the last facade.
- [x] **Optional terrace.** Check dimensions, inset feasibility and one deck
  owner before generation. Cover an inset that collapses the footprint.
- [x] **Positive controls.** Use the documented four-floor quadrilateral and
  a convex hexagon. Exercise grids and terrace together, then repeat without
  either. Verify one generation call per facade, stable results, unchanged
  input on success and failure, and standalone front compatibility.
- [x] Run `python3 -B -m unittest discover -s tests -v` from the repository
  root with Sculta CLI if configured. Record totals, skips and reasons, a
  representative diagnostic and observed generator call counts in this task.

## Boundary
Stop after model validation and recipe tests. Keep Blender scene replacement,
UI persistence, mesh inspection, surface collection and LODs outside this task.
Passing these checks does not close task 004 or all of roadmap phase 1.

## Result

Complete-building translation and recipe generation now validate the full model
before calling the generator. Partial workflows require `complete=False`.
The shared roof check runs during translation, including inset feasibility.

Ran `SCULTA_CLI=/home/giorgionetg/.npm/_npx/3f9c04760337c47f/node_modules/sculta-3d/bin/sculta.mjs python3 -B -m unittest discover -s tests -v`.
47 tests passed, zero skipped. Existing CLI compilation tests ran.
The new tests inspect model and recipe output without Blender.

A bad style on the last facade reports `Facade facade-4: style: unknown facade style`.
Invalid cases observed zero generator calls. Valid quadrilaterals and hexagons
observed four and six calls respectively, with and without grids and terraces.
Repeated results and source preservation were checked. Task 004 remains open.

## Review correction

The initial completion missed a ground-level-only plinth check in generation.
The task was reopened and the check moved into the shared path validation used
by both translation and generation. Preflight also checks resolved path options,
basement/grid compatibility, automatic bay consistency, section options and
finite numeric values.

The regression places a plinth on floor-2 of facade-4. It now raises
`ValueError` with the facade and floor IDs and observes zero generator calls.
Additional invalid cases also assert zero calls and unchanged input.

Reran the full command above with Sculta CLI. **52 tests passed, zero skipped**
in 85.081 seconds. The final acceptance checkbox is checked. Task 004 remains open.

## Blender UI review

See the [shared-building branch guide](../branch-agnostic-face.md) and
[task 004](004-blender-building-editor-sync.md) for the manual verification
steps. Operator integration passed in Blender 5.3.1. Visual review remains
tracked under task 004.
