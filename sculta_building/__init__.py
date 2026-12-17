bl_info = {
    "name": "Sculta Building",
    "author": "Sculta Building",
    "version": (0, 3, 0),
    "blender": (4, 2, 0),
    "location": "3D View > Sidebar > Sculta",
    "category": "Add Mesh",
    "description": "Generate buildings and blocks with the Sculta-Pipe recipe",
}

import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
from tempfile import TemporaryDirectory

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty, StringProperty
from bpy_extras.io_utils import ExportHelper, ImportHelper
from . import facade
from .bake import LOD, LOD_MID, SOURCE, generate_lod, show_lod
from .perimeter import cross, difference, generate, set_parameters, import_model

ROOT = Path(__file__).parent
KEY = "sculta_building_root"
PALETTE = ((.75,.43,.29),(.83,.65,.40),(.89,.80,.63),(.74,.51,.45),(.7,.36,.25))


def recipe_text():
    return (ROOT / "building-block.sculta").read_text(encoding="utf-8")


def variation(seed):
    rng = random.Random(seed)
    return {
        "plaster_color": list(rng.choice(PALETTE)),
        "base_type": rng.choice((0,1,2)),
        "stone_base": rng.randrange(2),
        "first_floor_pediment_type": rng.randrange(4),
        "first_floor_balcony_type": rng.randrange(3),
        "first_floor_iron_railing": rng.randrange(2),
        "top_floor_arches": rng.randrange(3),
        "first_floor_shutter_angle": rng.choice((-1,0,145,180)),
        "entrance_arch": rng.randrange(2),
        "entrance_arch_stones": rng.randrange(2),
        "cornice_dentils": rng.randrange(2),
    }


def child_seed(seed, name):
    key = hashlib.sha256(f"{seed}/{name}".encode()).digest()
    return int.from_bytes(key[:4], "big") % 2147483648


def active_building(context):
    obj = context.active_object
    while obj and KEY not in obj:
        obj = obj.parent
    return obj


def hierarchy(obj):
    return [obj, *[item for child in obj.children for item in hierarchy(child)]]


def annotate(group, model, params, seed):
    group[KEY] = True
    group["seed"] = seed
    group["sculta_parameters"] = json.dumps(params, indent=2)
    group["sculta_placement"] = json.dumps(model) if model else ""


def import_single(path, name):
    bpy.ops.import_scene.gltf(filepath=str(path))
    meshes = list(bpy.context.selected_objects)
    group = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(group)
    for mesh in meshes:
        mesh.parent = group
    return group


