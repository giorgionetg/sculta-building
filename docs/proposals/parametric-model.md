# Sculta Building Parametric Model

The version 1 model and facade translator are available in
`sculta_building/parametric_model.py`. The Blender shared-building editor
is implemented in `sculta_building/building_editor.py`. OSM import remains
planned. See the [branch guide](../branch-agnostic-face.md) for the UI workflow
and verification status.

## Two inputs, one model

**CAD** — The user specifies start and end points in the viewport. They can add
fronts, close a perimeter or keep a standalone facade. The Blender dialog
allows editing floors, sections, openings and details.

**OSM** — The importer reads outlines, optional building parts and tags. It
produces the same model as CAD. The user can edit each facade with the same
editor while preserving the original data.

Both inputs pass through validation, translation into the Sculta contract and
generation of Blender components.

## Project data

- **Building** — Persistent ID, local origin, reference elevation, optional
  perimeter, facade references and provenance. A standalone facade can exist
  without a building.
- **Facade** — Persistent ID, directed path in meters, base elevation, floor
  references and shared style and thickness parameters. The interior lies
  to the left when traversing the front, as required by the Sculta contract.
- **Floor** — Persistent ID, elevation relative to the base, height, sections,
  cornices and floor details. The plinth may lie below the base elevation.
- **Section** — Persistent ID, interval along the path, automatic composition
  or explicit openings, details and subrecipes.
- **Opening** — Position within the section, dimensions, sill, opening type,
  shape, shutters and balcony.
- **Details** — Parameters for existing recipes for rustication, pillars,
  capitals, cornices, parapets and other supported elements. Details can be
  associated with a floor or section according to the Sculta contract.

IDs are generated once and saved in the model. Blender vertex, edge and
object indices are used only during interaction. The model stores explicit
coordinates and orientation. Generated objects carry the facade and
component IDs so selecting an object opens its editor.

## Source mesh association

The imported outline is a reference source. An edge association is optional
and includes the reference geometry at the time of association. An index or
standalone integer attribute is insufficient.

When the outline changes, compare endpoints in common coordinates using an
explicit tolerance and check orientation. If exactly one match exists,
propose an update. If an edge is split, merged or deleted, flag the association
for resolution. Keep the existing configuration until the issue is resolved.
A manual facade edit can detach it from the source.

For a new open CAD facade, the user selects the exterior side. Normalize a
valid outer ring counterclockwise. Courtyards require the opposite winding.
Preserve angles in irregular polygons and check intersections and joins.
Shared walls require an explicit decision before generating exterior details.

## OSM provenance

Preserve OSM element type and ID, version when available, original tags,
original geometry and coordinate system. Convert to local metric coordinates
before generation. Handle the outer ring, courtyards and `building:part`
separately to avoid generating the same volume twice.

Use valid `building:levels`, `height`, `min_height` and part tags.
`height` may include the roof, while `building:levels` excludes the roof
and underground levels. Preserve original values and distinguish imported
measurements from estimates. When data is missing, apply an editable preset
and identify estimates in the editor. Tags alone do not determine the
positions of doors, windows or ornaments.

## Internal model example

The short IDs are illustrative. Coordinates and dimensions are in meters.

```json
{
  "schema_version": 1,
  "id": "building-1",
  "origin": [0, 0, 0],
  "base_z": 0,
  "source": {"kind": "manual"},
  "perimeter": {
    "vertices": {
      "vertex-1": [0, 0],
      "vertex-2": [20, 0],
      "vertex-3": [24, 18],
      "vertex-4": [2, 21]
    },
    "sides": [
      {"id": "side-1", "from": "vertex-1", "to": "vertex-2"},
      {"id": "side-2", "from": "vertex-2", "to": "vertex-3"},
      {"id": "side-3", "from": "vertex-3", "to": "vertex-4"},
      {"id": "side-4", "from": "vertex-4", "to": "vertex-1"}
    ]
  },
  "floors": [
    {"id": "floor-1", "height": 4.5},
    {"id": "floor-2", "height": 3.8},
    {"id": "floor-3", "height": 3.6},
    {"id": "floor-4", "height": 3.4}
  ],
  "facades": [
    {
      "id": "facade-1",
      "side_id": "side-1",
      "style": "roman-umbertine",
      "wall_thickness": 0.45,
      "floor_details": [
        {
          "floor_id": "floor-1",
          "sections": [
            {
              "id": "section-1",
              "start": 0,
              "end": 20,
              "openings": [
                {"center": 3, "width": 1.5, "height": 2.5, "sill": 0.8},
                {"center": 10, "width": 2.5, "height": 3.8, "sill": 0.1, "kind": "door", "shape": "round_arch"},
                {"center": 17, "width": 1.5, "height": 2.5, "sill": 0.8}
              ],
              "rustication": [
                {
                  "course_height": 0.45,
                  "block_widths": [1.8, 0.9]
                }
              ]
            }
          ]
        },
        {
          "floor_id": "floor-2",
          "sections": [
            {
              "id": "section-2",
              "start": 0,
              "end": 20,
              "composition": {"bays": 4, "decoration": "triangular_pediment", "shutters": true}
            }
          ]
        }
      ]
    },
    {"id": "facade-2", "side_id": "side-2", "style": "roman-umbertine", "wall_thickness": 0.45},
    {"id": "facade-3", "side_id": "side-3", "style": "roman-umbertine", "wall_thickness": 0.45},
    {"id": "facade-4", "side_id": "side-4", "style": "roman-umbertine", "wall_thickness": 0.45}
  ],
  "corners": [
    {"incoming_facade_id": "facade-1", "outgoing_facade_id": "facade-2"},
    {"incoming_facade_id": "facade-2", "outgoing_facade_id": "facade-3"},
    {"incoming_facade_id": "facade-3", "outgoing_facade_id": "facade-4"},
    {"incoming_facade_id": "facade-4", "outgoing_facade_id": "facade-1"}
  ]
}
```

