"""The giant relay: one of a telephone exchange's, made thirty centimetres long
to see how it works. A coil pulls an iron plate, the plate pushes a card, and
the card closes the contacts. Around 1941."""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, lathe, material, rod, smooth, text, tube

from pieces.parts import MAKER, Facing, helix, name_plate, outline_plate, rounded, screw, turned
from pieces.writing import _stroke, written

SHOT = dict(
    cam=((0.285, -0.610, 1.140), (0.000, 0.0, 0.968), 46),
    focus=(0.040, -0.040, 0.985),
    stop=13.0,
    torch=((-0.420, -0.760, 1.420), (0.010, 0.0, 0.985), 62, 24, 60),
    spill=0.12,
    moon=2.0,
    exposure=1.25,
    board=(0.022, 0.040, 0.034),
)

# The coil: its middle, how thick it is wound and how long.
COIL_Z, WOUND, LONG = 0.078, 0.0345, 0.150


def _enamelled():
    """Copper wire in its varnish, turn beside turn: the light runs along it."""
    g = surfaces.Graph("enamelled wire")
    layers = g.noise(0.016, 3.0, 0.6, g.moved((1.0, 0.15, 0.15)))
    tone = g.blend(layers, (0.42, 0.135, 0.050), (0.62, 0.23, 0.085))
    tone = g.blend(
        g.times(g.between(g.noise(0.05, 3.0), 0.5, 0.8), 0.5), tone, (0.22, 0.070, 0.035)
    )
    shader = g.principled(
        base_color=tone,
        metallic=0.90,
        roughness=0.24,
        coat_weight=0.8,
        coat_roughness=0.08,
        coat_ior=1.55,
    )
    return g.done(g.dusted(shader, 0.30))


def _iron():
    """Soft iron, cadmium plated and gone yellow here and there."""
    g = surfaces.Graph("plated iron")
    stain = g.between(g.noise(0.030, 5.0, 0.65), 0.42, 0.75)
    tone = g.blend(g.times(stain, 0.6), (0.52, 0.51, 0.47), (0.34, 0.28, 0.17))
    tone = g.blend(g.times(g.corners(0.010), 0.7), tone, (0.055, 0.040, 0.028))
    marks = g.scan("Scratches005", "Opacity")
    handled = g.scan("Fingerprints002", "Opacity")
    rough = g.plus(
        g.plus(0.29, g.times(handled, 0.16)), g.plus(g.times(marks, 0.16), g.times(stain, 0.08))
    )
    normal = g.bump(g.noise(0.0008, 3.0, 0.6), 0.000022, g.bump(marks, 0.00003))
    shader = g.principled(base_color=tone, metallic=1.0, roughness=rough, normal=normal)
    return g.done(g.dusted(shader, 0.38))


def _pertinax():
    """Paper pressed in resin: brown, with its fibres."""
    g = surfaces.Graph("pertinax")
    fibre = g.noise(0.0030, 5.0, 0.7, g.moved((0.12, 1.0, 1.0)))
    tone = g.blend(fibre, (0.135, 0.050, 0.018), (0.270, 0.115, 0.042))
    shader = g.principled(base_color=tone, roughness=g.plus(0.26, g.times(fibre, 0.16)), ior=1.55)
    return g.done(g.dusted(shader, 0.30))


def materials():
    return {
        "wire": _enamelled(),
        "iron": _iron(),
        "pertinax": _pertinax(),
        "brass": surfaces.brass("relay brass", 0.28),
        "spring": surfaces.valve_metal("german silver", (0.60, 0.55, 0.44), 1.0, 0.20),
        "silver": surfaces.valve_metal("contact silver", (0.80, 0.79, 0.76), 1.0, 0.16),
        "steel": surfaces.valve_metal("relay steel", (0.40, 0.40, 0.41), 1.0, 0.26),
        "wood": surfaces.varnished_wood("relay wood", dark=0.55, dust=0.22),
        "cloth": surfaces.braided_cloth("relay cloth", (0.34, 0.040, 0.030), (0.075, 0.012, 0.010)),
        "cloth 2": surfaces.braided_cloth(
            "relay cloth 2", (0.060, 0.110, 0.070), (0.016, 0.028, 0.020)
        ),
        "tape": surfaces.lining("coil tape", (0.10, 0.075, 0.030), 0.2),
        "paper": surfaces.old_paper("relay label", (0.70, 0.62, 0.44)),
        "ink": material("relay ink", (0.03, 0.022, 0.018), 0.6),
        "bakelite": surfaces.bakelite("relay bakelite", dust=0.30, touched=0.6),
        "solder": surfaces.valve_metal("solder", (0.55, 0.56, 0.57), 1.0, 0.34),
    }


def build(at):
    mats = materials()
    x, y, z = at
    with Facing((x, y, z), math.radians(-9)):
        _made(mats, lambda px, py, pz=0.0: Vector((x + px, y + py, z + pz)))


# Where its two leads end, once it is turned as it stands: what it is switched on with takes them.
ENDS = ((-0.2730, -0.0489), (-0.2446, 0.1309))


