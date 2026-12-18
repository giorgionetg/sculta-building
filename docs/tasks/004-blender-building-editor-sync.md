# 004 — Verify whole-building synchronization in Blender

## Status
Open · Graphical editor verification

## Objective
Verify that editing shared floors through the Blender UI keeps all facades,
corners, the walkable roof, parapet and cornice synchronized.

## Checks
- [ ] Change a middle floor height and regenerate the whole building.
- [ ] Verify all facade elevations and both neighbor heights at every corner.
- [ ] Verify the roof follows the shared top, with a 1.20 m parapet and
  0.40 m deck inset in the demonstration configuration.
- [ ] Add and remove a floor, save and reopen the file, and verify the same
  geometry and parameters survive regeneration.
- [ ] Check that a failed regeneration preserves the previous geometry.

The programmatic MCP rebuild passed on a six-sided example. The graphical
whole-building editing workflow still needs a dedicated check.
