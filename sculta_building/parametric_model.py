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



def section_grids(model, facades, floors, fid, length):
    """Resolve building-level grids once and match their directed spans to floors."""
    try:
        from . import composition_grid as grid
    except ImportError:
        import composition_grid as grid
    bindings = {}
    definitions = model.get("composition_grids", [])
    indexed = index_by_id(definitions, "composition grid")
    for gid, definition in indexed.items():
        target = definition.get("facade_id")
        if target not in facades:
            raise ValueError(f"Grid {gid}: unknown facade {target}")
        if target != fid:
            continue
        try:
            start = number(definition.get("start"), "grid start")
            end = number(definition.get("end"), "grid end")
            if start < -1e-6 or end > length+1e-6 or end <= start:
                raise ValueError("invalid directed span")
            for other_start, other_end, *_ in bindings.values():
                if min(end, other_end)-max(start, other_start) > 1e-6:
                    raise ValueError("duplicate or overlapping binding")
            layout = definition.get("layout", {})
            details = {d["floor_id"]: d for d in facades[fid].get("floor_details", [])}
            ground = details.get(next(iter(floors)), {}).get("sections", [])
            matches = [s for s in ground if abs(s["start"]-start) <= 1e-6 and abs(s["end"]-end) <= 1e-6]
            if len(matches) != 1:
                raise ValueError(f"no unique matching section on floor {next(iter(floors))}")
            anchors = [o for o in matches[0].get("openings", []) if "center" in o]
            spec = grid.grid_spec(end-start, layout, anchors)
            bindings[gid] = (start, end, layout, spec)
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"Facade {fid}, grid {gid}: {exc}") from exc
    for gid, (start, end, _, _) in bindings.items():
        for floor_id in floors:
            details = [d for d in facades[fid].get("floor_details", []) if d.get("floor_id") == floor_id]
            sections = details[0].get("sections", []) if details else []
            matches = [s for s in sections if abs(s["start"]-start) <= 1e-6 and abs(s["end"]-end) <= 1e-6]
            if len(matches) != 1:
                raise ValueError(f"Facade {fid}, grid {gid}, floor {floor_id}: no unique matching section")
    return bindings

def cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def validate_perimeter(points, sides):
    ring = list(sides.values())
    if len(ring) < 3:
        raise ValueError("perimeter sides: at least three required")
    vertex_ids = []
    for side, following in zip(ring, ring[1:] + ring[:1]):
        sid = side["id"]
        a, b = side.get("from"), side.get("to")
        if a not in points or b not in points or b != following.get("from"):
            raise ValueError(f"side {sid}: perimeter must be a closed ring of known vertices")
        if math.dist(points[a], points[b]) <= .2:
            raise ValueError(f"side {sid}: zero or too short length")
        vertex_ids.append(a)
    xy = [points[v] for v in vertex_ids]
    if len(set(vertex_ids)) != len(xy) or len(set(xy)) != len(xy):
        raise ValueError("perimeter vertices: repeated coordinates or IDs")
    n = len(xy)
    for i in range(n):
        a, b = xy[i], xy[(i+1) % n]
        for j in range(i+1, n):
            if j == i+1 or (i == 0 and j == n-1):
                continue
            c, d = xy[j], xy[(j+1) % n]
            if (max(min(a[0], b[0]), min(c[0], d[0])) <= min(max(a[0], b[0]), max(c[0], d[0]))
                    and max(min(a[1], b[1]), min(c[1], d[1])) <= min(max(a[1], b[1]), max(c[1], d[1]))
                    and cross(a, b, c)*cross(a, b, d) <= 0
                    and cross(c, d, a)*cross(c, d, b) <= 0):
                raise ValueError(f"perimeter sides {ring[i]['id']}, {ring[j]['id']}: intersection")
    for i, a in enumerate(xy):
        b = xy[(i+1) % n]
        if any(cross(a, b, c) <= 1e-8 for j, c in enumerate(xy)
               if j not in (i, (i+1) % n)):
            raise ValueError(f"perimeter side {ring[i]['id']}: requires strictly convex counterclockwise ring")
    return ring