def _bench():
    """What there is round it."""
    plain = lambda name, *how: material(f"relay {name}", *how)  # noqa: E731
    return materials() | {
        "graphite": plain("graphite", (0.060, 0.060, 0.064), 0.40),
        "drawing": plain("drawing paper", (0.600, 0.585, 0.520), 0.88),
        "squares": plain("squares", (0.330, 0.430, 0.470), 0.90),
        "paint": plain("pencil paint", (0.020, 0.080, 0.260), 0.30),
        "cut": plain("pencil wood", (0.520, 0.330, 0.180), 0.72),
        "tray": plain("tray", (0.300, 0.215, 0.120), 0.90),
        "slate": plain("slate", (0.030, 0.031, 0.034), 0.60),
        "sleeve": plain("cell paper", (0.330, 0.040, 0.026), 0.62),
        "band": plain("cell band", (0.560, 0.500, 0.340), 0.66),
        "gauge": surfaces.valve_metal("relay gauge", (0.47, 0.47, 0.48), 1.0, 0.20),
        "layer": plain("layer", (0.480, 0.420, 0.270), 0.80),
    }


def beside(at):
    """Round it, how it works and what it is made with: how it is wired, drawn by hand; its wire on
    its reel, and a coil that was sawn through for its layers to be seen; the gauge its contacts
    are set with, and some of its springs; and the switch and the cell that work it."""
    mats, rng = _bench(), np.random.default_rng(41)
    x, y, z = at

    def set_at(px, py, degrees, make):
        with Facing((x + px, y + py, z), math.radians(degrees)):
            make(mats, rng, lambda a, b, c=0.0: Vector((x + px + a, y + py + b, z + c)))

    set_at(0.302, -0.060, -9, _circuit)
    set_at(0.330, 0.165, 0, _reel)
    set_at(0.205, 0.205, 24, _sawn)
    set_at(-0.225, -0.205, 12, _gauge)
    set_at(0.075, -0.222, -4, _springs)
    set_at(-0.352, 0.062, 0, _switch)
    set_at(-0.352, -0.080, 28, _cell)
    # From the cell to the switch, and from each of them to the end of a lead.
    whole = lambda a, b, c=0.0: Vector((x + a, y + b, z + c))  # noqa: E731
    ways = (
        ("cloth", [whole(*ENDS[0], 0.0026), whole(-0.300, -0.062, 0.0040), whole(-0.322, -0.066, 0.060), whole(-0.3414, -0.0744, 0.0885)]),
        ("cloth 2", [whole(*ENDS[1], 0.0026), whole(-0.262, 0.146, 0.0030), whole(-0.300, 0.140, 0.0060), whole(-0.3290, 0.1130, 0.0170)]),
        ("cloth", [whole(-0.3626, -0.0856, 0.0885), whole(-0.392, -0.072, 0.060), whole(-0.398, -0.030, 0.0050), whole(-0.392, 0.000, 0.0070), whole(-0.3750, 0.0110, 0.0170)]),
    )  # fmt: skip
    for cloth, way in ways:
        tube("lead", way, 0.0024, mats[cloth], 14)


def _paper(mats, here, wide, deep):
    """A sheet of squared paper with a corner that comes up; and where each place of it is."""
    lift = lambda px, py: 0.0004 + 0.013 * max(0.0, (py / deep - px / wide) - 0.70) ** 1.7  # noqa: E731
    many = (32, 24)
    rows = [(px, py, lift(px, py)) for j in range(many[1] + 1) for i in range(many[0] + 1) for px, py in ((wide * (i / many[0] - 0.5), deep * (j / many[1] - 0.5)),)]  # fmt: skip
    across = many[0] + 1
    faces = [(k + across * j, k + 1 + across * j, k + 1 + across * (j + 1), k + across * (j + 1)) for j in range(many[1]) for k in range(many[0])]  # fmt: skip
    add("sheet", smooth(_mesh("sheet", rows, faces), 60), mats["drawing"], here(0, 0))
    on = lambda px, py: here(px, py, lift(px, py) + 0.00010)  # noqa: E731
    for k in range(1, int(wide / 0.005)):
        px = k * 0.005 - wide / 2
        _stroke([on(px, deep * (j / 6 - 0.5) * 0.985) for j in range(7)], mats["squares"], 0.00007)
    for k in range(1, int(deep / 0.005)):
        py = k * 0.005 - deep / 2
        _stroke([on(wide * (j / 8 - 0.5) * 0.99, py) for j in range(9)], mats["squares"], 0.00007)
    return on


