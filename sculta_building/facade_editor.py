"""Blender UI for editing one generated facade at a time."""
import json
import math
import subprocess
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty, FloatProperty,
                       IntProperty, PointerProperty, StringProperty)

from . import facade_editor_data as data
from . import composition_grid


def selected_root(context):
    obj = context.active_object
    while obj:
        if obj.get("sculta_facade_config") and (
                obj.get("sculta_facade_root") or obj.get("sculta_facade_editor_id")
                or obj.name.startswith("Sculta Facade")):
            return obj
        obj = obj.parent
    return None


class SCULTA_PG_editor_floor(bpy.types.PropertyGroup):
    label: StringProperty(name="Name")
    height: FloatProperty(name="Height", min=.21, unit="LENGTH")
    payload: StringProperty(options={"HIDDEN"})
    door: BoolProperty(name="Door in first section")
    door_center: FloatProperty(name="Door center", min=0, unit="LENGTH")
    door_width: FloatProperty(name="Door width", min=.1, unit="LENGTH")
    door_height: FloatProperty(name="Door height", min=.1, unit="LENGTH")
    door_shape: EnumProperty(name="Door shape", items=[
        ("rectangular", "Rectangular", ""), ("round_arch", "Round arch", ""),
        ("segmental_arch", "Segmental arch", "")])


class SCULTA_PG_editor(bpy.types.PropertyGroup):
    root: PointerProperty(type=bpy.types.Object)
    floors: CollectionProperty(type=SCULTA_PG_editor_floor)
    index: IntProperty(default=0, min=0)
    header: StringProperty(options={"HIDDEN"})
    grid_mode: EnumProperty(name="Vertical axes", items=[
        ("off", "Original layout", ""), ("auto", "Automatic", ""),
        ("count", "Fixed count", ""), ("manual", "Manual positions", "")], default="off")
    grid_count: IntProperty(name="Axes", min=1, max=100, default=5)
    grid_positions: StringProperty(name="Positions (m)", description="Distances from facade start, separated by commas")
    grid_spacing: FloatProperty(name="Preferred spacing", min=.2, default=3.4, unit="LENGTH")
    grid_margin: FloatProperty(name="Corner margin", min=0, default=.8, unit="LENGTH")
    grid_pier: FloatProperty(name="Minimum pier", min=0, default=.65, unit="LENGTH")
    grid_min: FloatProperty(name="Min opening", min=.1, default=1.1, unit="LENGTH")
    grid_max: FloatProperty(name="Max opening", min=.1, default=2.4, unit="LENGTH")
    grid_preserve: BoolProperty(name="Preserve ground openings", default=True)
    grid_snap: BoolProperty(name="Snap explicit openings", default=False)


def set_floor(item, path, index):
    item.label = ("Ground floor" if index == 0 else f"Floor {index + 1}")
    item.height = path["height"]
    item.payload = json.dumps(path)
    (item.door, item.door_center, item.door_width, item.door_height,
     item.door_shape) = data.door_values(path)
    if not item.door:
        item.door_center = math.dist(*path["points"][:2]) / 2


ROOF_KEYS = ("classic_cornice", "cornice_brackets", "cornice_profile", "cornice_projection", "roof_terrace")


def take_roof(item):
    path = json.loads(item.payload)
    roof = {key: path.pop(key) for key in ROOF_KEYS if key in path}
    item.payload = json.dumps(path)
    return roof


def apply_roof(item, roof):
    path = json.loads(item.payload)
    path.update(roof)
    item.payload = json.dumps(path)


def draft_config(editor):
    paths = []
    for item in editor.floors:
        path = json.loads(item.payload)
        path["height"] = item.height
        paths.append(data.update_door(path, (item.door, item.door_center, item.door_width,
                                              item.door_height, item.door_shape)))
    config = data.join_floors(json.loads(editor.header), paths)
    if editor.grid_mode != "off":
        options = dict(config.get("composition_grid", {}))
        options.update(mode=editor.grid_mode, count=editor.grid_count,
                       preferred_spacing=editor.grid_spacing, edge_margin=editor.grid_margin,
                       min_pier=editor.grid_pier, min_width=editor.grid_min,
                       max_width=editor.grid_max, preserve_ground=editor.grid_preserve,
                       snap_explicit=editor.grid_snap)
        if editor.grid_mode == "manual":
            options["positions"] = [float(x.strip()) for x in editor.grid_positions.split(",") if x.strip()]
        config["composition_grid"] = options
    else:
        config.pop("composition_grid", None)
    return config


