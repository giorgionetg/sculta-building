# Blender → Facade Generator Contract

## Purpose

Blender supplies the reference geometry and architectural choices. The generator
produces Sculta solids for walls, frames, openings, balconies and terraces. A
closed footprint is optional. This contract describes the JSON input to
`sculta_building.facade`, used by the Blender add-on.

The [facade-contract.schema.json](facade-contract.schema.json) file uses JSON
Schema 2020-12. Local examples may be available in `tmp/examples/`.

## Shared vertical composition grid

`composition_grid` enables a shared distribution for one straight front with
one section per floor. The planner resolves all floors before Sculta
compilation. Axis positions are distances in meters from the start of the
front. The style determines opening shapes and decoration.

The modes are `auto`, `count` (with `count`) and `manual` (with sorted
`positions`). Automatic mode preserves the axes of explicit ground-floor
openings when `preserve_ground` is enabled. Other floors and the basement
use the same axes. A doorway may interrupt the basement window on that axis.

`edge_margin`, `min_pier`, `min_width`, `max_width` and
`preferred_spacing` control the distribution. Moving off-grid explicit
openings requires `snap_explicit: true`. Incompatible layouts produce an
error before generation. See `tmp/examples/example-composition-grid.json`
when available.

## Coordinates and corners

- Use a right-handed coordinate system, Z up, in meters. Convert Blender scene
  units before exporting.
- Each path has a direction. The wall interior lies to the left when looking
  along the path. Balconies and frames project to the right.
- `z` is the absolute base elevation. `height` is the wall solid's height
  at that elevation. Different paths can represent different floors.
- Supply XY `points` or `start`, `bearing`, `lengths` and `corners`.
  `bearing` is measured counterclockwise in degrees from positive X.
- Each corner is the smaller angle between the reversed incoming segment
  and the outgoing segment, in degrees. `turn` is `left` or `right`
  when viewed from above. For a left turn the bearing increases by
  180° minus the angle. For a right turn it decreases by the same amount.
- At 90° the plan cut follows the 45° bisector. At 120° it follows the 60°
  bisector. At 180° the cut is perpendicular to the facade. The generator
  computes shared offsets for walls and cornices.

## Fields

| Field | Meaning |
| --- | --- |
| `style` | `roman-umbertine` (default) or `contemporary` |
| `wall_thickness` | Inward thickness, default 0.45 m |
| `facades` | Independent paths with an elevation and height |
| `id` | Unique identifier required for connections |
| `segments` | Object indexed by segment number, starting at `"0"` |
| `bays` | Number of automatic windows in the segment |
| `openings` | Explicit openings, an alternative to `bays` |
| `center` | Distance from segment start to opening center |
| `width`, `height`, `sill` | Width, height and sill elevation relative to the base |
| `balcony` | Optional opening projection in meters |
| `parapet` | Parapet type for an opening, terrace or connection |
| `terraces` | Terraces perpendicular to a single segment at its base elevation |
| `connections` | Links between lower and upper paths |
| `neighbors` | Adjacent buildings at the ends of the facade |

A segment without openings remains solid. For `terraces`, specify
`segment`, `start`, `end` and `depth`. For a connection, specify the
`lower` and `upper` IDs. `thickness` is the slab thickness, default 0.18 m.
`guard` enables the parapet and defaults to true.

`parapet` accepts `iron`, `stone_balustrade`, `solid_masonry` and
`none`. The default is `iron`. A stone balustrade includes a base,
balusters and a cap. A masonry parapet includes a solid body and a cap.
See `tmp/examples/example-parapets.json` for the three parapet types.

## Minimal example

```json
{
  "style": "roman-umbertine",
  "facades": [
    {
      "id": "corner",
      "start": [0, 0],
      "bearing": 0,
      "lengths": [12, 8],
      "corners": [{"angle": 120, "turn": "left"}],
      "z": 0,
      "height": 3.6,
      "segments": {"0": {"bays": 4}, "1": {"bays": 2}}
    }
  ]
}
```

## Setbacks and connections

The two paths in a connection must have the same number of vertices in
corresponding order. Each pair of segments generates a slab between the two
edges. The full example shows a corner setback. The upper path's `z` is the
finished terrace surface. The top of the lower path must be at or below
`upper.z - thickness`. Blender must check for crossing edges, overlapping
slab sections and matching corner vertices. The generator does not infer
correspondence between arbitrary paths.

