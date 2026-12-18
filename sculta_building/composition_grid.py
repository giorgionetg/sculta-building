"""Style-independent vertical axis planning for a single facade."""
import copy
import math

DEFAULTS = {
    "mode": "auto", "preferred_spacing": 3.4, "edge_margin": 0.8,
    "min_pier": 0.65, "min_width": 1.1, "max_width": 2.4,
}


def plan_axes(length, options=None, ground_openings=()):
    """Return axis distances from the front start, in meters.

    Existing ground openings can anchor the automatic grid. Their actual widths
    are checked independently of the default window width limits.
    """
    opt = {**DEFAULTS, **(options or {})}
    if not math.isfinite(length) or length <= 0:
        raise ValueError("Facade length must be positive.")
    margin, pier = opt["edge_margin"], opt["min_pier"]
    lo, hi, spacing = opt["min_width"], opt["max_width"], opt["preferred_spacing"]
    if not all(math.isfinite(v) for v in (margin, pier, lo, hi, spacing)):
        raise ValueError("Grid dimensions must be finite.")
    if margin < 0 or pier < 0 or lo <= 0 or hi < lo or spacing <= 0:
        raise ValueError("Invalid grid dimensions.")
    mode = opt["mode"]
    if mode not in ("auto", "count", "manual"):
        raise ValueError("Unknown grid mode.")
    usable = length - 2*margin
    capacity = math.floor((usable+pier)/(lo+pier))
    if capacity < 1:
        raise ValueError("Facade is too short for the minimum opening and margins.")
    openings = list(ground_openings)

    def validate(xs, widths):
        if not xs or len(xs) != len(widths):
            raise ValueError("Provide at least one axis.")
        if any(not math.isfinite(x) or not math.isfinite(w) or w <= 0
               for x, w in zip(xs, widths)):
            raise ValueError("Invalid axis or opening width.")
        if xs[0]-widths[0]/2 < margin-1e-6 or xs[-1]+widths[-1]/2 > length-margin+1e-6:
            raise ValueError("An opening crosses the corner margin.")
        if any(b-a < (wa+wb)/2+pier-1e-6
               for a, b, wa, wb in zip(xs, xs[1:], widths, widths[1:])):
            raise ValueError("Openings violate the minimum pier width.")
        return xs

    if mode == "manual":
        xs = list(opt.get("positions", []))
        return validate(xs, [lo]*len(xs))
    if mode == "auto" and openings and opt.get("preserve_ground", True):
        ordered = sorted(openings, key=lambda o: o["center"])
        xs = [o["center"] for o in ordered]
        widths = [o["width"] for o in ordered]
        return validate(xs, widths)
    if mode == "count":
        n = opt.get("count")
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= capacity:
            raise ValueError(f"Requested axis count exceeds the available space (maximum {capacity}).")
    else:
        n = min(capacity, max(1, round(usable/spacing)))
        # A centered entrance is easier to retain on an odd grid.
        if any(o.get("kind") == "door" and abs(o["center"]-length/2) < .01
               for o in openings) and n % 2 == 0:
            n = n+1 if n+1 <= capacity else max(1, n-1)
    xs = [margin + (j+.5)*usable/n for j in range(n)]
    width = min(hi, usable/n if n == 1 else usable/n-pier)
    if width < lo and n > 1:
        # Near capacity, use the full available span between the end openings.
        width = lo
        step = (usable-width)/(n-1)
        xs = [margin+width/2+j*step for j in range(n)]
    return validate(xs, [width]*n)


def resolve_grid(config):
    """Expand an opt-in composition grid into the existing Sculta contract.

    Resolve before splitting floors for compilation. The original config remains
    editable and is never mutated.
    """
    if "composition_grid" not in config:
        return config
    result = copy.deepcopy(config)
    opt = result.pop("composition_grid")
    paths = result.get("facades", [])
    if not paths or any("points" not in p or len(p["points"]) != 2 for p in paths):
        raise ValueError("Composition grid currently requires one explicit straight front.")
    points = paths[0]["points"]
    if any(p["points"] != points for p in paths):
        raise ValueError("Composition grid requires the same front on every floor.")
    length = math.dist(*points)
    ground = min(paths, key=lambda p: p.get("level", p.get("z", 0)))
    ground_ops = ground.get("segments", {}).get("0", {}).get("openings", [])
    xs = plan_axes(length, opt, ground_ops)
    grids = result.setdefault("axis_grids", {})
    name = "composition"
    if name in grids:
        raise ValueError("Reserved axis grid name: composition")
    margin = opt.get("edge_margin", DEFAULTS["edge_margin"])
    pier = opt.get("min_pier", DEFAULTS["min_pier"])
    limits = [min(opt.get("max_width", DEFAULTS["max_width"]),
                  2*(x-margin), 2*(length-margin-x),
                  xs[i]-xs[i-1]-pier if i else float("inf"),
                  xs[i+1]-x-pier if i+1 < len(xs) else float("inf"))
              for i, x in enumerate(xs)]
    grids[name] = {"bays": len(xs), "positions": xs, "width_limits": limits,
                   "min_width": opt.get("min_width", DEFAULTS["min_width"])}
    for path in paths:
        seg = path.setdefault("segments", {}).setdefault("0", {})
        if len(path.get("segments", {})) != 1:
            raise ValueError("Composition grid requires a single section per front.")
        seg["axis_grid"] = name
        seg.pop("bays", None)
        if "composition" in seg:
            seg["composition"].pop("bays", None)
        if "openings" in seg:
            used = set()
            occupied = []
            for opening in seg["openings"]:
                if "center" in opening:
                    axis = min(range(len(xs)), key=lambda j: abs(xs[j]-opening["center"]))
                    if abs(xs[axis]-opening["center"]) > opt.get("snap_tolerance", .01) and not opt.get("snap_explicit", False):
                        raise ValueError("An explicit opening is off-grid. Enable snapping or adjust the axes.")
                    opening.pop("center")
                    opening["axis"] = axis
                axis = opening.get("axis")
                if not isinstance(axis, int) or not 0 <= axis < len(xs) or axis in used:
                    raise ValueError("Invalid or duplicate opening axis.")
                used.add(axis)
                w = opening["width"]
                occupied.append((xs[axis], w))
                if xs[axis]-w/2 < margin-1e-6 or xs[axis]+w/2 > length-margin+1e-6:
                    raise ValueError("An explicit opening crosses the corner margin.")
            occupied.sort()
            if any(b-a < (wa+wb)/2+pier-1e-6
                   for (a, wa), (b, wb) in zip(occupied, occupied[1:])):
                raise ValueError("Explicit openings violate the minimum pier width.")
        if "basement" in path:
            path["basement"]["bays"] = len(xs)
    return result