def _circuit(mats, rng, here):
    """How it is wired: a cell, a switch and the coil go round on one side; and on the other, what
    the plate closes when it is pulled."""
    on, ink = _paper(mats, here, 0.180, 0.130), mats["graphite"]
    shaky = lambda points: [on(px + rng.normal(0, 0.00018), py + rng.normal(0, 0.00018)) for px, py in points]  # fmt: skip  # noqa: E731
    # A soft pencil, pressed hard: it has to be read from the other side of the glass.
    line = lambda *points: _stroke(shaky(points), ink, 0.00036)  # noqa: E731

    def ring(px, py, r):
        _stroke(shaky([(px + r * math.cos(a), py + r * math.sin(a)) for a in np.linspace(0.3, 6.7, 13)]), ink, 0.00032)  # fmt: skip

    # The cell, a long line and a short one, and the switch, open.
    line((-0.070, 0.004), (-0.070, 0.040), (-0.044, 0.040))
    line((-0.077, 0.004), (-0.063, 0.004))
    line((-0.0735, -0.001), (-0.0665, -0.001))
    line((-0.070, -0.001), (-0.070, -0.036), (-0.020, -0.036), (-0.020, -0.022))
    ring(-0.0425, 0.040, 0.0014)
    line((-0.0415, 0.0412), (-0.0270, 0.0490))
    ring(-0.0245, 0.040, 0.0014)
    line((-0.023, 0.040), (-0.010, 0.040), (-0.010, 0.034), (-0.020, 0.026))
    # The coil, turn by turn, round its iron.
    turns = [(-0.020 + 0.0075 * math.sin(a), 0.026 - 0.048 * a / (12 * math.pi) + 0.0018 * math.cos(a)) for a in np.linspace(0, 12 * math.pi, 61)]  # fmt: skip
    _stroke(shaky(turns), ink, 0.00030)
    for px in (-0.0235, -0.0165):
        line((px, 0.030), (px, -0.026))
    # The plate it pulls, on its hinge, and what that pushes.
    line((-0.002, 0.030), (0.0005, -0.026))
    ring(0.0005, -0.0285, 0.0016)
    line((0.000, 0.012), (0.019, 0.012))
    # Three springs, and what the middle one touches; to a lamp.
    for px, top in ((0.022, 0.036), (0.032, 0.030), (0.042, 0.036)):
        line((px, -0.030), (px + 0.0010, 0.004), (px - 0.0006, top))
    for px, py in ((0.0275, 0.028), (0.0370, 0.028)):
        ring(px, py, 0.0011)
    line((0.032, -0.030), (0.032, -0.040), (0.068, -0.040), (0.068, -0.010))
    line((0.042, 0.036), (0.042, 0.044), (0.068, 0.044), (0.068, 0.004))
    ring(0.068, -0.003, 0.0068)
    line((0.0632, -0.0078), (0.0728, 0.0018))
    line((0.0632, 0.0018), (0.0728, -0.0078))
    for words, size, start in (("PILA", 0.0048, (-0.0600, 0.0000)), ("BOBINA", 0.0048, (-0.0560, -0.0310)), ("CONTACTOS", 0.0048, (0.0110, 0.0500)),
                               ("LAMPARA", 0.0044, (0.0420, -0.0510)), ("RELE 0021", 0.0060, (-0.0800, 0.0535))):  # fmt: skip
        written(words, size, ink, on, start, rng, 0.00030)
    # An arrow, from what is said of the iron to it.
    line((-0.0300, -0.0420), (-0.0200, -0.0290))
    written("HIERRO", 0.0044, ink, on, (-0.0560, -0.0470), rng, 0.00028)
    # The pencil across a corner of it.
    lies, foot = turned((-0.90, -0.44, 0.0)), here(0.106, -0.0310, 0.0036)
    lathe("pencil", [(0.0036, 0.0), (0.0036, 0.0960), (0, 0.0960)], mats["paint"], foot, lies, 6)
    lathe("pencil wood", [(0.0036, 0.0960), (0.0010, 0.1080), (0, 0.1080)], mats["cut"], foot, lies, 20)  # fmt: skip
    lathe("pencil lead", [(0.0010, 0.1078), (0.0002, 0.1114), (0, 0.1114)], mats["graphite"], foot, lies, 12)  # fmt: skip


def _reel(mats, rng, here):
    """What it is wound with: on its reel, with its end loose on the cloth."""
    low, high, r = 0.0048, 0.0500, 0.0290
    flange = [(0, 0.0), (0.0365, 0.0), (0.0372, 0.0008), (0.0372, 0.0040), (0.0365, 0.0048), (0, 0.0048)]  # fmt: skip
    for up in (0.0002, high):
        lathe("reel flange", flange, mats["pertinax"], here(0, 0, up), steps=72)
    turns, many = [], 58
    for k in range(many):
        # A turn a little prouder here and there, as whoever wound it let it go.
        up, out = low + (high - low) * k / many, r + 0.00022 * rng.normal()
        turns += [(out - 0.00030, up), (out, up + (high - low) / many * 0.5)]
    lathe("coil wire", [(r - 0.0004, low), *turns, (r - 0.0004, high)], mats["wire"], here(0, 0, 0.0002), steps=88)  # fmt: skip
    top = high + 0.0050
    lathe("reel label", [(0.0270, 0.0), (0, 0.0)], mats["paper"], here(0, 0, top + 0.0002), steps=64)
    lathe("reel hole", [(0.0058, 0.0), (0, 0.0)], mats["bakelite"], here(0, 0, top + 0.0003), steps=40)  # fmt: skip
    lathe("eyelet", [(0.0056, 0.0), (0.0068, 0.0), (0.0066, 0.0007), (0.0058, 0.0008), (0.0056, 0.0)], mats["brass"], here(0, 0, top + 0.0002), steps=48)  # fmt: skip
    for words, size, py in (("HILO ESMALTADO", 0.0034, 0.0170), ("0,1 mm", 0.0062, 0.0098), ("SLX", 0.0056, -0.0125), ("ENAMELLED WIRE", 0.0030, -0.0190)):  # fmt: skip
        text("reel words", words, size, mats["ink"], here(0, py, top + 0.0004), (0, 0, 0), 0.00006)
    loose = [here(r * math.cos(a), r * math.sin(a), 0.044) for a in (3.6, 3.9)]
    loose += [here(-0.0400, -0.0420, 0.0300), here(-0.0560, -0.0400, 0.0040), here(-0.0720, -0.0240, 0.0008), here(-0.0600, -0.0100, 0.0010), here(-0.0480, -0.0220, 0.0012), here(-0.0640, -0.0380, 0.0008), here(-0.0860, -0.0340, 0.0024)]  # fmt: skip
    tube("coil wire", loose, 0.00026, mats["wire"], 12)


