"""Whole-building editor. The saved model is authoritative after successful generation."""
import copy
import json
import math
import subprocess
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from bpy.props import (BoolProperty, IntProperty, PointerProperty, FloatProperty,
                       StringProperty, EnumProperty, FloatVectorProperty)

from . import parametric_model, facade, shared_presets

MODEL = "sculta_building_model"
DRAFT = "sculta_building_draft"
CHECKS = (
    "001 Shared floors and perimeter",
    "002 Different sections on one front",
    "003 Corner heights and joins",
    "004 Roof, regeneration and persistence",
    "005 Shared grids across floors",
    "006 Invalid building preserves geometry",
)


def reset_checks(root):
    for index in range(len(CHECKS)):
        root[f"sculta_check_{index}"] = False


def selected_building(context):
    obj = context.active_object
    while obj:
        if MODEL in obj:
            return obj
        obj = obj.parent
    return None


def example():
    return json.loads(Path(__file__).with_name("building_example.json").read_text())


def read_draft(root):
    name = root.get(DRAFT)
    if not name or name not in bpy.data.texts:
        raise ValueError("The building model text is missing. Reload the saved model.")
    return json.loads(bpy.data.texts[name].as_string())


def write_draft(root, model):
    name = root.get(DRAFT)
    text = bpy.data.texts.get(name) if name else None
    if text is None:
        text = bpy.data.texts.new("Sculta building model")
        root[DRAFT] = text.name
    text.use_fake_user = True
    text.clear()
    text.write(json.dumps(model, indent=2, allow_nan=False))


class SCULTA_PG_building_editor(bpy.types.PropertyGroup):
    floor_index: IntProperty(name="Floor index", min=0)
    height: FloatProperty(name="Floor height", min=.21, unit="LENGTH", default=3.8)
    show_inspection: BoolProperty(name="Inspect resolved model", default=False)
    facade_index: IntProperty(name="Facade index", min=0)
    grid_index: IntProperty(name="Grid index", min=0)
    positions: StringProperty(name="Axis positions (m)")
    parapet: FloatProperty(name="Parapet height", min=.01, unit="LENGTH", default=1.2)
    inset: FloatProperty(name="Deck inset", min=.001, unit="LENGTH", default=.4)
    comparison: EnumProperty(name="Comparison", items=[
        ("smooth", "Smooth stone · 009", ""), ("bossed", "Bossed stone · 009", "")])
    scope: EnumProperty(name="Apply to", items=[
        ("SECTION", "Section", ""), ("FLOOR", "Floor on facade", ""),
        ("FACADE", "Entire facade", "")])
    section_index: IntProperty(name="Section index", min=0)
    finish_preset: EnumProperty(name="Finish preset", items=[
        ("smooth", "Smooth stone", ""), ("bossed", "Colored bossed stone", "")])
    profile: EnumProperty(name="Profile", items=[
        (v, v.title(), "") for v in ("smooth", "courses", "staggered", "bossed")])
    finish_color: FloatVectorProperty(name="Stone color", subtype="COLOR", size=3,
                                      min=0, max=1, default=(.86,.79,.67))
    finish_z: FloatProperty(name="Local start Z", min=0, unit="LENGTH")
    use_height: BoolProperty(name="Set height")
    finish_height: FloatProperty(name="Height", min=.001, default=1, unit="LENGTH")
    span_start: StringProperty(name="Start along section", description="Empty uses section start")
    span_end: StringProperty(name="End along section", description="Empty uses section end")
    projection: FloatProperty(name="Projection", min=.001, default=.036, unit="LENGTH")
    course_height: FloatProperty(name="Course height", min=.001, default=.42, unit="LENGTH")
    joint: FloatProperty(name="Joint", min=.001, default=.025, unit="LENGTH")
    widths: StringProperty(name="Block widths", default="[1.21]")
    extra_finishes: StringProperty(name="Additional zones (JSON)", default="[]")
    loaded_zone: StringProperty(options={"HIDDEN"})
    loaded_controls: StringProperty(options={"HIDDEN"})
    edit_finishes: BoolProperty(name="Replace finish zones", default=True)
    clear_finishes: BoolProperty(name="Clear finish zones", default=False)
    edit_cornice: BoolProperty(name="Replace floor cornice", default=False)
    cornice_kind: EnumProperty(name="Cornice", items=[
        ("band", "Band", ""), ("crown", "Crown", ""), ("none", "Remove", "")])
    cornice_profiles: StringProperty(name="Profiles (JSON)")
    dentils: BoolProperty(name="Dentils")
    brackets: BoolProperty(name="Brackets")
    cornice_custom_color: BoolProperty(name="Set cornice color")
    cornice_color: FloatVectorProperty(name="Cornice color", subtype="COLOR", size=3,
                                       min=0, max=1, default=(.86,.79,.67))


