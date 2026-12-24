"""The magnetic drum: what a computer remembered went round and round on it, and a
row of heads waited for it to come by. It turns. Around 1955."""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, lathe, material, printed_round, rod, smooth, tube

from pieces.parts import Facing, name_plate, outline_plate, rounded, screw

SHOT = dict(
    cam=((0.400, -0.860, 1.370), (0.014, 0.010, 0.968), 43),
    focus=(0.040, -0.090, 1.000),
    stop=13.0,
    torch=((0.020, -0.900, 1.560), (0.010, 0.0, 0.980), 92, 30, 60),
    spill=0.12,
    moon=2.0,
    exposure=1.20,
    board=(0.115, 0.104, 0.082),
)

# The drum: how thick, how long, and how high its middle is.
R, LONG, AXIS = 0.0920, 0.4400, 0.1700
# Where its frames stand, and its pulley past the right one.
FRAMES, PULLEY = 0.2560, 0.2830
# The motor behind: its middle, back and up, and its own pulley.
MOTOR, WHEEL, SMALL = (0.1720, 0.0640), 0.0440, 0.0150
ALONG = (0, math.pi / 2, 0)


def _oxide():
    """What it remembers with: iron oxide sprayed on and polished, brown as an
    old coin, with the rings the heads have left."""
    g = surfaces.Graph("drum oxide")
    cloud = g.noise(0.030, 4.0, 0.6)
    rings = g.noise(0.0016, 2.0, 0.6, g.moved((0.02, 0.02, 1.0)))
    tone = g.blend(cloud, (0.095, 0.040, 0.020), (0.165, 0.076, 0.039))
    tone = g.blend(g.times(rings, 0.45), tone, (0.052, 0.022, 0.012))
    handled = g.scan("Fingerprints002", "Opacity")
    rough = g.plus(g.plus(0.24, g.times(rings, 0.10)), g.times(handled, 0.10))
    shader = g.principled(base_color=tone, metallic=0.62, roughness=rough)
    return g.done(g.dusted(shader, 0.10))


def materials():
    return {
        "oxide": _oxide(),
        "alloy": surfaces.valve_metal("drum aluminium", (0.64, 0.64, 0.65), 0.9, 0.26),
        "cast": surfaces.painted_metal("drum frame", (0.050, 0.082, 0.115), 0.45, 0.34, 0.0040),
        "steel": surfaces.valve_metal("drum steel", (0.52, 0.52, 0.52), 1.0, 0.22),
        "brass": surfaces.brass("drum brass", 0.24),
        "bakelite": surfaces.bakelite("head bakelite", (0.052, 0.018, 0.010), 0.28, 0.5),
        "black": surfaces.bakelite("motor black", (0.016, 0.016, 0.016), 0.30, 0.4),
        "copper": surfaces.valve_metal("head copper", (0.62, 0.24, 0.10), 1.0, 0.24),
        "rubber": material("belt rubber", (0.022, 0.020, 0.019), 0.60),
        "white": material("drum mark", (0.62, 0.58, 0.48), 0.50),
        "dark": material("drum dark", (0.010, 0.010, 0.010), 0.7),
        "wire 0": material("drum wire red", (0.260, 0.024, 0.014), 0.55),
        "wire 1": material("drum wire cream", (0.420, 0.350, 0.220), 0.55),
        "wire 2": material("drum wire green", (0.024, 0.110, 0.050), 0.55),
        "wire 3": material("drum wire blue", (0.022, 0.060, 0.170), 0.55),
        "cloth": surfaces.braided_cloth("drum cloth", (0.30, 0.20, 0.09), (0.050, 0.028, 0.014)),
        "lit": surfaces.pilot_lens("drum pilot", True),
        "unlit": surfaces.pilot_lens("drum pilot off", False),
    }


def build(at):
    mats = materials()
    x, y, z = at
    foot = Vector((x - 0.012, y + 0.018, z))
    with Facing(foot, math.radians(-7)):

        def here(px, py, pz=0.0):
            return foot + Vector((px, py, pz))

        _base(mats, here)
        _drum(mats, here)
        for s in (-1, 1):
            _frame(mats, here, s)
        _heads(mats, here, math.radians(-14), 20, front=True)
        _heads(mats, here, math.radians(128), 16, front=False)
        _motor(mats, here)


