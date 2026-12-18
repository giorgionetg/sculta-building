# Sculta Building Parametric Model

Architecture proposal. The illustrative JSON format below is not yet supported
by the add-on.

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

The short IDs are illustrative. Coordinates are local to the building.


```json
{
  "schema_version": 1,
  "id": "building-1",
  "origin": [0, 0, 0],
  "source": {"kind": "manual"},
  "facades": [
    {
      "id": "facade-1",
      "points": [[0, 0], [20, 0]],
      "base_z": 0,
      "style": "roman-umbertine",
      "wall_thickness": 0.45,
      "floors": [
        {
          "id": "floor-1",
          "z": 0,
          "height": 4.5,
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
              "rustication": [{"course_height": 0.45, "block_widths": [1.8, 0.9]}]
            }
          ]
        },
        {
          "id": "floor-2",
          "z": 4.5,
          "height": 3.8,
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
    }
  ]
}
```

Opening coordinates are relative to the section start. Floor elevations are
relative to `base_z`. Sections use intervals in meters along the facade.
The translator must convert these coordinates into the Sculta contract and
verify that subdivision preserves joins. Subrecipes must retain all fields
supported by the engine, including those not initially exposed in the UI.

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

- [Blender to Sculta contract](../pipe/FACADE-BLENDER-CONTRACT.md)
- [Sculta contract schema](../pipe/facade-contract.schema.json)
- [OSM building:levels](https://wiki.openstreetmap.org/wiki/Key:building:levels)
- [OSM Simple 3D Buildings](https://wiki.openstreetmap.org/wiki/S3DB)