def load_finish_fields(settings, zones):
    first = zones[0] if zones else {"profile":"smooth", "z":0, "projection":.036}
    settings.profile = first.get("profile", "smooth")
    settings.finish_color = first.get("color", (.86,.79,.67))
    settings.finish_z = first.get("z", 0)
    settings.use_height = "height" in first
    settings.finish_height = first.get("height", 1)
    settings.span_start = str(first["start"]) if "start" in first else ""
    settings.span_end = str(first["end"]) if "end" in first else ""
    settings.projection = first.get("projection", .09)
    settings.course_height = first.get("course_height", .42)
    settings.joint = first.get("joint", .025)
    settings.widths = json.dumps(first.get("block_widths", [1.45,.75]))
    settings.extra_finishes = json.dumps(zones[1:])
    settings.loaded_zone = json.dumps(first)
    settings.loaded_controls = json.dumps(finish_controls(settings))


def finish_controls(settings):
    zone = {"profile":settings.profile, "z":settings.finish_z,
            "color":list(settings.finish_color), "projection":settings.projection}
    if settings.use_height:
        zone["height"] = settings.finish_height
    for key, value in (("start", settings.span_start), ("end", settings.span_end)):
        if value.strip():
            zone[key] = float(value)
    if settings.profile != "smooth":
        zone.update(course_height=settings.course_height, joint=settings.joint)
    if settings.profile in ("staggered", "bossed"):
        zone["block_widths"] = json.loads(settings.widths)
    return zone


def finish_fields(settings):
    current = finish_controls(settings)
    if settings.loaded_zone and settings.loaded_controls:
        original = json.loads(settings.loaded_zone)
        baseline = json.loads(settings.loaded_controls)
        for key in baseline.keys() | current.keys():
            if baseline.get(key) == current.get(key):
                continue
            if key in current:
                original[key] = current[key]
            else:
                original.pop(key, None)
        zone = original
    else:
        zone = current
    extra = json.loads(settings.extra_finishes)
    if not isinstance(extra, list):
        raise ValueError("Additional zones must be a JSON list.")
    return [zone, *extra]


def load_cornice_fields(settings, cornice):
    settings.cornice_kind = cornice.get("kind", "band") if cornice else "none"
    settings.cornice_profiles = json.dumps(cornice.get("profiles", []) if cornice else [])
    settings.dentils = bool(cornice and cornice.get("dentils"))
    settings.brackets = bool(cornice and cornice.get("brackets"))
    settings.cornice_custom_color = bool(cornice and "color" in cornice)
    if settings.cornice_custom_color:
        settings.cornice_color = cornice["color"]


def selected_detail(model, settings):
    targets = shared_presets.targets(model, settings.facade_index, settings.floor_index,
                                     settings.section_index, "SECTION")
    detail, sections = targets[0]
    return detail, sections[0]


class SCULTA_OT_building_comparison(bpy.types.Operator):
    bl_idname = "sculta.building_comparison"
    bl_label = "Create comparison building"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        model = shared_presets.comparison(context.scene.sculta_shared_editor.comparison)
        return create_building(context, model)