def _drum(mats, here):
    """Everything here turns together."""
    middle = here(0, 0, AXIS)
    # A track beside another, and a hair of nothing between.
    tracks, edge = 44, 0.0060
    pitch = (LONG - 2 * edge) / tracks
    profile = [(R - 0.0120, -LONG / 2), (R - 0.0010, -LONG / 2), (R, -LONG / 2 + 0.0010)]
    for k in range(tracks):
        z = -LONG / 2 + edge + k * pitch
        profile += [
            (R, z + 0.0004),
            (R - 0.0005, z + 0.0007),
            (R - 0.0005, z + 0.0013),
            (R, z + 0.0016),
        ]
    profile += [(R, LONG / 2 - 0.0010), (R - 0.0010, LONG / 2), (R - 0.0120, LONG / 2)]
    lathe("drum", profile, mats["oxide"], middle, ALONG, 160)
    # Its ends: turned metal, with holes to balance it.
    for s in (-1, 1):
        cap = [
            (0.0, 0.0),
            (R - 0.0100, 0.0),
            (R - 0.0100, 0.0030),
            (R - 0.0180, 0.0044),
            (R - 0.0220, 0.0030),
            (0.0400, 0.0030),
            (0.0340, 0.0080),
            (0, 0.0080),
        ]
        place = here(s * (LONG / 2 - 0.0010), 0, AXIS)
        lathe("drum cap", cap, mats["alloy"], place, (0, s * math.pi / 2, 0), 128)
        for k in range(12):
            a = 2 * math.pi * k / 12
            deep = [(0.0056, 0), (0.0056, 0.0002), (0, 0.0002)]
            spot = place + Vector((s * 0.0031, 0.0560 * math.cos(a), 0.0560 * math.sin(a)))
            lathe("drum hole", deep, mats["dark"], spot, (0, s * math.pi / 2, 0), 24)
    rod("drum axle", 0.0110, 2 * PULLEY + 0.0120, middle, mats["steel"], "X", 0.0010, 48)
    # Where each turn starts, and the tenths of it.
    a0 = math.radians(40)
    for part in (0.0, 0.5):
        width = 0.0022 if part else 0.0050
        _stripe("drum mark", middle, a0 + math.pi * 2 * part, width, LONG * 0.97, mats["white"])
    for k in range(10):
        a = a0 + 2 * math.pi * k / 10 + 0.12
        printed_round(
            "drum digit",
            str(k),
            0.0170,
            mats["white"],
            R + 0.00012,
            here(-LONG / 2 + 0.0200, 0, AXIS),
            (a, 0, 0),
        )
        printed_round(
            "drum digit",
            str(k),
            0.0170,
            mats["white"],
            R + 0.00012,
            here(LONG / 2 - 0.0200, 0, AXIS),
            (a, 0, 0),
        )
    wheel = [(0.0, -0.0090), (WHEEL + 0.0030, -0.0090), (WHEEL + 0.0036, -0.0070), (WHEEL, -0.0060), (WHEEL + 0.0008, 0.0),
             (WHEEL, 0.0060), (WHEEL + 0.0036, 0.0070), (WHEEL + 0.0030, 0.0090), (WHEEL - 0.0070, 0.0090), (WHEEL - 0.0090, 0.0060),
             (0.0170, 0.0060), (0.0150, 0.0110), (0.0, 0.0110)]  # fmt: skip
    lathe("drum pulley", wheel, mats["alloy"], here(PULLEY, 0, AXIS), ALONG, 96)
    for k in range(5):
        a = 2 * math.pi * k / 5
        spot = here(PULLEY + 0.0061, 0.0260 * math.cos(a), AXIS + 0.0260 * math.sin(a))
        lathe(
            "drum hole", [(0.0072, 0), (0.0072, 0.0002), (0, 0.0002)], mats["dark"], spot, ALONG, 28
        )


