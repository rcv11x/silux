"""Takes the first display case out of Blender for the real-time engine: its
shapes, what each surface is like, and the light that never changes.

    tools/museum/blender.sh tools/museum/to_engine.py --out ../museo/motor --device HIP
    tools/museum/blender.sh tools/museum/to_engine.py --out ../museo/motor --only-shapes

Three kinds of surface go out. The big ones get a place in a sheet (an atlas)
and everything about them is painted on it. The tiny ones, with more triangles
than a sheet has room for, carry it in their corners. And glass goes as it is,
for the engine to draw over the rest.

Everything but the torch stands still, so what every surface sends back of the
other lights is worked out here, once, with the path tracer: `still`. For the
torch the engine needs to know the rest: `diffuse`, `shine`, `rough`, `normal`.
What is done isn't done again: delete a file to have it made anew.
"""

import argparse
import json
import pathlib
import sys
import time
import warnings

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
warnings.filterwarnings("ignore", category=DeprecationWarning)

import bmesh  # noqa: E402
import bpy  # noqa: E402
import machine as desk  # noqa: E402
import numpy as np  # noqa: E402
import room as museum  # noqa: E402
import stage  # noqa: E402
from render_case import SHOTS  # noqa: E402

# How many points each sheet has on a side.
SHEETS = {"front": 4096, "machine": 4096, "case": 4096, "room": 4096}
# What would take up most of the room's sheet, and is hardly seen: how much
# smaller it goes in it.
COARSE = {"wall": 0.30, "floor": 0.40, "sky": 0.10, "plinth": 0.50, "unit back": 0.30, "wood": 0.50}
# What the camera gets closest to: it has a sheet of its own.
FRONT = {
    "round light", "key plate", "wide dark", "wide light", "accent key", "key ink", "key chalk",
    "light key", "dark key", "well", "dial", "amber lens", "dark lens", "steel", "bakelite",
    "ink", "chalk", "ball", "brass", "plate",
}  # fmt: skip
# More triangles than points of a sheet: they carry it in their corners.
TINY = {
    "carbon plate", "grid wire", "nickel", "getter ring", "heater", "cathode", "cement", "print",
    "card ink", "valve pins",
}  # fmt: skip
# Of the room, with pieces smaller than a point of its sheet: on it, their light
# would mix with the dark round them.
CORNERED = {"reel"}
GLASS = ("pane", "smoked")
# Glass too, but with a light of its own to carry: that of what burns in it.
LIT_GLASS = ("valve glass", "valve inside", "foot glass", "big glass", "mica")
# Only seen in reflections, which go apart.
UNSEEN = {"roof", "high window", "torch mirror", "torch bulb"}
# These ask which object they are on, so theirs can't be made one.
OWN = {
    "round light", "wide dark", "wide light", "accent key", "key ink", "key chalk", "cloth cable",
    "dark cable",
}  # fmt: skip
# Printed on something, and gone where it is worn: what is under it shows.
WORN = {"key ink", "key chalk"}
PASSES = {
    # name: Blender's own, what of it, samples as a share of those asked for,
    # and how many times smaller its sheet is. Light is soft, dear to work out
    # and cleaned of its noise afterwards; the rest is fine and cheap.
    "still": ("COMBINED", {"DIRECT", "INDIRECT", "DIFFUSE", "TRANSMISSION", "EMIT"}, 1.0, 2),
    "diffuse": ("DIFFUSE", {"COLOR"}, 0.125, 1),
    "shine": ("GLOSSY", {"COLOR"}, 0.0625, 1),
    "rough": ("ROUGHNESS", set(), 0.0625, 1),
    "normal": ("NORMAL", set(), 0.125, 1),
    # Only for what is `WORN`: how much of it is left.
    "left": ("EMIT", set(), 0.125, 1),
}


def plain(name):
    """A material's name without the number Blender adds."""
    return name.split(".")[0] if name.rsplit(".", 1)[-1].isdigit() else name


def kind_of(name):
    if name in UNSEEN or name.startswith(("torch", "air")):
        return None
    if name.startswith(GLASS):
        return "glass"
    return "tiny" if name in TINY or name.startswith(LIT_GLASS) else "sheet"


def build():
    of_room = museum.materials(True)
    museum.room(of_room)
    museum.neighbours(of_room)
    museum.case(of_room)
    before = set(bpy.data.objects)
    desk.machine(desk.materials(True), (0.0, 0.015, museum.SHELF), SHOTS["A"]["valves"])
    of_machine = set(bpy.data.objects) - before
    museum.moon(SHOTS["A"]["moon"])
    museum.night_sky()
    return of_machine