def compile_jobs(context, directory, jobs):
    prefs = context.preferences.addons[__package__].preferences
    (directory / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
    executable = bpy.path.abspath(prefs.sculta) if prefs.sculta else ""
    cli_script = bpy.path.abspath(prefs.sculta_js) if prefs.sculta_js else ""
    if cli_script and not executable:
        executable = bpy.path.abspath(prefs.node)
    try:
        result = subprocess.run(
            [bpy.path.abspath(prefs.node), str(ROOT / "compile_jobs.mjs"), str(directory),
             executable, cli_script], capture_output=True, text=True, timeout=600,
        )
    except FileNotFoundError as error:
        raise ValueError("Configure the Node.js path in add-on preferences.") from error
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()
        informative = next((line.strip() for line in detail.splitlines()
                            if "Error:" in line or "ERR:" in line), detail[:240])
        raise ValueError(informative or "Sculta execution failed.")


def select_object(context, group):
    bpy.ops.object.select_all(action="DESELECT")
    group.select_set(True)
    context.view_layer.objects.active = group


def panel_shape(options):
    return {
        "width": options.width, "depth": options.depth,
        "front_bays": int(options.bays), "height_scale": options.height_scale,
        "attached_volume": int(not options.facade_only),
        "left_side_visible": int(options.corner),
        "corner_terrace": int(options.corner and options.terrace),
    }


def place_single(context):
    options = context.scene.sculta_building
    params = {**variation(options.seed), **panel_shape(options)}
    source = recipe_text()
    with TemporaryDirectory(prefix="sculta-building-") as temp:
        directory = Path(temp)
        compile_jobs(context, directory, [{"id":"building", "code":set_parameters(source, params)}])
        group = import_single(directory / "building.glb", "Building Sculta")
    group.location = context.scene.cursor.location
    annotate(group, None, params, options.seed)
    select_object(context, group)


def mesh_outline(obj):
    if not obj or obj.type != "MESH":
        raise ValueError("Select a mesh with a single edge loop.")
    neighbors = [[] for _ in obj.data.vertices]
    for edge in obj.data.edges:
        a, b = edge.vertices
        neighbors[a].append(b)
        neighbors[b].append(a)
    if len(neighbors) < 3 or any(len(branch) != 2 for branch in neighbors):
        raise ValueError("The outline must be a closed, unbranched loop.")
    order = [0]
    previous, current = 0, neighbors[0][0]
    while current != 0:
        order.append(current)
        last, other = neighbors[current]
        previous, current = current, other if last == previous else last
    if len(order) != len(neighbors):
        raise ValueError("Use one loop per object.")
    world = [obj.matrix_world @ obj.data.vertices[i].co for i in order]
    if max(v.z for v in world) - min(v.z for v in world) > .001:
        raise ValueError("The outline must be horizontal.")
    vertices = [(v.x,v.y) for v in world]
    area = sum(cross(point, vertices[(i+1)%len(vertices)]) for i,point in enumerate(vertices))
    if area < 0:
        vertices.reverse()
    return vertices, world[0].z


def seeded_layout(vertices, count, seed):
    def item(name):
        building_seed = child_seed(seed, name)
        params = variation(building_seed)
        params["height_scale"] = (.88, .94, 1, 1.07, 1.14)[building_seed % 5]
        return {"parameters": params}

    sides = []
    for i, start in enumerate(vertices):
        length = math.hypot(*difference(vertices[(i+1)%len(vertices)],start))
        parts = min(count, int(length / 8))
        if parts < 2:
            raise ValueError(f"Side {i+1} is {length:.1f} m. At least 16 m is required for two corner fronts.")
        corner = length/parts
        sides.append({"corner_spans": [corner,corner],
                      "fronts": [item(f"side-{i+1:02d}-{j+1:02d}") for j in range(parts-2)]})
    return {"vertices": vertices, "sides": sides,
            "corners": [item(f"corner-{i+1:02d}") for i in range(len(vertices))]}


def place_block(context, config, origin):
    options = context.scene.sculta_building
    _, models = generate(config, recipe_text())
    with TemporaryDirectory(prefix="sculta-block-") as temp:
        directory = Path(temp)
        jobs = [{"id":m["id"], "code":m.pop("code")} for m in models]
        compile_jobs(context, directory, jobs)
        root = bpy.data.objects.new("Block Sculta", None)
        context.collection.objects.link(root)
        root.location = origin
        root["seed"] = options.seed
        for model in models:
            params = model.pop("params")
            group = import_model(directory / f"{model['id']}.glb", model)
            group.parent = root
            annotate(group, model, params, child_seed(options.seed, model["id"]))
    select_object(context, root)


class SCULTA_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    node: StringProperty(name="Node.js", default="node", subtype="FILE_PATH")
    sculta: StringProperty(name="Sculta executable", subtype="FILE_PATH")
    sculta_js: StringProperty(name="Sculta CLI .mjs (optional)", subtype="FILE_PATH")

    def draw(self, context):
        layout = self.layout
        layout.prop(self,"node")
        layout.prop(self,"sculta")
        layout.prop(self,"sculta_js")
        layout.label(text="Leave Sculta empty to use npm 0.4.7 from the cache.")


class SCULTA_Settings(bpy.types.PropertyGroup):
    seed: IntProperty(name="Seed", default=42, min=0)
    width: FloatProperty(name="Width", default=13.5, min=8, unit="LENGTH")
    depth: FloatProperty(name="Depth", default=10.2, min=3, unit="LENGTH")
    height_scale: FloatProperty(name="Height scale", default=1, min=.65, max=1.6)
    bays: EnumProperty(name="Bays", items=[(str(n),str(n),"") for n in (3,5,7)])
    facade_only: BoolProperty(name="Facade only", default=False)
    corner: BoolProperty(name="Visible side")
    terrace: BoolProperty(name="Corner terrace")
    fronts: IntProperty(name="Fronts per side", default=4, min=2, max=10)
    atlas: EnumProperty(name="Atlas resolution", default="2048",
                         items=[(str(n), f"{n} px", "") for n in (256,512,1024,2048,4096)])


class ScultaOperation:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def run_safely(self, context, action):
        prior = set(bpy.data.objects)
        selected = list(context.selected_objects)
        active = context.view_layer.objects.active
        try:
            action()
        except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError) as error:
            for obj in set(bpy.data.objects) - prior:
                bpy.data.objects.remove(obj, do_unlink=True)
            for obj in selected:
                obj.select_set(True)
            context.view_layer.objects.active = active
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}


