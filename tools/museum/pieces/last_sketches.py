"""Sketches for the last case, the one with the S, and for how the round ends: two
of each, for the author to choose. None is in the museum.

The heart: a processor taken apart in the air, layer by layer, with the S cut in
its lid and what is under it alight. The number tube: the S as one of the figures
of a tube as big as a lantern, standing on a processor's legs: the first machines
and the last ones in one thing. The strip: the watchman's clock prints what the
round was worth, on the paper that proves he made it.

How it dawns is the other one, and needs the whole museum: `render_dawn.py`.
"""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import (
    _mesh,
    add,
    aim,
    box,
    emission,
    lamp,
    lathe,
    lathe_mesh,
    material,
    rod,
    smooth,
    text,
    tube,
)

from pieces import keys, watch_clock
from pieces.great_sketches import Many
from pieces.great_sketches import around as room
from pieces.parts import outline_plate, rounded

UPRIGHT = (math.pi / 2, 0, 0)
GLOW = (1.0, 0.34, 0.070)


def around():
    """The courtyard is dark by then: its walls hardly show."""
    room(wall=(0.090, 0.086, 0.080))


def _block(at, turn=0.0):
    """The block of marble it stands on, and its glass box."""
    x, y, z = at
    marble = surfaces.polished_marble("last marble")
    brass = surfaces.brass("last brass", 0.12)
    rot = (0, 0, turn)
    box("last block", (1.30, 1.30, 0.84), (x, y, z), marble, 0.010, rot)
    c, s = math.cos(turn), math.sin(turn)
    for a in (-0.60, 0.60):
        for b in (-0.60, 0.60):
            box(
                "last post",
                (0.016, 0.016, 1.20),
                (x + a * c - b * s, y + a * s + b * c, z + 0.84),
                brass,
                0.0012,
                rot,
            )
        for size, px, py in (((1.216, 0.016, 0.016), 0, a), ((0.016, 1.216, 0.016), a, 0)):
            box(
                "last rail",
                size,
                (x + px * c - py * s, y + px * s + py * c, z + 2.04),
                brass,
                0.0012,
                rot,
            )
    return brass