def solid(of_machine):
    """Every shape as plain triangles where it stands, joined by material when
    the material doesn't mind. Gives them by kind and sheet."""
    graph = bpy.context.evaluated_depsgraph_get()
    made, together = [], {}
    for obj in list(bpy.data.objects):
        if obj.type not in ("MESH", "CURVE", "FONT") or not obj.material_slots:
            continue
        name = plain(obj.material_slots[0].material.name)
        kind = kind_of(name)
        if kind is None:
            continue
        mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(graph), depsgraph=graph)
        if name == "mica":
            _ringed(mesh)
        if kind == "sheet":
            if obj in of_machine:
                sheet = "front" if name in FRONT else "machine"
            else:
                # The case itself is what stands within its own footprint.
                x, y, _z = obj.matrix_world.translation
                sheet = "case" if abs(x) < 0.5 and abs(y) < 0.4 else "room"
        else:
            sheet = kind
        new = bpy.data.objects.new(name, mesh)
        new.matrix_world = obj.matrix_world.copy()
        new.color = obj.color
        # What only some rays see stays that way in the light that is worked out.
        for flag in ("camera", "diffuse", "glossy", "transmission", "shadow", "volume_scatter"):
            setattr(new, f"visible_{flag}", getattr(obj, f"visible_{flag}"))
        bpy.context.collection.objects.link(new)
        made.append((new, sheet, name))
        if name not in OWN:
            together.setdefault((sheet, obj.material_slots[0].material.name), []).append(new)
        bpy.data.objects.remove(obj)
    for group in together.values():
        if len(group) > 1:
            with bpy.context.temp_override(
                active_object=group[0], selected_editable_objects=group, object=group[0]
            ):
                bpy.ops.object.join()
    names = {obj.name for obj in bpy.data.objects}
    return [each for each in made if _alive(each[0], names)]


def _ringed(mesh, rings=5):
    """Puts corners inside the big flat faces too: what is only lit at its rim
    has no light of its own in the middle, which is where the heater shows."""
    shape = bmesh.new()
    shape.from_mesh(mesh)
    big = [face for face in shape.faces if len(face.verts) > 8]
    middles = bmesh.ops.poke(shape, faces=big)["verts"]
    spokes = list({edge for vert in middles for edge in vert.link_edges})
    bmesh.ops.subdivide_edges(shape, edges=spokes, cuts=rings - 1)
    shape.to_mesh(mesh)
    shape.free()


def _alive(obj, names):
    try:
        return obj.name in names
    except ReferenceError:
        return False