def _sawn(mats, rng, here):
    """Half of a coil: its iron in the middle, and round it the wire in layers, with a paper
    between each and the next."""
    long, r, steps = 0.056, 0.0215, 40
    rows = [(px, -r * math.cos(math.pi * k / steps), r * math.sin(math.pi * k / steps)) for px in (-long / 2, long / 2) for k in range(steps + 1)]  # fmt: skip
    n = steps + 1
    # It lies on its round side, and what was sawn looks up.
    rows = [(px, py, r - pz) for px, py, pz in rows]
    faces = [(k, k + 1, n + k + 1, n + k) for k in range(steps)] + [tuple(range(n))[::-1], tuple(range(n, 2 * n))]  # fmt: skip
    add("coil wire", smooth(_mesh("coil wire", rows, faces), 40), mats["wire"], here(0, 0, 0.0002))
    top = r + 0.0002
    box("core", (long + 0.012, 0.0150, 0.0010), here(0, 0, top - 0.0008), mats["iron"], 0.0003)
    layers, first = 9, 0.0078
    step = (r - first) / layers
    for side in (-1, 1):
        for k in range(layers):
            middle = side * (first + (k + 0.5) * step)
            box("layer", (long - 0.0006, step * 0.24, 0.0005), here(0, middle - side * step * 0.38, top - 0.0001), mats["layer"], 0.0)  # fmt: skip
            # Each layer, its turns cut across: as many copper dots in a row.
            for j in range(26):
                px = (j + 0.5 + 0.5 * (k % 2)) * (long - 0.0030) / 26.5 - (long - 0.0030) / 2
                box("cut turn", (0.00150, step * 0.66, 0.0004), here(px, middle + side * step * 0.10, top - 0.0001), mats["wire"], 0.0)  # fmt: skip
    for side in (-1, 1):
        # The cheeks that keep it all together, sawn with it.
        px = side * (long / 2 + 0.0014)
        edge = [(-0.0250, 0.0), *((-0.0250 * math.cos(math.pi * k / 24), -0.0250 * math.sin(math.pi * k / 24)) for k in range(1, 24)), (0.0250, 0.0)]  # fmt: skip
        outline_plate("cheek", edge, [], 0.0024, mats["pertinax"], here(px + 0.0012, 0, 0.0252), (math.pi / 2, 0, math.pi / 2), 0.0003)  # fmt: skip


def _gauge(mats, rng, here):
    """Leaves of steel, each as thick as it says, on one pin: with them one tells how far a
    contact is from the other."""
    outline = lambda a, b, wide: [(a, -wide), (b - wide, -wide), (b - wide * 0.4, -wide * 0.8), (b, 0.0), (b - wide * 0.4, wide * 0.8), (b - wide, wide), (a, wide)]  # fmt: skip  # noqa: E731
    for n, (thick, turn) in enumerate((("0,05", -4), ("0,10", 9), ("0,20", 21), ("0,30", 36), ("0,40", 49), ("0,50", 66))):  # fmt: skip
        up, a = 0.0024 + 0.00075 * n, math.radians(turn)
        outline_plate("gauge leaf", outline(-0.0050, 0.0800, 0.0056), [], 0.00045, mats["gauge"], here(0, 0, up), (0, 0, a), 0.00010)  # fmt: skip
        text("gauge words", thick, 0.0044, mats["ink"], here(0.056 * math.cos(a), 0.056 * math.sin(a), up + 0.00050), (0, 0, a), 0.00008)  # fmt: skip
    # Its two sides, that they fold into, and the pin with its nut.
    for up in (0.0002, 0.0072):
        outline_plate("gauge side", outline(-0.0900, 0.0070, 0.0068), [], 0.0014, mats["steel"], here(0, 0, up), (0, 0, math.radians(8)), 0.0004)  # fmt: skip
    lathe("gauge nut", [(0.0, 0.0), (0.0050, 0.0), (0.0054, 0.0005), (0.0054, 0.0030), (0.0046, 0.0038), (0, 0.0038)], mats["brass"], here(0, 0, 0.0086), steps=48)  # fmt: skip
    screw(mats["brass"], here(0, 0, 0.0124), 0.0030, spin=1.1)
    a = math.radians(8)
    far = lambda out: here(-out * math.cos(a), -out * math.sin(a), 0.0087)  # noqa: E731
    text("gauge words", "SLX   mm", 0.0060, mats["ink"], far(0.052), (0, 0, a), 0.0001)
    rod("gauge pin", 0.0022, 0.0086, far(0.085) - Vector((0, 0, 0.0040)), mats["brass"], "Z", 0.0004, 20)  # fmt: skip