def heart(at):
    x, y, z = at
    brass = _block(at, math.radians(12))
    gold = surfaces.valve_metal("last gold", (0.95, 0.66, 0.26), 1.0, 0.20)
    nickel = surfaces.brushed_aluminium("last nickel", 0.10)
    green = material("last board", (0.0060, 0.0260, 0.0200), 0.25)
    dark = material("last silicon", (0.030, 0.034, 0.048), 0.12, 0.6)
    fire = emission("last fire", GLOW, 9.0)
    ember = emission("last ember", GLOW, 2.2)
    turn = Matrix.Rotation(math.radians(-32), 3, "Z") @ Matrix.Rotation(math.radians(8), 3, "X")
    middle = Vector((x, y, z + 1.46))

    def on(px, deep, pz):
        """Across it, how far behind its lid, and up it."""
        return middle + turn @ Vector((px, deep - 0.16, pz))

    rot = (turn @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
    side = 0.460
    # Its lid, with the S gone from it, and the light that comes out by there.
    outline_plate(
        "lid", rounded(0.360, 0.360, 0.018, 8), [], 0.012, nickel, on(0, 0.012, 0), rot, 0.0024
    )
    for grown, mat, off in ((0.0, fire, -0.0008),):
        mark = text("S", "S", 0.300, mat, on(0, off, 0), rot, 0.010 + grown)
        mark.data.extrude = 0.0006
    outline_plate(
        "lid step",
        rounded(0.300, 0.300, 0.012, 8),
        [rounded(0.292, 0.292, 0.010, 8)],
        0.0030,
        nickel,
        on(0, 0.0005, 0),
        rot,
        0.0008,
    )
    # The chip itself, streets and blocks, each alight or not.
    rng = np.random.default_rng(47)
    outline_plate(
        "die", rounded(0.190, 0.190, 0.002, 2), [], 0.006, dark, on(0, 0.115, 0), rot, 0.0006
    )
    cells = 9
    for i in range(cells):
        for k in range(cells):
            if rng.random() < 0.16:
                continue
            w, h = rng.uniform(0.010, 0.0185), rng.uniform(0.010, 0.0185)
            place = on((i - 4) * 0.0202, 0.1085, (k - 4) * 0.0202 - h / 2)
            box(
                "block",
                (w, 0.0010, h),
                place,
                ember if rng.random() < 0.42 else dark,
                0.0,
                turn.to_euler(),
            )
    for i in range(cells + 1):
        off = (i - 4.5) * 0.0202
        box(
            "street",
            (0.0010, 0.0008, 0.186),
            on(off, 0.1086, -0.093),
            fire if i % 3 == 0 else gold,
            0.0,
            turn.to_euler(),
        )
        box("street", (0.186, 0.0008, 0.0010), on(0, 0.1086, off), gold, 0.0, turn.to_euler())
    # What it sits on, with its gold spreading from the middle to the edge.
    outline_plate(
        "board", rounded(side, side, 0.012, 6), [], 0.008, green, on(0, 0.215, 0), rot, 0.0010
    )
    for k in range(88):
        a = 2 * math.pi * k / 88
        c, s = math.cos(a), math.sin(a)
        reach = 0.5 / max(abs(c), abs(s))
        path = [
            on(c * reach * 0.200, 0.2065, s * reach * 0.200),
            on(c * reach * 0.290, 0.2065, s * reach * 0.290),
        ]
        bend = 0.030 * (1 if (k // 11) % 2 else -1)
        far = (c * reach * 0.400, s * reach * 0.400)
        path.append(
            on(
                far[0] + (bend if abs(s) > abs(c) else 0),
                0.2065,
                far[1] + (0 if abs(s) > abs(c) else bend),
            )
        )
        tube("trace", path, 0.00085, gold, 1)
        outline = lathe_mesh("pad", [(0.0036, 0.0), (0.0030, 0.0012), (0, 0.0012)], gold, 12)
        add("pad", outline, None, path[-1], rot)
    # And its legs.
    pins = Many(
        "pin",
        lathe_mesh(
            "pin",
            [(0.0030, 0.0), (0.0030, 0.002), (0.0016, 0.004), (0.0016, 0.034), (0, 0.036)],
            None,
            10,
        ),
        gold,
    )
    back = (turn @ Matrix.Rotation(-math.pi / 2, 3, "X")).to_euler()
    outline_plate(
        "under", rounded(side, side, 0.012, 6), [], 0.006, green, on(0, 0.315, 0), rot, 0.0010
    )
    for i in range(21):
        for k in range(21):
            if max(abs(i - 10), abs(k - 10)) > 4:
                pins.put(on((i - 10) * 0.0205, 0.316, (k - 10) * 0.0205), back)
    # Four rods hold it all, so thin that it seems to float.
    for px in (-0.190, 0.190):
        for pz in (-0.190, 0.190):
            bar = rod("bar", 0.0024, 0.330, on(px * 0.92, 0.155, pz * 0.92), brass, "Y", 0.0005, 16)
            bar.rotation_euler = (turn @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
    rod("stem", 0.012, 0.42, (x, y + 0.02, z + 1.04), brass, "Z", 0.002, 32)
    lamp("POINT", "heart light", 5.0, (1.0, 0.42, 0.13), on(0, 0.060, 0), shadow_soft_size=0.05)
    lamp("AREA", "legs light", 3.0, (0.55, 0.70, 1.0), on(0.35, 0.62, 0.40), size=0.4)


def _stroke(count=64):
    """The S as one bent wire, from its top end to its lower one: across, up."""
    points = []
    for a in np.linspace(math.radians(28), math.radians(262), count // 2):
        points.append((0.062 * math.cos(a), 0.066 + 0.062 * math.sin(a)))
    for a in np.linspace(math.radians(82), math.radians(-152), count // 2):
        points.append((0.070 * math.cos(a), -0.066 + 0.070 * math.sin(a)))
    return points


def number_tube(at):
    x, y, z = at
    brass = _block(at, math.radians(12))
    glass = surfaces.valve_glass("last glass", None, 0.15)
    gold = surfaces.valve_metal("tube gold", (0.95, 0.66, 0.26), 1.0, 0.20)
    steel = surfaces.valve_metal("tube steel", (0.44, 0.44, 0.45), 1.0, 0.30)
    black = surfaces.bakelite("tube base", (0.012, 0.012, 0.013), 0.14, 0.3)
    green = material("tube board", (0.0060, 0.0260, 0.0200), 0.25)
    fire = emission("tube fire", (1.0, 0.30, 0.060), 26.0)
    low = z + 0.84 + 0.085

    def here(px, py, pz):
        return Vector((x + px, y + py, low + pz))

    # A processor for a socket, on its own legs.
    outline_plate(
        "socket",
        rounded(0.460, 0.460, 0.014, 6),
        [],
        0.014,
        green,
        here(0, 0, -0.014),
        (0, 0, 0.21),
        0.0016,
    )
    pins = Many(
        "leg",
        lathe_mesh(
            "leg",
            [(0.0044, 0.0), (0.0044, -0.003), (0.0024, -0.006), (0.0024, -0.068), (0, -0.071)],
            None,
            12,
        ),
        gold,
    )
    c, s = math.cos(0.21), math.sin(0.21)
    for i in range(17):
        for k in range(17):
            if max(abs(i - 8), abs(k - 8)) > 4:
                px, py = (i - 8) * 0.0262, (k - 8) * 0.0262
                pins.put(here(px * c - py * s, px * s + py * c, -0.0140))
    for k in range(72):
        a = 2 * math.pi * k / 72
        reach = 0.5 / max(abs(math.cos(a)), abs(math.sin(a)))
        ends = [(math.cos(a) * r, math.sin(a) * r) for r in (0.182, min(reach * 0.43, 0.29))]
        tube(
            "tube trace",
            [here(px * c - py * s, px * s + py * c, 0.0006) for px, py in ends],
            0.0010,
            gold,
            1,
        )
    foot = [
        (0.180, 0.0),
        (0.184, 0.006),
        (0.184, 0.040),
        (0.172, 0.052),
        (0.160, 0.056),
        (0, 0.056),
    ]
    lathe("tube foot", foot, black, here(0, 0, 0), steps=120)
    lathe(
        "tube ring",
        [(0.1845, 0.016), (0.1870, 0.018), (0.1870, 0.030), (0.1845, 0.032)],
        brass,
        here(0, 0, 0),
        steps=120,
    )
    # The bell, with the point where its air was taken out.
    wide = 0.156
    bell = [(wide * 0.97, 0.052), (wide, 0.075), (wide, 0.420)]
    bell += [
        (wide * math.cos(a), 0.420 + wide * 0.92 * math.sin(a)) for a in np.linspace(0.08, 1.44, 26)
    ]
    bell += [(0.016, 0.566), (0.010, 0.580), (0.0085, 0.604), (0.004, 0.616), (0, 0.618)]
    lathe("tube bell", bell, glass, here(0, 0, 0), steps=160)
    # The figures that wait behind, unlit, one after another.
    middle = 0.285
    for n, figure in enumerate("98547"):
        made = text("figure", figure, 0.300, steel, here(0, 0.018 + n * 0.017, middle), UPRIGHT)
        made.data.fill_mode, made.data.bevel_depth, made.data.extrude = "NONE", 0.0012, 0.0
    line = [here(px * 1.32, -0.006, middle + pz * 1.10) for px, pz in _stroke()]
    tube("S wire", line, 0.0056, fire, 4)
    # Neon doesn't stay on the wire: it hugs it.
    halo = emission("tube halo", (1.0, 0.26, 0.050), 1.3)
    for off in (-0.0035, 0.0035):
        tube(
            "S halo", [p + Vector((0, off, 0)) for p in line], 0.0088, halo, 4
        ) if off > 0 else None
    # A cage of wire before it, two leaves of mica and what holds everything.
    for k in range(15):
        a = math.radians(-164 + k * 10.6)
        px, py = 0.128 * math.cos(a), 0.128 * math.sin(a)
        rod("cage", 0.00060, 0.360, here(px, py, middle), steel, "Z", 0.0001, 8)
    for k in range(13):
        up = middle - 0.180 + k * 0.030
        arc = [
            here(0.128 * math.cos(a), 0.128 * math.sin(a), up)
            for a in np.linspace(math.radians(-164), math.radians(-16), 25)
        ]
        tube("cage", arc, 0.00060, steel, 3)
    mica = material("tube mica", (0.42, 0.38, 0.30), 0.22)
    for up in (middle - 0.190, middle + 0.186):
        lathe("mica", [(0.134, 0.0), (0.134, 0.0016), (0, 0.0016)], mica, here(0, 0, up), steps=96)
    for k in range(4):
        a = math.radians(20 + k * 46.6)
        rod(
            "post",
            0.0030,
            0.420,
            here(0.118 * math.cos(a), 0.118 * math.sin(a), 0.265),
            steel,
            "Z",
            0.0005,
            16,
        )
    lamp(
        "POINT",
        "S light",
        7.0,
        (1.0, 0.36, 0.09),
        here(0, -0.02, middle + 0.06),
        shadow_soft_size=0.06,
    )
    lamp(
        "POINT",
        "S light",
        5.0,
        (1.0, 0.36, 0.09),
        here(0, -0.02, middle - 0.08),
        shadow_soft_size=0.06,
    )


def strip(at):
    """On his desk again: the clock prints his round, and what it was worth."""
    x, y, z = at
    leather = surfaces.lining("end leather", (0.014, 0.034, 0.024))
    wood = surfaces.varnished_wood("end wood", 0.40, 0.14)
    paper = surfaces.old_paper("end paper", (0.80, 0.76, 0.64))
    ink = material("end ink", (0.018, 0.022, 0.060), 0.6)
    red = material("end red", (0.420, 0.022, 0.014), 0.6)
    box("end desk", (1.60, 0.90, 0.040), (x, y, z - 0.041), wood, 0.006)
    box("end leather", (1.20, 0.70, 0.0010), (x, y, z - 0.001), leather, 0.0)
    watch_clock.build((x - 0.105, y + 0.060, z))
    keys.bunch(keys.materials(), Vector((x + 0.170, y + 0.075, z)))
    # The strip comes out of the clock, over the desk and towards whoever reads.
    turn = Matrix.Rotation(math.radians(-9), 3, "Z")
    start, wide, far = Vector((x - 0.010, y + 0.020, z)), 0.066, 0.290
    rows, across = 90, 8

    def height(t):
        lift = 0.022 * math.exp(-((t / 0.10) ** 2)) + 0.0010
        return lift + 0.016 * max(t - 0.82, 0) ** 1.6 / 0.18**1.6 + 0.0012 * (1 + math.sin(t * 21))

    def on(px, t, off=0.0):
        return start + turn @ Vector((px, -far * t, height(t) + off))

    verts = [
        on((j / across - 0.5) * wide, k / rows) for k in range(rows + 1) for j in range(across + 1)
    ]
    faces = []
    for k in range(rows):
        for j in range(across):
            a, b = k * (across + 1) + j, (k + 1) * (across + 1) + j
            faces.append((a, b, b + 1, a + 1))
    add("strip", smooth(_mesh("strip", verts, faces), 70), paper)
    lines = (
        (0.150, "RONDA DE NOCHE", 0.0070, ink), (0.195, "NIGHT ROUND", 0.0044, ink), (0.255, "MESA . . . . . 3:00", 0.0052, ink),
        (0.300, "VÁLVULAS . . 3:01", 0.0052, ink), (0.345, "CINTAS . . . . 3:01", 0.0052, ink), (0.390, "PATIO . . . . . 3:02", 0.0052, ink),
        (0.600, "74 589", 0.0190, red), (0.690, "PUNTOS · POINTS", 0.0046, ink),
    )  # fmt: skip
    for t, body, size, mat in lines:
        slope = math.atan2(height(t - 0.01) - height(t + 0.01), far * 0.02)
        rot = (turn @ Matrix.Rotation(slope, 3, "X")).to_euler()
        made = text("strip word", body, size, mat, on(0, t, 0.00035), rot, size * 0.012)
        made.data.extrude = 0.0
    for t in (0.440, 0.735):
        box(
            "strip rule",
            (wide * 0.78, 0.0004, 0.00002),
            on(0, t, 0.0003),
            ink,
            0.0,
            turn.to_euler(),
        )
    light = lamp("SPOT", "end lamp", 16.0, (1.0, 0.78, 0.50), (x - 0.30, y + 0.16, z + 0.40),
                 spot_size=1.5, spot_blend=0.8, shadow_soft_size=0.02)  # fmt: skip
    aim(light, (x + 0.01, y - 0.10, z))


def desk_around():
    """Nothing but the dark, and the door to the museum far behind."""
    box(
        "wall", (8, 0.2, 3.4), (0, 3.4, -0.7), material("end wall", (0.030, 0.045, 0.038), 0.6), 0.0
    )