def lay_out(objects, sheet_name, side):
    """A place in one sheet for every face of `objects`."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        layers = obj.data.uv_layers
        drawn = next((layer.name for layer in layers if layer.active_render), None)
        sheet = layers.new(name="sheet")
        # The one its material reads stays as it was.
        layers.active = sheet
        if drawn:
            layers[drawn].active_render = True
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=1.15, island_margin=0.0, area_weight=0.0, scale_to_bounds=False
    )
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    if sheet_name == "room":
        bpy.ops.object.mode_set(mode="OBJECT")
        for obj in objects:
            where = obj.data.uv_layers["sheet"].uv
            uv = np.empty(len(where) * 2, dtype=np.float32)
            where.foreach_get("vector", uv)
            where.foreach_set("vector", uv * COARSE.get(plain(obj.name), 1.0))
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(
        rotate=True, margin_method="FRACTION", margin=11.0 / side, shape_method="AABB"
    )
    bpy.ops.object.mode_set(mode="OBJECT")


def paint(objects, sheet, side, name, samples, folder):
    """One of the `PASSES`, over everything in a sheet."""
    kind, parts, share, smaller = PASSES[name]
    side //= smaller
    target = folder / f"{sheet}-{name}.npy"
    worn = [obj for obj in objects if plain(obj.name) in WORN]
    if target.exists() or (name == "left" and not worn):
        return
    began = time.monotonic()
    # What is tiny weighs the most and only counts for the light.
    for obj in bpy.data.objects:
        if obj.type == "MESH" and plain(obj.name) in TINY:
            obj.hide_render = name != "still"
    image = bpy.data.images.new(f"{sheet}-{name}", side, side, alpha=True, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    for mat in {slot.material for obj in objects for slot in obj.material_slots}:
        nodes = mat.node_tree.nodes
        node = nodes.get("sheet") or nodes.new("ShaderNodeTexImage")
        node.name, node.image = "sheet", image
        for each in nodes:
            each.select = each == node
        nodes.active = node
    each = max(int(samples * share), 8)
    if name == "left":
        for mat in {slot.material for obj in worn for slot in obj.material_slots}:
            _only_left(mat.node_tree)
        bake(worn, kind, parts, each, side)
    elif name == "still" and worn:
        bake([obj for obj in objects if obj not in worn], kind, parts, each, side)
        # Not what is seen through it, which is there already.
        bake(worn, "DIFFUSE", {"DIRECT", "INDIRECT", "COLOR"}, each, side)
    else:
        bake(objects, kind, parts, each, side)
    pixels = np.empty(side * side * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    bpy.data.images.remove(image)
    # As it comes, grain and all: `pack_engine.py` cleans it.
    np.save(target, pixels.reshape(side, side, 4)[::-1].astype(np.float16))
    print(f"{target.name}: {time.monotonic() - began:.0f} s", flush=True)


def _only_left(tree):
    """Makes something of `WORN` glow with how much of it is left, to paint it:
    `surfaces.worn_figure` mixes it with nothing by how much is gone."""
    out = next(node for node in tree.nodes if node.type == "OUTPUT_MATERIAL")
    gone = out.inputs["Surface"].links[0].from_node.inputs[0].links[0].from_socket
    left, glow = tree.nodes.new("ShaderNodeMath"), tree.nodes.new("ShaderNodeEmission")
    left.operation, left.inputs[0].default_value = "SUBTRACT", 1.0
    tree.links.new(gone, left.inputs[1])
    tree.links.new(left.outputs[0], glow.inputs["Color"])
    tree.links.new(glow.outputs[0], out.inputs["Surface"])


def bake(objects, kind, parts, samples, side=0):
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = False
    options = scene.render.bake
    options.use_clear = False
    options.margin = 8 if side else 0
    options.margin_type = "EXTEND"
    options.target = "IMAGE_TEXTURES" if side else "VERTEX_COLORS"
    options.normal_space = "OBJECT"
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    more = {"pass_filter": parts} if parts else {}
    bpy.ops.object.bake(type=kind, use_clear=False, **more)


def looking_out(mesh):
    """Turns round the faces of a solid that look into it: a picture doesn't
    tell, but no light gets to them when it is worked out. Gives where each
    corner's place was before, and which ones were turned."""

    def corner_keys():
        corner, vertex = np.empty((2, len(mesh.loops)), dtype=np.int64)
        mesh.loops.foreach_get("vertex_index", vertex)
        counts = np.empty(len(mesh.polygons), dtype=np.int64)
        mesh.polygons.foreach_get("loop_total", counts)
        corner = np.repeat(np.arange(len(counts)), counts)
        return corner * (len(mesh.vertices) + 1) + vertex, counts

    def ways():
        found = np.empty(len(mesh.polygons) * 3, dtype=np.float32)
        mesh.polygons.foreach_get("normal", found)
        return found.reshape(-1, 3)

    before, counts = corner_keys()
    looked = ways().copy()
    shape = bmesh.new()
    shape.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(shape, faces=shape.faces)
    shape.to_mesh(mesh)
    shape.free()
    after, _counts = corner_keys()
    turned = (looked * ways()).sum(axis=1) < 0
    where = np.empty(len(before), dtype=np.int64)
    where[np.argsort(before, kind="stable")] = np.argsort(after, kind="stable")
    return where, np.repeat(turned, counts)


def corners(objects, samples, folder, sheet="tiny"):
    """The same `PASSES` for the tiny ones, at each corner."""
    target = folder / f"{sheet}.npz"
    if target.exists():
        return
    began, found = time.monotonic(), {"names": [plain(obj.name) for obj in objects]}
    where = {}
    for n, obj in enumerate(objects):
        obj.hide_render = False
        if sheet == "cornered":
            where[n], found[f"{n}-turned"] = looking_out(obj.data)
    clear = [obj for obj in objects if plain(obj.name).startswith(LIT_GLASS)]
    solid_ones = [obj for obj in objects if obj not in clear]
    for name, (kind, parts, share, _smaller) in PASSES.items():
        if name in ("normal", "left"):
            continue
        for obj in objects:
            layers = obj.data.color_attributes
            layers.active_color = layers.new(name=name, type="FLOAT_COLOR", domain="CORNER")
        each = max(int(samples * share), 16)
        bake(solid_ones, kind, parts, each)
        if clear and name == "still":
            # What is seen straight through isn't the glass's own light, and the
            # engine already draws it: only what its dust sends back and on.
            bake(clear, "DIFFUSE", {"DIRECT", "INDIRECT", "COLOR"}, each)
        elif clear:
            bake(clear, kind, parts, each)
        for n, obj in enumerate(objects):
            values = np.empty(len(obj.data.loops) * 4, dtype=np.float32)
            obj.data.color_attributes[name].data.foreach_get("color", values)
            values = values.reshape(-1, 4)[:, :3].astype(np.float16)
            found[f"{n}-{name}"] = values[where[n]] if n in where else values
    np.savez(target, **found)
    print(f"{target.name}: {time.monotonic() - began:.0f} s", flush=True)