## Openings and decoration

Each opening accepts `shape` values `rectangular` (default), `round_arch`
or `segmental_arch`. For a segmental arch, `rise` is the arch rise in
meters, defaulting to one quarter of the width. The shape affects the wall
opening and glazing.

`kind: "door"` generates a wider portal frame and a wood surface.
`keystone: true` adds a keystone to arches. `decoration` selects `none`,
`triangular_pediment` or `curved_pediment`. `pediment_rise` controls the
pediment height. The pediment must fit above the opening.

## Rustication and bands

- `corner_quoins` on a path generates alternating corner stones. `long`
  and `short` set the lengths on both sides, `course_height` the course
  height, `joint` the joint width and `projection` the projection.
  With `ends: false`, only internal path corners are decorated.
- `rustication` on a segment is a list of zones with `start`, `end`, `z`,
  `height`, `course_height`, `block_width`, `joint` and `projection`.
  Vertical joints alternate between courses. `block_widths` accepts a
  sequence of widths in meters, such as `[1.4, 0.75]`. The sequence repeats
  along each course and starts at the next element on alternate courses.
  Without it, `block_width` is used.
- `vertical_bands` is a list of bands with `start`, `end`, `z`,
  `height` and `projection`. A positive `course_height` divides the band
  into stones.

Zone `z` values are relative to the path base. Decorations stop around
openings. Corner stones take precedence over vertical bands, which take
precedence over general rustication.

See `tmp/examples/example-ornaments.json`. The Sculta subrecipes are in
`facade-stonework.sculta` and `facade-orders.sculta`.

### Ground-floor rule

Rusticated ground-floor sections cannot contain balconies or small terraces.
The generator reports an error for these combinations. `level` identifies
the floor, with 0 for the ground floor. Without `level`, paths at the lowest
input elevation are treated as ground floor. Basement windows use grilles
flush with the facade.

### Rustication colors

`color` sets a uniform RGB color for a zone, vertical band or corner stones.
Each component ranges from 0 to 1. Individual blocks share the same tint.

Use `tone` on rustication or corner stones for a tint relative to the wall.
It multiplies the RGB components of `wall_color`, capped at 1 per component.
For example, `tone: 0.85` darkens the rustication. Do not combine `tone`
and `color` in the same zone. Assign the same `tone` to rustication and
corner stones to match their colors at the edges. `wall_color` and
`trim_color` set the wall and frame RGB colors for the entire generation.

## Basement

The optional `basement` field generates the wall below the path. The path's
`z` is the top of the basement. Its `height` extends downward. `bays`
specifies the number of rectangular windows per segment. `grilles` enables
security bars in front of the glazing and defaults to true.

The basement remains flush with the facade along the entire path, including
corners. It generates no projecting slabs or railings. The schema rejects
projection and parapet parameters in `basement`.

The finish follows the ground floor. Where rustication is present, courses
continue below ground-floor level with the same proportions and colors.
Corner stones also extend downward. Plain areas receive regular stone
panels. Basement windows interrupt both finishes.

See `tmp/examples/example-basement.json`.

## Adjacent buildings of different heights

For a facade bordering another building, Blender can supply
`neighbors.start` and/or `neighbors.end`. Each neighbor contains `height`
(absolute top elevation), `angle` (plan angle between the facade and inward
return), and `length` (side wall length from the vertex).

If the neighbor is lower, a blind return is generated from the greater of
the facade base and neighbor top up to the facade top. The joint follows
the bisector. No return is generated when the neighbor is as high as or
higher than the facade. Without a neighbor field, the edge remains free.

Blender must supply the return length from the actually exposed depth.
The generator does not infer the neighbor's shape. For varying heights along
a boundary, supply separate paths for each constant-height portion.

The optional `finish` field selects the return treatment.

| Value | Result |
| --- | --- |
| `raw` | Blind gray wall without frames or bands. This is the default. |
| `facade` | Wall with openings, glazing, frames and a top band in the selected style. |

With `facade`, `bays` controls the number of windows on the exposed portion.
The automatic value depends on length. Below 1.8 m of exposed height the
return remains blind. To align windows with floors, provide distinct paths
with matching base elevations.

See `tmp/examples/example-neighbors.json`.

## Validation and limits

