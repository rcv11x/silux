"""The machine in the first display case: a desk computer with valves, from a
1950s that never was. No real model was followed.

Seen from the front, it faces -Y: a sloping desk with the ten figures' keys
in a fan, a panel over it with the number, a needle and the lamps, and an
open deck behind with the valves. `at` is where its feet stand.
"""

import math
import random

import bmesh
import bpy
import surfaces
from shapes import (
    add,
    box,
    emission,
    extruded,
    lamp,
    lathe,
    lathe_mesh,
    material,
    printed_round,
    ribbon,
    rod,
    rod_profile,
    text,
    thin_glass,
    tube,
)
from valve import materials as valve_materials
from valve import valve

ORANGE = (1.0, 0.30, 0.055)
FOOT = 0.012
# The outline from the side, (y, z) over the feet.
DESK_FRONT, DESK_BACK = (-0.215, 0.036), (-0.052, 0.076)
PANEL_TOP = (-0.020, 0.164)
DECK_Z = 0.152
WIDTH = 0.560


def materials(aged=False):
    """In grey, but for what tells a valve from a bullet; `aged`, with the
    real ones over it."""
    grey = _in_grey()
    return {**grey, **_aged()} if aged else grey


def _aged():
    return {
        "fine valves": valve_materials(),
        # Where hands rest: the lip of the desk, under the figures and under
        # the orders, and the edge by the knobs.
        "body": surfaces.painted_metal(
            "body",
            (0.034, 0.098, 0.112),
            wear=0.72,
            reach=0.0150,
            rubbed=(
                ((-0.170, -0.196, 0.915), (0.105, 0.030, 0.030)),
                ((-0.020, -0.196, 0.915), (0.070, 0.026, 0.026)),
                ((0.205, -0.190, 0.920), (0.050, 0.034, 0.026)),
            ),
        ),
        # And the cheek by the lever, where the other hand holds on.
        "trim": surfaces.painted_metal(
            "trim",
            (0.060, 0.066, 0.058),
            wear=0.62,
            rubbed=(((0.297, -0.020, 1.050), (0.030, 0.060, 0.020)),),
        ),
        # Black, like the name plate, for the brass rims to stand out on it.
        "key plate": surfaces.painted_metal(
            "key plate", (0.0125, 0.0135, 0.0150), wear=0.25, dust=0.12, reach=0.0016
        ),
        "cheek": surfaces.varnished_wood("cheek", dark=0.62, along="Y"),
        "accent key": surfaces.worn_key("accent key", (0.46, 0.105, 0.012), 0.0110),
        "round light": surfaces.worn_key("round light", (0.50, 0.44, 0.31), 0.0135),
        "wide dark": surfaces.worn_key("wide dark", (0.014, 0.012, 0.011), 0.0110),
        "wide light": surfaces.worn_key("wide light", (0.46, 0.40, 0.28), 0.0110),
        "key ink": surfaces.worn_figure("key ink", (0.020, 0.017, 0.015)),
        "key chalk": surfaces.worn_figure("key chalk", (0.70, 0.66, 0.56)),
        "deck": surfaces.brushed_aluminium("deck"),
        "steel": surfaces.brushed_aluminium("steel", dust=0.25),
        "brass": surfaces.brass("brass"),
        "dark key": surfaces.bakelite("dark key", (0.014, 0.012, 0.011)),
        "light key": surfaces.bakelite("light key", (0.46, 0.40, 0.28)),
        "bakelite": surfaces.bakelite("bakelite"),
        # Behind the figures' wheels: as scratched as the rest, it looked like
        # broken glass.
        "well": surfaces.bakelite("well", dust=0.25, touched=0.12),
        "ball": surfaces.bakelite("ball", (0.115, 0.012, 0.008)),
        "dial": surfaces.lit_card(),
        "amber": surfaces.pilot_lens("amber lens", True),
        "off lamp": surfaces.pilot_lens("dark lens", False),
        "paper": surfaces.old_paper("paper"),
        "cloth cable": surfaces.braided_cloth("cloth cable"),
        "dark cable": surfaces.braided_cloth(
            "dark cable", (0.105, 0.070, 0.045), (0.022, 0.016, 0.012)
        ),
        "plate": surfaces.painted_metal("plate", (0.045, 0.047, 0.050), wear=0.45),
    }


def _in_grey():
    return {
        "body": material("body", 0.30, 0.42),
        "trim": material("trim", 0.075, 0.40),
        "deck": material("deck", 0.36, 0.24, 0.9),
        "steel": material("steel", 0.55, 0.28, 0.9),
        "brass": material("brass", (0.62, 0.42, 0.18), 0.28, 1.0),
        "dark key": material("dark key", 0.035, 0.26),
        "light key": material("light key", 0.50, 0.30),
        "key plate": material("key plate", 0.075, 0.40),
        "cheek": material("cheek", 0.115, 0.38),
        "accent key": material("accent key", 0.20, 0.30),
        "round light": material("round light", 0.50, 0.30),
        "wide dark": material("wide dark", 0.035, 0.26),
        "wide light": material("wide light", 0.50, 0.30),
        "key ink": material("key ink", 0.02, 0.5),
        "key chalk": material("key chalk", 0.72, 0.5),
        "bakelite": material("bakelite", 0.030, 0.22),
        "well": material("well", 0.030, 0.22),
        "paper": material("paper", 0.72, 0.75),
        "ball": material("ball", 0.22, 0.20),
        "ink": material("ink", 0.02, 0.5),
        "chalk": material("chalk", 0.72, 0.5),
        "cloth cable": material("cloth cable", (0.30, 0.20, 0.10), 0.92),
        "dark cable": material("dark cable", 0.05, 0.92),
        "plate": material("plate", 0.085, 0.42, 0.6),
        "mica": material("mica", 0.62, 0.35),
        "wire": material("wire", 0.50, 0.30, 1.0),
        "hot": emission("hot", ORANGE, 6.0),
        "warm": emission("warm", ORANGE, 5.0),
        "big glass": thin_glass("big glass", (0.985, 0.985, 0.975)),
        "small glass": thin_glass("small glass", (0.985, 0.985, 0.975), silvered=(0.0475, 0.0550)),
        "medium glass": thin_glass(
            "medium glass", (0.985, 0.985, 0.975), silvered=(0.0720, 0.0815)
        ),
        "dial": emission("dial", (1.0, 0.80, 0.50), 0.22),
        "amber": emission("amber", (1.0, 0.30, 0.02), 1.25),
        "off lamp": material("off lamp", (0.16, 0.06, 0.02), 0.18),
    }


