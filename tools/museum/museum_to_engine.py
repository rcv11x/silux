"""Takes the museum round the first display case out of Blender for the engine:
its shapes, the light of its lamps worked out corner by corner, the guard's
round, and what one bumps into walking free.

    tools/museum/blender.sh tools/museum/museum_to_engine.py --out ../museo/salas --device HIP

The moon isn't in that light, only what it bounces: the engine works it out
itself, for the bars of the windows to have an edge on the floor. What is
switched on during the round (the great machine, the screen, the lanterns) is
worked out apart, for the engine to light it when its time comes.

`museum.npz` and `museum.json` come out; `pack_museum.py` puts them in the file
the engine reads.
"""

import argparse
import contextlib
import functools
import json
import math
import pathlib
import sys
import time
import warnings
import zlib

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
warnings.filterwarnings("ignore", category=DeprecationWarning)

import bmesh  # noqa: E402
import bpy  # noqa: E402
import cards  # noqa: E402
import details  # noqa: E402
import grey_museum  # noqa: E402
import numpy as np  # noqa: E402
import plan  # noqa: E402
import room as display  # noqa: E402
import showcase  # noqa: E402
import stage  # noqa: E402
from before import LIGHT, LIKE, NIGHT, Before, evened, healed, to_do  # noqa: E402
from finishes import FINISHES  # noqa: E402
from mathutils import Euler, Vector  # noqa: E402
from mathutils.kdtree import KDTree  # noqa: E402
from moves import SPARKS  # noqa: E402
from passes import Passes  # noqa: E402
from plan import at  # noqa: E402
from render_case import SHOTS  # noqa: E402
from shapes import box  # noqa: E402
from walk import brightness, eased, round_of  # noqa: E402

# The moment of the round everything is taken at: with all of it switched on,
# the cards on the floor and nothing broken yet.
MOMENT = grey_museum.TAKEN
FPS = 60
# What is lit apart, and in which room it is: see `room_of`.
MACHINE, SCREEN, LANTERNS = 1, 2, 3
SWITCHED = {"tube": MACHINE, "screen": SCREEN, "screen words": SCREEN, "lantern": LANTERNS}
SWITCHED |= {f"tube {what}": MACHINE for what in ("disc", "neon", "dial")}
# How something moves: the numbers `Moving::read` knows, in `scene.rs`.
SPIN, TRACK, FLOCK = 1, 2, 3
# How long the sides of a triangle can be, for light worked out at its corners.
FINE = {"grey wall": 0.17, "grey floor": 0.090, "stone": 0.11}
FINE |= {name: 0.17 for name in FINISHES} | {"ceiling": 0.24, "acoustic ceiling": 0.24}
FINE |= {"parquet": 0.090, "terrazzo": 0.090, "computer floor": 0.090, "marble": 0.095}
FINE |= {
    "walnut": 0.12,
    "door": 0.12,
    "sill": 0.10,
    "rubber": 0.20,
    "rail": 0.20,
    "frame": 0.20,
    "brass": 0.16,
    "balcony iron": 0.16,
    "balcony rail": 0.10,
    "grey thing": 0.060,
    "dark grey": 0.060,
    # Brighter where its bulb is: see `pack_museum.behind_glass`.
    "lantern": 0.022,
}
USUAL = 0.075
# What other things stand on, hang from or lean against. By each of them the light changes in a
# finger's breadth: a foot with no dark line under it floats.
LAID = ("grey wall", "grey floor", "stone", "ceiling", "acoustic ceiling", "marble", "black marble")
LAID += ("parquet", "terrazzo", "computer floor", "green enamel", "blue enamel", "concrete", "sill")
# And in the rooms that go apart, by how they end.
LAID_ENDS = (" plaster", " floor", " marble", " enamel", " paint", " concrete", " mortar", " wall")


def is_laid(name):
    return name in LAID or (name.endswith(LAID_ENDS) and not name.startswith("street "))