```sh
python3 pipe/validate-facade.py tmp/examples/example-facade.json
SCULTA_CLI=/path/to/sculta.mjs python3 tests/test_facade.py
```

The validator requires `jsonschema`. In the Sculta panel, **Generate facade
from JSON** imports the facade at the 3D cursor. Compilation is split into
components because of the compiler's macro expansion limit. Intersections
and solids also require geometric inspection in Blender. Independent paths
are not automatically joined.

## Heights and vertical composition

Blender can supply `storeys.heights` as a list of floor-to-floor heights
in meters, starting at the ground floor. `base_z` remains the ground-floor
elevation. The list is an alternative to `ground_height` and
`upper_height`, which remain supported. Each path specifies its zero-based
`level`. Sculta calculates structural elevations from the sum of heights.

To enable historic composition, set `composition.vertical_layout:
"historic"` with the Roman Umbertine style and opening profile. The default
is `legacy`. Sculta chooses the sill and opening height from the level and
available space. The band follows the sill, offset from the structural
elevation. `sill`, `headroom` and `band_offset` control the sill, space
above the opening and band top respectively, all relative to the floor base.
Dimensions are constrained by available space. `band_style` accepts
`single`, `double` or `none`. `band: false` disables the band.
`transition` configures transition moldings while avoiding duplicate bands
on the next level.

See `tmp/examples/example-historic-levels.json`.

With `vertical_layout: "historic"` and `classic_cornice: true` at the top,
Sculta reserves space between the window and cornice. An explicit `headroom`
measures the total distance from opening top to floor top and is constrained
to at least 0.62 m for the cornice.

For the highest level with historic composition and a classic cornice, Sculta
preserves the reference opening height and reserves 1.90 m by default between
the opening top and facade top, including 0.52 m for the cornice. A pediment
adds 0.20 m. If the supplied floor height is insufficient, the wall top rises
as needed. Floor elevations remain unchanged. `headroom` sets the total
distance, with a minimum of 1.30 m.

## Clearance above the entrance

For explicit ground-floor doors, Sculta reserves 0.55 m of plaster between the
top of the door frame and the band above. If space is insufficient, it reduces
the opening height while keeping the threshold at street level. Frames,
glazing or wood, and arch stones follow the adjusted opening.

## Stone plinth and original cornice

The optional `plinth` field on the ground floor generates regular jointed
slabs, joined at corners and interrupted by openings. Without the field,
the previous finish remains. With a basement, the plinth starts at its base
and must fit within its height. Without a basement, it starts at the
ground-floor base.

Example: `"plinth": {"height": 1.25, "panel_width": 1.4, "projection":
0.15, "joint": 0.018, "color": [0.78, 0.70, 0.55]}`.

With `classic_cornice: true`, the Roman style defaults to the three original
profiles from the earlier recipe, adapted to the facade top.
`cornice_profile: "simple"` retains the simplified profile.
`cornice_projection` controls the original projection (default 0.68 m).
`cornice_brackets: false` disables brackets. Set corner stone color with
`corner_quoins.color`.

The original cornice includes dentils about every 22 cm and stepped brackets
about every 54 cm. Brackets descend up to 88 cm from the top. The default
distance above the top-floor openings is 1.90 m, measured to the facade top.
Facade elevations may increase to keep openings clear.

### Walkable roof

On the top floor, `roof_terrace` separates the deck elevation from the
parapet top. The cornice is generated above the parapet. For a connected
perimeter, specify `parapet_height` and `thickness` on every facade.
Supply `footprint` on one facade only to generate the full slab, with
`deck_thickness` controlling its thickness. Footprint coordinates follow
facade order without repeating the first point. The field requires
`classic_cornice: true`. Model roof access separately.

## Shutters

`facade-shutters.sculta` generates two hinged leaves. Each leaf is half
the opening width plus 2.5 cm for the hinge edge. An angle of 0° means
closed; 180° means open against the wall.

The optional global integer `shutter_seed` varies the two leaves of each
shuttered window independently and repeatably. Without a seed, leaves open
to 180°. For a specific opening, use `shutter_angles: [55, 120]` in
left-to-right order. This field enables shutters for that opening.

## Architectural details

Each segment accepts `details`, a list of elements with `kind`, `z`
relative to the floor base, dimensions in meters and optional `color`.
X positions are measured from the start of the segment.

