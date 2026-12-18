"""Build matching Sculta front configurations from a shared convex footprint."""
import copy
import math


def connected_configs(points, template, main_front=0):
    """Return one configuration per edge, with exact adjacent-edge miters.

    The template is a single straight front with contiguous explicit floors.
    All coordinates and elevations are in meters in the same coordinate system.
    """
    points = [tuple(p) for p in points]
    if len(points) < 3 or len(set(points)) != len(points):
        raise ValueError("Provide a closed footprint without repeating the first point.")
    lengths = [math.dist(p, points[(i+1) % len(points)]) for i, p in enumerate(points)]
    if min(lengths) <= .2:
        raise ValueError("Footprint edges must exceed 0.2 m.")
    area = sum(p[0]*points[(i+1) % len(points)][1] -
               points[(i+1) % len(points)][0]*p[1] for i, p in enumerate(points))
    if area <= 0:
        raise ValueError("Provide a counterclockwise footprint.")
    angles = []
    for i, p in enumerate(points):
        a, b = points[i-1], points[(i+1) % len(points)]
        u, v = (p[0]-a[0], p[1]-a[1]), (b[0]-p[0], b[1]-p[1])
        turn = math.atan2(u[0]*v[1]-u[1]*v[0], u[0]*v[0]+u[1]*v[1])
        if not 0 < turn < math.pi:
            raise ValueError("This connector currently requires a strictly convex footprint.")
        angles.append(180-math.degrees(turn))
    paths = template["facades"]
    if not paths or any(len(p.get("points", [])) != 2 for p in paths):
        raise ValueError("Use a straight-front template with explicit floor coordinates.")
    old_length = math.dist(*paths[0]["points"])
    top = max(p["z"]+p["height"] for p in paths)
    if old_length <= .2:
        raise ValueError("Template front is too short.")
    configs = []
    for i, a in enumerate(points):
        config = copy.deepcopy(template)
        ratio = lengths[i] / old_length
        for level, path in enumerate(config["facades"]):
            path["id"] = f"front-{i}-floor-{level}"
            path["points"] = [list(a), list(points[(i+1) % len(points)])]
            path["neighbors"] = {
                "start": {"angle": angles[i], "length": lengths[i-1], "height": top},
                "end": {"angle": angles[(i+1) % len(points)],
                        "length": lengths[(i+1) % len(points)], "height": top}}
            path.setdefault("corner_quoins", {"ends": True, "course_height": .48,
                            "long": .95, "short": .55, "projection": .13,
                            "joint": .025, "color": [.84, .72, .54]})
            for segment in path.get("segments", {}).values():
                layout = segment.get("composition")
                if layout and "bays" in layout:
                    layout["bays"] = max(2, round(layout["bays"] * ratio))
                if i != main_front and "openings" in segment:
                    # Match the upper-floor rhythm on the secondary fronts.
                    upper = next((p.get("segments", {}).get("0", {}).get("composition", {})
                                  for p in paths if p.get("segments", {}).get("0", {}).get("composition")), {})
                    count = max(2, round(upper.get("bays", 7) * ratio))
                    segment.pop("openings")
                    segment["composition"] = {"bays": count, "shape": "rectangular", "shutters": False}
                for opening in segment.get("openings", []):
                    if "center" in opening:
                        opening["center"] *= ratio
                    if "width" in opening and opening.get("kind") != "door":
                        opening["width"] *= min(1, ratio)
                    if i != main_front and opening.get("kind") == "door":
                        opening.update(kind="window", width=1.4, height=2.2, sill=.8,
                                       shape="round_arch")
                for zone in segment.get("rustication", []):
                    for key in ("start", "end"):
                        if key in zone:
                            zone[key] *= ratio
            for terrace in path.get("terraces", []):
                terrace["start"] *= ratio
                terrace["end"] *= ratio
            if "basement" in path and "bays" in path["basement"]:
                path["basement"]["bays"] = max(1, round(path["basement"]["bays"]*ratio))
            if "roof_terrace" in path:
                roof = path["roof_terrace"]
                if i == main_front:
                    roof["footprint"] = [list(p) for p in points]
                else:
                    roof.pop("footprint", None)
        if "composition_grid" in config and i != main_front:
            ground = min(config["facades"], key=lambda p: p["z"])
            count = ground["segments"]["0"].get("composition", {}).get("bays")
            if count:
                config["composition_grid"] = {
                    **config["composition_grid"], "mode": "manual",
                    "positions": [(j + .5) * lengths[i] / count for j in range(count)]}
        # Keep long rustication courses within the Sculta macro limit.
        if lengths[i] > 15:
            for path in config["facades"]:
                for segment in path.get("segments", {}).values():
                    zones = segment.get("rustication", [])
                    split = []
                    for zone in zones:
                        if "start" in zone or "end" in zone:
                            split.append(zone)
                            continue
                        period = sum(zone.get("block_widths", [1.45, .75]))
                        if period <= 0:
                            split.append(zone)
                            continue
                        step = max(1, math.floor(8.7 / period)) * period
                        count = math.ceil(lengths[i] / step)
                        if count > 1 and lengths[i] - (count - 1) * step < period:
                            count -= 1
                        for j in range(count):
                            split.append({**copy.deepcopy(zone), "start": j * step,
                                          "end": lengths[i] if j == count-1 else (j+1)*step})
                    if zones:
                        segment["rustication"] = split
        configs.append(config)
    return configs
