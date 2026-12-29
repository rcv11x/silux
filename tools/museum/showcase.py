"""Puts the finished pieces in the museum's display cases, each looking at
whoever walks by, and gets their materials ready to be taken out of Blender.
"""

import importlib
import math

import bpy
import numpy as np
import plan
import surfaces
from mathutils import Vector
from pieces.parts import Facing
from plan import at
from room import BOARD_H, CABINET_H, SHELF
from shapes import box
from walk import Way

# The number of its case, and its file.
PIECES = {
    20: "calculator",
    21: "relay",
    22: "paper_tape",
    23: "drum",
    24: "transistor",
    25: "disc",
    26: "mouse",
    27: "microprocessor",
    28: "floppies",
    29: "suitcase",
    30: "compact_disc",
    31: "modem",
    32: "graphics_card",
    33: "memory_stick",
    34: "first_message",
    35: "wafer",
}
# What goes round in some of them: which shapes, the one whose middle and axis
# they turn by, and how many radians a second.
TURNS = {
    "compact_disc": (
        ("written", "mirror band", "label", "hub front", "hub back", "hole", "rim",
         "stacking ring", "matrix", "bar"),
        "written",
        0.55,
    ),
    "paper_tape": (("reel", "rolled"), "rolled", 0.9),
    "drum": (
        ("drum", "drum cap", "drum hole", "drum axle", "drum mark", "drum digit", "drum pulley"),
        "drum",
        9.0,
    ),
}  # fmt: skip
# The small ones, nearer the eye: how high the block under them is, how wide, how
# deep, where its middle is from theirs, and how far behind the glass it starts.
# Each has the block it needs, and no more: a small thing on a big one is lost.
RAISED = {
    "transistor": (0.100, 0.400, 0.310, (0.000, 0.012), 0.080),
    "mouse": (0.190, 0.300, 0.250, (0.006, 0.018), 0.050),
    "compact_disc": (0.170, 0.340, 0.170, (-0.031, 0.052), 0.060),
    "memory_stick": (0.215, 0.250, 0.205, (0.000, 0.000), 0.045),
    "microprocessor": (0.080, 0.600, 0.320, (0.000, 0.000), 0.100),
    "graphics_card": (0.150, 0.330, 0.250, (0.000, -0.014), 0.055),
}


def plain(name):
    return name.split(".")[0] if name.rsplit(".", 1)[-1].isdigit() else name


def looks_at(x, y, along):
    """Which way a case faces: to where the guard passes nearest. In radians,
    from looking down the plan."""
    way = Way()
    spots = [way.spot(far) for far in np.arange(0, way.far[-1], 0.1)]
    px, py = min(spots, key=lambda spot: math.hypot(spot[0] - x, spot[1] - y))
    if along == "x":
        return math.pi if py > y else 0.0
    return math.pi / 2 if px > x else -math.pi / 2


def fill(number, where, along):
    """Everything in one of the cases. Each object says whose it is, and what
    turns, round what: `museum_to_engine.collect` asks."""
    piece = importlib.import_module(f"pieces.{PIECES[number]}")
    angle = looks_at(*where, along)
    before = set(bpy.data.objects)
    foot = Vector(at(*where, SHELF))
    with Facing(foot, angle):
        cloth = surfaces.lining(f"board {number}", piece.SHOT.get("board", (0.080, 0.009, 0.015)))
        size = (plan.CASE[0] - 0.09, plan.CASE[1] - 0.09, BOARD_H)
        box("board", size, at(*where, CABINET_H), cloth, 0.004)
        if PIECES[number] in RAISED:
            high, wide, deep, (aside, back), behind = RAISED[PIECES[number]]
            # Square on, as everything is here: the glass is towards -Y.
            ahead = -(plan.CASE[1] / 2 - 0.015) + behind + deep / 2
            block = foot + Vector((0, ahead, 0))
            box("block", (wide, deep, high - 0.010), block, cloth, 0.004)
            # Its top is a slab with a line of shadow under it.
            box("block top", (wide + 0.012, deep + 0.012, 0.010), block + Vector((0, 0, high - 0.010)),
                cloth, 0.0025)  # fmt: skip
            beside, foot = block, block + Vector((-aside, -back, high))
        else:
            beside = foot
        if hasattr(piece, "beside"):
            piece.beside(beside)
        piece.build(foot)
    made = set(bpy.data.objects) - before
    for obj in made:
        obj["piece"] = number
    names, middle, speed = TURNS.get(PIECES[number], ((), None, 0.0))
    if names:
        axle = next(obj for obj in made if plain(obj.name) == middle)
        way = axle.rotation_euler.to_matrix() @ Vector((0, 0, 1))
        for obj in made:
            if plain(obj.name) in names:
                obj["spin"] = [*axle.location, *way, speed, -1e4]
    return made


def by_attribute(mat):
    """Materials ask where a point is in its own object and what colour the
    object has. Joined to others and moved to its place, only what is written
    on each corner still knows."""
    tree = mat.node_tree
    for node in list(tree.nodes):
        if node.type == "TEX_COORD":
            sockets, name, out = [node.outputs["Object"]], "own", "Vector"
        elif node.type == "OBJECT_INFO":
            sockets, name, out = [node.outputs["Color"]], "tint", "Color"
        else:
            continue
        for socket in sockets:
            for link in list(socket.links):
                told = tree.nodes.new("ShaderNodeAttribute")
                told.attribute_name = name
                tree.links.new(told.outputs[out], link.to_socket)


def write_down(mesh, colour):
    """Where each corner is in its own object, and its colour: before the mesh
    is moved to where it stands."""
    count = len(mesh.vertices)
    points = np.empty(count * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", points)
    mesh.attributes.new("own", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", points)
    tint = np.tile(np.array(colour, dtype=np.float32), count)
    mesh.attributes.new("tint", "FLOAT_COLOR", "POINT").data.foreach_set("color", tint)


def kind_of(mat):
    """`glow`, `glass` or `solid`: what is told by what its surface ends in."""
    nodes = mat.node_tree.nodes
    out = next(node for node in nodes if node.type == "OUTPUT_MATERIAL")
    last = out.inputs["Surface"].links[0].from_node
    # A dial of the great machine is its card and its lamp, added: see
    # `great_machine.lit`.
    if last.type == "EMISSION" or (last.type == "ADD_SHADER" and mat.name.startswith("tube")):
        return "glow"
    if any(node.type == "BSDF_TRANSPARENT" for node in nodes) and last.type == "MIX_SHADER":
        return "glass"
    clear = (node for node in nodes if node.type == "BSDF_PRINCIPLED")
    if any(node.inputs["Transmission Weight"].default_value > 0.6 for node in clear):
        return "glass"
    return "solid"