The sides form a closed counterclockwise ring in local XY. Side IDs persist
through coordinate edits and are independent of array positions. Each facade
takes its directed path from its side. A corner joins the end vertex of the
incoming facade's side to the start vertex of the outgoing facade's side.
Both references must resolve to the same vertex ID.

Every facade inherits the complete building-level `floors` array, ordered
from bottom to top. Optional `floor_details` entries reference those floors by
ID. In building-local Z, the bottom of the first floor is `base_z`. The bottom
of each subsequent floor is the previous floor's top. Each top is its bottom
plus its height. Shared elevations follow from this sequence on every facade.

For example, changing only `floor-2.height` from 3.8 to 4.2 m gives the
following building-local elevations for all four facades. Each pair is the
bottom and top of the floor in metres.

| Floor | Original | After the change |
| --- | --- | --- |
| floor-1 | 0–4.5 | 0–4.5 |
| floor-2 | 4.5–8.3 | 4.5–8.7 |
| floor-3 | 8.3–11.9 | 8.7–12.3 |
| floor-4 | 11.9–15.3 | 12.3–15.7 |

The height is stored once in `floors`. Each facade uses the same floor order
and references floor details by ID, so no facade-specific elevation changes
are needed.

Opening coordinates are relative to the section start. Sections use intervals
in meters along the facade. The translator must convert these coordinates into
the Sculta contract and verify that subdivision preserves joins. Subrecipes
must retain all fields supported by the engine, including those not initially
exposed in the UI.

## Generation and updates

The model is the source of parameters. The translator produces JSON accepted
by `facade.generate` in `sculta_building/facade.py`. It must retain the
context of adjacent floors for cornices, joins and shared axes. Blender
geometry is a regenerable output.

The editor selects the facade ID from the generated object. Before compiling,
validate dimensions, openings, overlaps and joins. Import new components into
a temporary collection. Replace the previous facade components only after
success. If an error occurs, retain the previous result.

## Implementation sequence

1. Implement a versioned model, serialization and ID tests.
2. Write the translator to the Sculta contract with example-based tests.
3. Implement two-point CAD drawing and the floor and section editor.
4. Connect selection and regeneration through facade IDs.
5. Implement OSM import and outline reconciliation.
6. Verify rectangles, oblique corners, courtyards, missing data, topology
   changes and recovery from compilation errors in Blender.

## References

- [Blender to Sculta contract](../../pipe/FACADE-BLENDER-CONTRACT.md)
- [Sculta contract schema](../../pipe/facade-contract.schema.json)
- [OSM building:levels](https://wiki.openstreetmap.org/wiki/Key:building:levels)
- [OSM Simple 3D Buildings](https://wiki.openstreetmap.org/wiki/S3DB)

## Shared section grids

Version 1 optionally accepts a building-level `composition_grids` array.
Each entry has a unique persistent `id`, a `facade_id`, a directed
`start` and `end` in metres along that facade, and a `layout` using the
Sculta composition options. Each bound span must match one section on
every floor within 0.000001 m. Section IDs may differ between floors.
Opening centers and manual axis positions are measured from the section
start. The translator applies the facade offset through the section
geometry. Other facades and unbound sections retain their settings.

For a 20 m facade split at 8 m, add this field to the building model and
provide matching sections on each floor.

```json
{
  "composition_grids": [
    {
      "id": "west",
      "facade_id": "facade-1",
      "start": 0,
      "end": 8,
      "layout": {"mode": "manual", "positions": [3]}
    },
    {
      "id": "east",
      "facade_id": "facade-1",
      "start": 8,
      "end": 20,
      "layout": {"mode": "manual", "positions": [4, 9]}
    }
  ]
}
```

The resulting facade distances are 3, 12 and 17 m. Changing the second
layout to `[4, 10]` puts its second axis at 18 m. An explicit opening
can refer to a zero-based `axis` to follow that change. A `center`
must already match an axis within the snap tolerance unless
`snap_explicit` is enabled. Explicit empty opening lists remain empty.
Automatic mode preserves explicit ground-floor centers by default.

## Complete-building validation

`parametric_model.translate(model)` resolves the complete building in memory.
It checks the version, IDs, shared floor elevations, convex directed perimeter,
one facade per side, one directed join per vertex, sections, grids and optional
roof terrace. Resolved path options, including ground-only plinths and
basement/grid compatibility, are checked before generation. The roof deck is
assigned to one facade. Neighbor heights use the
absolute building top, including `base_z`.

`parametric_model.generate_recipes(model)` first translates and validates the
entire building, then passes those same configurations to `facade.generate`.
Invalid input raises `ValueError` before any facade generation. Translation
does not modify the source or write files.

For a standalone front or an intentionally partial edge workflow, use
`translate(model, complete=False)` or `generate_recipes(model, complete=False)`.
Such fronts may specify `points` directly. Complete mode never switches
automatically to partial mode. The existing direct `facade.generate(config)`
interface remains available.