def create_building(context, model):
    model["id"] = "building-" + uuid.uuid4().hex
    root = bpy.data.objects.new("Sculta shared building", None)
    context.collection.objects.link(root)
    root[MODEL] = json.dumps(model)
    reset_checks(root)
    write_draft(root, model)
    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    context.view_layer.objects.active = root
    return {"FINISHED"}


class SCULTA_OT_building_example(bpy.types.Operator):
    bl_idname = "sculta.building_example"
    bl_label = "Create shared building example"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        model = example()
        return create_building(context, model)


class SCULTA_OT_building_finish(bpy.types.Operator):
    bl_idname = "sculta.building_finish"
    bl_label = "Edit shared finishes"
    bl_options = {"REGISTER", "UNDO"}
    action: StringProperty()

    def execute(self, context):
        root = selected_building(context)
        if not root:
            return {"CANCELLED"}
        settings = context.scene.sculta_shared_editor
        try:
            model = read_draft(root)
            if self.action == "PRESET":
                load_finish_fields(settings, shared_presets.finish_preset(settings.finish_preset))
                settings.clear_finishes = False
            elif self.action == "LOAD":
                detail, section = selected_detail(model, settings)
                load_finish_fields(settings, section.get("finishes", detail.get("finishes", [])))
                load_cornice_fields(settings, detail.get("boundary_cornice"))
                settings.clear_finishes = False
            elif self.action == "CORNICE_PRESET":
                load_cornice_fields(settings, shared_presets.cornice_preset(settings.cornice_kind))
            elif self.action == "APPLY":
                zones = None
                if settings.edit_finishes:
                    zones = [] if settings.clear_finishes else finish_fields(settings)
                cornice = None
                change_cornice = settings.edit_cornice and settings.scope != "SECTION"
                if change_cornice and settings.cornice_kind != "none":
                    cornice = {"kind":settings.cornice_kind,
                               "profiles":json.loads(settings.cornice_profiles),
                               "dentils":settings.dentils, "brackets":settings.brackets}
                    if settings.cornice_custom_color:
                        cornice["color"] = list(settings.cornice_color)
                draft = shared_presets.apply_edit(
                    model, (settings.facade_index, settings.floor_index, settings.section_index, settings.scope),
                    zones, cornice, change_cornice)
                write_draft(root, draft)
            else:
                raise ValueError("Unknown finish action.")
        except (ValueError, KeyError, TypeError, IndexError) as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}