# How many corners are worked out at once, when it can be by parts: a tenth of them all. Each
# is there twice while it is its turn, and with more there wouldn't be memory left.
AT_ONCE = 3_000_000
# The pieces in the cases carry their colours at their corners too.
OF_A_PIECE = 0.007
# Those with a grain worth seeing, finer.
GRAINED = {"mouse wood": 0.0008, "other mouse wood": 0.0009, "calculator wood": 0.0035}
# The blank they are carved out of; and the paper and the tin beside it, that bend the light.
GRAINED |= {"mouse blank": 0.0011, "mouse drawing paper": 0.0045, "mouse tin": 0.0035}
GRAINED |= {"relay wood": 0.0040, "transistor wood": 0.0040, "polished brass": 0.0035}
GRAINED |= {"chip wood": 0.0040, "modem wood": 0.0040, "suitcase leather": 0.0035}
# And those of the guard's desk that don't need it: it is big, the grain of its
# wood comes from its sheet, and what is printed is there on its own.
GRAINED |= {"desk wood": 0.0280, "desk leather": 0.0088, "desk dark": 0.0300, "desk gilt": 0.0200}
GRAINED |= {"radio wood": 0.0080, "radio fibre": 0.0200, "radio dark": 0.0300, "newsprint": 0.0160}
GRAINED |= {
    "puzzle page": 0.0120,
    "chair wood": 0.0120,
    "chair steel": 0.0140,
    "jacket lining": 0.02,
}
# The guard's heater, his glove and what is sewn on his jacket.
GRAINED |= {f"fire {what}": 0.030 for what in ("enamel", "dark", "chrome", "flex")}
GRAINED |= {f"fire {what}": 1.0 for what in ("ink", "wire", "clay")}
GRAINED |= {f"fire trough {k}": 1.0 for k in range(8)}
GRAINED |= {"mitten wool": 0.200, "mitten darn": 0.200, "jacket thread": 0.200, "jacket pen": 0.020}
# The watchman's paint, chipped finer than the rest; his brass, and the cushion
# that sinks in creases.
GRAINED |= {
    f"tin {paint}": 0.0011
    for paint in ("navy", "red", "white", "black", "slate", "ochre", "coral", "rolled navy", "rolled black")
}  # fmt: skip
GRAINED |= {"penguin brass": 0.0016, "cushion velvet": 0.0018, "board green": 0.0024}
GRAINED |= {"fan plastic": 0.0012, "fan fluff": 0.0100, "card plastic": 0.0018}
GRAINED |= {"black anodised": 0.0020, "tab": 0.0100, "sleeve": 0.0120}
# The great machine and the tape cabinets are as long as a room: what is flat and
# wide in them, as the walls are, and what is small, as it was made.
GRAINED |= {f"machine {what}": 0.055 for what in ("black", "deck", "inside", "lino", "rubber")}
GRAINED |= {
    f"machine {what}": 0.040 for what in ("pine", "carton", "brass", "chrome", "steel", "card")
}
GRAINED |= {f"machine {what}": 0.030 for what in ("cable", "red cable", "pale cable", "leather")}
GRAINED |= {f"machine {what}": 0.200 for what in ("ink", "jack", "plate", "silver", "milk", "lens")}
GRAINED |= {"machine bakelite": 0.200, "machine red": 0.030, "machine tread": 0.040}
GRAINED |= {f"tape {what}": 0.060 for what in ("cream", "green", "slot", "dark", "rubber")}
GRAINED |= {
    f"tape {what}": 0.045 for what in ("chrome", "flange", "steel", "brown", "chalk", "red")
}
GRAINED |= {"tape ink": 0.200}
GRAINED |= {
    f"office {what}": 0.050 for what in ("grey", "green", "ivory", "black", "scope", "wood")
}
GRAINED |= {
    f"office {what}": 0.035 for what in ("chrome", "steel", "disc", "card", "paper", "carton")
}
GRAINED |= {
    f"office {what}": 0.035
    for what in ("rubber", "red", "blue", "tube", "pale", "bakelite", "brass")
}
GRAINED |= {
    f"office {what}": 0.200 for what in ("ink", "key", "lens", "copper", "enamelled", "ferrite")
}
GRAINED |= {f"office {what}": 1.0 for what in ("glass", "neon", "lamp", "go", "trace", "phosphor")}
GRAINED |= {
    f"office {what}": 0.035 for what in ("china", "yellow", "zinc", "water", "nylon", "cane")
}
GRAINED |= {f"office {what}": 0.200 for what in ("tape", "flex", "wool", "ember")}
GRAINED |= {f"office wax {what}": 0.200 for what in ("red", "blue", "green", "sun")}
GRAINED |= {"teletype page": 0.035, "telephone wheel": 0.035, "office dial": 0.200}
# What there is in the sandwich. Its bread and its ham, `grain.glsl` draws.
GRAINED |= {"lettuce": 0.0022, "tomato": 0.0016, "tomato skin": 0.0060}
# The operator's table, and the moth stuck in the log of the great machine.
GRAINED |= {f"work {what}": 0.030 for what in ("tape", "flange", "ring", "shade", "shade inside")}
GRAINED |= {f"work {what}": 0.020 for what in ("china", "pencil")}
GRAINED |= {f"work {what}": 0.200 for what in ("coffee", "stain ink", "stripe ink")}
GRAINED |= {"work bulb": 1.0}
GRAINED |= {f"moth {what}": 0.200 for what in ("wing", "band", "eye", "fur", "tape", "pen ink")}
# No light is worked out for what is clear, nor for what gives it.
GRAINED |= {f"{what} glass": 1.0 for what in ("machine", "tape", "last")}
GRAINED |= {f"tape {what}": 1.0 for what in ("strip", "amber", "lit green", "lit red")}
GRAINED |= {
    f"last {what}": 0.025 for what in ("board", "base", "ring", "mica", "plate", "gold", "steel")
}
# The stone of the fountain, that is as big as a car: its veins are two fingers wide.
GRAINED |= {"fountain marble": 0.026}
# A board as long as somebody is tall, that says nothing by itself.
GRAINED |= {"chip board": 0.070, "chip frame": 0.016, "chip mount": 0.050, "chip words": 0.200}
GRAINED |= {f"chip die {n}": 0.060 for n in range(6)}
# And cloth, whose threads are thinner than all of that, all of one colour.
EVEN = ("board ", "floppy cloth", "velvet", "chip velvet", "radio cloth", "jacket navy")
EVEN += ("jacket elbow",)
# What a bulb in its middle lights the same all round: each height, all of one
# light.
ALL_ROUND = ("lamp inside",)
# And what has one right inside: see `before.evened`.
ROUND_A_LAMP = ("last plate",)
# Clear things in them, and how much of the light stays on each.
CLOUDY = {"lucite": 0.12, "machine glass": 0.003, "tape glass": 0.006, "last glass": 0.004}
CLOUDY |= {"office glass": 0.006}
# What splits the light: how the engine tells one from another.
SPLIT = {"written side": 1, "wafer": 2, "die": 3}
# What writes itself, a letter after another, and the cursor that waits at its
# end.
TYPED = {"typed letters": 1, "typed cursor": 2}
# What gives a light of its own in the rooms, and is small.
GLOWING = ("tube", "pilot", "green trace", "neon", "cold blue", "screen", "grey exit", "lantern")
GLOWING += ("neon cyan", "neon sun")
# The little lamps of the machine and the console, and what they are set in.
PILOTS = ("tube neon", "office neon", "office lamp", "office go")
PANELS = ("machine black", "machine deck", "machine plate", "office ivory", "office black")
PANELS += ("office grey",)
# What is outside only has the sky's light: as much as this, on something white.
OUTSIDE = ("bark", "houses")
OF_THE_SKY = tuple(0.012 * c for c in display.NIGHT)
ROOMS = ("guard", "valves", "tapes", "courtyard")


def plain(name):
    return name.split(".")[0] if name.rsplit(".", 1)[-1].isdigit() else name


def room_of(x, y):
    """Which room a place of the scene is in: its number in `ROOMS`."""
    x, y = x + plan.FIRST_CASE[0], y + plan.FIRST_CASE[1]
    if y < 8.0:
        return 0
    if y >= 28.0:
        return 2
    return 1 if x < 11.0 else 3


