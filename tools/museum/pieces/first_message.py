"""The first message of Linux: a computer of 1991, made up, with the message
writing itself on its amber screen, and a disk that says 0.01. On the screen
there is room for its watchman, who is still being chosen."""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, emission, lathe, material, smooth, text, tube

from pieces import floppies
from pieces.parts import key_cap, outline_plate, rounded, screw, turned
from pieces.screens import bulging, lettering, tube_face

SHOT = dict(
    cam=((0.170, -0.930, 1.350), (0.020, -0.010, 1.014), 38),
    focus=(-0.030, -0.060, 1.050),
    stop=14.0,
    torch=((-0.460, -0.860, 1.520), (0.000, 0.0, 0.980), 84, 30, 60),
    spill=0.12,
    moon=2.0,
    exposure=1.20,
    board=(0.017, 0.027, 0.046),
)

# The computer: its middle, back to front, and its size. And its screen's.
BACK, CASE = 0.092, (0.3800, 0.3400, 0.0760)
TUBE = (0.2720, 0.2300)
GLASS = (0.2140, 0.1600)

# What he wrote, as he wrote it: https://www.cs.cmu.edu/~awb/linux.history.html
HEAD = (
    "Newsgroups: comp.os.minix",
    "Subject: What would you like to see",
    "         most in minix?",
    "Date: 25 Aug 91 20:57:08 GMT",
)
BODY = (
    "Hello everybody out there using minix -",
    "",
    "I'm doing a (free) operating system",
    "(just a hobby",
)
CELL = (0.00500, 0.01150)
# The most dots a letter has.
DOTS_EACH = 24


def _case_paint():
    return surfaces.painted_metal("computer paint", (0.430, 0.400, 0.320), 0.16, 0.26, 0.0024)


def _plastic(name, tone):
    """Pressed and grained, a little yellower where the sun got to it."""
    g = surfaces.Graph(name)
    grain, cloud = g.noise(0.0009, 2.0, 0.5), g.noise(0.090, 3.0, 0.5)
    colour = g.blend(
        g.times(cloud, 0.5), tone, tuple(c * k for c, k in zip(tone, (0.98, 0.88, 0.66)))
    )
    colour = g.blend(g.times(g.corners(0.005), 0.5), colour, tuple(c * 0.4 for c in tone))
    handled = g.scan("Fingerprints002", "Opacity")
    shader = g.principled(
        base_color=colour,
        roughness=g.plus(0.40, g.times(handled, 0.12)),
        normal=g.bump(grain, 0.00003),
    )
    return g.done(g.dusted(shader, 0.24))


def materials():
    return {
        "paint": _case_paint(),
        "shell": _plastic("computer shell", (0.440, 0.405, 0.315)),
        "key": _plastic("computer key", (0.480, 0.445, 0.350)),
        "grey key": _plastic("computer grey key", (0.215, 0.205, 0.175)),
        "red": _plastic("computer switch", (0.330, 0.030, 0.018)),
        "dark": material("computer dark", (0.010, 0.010, 0.010), 0.7),
        "smoke": material("display window", (0.030, 0.008, 0.006), 0.12),
        "tube": material("amber phosphor", (0.024, 0.021, 0.016), 0.10),
        "head": emission("amber head", (1.0, 0.40, 0.055), 1.9),
        "typed": emission("typed letters", (1.0, 0.42, 0.060), 3.6),
        "cursor": emission("typed cursor", (1.0, 0.42, 0.060), 3.6),
        "figures": emission("speed figures", (1.0, 0.075, 0.020), 3.2),
        "lit": surfaces.pilot_lens("computer pilot", True),
        "unlit": surfaces.pilot_lens("computer pilot off", False),
        "steel": surfaces.valve_metal("computer steel", (0.56, 0.56, 0.56), 1.0, 0.22),
        "ink": material("computer ink", (0.030, 0.028, 0.026), 0.55),
        "grey": material("computer print", (0.150, 0.145, 0.130), 0.55),
        "paper": surfaces.old_paper("computer note", (0.78, 0.74, 0.62)),
        "cable": surfaces.bakelite("computer cable", (0.200, 0.190, 0.160), 0.26, 0.5),
    }