# -- valves -------------------------------------------------------------------


class Valve:
    """One kind of valve: its parts, shared by every one of its kind. Sizes
    are of the glass, which starts over its base."""

    def __init__(self, mats, glass, radius, height, base, plate, tip=False, cap=False):
        self.mats, self.radius, self.height, self.base = mats, radius, height, base
        self.plate, self.cap = plate, cap
        r, h = radius, height
        outline = [(r * 0.86, 0.0), (r * 0.97, h * 0.03), (r, h * 0.09), (r, h * 0.70)]
        dome = h - h * 0.70
        for step in range(1, 9):
            a = math.pi / 2 * step / 8
            outline.append((max(r * math.cos(a), 0.0), h * 0.70 + dome * math.sin(a)))
        if tip:
            # Where the glass was sealed: a small point.
            outline = outline[:-2] + [
                (r * 0.17, h * 0.985),
                (r * 0.10, h * 1.02),
                (r * 0.045, h * 1.055),
                (0, h * 1.065),
            ]
        self.glass = lathe_mesh("glass", outline, glass, 56)
        lower, upper = plate
        self.disc = lathe_mesh(
            "mica disc", [(0, 0), (r * 0.86, 0), (r * 0.86, 0.0005), (0, 0.0005)], mats["mica"], 32
        )
        tall = (upper - lower) * h
        half = r * 0.44
        self.body = lathe_mesh(
            "plate",
            [(half * 0.94, 0), (half, tall * 0.02), (half, tall * 0.98), (half * 0.94, tall)],
            mats["plate"],
            20,
        )
        self.sleeve = lathe_mesh(
            "cathode", rod_profile(r * 0.105, tall + h * 0.10, 0.0002), mats["hot"], 14
        )
        self.ring = lathe_mesh(
            "base glow",
            [(r * 0.16, 0), (r * 0.52, 0), (r * 0.52, 0.0004), (r * 0.16, 0.0004)],
            mats["warm"],
            24,
        )

    def stand(self, at, turn=0.0, watts=0.1):
        x, y, z = at
        mats, r, h = self.mats, self.radius, self.height
        if self.base:
            lathe(
                "valve base",
                [
                    (r * 0.90, 0),
                    (r * 0.94, 0.001),
                    (r * 0.94, self.base * 0.90),
                    (r * 0.88, self.base),
                    (0, self.base),
                ],
                mats["bakelite"],
                (x, y, z),
            )
        z += self.base
        lower, upper = (z + part * h for part in self.plate)
        add("glass", self.glass, None, (x, y, z), (0, 0, turn))
        add("plate", self.body, None, (x, y, lower), (0, 0, turn))
        # The plate's wings, a folded sheet either side of it.
        for side in (0, math.pi):
            a = turn + side
            box(
                "wing",
                (r * 0.42, 0.0005, (upper - lower) * 0.96),
                (
                    x + math.cos(a) * r * 0.60,
                    y + math.sin(a) * r * 0.60,
                    lower + (upper - lower) * 0.02,
                ),
                mats["plate"],
                0.0,
                (0, 0, a),
            )
        for level in (lower - h * 0.012, upper + h * 0.008):
            add("mica disc", self.disc, None, (x, y, level))
        add("cathode", self.sleeve, None, (x, y, (lower + upper) / 2))
        add("base glow", self.ring, None, (x, y, lower - h * 0.055))
        # What holds it all: wires from the foot to the top disc.
        for k in range(6):
            a = turn + 0.35 + k * math.pi / 3
            wx, wy = x + math.cos(a) * r * 0.70, y + math.sin(a) * r * 0.70
            rod(
                "support",
                max(r * 0.022, 0.00022),
                (upper - lower) + h * 0.10,
                (wx, wy, (lower + upper) / 2 - h * 0.03),
                mats["wire"],
                "Z",
                0.0,
                8,
            )
            fx, fy = x + math.cos(a) * r * 0.42, y + math.sin(a) * r * 0.42
            tube(
                "lead",
                [
                    (fx, fy, z + 0.001),
                    ((fx + wx) / 2, (fy + wy) / 2, z + h * 0.05),
                    (wx, wy, lower - h * 0.02),
                ],
                max(r * 0.02, 0.0002),
                mats["wire"],
                4,
            )
        # The light it gives: most of it from under the plate.
        for level, share in ((lower - h * 0.07, 0.65), (upper + h * 0.05, 0.35)):
            lamp("POINT", "valve", watts * share, ORANGE, (x, y, level), shadow_soft_size=r * 0.16)
        if self.cap:
            top = z + h
            lathe(
                "cap",
                [(0.0048, -0.002), (0.0052, 0), (0.0052, 0.0075), (0.0042, 0.0088), (0, 0.0088)],
                mats["steel"],
                (x, y, top),
                steps=24,
            )
            return (x, y, top + 0.0088)
        return (x, y, z + h)