def look_of(mat):
    """What an engine needs of one of the plain materials: what it scatters,
    what it reflects, how rough it is and what light it gives."""
    nodes = mat.node_tree.nodes
    glow = next((node for node in nodes if node.type == "EMISSION"), None)
    shader = next((node for node in nodes if node.type == "BSDF_PRINCIPLED"), None)
    if glow:
        colour, power = glow.inputs["Color"], glow.inputs["Strength"]
        much = power.default_value
        if power.is_linked:
            # `_glow` multiplies it by what each object says.
            much = power.links[0].from_node.inputs[1].default_value
        lit = tuple(c * much for c in colour.default_value[:3])
        if shader:
            # A dial with its lamp behind: the torch still falls on its card.
            tone = tuple(shader.inputs["Base Color"].default_value[:3])
            return tone, (0.04,) * 3, shader.inputs["Roughness"].default_value, lit
        return (0.0,) * 3, (0.0,) * 3, 1.0, lit
    base = shader.inputs["Base Color"].default_value[:3]
    metal = shader.inputs["Metallic"].default_value
    diffuse = tuple(c * (1 - metal) for c in base)
    shine = tuple(0.04 * (1 - metal) + c * metal for c in base)
    return diffuse, shine, shader.inputs["Roughness"].default_value, None


def spins(museum):
    """What goes round: its middle, its axis, how fast (radians a second) and
    since when."""
    found = {obj: (obj.location, axis, speed, -1e4) for obj, axis, speed, _b in museum.turning}
    middles = {}
    for reel, k, side in museum.reels:
        speed, start = 3.4 + (k * 7 % 5) * 0.35, grey_museum.REELS_START + k * 0.55
        # All the parts of a reel by the same point, to be one shape.
        middle = middles.setdefault((k, side), reel.location)
        found[reel] = (middle, (0.0, -1.0, 0.0), speed, start)
    for blade in museum.blades:
        found[blade] = (at(*museum.fan), (0.0, 1.0, 0.0), 2.4, -1e4)
    if not museum.valve:
        for part in (museum.chip, museum.mark, museum.back):
            found[part] = (museum.middle, (0.0, 0.0, 1.0), 0.10, -1e4)
    return found


def left_out(museum):
    """What only the video has: the numbers, and what flies or is still to fly."""
    out = {*museum.labels, *museum.sparks, museum.drop, museum.shade}
    return out | {museum.cards.object, museum.splinters.object}


def collect(museum, bare=False):
    """Every shape as plain triangles where it stands, joined by material and
    room but for what moves. `bare`, without what is in the cases."""
    graph = bpy.context.evaluated_depsgraph_get()
    out, moving = left_out(museum), spins(museum)
    if bare:
        out |= {obj for obj in bpy.data.objects if obj.get("piece", 0) in range(20, 36)}
    together, found, done, asked = {}, [], [], set()
    for obj in list(bpy.data.objects):
        if obj.type not in ("MESH", "CURVE", "FONT") or not obj.material_slots:
            if obj.type == "MESH":
                done.append(obj)
            continue
        done.append(obj)
        mat = obj.material_slots[0].material
        name, piece = plain(mat.name), obj.get("piece", 0)
        # What only cuts holes in others isn't seen.
        if obj in out or name == "night sky" or obj.hide_render:
            continue
        mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(graph), depsgraph=graph)
        if not mesh.vertices:
            continue
        if piece:
            showcase.write_down(mesh, obj.color)
            asked.add(mat)
        mesh.transform(obj.matrix_world)
        if obj.matrix_world.determinant() < 0:
            mesh.flip_normals()
        new = bpy.data.objects.new(name, mesh)
        new.color, new["piece"] = obj.color, piece
        for flag in ("camera", "diffuse", "glossy", "transmission", "shadow", "volume_scatter"):
            setattr(new, f"visible_{flag}", getattr(obj, f"visible_{flag}"))
        bpy.context.collection.objects.link(new)
        points = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", points)
        middle = points.reshape(-1, 3).mean(axis=0)
        # Round and round, along a track or in many pieces: see `moves.rs`.
        moves = ()
        if "flock" in obj:
            moves = (FLOCK, *(float(n) for n in obj["flock"]), *(0.0,) * 6)
        elif "track" in obj:
            moves = (TRACK, float(obj["track"]), *(0.0,) * 7)
        elif obj in moving:
            pivot, axis, speed, start = moving[obj]
            moves = (SPIN, *(round(float(v), 6) for v in (*pivot, *axis, speed, start)))
        elif "spin" in obj:
            moves = (SPIN, *obj["spin"])
        # What is as long as a street goes in stretches, for the rest not to be drawn.
        where = room_of(float(middle[0]), float(middle[1])), obj.get("stretch", 0)
        together.setdefault((name, piece, where, moves), []).append(new)
    # Not before: some are cut by others. All at once: one by one, Blender looks through
    # everything there is for each of them.
    bpy.data.batch_remove(done)
    for mat in asked:
        showcase.by_attribute(mat)
    for (name, _piece, _where, moves), group in sorted(together.items()):
        if len(group) > 1:
            with bpy.context.temp_override(
                active_object=group[0], selected_editable_objects=group, object=group[0]
            ):
                bpy.ops.object.join()
        found.append((group[0], name, list(moves) or None))
    # What each was made out of, that nobody has any more, takes gigabytes.
    bpy.data.batch_remove([mesh for mesh in bpy.data.meshes if not mesh.users])
    glow, pilots, things = _by_the_glow(found), _by_the_pilots(found), _by_the_things(found)
    for obj, name, moves in found:
        if moves and moves[0] == FLOCK:
            # All its pieces have to have as many corners.
            continue
        if obj.get("piece"):
            longest = 0.02 if name.startswith(EVEN) else GRAINED.get(name, OF_A_PIECE)
            _cut_up(obj.data, longest, name, [pilots] if name in PANELS else [])
        elif moves is None or moves[0] == TRACK:
            # What is behind the door is all lamps, and only seen through the gap.
            beside = [] if name.startswith(("eighties", "sign")) else [glow]
            _cut_up(obj.data, FINE.get(name, USUAL), name, beside + [things] * is_laid(name))
    return found


