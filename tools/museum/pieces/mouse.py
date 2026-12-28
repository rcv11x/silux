"""The wooden mouse: a block carved by hand, a button, and the cable that comes
out towards the wrist; and another one on its back, to see its two wheels.
Around 1965."""

import math

import bmesh
import bpy
import numpy as np
import surfaces
from mathutils import Vector
from shapes import _mesh, add, box, lathe, material, rod, smooth, text, tube

from pieces.parts import Facing, outline_plate, rounded, screw, turned
from pieces.writing import _stroke, written

SHOT = dict(
    cam=((0.055, -0.345, 1.195), (0.006, 0.014, 0.878), 45),
    focus=(0.000, -0.010, 0.895),
    stop=14.0,
    torch=((-0.400, -0.420, 1.300), (0.010, 0.010, 0.880), 27, 27, 60),
    spill=0.12,
    moon=2.0,
    exposure=1.15,
    board=(0.030, 0.034, 0.030),
)

LONG, WIDE, TALL = 0.102, 0.071, 0.041


def _pine(name, seed, raw=False):
    """Redwood under shellac: rings, end grain, and darker where a palm and
    two fingers rested for years. `raw`, as it came from the saw."""
    g = surfaces.Graph(name)
    own = g.node("TexCoord").outputs["Object"]
    bent = g.moved(
        (1.0, 1.0, 1.0), (seed * 0.031, 0.070 + seed * 0.004, -0.115), (0.05, 0.09, 0.02), own
    )
    axes = g.node("SeparateXYZ")
    g.put(axes.inputs[0], bent)
    slow = g.noise(0.060, 3.0, 0.5, g.moved((0.22, 1, 1), at=own))
    far = g.math("SQRT", g.plus(g.times(axes.outputs["Y"], axes.outputs["Y"]),
                                g.times(axes.outputs["Z"], axes.outputs["Z"])))  # fmt: skip
    far = g.plus(far, g.times(g.less(slow, 0.5), 0.012))
    # No two years as wide: a dry one, and the next line is right beside.
    far = g.plus(far, g.times(g.less(g.noise(0.0085, 2.0, 0.5, g.moved((0.10, 1, 1), at=own)), 0.5), 0.0030))  # fmt: skip
    ring = g.math("FRACT", g.times(far, 1 / 0.0027))
    late = g.between(ring, 0.42, 0.93)
    late = g.times(late, g.between(ring, 0.93, 1.0, (1.0, 0.0)))
    fibre = g.noise(0.00055, 4.0, 0.7, g.moved((0.035, 1, 1), at=own))
    pores = g.between(
        g.noise(0.00042, 3.0, 0.7, g.moved((0.05, 1, 1), (3, 1, 2), at=own)), 0.60, 0.72
    )
    tone = g.blend(
        g.plus(g.times(late, 0.58), g.times(fibre, 0.30)),
        (0.500, 0.300, 0.160) if raw else (0.350, 0.172, 0.078),
        (0.300, 0.150, 0.070) if raw else (0.160, 0.058, 0.025),
    )
    tone = g.blend(g.times(pores, 0.45), tone, (0.090, 0.030, 0.013))
    if raw:
        # What the saw left: a line at each stroke, not quite straight.
        teeth = g.noise(0.0011, 2.0, 0.6, g.moved((1, 0.05, 0.05), at=own))
        soiled = g.between(g.noise(0.030, 4.0, 0.6), 0.45, 0.80)
        tone = g.blend(g.times(soiled, 0.30), tone, (0.180, 0.110, 0.065))
        tone = g.blend(g.times(g.between(teeth, 0.52, 0.72), 0.22), tone, (0.150, 0.080, 0.040))
        normal = g.bump(teeth, 0.00012, g.bump(pores, -0.00005))
        return g.done(g.dusted(g.principled(base_color=tone, roughness=0.82, normal=normal), 0.30))
    # A palm on its back and a finger at each side.
    place = g.node("SeparateXYZ")
    g.put(place.inputs[0], own)
    worn = None
    for at, half in (((-0.012, 0.0, TALL), (0.040, 0.030, 0.020)), ((0.020, 0.036, 0.020), (0.022, 0.014, 0.016)),
                     ((0.020, -0.036, 0.020), (0.022, 0.014, 0.016))):  # fmt: skip
        near = g.node("VectorMath", operation="LENGTH")
        scale = tuple(1 / h for h in half)
        g.put(near.inputs[0], g.moved(scale, tuple(-a * b for a, b in zip(at, scale)), at=own))
        spot = g.between(
            g.plus(near.outputs["Value"], g.times(g.noise(0.012, 4.0), 0.5)), 0.55, 1.45, (1.0, 0.0)
        )
        worn = spot if worn is None else g.most(worn, spot)
    tone = g.blend(g.times(worn, 0.62), tone, (0.105, 0.038, 0.016))
    stained = g.between(g.noise(0.020, 5.0, 0.65), 0.46, 0.76)
    tone = g.blend(g.times(stained, 0.34), tone, (0.130, 0.055, 0.025))
    tone = g.blend(g.times(g.edges(0.0075), 0.50), tone, (0.560, 0.330, 0.160))
    tone = g.blend(g.times(g.corners(0.008), 0.6), tone, (0.028, 0.013, 0.007))
    marks = g.scan("Scratches003", "Opacity", wide=0.17)
    dents = g.between(g.noise(0.0080, 2.0, 0.5), 0.70, 0.80)
    normal = g.bump(late, 0.000045, g.bump(pores, -0.00005, g.bump(dents, -0.00025)))
    skin = g.plus(g.plus(0.16, g.times(g.less(1.0, worn), 0.14)), g.times(marks, 0.24))
    shader = g.principled(
        base_color=tone, roughness=0.50, normal=normal, coat_weight=0.75, coat_roughness=skin,
        coat_ior=1.50, coat_normal=g.bump(marks, 0.00003, normal),
    )  # fmt: skip
    return g.done(g.dusted(shader, 0.20))