# -- the machine --------------------------------------------------------------


def machine(mats, at, watts=0.10):
    ox, oy, oz = at

    def here(x, y, z):
        return (ox + x, oy + y, oz + FOOT + z)

    _chassis(mats, here)
    _keyboard(mats, here)
    _panel(mats, here)
    caps = _deck(mats, here, watts)
    _printer(mats, here)
    _cables(mats, here, caps)


def _chassis(mats, here):
    body, trim = mats["body"], mats["trim"]
    outline = [
        (-0.208, 0.0),
        DESK_FRONT,
        DESK_BACK,
        PANEL_TOP,
        (-0.004, 0.164),
        (-0.004, DECK_Z),
        (0.214, DECK_Z),
        (0.214, 0.0),
    ]
    extruded("body", outline, WIDTH, body, here(0, 0, 0), 0.005)
    # Walnut cheeks in one long curve, as the good radios had.
    curve = [
        (-0.226, 0.010),
        (-0.240, 0.034),
        (-0.222, 0.058),
        (-0.170, 0.072),
        (-0.105, 0.086),
        (-0.072, 0.112),
        (-0.050, 0.158),
        (-0.018, 0.190),
        (0.030, 0.192),
        (0.090, 0.182),
        (0.170, 0.174),
        (0.224, 0.150),
        (0.232, 0.090),
    ]
    for _round in range(3):
        cut = [curve[0]]
        for (y0, z0), (y1, z1) in zip(curve, curve[1:]):
            cut += [(y0 * 0.75 + y1 * 0.25, z0 * 0.75 + z1 * 0.25)]
            cut += [(y0 * 0.25 + y1 * 0.75, z0 * 0.25 + z1 * 0.75)]
        curve = [*cut, curve[-1]]
    cheek = [(-0.214, -0.004), *curve, (0.226, -0.004)]
    for side in (-1, 1):
        at = here(side * (WIDTH / 2 + 0.010), 0, 0)
        extruded("cheek", cheek, 0.020, mats["cheek"], at, 0.004)
        # Slots to let the heat out.
        for k in range(7):
            box(
                "slot",
                (0.002, 0.010, 0.062),
                here(side * (WIDTH / 2 + 0.0202), 0.070 + k * 0.020, 0.050),
                mats["bakelite"],
                0.0009,
            )
    deck = [(-0.002, 0), (-0.002, 0.0022), (0.212, 0.0022), (0.212, 0)]
    extruded("deck", deck, WIDTH - 0.004, mats["deck"], here(0, 0, DECK_Z), 0.0008)
    for x in (-0.24, 0.24):
        for y in (-0.17, 0.17):
            rod("foot", 0.015, FOOT, here(x, y, -FOOT / 2), trim, "Z")


TILT = math.atan2(DESK_BACK[1] - DESK_FRONT[1], DESK_BACK[0] - DESK_FRONT[0])


def _on_desk(here, x, along, up):
    """A point of the sloping desk, `along` it from its front."""
    y = DESK_FRONT[0] + along * math.cos(TILT) - up * math.sin(TILT)
    z = DESK_FRONT[1] + along * math.sin(TILT) + up * math.cos(TILT)
    return here(x, y, z)


# How much each figure is used, from 1 to 9: low ones start most numbers, and
# five is half of everything.
USE_OF_FIGURE = (1.0, 0.86, 0.68, 0.50, 0.80, 0.44, 0.38, 0.34, 0.42)
# The orders, from the front row to the back one, with how much each is used.
ORDERS = (
    (("C", 0.62), ("=", 0.92)),
    (("+", 1.00), ("−", 0.58)),
    (("×", 0.46), ("÷", 0.30)),
    (("M", 0.18), ("R", 0.24)),
)


def _sign(sign, mat, here, x, along):
    """A sign on its key. The four of arithmetic are drawn, thick and wide: a
    font's division, small and seen aslant, was taken for another plus."""
    top, turn = 0.01404, (TILT, 0, 0)

    def bar(wide, deep, off=0.0, spin=0.0):
        where = _on_desk(here, x, along + off, top)
        made = box("order", (wide, deep, 0.00012), where, mat, 0.0)
        made.rotation_mode = "ZYX"
        made.rotation_euler = (TILT, 0, spin)
        return made

    def dot(off):
        where = _on_desk(here, x, along + off, top)
        return lathe(
            "order", [(0.00135, 0), (0.00135, 0.00012), (0, 0.00012)], mat, where, turn, 24
        )

    if sign == "+":
        return [bar(0.0100, 0.0017), bar(0.0017, 0.0100)]
    if sign == "−":
        return [bar(0.0100, 0.0017)]
    if sign == "×":
        return [bar(0.0108, 0.0017, spin=s * math.pi / 4) for s in (-1, 1)]
    if sign == "÷":
        return [bar(0.0112, 0.0015), dot(0.0041), dot(-0.0041)]
    if sign == "=":
        return [bar(0.0096, 0.0016, off) for off in (-0.0020, 0.0020)]
    return [text("order", sign, 0.0125, mat, _on_desk(here, x, along, top), turn)]


