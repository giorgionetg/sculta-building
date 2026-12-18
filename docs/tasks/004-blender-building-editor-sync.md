# 004 — Verify the whole building in Blender

## Status

Installed and enabled in the connected Blender 5.3.1 session. The installed
add-on passed the operator integration checks. Interactive visual review of all
six tasks remains open.

## Workflow

Build the add-on with `python3 scripts/build.py` and install the ZIP from
`dist/sculta-building-addon.zip`. In the 3D View, open the Sculta sidebar with N.
Under **Shared building · 004**, choose **Create shared building example** and
**Validate and regenerate building**. Node.js and Sculta must be available as
for the existing facade editor.

The example contains four shared floors, an irregular quadrilateral, two
sections on the 20 m front, two manual grids and a walkable roof. Select the
building or one of its generated components to show the shared controls.
Changes are written to the draft text. Regeneration validates the complete
building before replacing generated geometry. **Discard draft changes** restores
the last successfully generated model. **Open model in Text Editor** exposes
all section, corner and grid definitions. Shift F5 returns to the 3D View.
**Inspect resolved model** displays the selected facade's elevations, corner
heights and section references. Select a floor or grid index and use
**Load selected values** to populate the editing fields.

## Visual review

Mark the six review boxes in the sidebar after inspecting each result. A
successful regeneration resets the boxes.

| Task | Check in the UI |
| --- | --- |
| 001 | Inspect the four side IDs and shared floor references in the model text. Change the second floor height and check all four fronts. |
| 002 | Inspect the two sections on facade-1 in the text and their openings in the viewport. |
| 003 | Inspect both ends of each corner after changing a shared height. Check the cornice and adjoining heights. |
| 004 | Inspect the roof, 1.20 m parapet and 0.40 m deck inset. Add and remove an upper floor, regenerate, save and reopen the .blend, then regenerate again. |
| 005 | Set grid index 1 to `4, 10` and regenerate. On all four floors the east section's last axis moves from 17 to 18 m. The west section and other fronts remain unchanged. |
| 006 | In the model text set a floor height to -1. Validate and regenerate. Confirm the error and unchanged geometry, then discard the draft. |

## Integration evidence

`tests/blender_building_editor_check.py` exercises the same operators in a
temporary Blender scene. The connected Blender 5.3.1 session generated four
facades, verified a 0.4 m roof elevation change, added and removed a floor,
changed the second grid, compared an unaffected facade, checked failed
validation and wrote/reloaded the building and text datablocks from a .blend
library. The previous scene was restored. This verifies operator behavior and
datablock persistence. A separate scene named `Sculta · Review 001–006` was
generated in the connected Blender session for manual review. Save the .blend
to retain it. The interactive viewport review and full file save/reopen still
require the steps above.