def load_grid(editor, options):
    options = options or {}
    editor.grid_mode = options.get("mode", "auto") if options else "off"
    editor.grid_count = options.get("count", 5)
    editor.grid_positions = ", ".join(str(x) for x in options.get("positions", []))
    for prop, key in (("grid_spacing", "preferred_spacing"), ("grid_margin", "edge_margin"),
                      ("grid_pier", "min_pier"), ("grid_min", "min_width"), ("grid_max", "max_width")):
        setattr(editor, prop, options.get(key, composition_grid.DEFAULTS[key]))
    editor.grid_preserve = options.get("preserve_ground", True)
    editor.grid_snap = options.get("snap_explicit", False)


class SCULTA_OT_editor_load(bpy.types.Operator):
    bl_idname = "sculta.editor_load"
    bl_label = "Edit selected facade"
    bl_description = "Load the selected facade into the editor"

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and selected_root(context) is not None

    def execute(self, context):
        root = selected_root(context)
        try:
            header, paths = data.split_floors(json.loads(root["sculta_facade_config"]))
        except (ValueError, KeyError, TypeError) as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        editor = context.scene.sculta_facade_editor
        editor.floors.clear()
        editor.root = root
        editor.header = json.dumps(header)
        load_grid(editor, header.get("composition_grid"))
        editor.index = 0
        for index, path in enumerate(paths):
            set_floor(editor.floors.add(), path, index)
        return {"FINISHED"}


class SCULTA_OT_editor_floor(bpy.types.Operator):
    bl_idname = "sculta.editor_floor"
    bl_label = "Edit floor list"
    action: EnumProperty(items=[("ADD", "Add", ""), ("DUPLICATE", "Duplicate", ""),
                                ("REMOVE", "Remove", "")])

    def execute(self, context):
        editor = context.scene.sculta_facade_editor
        if not editor.root or not editor.floors:
            return {"CANCELLED"}
        index = min(editor.index, len(editor.floors) - 1)
        if self.action == "REMOVE":
            if len(editor.floors) <= 1:
                self.report({"WARNING"}, "Keep at least one floor.")
                return {"CANCELLED"}
            roof = take_roof(editor.floors[index]) if index == len(editor.floors) - 1 else {}
            editor.floors.remove(index)
            if roof:
                apply_roof(editor.floors[-1], roof)
            editor.index = min(index, len(editor.floors) - 1)
        else:
            original = editor.floors[index if self.action == "DUPLICATE" else -1]
            payload = original.payload
            height = original.height
            item = editor.floors.add()
            path = json.loads(payload)
            path["id"] = "floor-" + uuid.uuid4().hex
            path["height"] = height
            if self.action == "ADD":
                # The new upper floor starts without a ground-floor basement or entrance.
                for key in ("basement", "plinth", "transition", "corner_quoins"):
                    path.pop(key, None)
                for seg in path.get("segments", {}).values():
                    if "openings" in seg:
                        for opening in seg["openings"]:
                            if opening.get("kind") == "door":
                                opening.pop("kind", None)
            set_floor(item, path, len(editor.floors) - 1)
            if self.action == "DUPLICATE":
                item.label = original.label + " copy"
                item.door = original.door
                item.door_center = original.door_center
                item.door_width = original.door_width
                item.door_height = original.door_height
                item.door_shape = original.door_shape
                editor.floors.move(len(editor.floors) - 1, index + 1)
                editor.index = index + 1
                if index + 1 == len(editor.floors) - 1:
                    take_roof(editor.floors[index])
                else:
                    take_roof(editor.floors[index + 1])
            else:
                editor.index = len(editor.floors) - 1
                if editor.index > 0:
                    take_roof(editor.floors[editor.index - 1])
        return {"FINISHED"}


class SCULTA_UL_editor_floors(bpy.types.UIList):
    def draw_item(self, context, layout, data_block, item, icon, active_data, active_propname, index):
        layout.prop(item, "label", text="", emboss=False, icon="MESH_PLANE")
        layout.label(text=f"{item.height:.2f} m")


class SCULTA_OT_editor_example(bpy.types.Operator):
    bl_idname = "sculta.editor_example"
    bl_label = "Create three-floor example"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        return bpy.ops.sculta.facade_json(builtin_preset=True)