def _arch(half, low, outer=0.1400, inner=0.0500, corner=0.0070):
    """The outline of the figures' plate, (x, y) from the middle of its arcs:
    an arch `half` as wide as it is, cut straight at `low`, with a bite out of
    it for the hand. Its corners are rounded."""
    top = math.asin(half / outer)
    bite = math.acos(low / inner)
    right = [(outer * math.sin(top * k / 24), outer * math.cos(top * k / 24)) for k in range(25)]
    right += [(half, low), (inner * math.sin(bite), low)]
    right += [
        (inner * math.sin(bite * (1 - k / 24)), inner * math.cos(bite * (1 - k / 24)))
        for k in range(1, 25)
    ]
    # The three corners: the shoulder, the foot and where the bite begins.
    sharp, rounded = {24, 25, 26}, []
    for i, (x, y) in enumerate(right):
        if i not in sharp:
            if all(math.dist((x, y), right[j]) > corner for j in sharp):
                rounded.append((x, y))
            continue
        ends = []
        for step in (-1, 1):
            # Along the outline until it is `corner` away.
            j = i + step
            while math.dist((x, y), right[j]) < corner:
                j += step
            share = corner / math.dist((x, y), right[j])
            ends.append((x + (right[j][0] - x) * share, y + (right[j][1] - y) * share))
        for k in range(9):
            t = k / 8
            a, b, c = (1 - t) ** 2, 2 * t * (1 - t), t * t
            rounded.append(tuple(a * ends[0][n] + b * (x, y)[n] + c * ends[1][n] for n in range(2)))
    return [*rounded, *((-x, y) for x, y in reversed(rounded[1:-1]))]


def _keyboard(mats, here):
    """The ten figures in two arcs round the hand, what to do with the number
    beside them, and the knobs, the switches and the lever."""
    chance = random.Random(1954)

    def cap(name, r):
        return lathe_mesh(
            name,
            [
                (r * 0.80, 0),
                (r * 0.97, 0.0008),
                (r, 0.0030),
                (r * 0.94, 0.0046),
                (r * 0.80, 0.0050),
                (r * 0.45, 0.0043),
                (0, 0.0041),
            ],
            mats[name],
            64,
        )

    turn = (TILT, 0, 0)
    r = 0.0135
    key_cap = cap("round light", r)
    stem = lathe_mesh("stem", rod_profile(0.0030, 0.012), mats["steel"], 20)
    rim = lathe_mesh(
        "rim",
        [(r * 0.99, 0.0002), (r * 1.13, 0.0004), (r * 1.15, 0.0022), (r * 1.00, 0.0034)],
        mats["brass"],
        96,
    )
    # A fan round the hand: an arched plate, and the ten figures on it. It
    # ends before the cheek at its left and before the orders at its right.
    cx, start = -0.163, 0.006
    shape = bmesh.new()
    face = shape.faces.new([shape.verts.new((x, y, 0)) for x, y in _arch(0.110, 0.022)])
    raised = bmesh.ops.extrude_face_region(shape, geom=[face])["geom"]
    tops = [part for part in raised if isinstance(part, bmesh.types.BMVert)]
    bmesh.ops.translate(shape, vec=(0, 0, 0.0016), verts=tops)
    bmesh.ops.recalc_face_normals(shape, faces=shape.faces[:])
    fan = bpy.data.meshes.new("key plate")
    shape.to_mesh(fan)
    shape.free()
    plate = _on_desk(here, cx, start, 0.0)
    add("key plate", fan, mats["key plate"], plate, turn, bevel=0.0006)
    places = [(0.0760, -54 + 27 * k, str(k + 1)) for k in range(5)]
    places += [(0.1190, -46 + 23 * k, "67890"[k]) for k in range(5)]
    for radius, angle, figure in places:
        a = math.radians(angle)
        x, along = cx + radius * math.sin(a), start + radius * math.cos(a)
        use = USE_OF_FIGURE[int(figure) - 1] if figure != "0" else 0.9
        use = min(max(use + chance.uniform(-0.08, 0.08), 0.0), 1.0)
        # Nor do they all stand quite straight, or at the same height.
        sunk = chance.uniform(-0.0004, 0.0003)
        leant = (TILT + chance.uniform(-0.016, 0.016), chance.uniform(-0.016, 0.016), 0)
        key = add("key", key_cap, None, _on_desk(here, x, along, 0.0095 + sunk), leant)
        add("rim", rim, None, _on_desk(here, x, along, 0.0095 + sunk), leant)
        add("stem", stem, None, _on_desk(here, x, along, 0.0050), turn)
        shown = _on_desk(here, x, along, 0.0138 + sunk)
        printed = text("figure", figure, 0.0150, mats["key ink"], shown, leant, bold=0.0002)
        key.color = printed.color = (use, 0, 0, 1)
    # What to do with the number: two columns of wide keys and the bar.
    for col in range(2):
        for row in range(4):
            x, along = -0.038 + col * 0.030, 0.034 + row * 0.0325
            sign, use = ORDERS[row][col]
            key = box(
                "order key",
                (0.023, 0.021, 0.0065),
                _on_desk(here, x, along, 0.0075),
                mats["accent key" if sign == "=" else "wide dark" if row else "wide light"],
                0.0024,
                turn,
            )
            key.color = (use, 0, 0, 1)
            for part in _sign(sign, mats["key chalk" if row else "key ink"], here, x, along):
                part.color = (use, 0, 0, 1)
    box(
        "start bar",
        (0.034, 0.118, 0.010),
        _on_desk(here, 0.040, 0.083, 0.0060),
        mats["bakelite"],
        0.0040,
        turn,
    )
    # Knobs and switches at the right of the desk.
    for x, along in ((0.112, 0.112), (0.172, 0.112)):
        _knob(mats, _on_desk(here, x, along, 0.0), turn, 0.0170, 0.5 + x * 9)
    for i in range(5):
        _switch(mats, here, 0.098 + i * 0.0235, 0.046, up=i in (0, 3))
    # The lever, on the right side: a bent arm with a ball.
    hinge = here(WIDTH / 2 + 0.030, -0.030, 0.092)
    rod("hub", 0.019, 0.026, hinge, mats["steel"], "X", 0.002)
    x, y, z = hinge
    tube(
        "lever",
        [(x + 0.006, y, z), (x + 0.010, y - 0.030, z + 0.055), (x + 0.010, y - 0.052, z + 0.112)],
        0.0046,
        mats["steel"],
        12,
    )
    ball = [
        (0.0145 * math.cos(a), 0.0145 * math.sin(a))
        for a in (math.pi * (k / 32 - 0.5) for k in range(33))
    ]
    lathe("ball", ball, mats["ball"], (x + 0.010, y - 0.055, z + 0.122), steps=64)


