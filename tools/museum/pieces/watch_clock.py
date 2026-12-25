"""A watchman's clock: at each room a key hangs from a chain, and turning it in the
clock stamps the hour on a paper inside, so that nobody can say he made a round he
didn't. Made up, in its leather case, and it says three o'clock: time to go.

How they worked: https://en.wikipedia.org/wiki/Watchclock
"""

import math

import surfaces
from mathutils import Matrix, Vector
from shapes import box, lathe, material, rod, text, thin_glass

from pieces.parts import outline_plate, rounded, screw, swept, turned

# Half as wide as it is, and how thick. And how much its back is propped up.
WIDE, THICK, LEAN = 0.0500, 0.0400, math.radians(13)
HOUR, MINUTE = 3, 0


def materials():
    return {
        "steel": surfaces.valve_metal("clock steel", (0.60, 0.59, 0.56), 1.0, 0.24),
        "brass": surfaces.brass("clock brass", 0.10),
        "leather": _hide("clock hide", (0.105, 0.040, 0.014)),
        "edge": material("clock hide edge", (0.028, 0.012, 0.006), 0.60),
        "thread": material("clock thread", (0.420, 0.330, 0.190), 0.80),
        "dial": surfaces.old_paper("clock dial", (0.500, 0.455, 0.345)),
        "ink": material("clock ink", (0.016, 0.014, 0.013), 0.55),
        "red": material("clock red ink", (0.260, 0.026, 0.016), 0.55),
        "hand": material("clock hand", (0.012, 0.016, 0.034), 0.22, 0.6),
        "dark": material("clock dark", (0.010, 0.009, 0.008), 0.70),
        "pane": thin_glass("clock glass"),
    }


def _hide(name, tone):
    """Harness leather: darker where it bends and where it is held."""
    g = surfaces.Graph(name)
    grain = g.node("TexVoronoi", feature="DISTANCE_TO_EDGE")
    g.put(grain.inputs["Vector"], g.at)
    grain.inputs["Scale"].default_value = 1 / 0.0011
    pores = g.between(grain.outputs["Distance"], 0.0, 0.14)
    cloud = g.noise(0.020, 5.0, 0.6)
    colour = g.blend(cloud, tuple(c * 0.55 for c in tone), tuple(c * 1.45 for c in tone))
    colour = g.blend(g.times(g.edges(0.0030), 0.50), colour, tuple(c * 2.1 for c in tone))
    colour = g.blend(g.times(g.corners(0.006), 0.60), colour, tuple(c * 0.25 for c in tone))
    handled = g.scan("Fingerprints002", "Opacity", offset=(0.1, 0.4, 0.2))
    marks = g.scan("Scratches003", "Opacity")
    colour = g.blend(g.times(marks, 0.22), colour, tuple(c * 2.6 for c in tone))
    rough = g.plus(0.34, g.times(handled, 0.18))
    normal = g.bump(pores, 0.00007, g.bump(marks, 0.00002))
    return g.done(g.dusted(g.principled(base_color=colour, roughness=rough, normal=normal), 0.10))


def build(at):
    """Lying on `at`, its foot towards -Y, propped up on its own strap."""
    mats = materials()
    lean = Matrix.Rotation(LEAN, 3, "X")
    rot = lean.to_euler()
    foot = Vector(at) + Vector((0, -WIDE * math.cos(LEAN), 0))

    def on(px, py, up=0.0):
        """From the middle of its back: across, towards its twelve, and out."""
        return foot + lean @ Vector((px, py + WIDE, up))

    _case(mats, on, rot, lean)
    _dial(mats, on, rot, lean)
    _strap(mats, Vector(at), on)


