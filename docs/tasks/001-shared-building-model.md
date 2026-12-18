# 001 — Shared building data model

## Objective
Define a versioned data contract for an irregular quadrilateral building with
four shared floors.

## Scope
Review the architecture roadmap, parametric model proposal and add-on README.
Update only the internal model example in
`docs/proposals/parametric-model.md`, the current location of the proposal.
Do not implement Python, edit Blender tools, generate geometry or change LODs.

## Acceptance
- [x] Parse the example as valid JSON.
- [x] Verify four persistent side IDs, a closed counterclockwise perimeter,
  four facades and their four adjacent corner references.
- [x] Verify four shared floors and valid floor references.
- [x] Change one floor height in memory and verify the resulting elevations
  apply to all four facades without duplicating heights.

## Result
The existing example satisfies the contract. The proposal now includes the
before/after elevations for a change to the second floor from 3.8 to 4.2 m.
Verification used JSON parsing and arithmetic only.

## Blender UI review

See the [shared-building branch guide](../branch-agnostic-face.md) and
[task 004](004-blender-building-editor-sync.md) for the manual verification
steps. Operator integration passed in Blender 5.3.1. Visual review remains
tracked under task 004.