def _stripe(name, middle, angle, width, long, mat):
    """Painted on the drum, all along it."""
    verts, faces = [], []
    for k in range(5):
        a = (k / 4 - 0.5) * width / R
        for s in (-1, 1):
            verts.append((s * long / 2, -(R + 0.00014) * math.sin(a), (R + 0.00014) * math.cos(a)))
    faces = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(4)]
    add(name, smooth(_mesh(name, verts, faces)), mat, middle, (angle, 0, 0))


def _frame(mats, here, s):
    """One of the two castings it turns between."""
    px = s * FRAMES
    outline = [(-0.1350, 0.0), (0.1350, 0.0), (0.1350, 0.0260), (0.1120, 0.0420)]
    for k in range(25):
        a = math.radians(-22 + 224 * k / 24)
        outline.append((0.0980 * math.cos(a), AXIS - 0.0280 + 0.0980 * math.sin(a)))
    outline += [(-0.1120, 0.0420), (-0.1350, 0.0260)]
    holes = [(0.0, 0.0560, 0.0180), (-0.0620, 0.0880, 0.0160), (0.0620, 0.0880, 0.0160)]
    stand = Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0))).to_euler()
    outline_plate(
        "frame", outline, holes, 0.0180, mats["cast"], here(px - 0.0090, 0, 0.0280), stand, 0.0028
    )
    # The bearing, its six bolts and its oiler.
    housing = [
        (0.0112, 0.0),
        (0.0400, 0.0),
        (0.0410, 0.0010),
        (0.0410, 0.0060),
        (0.0330, 0.0080),
        (0.0300, 0.0150),
        (0.0280, 0.0170),
        (0.0125, 0.0170),
        (0.0112, 0.0160),
    ]
    for side in (-1, 1):
        lathe(
            "bearing",
            housing,
            mats["alloy"],
            here(px + side * 0.0088, 0, AXIS),
            (0, side * math.pi / 2, 0),
            72,
        )
        for k in range(6):
            a = math.radians(60 * k + 30)
            spot = here(px + side * 0.0148, 0.0365 * math.cos(a), AXIS + 0.0365 * math.sin(a))
            screw(mats["steel"], spot, 0.0030, (side, 0, 0), k, 0.0022)
    cup = [
        (0.0030, 0),
        (0.0030, 0.0100),
        (0.0064, 0.0120),
        (0.0070, 0.0140),
        (0.0070, 0.0240),
        (0.0060, 0.0260),
        (0.0020, 0.0280),
        (0, 0.0280),
    ]
    lathe("oiler", cup, mats["brass"], here(px, 0, AXIS + 0.0690 + 0.0270), steps=40)
    for py in (-0.1180, 0.1180):
        screw(mats["steel"], here(px - s * 0.0, py, 0.0540), 0.0046, spin=py * 30, high=0.0034)


def _base(mats, here):
    box("bed", (0.6400, 0.3700, 0.0280), here(0.0, 0.0300, 0.0), mats["cast"], 0.0050)
    for px in (-0.290, 0.290):
        for py in (-0.130, 0.190):
            lathe(
                "foot",
                [(0, -0.0002), (0.0130, -0.0002), (0.0130, 0.0004), (0, 0.0004)],
                mats["rubber"],
                here(px, py),
                steps=32,
            )
    upright = (math.pi / 2, 0, 0)
    front = -0.1550
    words = "TAMBOR MAGNÉTICO · MAGNETIC DRUM"
    name_plate(
        (0.2300, 0.0190), words, 0.0092, here(-0.0400, front, 0.0140), upright, mats["brass"]
    )
    for k, lit in enumerate((True, True, False)):
        spot = here(0.1300 + k * 0.0280, front, 0.0140)
        ring = [(0.0080, 0), (0.0080, 0.0020), (0.0070, 0.0030), (0.0054, 0.0030), (0.0054, 0)]
        lathe("pilot ring", ring, mats["steel"], spot, upright, 48)
        dome = [
            (0.0053 * math.cos(a), 0.0014 + 0.0044 * math.sin(a))
            for a in np.linspace(0, math.pi / 2, 9)
        ]
        lathe("pilot", [(0.0053, 0), *dome], mats["lit" if lit else "unlit"], spot, upright, 40)
    spot = here(0.2300, front, 0.0140)
    lathe(
        "switch bush",
        [(0.0076, 0), (0.0076, 0.0024), (0.0048, 0.0030), (0.0048, 0.0070), (0, 0.0074)],
        mats["steel"],
        spot,
        upright,
        40,
    )
    lean = (math.pi / 2 - 0.35, 0, 0)
    bat = [
        (0.0016, 0),
        (0.0019, 0.0060),
        (0.0036, 0.0180),
        (0.0034, 0.0205),
        (0.0018, 0.0225),
        (0, 0.0230),
    ]
    lathe("switch bat", bat, mats["steel"], spot + Vector((0, -0.0060, 0)), lean, 32)
    # Two bars that keep the castings apart.
    for py, pz in ((0.0900, 0.0500), (-0.0900, 0.0500)):
        rod("tie", 0.0056, 2 * FRAMES, here(0, py, pz), mats["steel"], "X", 0.0008, 32)