def validate_coverage(facades, sides, corners, complete):
    by_side = {}
    for fid, facade in facades.items():
        sid = facade.get("side_id")
        if sid is None and not complete:
            continue
        if sid not in sides:
            raise ValueError(f"Facade {fid}: Unknown side ID {sid}")
        if sid in by_side:
            raise ValueError(f"Facade {fid}: duplicate side {sid}")
        by_side[sid] = fid
    if complete and set(by_side) != set(sides):
        raise ValueError(f"facade coverage: missing sides {sorted(set(sides)-set(by_side))}")
    seen = set()
    for i, corner in enumerate(corners):
        incoming, outgoing = corner.get("incoming_facade_id"), corner.get("outgoing_facade_id")
        if incoming not in facades or outgoing not in facades:
            raise ValueError(f"corner {i}: unknown facade {incoming}, {outgoing}")
        ins = sides.get(facades[incoming].get("side_id"))
        outs = sides.get(facades[outgoing].get("side_id"))
        if not ins or not outs or ins["to"] != outs["from"]:
            raise ValueError(f"corner {i}: facades must share the directed vertex")
        vertex = ins["to"]
        if vertex in seen:
            raise ValueError(f"corner {i}: duplicate join at {vertex}")
        seen.add(vertex)
    if complete and seen != {s["from"] for s in sides.values()}:
        raise ValueError(f"corners: missing joins at {sorted({s['from'] for s in sides.values()}-seen)}")


def translate(model, *, complete=True):
    """Resolve and validate before generation. Set complete=False for partial fronts."""
    try:
        return _translate(model, complete=complete)
    except (KeyError, TypeError, IndexError, AttributeError, OverflowError) as exc:
        raise ValueError(f"Invalid building field: {exc}") from exc


