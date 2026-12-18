# Sculta Building — Practical Tutorial

This guide uses the English labels in Blender. Measurements are in meters.
Work on a copy of the .blend file when preserving manual mesh edits.

## 1. Prepare Blender

1. Install the add-on ZIP from Preferences → Add-ons → Install from Disk.
2. Install Node.js. Run `npx -y sculta-3d@0.4.7 version` in a terminal to
   prepare the compiler in the npm cache.
3. In Sculta Building preferences, leave the Sculta paths empty to use the
   cache. If needed, specify the Node.js executable and `bin/sculta.mjs`.
4. In the 3D View, press N and open the Sculta tab.

Most operations require Object Mode. Compilation runs locally and can take
several seconds.

## 2. Create a building

1. Place the 3D cursor at the desired location.
2. Expand Building and block presets. Set Width, Depth, Height scale and Bays.
3. Enable Facade only for a facade module. For a corner, enable Visible side
   and, if needed, Corner terrace.
4. Choose Create building at cursor.
5. Select a component and choose Load building settings. Change Seed and
   choose Regenerate with panel seed for a repeatable variation.
6. For a standalone building, Apply seed and dimensions also applies the
   panel dimensions.

Try the same seed twice and compare the results. Regeneration can replace
manual geometry edits.

## 3. Draw a footprint

1. Expand Building and block presets. In Block, choose Create editable outline.
2. Enter Edit Mode and move the vertices in plan. Keep a single closed,
   horizontal, unbranched loop.
3. Return to Object Mode. Set Fronts per side and Seed.
4. Choose Generate from selected outline. This block generator requires sides
   of at least 16 m.
5. Alternatively, choose Generate from JSON perimeter and select a perimeter
   JSON file. The 3D cursor determines the block placement.

The source footprint remains separate from the generated geometry.
The perimeter JSON defines vertices, fronts, corners and styles.

## 4. Generate facades from a perimeter

Expand Generate from perimeter. For a complete building, select a planar mesh
with one polygon outline in Object Mode and choose Generate complete block
facades. The preset includes a basement, raised ground floor, three upper
levels, rustication, plinth, shutters, corner stones and cornice.

To work on one side:

1. Select the perimeter mesh and enter Edit Mode.
2. Select the desired boundary edge.
3. Expand Boundary edge tools. Set Style, Facade height, Window bays and
   Wall thickness.
4. Configure Basement, Basement height, Basement windows and Basement grilles.
   Choose Generate selected facade edge.
5. Return to Object Mode, select a generated component and choose
   Edit selected facade to edit the floors.

To resynchronize a front after moving its source edge, select the edge in
Edit Mode. The previous workflow remains available through F3 as
Load selected facade settings and Regenerate selected facade.

Select the edge on the source mesh. Check its direction and exterior side
before generating. Use the JSON contract in chapter 7 for more complex designs.

## 5. Edit the floors of one facade

1. With no facade selected, choose Create three-floor example.
2. Select a facade component and choose Edit selected facade.
3. Select a floor in the list. Edit Name and Height. Use + to add a floor,
   the duplicate button to copy one, and − to remove one.
4. For the ground floor, enable Door in first section. Set Door center,
   Door width, Door height and Door shape.
5. Choose Regenerate facade. Use Reload facade to discard the current draft.

The editor supports one front with contiguous floors and an explicit path.
Door controls apply to the first section. Adding a door to an automatic
layout can convert it to approximate explicit openings. Configure setbacks
and referenced paths through JSON.

### Shared vertical axes

In the editor, open Facade composition → Vertical axes.

- Original layout preserves the original composition.
- Automatic distributes axes using Preferred spacing.
- Fixed count uses the number in Axes.
- Manual positions accepts comma-separated distances in meters from the
  facade start, such as `3, 6, 9, 12, 15, 18, 21` on a 24 m front.

Set Corner margin, Minimum pier, Min opening and Max opening.
In Automatic mode, Preserve ground openings retains explicit ground-floor
openings. Snap explicit openings permits moving off-grid openings onto the
grid. The panel displays the axis count or a validation error. Regenerate
and check the basement grilles as well. A door occupies an axis and may
interrupt the sequence of windows.

## 6. Import a JSON facade

Prepare a file conforming to `pipe/facade-contract.schema.json`.
Choose Generate facade from JSON and select the file. The front is placed
at the 3D cursor, with components under a selectable root.

Working examples are stored locally in `tmp/examples/`. Git excludes this
directory, so it may be absent from a fresh checkout. To compare styles,
change `style` in a copy of the JSON between `roman-umbertine` and
`contemporary`.

## 7. Customize the contract

Open a copy of an example in a text editor. Save the JSON after each change
and import it with Generate facade from JSON. See
`pipe/FACADE-BLENDER-CONTRACT.md` for the full reference and
`pipe/facade-contract.schema.json` for the schema.

### Geometry and levels

- `points` contains the XY path coordinates. `z` and `height` define the
  structural elevation and height. `storeys` shares heights and allows
  `level` to identify each floor.
- `align_to` reuses a path. `setback` creates a setback with a slab.
  Later floors can reference the setback path.