def _heads(mats, here, angle, count, front):
    """A bar along the drum with a head for every track: each a coil round a bit
    of iron, a hair away from what goes by."""
    c, s = math.cos(angle), math.sin(angle)
    turn = Matrix(((1, 0, 0), (0, s, -c), (0, c, s)))
    rot = turn.to_euler()

    def at(px, aside, out):
        return here(0, 0, AXIS) + turn @ Vector((px, aside, out))

    box(
        "head bar",
        (2 * FRAMES - 0.0180, 0.0260, 0.0090),
        at(0, 0, R + 0.0350),
        mats["alloy"],
        0.0012,
        rot,
    )
    pitch = 0.4000 / count
    for k in range(count):
        px = (k - (count - 1) / 2) * pitch
        aside = 0.0040 if k % 2 else -0.0040
        box(
            "head",
            (0.0110, 0.0150, 0.0230),
            at(px, aside, R + 0.0120),
            mats["bakelite"],
            0.0012,
            rot,
        )
        box("pole", (0.0026, 0.0070, 0.0112), at(px, aside, R + 0.0009), mats["steel"], 0.0004, rot)
        coil = [
            (0.0030, 0),
            (0.0046, 0.0002),
            (0.0049, 0.0010),
            (0.0049, 0.0052),
            (0.0046, 0.0060),
            (0.0030, 0.0062),
        ]
        lathe("head coil", coil, mats["copper"], at(px, aside, R + 0.0052), rot, 28)
        out = turn @ Vector((0, 0, 1))
        screw(mats["brass"], at(px, aside, R + 0.0440), 0.0034, out, k * 0.9, 0.0024)
        rod_at = at(px + 0.0030, aside + 0.0080, R + 0.0300)
        # Two threads each, down to the strip where they are screwed.
        for j in range(2):
            mat = mats[f"wire {(k + j) % 4}"]
            start = rod_at + turn @ Vector((-0.0060 * j, 0, 0.0040))
            strip = -0.1360 if front else 0.1480
            end = here(px + (j - 0.5) * 0.0072, strip + (0.0040 if front else -0.0040), 0.0420)
            mid = start.lerp(end, 0.5) + Vector(
                (
                    0.0020 * math.sin(k * 2.1),
                    (-0.020 if front else 0.026) + 0.003 * math.sin(k * 1.3 + j),
                    0.006,
                )
            )
            first = start + turn @ Vector((0, 0.0050 if front else -0.0050, 0.0140))
            tube(
                "head wire", [start, first, mid, end + Vector((0, 0, 0.0090)), end], 0.00080, mat, 6
            )
    strip = -0.1360 if front else 0.1480
    box("strip", (0.4300, 0.0180, 0.0120), here(0, strip, 0.0278), mats["bakelite"], 0.0010)
    for k in range(count):
        px = (k - (count - 1) / 2) * pitch
        for j in range(2):
            screw(
                mats["brass"],
                here(px + (j - 0.5) * 0.0072, strip, 0.0398),
                0.0027,
                spin=k + j * 1.7,
                high=0.0020,
            )