class SCULTA_OT_editor_generate(bpy.types.Operator):
    bl_idname = "sculta.editor_generate"
    bl_label = "Regenerate facade"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        from . import compile_jobs, hierarchy, import_facade_parts
        from . import facade
        editor = context.scene.sculta_facade_editor
        root = editor.root
        if not root or root != selected_root(context):
            self.report({"ERROR"}, "Select the facade being edited.")
            return {"CANCELLED"}
        before = set(bpy.data.objects)
        staging = None
        old_children = list(root.children)
        try:
            config = draft_config(editor)
            resolved = composition_grid.resolve_grid(config)
            jobs = []
            names = {}
            for index, path in enumerate(resolved["facades"]):
                single = {**resolved, "facades": [path]}
                parts = facade.generate(single)
                for name, code in parts.items():
                    key = f"floor{index}_{name}"
                    jobs.append({"id": key, "code": code})
                    names[key] = key
            with TemporaryDirectory(prefix="sculta-editor-") as temp:
                directory = Path(temp)
                compile_jobs(context, directory, jobs)
                staging = bpy.data.collections.new("Sculta facade staging")
                context.scene.collection.children.link(staging)
                holder = bpy.data.objects.new("Sculta facade staging", None)
                staging.objects.link(holder)
                import_facade_parts(context, directory, names, staging, holder)
                new_children = list(holder.children)
            # Keep the root and its transform so other facades remain untouched.
            for child in new_children:
                child.parent = root
            for child in old_children:
                for obj in hierarchy(child):
                    bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.objects.remove(holder, do_unlink=True)
            # Move imported objects out of the temporary collection.
            destination = next(iter(root.users_collection), context.scene.collection)
            for obj in list(staging.objects):
                staging.objects.unlink(obj)
                destination.objects.link(obj)
            bpy.data.collections.remove(staging)
            staging = None
            root["sculta_facade_config"] = json.dumps(config, sort_keys=True)
            if not root.get("sculta_facade_editor_id"):
                root["sculta_facade_editor_id"] = uuid.uuid4().hex
            for child in root.children_recursive:
                child["sculta_facade_editor_id"] = root["sculta_facade_editor_id"]
            bpy.ops.object.select_all(action="DESELECT")
            root.select_set(True)
            context.view_layer.objects.active = root
            bpy.ops.sculta.editor_load()
        except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError) as error:
            for obj in set(bpy.data.objects) - before:
                bpy.data.objects.remove(obj, do_unlink=True)
            if staging:
                bpy.data.collections.remove(staging)
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        self.report({"INFO"}, "Facade regenerated.")
        return {"FINISHED"}


def draw_editor(layout, context):
    root = selected_root(context)
    box = layout.box()
    box.label(text="Facade editor")
    if not root:
        box.label(text="Select a generated facade component.")
        if context.mode == "OBJECT":
            box.operator("sculta.editor_example")
        return
    editor = context.scene.sculta_facade_editor
    box.operator("sculta.editor_load", text="Reload facade" if editor.root == root else "Edit selected facade")
    if editor.root != root or not editor.floors:
        return
    grid = box.box()
    grid.label(text="Facade composition")
    grid.prop(editor, "grid_mode")
    if editor.grid_mode != "off":
        for field in ("grid_spacing", "grid_margin", "grid_pier", "grid_min", "grid_max"):
            grid.prop(editor, field)
        if editor.grid_mode == "count":
            grid.prop(editor, "grid_count")
        elif editor.grid_mode == "manual":
            grid.prop(editor, "grid_positions")
        else:
            grid.prop(editor, "grid_preserve")
        grid.prop(editor, "grid_snap")
        try:
            resolved = composition_grid.resolve_grid(draft_config(editor))
            xs = resolved["axis_grids"]["composition"]["positions"]
            grid.label(text=f"{len(xs)} axes")
        except (ValueError, KeyError, TypeError) as error:
            grid.label(text=str(error), icon="ERROR")
    row = box.row()
    row.template_list("SCULTA_UL_editor_floors", "", editor, "floors", editor, "index")
    controls = row.column(align=True)
    for action, icon in (("ADD", "ADD"), ("DUPLICATE", "DUPLICATE"), ("REMOVE", "REMOVE")):
        controls.operator("sculta.editor_floor", text="", icon=icon).action = action
    item = editor.floors[min(editor.index, len(editor.floors) - 1)]
    box.prop(item, "label")
    box.prop(item, "height")
    box.prop(item, "door")
    if item.door:
        for field in ("door_center", "door_width", "door_height", "door_shape"):
            box.prop(item, field)
    box.label(text="Changes apply on regeneration.")
    box.operator("sculta.editor_generate")


CLASSES = (SCULTA_PG_editor_floor, SCULTA_PG_editor, SCULTA_UL_editor_floors, SCULTA_OT_editor_example,
           SCULTA_OT_editor_load, SCULTA_OT_editor_floor, SCULTA_OT_editor_generate)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.sculta_facade_editor = PointerProperty(type=SCULTA_PG_editor)


def unregister():
    del bpy.types.Scene.sculta_facade_editor
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