def build(at):
    mats = materials()
    x, y, z = at

    def here(px, py, pz=0.0):
        return Vector((x - 0.034 + px, y + py, z + pz))

    _case(mats, here)
    _monitor(mats, here)
    _keyboard(mats, here)
    disks = floppies.materials()
    flat = Matrix.Rotation(0.0, 3, "X")
    rng = np.random.default_rng(1)
    place = floppies.Sheet(Vector((x + 0.252, y - 0.150, z + 0.0003)), flat, (0, 0), -13)
    floppies.three(disks, place, rng, "grey", ("0.01", "71 KB", "1991"))


def _case(mats, here):
    wide, deep, tall = CASE
    box(
        "computer", (wide, deep - 0.014, tall), here(0, BACK + 0.007, 0.0060), mats["paint"], 0.0030
    )
    front = BACK - deep / 2
    upright = (math.pi / 2, 0, 0)

    def on(px, up, out=0.0):
        return here(px, front - out, 0.0060 + up)

    # Two bays on the right, one over the other, and what they have.
    small, large = (0.1040, 0.0280), (0.1500, 0.0300)
    bay_x = 0.0980
    holes = [
        [(px + bay_x, py + 0.0190) for px, py in rounded(*small, 0.0012, 3)],
        [(px + bay_x, py - 0.0170) for px, py in rounded(*large, 0.0012, 3)],
    ]
    outline_plate("computer front", rounded(wide + 0.002, tall + 0.002, 0.0050, 6), holes, 0.0140, mats["shell"],
                  on(0, tall / 2, -0.0140), upright, 0.0014)  # fmt: skip
    bay = on(bay_x, tall / 2 + 0.0190)
    slot = [(px, py + 0.0030) for px, py in rounded(0.0930, 0.0040, 0.0010, 3)]
    outline_plate("bay", rounded(small[0] - 0.0010, small[1] - 0.0010, 0.0010, 3), [slot], 0.0100, mats["shell"],
                  bay + Vector((0, 0.0110, 0)), upright, 0.0005)  # fmt: skip
    box(
        "bay slot",
        (0.0940, 0.0050, 0.0002),
        bay + Vector((0, 0.0090, 0.0010)),
        mats["dark"],
        0.0,
        upright,
    )
    box(
        "eject",
        (0.0110, 0.0055, 0.0030),
        bay + Vector((0.0390, 0.0004, -0.0072)),
        mats["grey key"],
        0.0007,
        upright,
    )
    box(
        "bay light",
        (0.0050, 0.0022, 0.0010),
        bay + Vector((-0.0390, 0.0004, -0.0070)),
        mats["unlit"],
        0.0004,
        upright,
    )
    blank = on(bay_x, tall / 2 - 0.0170)
    outline_plate("blank", rounded(large[0] - 0.0010, large[1] - 0.0010, 0.0010, 3), [], 0.0110, mats["shell"],
                  blank + Vector((0, 0.0118, 0)), upright, 0.0006)  # fmt: skip
    for k in (-1, 1):
        box(
            "groove",
            (0.1440, 0.0008, 0.0002),
            blank + Vector((0, 0.0007, k * 0.0060)),
            mats["ink"],
            0.0,
            upright,
        )
    # On the left, the switch, how fast it goes, its lock and its lights.
    box(
        "switch well",
        (0.0260, 0.0360, 0.0010),
        on(-0.1640, 0.0380, 0.0003),
        mats["dark"],
        0.0004,
        upright,
    )
    lean = (math.pi / 2 - 0.16, 0, 0)
    box("switch", (0.0210, 0.0300, 0.0070), on(-0.1640, 0.0380, -0.0006), mats["red"], 0.0016, lean)
    text("switch word", "I", 0.0070, mats["paper"], on(-0.1640, 0.0465, 0.0079), lean, 0.0003)
    text("switch word", "O", 0.0060, mats["paper"], on(-0.1640, 0.0300, 0.0052), lean, 0.0003)
    window = on(-0.1130, 0.0480)
    outline_plate(
        "window",
        rounded(0.0320, 0.0190, 0.0014, 3),
        [],
        0.0008,
        mats["smoke"],
        window,
        upright,
        0.0002,
    )
    _figures(mats, window + Vector((0, -0.0009, 0)), upright, "33")
    text("word", "MHz", 0.0042, mats["grey"], on(-0.0890, 0.0420, 0.00005), upright)
    for k, (es, en, lit) in enumerate(
        (("TENSIÓN", "POWER", True), ("TURBO", "TURBO", True), ("DISCO", "DISK", False))
    ):
        px = -0.1255 + k * 0.0200
        dome = [(0.0020, 0), (0.0020, 0.0010), (0.0014, 0.0022), (0, 0.0026)]
        lathe("light", dome, mats["lit" if lit else "unlit"], on(px, 0.0280), upright, 24)
        text("word", es, 0.0026, mats["grey"], on(px, 0.0220, 0.00005), upright)
        if en != es:
            text("word", en, 0.0022, mats["grey"], on(px, 0.0185, 0.00005), upright)
    lock = [
        (0.0068, 0),
        (0.0068, 0.0014),
        (0.0058, 0.0022),
        (0.0040, 0.0022),
        (0.0040, 0.0016),
        (0, 0.0016),
    ]
    lathe("lock", lock, mats["steel"], on(-0.0560, 0.0500), upright, 40)
    box(
        "keyhole", (0.0012, 0.0050, 0.0002), on(-0.0560, 0.0500, 0.0017), mats["dark"], 0.0, upright
    )
    for px in (-0.0640, -0.0460):
        box(
            "button",
            (0.0120, 0.0070, 0.0024),
            on(px, 0.0290, 0.0),
            mats["grey key"],
            0.0008,
            upright,
        )
    text("word", "TURBO", 0.0026, mats["grey"], on(-0.0640, 0.0220, 0.00005), upright)
    text("word", "RESET", 0.0026, mats["grey"], on(-0.0460, 0.0220, 0.00005), upright)
    badge = on(-0.0180, 0.0590)
    outline_plate(
        "badge",
        rounded(0.0420, 0.0100, 0.0010, 3),
        [],
        0.0009,
        mats["steel"],
        badge,
        upright,
        0.0002,
    )
    text(
        "badge word",
        "SLX 386",
        0.0064,
        mats["ink"],
        badge + Vector((0, -0.00096, 0)),
        upright,
        0.0001,
    )
    for k in range(18):
        px = -0.1700 + k * 0.0090
        box("vent", (0.0034, 0.0070, 0.0002), on(px, 0.0090, 0.00005), mats["dark"], 0.0, upright)
    for s in (-1, 1):
        for py in (-0.120, 0.120):
            place = here(s * wide / 2, BACK + py, 0.0140)
            screw(mats["steel"], place, 0.0028, (s, 0, 0), py * 20, 0.0016)
            foot = [(0, 0), (0.0090, 0), (0.0100, 0.0010), (0.0100, 0.0062), (0, 0.0062)]
            lathe("foot", foot, mats["dark"], here(s * 0.160, BACK + py), steps=32)


