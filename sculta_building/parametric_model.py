"""Version 1 building model and translation to the Sculta facade contract.

Coordinates are local metres. Translation returns one independent contract per
facade, keyed by its persistent ID. Input data is never modified.
"""
import copy
import math


def number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    return value


def index_by_id(items, label):
    result = {}
    for item in items:
        key = item.get("id")
        if not isinstance(key, str) or not key or key in result:
            raise ValueError(f"Invalid or duplicate {label} ID: {key}")
        result[key] = item
    return result


def translate(model):
    """Validate a versioned building and return facade.generate-compatible configs."""
    if model.get("schema_version") != 1:
        raise ValueError("Unsupported model version")
    if not isinstance(model.get("id"), str) or not model["id"]:
        raise ValueError("Building ID required")
    base = number(model.get("base_z", 0), "base_z")
    floors = index_by_id(model.get("floors", []), "floor")
    if not floors:
        raise ValueError("At least one floor required")
    elevations = {}
    z = base
    for fid, floor in floors.items():
        h = number(floor["height"], "floor height")
        if h <= .2:
            raise ValueError("Floor height must exceed 0.2")
        elevations[fid] = (z, h)
        z += h
    building_top = z

    perimeter = model.get("perimeter", {})
    vertices = perimeter.get("vertices", {})
    points = {}
    for key, xy in vertices.items():
        if len(xy) != 2:
            raise ValueError("Vertices require XY coordinates")
        points[key] = tuple(number(v, "coordinate") for v in xy)
    sides = index_by_id(perimeter.get("sides", []), "side")
    ring = list(sides.values())
    if ring:
        for a, b in zip(ring, ring[1:] + ring[:1]):
            if a["to"] != b["from"] or a["from"] not in points or a["to"] not in points:
                raise ValueError("Sides must form a closed ring")
            if math.dist(points[a["from"]], points[a["to"]]) <= .2:
                raise ValueError("Side is too short")
        area = sum(points[s["from"]][0]*points[s["to"]][1] -
                   points[s["to"]][0]*points[s["from"]][1] for s in ring)
        if area <= 0:
            raise ValueError("Perimeter must be counterclockwise")
    facades = index_by_id(model.get("facades", []), "facade")
    roof = model.get("roof_terrace")
    roof_owner = None
    if roof:
        if not ring or len(facades) != len(ring) or {f.get("side_id") for f in facades.values()} != set(sides):
            raise ValueError("A roof terrace requires one facade per perimeter side")
        roof_owner = next(iter(facades))
    result = {}
    for fid, facade in facades.items():
        side = sides.get(facade.get("side_id"))
        if "side_id" in facade and side is None:
            raise ValueError("Unknown side ID")
        if side:
            a, b = points[side["from"]], points[side["to"]]
        else:
            a, b = [tuple(number(v, "coordinate") for v in p) for p in facade["points"]]
            if len(a) != 2 or len(b) != 2:
                raise ValueError("Facade points require XY coordinates")
        length = math.dist(a, b)
        if length <= .2:
            raise ValueError("Facade is too short")
        config = {"style": facade.get("style", "roman-umbertine"),
                  "wall_thickness": facade.get("wall_thickness", .45), "facades": []}
        if number(config["wall_thickness"], "wall thickness") <= 0:
            raise ValueError("Wall thickness must be positive")
        details = {}
        for detail in facade.get("floor_details", []):
            key = detail["floor_id"]
            if key not in floors or key in details:
                raise ValueError("Unknown or duplicate floor reference")
            details[key] = detail
        for level, floor_id in enumerate(floors):
            z, h = elevations[floor_id]
            detail = details.get(floor_id, {})
            sections = detail.get("sections", [])
            index_by_id(sections, "section")
            path = {k: copy.deepcopy(v) for k, v in detail.items()
                    if k not in ("floor_id", "sections")}
            path.update(id=f"{fid}:{floor_id}", level=level, z=z, height=h)
            if roof and level == len(floors)-1:
                path["classic_cornice"] = True
                path["roof_terrace"] = copy.deepcopy(roof)
                path["roof_terrace"].setdefault("thickness", config["wall_thickness"])
                path["roof_terrace"].pop("footprint", None)
                if fid == roof_owner:
                    path["roof_terrace"]["footprint"] = [list(points[s["from"]]) for s in ring]
            if not sections:
                path.update(points=[list(a), list(b)], segments={"0": {"openings": []}})
            else:
                positions = [0.0]
                segments = {}
                for i, section in enumerate(sections):
                    start = number(section["start"], "section start")
                    end = number(section["end"], "section end")
                    if abs(start - positions[-1]) > 1e-6 or end <= start or end > length + 1e-6:
                        raise ValueError("Sections must cover the facade in order")
                    positions.append(end)
                    seg = {k: copy.deepcopy(v) for k, v in section.items()
                           if k not in ("id", "start", "end")}
                    intervals = []
                    for opening in seg.get("openings", []):
                        c = number(opening["center"], "opening center")
                        w = number(opening["width"], "opening width")
                        oh = number(opening["height"], "opening height")
                        sill = number(opening.get("sill", .65), "opening sill")
                        if w <= 0 or oh <= 0 or sill < 0 or sill + oh > h + 1e-6:
                            raise ValueError("Invalid opening dimensions")
                        if c-w/2 < -1e-6 or c+w/2 > end-start+1e-6:
                            raise ValueError("Opening crosses section boundary")
                        intervals.append((c-w/2, c+w/2))
                    intervals.sort()
                    if any(x[1] > y[0]+1e-6 for x, y in zip(intervals, intervals[1:])):
                        raise ValueError("Overlapping openings")
                    segments[str(i)] = seg
                if abs(positions[-1]-length) > 1e-6:
                    raise ValueError("Sections must cover the entire facade")
                path["points"] = [[a[0]+(b[0]-a[0])*d/length,
                                   a[1]+(b[1]-a[1])*d/length] for d in positions]
                path["segments"] = segments
            config["facades"].append(path)
        result[fid] = config
    for corner in model.get("corners", []):
        incoming = facades.get(corner["incoming_facade_id"])
        outgoing = facades.get(corner["outgoing_facade_id"])
        if not incoming or not outgoing:
            raise ValueError("Unknown corner facade")
        ins, outs = sides.get(incoming.get("side_id")), sides.get(outgoing.get("side_id"))
        if not ins or not outs or ins["to"] != outs["from"]:
            raise ValueError("Corner facades must share the directed vertex")
        a, b = points[ins["from"]], points[ins["to"]]
        c = points[outs["to"]]
        u, v = (b[0]-a[0], b[1]-a[1]), (c[0]-b[0], c[1]-b[1])
        turn = math.atan2(u[0]*v[1]-u[1]*v[0], u[0]*v[0]+u[1]*v[1])
        if not 0 < turn < math.pi:
            raise ValueError("Only convex facade corners are currently supported")
        angle = math.degrees(math.pi-turn)
        for path in result[incoming["id"]]["facades"]:
            path.setdefault("neighbors", {})["end"] = {"angle": angle, "length": math.dist(b, c), "height": building_top}
        for path in result[outgoing["id"]]["facades"]:
            path.setdefault("neighbors", {})["start"] = {"angle": angle, "length": math.dist(a, b), "height": building_top}
    return result


def generate_recipes(model):
    """Compile each validated facade to Sculta source components, keyed by ID."""
    try:
        from .facade import generate
    except ImportError:
        from facade import generate
    return {fid: generate(config) for fid, config in translate(model).items()}