class SCULTA_OT_building_draft(bpy.types.Operator):
    bl_idname = "sculta.building_draft"
    bl_label = "Edit building draft"
    bl_options = {"REGISTER", "UNDO"}
    action: StringProperty()

    def execute(self, context):
        root = selected_building(context)
        if not root:
            return {"CANCELLED"}
        try:
            if self.action == "RESET":
                write_draft(root, json.loads(root[MODEL]))
                return {"FINISHED"}
            model = read_draft(root)
            settings = context.scene.sculta_shared_editor
            floors = model["floors"]
            index = min(settings.floor_index, len(floors)-1)
            if self.action == "LOAD_VALUES":
                settings.floor_index = index
                settings.height = floors[index]["height"]
                roof = model.get("roof_terrace", {})
                settings.parapet = roof.get("parapet_height", 1.2)
                settings.inset = roof.get("deck_inset", .4)
                grids = model.get("composition_grids", [])
                if settings.grid_index < len(grids):
                    settings.positions = ", ".join(str(x) for x in grids[settings.grid_index]["layout"].get("positions", []))
                return {"FINISHED"}
            if self.action == "HEIGHT":
                floors[index]["height"] = settings.height
            elif self.action == "ADD":
                new_id = "floor-" + uuid.uuid4().hex
                previous = floors[-1]["id"]
                floors.append({"id": new_id, "height": settings.height})
                for front in model["facades"]:
                    detail = next((d for d in front.get("floor_details", []) if d["floor_id"] == previous), None)
                    if detail:
                        detail = copy.deepcopy(detail)
                        detail["floor_id"] = new_id
                        for section in detail.get("sections", []):
                            section["id"] = "section-" + uuid.uuid4().hex
                        front["floor_details"].append(detail)
                settings.floor_index = len(floors)-1
            elif self.action == "REMOVE":
                fid = floors[index]["id"]
                if len(floors) <= 1:
                    raise ValueError("Keep at least one floor.")
                if index == 0:
                    raise ValueError("Remove upper floors here. Edit the model text to redefine the ground floor.")
                for front in model["facades"]:
                    if "floor_details" in front:
                        front["floor_details"] = [d for d in front["floor_details"] if d["floor_id"] != fid]
                floors.pop(index)
                settings.floor_index = max(0, index-1)
            elif self.action == "ROOF":
                roof = model.setdefault("roof_terrace", {})
                roof.update(parapet_height=settings.parapet, deck_inset=settings.inset)
                roof["thickness"] = max(roof.get("thickness", .45), settings.inset)
            elif self.action == "GRID":
                grids = model.get("composition_grids", [])
                grid = grids[settings.grid_index]
                if grid["layout"].get("mode") != "manual":
                    raise ValueError("Select a manual grid.")
                grid["layout"]["positions"] = [float(x.strip()) for x in settings.positions.split(",") if x.strip()]
            elif self.action == "NO_ROOF":
                model.pop("roof_terrace", None)
            write_draft(root, model)
        except (ValueError, KeyError, TypeError, IndexError) as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}


class SCULTA_OT_building_regenerate(bpy.types.Operator):
    bl_idname = "sculta.building_regenerate"
    bl_label = "Validate and regenerate building"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        from . import compile_jobs, import_facade_parts, hierarchy
        root = selected_building(context)
        if not root or context.mode != "OBJECT":
            self.report({"ERROR"}, "Select a shared building in Object Mode.")
            return {"CANCELLED"}
        staging = None
        before = set(bpy.data.objects)
        try:
            model = read_draft(root)
            configs = parametric_model.translate(model)
            jobs = []
            parts = {}
            for index, (fid, config) in enumerate(configs.items()):
                for name, code in facade.generate(config).items():
                    key = f"f{index}_{name}"
                    jobs.append({"id": key, "code": code})
                    parts[key] = (fid, key)
            with TemporaryDirectory(prefix="sculta-building-editor-") as temp:
                directory = Path(temp)
                compile_jobs(context, directory, jobs)
                staging = bpy.data.collections.new("Sculta building staging")
                context.scene.collection.children.link(staging)
                holder = bpy.data.objects.new("Sculta staging", None)
                staging.objects.link(holder)
                for key, (fid, job) in parts.items():
                    previous_children = set(holder.children)
                    import_facade_parts(context, directory, {key: job}, staging, holder)
                    child, = set(holder.children) - previous_children
                    child["sculta_facade_id"] = fid
                    child["sculta_generated"] = True
                children = list(holder.children)
            destination = next(iter(root.users_collection), context.collection)
            for obj in list(staging.objects):
                if obj != holder:
                    staging.objects.unlink(obj)
                    destination.objects.link(obj)
            for child in children:
                child.parent = root
            old = [obj for child in list(root.children) if child not in children and child.get("sculta_generated") for obj in hierarchy(child)]
            for obj in reversed(old):
                bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.objects.remove(holder, do_unlink=True)
            bpy.data.collections.remove(staging)
            staging = None
            root[MODEL] = json.dumps(model, allow_nan=False)
            reset_checks(root)
            bpy.ops.object.select_all(action="DESELECT")
            root.select_set(True)
            context.view_layer.objects.active = root
        except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError) as error:
            for obj in set(bpy.data.objects)-before:
                bpy.data.objects.remove(obj, do_unlink=True)
            if staging:
                bpy.data.collections.remove(staging)
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        self.report({"INFO"}, "Shared building regenerated.")
        return {"FINISHED"}