def _figures(mats, middle, rot, word):
    """Seven strokes to a figure."""
    strokes = {"3": "abcdg"}
    long, thin = 0.0050, 0.0010
    where = {"a": (0, 1, 0), "b": (0.5, 0.5, 1), "c": (0.5, -0.5, 1), "d": (0, -1, 0), "e": (-0.5, -0.5, 1),
             "f": (-0.5, 0.5, 1), "g": (0, 0, 0)}  # fmt: skip
    verts, faces = [], []
    for n, figure in enumerate(word):
        off = (n - (len(word) - 1) / 2) * 0.0105
        for stroke in strokes[figure]:
            cx, cy, upright = where[stroke]
            px, py = off + cx * (long + thin), cy * (long + thin)
            points = [(-long / 2, 0), (-long / 2 + thin / 2, -thin / 2), (long / 2 - thin / 2, -thin / 2), (long / 2, 0),
                      (long / 2 - thin / 2, thin / 2), (-long / 2 + thin / 2, thin / 2)]  # fmt: skip
            if upright:
                points = [(-b, a) for a, b in points]
            # Slanted, as they all were.
            first = len(verts)
            verts += [(px + a + (py + b) * 0.12, py + b, 0.0) for a, b in points]
            faces.append(tuple(range(first, first + 6)))
    add("figures", _mesh("figures", verts, faces), mats["figures"], middle, rot)


