# Sculta Facades in Blender

The `sculta_building/facade-agnostic.sculta` recipe defines geometry,
connections and finishes. The `sculta_building/facade.py` module translates
contract parameters into Sculta calls. The add-on compiles and imports the
components into the scene.

In the Sculta panel, choose **Generate facade from JSON** and select a local
file from `tmp/examples` if available. The facade is placed at the 3D cursor.
Configure Node.js and Sculta in add-on preferences as for building generation.

Sculta 0.4.7 limits macro expansion per execution. The add-on compiles components
separately and groups them under one root object. All components are already
positioned in recipe coordinates.

The JSON contract is described in
[FACADE-BLENDER-CONTRACT.md](FACADE-BLENDER-CONTRACT.md).
The schema remains in `pipe`. Local examples are excluded from Git.
The original building recipe remains independent.

To run compilation tests from the repository:

```sh
SCULTA_CLI=/path/to/sculta.mjs python3 tests/test_facade.py
```

## Optional historic details

`classic_cornice` on a facade enables a layered cornice with dentils. In
segments, `pilasters` lists pilaster positions and `pilaster_width` sets
their width. On openings, `shutters` enables open shutters and `arch_stones`
adds radial stones to semicircular arches.

## Composition protocol

The `z` elevation and facade height define the structural reference. The
Sculta module calculates the number and width of bays, opening height,
sill, headroom and band elevation. Use `composition` in the segment for
automatic composition. `bays` alone also enables composition rules.
Explicit openings remain available for special cases.

In the Roman Umbertine profile, the band is 1.25 m above the structural
elevation when height permits. The default sill is 1.52 m. Dimensions are
constrained by available height. `band_offset` and `sill` are measured from
`z`. `headroom` is the distance from the window top to the floor top.
`width_ratio` is the window-to-bay width ratio. `spacing` gives the
approximate axis spacing. `band: false` omits the band. Enable the historic
top cornice separately with `classic_cornice`.

See `tmp/examples/example-composition.json`.

## Ground floor and horizontal transitions

The global `storeys` parameter accepts `base_z`, `ground_height` and
`upper_height`. Each facade then specifies `level` (0 for the ground floor).
Sculta calculates floor elevations. Without `storeys`, explicit `z` and
`height` remain available.

The `transition` parameter controls the molding at the base or top of a
facade level. `kind` accepts `double`, `single` and `none`. The double
transition uses two profiles with different projections. `gap` controls
the vertical distance beyond the transition elevation and `projection`
the maximum projection. A ground-floor top transition can thus be enabled
independently of the window-register band.

See `tmp/examples/example-storeys.json`.

## Roman Umbertine opening profiles

Sculta defines nominal opening dimensions, excluding frames.

| Level | Width × height |
| --- | --- |
| Basement | 1.13 × 0.99 m |
| Raised ground floor, level 0 | 1.35 × 2.52 m |
| First floor, level 1 | 1.42 × 2.55 m |
| Second floor, level 2 | 1.21 × 2.05 m |
| Top floor, level 3 and above | 1.20 × 2.16 m |

Roman Umbertine composition uses the profile when `level` is present.
`shape: round_arch` selects an arched opening. The basement uses the Roman
Umbertine profile for this style and keeps grilles flush with the wall.
`opening_profile: free` selects free proportions.

The recipe limits dimensions when bays or available height are insufficient,
reserving space above the opening. Explicit openings retain their supplied
dimensions.

Level 0 entrances extend to the basement's lower elevation. Grilles are
omitted in bays occupied by entrances. For street elevation zero with a
1.5 m basement, set `base_z: 1.5`. A level's top transition suppresses the
composition band on the next level of the same path by default. Set
`band: true` to request it explicitly.

## Shared vertical axes

Define `axis_grids` with a bay count and reference the grid in the segment
using `axis_grid`. Levels on the same segment inherit the grid. Repeated
automatic segments also implicitly share their declared count. Conflicting
counts are rejected. An explicit opening uses a zero-based `axis` instead
of `center`. Automatic openings and basement grilles share the same axes.
An entrance occupies one axis and the grille below it is omitted.
Incompatible counts produce an error. Facades without a grid retain the
free format.

See `tmp/examples/example-storeys.json`.

## Setback terraces and corners

For a terrace on a straight front between adjacent buildings, the setback
front stays aligned with the lower front at its ends. Define plan points and
use `side_returns: false` to omit side balustrades against neighboring
buildings. `start` and `end` on the segment define the terrace width.

For corner fronts, Blender supplies the points and angles of adjacent
segments. Sculta uses the bisector for the slab's outer edge and balustrade.
`side_returns` can force both side returns. Without it, returns are generated
at free ends.

## Parametric setback

A facade with `setback: {"from":"ground","setback_depth":3}` derives its
path from the previously declared `ground` facade. Sculta calculates the
inward offset, bisector joins and terrace slab. `thickness`, `guard`,
`parapet` and `side_returns` control the slab and guards. Side returns
default to off. The upper facade elevation defines the finished terrace
surface. The lower level must end at the slab underside.

For subsequent levels, use `align_to` with the setback facade ID to reuse
the path without creating another slab. Angles derive from points or
adjacency angles supplied by Blender.