def _case(mats, on, rot, lean):
    back = [(0, 0), (WIDE - 0.0030, 0), (WIDE - 0.0006, 0.0010), (WIDE, 0.0034)]
    lathe("clock case", [*back, (WIDE, 0.0060)], mats["steel"], on(0, 0), rot, 96)
    # The leather goes round it, sewn along both edges.
    r = WIDE + 0.0021
    band = [(WIDE - 0.001, 0.0050), (r - 0.0006, 0.0050), (r, 0.0058), (r, THICK - 0.0078), (r - 0.0006, THICK - 0.0070),
            (WIDE - 0.001, THICK - 0.0070)]  # fmt: skip
    lathe("clock leather", band, mats["leather"], on(0, 0), rot, 128)
    for up in (0.0084, THICK - 0.0104):
        for k in range(84):
            a = 2 * math.pi * (k + 0.5) / 84
            stitch = on((r + 0.0001) * math.cos(a), (r + 0.0001) * math.sin(a), up)
            turn = lean @ Matrix.Rotation(a + math.pi / 2, 3, "Z")
            box("stitch", (0.0023, 0.0006, 0.0005), stitch, mats["thread"], 0.0, turn.to_euler())
    rim = [(WIDE - 0.0004, THICK - 0.0080), (WIDE + 0.0010, THICK - 0.0060), (WIDE + 0.0012, THICK - 0.0015),
           (WIDE - 0.0002, THICK + 0.0012), (WIDE - 0.0030, THICK + 0.0018), (WIDE - 0.0052, THICK + 0.0004),
           (WIDE - 0.0058, THICK - 0.0030), (WIDE - 0.0060, THICK - 0.0048)]  # fmt: skip
    lathe("clock rim", rim, mats["steel"], on(0, 0), rot, 128)
    glass = WIDE - 0.0055
    pane = [(glass * math.cos(a), THICK - 0.0008 + 0.0022 * math.sin(a)) for a in
            (math.pi / 2 * k / 6 for k in range(6))]  # fmt: skip
    lathe("clock glass", [*pane, (0, THICK + 0.0014)], mats["pane"], on(0, 0), rot, 96)
    # Where each room's key goes in: at its foot, through the leather.
    plate = (lean @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
    lock = on(0, -r - 0.0002, THICK * 0.44)
    outline_plate("key plate", rounded(0.0210, 0.0170, 0.0050, 6), [(0, 0.0018, 0.0026)], 0.0012, mats["brass"],
                  lock, plate, 0.0003)  # fmt: skip
    behind = lock + lean @ Vector((0, 0.0004, 0))
    rod(
        "key way",
        0.0030,
        0.0006,
        behind + lean @ Vector((0, 0, 0.0018)),
        mats["dark"],
        "Y",
        0.0001,
        24,
    ).rotation_euler = plate
    slot = lock + lean @ Vector((0, -0.0013, -0.0036))
    box(
        "key way",
        (0.0018, 0.0056, 0.0002),
        slot + lean @ Vector((0, 0, 0.0028)),
        mats["dark"],
        0.0,
        plate,
    )
    for side in (-1, 1):
        head = lock + lean @ Vector((side * 0.0080, -0.0012, 0))
        screw(mats["brass"], head, 0.0013, tuple(lean @ Vector((0, -1, 0))), 0.5 * side)


def _dial(mats, on, rot, lean):
    up = THICK - 0.0050
    face = WIDE - 0.0060
    lathe("clock dial", [(face, up), (0, up)], mats["dial"], on(0, 0), rot, 96)

    def flat(k, count):
        """Lying on the dial, its top away from the middle."""
        return (lean @ Matrix.Rotation(-2 * math.pi * k / count, 3, "Z")).to_euler()

    def round_(k, count, r):
        a = math.pi / 2 - 2 * math.pi * k / count
        return on(r * math.cos(a), r * math.sin(a), up + 0.00014)

    for k in range(60):
        long = k % 5 == 0
        size = (0.0011 if long else 0.0005, 0.0042 if long else 0.0024, 0.00006)
        box("clock tick", size, round_(k, 60, face - 0.0030), mats["ink"], 0.0, flat(k, 60))

    def word(words, size, px, py, mat="ink", bold=0.0):
        made = text("clock word", words, size, mats[mat], on(px, py, up + 0.00014), rot, bold)
        made.data.resolution_u, made.data.extrude = 4, 0.0

    for k in range(1, 13):
        a = math.pi / 2 - 2 * math.pi * k / 12
        r = face - 0.0108
        word(str(k), 0.0112, r * math.cos(a), r * math.sin(a), "ink", 0.00022)
    # A word that is the same in both languages, and its number.
    word("CONTROL", 0.0050, 0, -0.0125, "red", 0.00006)
    word("Nº 74589", 0.0036, 0, -0.0182)

    def hand(share, long, wide, tail, high):
        angle = lean @ Matrix.Rotation(-2 * math.pi * share, 3, "Z")
        outline = [(-wide * 0.55, -tail), (wide * 0.55, -tail), (wide * 0.62, 0), (wide, long * 0.62), (0, long),
                   (-wide, long * 0.62), (-wide * 0.62, 0)]  # fmt: skip
        outline_plate(
            "clock hand",
            outline,
            [],
            0.0005,
            mats["hand"],
            on(0, 0, up + high),
            angle.to_euler(),
            0.0001,
        )

    hand((HOUR + MINUTE / 60) / 12, 0.0225, 0.0024, 0.0060, 0.0010)
    hand(MINUTE / 60, 0.0345, 0.0017, 0.0075, 0.0019)
    lathe("clock pin", [(0.0026, 0), (0.0026, 0.0030), (0.0018, 0.0038), (0, 0.0038)], mats["brass"],
          on(0, 0, up), rot, 32)  # fmt: skip


def _strap(mats, at, on):
    """To carry it across the chest: both ends at its top, and the rest of it on
    the desk, on its edge, as a stiff strap stays."""
    lug = on(0, WIDE + 0.0085, THICK * 0.45)
    for side in (-1, 1):
        ear = on(side * 0.0125, WIDE + 0.0050, THICK * 0.45)
        rod("lug", 0.0028, 0.0050, ear, mats["steel"], "X", 0.0006, 24)
    rod("lug pin", 0.0015, 0.0300, lug, mats["steel"], "X", 0.0004, 20)
    path = [
        (-0.004, 0.0560, 0.0350), (-0.016, 0.0665, 0.0240), (-0.042, 0.0720, 0.0085), (-0.078, 0.0680, 0.0010),
        (-0.120, 0.0640, 0.0), (-0.160, 0.0560, 0.0), (-0.186, 0.0320, 0.0), (-0.186, 0.0060, 0.0),
        (-0.165, -0.0110, 0.0), (-0.132, -0.0120, 0.0), (-0.100, 0.0010, 0.0), (-0.080, 0.0230, 0.0),
        (-0.068, 0.0440, 0.0030), (-0.048, 0.0570, 0.0130), (-0.022, 0.0590, 0.0265), (-0.002, 0.0545, 0.0352),
    ]  # fmt: skip
    # What it leans on: the loop for the belt, on its back.
    box("belt loop", (0.0340, 0.0110, 0.0170), at + Vector((0, 0.0330, 0)), mats["leather"], 0.0030)
    line = [at + p for p in _smoothed([Vector(p) for p in path], 9)]
    half, tall = 0.0012, 0.0135
    outline = [(-half, 0.0004), (-half * 0.6, 0), (half * 0.6, 0), (half, 0.0004), (half, tall - 0.0004),
               (half * 0.6, tall), (-half * 0.6, tall), (-half, tall - 0.0004)]  # fmt: skip
    swept("clock strap", outline, line, mats["leather"])
    # Two rows of thread along its outer side, and the buckle that shortens it.
    far = 0.0
    for a, b in zip(line, line[1:]):
        far += (b - a).length
        if far < 0.0042:
            continue
        far = 0.0
        ahead = (b - a).normalized()
        out = Vector((ahead.y, -ahead.x, 0)).normalized()
        turn = Matrix((ahead, out, Vector((0, 0, 1)))).transposed().to_euler()
        for up in (0.0019, tall - 0.0022):
            for side in (-1, 1):
                box("stitch", (0.0022, 0.0004, 0.0004), (a + b) / 2 + out * side * half + Vector((0, 0, up)),
                    mats["thread"], 0.0, turn)  # fmt: skip
    k = len(line) * 4 // 11
    ahead = (line[k + 1] - line[k - 1]).normalized()
    _buckle(mats, line[k] + Vector((0, 0, tall / 2)), ahead)


def _buckle(mats, at, ahead):
    out = Vector((ahead.y, -ahead.x, 0)).normalized()
    turn = Matrix((ahead, Vector((0, 0, 1)), out)).transposed()
    rot = turn.to_euler()
    frame = rounded(0.0170, 0.0205, 0.0034, 5)
    hole = rounded(0.0120, 0.0155, 0.0018, 5)
    outline_plate("buckle", frame, [hole], 0.0018, mats["brass"], at + out * 0.0013, rot, 0.0006)
    tongue = rod("buckle", 0.0008, 0.0160, at + out * 0.0032, mats["brass"], "X", 0.0003, 16)
    tongue.rotation_euler = turned(ahead + out * 0.06)
    # A second thickness of leather goes under it, to where it is held.
    for reach in (-0.017, 0.021):
        keeper = at + ahead * reach + out * 0.0004
        box(
            "strap loop",
            (0.0052, 0.0146, 0.0024),
            keeper - out * 0.0002,
            mats["leather"],
            0.0007,
            rot,
        )


def _smoothed(points, steps):
    """The curve through them all, `steps` pieces between each two."""
    ends = [2 * points[0] - points[1], *points, 2 * points[-1] - points[-2]]
    found = []
    for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:]):
        for k in range(steps):
            t = k / steps
            found.append(
                0.5
                * (
                    2 * b
                    + (c - a) * t
                    + (2 * a - 5 * b + 4 * c - d) * t**2
                    + (3 * b - a - 3 * c + d) * t**3
                )
            )
    return [*found, points[-1]]
