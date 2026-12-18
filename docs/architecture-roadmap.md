# Sculta Building — Architecture and Roadmap

## Purpose

Design individual buildings in detail, publish reusable assets, and assemble
large neighborhoods from lightweight instances. Keep the parametric source
available for editing while publishing several levels of detail (LODs) from
the same design.

This document records the intended architecture and development sequence.
It does not imply that the proposed features are already implemented.

## Blender verification

- [ ] Rigenerazione per bordo — local command succeeded in Blender on 2026-12-18;
  full before/after geometry comparison of the adjacent facade remains unconfirmed.
  Local regeneration changed edge 1's facade from 3 to 5 bays and from
  3.6 m to 5 m. The adjacent facade retained its parameters and the outline
  retained its vertices. After saving and reopening, edge 1 still resolved
  to its facade and both facade geometry hashes matched the saved state. The
  adjacent facade retained its parameters, but its pre-edit hash was not recorded
  in the test result.
  The test used pre-initialized edge IDs after initial generation hit a
  `ReferenceError` on first creation of the BMesh ID layer.
- [ ] Two different sections on the same edge — separate requirement,
  not covered by this test.

## Design principles

- The building model is the source of truth. Generated meshes and baked maps
  are replaceable outputs.
- CAD editing and OpenStreetMap (OSM) import feed the same model.
- Separate architectural style from geometric composition. Shared vertical
  axes, minimum clearances, floor elevations and corner joins apply to both
  historic and contemporary buildings.
- Use local metric coordinates and a stable origin for every asset. Store
  geospatial placement separately from reusable geometry.
- Publish all LODs from the same revision, with identical origin, orientation
  and reference dimensions.
- Reuse linked collections where possible. Generate a dedicated asset when a
  footprint cannot be matched without unacceptable distortion.

## System boundaries

### Building authoring

An individual building owns its footprint, floor elevations, facade paths,
sections, openings, details and corner relationships. Facades use persistent
identities rather than Blender mesh indices. Composition grids define shared
axes, with explicit exceptions for doors, terraces and other openings.

Blender provides selection, editing and preview. The Sculta bridge resolves
and validates the complete design before generating geometry. A failed
generation must leave the previous result available.

The authoring file should retain the editable parameters and the detailed
geometry. Manual mesh edits require an explicit policy before publication
because regeneration may replace them.

### LOD generation

All levels derive from one validated building revision.

| Level | Intended output | Use |
| --- | --- | --- |
| LOD 0 | Full geometry, including openings, ornaments and projections | Close views and editing |
| LOD 1 | Simplified geometry retaining the important silhouette, balconies and major cornices; baked fine detail | Medium distance |
| LOD 2 | Footprint-based low-poly shell with UV-mapped color, normal and roughness textures | Distant views |
| LOD 3 (optional) | Very light shell and lower-resolution maps | City panoramas |

LOD 2 should follow the actual footprint, including irregular angles. Use
one or more UV-mapped surfaces per facade and a roof where appropriate.
An isolated facade can use a single plane. A full building needs a shell;
a texture atlas can hold the different sides. Normal maps suggest relief
under lighting but cannot reproduce a balcony's silhouette or parallax.
Retain significant projections at the LODs where they remain visible.

Bake from the same generated geometry and materials used by LOD 0. Check
UV coverage, seams, color management, normals, texture resolution and
silhouette. Preserve baked maps with the published asset.

### Asset library and publishing

Suggested layout:

```text
Project/
  BuildingSources/
    Palazzo_001.blend
    Palazzo_002.blend
  BuildingLibrary/
    Palazzo_001.blend
    Palazzo_002.blend
  Neighborhoods/
    Quartiere.blend
```

Each published file exposes a collection with LOD collections sharing the
same local coordinate system:

```text
Palazzo_001
  LOD_0
  LOD_1
  LOD_2
  LOD_3  (optional)
```

Store asset ID, source revision, footprint, height, style, LOD levels,
texture references and publication version as metadata. Mark the published
collection as an asset and provide a preview. Keep source files and
published outputs separate so publication can be repeated.

The publisher should validate the asset, pack or reliably reference its
textures, and write a versioned result. The library should expose one
consistent placement origin per building.

### Neighborhood assembly

The neighborhood file owns placement and scene context. Each placement stores
an asset reference, position, rotation, footprint reference and any explicit
variant selection. Use linked collection instances for repeated buildings.
Blender's Link preserves the reference to the source file; Append creates
local copies. Linked assets can be refreshed from their source.