def _knob(mats, at, turn, r, pointer):
    lathe(
        "knob skirt",
        [(r * 1.28, 0), (r * 1.30, 0.0010), (r * 1.22, 0.0024), (0, 0.0024)],
        mats["steel"],
        at,
        turn,
    )
    steps = 60
    outline = [(1.0, 0.0024), (1.0, 0.0125), (0.93, 0.0150), (0.0, 0.0150)]
    knob = lathe_mesh("knob", [(r * a, z) for a, z in outline], mats["bakelite"], steps)
    # Flutes round it, for the fingers: every ring but the middle of its top.
    for i, vert in enumerate(knob.vertices):
        if i < steps * 3 and i % 5 in (0, 1):
            vert.co.x *= 0.93
            vert.co.y *= 0.93
    add("knob", knob, None, at, turn)
    # Its mark and its scale, whichever way the knob looks: each turned round
    # it first and leant with it after.
    lean = turn[0]

    def around(name, angle, radius, height, size, mat):
        along = math.cos(angle) * radius
        where = (
            at[0] - math.sin(angle) * radius,
            at[1] + along * math.cos(lean) - height * math.sin(lean),
            at[2] + along * math.sin(lean) + height * math.cos(lean),
        )
        made = box(name, size, where, mat, 0.0002 if name == "mark" else 0.0)
        made.rotation_mode = "ZYX"
        made.rotation_euler = (lean, 0, angle)

    around("mark", pointer, r * 0.5, 0.0148, (0.0016, r * 0.75, 0.0006), mats["light key"])
    for k in range(11):
        long = 0.0034 if k % 5 == 0 else 0.0021
        angle = math.radians(135 - 27 * k)
        around("scale", angle, r * 1.44 + long / 2, 0.0, (0.0006, long, 0.00012), mats["ink"])


def _switch(mats, here, x, along, up):
    """A bat-handled toggle: its plate with the two positions, a washer, the
    nut, the threaded neck and the lever in its ball."""
    base = _on_desk(here, x, along, 0.0)
    turn = (TILT, 0, 0)

    def over(height):
        return _on_desk(here, x, along, height)

    box("switch plate", (0.0185, 0.0400, 0.0010), base, mats["bakelite"], 0.0004, turn)
    for off, sign in ((0.0148, "I"), (-0.0148, "O")):
        at = _on_desk(here, x, along + off, 0.00104)
        text("position", sign, 0.0052, mats["chalk"], at, turn)
    for side in (-1, 1):
        at = _on_desk(here, x + side * 0.0070, along - side * 0.0170, 0.0010)
        _screw(mats, at, turn, 0.0012, side * 0.7 + x * 40)
    lathe(
        "washer",
        [(0.0072, 0), (0.0072, 0.0006), (0.0040, 0.0006)],
        mats["steel"],
        over(0.0010),
        turn,
    )
    # The nut, its corners turned down as they all are.
    spin = (TILT, 0, x * 31)
    nut = [(0.0056, 0), (0.0062, 0.0004), (0.0062, 0.0022), (0.0055, 0.0027), (0.0036, 0.0027)]
    lathe("switch nut", nut, mats["steel"], over(0.0016), spin, 6).rotation_mode = "ZYX"
    # The neck: five turns of thread and a rounded mouth.
    neck = [(0.0036, 0.0)]
    for k in range(5):
        neck += [(0.0036, 0.0006 * k + 0.0002), (0.0039, 0.0006 * k + 0.0004)]
    neck += [(0.0036, 0.0032), (0.0034, 0.0040), (0.0028, 0.0043), (0.0022, 0.0038)]
    lathe("switch neck", neck, mats["steel"], over(0.0030), turn, 32)
    lean = TILT + math.radians(-21 if up else 21)
    lathe(
        "switch",
        [
            (0.0010, -0.0030),
            (0.0022, -0.0018),
            (0.0026, 0.0),
            (0.0019, 0.0020),
            (0.0018, 0.0034),
            (0.0022, 0.0080),
            (0.0029, 0.0125),
            (0.0034, 0.0152),
            (0.0034, 0.0168),
            (0.0028, 0.0184),
            (0.0016, 0.0194),
            (0, 0.0197),
        ],
        mats["steel"],
        over(0.0062),
        (lean, 0, 0),
        40,
    )


def _screw(mats, at, turn, r, spin):
    """A slotted screw, turned as it was left: never two the same way."""
    lathe(
        "screw",
        [(r, 0), (r * 0.98, r * 0.22), (r * 0.72, r * 0.46), (r * 0.30, r * 0.56), (0, r * 0.58)],
        mats["steel"],
        at,
        turn,
        28,
    )
    slot = box("slot", (r * 1.75, r * 0.26, r * 0.62), at, mats["ink"], 0.0)
    slot.rotation_mode = "ZYX"
    slot.rotation_euler = (turn[0], turn[1], spin)