def materials():
    return {
        "wood": _pine("mouse wood", 1),
        "other wood": _pine("other mouse wood", 7),
        "red": surfaces.bakelite("mouse button", (0.330, 0.014, 0.008), 0.18, 1.0),
        "black": surfaces.bakelite("mouse black", dust=0.20, touched=0.4),
        "steel": surfaces.valve_metal("mouse steel", (0.50, 0.50, 0.51), 1.0, 0.22),
        "dark steel": surfaces.valve_metal("mouse dark steel", (0.16, 0.16, 0.165), 1.0, 0.32),
        "brass": surfaces.brass("mouse brass", 0.24),
        "plate": surfaces.brushed_aluminium("mouse plate", 0.22),
        "cloth": surfaces.braided_cloth(
            "mouse cable", (0.115, 0.110, 0.100), (0.018, 0.017, 0.016), 18
        ),
        "red wire": material("mouse red wire", (0.42, 0.022, 0.014), 0.42),
        "white wire": material("mouse white wire", (0.56, 0.52, 0.42), 0.42),
        "green wire": material("mouse green wire", (0.030, 0.150, 0.070), 0.42),
        "inside": material("mouse inside", (0.055, 0.024, 0.011), 0.85),
        "solder": surfaces.valve_metal("mouse solder", (0.56, 0.57, 0.58), 1.0, 0.36),
        "ink": material("mouse ink", (0.10, 0.045, 0.022), 0.7),
    }


def build(at):
    mats = materials()
    x, y, z = at
    with Facing((x - 0.030, y - 0.050, z), math.radians(24)):
        _standing(mats, lambda px, py, pz=0.0: Vector((x - 0.030 + px, y - 0.050 + py, z + pz)))
    with Facing((x + 0.075, y + 0.075, z), math.radians(-20)):
        _on_its_back(mats, lambda px, py, pz=0.0: Vector((x + 0.075 + px, y + 0.075 + py, z + pz)))


def _bench():
    """What there is round the block it stands on."""
    plain = lambda name, *how: material(f"mouse {name}", *how)  # noqa: E731
    return materials() | {
        "blank": _pine("mouse blank", 4, raw=True),
        "shaving": plain("shaving", (0.520, 0.330, 0.180), 0.72),
        "graphite": plain("graphite", (0.060, 0.060, 0.064), 0.40),
        "paper": plain("drawing paper", (0.600, 0.585, 0.520), 0.88),
        "squares": plain("squares", (0.330, 0.430, 0.470), 0.90),
        "handle": surfaces.varnished_wood("mouse handle", 0.36, 0.25),
        "blade": surfaces.valve_metal("mouse blade", (0.42, 0.42, 0.43), 1.0, 0.24),
        "rule": surfaces.brushed_aluminium("mouse rule", 0.24),
        "yellow": plain("pencil paint", (0.560, 0.300, 0.020), 0.30),
        "rubber": plain("rubber", (0.470, 0.190, 0.170), 0.90),
        "dial": plain("dial", (0.620, 0.600, 0.530), 0.55),
        "tin": surfaces.valve_metal("mouse tin", (0.36, 0.35, 0.33), 1.0, 0.36),
        "tag": plain("tag", (0.480, 0.360, 0.200), 0.88),
        "thread": plain("thread", (0.560, 0.530, 0.450), 0.92),
    }


