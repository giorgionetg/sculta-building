"""Scoped edits for the shared-building draft. No Blender dependencies."""
import copy
import json
from pathlib import Path


def finish_preset(name):
    if name == "smooth":
        return [{"z": 0, "profile": "smooth", "color": [.86, .79, .67],
                 "projection": .036}]
    if name == "bossed":
        return [{"z": 0, "profile": "bossed", "color": [.86, .79, .67],
                 "projection": .09, "course_height": .42,
                 "block_widths": [1.21], "joint": .025}]
    raise ValueError("Unknown finish preset.")


def cornice_preset(kind):
    if kind == "band":
        profiles = [{"offset": -.21, "height": .14, "projection": .093},
                    {"offset": -.07, "height": .14, "projection": .16}]
    elif kind == "crown":
        profiles = [{"offset": -.255, "height": .15, "projection": .19},
                    {"offset": -.105, "height": .175, "projection": .53},
                    {"offset": .07, "height": .195, "projection": .68}]
    else:
        raise ValueError("Unknown cornice preset.")
    return {"kind": kind, "profiles": profiles, "dentils": False, "brackets": False}


def targets(model, facade_index, floor_index, section_index, scope):
    fronts = model["facades"]
    if not 0 <= facade_index < len(fronts):
        raise ValueError("Select an existing facade.")
    if not 0 <= floor_index < len(model["floors"]):
        raise ValueError("Select an existing floor.")
    front = fronts[facade_index]
    ids = [f["id"] for f in model["floors"]]
    selected = ids[floor_index]
    if scope not in ("FACADE", "FLOOR", "SECTION"):
        raise ValueError("Unknown scope.")
    result = []
    for fid in ids if scope == "FACADE" else [selected]:
        detail = next((d for d in front.get("floor_details", []) if d["floor_id"] == fid), None)
        if detail is None or not detail.get("sections"):
            raise ValueError(f"{front['id']} / {fid} has no editable sections.")
        sections = detail["sections"]
        if scope == "SECTION":
            if not 0 <= section_index < len(sections):
                raise ValueError("Select an existing section.")
            sections = [sections[section_index]]
        result.append((detail, sections))
    return result


def apply_edit(model, selection, finishes=None, cornice=None, change_cornice=False):
    """Return a new draft. Explicit scopes replace only finish lists and top cornices."""
    facade_index, floor_index, section_index, scope = selection
    if change_cornice and scope == "SECTION":
        raise ValueError("A cornice belongs to the whole floor boundary.")
    if finishes is not None and not isinstance(finishes, list):
        raise ValueError("Finishes must be a list.")
    if change_cornice and cornice is not None and not isinstance(cornice, dict):
        raise ValueError("Cornice must be an object.")
    draft = copy.deepcopy(model)
    for detail, sections in targets(draft, *selection):
        if finishes is not None:
            # Explicit section values take precedence over inherited floor values.
            if scope != "SECTION":
                detail.pop("finishes", None)
            for section in sections:
                section["finishes"] = copy.deepcopy(finishes)
        if change_cornice:
            if detail.get("transition") is not None:
                raise ValueError(f"{detail['floor_id']}: edit the existing transition before replacing the cornice.")
            detail.pop("classic_cornice", None)
            if cornice is None:
                detail.pop("boundary_cornice", None)
                detail["classic_cornice"] = False
            else:
                detail["boundary_cornice"] = copy.deepcopy(cornice)
    return draft


def comparison(variant):
    model = json.loads(Path(__file__).with_name("shared_comparison.json").read_text())
    if variant == "bossed":
        model["facades"][0]["floor_details"][1]["sections"][0]["finishes"] = finish_preset("bossed")
    elif variant != "smooth":
        raise ValueError("Unknown comparison variant.")
    return model