def _translate(model, *, complete):
    """Validate a versioned building and return facade.generate-compatible configs."""
    if type(model.get("schema_version")) is not int or model["schema_version"] != 1:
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
        h = number(floor.get("height"), f"floor {fid} height")
        if h <= .2:
            raise ValueError(f"floor {fid} height must exceed 0.2")
        elevations[fid] = (z, h)
        z = number(z + h, f"floor {fid} top")
    building_top = z

    try:
        from . import facade as engine
    except ImportError:
        import facade as engine
    perimeter = model.get("perimeter", {})
    vertices = perimeter.get("vertices", {})
    points = {}
    for key, xy in vertices.items():
        if not isinstance(key, str) or not key:
            raise ValueError(f"vertex ID required: {key}")
        if len(xy) != 2:
            raise ValueError("Vertices require XY coordinates")
        points[key] = tuple(number(v, f"vertex {key} coordinate") for v in xy)
    sides = index_by_id(perimeter.get("sides", []), "side")
    ring = validate_perimeter(points, sides) if complete or sides else []
    facades = index_by_id(model.get("facades", []), "facade")
    validate_coverage(facades, sides, model.get("corners", []), complete)
    roof = model.get("roof_terrace")
    roof_owner = None
    if roof is not None:
        if not ring or len(facades) != len(ring) or {f.get("side_id") for f in facades.values()} != set(sides):
            raise ValueError("A roof terrace requires one facade per perimeter side")
        roof_owner = next(iter(facades))
    result = {}
    for fid, facade in facades.items():
        try:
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
            if facade.get("style", "roman-umbertine") not in engine.STYLES:
                raise ValueError("style: unknown facade style")
            config = {"style": facade.get("style", "roman-umbertine"),
                      "wall_thickness": facade.get("wall_thickness", .45), "facades": []}
            for color in ("wall_color", "trim_color"):
                if color in facade:
                    config[color] = copy.deepcopy(facade[color])
            if number(config["wall_thickness"], "wall thickness") <= 0:
                raise ValueError("Wall thickness must be positive")
            bindings = section_grids(model, facades, floors, fid, length) if model.get("composition_grids") else {}
            if bindings:
                config["axis_grids"] = {gid: copy.deepcopy(b[3]) for gid, b in bindings.items()}
            details = {}
            for detail in facade.get("floor_details", []):
                key = detail.get("floor_id")
                if key not in floors or key in details:
                    raise ValueError(f"floor_id {key}: unknown or duplicate floor reference")
                details[key] = detail
            for level, floor_id in enumerate(floors):
                z, h = elevations[floor_id]
                detail = details.get(floor_id, {})
                if detail.get("boundary_cornice") is not None:
                    try:
                        engine.validate_boundary_cornice(detail, h)
                    except (ValueError, TypeError, KeyError) as exc:
                        raise ValueError(f"floor {floor_id}, boundary_cornice: {exc}") from exc
                sections = detail.get("sections", [])
                index_by_id(sections, "section")
                if any(k in detail for k in ("align_to", "setback", "lengths", "start", "bearing", "corners")):
                    raise ValueError(f"floor {floor_id}: path geometry must come from the facade side")
                if "roof_terrace" in detail:
                    raise ValueError(f"floor {floor_id}: roof_terrace belongs to the building")
                if "height" in detail or "z" in detail or "level" in detail:
                    raise ValueError(f"floor {floor_id}: elevations and heights must come from shared floors")
                path = {k: copy.deepcopy(v) for k, v in detail.items()
                        if k not in ("floor_id", "sections")}
                path.update(id=f"{fid}:{floor_id}", level=level, z=z, height=h)
                if roof is not None and level == len(floors)-1:
                    if "boundary_cornice" not in path:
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
                            raise ValueError(f"floor {floor_id}, section {section.get('id')}: start/end must cover the facade in order")
                        positions.append(end)
                        seg = {k: copy.deepcopy(v) for k, v in section.items()
                               if k not in ("id", "start", "end")}
                        try:
                            engine.validate_finishes(seg, detail, h, end-start, level == 0)
                        except (ValueError, TypeError, KeyError) as exc:
                            raise ValueError(f"floor {floor_id}, section {section['id']}: {exc}") from exc
                        grid_id = next((gid for gid, (lo, hi, _, _) in bindings.items()
                                        if abs(start-lo) <= 1e-6 and abs(end-hi) <= 1e-6), None)
                        if grid_id is None and "axis_grid" in seg:
                            raise ValueError(f"Facade {fid}, floor {floor_id}: unbound or unknown grid {seg['axis_grid']}")
                        if grid_id is not None:
                            try:
                                from . import composition_grid as grid
                            except ImportError:
                                import composition_grid as grid
                            _, _, layout, spec = bindings[grid_id]
                            try:
                                if "axis_grid" in seg and seg["axis_grid"] != grid_id:
                                    raise ValueError("conflicting axis grid reference")
                                for owner in (seg, seg.get("composition", {})):
                                    if "bays" in owner and owner["bays"] != spec["bays"]:
                                        raise ValueError("bay count differs from shared grid")
                                if "openings" in seg:
                                    bound = grid.bind_openings(seg["openings"], spec, end-start, layout)
                                    # Validate actual snapped coordinates with the ordinary section checks.
                                    seg["openings"] = [{**o, "center": spec["positions"][o["axis"]]} for o in bound]
                                seg["axis_grid"] = grid_id
                                seg.pop("bays", None)
                                if "composition" in seg:
                                    seg["composition"].pop("bays", None)
                            except (ValueError, KeyError, TypeError) as exc:
                                raise ValueError(f"Facade {fid}, grid {grid_id}, floor {floor_id}: {exc}") from exc
                        intervals = []
                        for opening in seg.get("openings", []):
                            c = number(opening["center"], "opening center")
                            w = number(opening["width"], "opening width")
                            oh = number(opening["height"], "opening height")
                            sill = number(opening.get("sill", .65), "opening sill")
                            if w <= 0 or oh <= 0 or sill < 0 or sill + oh > h + 1e-6:
                                context = f"Facade {fid}, grid {grid_id}, floor {floor_id}: " if grid_id else ""
                                raise ValueError(context + "Invalid opening dimensions")
                            if c-w/2 < -1e-6 or c+w/2 > end-start+1e-6:
                                raise ValueError(f"floor {floor_id}, section {section['id']}: opening crosses section boundary")
                            intervals.append((c-w/2, c+w/2, sill, sill+oh))
                        if any(min(a[1], b[1])-max(a[0], b[0]) > 1e-6
                               and min(a[3], b[3])-max(a[2], b[2]) > 1e-6
                               for i, a in enumerate(intervals) for b in intervals[i+1:]):
                            raise ValueError(f"floor {floor_id}, section {section['id']}: Overlapping openings")
                        if grid_id is not None:
                            for opening in seg.get("openings", []):
                                opening.pop("center", None)
                        segments[str(i)] = seg
                    if abs(positions[-1]-length) > 1e-6:
                        raise ValueError(f"floor {floor_id}: section end must cover the entire facade")
                    path["points"] = [[a[0]+(b[0]-a[0])*d/length,
                                       a[1]+(b[1]-a[1])*d/length] for d in positions]
                    path["segments"] = segments
                config["facades"].append(path)
            result[fid] = config
        except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
            raise ValueError(f"Facade {fid}: {exc}") from exc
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
    # Validate every resolved configuration before the first generator call.
    for fid, config in result.items():
        try:
            engine.validate_resolved_facade(config)
        except (ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError) as exc:
            raise ValueError(f"Facade {fid}, resolved contract: {exc}") from exc
    return result


def generate_recipes(model, *, complete=True):
    """Compile each validated facade to Sculta source components, keyed by ID."""
    try:
        from .facade import generate
    except ImportError:
        from facade import generate
    return {fid: generate(config) for fid, config in translate(model, complete=complete).items()}