- `pilaster` uses `x`, `width`, `height`, `projection` and a
  `variant` of `plain`, `fluted` or `ornate`.
- `frieze` uses `start`, `end`, `height`, `projection`, `spacing`
  and a `variant` of `plain`, `rosettes` or `diamonds`.
- `crown` uses `x`, `z` at the pediment base, `width`, `height` and
  a `variant` of `lintel`, `triangular`, `curved` or `ornate`.
- `arch_ring` uses `x`, `z` at the opening base, `width` and `height`
  for radial stones and the semicircular arch keystone.

Rustication zones accept `profile: "bossed"` for two-level relief.
The default is `flat`. Balconies accept `balcony_supports: true` for
brackets. Stone balustrades use turned, sectioned balusters. The families
are in `facade-stonework.sculta`, `facade-orders.sculta` and
`facade-balconies.sculta`.

### Rounded corners

`rounded_corners: {"1": 2.0}` rounds internal vertex 1 with a 2 m outer
radius. The radius must exceed wall thickness and fit on both segments.
Convex left turns are supported. `align_to` paths inherit the radii.
Openings remain on straight segments. Sculta generates the curved connection,
bands and cornice. Local pilaster decorations remain on the flat portion.

## Optional finishes and boundary cornices

The building model accepts the following optional fields in version 1. Models
without them keep their existing generated source. Coordinates and dimensions
are in metres. Colors are RGB triples in [0,1] in the same convention as the
existing Sculta style colors.

A facade may specify `wall_color` and `trim_color`. The translator forwards
both to the facade generator. A finish or cornice color overrides the trim
color for that element only.

A floor detail may contain `finishes`. Each section may override the list
with its own `finishes`, including an empty list. Each entry has a local
floor `z`, an optional `height` and a `projection` in metres. Omitting
height extends the finish to the structural top of the floor. Optional
`start` and `end` are distances from the section start. They default to
the entire section. The default projection is 0.09 m.

```json
{
  "finishes": [
    {
      "z": 0,
      "height": 1.65,
      "profile": "smooth",
      "color": [0.86, 0.79, 0.67],
      "projection": 0.036
    },
    {
      "z": 1.65,
      "profile": "bossed",
      "color": [0.86, 0.79, 0.67],
      "projection": 0.09,
      "course_height": 0.42,
      "block_widths": [1.21, 0.7],
      "joint": 0.025
    }
  ]
}
```

Profiles are `smooth` for continuous stone, `courses` for horizontal joints,
`staggered` for alternating vertical joints and `bossed` for stepped blocks.
Courses use `course_height` and `joint`. Staggered and bossed profiles also
use the repeating `block_widths` list. Defaults are 0.42 m, 0.025 m and
[1.45, 0.75] m respectively. The finish is cut with the same clear opening
shapes as the wall, including doors and arches. Openings with overlapping
horizontal spans are allowed when their vertical spans are disjoint.

Finish rectangles must fit within the floor and section and must not overlap.
A section with finishes cannot also use the legacy rustication, plinth or
basement on that floor. Rounded connections require matching full-width finish
lists on both tangent sections. Straight corners use the existing miter
calculation.

A floor detail may contain `boundary_cornice`. Its owner is the floor below
the shared boundary. It replaces that floor's default top band. Do not combine
it with `transition`, `classic_cornice` or a transition at the next floor's
base. An optional roof terrace can use a boundary cornice at the structural
top. Each profile is a rectangular step with its base `offset` measured from
the floor top, `height` and outward `projection`. Offsets may cross the
boundary. Profiles must have positive dimensions and nonoverlapping vertical
intervals. `kind` is `band` or `crown`. Both accept independent boolean
`dentils` and `brackets`, defaulting to false, and an optional `color`.

```json
{
  "boundary_cornice": {
    "kind": "crown",
    "profiles": [
      {"offset": -0.255, "height": 0.15, "projection": 0.19},
      {"offset": -0.105, "height": 0.175, "projection": 0.53},
      {"offset": 0.07, "height": 0.195, "projection": 0.68}
    ],
    "dentils": false,
    "brackets": false
  }
}
```

Dentils require at least 0.25 m of profile depth below the boundary. Brackets
require 0.88 m. These ornaments use the existing shared recipes. The model
validator checks all facades before generating any source.
