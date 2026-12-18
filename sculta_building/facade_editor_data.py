"""Editable single-front configurations. No Blender dependencies."""
import copy
import json
import math


def split_floors(config):
    """Return a lossless draft for a straight or bent front with explicit levels."""
    config = copy.deepcopy(config)
    paths = config.get("facades", [])
    if not paths or config.get("connections"):
        raise ValueError("The editor requires one front with no external connections.")
    storeys = config.get("storeys")
    if storeys:
        heights = storeys.get("heights")
        if heights is None:
            heights = [storeys["ground_height"]] + [storeys["upper_height"]] * max(
                (p["level"] for p in paths), default=0)
        for path in paths:
            level = path["level"]
            path["z"] = storeys.get("base_z", 0) + sum(heights[:level])
            path["height"] = heights[level]
        config.pop("storeys")
    if any("points" not in p or "z" not in p or "height" not in p
           or "align_to" in p or "setback" in p for p in paths):
        raise ValueError("This front uses path references. Convert it to explicit points first.")
    if any(p["points"] != paths[0]["points"] for p in paths):
        raise ValueError("The editor currently supports floors on the same path.")
    paths.sort(key=lambda p: p["z"])
    if any(abs(a["z"] + a["height"] - b["z"]) > .001 for a, b in zip(paths, paths[1:])):
        raise ValueError("The editor requires contiguous floors.")
    config.pop("facades")
    return config, paths


def join_floors(header, paths):
    if not paths:
        raise ValueError("At least one floor is required.")
    result = copy.deepcopy(header)
    result["facades"] = []
    z = paths[0]["z"]
    for level, path in enumerate(paths):
        path = copy.deepcopy(path)
        height = path["height"]
        if not math.isfinite(height) or height <= .2:
            raise ValueError("Floor height must exceed 0.2 m.")
        path.update(z=z, level=level)
        result["facades"].append(path)
        z += height
    return result


def door_values(path):
    openings = path.get("segments", {}).get("0", {}).get("openings", [])
    door = next((o for o in openings if o.get("kind") == "door"), {})
    return (bool(door), door.get("center", 0.0), door.get("width", 2.0),
            door.get("height", min(3.0, path["height"] * .8)),
            door.get("shape", "round_arch"))


def update_door(path, values):
    """Edit the first section's first door, retaining other section parameters."""
    path = copy.deepcopy(path)
    original = door_values(path)
    enabled, center, width, height, shape = values
    if not enabled and not original[0]:
        return path
    if (enabled == original[0] and shape == original[4]
            and all(abs(a - b) < 1e-5 for a, b in zip(values[1:4], original[1:4]))):
        return path
    points = path["points"]
    length = math.dist(points[0], points[1])
    seg = path.setdefault("segments", {}).setdefault("0", {})
    openings = copy.deepcopy(seg.get("openings", []))
    if "openings" not in seg:
        layout = seg.get("composition", {})
        bays = seg.get("bays", layout.get("bays", 0))
        if seg.get("axis_grid"):
            raise ValueError("Door editing on shared axis grids is not yet supported.")
        if bays:
            spacing = length / (bays + 1)
            for i in range(bays):
                openings.append({"center": spacing * (i + 1), "width": min(1.4, spacing * .55),
                                 "height": min(2.2, path["height"] * .65),
                                 "sill": path["height"] * .18,
                                 "shape": layout.get("shape", "rectangular"),
                                 "decoration": layout.get("decoration", "none"),
                                 "shutters": layout.get("shutters", False)})
        for key in ("composition", "bays", "axis_grid"):
            seg.pop(key, None)
    index = next((i for i, o in enumerate(openings) if o.get("kind") == "door"), None)
    previous = openings.pop(index) if index is not None else {}
    if enabled:
        if not (width > 0 and height > 0 and center - width / 2 >= 0
                and center + width / 2 <= length and height + .1 <= path["height"]):
            raise ValueError("Door must fit inside the first section and floor.")
        # Replace the nearest window when inserting a door into an automatic layout.
        if index is None and openings:
            nearest = min(range(len(openings)), key=lambda i: abs(openings[i]["center"] - center))
            openings.pop(nearest)
        for opening in openings:
            if abs(opening["center"] - center) < (opening["width"] + width) / 2:
                raise ValueError("Door overlaps another opening.")
        openings.append({**previous, "kind": "door", "center": center, "width": width,
                         "height": height, "sill": previous.get("sill", .1), "shape": shape})
    seg["openings"] = sorted(openings, key=lambda o: o["center"])
    return path