def beside(at):
    """Round the block, how one comes to be: the blank it is carved out of, with its outline in
    pencil; what carves it, and what that leaves; the drawing, with what it was done with; the
    wheels that were left over; and the dial that says how damp it is in there."""
    mats, rng = _bench(), np.random.default_rng(26)
    x, y, z = at

    def set_at(px, py, degrees, make):
        with Facing((x + px, y + py, z), math.radians(degrees)):
            make(mats, rng, lambda a, b, c=0.0: Vector((x + px + a, y + py + b, z + c)))

    set_at(-0.292, 0.068, 13, _blank)
    set_at(-0.386, -0.062, -5, _knife)
    set_at(0.292, 0.030, -8, _drawing)
    set_at(-0.315, 0.275, 20, _left_over)
    set_at(0.330, 0.285, 0, _damp)


def _blank(mats, rng, here):
    long, wide, tall = 0.128, 0.088, 0.047
    box("blank", (long, wide, tall), here(0, 0), mats["blank"], 0.0010)
    # From above: where its middle goes, how far the round of it gets, and its button.
    flat = lambda px, py: here(px, py, tall + 0.00008)  # noqa: E731
    edge = [flat(px, py) for px, py in rounded(LONG, WIDE, 0.017, 5)]
    _stroke([*edge, edge[0]], mats["graphite"], 0.00020)
    for one, other in (((-0.0625, 0.0006), (0.0625, -0.0004)), ((0.0004, -0.0420), (-0.0003, 0.0425))):  # fmt: skip
        _stroke([flat(*one), flat(*other)], mats["graphite"], 0.00014)
    ring = [flat(0.030 + 0.0102 * math.cos(a), 0.0085 + 0.0102 * math.sin(a)) for a in np.linspace(0, 6.4, 15)]  # fmt: skip
    _stroke(ring, mats["graphite"], 0.00018)
    # From its side: how it is to be rounded, and which way up it goes.
    side = lambda px, pz: here(px, -wide / 2 - 0.00008, pz)  # noqa: E731
    arch = [side(LONG / 2 * math.cos(a), 0.003 + TALL * math.sin(a) ** 0.55) for a in np.linspace(0.02, math.pi - 0.02, 13)]  # fmt: skip
    _stroke(arch, mats["graphite"], 0.00020)
    written("ARRIBA", 0.0062, mats["graphite"], lambda px, pz: side(px, pz), (-0.0600, 0.0385), rng, 0.00018)  # fmt: skip
    # Its number, on a tag that hangs from a turn of thread.
    turn = [here(0.052, s * (wide / 2 + 0.0006), h) for s, h in ((-1, 0.004), (-1, tall - 0.002), (-0.98, tall + 0.0006), (0.98, tall + 0.0006), (1, tall - 0.002), (1, 0.004))]  # fmt: skip
    tube("thread", turn, 0.00042, mats["thread"], 3)
    tube("thread", [here(0.052, -wide / 2 - 0.0006, 0.020), here(0.058, -wide / 2 - 0.008, 0.010), here(0.066, -wide / 2 - 0.016, 0.0018)], 0.00042, mats["thread"], 5)  # fmt: skip
    outline_plate("tag", [(0, 0.008), (0.006, 0.013), (0.040, 0.013), (0.040, -0.013), (0.006, -0.013), (0, -0.008)], [(0.006, 0.0, 0.0018)], 0.0007, mats["tag"], here(0.062, -wide / 2 - 0.017, 0.0004), (0, 0, -0.35), 0.0002)  # fmt: skip
    c, s = math.cos(-0.35), math.sin(-0.35)
    on_tag = lambda px, py: here(
        0.062 + px * c - py * s, -wide / 2 - 0.017 + px * s + py * c, 0.0013
    )  # noqa: E731
    written("SLX-26/3", 0.0040, mats["graphite"], on_tag, (0.0098, -0.0018), rng, 0.00016)