def _dome(radius, low, high):
    """The outline of a lamp's glass, round from its rim to its top."""
    return [
        (radius * math.cos(a), low + (high - low) * math.sin(a))
        for a in (math.pi / 2 * k / 12 for k in range(13))
    ]


def _panel(mats, here):
    """The upright panel: the figures, a needle and a row of lamps."""
    lean = math.atan2(PANEL_TOP[0] - DESK_BACK[0], PANEL_TOP[1] - DESK_BACK[1])
    turn = (math.pi / 2 - lean, 0, 0)

    def on_panel(x, up, out=0.0):
        y = DESK_BACK[0] + up * math.sin(lean) - out * math.cos(lean)
        z = DESK_BACK[1] + up * math.cos(lean) + out * math.sin(lean)
        return here(x, y, z)

    upright = (-lean, 0, 0)
    # Its plate, between the figures and the needle. No maker's name: a made-up
    # one has to be looked for first, in case somebody has it.
    px = 0.0365
    box(
        "name plate",
        (0.036, 0.0012, 0.026),
        on_panel(px, 0.0335, 0.0),
        mats["brass"],
        0.0004,
        upright,
    )
    # Black enamel in a brass rim: letters cut in bare brass were lost in it.
    field = on_panel(px, 0.0352, 0.0)
    box("name field", (0.0326, 0.0015, 0.0226), field, mats["bakelite"], 0.0002, upright)
    for body, size, up in (("MOD. 13", 0.0076, 0.0512), ("Nº 0047", 0.0064, 0.0413)):
        text("name", body, size, mats["chalk"], on_panel(px, up, 0.00080), turn, bold=0.00016)
    # What holds the panel, one of them driven further round than the rest.
    for i, (x, up) in enumerate(((-0.268, 0.010), (-0.268, 0.079), (0.268, 0.010), (0.268, 0.079))):
        _screw(mats, on_panel(x, up, 0.0), turn, 0.0030, 0.35 + i * 0.95)
    # The figures: ten wheels behind a frame.
    box(
        "window",
        (0.268, 0.003, 0.034),
        on_panel(-0.128, 0.040, 0.0005),
        mats["well"],
        0.0010,
        upright,
    )
    wheel = lathe_mesh(
        "wheel",
        [
            (0, -0.0100),
            (0.0130, -0.0100),
            (0.0136, -0.0094),
            (0.0136, 0.0094),
            (0.0130, 0.0100),
            (0, 0.0100),
        ],
        mats["light key"],
        40,
    )
    for i in range(10):
        x = -0.128 + (i - 4.5) * 0.0250
        add("wheel", wheel, None, on_panel(x, 0.057, -0.0078), (0, math.pi / 2, 0))
        printed_round(
            "figure",
            "0000074589"[i],
            0.0205,
            mats["ink"],
            0.01365,
            on_panel(x, 0.057, -0.0078),
            turn,
        )
    for up in (0.0385, 0.0735):
        box(
            "frame",
            (0.276, 0.0055, 0.0042),
            on_panel(-0.128, up - 0.0021, 0.002),
            mats["brass"],
            0.0012,
            upright,
        )
    for x in (-0.128 - 0.136, -0.128 + 0.136):
        box(
            "frame",
            (0.0042, 0.0055, 0.0390),
            on_panel(x, 0.0365, 0.002),
            mats["brass"],
            0.0012,
            upright,
        )
    # A row of small lamps under them; some are out.
    for i in range(17):
        at = on_panel(-0.128 + (i - 8) * 0.0160, 0.0190, 0.0)
        lathe(
            "lamp ring",
            [(0.0052, 0), (0.0054, 0.0016), (0.0040, 0.0026), (0.0036, 0.0020)],
            mats["steel"],
            at,
            turn,
            48,
        )
        # The figures above, as the machine sees them: in ones and noughts.
        lit = f"{74589:017b}"[i] == "1"
        lathe(
            "lamp",
            _dome(0.0036, 0.0006, 0.0048),
            mats["amber" if lit else "off lamp"],
            at,
            turn,
            48,
        )
    # The needle.
    cx, up = 0.098, 0.0475
    face = on_panel(cx, up, 0.0)
    lathe(
        "dial rim",
        [
            (0.0375, 0),
            (0.0385, 0.0020),
            (0.0385, 0.0090),
            (0.0360, 0.0112),
            (0.0325, 0.0112),
            (0.0318, 0.0085),
        ],
        mats["bakelite"],
        face,
        turn,
        64,
    )
    lathe("dial", [(0.0322, 0.0030), (0.0322, 0.0034), (0, 0.0034)], mats["dial"], face, turn, 64)

    def on_dial(angle, radius, out):
        return on_panel(cx + math.sin(angle) * radius, up - 0.0115 + math.cos(angle) * radius, out)

    for i in range(11):
        a = math.radians(-50 + i * 10)
        long = i % 5 == 0
        tube(
            "tick",
            [on_dial(a, 0.0300 - (0.0050 if long else 0.0030), 0.0040), on_dial(a, 0.0300, 0.0040)],
            0.00040 if long else 0.00026,
            mats["bakelite"],
            1,
        )
        if long:
            text("number", str(i), 0.0058, mats["ink"], on_dial(a, 0.0212, 0.0037), turn)
    text("unit", "mA", 0.0050, mats["ink"], on_dial(0, 0.0105, 0.0037), turn)
    a = math.radians(18)
    tube(
        "needle",
        [on_dial(a, -0.004, 0.0062), on_dial(a, 0.0285, 0.0062)],
        0.00042,
        mats["bakelite"],
        1,
    )
    lathe(
        "needle hub",
        [(0.0040, 0.0036), (0.0040, 0.0072), (0.0030, 0.0080), (0, 0.0080)],
        mats["bakelite"],
        on_dial(0, 0, 0),
        turn,
        48,
    )
    bulged = [(0.0322 * (1 - k / 8), 0.0092 + 0.0016 * (1 - (1 - k / 8) ** 2)) for k in range(9)]
    lathe("dial glass", bulged, mats["big glass"], face, turn, 64)
    # Two more lamps and a key switch beside it.
    for i, lit in enumerate((True, False)):
        at = on_panel(0.166, 0.0640 - i * 0.0290, 0.0)
        lathe(
            "lamp ring",
            [(0.0088, 0), (0.0092, 0.0024), (0.0070, 0.0040), (0.0064, 0.0030)],
            mats["steel"],
            at,
            turn,
            64,
        )
        lathe(
            "lamp",
            _dome(0.0064, 0.0010, 0.0082),
            mats["amber" if lit else "off lamp"],
            at,
            turn,
            64,
        )
    _knob(mats, on_panel(0.222, 0.0475, 0.0), turn, 0.0165, 0.0)