def shapes(made, folder):
    """Every corner of every triangle, as arrays: the engine's own program puts
    them in its file."""
    found, about = {}, []
    for n, (obj, sheet, name) in enumerate(made):
        mesh = obj.data
        mesh.calc_loop_triangles()
        loops = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
        mesh.loop_triangles.foreach_get("loops", loops)
        verts = np.empty(len(mesh.loops), dtype=np.int32)
        mesh.loops.foreach_get("vertex_index", verts)
        points = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", points)
        normals = np.empty(len(mesh.loops) * 3, dtype=np.float32)
        mesh.corner_normals.foreach_get("vector", normals)
        turn = np.array(obj.matrix_world, dtype=np.float32)
        points = points.reshape(-1, 3) @ turn[:3, :3].T + turn[:3, 3]
        normals = normals.reshape(-1, 3) @ np.linalg.inv(turn[:3, :3])
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
        found[f"{n}-point"] = points[verts].astype(np.float32)
        found[f"{n}-normal"] = normals.astype(np.float32)
        found[f"{n}-corner"] = loops
        if "sheet" in mesh.uv_layers:
            uv = np.empty(len(mesh.loops) * 2, dtype=np.float32)
            mesh.uv_layers["sheet"].uv.foreach_get("vector", uv)
            uv = uv.reshape(-1, 2)
            found[f"{n}-place"] = np.stack([uv[:, 0], 1 - uv[:, 1]], axis=1)
        about.append({"name": name, "sheet": sheet, "triangles": len(mesh.loop_triangles)})
        # Its normals are painted as if it stood straight: how it really does.
        about[-1]["turn"] = np.linalg.inv(turn[:3, :3]).T.round(6).ravel().tolist()
        full = mesh.materials[0].name
        if full.startswith(("valve glass", "valve inside")):
            # Where its mirror starts and where it is whole, as `valve.py` has it.
            bottom, tall = (float(each) for each in full.split()[-1].split("/"))
            about[-1]["silver"] = [bottom + tall * 0.770, bottom + tall * 0.865]
    if (folder / "tiny.npz").exists() and (folder / "shapes.npz").exists():
        # The light of the tiny ones goes corner by corner, and Blender doesn't
        # join the mica in the same order every time: they stay as they were
        # when they were lit. What has a sheet comes out the same in every run.
        with np.load(folder / "shapes.npz") as before:
            for n, shape in enumerate(about):
                if shape["sheet"] == "tiny":
                    for what in ("point", "normal", "corner"):
                        found[f"{n}-{what}"] = before[f"{n}-{what}"]
    np.savez(folder / "shapes.npz", **found)
    (folder / "shapes.json").write_text(json.dumps(about, indent=1) + "\n", encoding="utf-8")
    print(f"{len(about)} shapes, {sum(each['triangles'] for each in about)} triangles", flush=True)