def _knife(mats, rng, here):
    """What it is carved with, put down among what came off."""
    grip = [(0, 0), (0.0088, 0.0008), (0.0124, 0.009), (0.0104, 0.034), (0.0130, 0.068), (0.0116, 0.094), (0.0086, 0.103), (0, 0.103)]  # fmt: skip
    lathe("knife grip", grip, mats["handle"], here(0, 0, 0.0128), turned((1, 0, 0.012)), 40)
    lathe("ferrule", [(0.0070, 0), (0.0090, 0.0006), (0.0090, 0.0126), (0.0070, 0.0132)], mats["brass"], here(0.1015, 0, 0.0138), turned((1, 0, 0)), 40)  # fmt: skip
    blade = [(0.112, -0.0052), (0.150, -0.0062), (0.176, -0.0040), (0.190, 0.0034), (0.184, 0.0060), (0.112, 0.0056)]  # fmt: skip
    outline_plate("blade", blade, [], 0.0019, mats["blade"], here(0, 0, 0.0128), (0, 0, 0), 0.0006)
    # Curls: each one a ribbon as wide as the cut was, wound tighter at its end.
    for k in range(16):
        # Before it and behind it, and none under it.
        px, turn = rng.uniform(0.015, 0.215), rng.uniform(0, 6.28)
        py = rng.uniform(-0.052, -0.026) if k % 3 == 0 else rng.uniform(0.026, 0.066)
        wide, r, laps = rng.uniform(0.004, 0.009), rng.uniform(0.0035, 0.0075), rng.uniform(0.9, 2.1)  # fmt: skip
        many, rows = 34, []
        for i in range(many + 1):
            a, share = 2 * math.pi * laps * i / many, i / many
            far = r * (1 - 0.45 * share)
            # Narrower where the blade came in and where it went out.
            half = wide / 2 * min(1.0, 0.25 + 6 * share, 0.25 + 6 * (1 - share))
            along, high = far * math.sin(a), r - far * math.cos(a)
            slip = 0.0040 * share * laps
            rows.append([(along, slip - half, high), (along, slip + half, high)])
        verts = [p for row in rows for p in row]
        faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(many)]
        made = add("shaving", smooth(_mesh("shaving", verts, faces), 80), mats["shaving"], here(px, py, 0.0003), (0, 0, turn))  # fmt: skip
        thick = made.modifiers.new("Thick", "SOLIDIFY")
        thick.thickness = 0.00022
    # And the crumbs, one shape of them all.
    verts, faces = [], []
    for _k in range(90):
        px = float(np.clip(rng.normal(0.120, 0.055), 0.0, 0.225))
        py = float(np.clip(rng.normal(0.018, 0.026), -0.060, 0.080))
        a, s, t, n = rng.uniform(0, 3.14), rng.uniform(0.0004, 0.0015), rng.uniform(0.0002, 0.0005), len(verts)  # fmt: skip
        c, d = math.cos(a) * s, math.sin(a) * s
        corners = ((-c, -d), (d * 0.4, -c * 0.4), (c, d), (-d * 0.4, c * 0.4))
        verts += [(px + p, py + q, h) for h in (0.0, t) for p, q in corners]
        faces += [(n + 4, n + 5, n + 6, n + 7), *((n + i, n + (i + 1) % 4, n + 4 + (i + 1) % 4, n + 4 + i) for i in range(4))]  # fmt: skip
    add("crumbs", _mesh("crumbs", verts, faces), mats["shaving"], here(0, 0, 0.0002))