def _by_the_glow(found):
    """Where there is something small that gives light: beside it the light
    changes in a hand's breadth, and wants more corners to say so."""
    spots = []
    for obj, name, _spin in found:
        if name not in GLOWING:
            continue
        points = [v.co for v in obj.data.vertices]
        for edge in obj.data.edges:
            a, b = (points[v] for v in edge.vertices)
            steps = max(int((b - a).length / 0.04), 1)
            spots += [a.lerp(b, k / steps) for k in range(steps)]
    # On the service stairs there is nothing of the kind.
    return (_tree_of(spots, 2), 0.30, 0.022) if spots else None


def _by_the_pilots(found):
    """The same of the hundreds of little lamps of the panels: what each gives ends two
    fingers away, and with corners further apart than that it lit where there was none."""
    spots = [v.co for obj, name, _spin in found if name in PILOTS for v in obj.data.vertices]
    return (_tree_of(spots, 3), 0.55, 0.0080) if spots else None


def _by_the_things(found):
    """And of all that stands on a floor or by a wall: places of it, one to each three
    centimetres."""
    spots = []
    for obj, name, moves in found:
        if is_laid(name) or name in OUTSIDE or (moves and moves[0] == FLOCK):
            continue
        points = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
        obj.data.vertices.foreach_get("co", points)
        spots.append(np.unique(np.round(points.reshape(-1, 3) / 0.03).astype(np.int32), axis=0))
    if not spots:
        return None
    spots = np.unique(np.concatenate(spots), axis=0) * 0.03
    tree = KDTree(len(spots))
    for n, spot in enumerate(spots.tolist()):
        tree.insert(spot, n)
    tree.balance()
    return tree, 0.50, 0.020


def _tree_of(spots, digits):
    spots = list({tuple(round(c, digits) for c in spot) for spot in spots})
    tree = KDTree(len(spots))
    for n, spot in enumerate(spots):
        tree.insert(spot, n)
    tree.balance()
    return tree


def _cut_up(mesh, longest, name, near=None):
    """Smaller faces, for the light at their corners to say enough. Which way
    each corner looks is kept: see `_reshaped`."""
    with _reshaped(mesh) as shape:
        _smaller(shape, longest, name, near)


@contextlib.contextmanager
def _reshaped(mesh):
    """To change the mesh and keep which way each corner looks, as a way in space: a
    bevel writes its own down against the faces round it, and with other faces that
    says something else, and every worn edge comes out in scallops."""
    facing = np.empty(len(mesh.loops) * 3, dtype=np.float32)
    mesh.corner_normals.foreach_get("vector", facing)
    mesh.attributes.new("facing", "FLOAT_VECTOR", "CORNER").data.foreach_set("vector", facing)
    shape = bmesh.new()
    shape.from_mesh(mesh)
    yield shape
    shape.to_mesh(mesh)
    shape.free()
    facing = np.empty(len(mesh.loops) * 3, dtype=np.float32)
    mesh.attributes["facing"].data.foreach_get("vector", facing)
    mesh.attributes.remove(mesh.attributes["facing"])
    facing = facing.reshape(-1, 3)
    long = np.linalg.norm(facing, axis=1, keepdims=True)
    # One of no length leaves Blender's own there.
    mesh.normals_split_custom_set(np.where(long > 0.1, facing / np.maximum(long, 0.1), 0.0))


def _leave_out(mesh, gone):
    """Without the faces that `gone` says."""
    with _reshaped(mesh) as shape:
        faces = [face for face, goes in zip(shape.faces, gone.tolist(), strict=True) if goes]
        bmesh.ops.delete(shape, geom=faces, context="FACES")


def _corners(mesh):
    """Where each corner is, which way it looks and which face it is of."""
    points = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", points)
    verts, normals = np.empty(len(mesh.loops), np.int32), np.empty(len(mesh.loops) * 3, np.float32)
    mesh.loops.foreach_get("vertex_index", verts)
    mesh.corner_normals.foreach_get("vector", normals)
    sizes = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("loop_total", sizes)
    return points.reshape(-1, 3)[verts], normals.reshape(-1, 3), np.repeat(range(len(sizes)), sizes)


def _smaller(shape, longest, name, near):
    if name in ("grey floor", "parquet", "terrazzo", "computer floor"):
        # Nobody will see it from below.
        under = [face for face in shape.faces if face.normal.z < -0.5]
        bmesh.ops.delete(shape, geom=under, context="FACES")

    near = [each for each in near or () if each]

    def too_long(edge):
        long = edge.calc_length()
        if long > longest:
            return True
        middle = (edge.verts[0].co + edge.verts[1].co) / 2
        for tree, share, least in near:
            if long > least and long > max(share * tree.find(middle)[2], least):
                return True
        return False

    if name not in ("grey pane", "water", *OUTSIDE):
        for _ in range(11):
            long = [edge for edge in shape.edges if too_long(edge)]
            if not long:
                break
            bmesh.ops.subdivide_edges(shape, edges=long, cuts=1, use_grid_fill=True)


def changed(before, names, objects, spheres=(), around=True):
    """With what there was `before`: which of its corners each one is, and which faces are
    to be worked out again. Without it, all of them. See `before.py`."""
    if not before:
        return None, None
    told = [(name, *_corners(obj.data)) for name, obj in zip(names, objects, strict=True)]
    had, faces = to_do(before, told, spheres, around)
    many, all_there_are = (sum(map(of, faces)) for of in (np.count_nonzero, len))
    print(f"{many} faces of {all_there_are} are worked out", flush=True)
    return had, faces


def with_before(before, had, done, found, names):
    """Where nothing has changed, what there was; `found`, of each of the `names`, a list
    with what has been worked out of each object, and `done`, of which of its corners."""
    if not before:
        return found
    for n, (which, new) in enumerate(zip(had, done, strict=True)):
        for each, old in zip(found, before.values(which, names), strict=True):
            each[n] = np.where(new[:, None], each[n], old)
    return found