# What each material looks like at a glance, for the engine to have something to
# draw before its sheets are painted: what it scatters, what it reflects, how
# rough it is and its own light.
AT_A_GLANCE = {
    "body": ((0.034, 0.098, 0.112), (0.04,) * 3, 0.30),
    "cheek": ((0.150, 0.062, 0.030), (0.05,) * 3, 0.20),
    "wood": ((0.150, 0.062, 0.030), (0.05,) * 3, 0.20),
    "plinth": ((0.045, 0.020, 0.010), (0.04,) * 3, 0.30),
    "board": ((0.110, 0.012, 0.020), (0.01,) * 3, 0.95),
    "card": ((0.70, 0.65, 0.54), (0.04,) * 3, 0.85),
    "paper": ((0.62, 0.56, 0.44), (0.04,) * 3, 0.85),
    "key plate": ((0.013, 0.014, 0.015), (0.04,) * 3, 0.32),
    "round light": ((0.52, 0.44, 0.30), (0.05,) * 3, 0.22),
    "wide light": ((0.46, 0.40, 0.28), (0.05,) * 3, 0.25),
    "light key": ((0.46, 0.40, 0.28), (0.05,) * 3, 0.18),
    "accent key": ((0.46, 0.105, 0.012), (0.05,) * 3, 0.25),
    "ball": ((0.115, 0.012, 0.008), (0.05,) * 3, 0.12),
    "brass": ((0.0,) * 3, (0.70, 0.47, 0.20), 0.24),
    "edge": ((0.0,) * 3, (0.70, 0.47, 0.20), 0.28),
    "steel": ((0.0,) * 3, (0.62, 0.61, 0.59), 0.30),
    "deck": ((0.0,) * 3, (0.55, 0.54, 0.52), 0.36),
    "nickel": ((0.0,) * 3, (0.50, 0.48, 0.44), 0.32),
    "grid wire": ((0.0,) * 3, (0.72, 0.42, 0.25), 0.28),
    "reel": ((0.36, 0.35, 0.34), (0.30,) * 3, 0.30),
    "carbon plate": ((0.060, 0.058, 0.056), (0.04,) * 3, 0.62),
    "cloth cable": ((0.22, 0.14, 0.07), (0.04,) * 3, 0.92),
    "dark cable": ((0.060, 0.040, 0.028), (0.04,) * 3, 0.92),
    "bakelite": ((0.022, 0.013, 0.009), (0.05,) * 3, 0.16),
    "valve base": ((0.022, 0.013, 0.009), (0.05,) * 3, 0.20),
    "wide dark": ((0.018, 0.015, 0.014), (0.05,) * 3, 0.24),
    "dark key": ((0.014, 0.012, 0.011), (0.05,) * 3, 0.16),
    "well": ((0.018, 0.011, 0.008), (0.05,) * 3, 0.14),
    "ink": ((0.020, 0.020, 0.020), (0.04,) * 3, 0.50),
    "key ink": ((0.020, 0.017, 0.015), (0.04,) * 3, 0.60),
    "card ink": ((0.020, 0.020, 0.020), (0.04,) * 3, 0.60),
    "trim": ((0.060, 0.066, 0.058), (0.04,) * 3, 0.35),
    "plate": ((0.045, 0.047, 0.050), (0.04,) * 3, 0.35),
    "cement": ((0.42, 0.37, 0.28), (0.04,) * 3, 0.90),
    "getter ring": ((0.0,) * 3, (0.20, 0.18, 0.16), 0.38),
    "tape": ((0.045,) * 3, (0.04,) * 3, 0.35),
    "unit back": ((0.060,) * 3, (0.04,) * 3, 0.45),
    "sign box": ((0.050,) * 3, (0.04,) * 3, 0.40),
    "key chalk": ((0.70, 0.66, 0.56), (0.04,) * 3, 0.60),
    "chalk": ((0.72,) * 3, (0.04,) * 3, 0.50),
    "print": ((0.72, 0.66, 0.50), (0.04,) * 3, 0.70),
    "wall": ((0.30, 0.30, 0.29), (0.04,) * 3, 0.85),
    "floor": ((0.16, 0.14, 0.13), (0.04,) * 3, 0.30),
    "unit": ((0.26,) * 3, (0.04,) * 3, 0.42),
    "door frame": ((0.62,) * 3, (0.04,) * 3, 0.45),
    "door": ((0.050, 0.054, 0.052), (0.04,) * 3, 0.42),
    "dial": ((0.62, 0.56, 0.42), (0.04,) * 3, 0.80, (0.16, 0.125, 0.075)),
    "amber lens": ((0.20, 0.050, 0.008), (0.04,) * 3, 0.10, (1.10, 0.36, 0.05)),
    "dark lens": ((0.20, 0.050, 0.008), (0.04,) * 3, 0.10),
    "cathode": ((0.72, 0.68, 0.62), (0.04,) * 3, 0.90, (1.70, 0.46, 0.077)),
    "heater": ((0.0,) * 3, (0.0,) * 3, 1.0, (16.0, 5.8, 1.2)),
    "exit": ((0.0,) * 3, (0.0,) * 3, 1.0, (0.011, 0.68, 0.19)),
    "exit mark": ((0.0,) * 3, (0.0,) * 3, 1.0, (1.36, 2.2, 1.63)),
    "stairs": ((0.0,) * 3, (0.0,) * 3, 1.0, (0.050, 0.037, 0.022)),
    "standby": ((0.0,) * 3, (0.0,) * 3, 1.0, (7.0, 2.9, 0.49)),
    "sky": ((0.0,) * 3, (0.0,) * 3, 1.0, (0.080, 0.105, 0.160)),
}
NAMES = ("diffuse", "shine", "rough", "glow")