def _deck(mats, here, watts):
    """The valves and what feeds them. Gives the big ones' caps, for wires."""
    z = DECK_Z + 0.0022
    fine = mats.get("fine valves")

    def stand(rough, at, turn, power, name):
        """The plain one, or the one with everything in it."""
        if fine is None:
            return rough.stand(at, turn, power)
        return valve(
            fine,
            at,
            rough.radius,
            rough.height,
            rough.base,
            turn,
            # Its plate and its mica keep in more light than the plain one's.
            power * 1.9,
            cap=rough.cap,
            name=name,
        )

    big = Valve(mats, mats["big glass"], 0.0300, 0.122, 0.022, (0.24, 0.72), cap=True)
    medium = Valve(mats, mats["medium glass"], 0.0170, 0.080, 0.012, (0.20, 0.72), tip=True)
    small = Valve(mats, mats["small glass"], 0.0122, 0.0530, 0.0, (0.20, 0.72), tip=True)
    socket = lathe_mesh(
        "socket",
        [(0.0145, 0), (0.0145, 0.0030), (0.0118, 0.0046), (0.0118, 0.0070), (0, 0.0070)],
        mats["bakelite"],
        32,
    )
    caps = []
    for i, x in enumerate((-0.170, -0.103, -0.036, 0.031)):
        lathe(
            "big socket",
            [(0.0335, 0), (0.0335, 0.0024), (0.0300, 0.0040), (0, 0.0040)],
            mats["steel"],
            here(x, 0.138, z),
            steps=48,
        )
        turn = (0.22, -0.30, 0.12, -0.16)[i] if fine else 0.5 + i * 0.9
        # Tall in the middle, like the pipes of an organ.
        big.height = (0.104, 0.134, 0.134, 0.104)[i]
        caps.append(stand(big, here(x, 0.138, z + 0.0040), turn, watts * 1.5, "T-40"))
    for i in range(7):
        x = -0.236 + i * 0.0385
        add("socket", socket, None, here(x, 0.050, z))
        stand(small, here(x, 0.050, z + 0.0070), 0.3 + i * 1.3, watts * 0.5, "T-7")
    # Clear of the last big one, as seen from the front.
    for i, x in enumerate((0.066, 0.108)):
        add("socket", socket, None, here(x, 0.050, z)).scale = (1.25, 1.25, 1.0)
        stand(medium, here(x, 0.050, z + 0.0070), 0.8 + i, watts * 0.8, "T-13")
    # The transformer, at the left end, and three capacitors.
    box("core", (0.056, 0.078, 0.050), here(-0.236, 0.143, z), mats["plate"], 0.0015)
    box("bell", (0.046, 0.066, 0.068), here(-0.236, 0.143, z), mats["trim"], 0.0100)
    for dx in (-0.022, 0.022):
        for dy in (-0.033, 0.033):
            rod(
                "bolt",
                0.0030,
                0.004,
                here(-0.236 + dx, 0.143 + dy, z + 0.0515),
                mats["brass"],
                "Z",
                steps=6,
            )
    for x, y, tall in ((0.104, 0.112, 0.062), (0.104, 0.148, 0.062), (0.104, 0.182, 0.046)):
        rod("can", 0.0135, tall, here(x, y, z + tall / 2), mats["steel"], "Z", 0.0018)
    # A rail in front, so that nobody touches the hot glass.
    rod("rail", 0.0026, 0.392, here(-0.076, 0.018, z + 0.032), mats["brass"], "X", steps=20)
    for x in (-0.268, -0.140, -0.012, 0.116):
        rod("post", 0.0030, 0.033, here(x, 0.018, z + 0.0165), mats["brass"], "Z", steps=20)
    return caps