class Whole:
    """Everything that is baked, as one object: Blender gets the scene ready
    again for each one, and that takes longer than working the light out."""

    def __init__(self, objects, passes, faces=None):
        """Or only some of its `faces`, which ones of each object: the rest is there to be
        seen by them."""
        self.sizes, self.passes = [len(obj.data.loops) for obj in objects], passes
        self.rests = []
        copies = []
        for n, obj in enumerate(objects):
            if faces and not faces[n].any():
                # It stays where it is, for the others to see it.
                continue
            copy = obj.copy()
            copy.data = obj.data.copy()
            bpy.context.collection.objects.link(copy)
            # Where each corner comes from: joining them, their order is lost.
            count = len(copy.data.loops)
            for name, values in (("which", np.full(count, n)), ("corner", np.arange(count))):
                layer = copy.data.attributes.new(name, "INT", "CORNER")
                layer.data.foreach_set("value", values.astype(np.int32))
            if faces and not faces[n].all():
                rest = obj.copy()
                rest.data = obj.data.copy()
                bpy.context.collection.objects.link(rest)
                _leave_out(rest.data, faces[n])
                _leave_out(copy.data, ~faces[n])
                self.rests.append(rest)
            copies.append(copy)
            obj.hide_render = True
        self.objects, self.whole = objects, copies[0] if copies else None
        if not copies:
            return
        meshes = [copy.data for copy in copies]
        with bpy.context.temp_override(
            active_object=copies[0], selected_editable_objects=copies, object=copies[0]
        ):
            bpy.ops.object.join()
        # The objects go, but Blender keeps what they were made of: gigabytes.
        bpy.data.batch_remove(meshes[1:])
        layers = self.whole.data.color_attributes
        layers.active_color = layers.new(name="light", type="FLOAT_COLOR", domain="CORNER")
        points = np.empty(len(self.whole.data.vertices) * 3, dtype=np.float32)
        self.whole.data.vertices.foreach_get("co", points)
        self.shape = zlib.crc32(points)

    def kept(self, name, samples, parts, kind="DIFFUSE"):
        """`bake`, unless it was done already: see `passes.py`."""
        if not self.whole:
            return [np.zeros((size, 3), dtype=np.float32) for size in self.sizes]
        told = (self.shape, samples)
        return self.passes.get(name, told, self.sizes, lambda: self.bake(samples, parts, kind))

    def bake(self, samples, parts, kind="DIFFUSE"):
        """The light that falls on each corner of each object, before the colour
        of what it falls on: as much as something white would send back. Or, with
        other `parts` or another `kind`, what each corner is like."""
        scene, mesh = bpy.context.scene, self.whole.data
        scene.cycles.samples, scene.cycles.use_adaptive_sampling = samples, False
        options = scene.render.bake
        options.target, options.use_clear = "VERTEX_COLORS", False
        count = len(mesh.loops)
        mesh.color_attributes["light"].data.foreach_set("color", np.zeros(count * 4, np.float32))
        bpy.ops.object.select_all(action="DESELECT")
        self.whole.select_set(True)
        bpy.context.view_layer.objects.active = self.whole
        more = {"pass_filter": parts} if parts else {}
        bpy.ops.object.bake(type=kind, use_clear=False, **more)
        # Baking can leave the ones there were pointing to nothing.
        mesh = self.whole.data
        values = np.empty(count * 4, dtype=np.float32)
        mesh.color_attributes["light"].data.foreach_get("color", values)
        values = np.nan_to_num(values.reshape(-1, 4)[:, :3])
        which, corner = np.empty(count, dtype=np.int32), np.empty(count, dtype=np.int32)
        mesh.attributes["which"].data.foreach_get("value", which)
        mesh.attributes["corner"].data.foreach_get("value", corner)
        found = [np.zeros((size, 3), dtype=np.float32) for size in self.sizes]
        for n, into in enumerate(found):
            mine = which == n
            into[corner[mine]] = values[mine]
        return found

    @functools.cached_property
    def done(self):
        """Of each object, which of its corners are among the ones worked out."""
        found = [np.zeros(size, dtype=bool) for size in self.sizes]
        if not self.whole:
            return found
        mesh = self.whole.data
        which, corner = (np.empty(len(mesh.loops), dtype=np.int32) for _ in range(2))
        mesh.attributes["which"].data.foreach_get("value", which)
        mesh.attributes["corner"].data.foreach_get("value", corner)
        for n, into in enumerate(found):
            into[corner[which == n]] = True
        return found

    def close(self):
        for obj in filter(None, (self.whole, *self.rests)):
            mesh = obj.data
            bpy.data.objects.remove(obj)
            bpy.data.meshes.remove(mesh)
        for obj in self.objects:
            obj.hide_render = False


def _painted_over(mesh):
    """Blender only tells the light that falls on what scatters it, and a metal
    scatters none: its brass and its steel would come out in the dark. While the
    light is worked out they are paint of the same colour."""
    for k, mat in enumerate(mesh.materials):
        # Joining can leave a place with no material.
        nodes = mat.node_tree.nodes if mat else ()
        if not any(node.type == "BSDF_PRINCIPLED" for node in nodes):
            continue
        mat = mat.copy()
        for node in mat.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                metal = node.inputs["Metallic"]
                for link in list(metal.links):
                    mat.node_tree.links.remove(link)
                metal.default_value = 0.0
        mesh.materials[k] = mat


def shares(sizes, most=AT_ONCE):
    """Which ones go together, for no share to have more than `most` corners but where one
    has them by itself."""
    found, many = [set()], 0
    for n, size in enumerate(sizes):
        if found[-1] and many + size > most:
            found.append(set())
            many = 0
        found[-1].add(n)
        many += size
    return found