def _motor(mats, here):
    """What turns it, by a belt."""
    py, pz = MOTOR
    r, low, high = 0.0360, 0.1000, 0.2380
    body = [(0, low - 0.0060), (0.0220, low - 0.0060), (0.0320, low), (r, low + 0.0080)]
    for k in range(9):
        a = low + 0.0220 + k * 0.0105
        body += [(r, a), (r - 0.0022, a + 0.0010), (r - 0.0022, a + 0.0042), (r, a + 0.0052)]
    body += [(r, high - 0.0080), (0.0320, high), (0.0200, high + 0.0050), (0, high + 0.0050)]
    lathe("motor", body, mats["black"], here(0, py, pz), ALONG, 96)
    for px in (low + 0.0300, high - 0.0300):
        box("cradle", (0.0140, 0.0560, 0.0220), here(px, py, 0.0275), mats["cast"], 0.0016)
        band = [
            (r + 0.0004, -0.0050),
            (r + 0.0016, -0.0050),
            (r + 0.0016, 0.0050),
            (r + 0.0004, 0.0050),
            (r + 0.0004, -0.0050),
        ]
        lathe("strap", band, mats["steel"], here(px, py, pz), ALONG, 96)
    box(
        "junction",
        (0.0440, 0.0340, 0.0200),
        here(0.1620, py, pz + r - 0.0030),
        mats["black"],
        0.0022,
    )
    plate = here(0.1620, py - 0.01712, pz + r + 0.0070)
    outline_plate(
        "junction plate",
        rounded(0.0300, 0.0100, 0.0010, 3),
        [],
        0.0006,
        mats["brass"],
        plate,
        (math.pi / 2, 0, 0),
        0.0001,
    )
    rod("motor shaft", 0.0050, 0.0560, here(0.2660, py, pz), mats["steel"], "X", 0.0006, 32)
    small = [
        (0, -0.0085),
        (SMALL + 0.0030, -0.0085),
        (SMALL + 0.0032, -0.0070),
        (SMALL, -0.0060),
        (SMALL, 0.0060),
        (SMALL + 0.0032, 0.0070),
        (SMALL + 0.0030, 0.0085),
        (0, 0.0085),
    ]
    lathe("motor pulley", small, mats["alloy"], here(PULLEY, py, pz), ALONG, 64)
    _belt(mats, here)
    cable = [here(0.1420, py, pz + r + 0.0080), here(0.1250, py + 0.0100, pz + r + 0.0140), here(0.0700, py + 0.0180, 0.0700),
             here(0.0100, py + 0.0080, 0.0360), here(-0.1500, py + 0.0050, 0.0325), here(-0.2700, py - 0.0100, 0.0325)]  # fmt: skip
    tube("mains", cable, 0.0042, mats["cloth"], 12)


def _belt(mats, here):
    """Tight round both pulleys: two arcs and what joins them."""
    a, b = np.array([0.0, AXIS]), np.array(MOTOR)
    big, small, thick, wide = WHEEL + 0.0010, SMALL + 0.0004, 0.0022, 0.0100
    apart = np.linalg.norm(b - a)
    way = math.atan2(*(b - a)[::-1])
    off = math.acos((big - small) / apart)
    loop = []
    for angle in np.linspace(way + off, way + 2 * math.pi - off, 48):
        loop.append((a, big, angle))
    for angle in np.linspace(way - off, way + off, 20):
        loop.append((b, small, angle))
    verts, faces, count = [], [], len(loop)
    for centre, r, angle in loop:
        c, s = math.cos(angle), math.sin(angle)
        for px, out in ((-wide / 2, 0), (wide / 2, 0), (wide / 2, thick), (-wide / 2, thick)):
            verts.append((px, centre[0] + (r + out) * c, centre[1] + (r + out) * s))
    for k in range(count):
        n = (k + 1) % count
        for j in range(4):
            i = (j + 1) % 4
            faces.append((k * 4 + j, k * 4 + i, n * 4 + i, n * 4 + j))
    mesh = _mesh("belt", verts, faces)
    mesh.validate()
    add("belt", smooth(mesh, 40), mats["rubber"], here(PULLEY, 0, 0))