def beside(folder):
    """What isn't a surface: the two pictures' cameras and torches, the colours
    at a glance and the curve that turns light into what a screen shows."""
    shots = []
    for shot in (SHOTS["A"], SHOTS["B"]):
        at, target, lens = shot["cam"]
        where, to, watts, spot, spill = shot["torch"]
        share = shot.get("spill", 0.028)
        shots.append(
            [*at, *target, lens, *shot["focus"], shot["stop"], *where, *to]
            + [watts, spot, 0.16, share, spill, 0.30, shot["exposure"], shot["air"]]
        )
    (folder / "shots.json").write_text(json.dumps(shots) + "\n", encoding="utf-8")
    glance = {name: dict(zip(NAMES, values)) for name, values in AT_A_GLANCE.items()}
    (folder / "colours.json").write_text(json.dumps(glance, indent=1) + "\n", encoding="utf-8")

    # Blender's own curve, asked for every light there is: from ten stops under
    # middle grey to six and a half over it.
    side, scene = 48, bpy.context.scene
    steps = 0.18 * 2.0 ** (np.linspace(0, 1, side) * 16.5 - 10)
    blue, green, red = np.meshgrid(steps, steps, steps, indexing="ij")
    light = np.stack([red, green, blue, np.ones_like(red)], axis=-1).astype(np.float32)
    image = bpy.data.images.new("tones", side * side, side, float_buffer=True)
    image.colorspace_settings.name = "Linear Rec.709"
    image.pixels.foreach_set(light.transpose(1, 0, 2, 3).ravel())
    view, how = scene.view_settings, scene.render.image_settings
    view.view_transform, view.exposure = "AgX", 0.0
    how.file_format, how.color_mode, how.color_depth = "PNG", "RGB", "16"
    path = folder / "tones.png"
    image.save_render(str(path), scene=scene)
    back = bpy.data.images.load(str(path))
    back.colorspace_settings.name = "Non-Color"
    shown = np.empty(side * side * side * 4, dtype=np.float32)
    back.pixels.foreach_get(shown)
    shown = shown.reshape(side, side, side, 4).transpose(1, 0, 2, 3)
    np.save(folder / "tones.npy", np.round(np.clip(shown, 0, 1) * 65535).astype(np.uint16))
    path.unlink()


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    stage.add_arguments(parser, samples=128)
    parser.add_argument("--only-shapes", action="store_true", help="and work out no light")
    parser.add_argument("--sheet", choices=(*SHEETS, "tiny", "cornered"), help="only this one")
    parser.add_argument("--smaller", type=int, default=1, help="sheets this many times smaller")
    args = parser.parse_args(argv)
    folder = pathlib.Path(args.out).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    stage.new_scene(args)
    began = time.monotonic()
    made = solid(build())
    stage.prepare(args, 0.0)
    bpy.context.scene.cycles.use_denoising = False
    print(f"{len(made)} shapes joined: {time.monotonic() - began:.0f} s", flush=True)
    if args.sheet in (None, "cornered"):
        those = [obj for obj, where, name in made if where == "room" and name in CORNERED]
        corners(those, args.samples, folder, "cornered")
    if args.sheet == "cornered":
        return
    for sheet, side in SHEETS.items():
        objects = [obj for obj, where, _name in made if where == sheet]
        began = time.monotonic()
        lay_out(objects, sheet, side // args.smaller)
        print(f"{sheet}: {len(objects)} laid out, {time.monotonic() - began:.0f} s", flush=True)
    shapes(made, folder)
    beside(folder)
    if args.only_shapes:
        return
    for sheet, side in SHEETS.items():
        if args.sheet in (None, sheet):
            objects = [obj for obj, where, _name in made if where == sheet]
            for name in PASSES:
                paint(objects, sheet, side // args.smaller, name, args.samples, folder)
    if args.sheet in (None, "tiny"):
        corners([obj for obj, where, _name in made if where == "tiny"], args.samples, folder)


if __name__ == "__main__":
    main()