@contextlib.contextmanager
def nothing_glows():
    """What gives light by itself gives none: it is in the light of the lamps already, and
    in the moon's it would be there twice, and go away with a cloud."""
    told = []
    for mat in bpy.data.materials:
        for node in mat.node_tree.nodes if mat.node_tree else ():
            if node.type == "EMISSION" and not node.mute:
                told.append((node, "mute", False))
                node.mute = True
            elif node.type == "BSDF_PRINCIPLED":
                much = node.inputs["Emission Strength"]
                if not much.is_linked and much.default_value:
                    told.append((much, "default_value", much.default_value))
                    much.default_value = 0.0
    yield
    for whose, what, was in told:
        setattr(whose, what, was)


@contextlib.contextmanager
def dusty_skylight():
    """The glass over the courtyard, with a hundred years on it: of the night and of what the
    moon sends in, less than half gets through. Only for the light: what is seen of it, and
    the moon on the floor, are the engine's."""
    mat = bpy.data.materials.new("dusty skylight")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    clear, out = nodes.new("ShaderNodeBsdfTransparent"), nodes.new("ShaderNodeOutputMaterial")
    clear.inputs["Color"].default_value = (0.38, 0.40, 0.44, 1.0)
    mat.node_tree.links.new(clear.outputs[0], out.inputs["Surface"])
    a, b, c, d = plan.SKYLIGHT
    pane = box("dusty skylight", (c - a, d - b, 0.01), at((a + c) / 2, (b + d) / 2, 8.15), mat, 0.0)
    yield
    bpy.data.objects.remove(pane)


def idle(found, objects, faces):
    """All there is of the pieces that nothing is worked out of and that give no light: they
    are most of what there is in the museum, and nobody can tell from the rest whether they
    are there. `faces`, those that are worked out of each of the `objects`."""
    busy = {obj["piece"] for obj, of in zip(objects, faces) if obj.get("piece") and of.any()}
    for obj, name, _spin in found:
        nodes = obj.data.materials[0].node_tree.nodes
        if name in SWITCHED or any(node.type == "EMISSION" for node in nodes):
            busy.add(obj.get("piece"))
    return [obj for obj, _n, _s in found if obj.get("piece") and obj["piece"] not in busy]


@contextlib.contextmanager
def without(objects):
    """With those out of the scene, that takes gigabytes."""
    told = [(obj, obj.hide_render) for obj in objects]
    for obj in objects:
        obj.hide_render = True
    yield
    for obj, was in told:
        obj.hide_render = was


def light(museum, found, samples, passes, before=None, spheres=()):
    """What falls on everything: of the lamps that are always lit and of what
    the moon bounces, and apart, of what is switched on. With what there was
    `before`, only on what has changed, and in those `spheres`."""
    lamps = [obj for obj in bpy.data.objects if obj.type == "LIGHT"]
    switched = {*(lamp for lamp, _w, _b in museum.banks), museum.tv}
    switched |= {lamp for _face, lamp, _c in museum.lanterns}
    glowing = [obj for obj, name, _s in found if name in SWITCHED]
    # What these give changes all the time, and the engine works it out.
    for obj, name, _s in found:
        obj.hide_render = name in ("swinging bulb", "failing tube", "flying embers")
    # What gives light looks the same whatever falls on it.
    apart = ("grey pane", *OUTSIDE)
    objects = [
        obj
        for obj, name, _s in found
        if name not in apart and showcase.kind_of(obj.data.materials[0]) == "solid"
    ]
    world = bpy.context.scene.world.node_tree.nodes["Background"].inputs[1]
    sky = world.default_value

    def only(wanted, glow, night):
        for lamp in lamps:
            lamp.hide_render = lamp not in wanted
        for obj in glowing:
            obj.color = (1.0 if glow else 0.0, 0, 0, 1)
        world.default_value = night

    began = time.monotonic()

    def said(what):
        print(f"{what}: {time.monotonic() - began:.0f} s", flush=True)

    # The one that swings, the engine lights.
    others = {*switched, museum.moon, museum.moonbeam, museum.bulb}
    always = {lamp for lamp in lamps if lamp not in others}
    names, everything = [plain(obj.name) for obj in objects], found

    def by_parts(faces, *works):
        """What each of the `works` gives for those faces, a share of the objects at a time:
        all of them at once would take more memory than there is. And which corners of each
        object are of those faces."""
        sizes = [len(obj.data.loops) for obj in objects]
        faces = faces or [np.ones(len(obj.data.polygons), dtype=bool) for obj in objects]
        todo = [int(size * of.mean()) if len(of) else 0 for size, of in zip(sizes, faces)]
        found = [[np.zeros((size, 3), np.float32) for size in sizes] for _ in works]
        done = [np.zeros(size, dtype=bool) for size in sizes]
        away = idle(everything, objects, faces)
        for k, some in enumerate(shares(todo)):
            whole = Whole(objects, passes, [of & (n in some) for n, of in enumerate(faces)])
            if whole.whole:
                _painted_over(whole.whole.data)
            said(f"put together, without {len(away)} shapes")
            with without(away):
                for into, work in zip(found, works, strict=True):
                    for n, part in enumerate(work(whole, k)):
                        if n in some:
                            into[n] = part
            for n in some:
                done[n] = whole.done[n]
            whole.close()
        return found, done

    def moon(whole, k):
        only({museum.moon}, False, 0.0)
        with nothing_glows():
            part = whole.kept(f"moon-{k}", samples, {"INDIRECT"})
        said("the moon's")
        return part

    def beam(whole, k):
        only({museum.moonbeam}, False, 0.0)
        with nothing_glows():
            part = whole.kept(f"moonbeam-{k}", samples, {"DIRECT", "INDIRECT"})
        said("the moon's on the last case")
        return part

    def always_on(whole, k):
        only(always, False, sky)
        part = whole.kept(f"lamps-{k}", samples, {"DIRECT", "INDIRECT"})
        said("the lamps")
        return part

    def switched_on(whole, k):
        only(switched, True, 0.0)
        part = whole.kept(f"switched-{k}", samples, {"DIRECT", "INDIRECT"})
        said("what is switched on")
        return part

    # What the moon gives is kept by itself too, for a cloud to take it away: of all of the
    # museum, if what there was before doesn't tell it from the rest.
    told = bool(before and before.has_night)
    if before and not told:
        ((night,), _all) = by_parts(None, moon)
    had, faces = changed(before, names, objects, spheres)
    if before:
        before.forget()
    if before and not told:
        (more, steady, later), done = by_parts(faces, beam, always_on, switched_on)
    else:
        (night, more, steady, later), done = by_parts(faces, moon, beam, always_on, switched_on)
    night = [a + b for a, b in zip(night, more, strict=True)]
    steady = [a + b for a, b in zip(steady, night, strict=True)]
    if told:
        all_of_it = [steady, later, night]
        steady, later, night = with_before(before, had, done, all_of_it, (*LIGHT, NIGHT))
    else:
        steady, later = with_before(before, had, done, [steady, later], LIGHT)
    lit = {}
    for obj, all_ in zip(objects, zip(steady, later, night, strict=True), strict=True):
        points, normals, _face = _corners(obj.data)
        lit[obj.name] = tuple(healed(points, normals, all_)) if len(points) else all_
    return lit