def _springs(mats, rng, here):
    """Some that were taken out of it, on the lid of a box: each with its contact of silver, and
    one of them, worn, with a black spot in the middle."""
    outline_plate("tray", rounded(0.150, 0.058, 0.0040), [], 0.0012, mats["tray"], here(0, 0, 0.0002), bevel=0.0003)  # fmt: skip
    for sx, sy, wide, deep in ((0, -1, 0.150, 0.0014), (0, 1, 0.150, 0.0014), (-1, 0, 0.0014, 0.056), (1, 0, 0.0014, 0.056)):  # fmt: skip
        box("tray edge", (wide, deep, 0.0085), here(sx * 0.0743, sy * 0.0283, 0.0010), mats["tray"], 0.0005)  # fmt: skip
    for n, (py, turn, long) in enumerate(((-0.0185, 2, 0.118), (-0.0065, -3, 0.118), (0.0060, 1.5, 0.104), (0.0180, -2, 0.118))):  # fmt: skip
        with Facing(here(0, py, 0), math.radians(turn)):
            bow = [(px, 0.0032 + 0.0050 * math.sin(math.pi * (px / long + 0.5)) * (1 if n % 2 else 0.5)) for px in np.linspace(-long / 2, long / 2, 12)]  # fmt: skip
            _leaf(mats["spring"], here, bow, py, 0.0064, 0.0005)
            px, up = bow[-2]
            lathe("contact", [(0.0021, 0.0), (0.0021, 0.0004), (0.0016, 0.0011), (0.0006, 0.0014), (0, 0.0014)], mats["silver"], here(px, py, up + 0.0002), steps=32)  # fmt: skip
            if n == 2:
                lathe("burnt", [(0.0008, 0.0), (0, 0.0001)], mats["bakelite"], here(px, py, up + 0.0016), steps=16)  # fmt: skip
            # The hole it is held by.
            lathe("hole", [(0.0014, 0.0), (0, 0.0)], mats["bakelite"], here(bow[1][0], py, bow[1][1] + 0.0004), steps=20)  # fmt: skip


def _switch(mats, rng, here):
    """A blade of copper that goes down between two others: one sees that it is open."""
    box("switch base", (0.074, 0.118, 0.0100), here(0, 0, 0.0030), mats["slate"], 0.0016)
    for px in (-0.030, 0.030):
        for py in (-0.052, 0.052):
            rod("switch foot", 0.0042, 0.0032, here(px, py, 0.0018), mats["bakelite"], "Z", 0.0005, 24)  # fmt: skip
    top = 0.0130
    for py in (-0.030, 0.030):
        box("switch clip foot", (0.0160, 0.0150, 0.0016), here(0, py, top), mats["brass"], 0.0004)
        for side in (-1, 1):
            box("switch clip", (0.0014, 0.0110, 0.0150), here(side * 0.0022, py, top + 0.0012), mats["brass"], 0.0005, (0, side * (0.05 if py > 0 else 0.0), 0))  # fmt: skip
            screw(mats["steel"], here(side * 0.0058, py, top + 0.0016), 0.0018, spin=side + py * 40)
        # Where each wire goes in.
        px = 0.0230 if py > 0 else -0.0230
        box("switch strip", (0.0230, 0.0070, 0.0010), here(px / 2, py + (0.012 if py > 0 else -0.012), top), mats["brass"], 0.0003)  # fmt: skip
        spot = here(px, py + (0.021 if py > 0 else -0.021), top)
        box("switch strip", (0.0080, 0.0230, 0.0010), here(px, py + (0.014 if py > 0 else -0.014), top), mats["brass"], 0.0003)  # fmt: skip
        rod("switch post", 0.0026, 0.0150, spot + Vector((0, 0, 0.0075)), mats["brass"], "Z", 0.0005, 24)  # fmt: skip
        ribs = [((0.0066 if k % 4 in (0, 1) else 0.0061) * math.cos(2 * math.pi * k / 80), (0.0066 if k % 4 in (0, 1) else 0.0061) * math.sin(2 * math.pi * k / 80)) for k in range(80)]  # fmt: skip
        outline_plate("thumb nut", ribs, [], 0.0056, mats["brass"], spot + Vector((0, 0, 0.0056)), bevel=0.0006)  # fmt: skip
    # The blade, up on its pin, and what one takes it by.
    pin, a = here(0, -0.030, top + 0.0110), math.radians(52)
    rod("switch pin", 0.0016, 0.0110, pin, mats["steel"], "X", 0.0003, 20)
    way = Vector((0, math.cos(a), math.sin(a)))
    blade = [(-0.0060, -0.0046), (0.0680, -0.0046), (0.0720, -0.0026), (0.0720, 0.0026), (0.0680, 0.0046), (-0.0060, 0.0046)]  # fmt: skip
    # It is thick across the board, and goes up along `way`.
    out = Vector((1, 0, 0))
    lies = Matrix((way, out.cross(way), out)).transposed().to_euler()
    outline_plate("switch blade", blade, [], 0.0018, mats["wire"], pin - out * 0.0009, lies, 0.0003)
    grip = [(0, 0), (0.0048, 0.0004), (0.0062, 0.0040), (0.0054, 0.0140), (0.0068, 0.0260), (0.0056, 0.0330), (0, 0.0345)]  # fmt: skip
    lathe("switch grip", grip, mats["bakelite"], pin + way * 0.0700, turned(way), 40)
    lathe("switch ferrule", [(0.0030, 0), (0.0052, 0.0004), (0.0052, 0.0050), (0.0030, 0.0054)], mats["brass"], pin + way * 0.0668, turned(way), 32)  # fmt: skip