Use the Asset Browser for manual placement and a future assembler for bulk
placement. For local exceptions, create a variant or an explicitly local
copy. Avoid editing shared assets accidentally.

For OSM, preserve source IDs, tags and original geometry. Convert coordinates
to a local metric frame. Match footprints and heights against the library
only within declared tolerances. Generate a dedicated asset for unmatched
buildings. Mark inferred heights and styles as estimates.

### LOD selection

Start with an explicit scene-wide or per-building LOD selector for editing.
Later, support camera-aware selection using projected screen size or
configurable distance thresholds. Add hysteresis to avoid flicker near a
threshold. Camera-aware behavior must be tested separately for viewport
navigation, final rendering and engine export.

Blender collection linking alone does not provide automatic distance-based
LOD switching. Evaluate instancing and visibility strategies before adding
per-object handlers to large scenes. Export LODs with consistent transforms
and configure the target engine's LOD system explicitly.

## Current implementation

| Capability | Status |
| --- | --- |
| Parametric facade generation and editor | Available, with limited section controls |
| Shared composition axes and dimensional checks | Available for straight fronts with one section per floor |
| Connected convex perimeter configurations | Available as a helper; automatic building-wide edit synchronization is pending |
| Intermediate and distant LOD generation | Available for the original building generator |
| Color, normal and roughness baking | Available through Cycles for the original LOD workflow |
| GLB export of a selected LOD | Available for supported original buildings |
| LOD generation for the new facade model and arbitrary footprints | Pending |
| Automated asset publication and library metadata | Pending |
| Neighborhood assembly and automatic LOD switching | Pending |
| OSM import and asset matching | Planned |

The current distant proxy is built from the original generator's dimensions.
It can be a six-face volume or a facade plane. Its bake workflow does not yet
cover the new multi-facade hierarchy. The intermediate workflow retains
selected projections from the original recipe.

## Roadmap and acceptance criteria

### 1. Generalize the building model and LOD inputs

- Define a versioned building-level manifest with footprint, floors, facades,
  shared grids and corner relationships.
- Resolve and validate the full building before compiling individual parts.
- Collect all generated surfaces for a building, including nested facade
  components.

**Acceptance:** a convex irregular quadrilateral with four aligned floors
can be regenerated from one model. Editing shared heights updates all sides
and preserves angular joins.

### 2. Generate footprint-aware LODs

- Build a low-poly shell from the footprint and per-side heights.
- Bake maps from the complete generated building.
- Add intermediate geometry for significant projections.
- Test short fronts, oblique corners, basements and terraces.

**Acceptance:** all LODs align at the same origin. The distant shell has
correct UVs and no visible seams at corners. Compare views at equal camera
positions and record polygon counts and texture sizes.

### 3. Publish reusable assets

- Add a publish command with versioned metadata and preview generation.
- Validate dependencies, texture packing, naming and transforms.
- Publish a collection that can be linked or instanced from another file.

**Acceptance:** a building published from its source can be inserted into a
clean Blender file. Updating and republishing the source updates a linked
instance after reload without changing its placement.

### 4. Assemble a neighborhood

- Add placement records and an instance-based assembler.
- Support manual asset selection, rotation and variant assignment.
- Provide a manual LOD selector and report missing asset references.

**Acceptance:** a test neighborhood reuses a small asset set without copying
all high-detail meshes. Placement survives asset updates.

### 5. Connect OSM

- Import footprints and provenance, including building parts where supported.
- Match compatible assets with explicit fit tolerances.
- Generate dedicated assets for unmatched footprints and report missing data.

**Acceptance:** imported buildings retain source IDs and placement. Unknown
height or style values are identifiable as estimates. No duplicate geometry
is produced for overlapping building outlines and parts.

### 6. Optimize LOD selection and export

- Benchmark viewport and render costs on a representative neighborhood.
- Add optional camera-aware selection with stable transitions.
- Export consistent LOD assets and document target-engine configuration.

**Acceptance:** compare frame time, memory, visible artifacts and rendered
appearance against the full-detail scene. Switching remains stable near
thresholds and works in the chosen render/export workflow.

## References

- [Parametric model proposal](parametric-model.md)
- [Blender to Sculta facade contract](../pipe/FACADE-BLENDER-CONTRACT.md)
- [Current bake implementation](../sculta_building/bake.py)
- [Blender Link and Append](https://docs.blender.org/manual/en/latest/files/linked_libraries/link_append.html)
- [Blender Asset Browser](https://docs.blender.org/manual/en/latest/editors/asset_browser.html)
