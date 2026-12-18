# Sculta Building

Procedural Roman Umbertine buildings and urban blocks for Blender, powered by Sculta-Pipe.

## Repository

- `sculta_building/` — Blender add-on, including its bundled recipe.
- `pipe/` — source recipe and perimeter generator.
- `docs/` — tutorials and architecture.
- `tmp/` — ignored local examples and generated files.
- `scripts/` — build and packaging tools.
- `tests/` — automated checks.
- `dist/` — installable add-on release ZIP.

## Install

Use Blender 4.2 or newer, Node.js and Sculta CLI. Prepare the pinned CLI with `npx -y sculta-3d@0.4.7 version`, then install `dist/sculta-building-addon.zip` from Blender Preferences. Open the 3D View sidebar with N and select Sculta.

The add-on can locate Sculta 0.4.7 in the npm cache. Alternatively, configure the Node.js and Sculta paths in add-on preferences.

See the [add-on guide](sculta_building/README.md) for generation and LOD workflows.
For a guided English walkthrough of all implemented features, read the
[practical tutorial](docs/tutorial.md) or choose **Open tutorial**
in Blender’s Sculta sidebar. Local examples live in the ignored `tmp/examples/`.

The [branch guide and manual verification workflow](docs/branch-agnostic-face.md)
cover the shared-building editor and tasks 001–006.

The [shared parametric model](docs/proposals/parametric-model.md) describes
the CAD and OSM workflows and their connection to the Sculta generator.

## Develop

```sh
python3 scripts/build.py
python3 -m unittest discover -s tests
node --check sculta_building/compile_jobs.mjs
```

Edit `pipe/building-block.sculta` and `pipe/generate-perimeter.py` as the source of truth. The build copies them into the add-on and creates the release ZIP.

To generate individual recipes and a placement manifest without Blender

```sh
python3 pipe/generate-perimeter.py tmp/examples/example-perimeter.json /tmp/building-block
```

The optional `--sculta` argument accepts a compatible native Sculta executable. Blender assembles the generated GLBs using the script's `assemble` mode.

## Scope

The add-on generates editable meshes, deterministic variations, and baked LODs. Distance-based LOD switching is configured in the target game engine. Manual mesh edits are not automatically reflected in the procedural recipe.

[Sculta](https://github.com/wrong-nebula/sculta) is an external dependency. Check its license before redistributing its components. A license for this repository has yet to be selected by its owner.