def _cell(mats, rng, here):
    """A dry cell in its paper, with its two posts."""
    r, tall = 0.0280, 0.0760
    lathe("cell", [(0, 0.0), (r - 0.0010, 0.0), (r, 0.0010), (r, tall), (r - 0.0004, tall + 0.0006)], mats["sleeve"], here(0, 0, 0.0002), steps=88)  # fmt: skip
    for low, high in ((0.0040, 0.0070), (0.0180, 0.0560), (tall - 0.0060, tall - 0.0030)):
        lathe("cell band", [(r + 0.00012, low), (r + 0.00012, high)], mats["band"], here(0, 0, 0.0002), steps=88)  # fmt: skip
    # The pitch it was shut with, that sank as it dried.
    lathe("cell top", [(r - 0.0006, tall - 0.0004), (r * 0.7, tall - 0.0016), (r * 0.3, tall - 0.0010), (0, tall - 0.0008)], mats["bakelite"], here(0, 0, 0.0002), steps=64)  # fmt: skip
    for px in (-0.0120, 0.0120):
        post = here(px, 0, tall - 0.0010)
        lathe("cell cap", [(0.0052, 0.0), (0.0052, 0.0030), (0.0044, 0.0036), (0, 0.0036)], mats["brass"], post, steps=32)  # fmt: skip
        rod("cell post", 0.0020, 0.0170, post + Vector((0, 0, 0.0085)), mats["brass"], "Z", 0.0004, 20)
        lathe("cell nut", [(0.0020, 0.0), (0.0052, 0.0), (0.0055, 0.0004), (0.0055, 0.0040), (0.0050, 0.0046), (0.0020, 0.0046)], mats["brass"], post + Vector((0, 0, 0.0078)), steps=24)  # fmt: skip
    # What it says, round it: each letter where it is on the paper.
    for words, size, up in (("PILA SECA", 0.0084, 0.0440), ("1,5 V", 0.0125, 0.0300), ("DRY CELL  SLX", 0.0056, 0.0215)):  # fmt: skip
        for k, letter in enumerate(words):
            a = -math.pi / 2 + (k - (len(words) - 1) / 2) * size * 0.80 / r
            if letter != " ":
                spot = here((r + 0.0003) * math.cos(a), (r + 0.0003) * math.sin(a), up)
                text("cell words", letter, size, mats["ink"], spot, (math.pi / 2, 0, a + math.pi / 2), 0.0001)  # fmt: skip


def _made(mats, here):
    # Its board, and four feet of brass.
    box("base", (0.380, 0.190, 0.022), here(0, 0, 0.010), mats["wood"], 0.0050)
    box("base step", (0.392, 0.202, 0.008), here(0, 0, 0.004), mats["wood"], 0.0028)
    for px in (-0.170, 0.170):
        for py in (-0.075, 0.075):
            lathe("foot", [(0.0, 0), (0.0100, 0), (0.0110, 0.0010), (0.0110, 0.0036), (0, 0.0036)],
                  mats["brass"], here(px, py, 0.0002), steps=40)  # fmt: skip
    top = 0.032
    _yoke(mats, here, top)
    _coil(mats, here, top)
    _contacts(mats, here, top)
    _wires(mats, here, top)
    plate = here(0.0, -0.0790, top)
    # It leans to whoever reads it.
    lean = (math.radians(24), 0, 0)
    size, words = (0.140, 0.0210), "RELÉ · RELAY   Nº 0021"
    name_plate(size, words, 0.0108, plate + Vector((0, 0, 0.0046)), lean, mats["brass"])
    box(
        "plate foot", (0.136, 0.0064, 0.0058), plate + Vector((0, 0.0062, 0)), mats["brass"], 0.0006
    )


def _yoke(mats, here, top):
    """The iron the pull goes round: an L under the coil and up its back end,
    and the plate at the other that it moves."""
    axis = top + COIL_Z
    box("yoke", (0.206, 0.052, 0.0110), here(-0.006, 0, top + 0.0120), mats["iron"], 0.0016)
    box(
        "heel",
        (0.0110, 0.052, COIL_Z + 0.030),
        here(-0.1035, 0, top + 0.0120),
        mats["iron"],
        0.0016,
    )
    for px in (-0.080, 0.070):
        box("shoe", (0.026, 0.070, 0.0122), here(px, 0, top), mats["bakelite"], 0.0014)
        for py in (-0.030, 0.030):
            screw(mats["steel"], here(px, py, top + 0.0122), 0.0032, spin=px * 30 + py * 80)
    # The core comes out of the heel with its nut.
    rod("core", 0.0125, 0.206, here(-0.006, 0, axis), mats["iron"], "X", 0.0008)
    lathe("pole", [(0.0, 0.0), (0.0190, 0.0), (0.0200, 0.0010), (0.0200, 0.0062), (0.0190, 0.0072), (0, 0.0072)],
          mats["iron"], here(0.0880, 0, axis), turned((1, 0, 0)), 96)  # fmt: skip
    nut = [
        (0.0145 * math.cos(math.radians(60 * k)), 0.0145 * math.sin(math.radians(60 * k)))
        for k in range(6)
    ]
    outline_plate(
        "core nut",
        nut,
        [],
        0.0085,
        mats["steel"],
        here(-0.1090, 0, axis),
        turned((-1, 0, 0)),
        bevel=0.0010,
    )
    rod("core end", 0.0076, 0.008, here(-0.1190, 0, axis), mats["steel"], "X", 0.0010)
    # The plate hangs from the knife edge of the yoke, a hair away from the
    # pole: it has just let go.
    lean = math.radians(3.2)
    hinge = here(0.1005, 0, top + 0.0230)

    def on(out, py, up):
        """Of the plate: away from the coil, across, and up from its hinge."""
        return hinge + Vector(
            (
                out * math.cos(lean) + up * math.sin(lean),
                py,
                up * math.cos(lean) - out * math.sin(lean),
            )
        )

    turn = (0, lean, 0)
    box("armature", (0.0068, 0.056, 0.094), on(0.0034, 0, -0.002), mats["iron"], 0.0014, turn)
    box("arm", (0.060, 0.030, 0.0062), on(-0.0240, 0, 0.0925), mats["iron"], 0.0014, turn)
    lathe("stop", [(0, 0), (0.0052, 0), (0.0056, 0.0004), (0.0056, 0.0012), (0, 0.0014)], mats["brass"],
          on(-0.0001, 0, COIL_Z - 0.0230), turned((-1, 0, 0)), 40)  # fmt: skip
    for py in (-0.019, 0.019):
        screw(mats["steel"], on(0.0068, py, 0.012), 0.0040, (1, 0, 0), spin=py * 50)
        box(
            "bracket",
            (0.0020, 0.012, 0.030),
            here(0.1010, py * 1.42, top + 0.006),
            mats["brass"],
            0.0006,
        )
    # What brings it back.
    start, end = on(0.0110, 0, 0.0060), here(0.1220, 0, top + 0.0020)
    way = end - start
    helix("return spring", 0.0048, 13, way.length, 0.00055, mats["steel"], start, turned(way), 28)
    box("hook", (0.024, 0.010, 0.0020), here(0.1180, 0, top + 0.0002), mats["brass"], 0.0005)
    screw(mats["brass"], here(0.1250, 0, top + 0.0022), 0.0030, spin=0.9)