def _drawing(mats, rng, here):
    """On squared paper, by hand and to its size: from above, from its side and from below."""
    wide, deep = 0.186, 0.134
    lift = lambda px, py: 0.0004 + 0.016 * max(0.0, (px / wide + py / deep) - 0.72) ** 1.7  # noqa: E731
    many, rows = (36, 26), []
    for j in range(many[1] + 1):
        for i in range(many[0] + 1):
            px, py = wide * (i / many[0] - 0.5), deep * (j / many[1] - 0.5)
            rows.append((px, py, lift(px, py)))
    across = many[0] + 1
    faces = [(k + across * j, k + 1 + across * j, k + 1 + across * (j + 1), k + across * (j + 1)) for j in range(many[1]) for k in range(many[0])]  # fmt: skip
    add("sheet", smooth(_mesh("sheet", rows, faces), 60), mats["paper"], here(0, 0))
    on = lambda px, py: here(px, py, lift(px, py) + 0.00010)  # noqa: E731
    # Its squares, a line every half a centimetre.
    for k in range(1, 37):
        px = wide * (k / 37.2 - 0.5)
        _stroke([on(px, deep * (j / 6 - 0.5) * 0.985) for j in range(7)], mats["squares"], 0.00007)
    for k in range(1, 27):
        py = deep * (k / 26.8 - 0.5)
        _stroke([on(wide * (j / 8 - 0.5) * 0.99, py) for j in range(9)], mats["squares"], 0.00007)
    ink, thin, thick = mats["graphite"], 0.00015, 0.00024
    shaky = lambda points: [on(px + rng.normal(0, 0.00016), py + rng.normal(0, 0.00016)) for px, py in points]  # fmt: skip  # noqa: E731
    k = 0.62
    above = [(px * k - 0.046, py * k + 0.026) for px, py in rounded(LONG, WIDE, 0.017, 4)]
    _stroke(shaky([*above, above[0]]), ink, thick)
    _stroke(shaky([(0.030 * k - 0.046 + 0.0062 * math.cos(a), 0.0085 * k + 0.026 + 0.0062 * math.sin(a)) for a in np.linspace(0, 6.5, 13)]), ink, thin)  # fmt: skip
    arch = [(LONG / 2 * k * math.cos(a) + 0.042, 0.010 + TALL * k * math.sin(a) ** 0.55) for a in np.linspace(0.02, math.pi - 0.02, 11)]  # fmt: skip
    _stroke(shaky(arch), ink, thick)
    _stroke(shaky([arch[0], arch[-1]]), ink, thick)
    below = [(px * k - 0.046, py * k - 0.034) for px, py in rounded(LONG, WIDE, 0.008, 3)]
    _stroke(shaky([*below, below[0]]), ink, thick)
    # Its two wheels, one square to the other, and how it finds out where it is.
    for (px, py), (a, b) in (((-0.012, 0.0), (0.0150, 0.0019)), ((0.026, -0.012), (0.0019, 0.0150))):  # fmt: skip
        ring = [(px + a * s, py + b * t) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
        _stroke(shaky([(q * k - 0.046, r * k - 0.034) for q, r in ring]), ink, thin)
    for start, end in (((-0.080, 0.0545), (-0.012, 0.0545)), ((0.010, 0.0030), (0.074, 0.0030)), ((-0.0055, 0.004), (-0.0055, 0.048))):  # fmt: skip
        _stroke(shaky([start, end]), ink, thin)
        for (px, py), way in ((start, 1), (end, -1)):
            flat = abs(start[1] - end[1]) < 1e-6
            for off in (-1, 1):
                tip = (px + way * 0.0026, py + off * 0.0011) if flat else (px + off * 0.0011, py + way * 0.0026)  # fmt: skip
                _stroke(shaky([(px, py), tip]), ink, thin)
    for words, size, start in (("102", 0.0056, (-0.053, 0.0560)), ("102", 0.0056, (0.035, -0.0050)), ("71", 0.0056, (-0.0040, 0.0230)),
                               ("RATON DE MADERA", 0.0052, (0.003, -0.0190)), ("DOS RUEDAS", 0.0048, (0.003, -0.0290)), ("UN BOTON", 0.0048, (0.003, -0.0385))):  # fmt: skip
        written(words, size, ink, on, start, rng, 0.00018)
    # The pencil across it: six sides, its point cut with the same knife.
    body = [(0.0036, 0.0), (0.0036, 0.0880), (0.0011, 0.1010), (0, 0.1010)]
    lies = turned((-0.985, 0.10, 0.0))
    foot = here(0.086, -0.0595, 0.0036)
    lathe("pencil", body[:2] + [(0, 0.0880)], mats["yellow"], foot, lies, 6)
    lathe("pencil wood", [(0.0036, 0.0880), (0.0010, 0.1000), (0, 0.1000)], mats["shaving"], foot, lies, 20)  # fmt: skip
    lathe("pencil lead", [(0.0010, 0.0998), (0.0002, 0.1036), (0, 0.1036)], mats["graphite"], foot, lies, 12)  # fmt: skip
    # What rubs it out, worn round, and what that leaves.
    box("rubber", (0.031, 0.017, 0.0105), here(-0.066, -0.0780, 0.0002), mats["rubber"], 0.0034, (0, 0, 0.5))  # fmt: skip
    # A rule along its foot: a line every millimetre, longer every five.
    low = -deep / 2 - 0.0290
    box("rule", (0.158, 0.0200, 0.0009), here(0.012, low, 0.0002), mats["rule"], 0.0003)
    for n in range(151):
        long = 0.0075 if n % 10 == 0 else 0.0055 if n % 5 == 0 else 0.0036
        box("rule line", (0.00022, long, 0.00004), here(-0.063 + n * 0.001, low + 0.0098 - long / 2, 0.00112), mats["graphite"], 0.0)  # fmt: skip
        if n % 10 == 0 and n:
            text("rule figure", str(n // 10), 0.0046, mats["graphite"], here(-0.063 + n * 0.001, low - 0.0020, 0.00116), (0, 0, 0), 0.0001)  # fmt: skip


def _left_over(mats, rng, here):
    """The lid of a tin, with what was left: two wheels, a hub and some screws."""
    lid = [(0.0400, 0.0085), (0.0408, 0.0080), (0.0410, 0.0010), (0.0400, 0.0), (0, 0.0), (0, 0.0010), (0.0392, 0.0010), (0.0396, 0.0085)]  # fmt: skip
    lathe("lid", lid[::-1], mats["tin"], here(0, 0, 0.0002), steps=80)
    r = 0.0150
    rim = [(0.0040, -0.0019), (r - 0.0022, -0.0019), (r - 0.0002, -0.0005), (r, 0.0), (r - 0.0002, 0.0005), (r - 0.0022, 0.0019), (0.0040, 0.0019)]  # fmt: skip
    for (px, py, pz), way in (((-0.013, 0.006, 0.0032), (0, 0, 1)), ((0.011, -0.006, 0.0060), (0.14, -0.10, 1))):  # fmt: skip
        lathe("wheel", [*rim, rim[0]], mats["steel"], here(px, py, pz), turned(way), 96)
    lathe("hub", [(0.0016, 0), (0.0046, 0), (0.0050, 0.0004), (0.0050, 0.0068), (0.0016, 0.0072)], mats["brass"], here(0.018, 0.020, 0.0012), steps=40)  # fmt: skip
    for n, (px, py) in enumerate(((-0.022, -0.018), (-0.012, -0.025), (0.001, 0.027), (-0.027, 0.020), (0.025, -0.022))):  # fmt: skip
        way = (math.cos(n * 2.1), math.sin(n * 2.1), 0.25)
        screw(mats["steel"], here(px, py, 0.0032), 0.0022, way, spin=n * 1.3)


def _damp(mats, rng, here):
    """How damp the air is in there: every case with something of wood has one."""
    case = [(0, 0.0), (0.0330, 0.0), (0.0345, 0.0014), (0.0345, 0.0150), (0.0330, 0.0168), (0.0300, 0.0168), (0.0296, 0.0130), (0, 0.0130)]  # fmt: skip
    lathe("dial case", case, mats["brass"], here(0, 0, 0.0002), steps=88)
    lathe("dial", [(0.0294, 0.0), (0, 0.0)], mats["dial"], here(0, 0, 0.0134), steps=64)
    for n in range(0, 101, 5):
        a = math.radians(225 - 2.7 * n)
        long = 0.0042 if n % 10 == 0 else 0.0024
        middle = 0.0272 - long / 2
        box("dial line", (long, 0.0003, 0.00005), here(middle * math.cos(a), middle * math.sin(a), 0.01345), mats["graphite"], 0.0, (0, 0, a))  # fmt: skip
        if n % 20 == 0:
            text("dial figure", str(n), 0.0040, mats["graphite"], here(0.0196 * math.cos(a), 0.0196 * math.sin(a), 0.01348), (0, 0, 0), 0.00008)  # fmt: skip
    text("dial figure", "HUMEDAD %", 0.0030, mats["graphite"], here(0, -0.0085, 0.01348), (0, 0, 0), 0.00005)  # fmt: skip
    text("dial figure", "HUMIDITY", 0.0024, mats["graphite"], here(0, -0.0125, 0.01348), (0, 0, 0), 0.00004)  # fmt: skip
    a = math.radians(225 - 2.7 * 47)
    outline_plate("dial hand", [(-0.0060, -0.0008), (0.0215, -0.0002), (0.0215, 0.0002), (-0.0060, 0.0008)], [], 0.0003, mats["graphite"], here(0, 0, 0.0142), (0, 0, a), 0.0001)  # fmt: skip
    lathe("dial pin", [(0.0016, 0), (0.0015, 0.0010), (0, 0.0013)], mats["brass"], here(0, 0, 0.0140), steps=24)  # fmt: skip


def _body(name, mat, at, rot=(0, 0, 0)):
    """The block: rounded over its back as a knife and sandpaper leave it, never
    the same on both sides."""
    mesh = bpy.data.meshes.new(name)
    shape = bmesh.new()
    across, along = 30, 40
    rows = []

    def surface(u, v):
        """`u` along it and `v` over it, from one lower edge to the other."""
        a = math.pi * v
        # A squarish arch: between a circle and a box.
        power = 0.50
        c, s = math.cos(a), math.sin(a)
        side = math.copysign(abs(c) ** power, c)
        high = abs(s) ** (power * 0.92)
        back = u * 2 - 1
        end = (1 - abs(back) ** 7.0) ** (1 / 3.4)
        wide = WIDE / 2 * (0.900 + 0.100 * end) * (1 - 0.055 * max(back, 0) ** 2)
        tall = (
            TALL
            * (0.70 + 0.30 * end)
            * (1 - 0.15 * max(back, 0) ** 1.7 - 0.05 * max(-back, 0) ** 2)
        )
        carved = 0.00042 * math.sin(back * 5 + a * 3) + 0.00026 * math.sin(back * 11 - a * 5 + 1)
        # Its foot was planed flat.
        carved *= min(high * 1.6, 1.0)
        return Vector(
            (back * LONG / 2 * (0.985 + 0.015 * high), side * wide + carved, high * tall + carved)
        )

    for i in range(along + 1):
        share = i / along
        u = 0.5 - 0.5 * math.cos(math.pi * share)
        rows.append([shape.verts.new(surface(u, j / across)) for j in range(across + 1)])
    for i in range(along):
        for j in range(across):
            shape.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
    shape.faces.new(tuple(rows[0]))
    shape.faces.new(tuple(reversed(rows[-1])))
    edge = [row[0] for row in rows] + [row[-1] for row in reversed(rows)]
    shape.faces.new(tuple(edge))
    bmesh.ops.recalc_face_normals(shape, faces=shape.faces)
    shape.to_mesh(mesh)
    shape.free()
    return add(name, smooth(mesh, 42), mat, at, rot, 0.0016)


def _dig(body, size, at, corner=0.004):
    """A hole cut in a block, in its own metres, with round corners."""
    tool = outline_plate("dug", rounded(size[0], size[1], corner), [], size[2], body.data.materials[0],
                         (0, 0, 0), bevel=0.0002)  # fmt: skip
    tool.parent = body
    tool.location = at
    tool.hide_render = tool.hide_viewport = True
    made = body.modifiers.new("Dig", "BOOLEAN")
    made.object, made.operation, made.solver = tool, "DIFFERENCE", "EXACT"


def _standing(mats, here):
    lift = 0.0052
    _body("mouse", mats["wood"], here(0, 0, lift))
    # Its button, a little off the middle, as whoever made it found easier.
    top = Vector((0.0300, 0.0085, lift + TALL * 0.905))
    lean = (0.03, 0.150, 0)
    ring = [
        (0.0066, -0.0030),
        (0.0102, -0.0030),
        (0.0102, 0.0010),
        (0.0094, 0.0020),
        (0.0070, 0.0020),
        (0.0066, 0.0012),
    ]
    lathe("button ring", [*ring, ring[0]], mats["plate"], here(*top), lean, 72)
    cap = [
        (0.0062, -0.0030),
        (0.0062, 0.0046),
        (0.0056, 0.0056),
        (0.0040, 0.0060),
        (0.0020, 0.0056),
        (0.0, 0.0054),
    ]
    lathe("button", cap, mats["red"], here(*top), lean, 72)
    # What can be seen of the wheels from here, and the cable.
    _wheels(mats, here, lift, 1)
    lathe("grommet", [(0.0030, 0.0), (0.0056, 0.0), (0.0060, 0.0006), (0.0060, 0.0024), (0.0050, 0.0036), (0.0030, 0.0040)],
          mats["black"], here(-LONG / 2 * 0.985 - 0.0002, 0.004, lift + 0.0150), turned((-1, 0, 0)), 48)  # fmt: skip
    points = [here(-0.0400, 0.0040, lift + 0.0150), here(-0.0560, 0.0040, lift + 0.0150),
              here(-0.0700, 0.0080, lift + 0.0085), here(-0.0790, 0.0220, 0.0034)]  # fmt: skip
    # Wound up behind it, one turn over another, as one puts a cable away.
    for k in range(27):
        a, r = math.radians(200 - k * 30), 0.0330 - 0.0006 * k
        over = 0.0027 + 0.0050 * min(max(k - 9, 0) / 4, 1) + 0.0048 * min(max(k - 20, 0) / 4, 1)
        points.append(here(-0.0420 + r * math.cos(a), 0.0740 + 0.86 * r * math.sin(a), over))
    tube("cable", points, 0.0026, mats["cloth"], 12)


def _wheels(mats, here, lift, up):
    """Two discs of steel with a sharp rim, square to one another: one rolls
    when it goes one way, and the other when it goes across. `up`, 1 with
    them down and -1 on its back."""
    r = 0.0150
    for (px, py), way in (((-0.012, 0.0), "Y"), ((0.026, -0.012), "X")):
        middle = here(px, py, lift + up * (r - 0.0050))
        rim = [(0.0040, -0.0019), (r - 0.0022, -0.0019), (r - 0.0002, -0.0005), (r, 0.0), (r - 0.0002, 0.0005),
               (r - 0.0022, 0.0019), (0.0040, 0.0019)]  # fmt: skip
        axis = {"X": (1, 0, 0), "Y": (0, 1, 0)}[way]
        lathe("wheel", [*rim, rim[0]], mats["steel"], middle, turned(axis), 128)
        hub = [
            (0.0, -0.0036),
            (0.0046, -0.0036),
            (0.0050, -0.0032),
            (0.0050, 0.0032),
            (0.0046, 0.0036),
            (0, 0.0036),
        ]
        lathe("hub", hub, mats["brass"], middle, turned(axis), 48)
        rod("axle", 0.0016, 0.0300, middle, mats["dark steel"], way, 0.0003)


def _on_its_back(mats, here):
    """The other one: its lid is off, and one sees how it works."""
    lift = TALL * 0.985
    body = _body("other mouse", mats["other wood"], here(0, 0, lift), (math.pi, 0, 0))
    _dig(body, (0.080, 0.050, 0.0290), (0.002, 0.0, -0.0010), 0.0060)
    floor = lift - 0.0280
    box("dug floor", (0.0790, 0.0490, 0.0006), here(0.002, 0, floor), mats["inside"], 0.0)
    _wheels(mats, here, lift, -1)
    r = 0.0150
    # What each wheel turns: a can with its three wires, on a bracket.
    for (px, py), (ox, oy), way in (((-0.012, 0.0), (0, 1), "Y"), ((0.026, -0.012), (-1, 0), "X")):
        cx, cy = px + ox * 0.0158, py + oy * 0.0158
        z = lift - (r - 0.0050)
        can = [
            (0.0, -0.0050),
            (0.0072, -0.0050),
            (0.0078, -0.0044),
            (0.0078, 0.0044),
            (0.0072, 0.0050),
            (0, 0.0050),
        ]
        axis = Vector({"X": (1, 0, 0), "Y": (0, 1, 0)}[way])
        lathe("can", can, mats["plate"], here(cx, cy, z), turned(axis), 64)
        size = (0.0014, 0.0220, 0.0200) if way == "X" else (0.0220, 0.0014, 0.0200)
        off = Vector((ox, oy, 0)) * -0.0062
        box("bracket", size, here(cx + off.x, cy + off.y, floor + 0.0004), mats["brass"], 0.0004)
        for side in (-1, 1):
            foot = Vector((0, side * 0.0082, 0)) if way == "X" else Vector((side * 0.0082, 0, 0))
            screw(mats["steel"], here(cx + off.x + foot.x, cy + off.y + foot.y, floor + 0.0150), 0.0017,
                  (ox, oy, 0), spin=side)  # fmt: skip
        for k, colour in enumerate(("red wire", "white wire", "green wire")):
            a = math.radians(50 + 40 * k)
            out = Vector((ox, oy, 0)) * 0.0050
            side = Vector((0, 1, 0)) if way == "X" else Vector((1, 0, 0))
            start = (
                here(cx + out.x, cy + out.y, z)
                + side * 0.0050 * math.cos(a)
                + Vector((0, 0, 0.0050 * math.sin(a)))
            )
            lathe("tag", [(0, 0), (0.0011, 0.0002), (0.0008, 0.0012), (0, 0.0016)], mats["solder"], start,
                  turned((ox, oy, 0)), 16)  # fmt: skip
            points = [start + Vector((ox, oy, 0)) * 0.0010, start + Vector((ox, oy, 0.6)) * 0.0045,
                      here(cx - 0.0060, cy * 0.4 + 0.0145 + k * 0.0013, floor + 0.0060 + k * 0.0012),
                      here(-0.0300, 0.0100 + k * 0.0016, floor + 0.0050 + k * 0.0016),
                      here(-0.0400, 0.0030 + k * 0.0014, floor + 0.0090)]  # fmt: skip
            tube("wire", points, 0.00072, mats[colour], 16)
    # Four screws' holes, where its lid went, and a number burnt in the wood.
    for px in (-0.0430, 0.0440):
        for py in (-0.0230, 0.0230):
            lathe("hole", [(0.0, 0.0), (0.0013, 0.0), (0.0019, 0.0002)], mats["inside"],
                  here(px * 1.005, py * 1.06, lift + 0.00012), steps=24)  # fmt: skip
    points = [here(-0.0380, 0.0040, floor + 0.0090), here(-0.0600, 0.0040, lift - 0.0170),
              here(-0.0770, 0.0100, 0.0120), here(-0.0840, 0.0290, 0.0030), here(-0.0680, 0.0500, 0.0027),
              here(-0.0300, 0.0560, 0.0027), here(0.0140, 0.0520, 0.0055)]  # fmt: skip
    tube("other cable", points, 0.0026, mats["cloth"], 24)
    # A plug with three pins at its end.
    way = Vector((0.075, -0.004, 0.0004)).normalized()
    end = here(0.0140, 0.0520, 0.0055)
    shell = [(0.0030, -0.004), (0.0036, -0.004), (0.0060, 0.0020), (0.0060, 0.0140), (0.0068, 0.0144),
             (0.0068, 0.0170), (0.0060, 0.0174), (0.0060, 0.0260), (0.0054, 0.0264), (0.0, 0.0264)]  # fmt: skip
    lathe("plug", shell, mats["black"], end + Vector((0, 0, 0.0014)), turned(way), 64)
    for k in range(3):
        a = 2 * math.pi * k / 3
        off = turned(way).to_matrix() @ Vector((0.0032 * math.cos(a), 0.0032 * math.sin(a), 0.0290))
        pin = rod(
            "pin",
            0.0007,
            0.0070,
            end + Vector((0, 0, 0.0014)) + off,
            mats["brass"],
            "Z",
            0.0002,
            16,
        )
        pin.rotation_euler = turned(way)
    # Its lid, beside it, with the two slots the wheels came out by.
    lid = here(0.0850, -0.0560, 0.0)
    slots = rounded(0.0880, 0.0600, 0.0070)
    outline_plate("lid", slots, [(-0.0400, -0.0235, 0.0014), (0.0400, -0.0235, 0.0014), (-0.0400, 0.0235, 0.0014),
                                 (0.0400, 0.0235, 0.0014), (-0.012, 0.0, 0.0085), (0.026, -0.012, 0.0085)],
                  0.0016, mats["plate"], lid, (0, 0, 0.35), 0.0004)  # fmt: skip
    for k, (px, py) in enumerate(
        ((-0.060, 0.022), (-0.070, 0.006), (-0.056, 0.008), (-0.074, 0.020))
    ):
        way = (0.92 * (-1) ** k, 0.35 * (k - 1), 0.30)
        screw(mats["steel"], lid + Vector((px, py, 0.0016)), 0.0024, way, spin=k * 1.4)