class SCULTA_OT_building(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.building"
    bl_label = "Create building at cursor"

    def execute(self, context):
        return self.run_safely(context, lambda: place_single(context))


class SCULTA_OT_outline(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.outline"
    bl_label = "Create editable outline"

    def execute(self, context):
        width, depth = 60, 45
        mesh = bpy.data.meshes.new("Sculta outline")
        mesh.from_pydata([(0,0,0),(width,0,0),(width,depth,0),(0,depth,0)],
                         [(0,1),(1,2),(2,3),(3,0)], [])
        obj = bpy.data.objects.new("Sculta outline", mesh)
        context.collection.objects.link(obj)
        obj.location = context.scene.cursor.location
        select_object(context, obj)
        return {"FINISHED"}


class SCULTA_OT_block(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.block"
    bl_label = "Generate from selected outline"

    def execute(self, context):
        def action():
            vertices, z = mesh_outline(context.active_object)
            options = context.scene.sculta_building
            place_block(context, seeded_layout(vertices, options.fronts, options.seed), (0,0,z))
        return self.run_safely(context, action)


class SCULTA_OT_json(ScultaOperation, bpy.types.Operator, ImportHelper):
    bl_idname = "sculta.perimeter_json"
    bl_label = "Generate from JSON perimeter"
    filename_ext = ".json"
    filter_glob: StringProperty(default="*.json", options={"HIDDEN"})

    def execute(self, context):
        def action():
            config = json.loads(Path(self.filepath).read_text(encoding="utf-8"))
            place_block(context, config, tuple(context.scene.cursor.location))
        return self.run_safely(context, action)


class SCULTA_OT_facade_json(ScultaOperation, bpy.types.Operator, ImportHelper):
    bl_idname = "sculta.facade_json"
    bl_label = "Generate facade from JSON"
    filename_ext = ".json"
    filter_glob: StringProperty(default="*.json", options={"HIDDEN"})

    def execute(self, context):
        def action():
            config = json.loads(Path(self.filepath).read_text(encoding="utf-8"))
            parts = facade.generate(config)
            with TemporaryDirectory(prefix="sculta-facade-") as temp:
                directory = Path(temp)
                compile_jobs(context, directory, [
                    {"id":name, "code":code} for name,code in parts.items()
                ])
                root = bpy.data.objects.new("Sculta Facade", None)
                context.collection.objects.link(root)
                for name in parts:
                    component = import_single(directory / (name + ".glb"), name)
                    component.parent = root
            root.location = context.scene.cursor.location
            root["sculta_facade_config"] = json.dumps(config)
            select_object(context, root)
        return self.run_safely(context, action)


class SCULTA_OT_load(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.load"
    bl_label = "Load building settings"

    def execute(self, context):
        def action():
            building = active_building(context)
            if building is None:
                raise ValueError("Select a Sculta building.")
            options = context.scene.sculta_building
            params = json.loads(building["sculta_parameters"])
            options.seed = building["seed"]
            options.width = params["width"]
            options.depth = params["depth"]
            options.height_scale = params.get("height_scale", 1)
            options.bays = str(params["front_bays"])
            options.facade_only = not params["attached_volume"]
            options.corner = bool(params["left_side_visible"])
            options.terrace = bool(params.get("corner_terrace", 0))
        return self.run_safely(context, action)


class SCULTA_OT_regenerate(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.regenerate"
    bl_label = "Regenerate with panel seed"
    update_shape: BoolProperty(default=False, options={"HIDDEN"})

    def execute(self, context):
        def action():
            old = active_building(context)
            if old is None:
                raise ValueError("Select a Sculta building or one of its objects.")
            seed = context.scene.sculta_building.seed
            params = {**json.loads(old["sculta_parameters"]), **variation(seed)}
            model = json.loads(old["sculta_placement"]) if old["sculta_placement"] else None
            if self.update_shape:
                if model:
                    raise ValueError("To resize a building in a block, edit the outline and regenerate the block.")
                params.update(panel_shape(context.scene.sculta_building))
            code = set_parameters(recipe_text(), params)
            with TemporaryDirectory(prefix="sculta-variation-") as temp:
                directory = Path(temp)
                compile_jobs(context, directory, [{"id":"building","code":code}])
                path = directory / "building.glb"
                group = import_model(path, model) if model else import_single(path, old.name)
            group.parent = old.parent
            group.matrix_parent_inverse = old.matrix_parent_inverse.copy()
            group.matrix_basis = old.matrix_basis.copy()
            annotate(group, model, params, seed)
            old_name = old.name
            for obj in reversed(hierarchy(old)):
                bpy.data.objects.remove(obj, do_unlink=True)
            group.name = old_name
            select_object(context, group)
        return self.run_safely(context, action)


def _local_variation(path, model, source):
    group = import_model(path, model) if model else import_single(path, "Temporary Sculta")
    group.parent = source.parent
    group.matrix_parent_inverse = source.matrix_parent_inverse.copy()
    group.matrix_basis = source.matrix_basis.copy()
    return group


def _projections(recipe, params):
    script = set_parameters(recipe, params).split("\nsingle =",1)[0]
    args = "width,depth,front_bays,side_bays,left_side_visible"
    result = script + f"\nstone = finish_stone(lod_projections({args}) | scale(1,1,height_scale))\n"
    terrace_enabled = params.get("corner_terrace") and params.get("left_side_visible")
    first_floor_iron = (not terrace_enabled and params.get("first_floor_iron_railing")
                   and params.get("first_floor_balcony_type", 1))
    if params.get("top_floor_small_balcony",1) or first_floor_iron:
        result += "metal = finish_metal(add(lod_railings(width,front_bays,left_side_visible)) | scale(1,1,height_scale))\n"
    return result


def place_mid_lod(context, source, size):
    params = json.loads(source["sculta_parameters"])
    model = json.loads(source["sculta_placement"]) if source["sculta_placement"] else None
    recipe = recipe_text()
    bake_params = {**params,"first_floor_balcony_type":0,"top_floor_small_balcony":0,
                   "corner_terrace":0,"cornice_brackets":0,
                   "cornice_dentils":0,"include_cornice":0}
    original_materials = {obj.name.split(".")[0]: obj.active_material for obj in source.children
                          if obj.type == "MESH" and SOURCE not in obj}
    with TemporaryDirectory(prefix="sculta-lod1-") as temp:
        directory = Path(temp)
        compile_jobs(context, directory, [
            {"id":"surfaces", "code":set_parameters(recipe,bake_params)},
            {"id":"projections", "code":_projections(recipe,params)},
        ])
        high = _local_variation(directory / "surfaces.glb", model, source)
        trim = _local_variation(directory / "projections.glb", model, source)
        surfaces = list(high.children)
        pieces = list(trim.children)
        for obj in surfaces:
            material = original_materials.get(obj.name.split(".")[0])
            if material:
                obj.active_material = material
        for obj in pieces:
            obj.hide_set(True)
            obj.hide_render = True
        context.view_layer.update()
        proxy = generate_lod(context, source, recipe, size, LOD_MID, surfaces)
        for obj in pieces:
            world = obj.matrix_world.copy()
            obj.parent = proxy
            obj.matrix_world = world
        for obj in surfaces:
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if data.users == 0:
                bpy.data.meshes.remove(data)
        for obj in (high,trim):
            bpy.data.objects.remove(obj, do_unlink=True)
        show_lod(source, True, LOD_MID)


class SCULTA_OT_mid_lod(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.generate_mid_lod"
    bl_label = "Generate intermediate LOD"

    def execute(self, context):
        def action():
            building = active_building(context)
            if building is None:
                raise ValueError("Select a Sculta building.")
            place_mid_lod(context, building, int(context.scene.sculta_building.atlas))
        return self.run_safely(context, action)


def active_lod(context, source):
    current = context.active_object
    while current and current != source:
        for key in (LOD_MID,LOD):
            if current == source.get(key):
                return key
        current = current.parent
    return LOD if source.get(LOD) else LOD_MID


class SCULTA_OT_lod(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.generate_lod"
    bl_label = "Generate distant LOD"

    def execute(self, context):
        def action():
            building = active_building(context)
            if building is None:
                raise ValueError("Select a Sculta building.")
            size = int(context.scene.sculta_building.atlas)
            generate_lod(context, building, recipe_text(), size)
        return self.run_safely(context, action)


class SCULTA_OT_show_lod(ScultaOperation, bpy.types.Operator):
    bl_idname = "sculta.show_lod"
    bl_label = "Show level of detail"
    lod_level: EnumProperty(items=[("AUTO","Toggle",""),("ORIGINAL","Original",""),(LOD_MID,"LOD 1",""),(LOD,"LOD 2","")],default="AUTO")

    def execute(self, context):
        def action():
            building = active_building(context)
            if not building:
                raise ValueError("Select a Sculta building.")
            key = active_lod(context,building) if self.lod_level in ("AUTO","ORIGINAL") else self.lod_level
            obj = building.get(key)
            if not obj:
                raise ValueError("Generate the level of detail first.")
            show_lod = self.lod_level != "ORIGINAL" and (self.lod_level != "AUTO" or obj.hide_get())
            show_lod(building, show_lod, key)
            select_object(context, obj if show_lod else building)
        return self.run_safely(context, action)


class SCULTA_OT_export_lod(ScultaOperation, bpy.types.Operator, ExportHelper):
    bl_idname = "sculta.export_lod"
    bl_label = "Export selected LOD as GLB"
    filename_ext = ".glb"
    filter_glob: StringProperty(default="*.glb", options={"HIDDEN"})

    def execute(self, context):
        def action():
            building = active_building(context)
            if not building:
                raise ValueError("Select a Sculta building.")
            obj = building.get(active_lod(context,building))
            if not obj:
                raise ValueError("Generate the level of detail first.")
            hidden = [(part,part.hide_get()) for part in hierarchy(obj)]
            selected = list(context.selected_objects)
            active = context.view_layer.objects.active
            try:
                bpy.ops.object.select_all(action="DESELECT")
                for part,_ in hidden:
                    part.hide_set(False)
                    part.select_set(True)
                context.view_layer.objects.active = obj
                bpy.ops.export_scene.gltf(filepath=self.filepath, export_format="GLB",
                                          use_selection=True)
            finally:
                bpy.ops.object.select_all(action="DESELECT")
                for part,state in hidden:
                    part.hide_set(state)
                for item in selected:
                    item.select_set(True)
                context.view_layer.objects.active = active
        return self.run_safely(context, action)


class SCULTA_PT_panel(bpy.types.Panel):
    bl_label = "Sculta Building"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Sculta"

    def draw(self, context):
        layout = self.layout
        options = context.scene.sculta_building
        layout.prop(options,"seed")
        box = layout.box()
        box.label(text="Building")
        for field in ("width","depth","height_scale","bays","facade_only","corner"):
            box.prop(options,field)
        if options.corner:
            box.prop(options,"terrace")
        box.operator("sculta.building")
        box = layout.box()
        box.label(text="Block")
        box.prop(options,"fronts")
        box.operator("sculta.outline")
        box.operator("sculta.block")
        box.operator("sculta.perimeter_json")
        box = layout.box()
        box.label(text="Facade")
        box.operator("sculta.facade_json")
        building = active_building(context)
        if building:
            layout.label(text=f"Selected building seed: {building['seed']}")
            layout.operator("sculta.load")
            layout.operator("sculta.regenerate")
            lod = layout.box()
            lod.label(text="Levels of detail")
            lod.prop(options, "atlas")
            lod.operator("sculta.generate_mid_lod")
            lod.operator("sculta.generate_lod")
            if building.get(LOD) or building.get(LOD_MID):
                row = lod.row(align=True)
                row.operator("sculta.show_lod",text="Original").lod_level = "ORIGINAL"
                if building.get(LOD_MID):
                    row.operator("sculta.show_lod",text="LOD 1").lod_level = LOD_MID
                if building.get(LOD):
                    row.operator("sculta.show_lod",text="LOD 2").lod_level = LOD
                lod.operator("sculta.export_lod")
            if not building["sculta_placement"]:
                layout.operator("sculta.regenerate",text="Apply seed and dimensions").update_shape = True


CLASSES = (SCULTA_Preferences,SCULTA_Settings,SCULTA_OT_building,SCULTA_OT_outline,
           SCULTA_OT_block,SCULTA_OT_json,SCULTA_OT_facade_json,SCULTA_OT_load,SCULTA_OT_regenerate,SCULTA_OT_mid_lod,SCULTA_OT_lod,SCULTA_OT_show_lod,SCULTA_OT_export_lod,SCULTA_PT_panel)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.sculta_building = PointerProperty(type=SCULTA_Settings)


def unregister():
    del bpy.types.Scene.sculta_building
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