- `neighbors` describes the adjacent building's angle, length and height.
  `finish` selects a blind return or a facade. `rounded_corners` assigns
  radii to convex internal path vertices.
- `roof_terrace` on the top floor adds a parapet above the deck. For a
  connected perimeter, specify the parapet on each front and `footprint`
  on just one front. `parapet_height`, `thickness` and `deck_thickness`
  control dimensions. The cornice requires `classic_cornice: true`.
  Model roof access separately.

### Openings and finishes

- `composition` generates windows with configurable count, spacing, sill,
  headroom and profile. `vertical_layout: "historic"` uses the historic
  composition. `axis_grids` and `axis_grid` share axes. In explicit openings,
  `axis` is zero-based.
- In `openings`, set `center`, `width`, `height`, `sill` and `shape`.
  Shapes are `rectangular`, `round_arch` and `segmental_arch`.
  For a door, use `kind: "door"`.
- `decoration` selects a triangular or curved pediment. `pediment_rise`
  controls its height. `keystone` and `arch_stones` add arch details.
  `shutters` and `shutter_angles` control shutters. `shutter_seed` varies
  angles repeatably.
- `basement` configures the basement. `plinth`, `rustication`,
  `corner_quoins`, `vertical_bands` and `transition` control the plinth,
  rustication, stones, bands and transitions. The `bossed` profile adds
  relief to rustication.
- `details` accepts pilasters, friezes, pediments and arch rings.
  `classic_cornice`, `cornice_profile`, `cornice_projection` and
  `cornice_brackets` control the cornice.
- `terraces` defines position, depth and parapet. Types are `iron`,
  `stone_balustrade`, `solid_masonry` and `none`. `side_returns` controls
  lateral returns. For setback terraces, use `setback` and the connections
  described in the contract.

To validate from the terminal with Python and jsonschema installed:

```sh
python3 pipe/validate-facade.py tmp/examples/example-roof-terrace.json
```

The validator checks the schema and parameter generation. Also inspect
intersections and visible joins in Blender.

## 8. Prepare levels of detail

1. Create a building with Create building at cursor or a compatible block.
2. Select a building component and set Atlas resolution.
3. Choose Generate intermediate LOD for LOD 1. It retains major projections
   and uses maps for fine details.
4. Choose Generate distant LOD for LOD 2. Cycles baking may take time.
   A full volume becomes a simple shell; a facade becomes one or two planes.
5. Compare Original, LOD 1 and LOD 2. With the desired level selected,
   choose Export selected LOD as GLB.
6. Regenerate LODs after changes. Configure switching distances in the target
   engine.

The distant bake does not yet guarantee a shell matching every irregular
footprint. Check silhouette, UVs and materials before exporting.
LOD buttons are available for buildings recognized by the Building system.

## 9. Organize a neighborhood

Keep a source file per building and publish LODs from the same revision.
Keep origins and orientations consistent. For the neighborhood, use Blender
libraries with Link and collection instances. Append creates local copies.
For an independent variant, save a new asset and update its LODs.

Automatic OSM import, automatic library publishing and distance-based LOD
switching in Blender are not yet implemented. The roadmap in
`docs/architecture-roadmap.md` describes the planned workflow for
neighborhoods and assets.

## 10. Troubleshooting

- Disabled button — check mode, object type and selection.
- Compiler not found — check Node.js and the npm cache in add-on preferences.
- Invalid grid — check margins, minimum width and axis spacing. Reduce Axes
  or increase the front length.
- Open corner or terrace — check path orientation, `neighbors` and
  `side_returns`. Check the points of adjacent fronts.
- Manual edits disappeared — regeneration rebuilds meshes from parameters.
  Keep an independent copy before editing.
- Outdated LOD — regenerate the levels after changing the model.

## 11. Edit shared stone finishes and cornices

In the Sculta sidebar, under Shared building, choose Smooth stone or Bossed
stone in Comparison and select **Create comparison building**. Choose
**Validate and regenerate building** to create its geometry. Both models
follow the four-floor comparison from tasks 008 and 009.

In **Stone finishes and cornices · 010**, select the facade, scope, floor and
section as applicable. Read the Target and Sections labels before applying.
Section changes one section, Floor on facade changes every section on that
floor, and Entire facade changes all its floors. Other facades remain intact.
Applying replaces finish zones in the displayed scope. Cornices belong to the
whole floor boundary and can be changed only with Floor on facade or Entire
facade.

Use **Load selected values** to inspect the first zone and the floor cornice.
**Load finish preset** fills the controls for smooth or colored bossed stone.
Edit the profile, color, local Z, optional height, section span and projection.
Empty span fields use the section limits. Courses and blocks expose their
joint settings. Additional zones are editable as a JSON list. **Clear finish
zones** removes the selected scope's finish zones.

Enable **Replace floor cornice** to edit the boundary. Load a Band or Crown
preset, then edit its profile list, ornaments and optional color. Profile
offsets are measured from the floor top. Remove clears the boundary cornice.
The roof requires a top cornice.

**Apply to draft** changes the model text. Validate and regenerate to compile
and replace geometry. If validation or compilation fails, the last generated
geometry and committed model remain available and the draft can be corrected.
**Discard draft changes** restores the last committed model. Save the .blend
under a new name to retain an independent copy.