def _monitor(mats, here):
    wide, high = TUBE
    base = 0.0060 + CASE[2]
    front, low = BACK - 0.1300, base + 0.0150
    # Its foot, and the neck it swivels on.
    outline_plate(
        "monitor foot",
        rounded(0.2000, 0.1800, 0.0300, 10),
        [],
        0.0060,
        mats["shell"],
        here(0, front + 0.1100, base),
        bevel=0.0018,
    )
    lathe(
        "monitor neck",
        [(0.0700, 0), (0.0640, 0.0060), (0.0600, 0.0110), (0, 0.0110)],
        mats["shell"],
        here(0, front + 0.1100, base + 0.0050),
        steps=80,
    )
    # The shell behind the glass, narrower the further back.
    sections = [(0.0100, wide - 0.0060, 0.0030, high - 0.0030, 0.0100), (0.0260, wide - 0.0060, 0.0030, high - 0.0030, 0.0100),
                (0.0280, wide - 0.0100, 0.0050, high - 0.0050, 0.0100), (0.1000, wide - 0.0140, 0.0070, high - 0.0080, 0.0120),
                (0.1250, wide - 0.0300, 0.0110, high - 0.0150, 0.0160), (0.1700, wide - 0.0860, 0.0260, high - 0.0420, 0.0200),
                (0.1900, wide - 0.1040, 0.0330, high - 0.0500, 0.0200), (0.2280, wide - 0.1100, 0.0360, high - 0.0530, 0.0180),
                (0.2310, wide - 0.1160, 0.0390, high - 0.0560, 0.0160)]  # fmt: skip
    verts, faces = [], []
    for py, w, bottom, top, corner in sections:
        outline = rounded(w, top - bottom, corner, 8)
        verts += [(px, py, pz + (bottom + top) / 2) for px, pz in outline]
    count = len(verts) // len(sections)
    for ring in range(len(sections) - 1):
        for k in range(count):
            j = (k + 1) % count
            a, b = ring * count + k, ring * count + j
            faces.append((b, a, a + count, b + count))
    faces.append(tuple(reversed(range((len(sections) - 1) * count, len(sections) * count))))
    add("monitor", smooth(_mesh("monitor", verts, faces), 32), mats["shell"], here(0, front, low))
    upright = (math.pi / 2, 0, 0)
    middle = high / 2 + 0.0120

    def on(px, up, out=0.0):
        return here(px, front - out, low + up)

    hole = [(px, py + 0.0120) for px, py in rounded(GLASS[0], GLASS[1], 0.0160, 10)]
    outline_plate(
        "monitor front",
        rounded(wide, high, 0.0090, 8),
        [hole],
        0.0160,
        mats["shell"],
        on(0, high / 2, -0.0160),
        upright,
        0.0030,
    )
    out = bulging(*GLASS, 0.0090, 0.0100)
    place = on(0, middle, -0.0130)
    tube_face(GLASS[0] + 0.0060, GLASS[1] + 0.0060, out, mats["tube"], place, upright)
    # What was there, and what he is writing: one letter after another.
    left, top = -CELL[0] * 40 / 2, CELL[1] * 5 + 0.0020
    lettering("message head", HEAD, CELL, (left, top), out, mats["head"], place, upright)
    below = top - CELL[1] * (len(HEAD) + 1)
    lettering("message", BODY, CELL, (left, below), out, mats["typed"], place, upright, DOTS_EACH)
    end = (left + CELL[0] * len(BODY[-1]), below - CELL[1] * (len(BODY) - 1))
    lettering("cursor", ("#",), CELL, end, out, mats["cursor"], place, upright)
    # Under it, its two wheels and its light.
    for px, word in ((0.0900, "BRILLO"), (0.1120, "CONTR.")):
        wheel = [(0.0058, 0), (0.0062, 0.0006), (0.0062, 0.0040), (0.0056, 0.0048), (0, 0.0048)]
        lathe("wheel", wheel, mats["grey key"], on(px, 0.0150), upright, 24)
        text("word", word, 0.0026, mats["grey"], on(px, 0.0064, 0.00005), upright)
    lathe(
        "light",
        [(0.0020, 0), (0.0020, 0.0008), (0.0012, 0.0018), (0, 0.0020)],
        mats["lit"],
        on(0.0700, 0.0150),
        upright,
        24,
    )
    text("badge word", "SLX", 0.0110, mats["grey"], on(-0.1080, 0.0140, 0.00005), upright, 0.0002)
    for k in range(17):
        px = (k - 8) * 0.0120
        box(
            "vent",
            (0.0060, 0.0600, 0.0003),
            here(px, front + 0.0640, low + high - 0.0071),
            mats["dark"],
            0.0,
            (-0.0400, 0, 0),
        )
    # Where the watchman goes, whenever there is one.
    _note(mats, here(0.0550, front + 0.0300, low + high - 0.0028))