def _coil(mats, here, top):
    axis = top + COIL_Z
    for px, side in ((-0.0905, 1), (0.0790, 1)):
        cheek = [
            (0.0128, 0.0),
            (0.0400, 0.0),
            (0.0410, 0.0010),
            (0.0410, 0.0050),
            (0.0400, 0.0060),
            (0.0128, 0.0060),
        ]
        lathe(
            "cheek",
            [*cheek, cheek[0]],
            mats["pertinax"],
            here(px, 0, axis),
            turned((side, 0, 0)),
            128,
        )
    # Turn beside turn; the last layer doesn't get all the way.
    wire = 0.00062
    first, last = -0.0843, 0.0788
    count = int((last - first) / (2 * wire))
    helix(
        "winding",
        WOUND,
        count,
        last - first,
        wire,
        mats["wire"],
        here(first, 0, axis),
        turned((1, 0, 0)),
        64,
    )
    rod(
        "under",
        WOUND - 0.0002,
        last - first,
        here((first + last) / 2, 0, axis),
        mats["wire"],
        "X",
        0.0002,
        96,
    )
    half = int(count * 0.70)
    helix("last layer", WOUND + 2 * wire, half, half * 2 * wire, wire, mats["wire"],
          here(first, 0, axis), turned((1, 0, 0)), 64)  # fmt: skip
    end = first + half * 2 * wire
    band = [
        (WOUND + 0.0021, -0.0070),
        (WOUND + 0.0024, -0.0066),
        (WOUND + 0.0024, 0.0066),
        (WOUND + 0.0021, 0.0070),
    ]
    lathe("tape", band, mats["tape"], here(end - 0.010, 0, axis), turned((1, 0, 0)), 96)
    # Its label, bent round it.
    points, faces, steps = [], [], 28
    r = WOUND + 0.0026
    for k in range(steps + 1):
        a = math.radians(38 + 62 * k / steps)
        for px in (-0.062, -0.010):
            points.append(here(px, -r * math.sin(a), axis + r * math.cos(a)))
    for k in range(steps):
        faces.append((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2))
    label = add(
        "label", smooth(_mesh("label", points, [tuple(reversed(f)) for f in faces])), mats["paper"]
    )
    label.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.0002
    from shapes import printed_round

    for line, size, degrees in (
        ("5000 Ω", 0.0080, 54),
        ("0,1 mm · 32 000 v.", 0.0046, 71),
        (f"{MAKER} 74589", 0.0046, 85),
    ):
        printed_round("label line", line, size, mats["ink"], r + 0.00025, here(-0.036, 0, axis),
                      (math.radians(degrees), 0, 0))  # fmt: skip


