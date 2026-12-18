# Sculta Building for Blender

Read `docs/tutorial.md` in the repository. In Blender, use
**Open tutorial** in the Sculta sidebar to read it in the Text Editor.
Local JSON examples, when available, are stored in the repository's ignored
`tmp/examples/` directory.

Install the release ZIP from Blender Preferences and enable Sculta Building. Open the 3D View sidebar with N and select Sculta.

## Local engine

The add-on requires Blender, Node.js and Sculta. Set the paths in add-on preferences if needed. The Sculta CLI field accepts the npm package's `bin/sculta.mjs`. With the Sculta fields empty, the add-on searches the npm cache for version 0.4.7. Populate it with `npx -y sculta-3d@0.4.7 version`.

## Generate

- **Create building at cursor** uses the 3D cursor as the origin. Set width, depth, height scale, bays and side visibility in the panel.
- **Create editable outline** adds a mesh edge loop. Edit it in Edit Mode, return to Object Mode and choose **Generate from selected outline**. The outline must be closed and horizontal, with sides of at least 16 m.
- **Generate from JSON perimeter** loads vertices, sides and styles. The cursor places the block.
- **Load building settings** copies the selected building's seed and parameters to the panel. **Regenerate with panel seed** updates its variation while preserving placement and dimensions. Block buildings derive their seeds from the block seed and building identifier.
- **Apply seed and dimensions** also updates the dimensions of a standalone building.

Generated components are editable meshes. Regeneration rebuilds them from the parameters using Sculta locally.

## Facade editor — first acceptance workflow

In the Sculta sidebar, choose **Create three-floor example**, or select a
component of an existing generated facade. Choose **Edit selected facade**.
The floor list contains one item per floor. Use + to add a floor, the
duplicate button to copy one, or − to remove one. Select the ground floor
to edit the first section's door position, width, height and shape.
Press **Regenerate facade** to compile and replace the selected facade.
**Reload facade** discards the current draft and reloads the saved settings.

This first editor supports contiguous floors sharing the same explicit
path. Door controls target the first section. Adding a door to an automatic
layout converts that section to explicit, approximate window openings.
Referenced paths, setbacks and external connections are not supported yet.
The full section and detail editor and OSM import remain planned.

## Shared vertical composition

Select a generated facade, choose **Edit selected facade**, then set
**Vertical axes** to **Automatic**, **Fixed count** or **Manual positions**.
The editor uses the same axes for every floor and the basement. Positions
are measured in meters from the facade start. Set the corner margin,
minimum pier and opening width limits before regenerating.

Automatic mode preserves explicit ground-floor openings by default.
Turn off **Preserve ground openings** to distribute axes by preferred
spacing. **Snap explicit openings** permits moving off-grid openings.
Invalid dimensions or conflicting openings stop generation with an error.
Existing projects retain their original layout until the grid is enabled.

This version supports one straight front and one section per floor in the
shared grid. It supports both existing styles. Continuous glazing, multiple
sections and different grids for separate parts are future extensions.

Run the integration check in Blender with
`tests/blender_editor_check.py`. It compiles two temporary facades, selects
a mesh component, adds a floor and edits a door. It checks that the other
facade is unchanged and that a compilation failure preserves the old result.

## Agnostic facades from perimeter edges

Select a perimeter mesh, enter Edit Mode, select one or more boundary edges, and use **Generate selected facade edges** in the Sculta sidebar. The add-on assigns persistent integer IDs to selected edges, converts their world-space endpoints and base elevation to the facade JSON contract, and generates the selected fronts with the modular facade recipe. Each edge's GLB components are imported as separate mesh objects in a collection named for the source mesh and edge ID; the source mesh is not merged with generated geometry.

The initial edge workflow uses the panel's facade height, window-bay count, wall thickness and style for each selected edge. Richer per-edge options remain available through **Generate facade from JSON**, which uses the same modular recipe and Sculta compiler bridge.

## Distant LOD

Select a generated building and choose **Generate distant LOD**. Cycles bakes color, normals and roughness to UV maps. A full volume becomes a six-face box. Facade-only modules become one or two planes.

Use the LOD buttons to compare levels and **Export selected LOD as GLB** to export. Re-bake after changing the building. Configure distance switching in the game engine.

## Intermediate LOD

Choose **Generate intermediate LOD**. The intermediate model retains major cornice profiles, balconies, railings and corner terraces. Window details, pediments and rustication are baked into the facade maps.

The intermediate model reuses materials from the original Sculta meshes. To include manual geometry changes in automatic intermediate generation, first update the procedural recipe.


## Complete block example from one polygon

Select one horizontal ngon perimeter mesh in Object Mode and choose **Generate complete block facades**. The add-on assigns stable edge IDs and makes four levels for every boundary segment. Its default example includes a 1.4 m basement with four grilled windows, a raised Roman Umbertine ground floor, three upper registers, alternating facade treatments, pilasters, shutters, plinth stonework, rustication, bands, corner quoins and a classical cornice. Each level is compiled in separate Sculta jobs to stay within the compiler's macro expansion limits. Imported GLB objects remain separate from the source mesh and are grouped under per-edge facade collections inside one block collection.