def _note(mats, foot):
    """A folded card: whoever stands guard here is on their round."""
    turn = Matrix.Rotation(math.radians(9), 3, "Z")
    wide, tall, lean = 0.0860, 0.0460, math.radians(24)
    for s in (-1, 1):
        rot = turn @ Matrix.Rotation(math.pi / 2 - s * lean, 3, "X")
        ridge = foot + Vector((0, 0, tall * math.cos(lean)))
        down = rot @ Vector((0, 1, 0))
        place = ridge - down * tall / 2
        box("note", (wide, tall, 0.0004), place, mats["paper"], 0.0001, rot.to_euler())
        if s > 0:
            out = rot @ Vector((0, 0, 1))
            for body, size, up in (
                ("DE RONDA", 0.0118, 0.0088),
                ("VUELVO ENSEGUIDA", 0.0066, -0.0030),
                ("ON MY ROUND · BACK SOON", 0.0048, -0.0130),
            ):
                text(
                    "note word",
                    body,
                    size,
                    mats["ink"],
                    place + down * up + out * 0.00046,
                    rot.to_euler(),
                    0.0001,
                )


def _keyboard(mats, here):
    turn = Matrix.Rotation(math.radians(6), 3, "X")
    rot = turn.to_euler()
    wide, deep, tall = 0.3860, 0.1360, 0.0170
    middle = here(0.004, -0.1690, 0.0085)

    def on(px, py, pz=0.0):
        return middle + turn @ Vector((px, py, pz))

    box("keyboard", (wide, deep, tall), on(0, 0, 0), mats["shell"], 0.0050, rot)
    unit, top = 0.0160, tall - 0.0010
    left = -0.1810
    for px, py, w, d in ((left + 7.5 * unit, -0.0110, 15.2, 5.2), (left + 7.5 * unit, 0.0470, 15.2, 1.2),
                         (0.0896, -0.0110, 3.2, 5.2), (0.1524, -0.0110, 4.2, 5.2)):  # fmt: skip
        well = rounded(w * unit, d * unit, 0.0016, 3)
        outline_plate("well", well, [], 0.0012, mats["dark"], on(px, py, top + 0.0000), rot, 0.0002)

    def key(px, py, units, word, kind="key", deep_units=1.0):
        w, d = units * unit - 0.0014, deep_units * unit - 0.0014
        key_cap(on(px, py, top + 0.0010), w, d, mats[kind], rot, 0.0078)
        if word:
            size = 0.0058 if len(word) == 1 else 0.0029
            text(
                "key word",
                word,
                size,
                mats["ink" if kind == "key" else "paper"],
                on(px, py, top + 0.0088),
                rot,
                0.00006,
            )

    def row(px, py, keys):
        for word, units, kind in keys:
            key(px + units * unit / 2, py, units, word, kind)
            px += units * unit

    plain = [(letter, 1, "key") for letter in "º1234567890'¡"]
    grey = "grey key"
    first = -0.0110 + 2 * unit
    row(left, 0.0470, [("ESC", 1, grey), ("", 0.68, None)][:1])
    for k in range(12):
        key(left + (2.5 + k * 1.09) * unit, 0.0470, 1, f"F{k + 1}", grey if 4 <= k < 8 else "key")
    row(left, first, [*plain, ("BORRA", 2, grey)])
    row(
        left,
        first - unit,
        [("TAB", 1.5, grey), *((c, 1, "key") for c in "QWERTYUIOP`+"), ("", 1.5, grey)],
    )
    row(
        left,
        first - 2 * unit,
        [("BLOQ", 1.8, grey), *((c, 1, "key") for c in "ASDFGHJKLÑ´"), ("INTRO", 2.2, grey)],
    )
    row(
        left,
        first - 3 * unit,
        [("MAYÚS", 2.3, grey), *((c, 1, "key") for c in "ZXCVBNM,.-"), ("MAYÚS", 2.7, grey)],
    )
    row(
        left,
        first - 4 * unit,
        [
            ("CTRL", 1.6, grey),
            ("ALT", 1.5, grey),
            ("", 8.3, "key"),
            ("ALT", 1.8, grey),
            ("CTRL", 1.8, grey),
        ],
    )
    for r, words in enumerate((("INS", "INI", "RE"), ("SUP", "FIN", "AV"))):
        for c, word in enumerate(words):
            key(0.0896 + (c - 1) * unit, first - r * unit, 1, word, grey)
    key(0.0896, first - 3 * unit, 1, "", grey)
    for c in range(3):
        key(0.0896 + (c - 1) * unit, first - 4 * unit, 1, "", grey)
    for r, words in enumerate(("N/*-", "789+", "456 ", "123=", "0 . ")):
        for c, word in enumerate(words):
            px = 0.1524 + (c - 1.5) * unit
            if word == " ":
                continue
            if word == "0":
                key(px + unit / 2, first - r * unit, 2, word)
            elif word in "+=":
                key(px, first - (r + 0.5) * unit, 1, word, grey, 2.0)
            else:
                key(px, first - r * unit, 1, word, grey if r == 0 else "key")
    text("badge word", "SLX", 0.0060, mats["grey"], on(0.1524, 0.0500, tall + 0.00005), rot, 0.0001)
    for k in range(3):
        dome = [(0.0014, 0), (0.0014, 0.0004), (0.0008, 0.0010), (0, 0.0011)]
        lathe(
            "light",
            dome,
            mats["lit" if k == 0 else "unlit"],
            on(0.1320 + k * 0.0100, 0.0420, tall),
            rot,
            16,
        )
    # Its cord, round the side to the back.
    ways = [on(-0.120, deep / 2 - 0.002, 0.010), here(-0.140, -0.088, 0.0100), here(-0.215, -0.080, 0.0036), here(-0.236, 0.020, 0.0036),
            here(-0.225, 0.180, 0.0036), here(-0.150, 0.278, 0.0060), here(-0.120, 0.266, 0.0300)]  # fmt: skip
    tube("keyboard cable", ways, 0.0026, mats["cable"], 12)
    relief = [(0.0040, 0), (0.0036, 0.0060), (0.0028, 0.0110), (0, 0.0110)]
    lathe(
        "cable relief",
        relief,
        mats["cable"],
        on(-0.120, deep / 2 - 0.001, 0.010),
        turned((0, 1, 0.1)),
        24,
    )
