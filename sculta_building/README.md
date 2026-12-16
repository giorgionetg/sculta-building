# Sculta Building for Blender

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

## Distant LOD

Select a generated building and choose **Generate distant LOD**. Cycles bakes color, normals and roughness to UV maps. A full volume becomes a six-face box. Facade-only modules become one or two planes.

Use the LOD buttons to compare levels and **Export selected LOD as GLB** to export. Re-bake after changing the building. Configure distance switching in the game engine.

## Intermediate LOD

Choose **Generate intermediate LOD**. The intermediate model retains major cornice profiles, balconies, railings and corner terraces. Window details, pediments and rustication are baked into the facade maps.

The intermediate model reuses materials from the original Sculta meshes. To include manual geometry changes in automatic intermediate generation, first update the procedural recipe.