def _contacts(mats, here, top):
    """Three pairs of springs in a pile, held between slips of pertinax; the
    long one of each pair is moved by the card, and shuts on the short one."""
    pile_x, first = -0.0720, top + COIL_Z + 0.0560
    deep, leaf = 0.0105, 0.0009
    box("pile foot", (0.044, 0.050, 0.0060), here(pile_x, 0, first - 0.0118), mats["iron"], 0.0010)
    for py in (-0.020, 0.020):
        box(
            "pillar",
            (0.010, 0.007, 0.0200),
            here(-0.0935, py, first - 0.0300),
            mats["iron"],
            0.0012,
        )
    level = first - 0.0058
    ends = []
    for pair in range(3):
        for moved in (True, False):
            box("slip", (0.044, 0.050, 0.0046), here(pile_x, 0, level), mats["pertinax"], 0.0005)
            level += 0.0046
            for side in (-1, 1):
                py = side * 0.0130
                long = 0.1740 if moved else 0.1500
                bent = 0.0014 if moved else 0.0
                path = [(-0.108, level), (-0.050, level), (-0.108 + long * 0.75, level + bent * 0.4),
                        (-0.108 + long, level + bent)]  # fmt: skip
                _leaf(mats["spring"], here, path, py, deep, leaf)
                box(
                    "tag",
                    (0.012, 0.0062, leaf * 1.2),
                    here(-0.1130, py, level - leaf * 0.6),
                    mats["brass"],
                    0.0002,
                )
                tip = -0.108 + 0.1500 - 0.0085
                height = level + bent * 0.85 if moved else level
                side_up = 1 if moved else -1
                dome = [
                    (0.0, 0.0),
                    (0.0031, 0.0),
                    (0.0031, 0.0009),
                    (0.0024, 0.0017),
                    (0.0010, 0.0021),
                    (0, 0.0021),
                ]
                lathe("contact", dome, mats["silver"], here(tip, py, height + side_up * leaf / 2),
                      turned((0, 0, side_up)), 32)  # fmt: skip
                lathe("rivet", [(0, 0), (0.0021, 0), (0.0017, 0.0007), (0, 0.0009)], mats["silver"],
                      here(tip, py, height - side_up * leaf / 2), turned((0, 0, -side_up)), 24)  # fmt: skip
                ends.append((here(-0.1185, py, level), pair, moved, side))
            level += leaf
    box("pile top", (0.044, 0.050, 0.0046), here(pile_x, 0, level), mats["pertinax"], 0.0005)
    box("clamp", (0.040, 0.046, 0.0028), here(pile_x, 0, level + 0.0046), mats["iron"], 0.0008)
    for px in (-0.0120, 0.0120):
        screw(mats["steel"], here(pile_x + px, 0, level + 0.0074), 0.0046, spin=px * 90 + 0.5)
    # The card: the plate's arm lifts it, and it lifts the long springs.
    outline = [(-0.0205, 0.0), (0.0205, 0.0), (0.0205, level - first + 0.0170), (0.0165, level - first + 0.0210),
               (-0.0165, level - first + 0.0210), (-0.0205, level - first + 0.0170)]  # fmt: skip
    base = here(0.0580, 0, first - 0.0125)
    outline_plate("card", outline, [(0, 0.0230 + 0.0145 * 0, 0.0034)], 0.0026, mats["pertinax"], base,
                  (math.pi / 2, 0, math.pi / 2), 0.0004)  # fmt: skip
    return ends


def _leaf(mat, here, path, py, deep, thick):
    """A spring: a strip bent along (x, z), parted at its end."""
    verts, faces = [], []
    for px, pz in path:
        for off in (-deep / 2, deep / 2):
            for up in (-thick / 2, thick / 2):
                verts.append(here(px, py + off, pz + up))
    for k in range(len(path) - 1):
        a, b = 4 * k, 4 * k + 4
        faces += [
            (a + 1, b + 1, b + 3, a + 3),
            (a + 2, b + 2, b, a),
            (a, b, b + 1, a + 1),
            (a + 3, b + 3, b + 2, a + 2),
        ]
    faces += [
        (0, 1, 3, 2),
        (4 * len(path) - 4, 4 * len(path) - 2, 4 * len(path) - 1, 4 * len(path) - 3),
    ]
    add("spring", smooth(_mesh("spring", verts, faces), 30), mat, bevel=0.00015, segments=2)


def _wires(mats, here, top):
    """Two posts for the coil, and what goes to them in cotton."""
    for py, cloth in ((-0.0520, "cloth"), (0.0520, "cloth 2")):
        post = here(-0.1500, py, top)
        lathe("post foot", [(0.0, 0), (0.0120, 0), (0.0126, 0.0008), (0.0126, 0.0040), (0.0110, 0.0056), (0, 0.0056)],
              mats["bakelite"], post, steps=64)  # fmt: skip
        rod("stud", 0.0030, 0.034, post + Vector((0, 0, 0.0200)), mats["brass"], "Z", 0.0005)
        ribs = []
        for k in range(28 * 4):
            r = 0.0086 if k % 4 in (0, 1) else 0.0080
            ribs.append((r * math.cos(2 * math.pi * k / 112), r * math.sin(2 * math.pi * k / 112)))
        outline_plate(
            "thumb nut",
            ribs,
            [],
            0.0078,
            mats["brass"],
            post + Vector((0, 0, 0.0160)),
            bevel=0.0008,
        )
        rod("washer", 0.0074, 0.0014, post + Vector((0, 0, 0.0128)), mats["brass"], "Z", 0.0003)
        rod("washer", 0.0070, 0.0014, post + Vector((0, 0, 0.0070)), mats["brass"], "Z", 0.0003)
        side = 1 if py > 0 else -1
        axis = top + COIL_Z
        eye = post + Vector((0, 0, 0.0100))
        points = [here(-0.0880, side * 0.0360, axis - 0.0100), here(-0.0960, side * 0.0480, axis - 0.0200),
                  here(-0.1180, side * 0.0570, axis - 0.0480), here(-0.1330, side * 0.0530, top + 0.0180),
                  eye + Vector((0.0070, 0.0, 0.0))]  # fmt: skip
        tube("coil lead", points, 0.0021, mats[cloth], 16)
        ring = [eye + Vector((0.0058 * math.cos(a), 0.0058 * math.sin(a), 0.0))
                for a in (2 * math.pi * k / 16 + 0.3 for k in range(15))]  # fmt: skip
        tube("eye", ring, 0.0010, mats["solder"], 4)
        out = [eye + Vector((-0.0070, 0, 0)), here(-0.1720, py * 1.05, top + 0.0100),
               here(-0.1960, py * 1.15, top - 0.0060), here(-0.2160, py * 1.35, 0.0040),
               here(-0.2620, py * 1.75, 0.0026)]  # fmt: skip
        tube("lead", out, 0.0024, mats[cloth], 16)