def _printer(mats, here):
    """At the right of the deck: a roller, its roll and the strip it prints."""
    z, cx, width = DECK_Z + 0.0022, 0.196, 0.092
    ry, rz, r = 0.078, z + 0.044, 0.0165
    box("printer", (0.128, 0.110, 0.030), here(cx, 0.092, z), mats["body"], 0.0050)
    for side in (-1, 1):
        box(
            "bracket",
            (0.007, 0.060, 0.050),
            here(cx + side * 0.057, 0.090, z + 0.022),
            mats["trim"],
            0.0030,
        )
        rod(
            "roller knob",
            0.0150,
            0.014,
            here(cx + side * 0.070, ry, rz),
            mats["bakelite"],
            "X",
            0.0024,
        )
    rod("roller", r, 0.107, here(cx, ry, rz), mats["bakelite"], "X")
    rod("roll", 0.0215, width, here(cx, 0.118, z + 0.054), mats["paper"], "X", 0.0004)
    path = [
        (-(r + 0.0004) * math.cos(a), (r + 0.0004) * math.sin(a))
        for a in (math.radians(d) for d in range(-50, 46, 8))
    ]
    y, up = path[-1]
    lean = math.radians(74)
    for step in range(24):
        lean -= math.radians(0.6 + step * 0.16)
        y += 0.0044 * math.cos(lean) * 0.5
        up += 0.0044 * math.sin(lean)
        path.append((y, up))
    ribbon("paper", path, width, mats["paper"], here(cx, ry, rz))
    # The sum it has just printed, newest at the bottom, square to the paper.
    sum_lines = (
        "7 4 5 8 9  *",
        "—————————",
        "7 3 1 4  +",
        "9 0 2 5  +",
        "2 1 7 5 0  +",
        "3 6 5 0 0  +",
    )
    for line, printed in enumerate(sum_lines):
        k = 14 + line * 3
        (y0, z0), (y1, z1) = path[k], path[k + 1]
        along = math.atan2(z1 - z0, y1 - y0)
        out = 0.0004
        text(
            "printed",
            printed,
            0.0098,
            mats["ink"],
            here(cx, ry + y0 - out * math.sin(along), rz + z0 + out * math.cos(along)),
            (along, 0, 0),
        )
    rod("bar", 0.0022, 0.110, here(cx, ry - r - 0.004, rz + 0.010), mats["steel"], "X", steps=16)


def _cables(mats, here, caps):
    """Cloth-covered: from the big valves' caps, and a loom out of the back."""
    for i, (x, y, z) in enumerate(caps):
        # An insulated grip over the cap, with the lead out of its top.
        lathe(
            "grip",
            [
                (0.0066, -0.0062),
                (0.0082, -0.0058),
                (0.0084, 0.0020),
                (0.0074, 0.0052),
                (0.0042, 0.0072),
                (0.0036, 0.0120),
                (0.0024, 0.0126),
                (0, 0.0126),
            ],
            mats["bakelite"],
            (x, y, z),
        )
        tube(
            "cap lead",
            [
                (x, y, z + 0.0110),
                (x + 0.002, y + 0.006, z + 0.026 - i * 0.002),
                (x + 0.010, y + 0.046, z - 0.004),
                (x + 0.008, y + 0.064, z - 0.074),
            ],
            0.0021,
            mats["cloth cable" if i % 2 else "dark cable"],
            14,
        )
    # The transformer's, over its top and down behind the first valve, where
    # the valves' own light finds them.
    top = DECK_Z + 0.0022 + 0.066
    for i, (dx, kind) in enumerate(
        ((-0.014, "cloth cable"), (0.0, "dark cable"), (0.014, "cloth cable"))
    ):
        tube(
            "transformer lead",
            [
                here(-0.236 + dx, 0.128, top - 0.002),
                here(-0.234 + dx * 1.3, 0.130, top + 0.024 + i * 0.005),
                here(-0.212 + dx, 0.156, top + 0.022 + i * 0.006),
                here(-0.198 + dx, 0.186, top - 0.030),
                here(-0.196 + dx, 0.200, DECK_Z),
            ],
            0.0030,
            mats[kind],
            14,
        )
    # Two leave the loom and cross the shelf to a brass eye in the board.
    ex, ey = -0.392, 0.045
    lathe(
        "eye",
        [(0.0085, 0), (0.0150, 0), (0.0152, 0.0016), (0.0120, 0.0034), (0.0085, 0.0020)],
        mats["brass"],
        here(ex, ey, -FOOT),
        steps=40,
    )
    for i, kind in enumerate(("cloth cable", "dark cable")):
        out = 0.013 * i
        tube(
            "shelf cable",
            [
                here(-0.262, 0.226, 0.030),
                here(-0.292 - out, 0.214, 0.006),
                here(-0.318 - out, 0.120, 0.0040 - FOOT),
                here(-0.330 - out, 0.010, 0.0040 - FOOT),
                here(-0.366 - out * 0.4, -0.022 - out, 0.0040 - FOOT),
                here(ex + 0.002, ey - 0.012, 0.0070 - FOOT),
                here(ex, ey, -0.018 - FOOT),
            ],
            0.0038,
            mats[kind],
            16,
        )
    zc = DECK_Z
    for i, x in enumerate((-0.196, -0.182, -0.168, -0.154, -0.140)):
        kind = ("cloth cable", "dark cable", "cloth cable", "cloth cable", "dark cable")[i]
        low = 0.004 + (i % 2) * 0.006
        tube(
            "loom",
            [
                here(x, 0.200, zc - 0.004),
                here(x - 0.004, 0.218, zc + 0.020),
                here(x - 0.010 * i, 0.244, zc - 0.040),
                here(x - 0.05 - i * 0.010, 0.262, low),
                here(-0.330 - i * 0.006, 0.238 - i * 0.012, low - FOOT + 0.004),
                here(-0.372, 0.150 - i * 0.020, low - FOOT + 0.004),
            ],
            0.0036,
            mats[kind],
            14,
        )