def looks(found, passes, before=None):
    """What each corner of the pieces is like: what it scatters, what it
    reflects and how rough it is, out of materials of forty nodes. What there is
    round it doesn't change that."""
    objects = [
        obj
        for obj, _name, _s in found
        if obj.get("piece") and showcase.kind_of(obj.data.materials[0]) == "solid"
    ]
    if not objects:
        return {}
    began = time.monotonic()
    names = [plain(obj.name) for obj in objects]
    had, faces = changed(before, names, objects, around=False)
    whole = Whole(objects, passes, faces)
    working = {obj["piece"] for obj, of in zip(objects, faces or ()) if of.any()}
    others = [obj for obj, _n, _s in found if faces and obj.get("piece") not in working]
    with without(others):
        every = [
            whole.kept("colour", 16, {"COLOR"}),
            whole.kept("shine", 16, {"COLOR"}, "GLOSSY"),
            whole.kept("rough", 16, set(), "ROUGHNESS"),
        ]
    every = with_before(before, had, whole.done, every, LIKE)
    whole.close()
    print(f"what the pieces are like: {time.monotonic() - began:.0f} s", flush=True)
    return dict(zip([obj.name for obj in objects], zip(*every, strict=True), strict=True))


def framed(mesh, points):
    """Where what splits the light has its middle, and which way its own X and Y
    go: worked out from where its corners were in it and where they are."""
    own = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.attributes["own"].data.foreach_get("vector", own)
    own = np.column_stack([own.reshape(-1, 3)[:, :2], np.ones(len(points))])
    found, *_ = np.linalg.lstsq(own.astype(np.float64), points.astype(np.float64), rcond=None)
    x, y, middle = found
    return [*middle.tolist(), *(x / np.linalg.norm(x)).tolist(), *(y / np.linalg.norm(y)).tolist()]


def arrays(found, lit, like):
    """Every corner of every triangle, and what is said of each shape."""
    data, about = {}, []
    for n, (obj, name, moves) in enumerate(found):
        mesh = obj.data
        mesh.calc_loop_triangles()
        loops = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
        mesh.loop_triangles.foreach_get("loops", loops)
        verts = np.empty(len(mesh.loops), dtype=np.int32)
        mesh.loops.foreach_get("vertex_index", verts)
        points = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", points)
        points = points.reshape(-1, 3)
        normals = np.empty(len(mesh.loops) * 3, dtype=np.float32)
        mesh.corner_normals.foreach_get("vector", normals)
        nothing = np.zeros((len(mesh.loops), 3), dtype=np.float32)
        steady, later, night = lit.get(obj.name, (nothing, nothing, nothing))
        if name in ALL_ROUND:
            own = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
            mesh.attributes["own"].data.foreach_get("vector", own)
            _, ring = np.unique(own.reshape(-1, 3)[verts][:, 2].round(4), return_inverse=True)
            steady, later = (
                np.stack([np.bincount(ring, a[:, k]) / np.bincount(ring) for k in range(3)], 1)[
                    ring
                ]
                for a in (steady, later)
            )
        if name in ROUND_A_LAMP:
            around = (points[verts], normals.reshape(-1, 3))
            steady, later, night = evened(*around, (steady, later, night))
        if name in OUTSIDE:
            steady = nothing + np.array(OF_THE_SKY, dtype=np.float32)
        if "told" in mesh.attributes:
            # How each thing alight comes on: see `great_machine.tell`.
            told = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
            mesh.attributes["told"].data.foreach_get("vector", told)
            later = told.reshape(-1, 3)[verts]
        data[f"{n}-point"] = points[verts]
        data[f"{n}-normal"] = normals.reshape(-1, 3)
        data[f"{n}-corner"] = loops
        data[f"{n}-steady"] = steady.astype(np.float16)
        data[f"{n}-later"] = later.astype(np.float16)
        data[f"{n}-night"] = night.astype(np.float16)
        middle = points.mean(axis=0)
        room = room_of(float(middle[0]), float(middle[1]))
        piece = obj.get("piece", 0)
        kind = "glass" if name == "grey pane" else showcase.kind_of(mesh.materials[0])
        nothing_at_all = ((0,) * 3, (0,) * 3, 0, None)
        if kind == "glass" or (piece and kind == "solid"):
            look = nothing_at_all
        else:
            look = look_of(mesh.materials[0])
        diffuse, shine, rough, glow = look
        if obj.name in like:
            for what, values in zip(("diffuse", "shine", "rough"), like[obj.name], strict=True):
                if name.startswith(EVEN):
                    values = np.tile(values.mean(axis=0), (len(values), 1))
                data[f"{n}-{what}"] = values.astype(np.float16)
        about.append(
            {
                "name": name,
                "room": room,
                "diffuse": diffuse,
                "shine": shine,
                "rough": rough,
                "glow": glow,
                "switch": SWITCHED.get(name.replace("the S", "chip"), 0),
                "moves": moves,
                "piece": piece,
            }
        )
        if name in TYPED:
            about[-1]["typed"] = TYPED[name]
        if piece and kind == "glass":
            about[-1]["cloudy"] = CLOUDY.get(name, 0.02)
        if piece and name in SPLIT:
            about[-1]["split"] = SPLIT[name]
            about[-1]["frame"] = framed(mesh, points)
    return data, about