class SCULTA_OT_building_validate(bpy.types.Operator):
    bl_idname = "sculta.building_validate"
    bl_label = "Validate model only"

    def execute(self, context):
        root = selected_building(context)
        try:
            if not root:
                raise ValueError("Select a shared building.")
            configs = parametric_model.translate(read_draft(root))
        except (ValueError, KeyError, TypeError) as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Valid model · {len(configs)} facades.")
        return {"FINISHED"}


class SCULTA_OT_building_text(bpy.types.Operator):
    bl_idname = "sculta.building_text"
    bl_label = "Open model in Text Editor"

    def execute(self, context):
        root = selected_building(context)
        if not root or root.get(DRAFT) not in bpy.data.texts or not context.area:
            return {"CANCELLED"}
        text = bpy.data.texts[root[DRAFT]]
        context.area.type = "TEXT_EDITOR"
        context.area.spaces.active.text = text
        return {"FINISHED"}


def draw(layout, context):
    box = layout.box()
    box.label(text="Shared building · 004")
    box.operator("sculta.building_example")
    settings = context.scene.sculta_shared_editor
    box.prop(settings, "comparison")
    box.operator("sculta.building_comparison")
    root = selected_building(context)
    if not root:
        box.label(text="Select a shared building to edit.")
        return
    try:
        model = read_draft(root)
        floors = model["floors"]
        if not floors:
            raise ValueError("At least one floor is required.")
        index = min(settings.floor_index, len(floors)-1)
        box.label(text=f"{len(floors)} shared floors")
        box.prop(settings, "floor_index")
        floor = floors[index]
        box.label(text=f"{floor['id']} · {floor['height']:.2f} m")
        box.operator("sculta.building_draft", text="Load selected values").action = "LOAD_VALUES"
        box.prop(settings, "height")
        for action, label in (("HEIGHT", "Set floor height"), ("ADD", "Add floor"), ("REMOVE", "Remove floor")):
            box.operator("sculta.building_draft", text=label).action = action
        finish = box.box()
        finish.label(text="Stone finishes and cornices · 010")
        finish.prop(settings, "facade_index")
        finish.prop(settings, "scope")
        finish.label(text="Selection for loading values")
        finish.prop(settings, "floor_index")
        finish.prop(settings, "section_index")
        try:
            selected = shared_presets.targets(model, settings.facade_index, settings.floor_index,
                                              settings.section_index, settings.scope)
            front = model["facades"][settings.facade_index]["id"]
            names = ", ".join(d["floor_id"] for d, _ in selected)
            finish.label(text=f"Target: {front} · {names}")
            for detail, sections in selected:
                finish.label(text=detail["floor_id"] + ": " + ", ".join(s["id"] for s in sections))
        except (ValueError, KeyError, TypeError, IndexError) as error:
            finish.label(text=str(error), icon="ERROR")
        finish.operator("sculta.building_finish", text="Load selected values").action = "LOAD"
        finish.prop(settings, "edit_finishes")
        if settings.edit_finishes:
            finish.prop(settings, "clear_finishes")
            if not settings.clear_finishes:
                finish.prop(settings, "finish_preset")
                finish.operator("sculta.building_finish", text="Load finish preset").action = "PRESET"
                for prop in ("profile", "finish_color", "finish_z", "use_height"):
                    finish.prop(settings, prop)
                if settings.use_height:
                    finish.prop(settings, "finish_height")
                for prop in ("span_start", "span_end", "projection"):
                    finish.prop(settings, prop)
                if settings.profile != "smooth":
                    finish.prop(settings, "course_height")
                    finish.prop(settings, "joint")
                if settings.profile in ("staggered", "bossed"):
                    finish.prop(settings, "widths")
                finish.prop(settings, "extra_finishes")
        if settings.scope != "SECTION":
            finish.prop(settings, "edit_cornice")
            if settings.edit_cornice:
                finish.prop(settings, "cornice_kind")
                if settings.cornice_kind != "none":
                    finish.operator("sculta.building_finish", text="Load cornice preset").action = "CORNICE_PRESET"
                    finish.prop(settings, "cornice_profiles")
                    finish.prop(settings, "dentils")
                    finish.prop(settings, "brackets")
                    finish.prop(settings, "cornice_custom_color")
                    if settings.cornice_custom_color:
                        finish.prop(settings, "cornice_color")
        else:
            finish.label(text="Cornices belong to the whole floor.")
        finish.label(text="Apply replaces zones in the displayed scope.")
        finish.operator("sculta.building_finish", text="Apply to draft").action = "APPLY"
        box.prop(settings, "parapet")
        box.prop(settings, "inset")
        box.operator("sculta.building_draft", text="Set roof dimensions").action = "ROOF"
        box.operator("sculta.building_draft", text="Remove roof").action = "NO_ROOF"
        box.label(text="Model text: " + root.get(DRAFT, ""))
        grids = model.get("composition_grids", [])
        if grids:
            box.prop(settings, "grid_index")
            if settings.grid_index < len(grids):
                grid = grids[settings.grid_index]
                box.label(text=f"{grid['id']} · {grid['layout'].get('mode', 'auto')}")
                box.prop(settings, "positions")
                box.operator("sculta.building_draft", text="Set grid positions").action = "GRID"
        box.operator("sculta.building_text")
        box.label(text="Return to 3D View with Shift F5.")
        box.operator("sculta.building_draft", text="Discard draft changes").action = "RESET"
        box.operator("sculta.building_validate")
        box.operator("sculta.building_regenerate")
        box.prop(settings, "show_inspection")
        if settings.show_inspection:
            inspection = box.box()
            try:
                configs = parametric_model.translate(model)
                fronts = list(configs.items())
                inspection.prop(settings, "facade_index")
                if settings.facade_index < len(fronts):
                    fid, config = fronts[settings.facade_index]
                    path = config["facades"][index]
                    inspection.label(text=f"{fid} · {floors[index]['id']}")
                    inspection.label(text=f"Elevation {path['z']:.2f} m · height {path['height']:.2f} m")
                    for end, neighbor in path.get("neighbors", {}).items():
                        inspection.label(text=f"{end.title()} · {neighbor['angle']:.1f}° · top {neighbor['height']:.2f} m")
                    distance = 0.0
                    for key, segment in path.get("segments", {}).items():
                        i = int(key)
                        end = distance + math.dist(path["points"][i], path["points"][i+1])
                        inspection.label(text=f"Section {key} · {distance:.2f}–{end:.2f} m")
                        if "axis_grid" in segment:
                            grid_id = segment["axis_grid"]
                            axes = config.get("axis_grids", {}).get(grid_id, {}).get("positions", [])
                            inspection.label(text=f"{grid_id}: " + ", ".join(f"{distance+x:g}" for x in axes) + " m")
                        distance = end
            except (ValueError, KeyError, TypeError, IndexError) as error:
                inspection.label(text=str(error), icon="ERROR")
        checks = box.box()
        checks.label(text="Visual review · mark after inspection")
        for index, label in enumerate(CHECKS):
            key = f"sculta_check_{index}"
            if key in root:
                checks.prop(root, f'["{key}"]', text=label)
    except (ValueError, KeyError, TypeError, IndexError) as error:
        box.label(text=str(error), icon="ERROR")


CLASSES = (SCULTA_PG_building_editor, SCULTA_OT_building_example,
           SCULTA_OT_building_comparison, SCULTA_OT_building_finish,
           SCULTA_OT_building_draft, SCULTA_OT_building_regenerate, SCULTA_OT_building_text,
           SCULTA_OT_building_validate)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.sculta_shared_editor = PointerProperty(type=SCULTA_PG_building_editor)


def unregister():
    del bpy.types.Scene.sculta_shared_editor
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