def held(now, eye, heading, tilt, away):
    """Where the torch is, where it points and how strong it is: the same as
    `render_walk.Torch`, which moves Blender's."""
    turned = Euler((math.pi / 2 + tilt, 0, heading - math.pi / 2)).to_matrix()
    hand = Vector(eye) + turned @ Vector((-0.26, -0.24, -0.10))
    target = Vector(eye) + turned @ Vector((0, 0, -away))
    watts = 150 * min(max((away / 2.6) ** 1.3, 0.25), 6.0)
    there = eased((now - 9.4) / 1.4) * (1 - eased((now - 17.0) / 1.4))
    if there > 0:
        first, last = SHOTS["A"]["torch"], SHOTS["B"]["torch"]
        share = eased((now - 12.2) / 4.0)
        where = Vector(first[0]).lerp(Vector(last[0]), share)
        to = Vector(first[1]).lerp(Vector(last[1]), share)
        power = first[2] + (last[2] - first[2]) * share
        hand, target = hand.lerp(where, there), target.lerp(to, there)
        watts += (power - watts) * there
    return [*hand, *target, watts]


def round_frames():
    """The round, `FPS` pictures a second: the eye, where it looks, the lens,
    the torch, how bright it is seen, the room it is in and how much the head
    leans."""
    frames = []
    for picture in round_of(FPS):
        eye = at(*picture["eye"])
        heading, tilt = picture["heading"], picture["tilt"]
        hand_heading, hand_tilt, away = picture["torch"]
        flat = math.cos(tilt)
        ahead = (math.cos(heading) * flat, math.sin(heading) * flat, math.sin(tilt))
        room = {"ending": 3}.get(picture["room"])
        room = ROOMS.index(picture["room"]) if room is None else room
        frames.append(
            [
                *eye,
                *(e + a * away for e, a in zip(eye, ahead)),
                picture["lens"],
                *held(picture["t"], eye, hand_heading, hand_tilt, away),
                brightness(picture["t"]),
                float(room),
                picture["roll"],
            ]
        )
    return frames


def ground():
    """What one bumps into, and the rooms, in the scene's metres: rectangles as left,
    bottom, right, top."""
    dx, dy = plan.FIRST_CASE

    def moved(box):
        left, bottom, right, top = box
        return [left - dx, bottom - dy, right - dx, top - dy]

    posts = [
        ("card", px - 0.14, py - 0.14, px + 0.14, py + 0.14)
        for (px, py), _facing in cards.POSTS.values()
    ]
    # The first case, with its posts and what shades it, is one more thing.
    return {
        "solid": [
            moved(entry[1:]) for entry in [*plan.footprints(), *details.footprints(), *posts]
        ],
        "rooms": [moved(plan.ROOMS[name][:4]) for name in ROOMS],
    }


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    stage.add_arguments(parser, samples=192)
    parser.add_argument("--grey", action="store_true", help="the building in grey boxes too")
    parser.add_argument(
        "--bare", action="store_true", help="nothing in the cases, for a quick look"
    )
    parser.add_argument(
        "--before", metavar="FOLDER", help="the museum whose light is kept where nothing changes"
    )
    parser.add_argument(
        "--again",
        metavar="X,Y,Z,FAR",
        action="append",
        default=[],
        help="with --before: where the light itself changes, as in the plan, and how far",
    )
    args = parser.parse_args(argv)
    folder = pathlib.Path(args.out).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    stage.new_scene(args)
    display.night_sky(0.12)
    museum = grey_museum.Museum(finished=not args.grey)
    museum.show(MOMENT, at(20.3, 14.55, 1.6))
    bpy.context.view_layer.update()
    began = time.monotonic()
    found = collect(museum, args.bare)
    corners = sum(len(obj.data.loops) for obj, _name, _spin in found)
    print(f"{len(found)} shapes, {corners} corners: {time.monotonic() - began:.0f} s", flush=True)
    stage.prepare(args, 0.0)
    bpy.context.scene.cycles.use_denoising = False
    passes, before, spheres = Passes(folder), None, []
    if args.before:
        there = pathlib.Path(args.before).resolve()
        told = json.loads((there / "museum.json").read_text("utf-8"))
        before = Before(there, [shape["name"] for shape in told["shapes"]])
        for sphere in args.again:
            x, y, z, far = map(float, sphere.split(","))
            spheres.append((*at(x, y, z), far))
    like = looks(found, passes, before)
    # What was asked for of the pieces isn't what is gone of the museum.
    if before:
        before.asked[:] = False
    with dusty_skylight():
        lit = light(museum, found, args.samples, passes, before, spheres)
    data, about = arrays(found, lit, like)
    data["tracks"], data["poses"] = museum.tracks.packed()
    np.savez(folder / "museum.npz", **data)
    way = museum.moon.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    told = {
        "shapes": about,
        "moment": MOMENT,
        "fps": FPS,
        "round": round_frames(),
        "ground": ground(),
        "moon": [*way, *(2.6 * c for c in display.NIGHT)],
        "lamps": museum.lamps,
        "drip": museum.drip,
        "sparks": [[when, strong] for when, strong, _place in SPARKS],
        "switches": [
            [grey_museum.MACHINE_STARTS, grey_museum.MACHINE_STARTS + 4.2],
            [grey_museum.SCREEN_ON, grey_museum.SCREEN_ON + 0.7],
            [-2.0, -1.0],
        ],
    }
    (folder / "museum.json").write_text(json.dumps(told) + "\n", encoding="utf-8")
    passes.over()
    size = (folder / "museum.npz").stat().st_size / 1e6
    print(f"museum.npz: {size:.0f} MB, {time.monotonic() - began:.0f} s", flush=True)


if __name__ == "__main__":
    main()
