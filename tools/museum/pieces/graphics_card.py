"""The old graphics card: it only drew in three dimensions, and a cable brought it
the picture of the other one, to let it by when there was nothing to draw.
Around 1997."""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, lathe, material, rod, smooth, text, tube

from pieces.parts import MAKER, Facing, helix, outline_plate, rounded, screw

SHOT = dict(
    cam=((-0.060, -0.690, 1.155), (0.002, -0.042, 0.916), 56),
    focus=(-0.010, -0.040, 0.950),
    stop=14.0,
    torch=((-0.460, -0.780, 1.440), (0.000, 0.0, 0.940), 66, 25, 60),
    spill=0.12,
    moon=2.0,
    exposure=1.20,
    board=(0.090, 0.030, 0.008),
)

# The board, and how far back it leans.
LONG, TALL, THICK = 0.2150, 0.0980, 0.0016
LEAN = math.radians(24)
# What goes in the slot: from where to where, how deep, and its two notches.
TONGUE, DEEP, NOTCHES = (0.0420, 0.1280), 0.0085, ((0.0560, 0.0580), (0.1150, 0.1170))


FLUFF = (0.235, 0.215, 0.185)


def _varnish():
    """Green varnish over copper, gone brown where it ran hot for years, with
    the grey film of the inside of a computer: thicker in the corners of what is
    soldered to it."""
    g = surfaces.Graph("board green")
    cloud = g.noise(0.020, 3.0, 0.5)
    weave = g.noise(0.0007, 2.0, 0.5)
    tone = g.blend(cloud, (0.006, 0.050, 0.020), (0.009, 0.066, 0.026))
    tone = g.blend(
        g.between(g.noise(0.060, 2.0), 0.52, 0.80, (0.0, 0.45)), tone, (0.036, 0.042, 0.012)
    )
    marks = g.scan("Fingerprints002", "Opacity")
    film = g.between(g.noise(0.017, 5.0, 0.65), 0.34, 0.80, (0.05, 0.34))
    film = g.most(film, g.times(g.corners(0.0050), 0.62))
    shader = g.principled(
        base_color=g.blend(film, tone, FLUFF),
        roughness=g.plus(g.plus(0.22, g.times(marks, 0.18)), g.times(film, 0.75)),
        normal=g.bump(weave, 0.00001),
    )
    return g.done(g.dusted(shader, 0.22))


def _furred(name, tone, least=0.10, most=0.80):
    """Black plastic or metal that has pulled dust through itself for years:
    it sticks in clumps, and goes in every corner."""
    g = surfaces.Graph(name)
    clumps = g.between(g.noise(0.0060, 6.0, 0.70), 0.36, 0.68, (least, most))
    clumps = g.most(clumps, g.times(g.corners(0.0032), 0.90))
    fibres = g.noise(0.00040, 4.0, 0.7)
    dirt = g.blend(fibres, tuple(c * 0.55 for c in FLUFF), tuple(c * 1.15 for c in FLUFF))
    shader = g.principled(
        base_color=g.blend(clumps, tone, dirt),
        roughness=g.plus(0.36, g.times(clumps, 0.58)),
        normal=g.bump(g.times(fibres, clumps), 0.00022),
    )
    return g.done(shader)


def _yellowed(name, tone, worse):
    """Pale plastic that light and heat have turned: more on what they reached."""
    g = surfaces.Graph(name)
    colour = g.blend(g.between(g.noise(0.022, 4.0), 0.30, 0.72), tone, worse)
    colour = g.blend(g.times(g.corners(0.0030), 0.60), colour, tuple(c * 0.22 for c in worse))
    rough = g.plus(0.38, g.times(g.scan("Fingerprints002", "Opacity"), 0.20))
    return g.done(g.dusted(g.principled(base_color=colour, roughness=rough), 0.50))


def materials():
    return {
        "green": _varnish(),
        "trace": material("board trace", (0.022, 0.125, 0.046), 0.24),
        "silk": material("board print", (0.70, 0.70, 0.64), 0.55),
        "epoxy": surfaces.bakelite("chip black", (0.016, 0.016, 0.017), 0.22, 0.4),
        "mark": material("chip mark", (0.42, 0.42, 0.40), 0.55),
        "tin": surfaces.valve_metal("tinned", (0.66, 0.66, 0.67), 1.0, 0.26),
        "gold": surfaces.valve_metal("finger gold", (0.90, 0.63, 0.24), 0.9, 0.22),
        "steel": surfaces.valve_metal("bracket steel", (0.52, 0.52, 0.53), 1.0, 0.24),
        "alloy": surfaces.valve_metal("can aluminium", (0.70, 0.70, 0.71), 0.85, 0.30),
        "sink": _furred("black anodised", (0.026, 0.027, 0.030), 0.12, 0.85),
        "plastic": _furred("card plastic", (0.014, 0.014, 0.015), 0.04, 0.42),
        "blade": _furred("fan plastic", (0.016, 0.016, 0.017), 0.22, 0.95),
        "fluff": material("fan fluff", FLUFF, 0.95),
        "solder": surfaces.valve_metal("hand solder", (0.60, 0.60, 0.61), 1.0, 0.20),
        "flux": material("burnt flux", (0.070, 0.032, 0.008), 0.16),
        "bodge": material("wire green", (0.030, 0.200, 0.075), 0.35),
        "glue": material("sticker glue", (0.115, 0.090, 0.050), 0.30),
        "new sleeve": surfaces.bakelite("new sleeve", (0.012, 0.075, 0.034), 0.10, 0.2),
        "blue": surfaces.bakelite("port blue", (0.010, 0.050, 0.260), 0.20, 0.4),
        "sleeve": surfaces.bakelite("capacitor sleeve", (0.012, 0.022, 0.085), 0.40, 0.3),
        "beige": _yellowed("cable grey", (0.290, 0.245, 0.150), (0.300, 0.205, 0.080)),
        "ivory": _yellowed("plug ivory", (0.520, 0.440, 0.260), (0.470, 0.320, 0.110)),
        "body": material("small part", (0.165, 0.105, 0.055), 0.40),
        "resistor": material("small resistor", (0.014, 0.014, 0.016), 0.35),
        "copper": surfaces.valve_metal("choke copper", (0.62, 0.24, 0.10), 1.0, 0.24),
        "red": material("wire red", (0.360, 0.016, 0.010), 0.40),
        "paper": surfaces.old_paper("card label", (0.74, 0.72, 0.64)),
        "ink": material("card pen", (0.020, 0.024, 0.080), 0.5),
        "accent": material("fan label", (0.560, 0.150, 0.020), 0.45),
        "stand": material("card stand", (0.030, 0.030, 0.032), 0.40, 0.4),
        "brass": surfaces.brass("card brass", 0.24),
    }


def build(at):
    mats = materials()
    x, y, z = at
    foot = Vector((x + 0.005, y + 0.030, z))
    with Facing(foot, math.radians(17)):
        turn = Matrix.Rotation(math.pi / 2 - LEAN, 3, "X")
        origin = foot + Vector((-LONG / 2, 0, 0.0270))

        def on(px, py, pz=0.0):
            """On its face: along it from the bracket, up it and out of it."""
            return origin + turn @ Vector((px, py, pz))

        rot = turn.to_euler()
        _board(mats, on, rot)
        _wiring(mats, on, rot)
        _chips(mats, on, turn)
        _fan(mats, on, turn, (0.0830, 0.0560))
        _capacitors(mats, on, turn)
        _small_parts(mats, on, rot)
        _repairs(mats, on, turn)
        _bracket(mats, on, turn)
        _stand(mats, on, foot)
    _cable(mats, lambda px, py, pz=0.0: Vector((x + px, y + py, z + pz)))


# -- flat things on the board ---------------------------------------------------


def _strips(name, lines, wide, high, mat, place, rot):
    """Lines of points as flat strips, all one shape; `wide`, how much."""
    verts, faces = [], []
    for points in lines:
        for (ax, ay), (bx, by) in zip(points, points[1:]):
            along = math.hypot(bx - ax, by - ay)
            if along < 1e-7:
                continue
            ux, uy = (bx - ax) / along, (by - ay) / along
            px, py = -uy * wide / 2, ux * wide / 2
            ex, ey = ux * wide * 0.2, uy * wide * 0.2
            n = len(verts)
            verts += [(ax - ex - px, ay - ey - py, high), (bx + ex - px, by + ey - py, high),
                      (bx + ex + px, by + ey + py, high), (ax - ex + px, ay - ey + py, high)]  # fmt: skip
            faces.append((n, n + 1, n + 2, n + 3))
    return add(name, _mesh(name, verts, faces), mat, place, rot)


def _blocks(name, blocks, mat, place, rot):
    """Small blocks as one shape: each its middle, its size and from which
    height to which."""
    verts, faces = [], []
    for px, py, w, h, low, high in blocks:
        n = len(verts)
        for z in (low, high):
            verts += [(px - w / 2, py - h / 2, z), (px + w / 2, py - h / 2, z),
                      (px + w / 2, py + h / 2, z), (px - w / 2, py + h / 2, z)]  # fmt: skip
        faces.append((n + 4, n + 5, n + 6, n + 7))
        faces += [(n + k, n + (k + 1) % 4, n + 4 + (k + 1) % 4, n + 4 + k) for k in range(4)]
    return add(name, _mesh(name, verts, faces), mat, place, rot)


def _discs(name, spots, radius, high, mat, place, rot, sides=10):
    verts, faces = [], []
    for px, py in spots:
        n = len(verts)
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append((px + radius * math.cos(a), py + radius * math.sin(a), high))
        faces.append(tuple(range(n, n + sides)))
    return add(name, _mesh(name, verts, faces), mat, place, rot)


def _board(mats, on, rot):
    a, b = TONGUE
    lower = [(a, 0.0), (a, -DEEP + 0.0008), (a + 0.0008, -DEEP)]
    for left, right in NOTCHES:
        lower += [(left, -DEEP), (left, -0.0008), (right, -0.0008), (right, -DEEP)]
    lower += [(b - 0.0008, -DEEP), (b, -DEEP + 0.0008), (b, 0.0)]
    outline = [
        (0.0, 0.0),
        *lower,
        (LONG, 0.0),
        (LONG, TALL - 0.0120),
        (LONG - 0.0120, TALL),
        (0.0, TALL),
    ]
    holes = [(0.2070, 0.0070, 0.0017), (0.0060, 0.0920, 0.0017), (0.1960, 0.0910, 0.0017)]
    outline_plate("board", outline, holes, THICK, mats["green"], on(0, 0, -THICK), rot, 0.0002)
    # A ring of tin round each hole.
    for px, py, r in holes:
        ring = [(r + 0.0018, 0), (r + 0.0017, 0.00005), (r + 0.0001, 0.00005), (r + 0.0001, 0)]
        lathe("pad ring", ring, mats["tin"], on(px, py), rot, 40)
    pitch, fingers = 0.00127, []
    for k in range(int((b - a - 0.0030) / pitch)):
        px = a + 0.0021 + k * pitch
        if not any(left - 0.0006 < px < right + 0.0006 for left, right in NOTCHES):
            fingers.append((px, -DEEP / 2 + 0.0002, 0.00090, DEEP - 0.0018, 0.0, 0.00005))
    _blocks("finger", fingers, mats["gold"], on(0, 0), rot)


def _wiring(mats, on, rot):
    """Its copper, seen through the varnish: buses that turn together, half a
    corner at a time, and the holes where they change sides."""
    rng = np.random.default_rng(1997)
    lines, holes = [], []

    def bus(start, step, legs, count):
        """`count` lines side by side: `start`, the first one; `step`, from one
        to the next; `legs`, how far each stretch goes, and how much more or less
        in each line."""
        for k in range(count):
            px, py = start[0] + step[0] * k, start[1] + step[1] * k
            points = [(px, py)]
            for dx, dy, more in legs:
                reach = 1 + more * k / max(count - 1, 1)
                px, py = px + dx * reach, py + dy * reach
                points.append((px, py))
            lines.append(points)
            holes.append(points[-1])

    # From the slot up to the chip that talks to the computer.
    bus((0.0445, 0.0002), (0.00127, 0), [(0, 0.0050, 0), (0.0060, 0.0060, 0), (0, 0.0130, 0.4)], 9)
    bus((0.0600, 0.0002), (0.00127, 0), [(0, 0.0040, 1.6), (0.0030, 0.0030, 0), (0, 0.0120, 0)], 22)
    bus(
        (0.0895, 0.0002),
        (0.00127, 0),
        [(0, 0.0120, -0.7), (-0.0040, 0.0040, 0), (0, 0.0100, 0.6)],
        19,
    )
    bus((0.1180, 0.0002), (0.00127, 0), [(0, 0.0100, -0.5), (0.0100, 0.0100, 0), (0.0100, 0, 1)], 7)
    # Between the two big ones, and from each to its memory.
    bus((0.1080, 0.0400), (0, 0.00095), [(0.0050, 0, 1.0), (0.0040, 0.0040, 0), (0.0080, 0, 0)], 24)
    bus(
        (0.1560, 0.0440),
        (0, 0.00090),
        [(0.0040, 0, 0.5), (0.0060, 0.0060, 0), (0.0200, 0, -0.3)],
        20,
    )
    bus(
        (0.1560, 0.0420),
        (0, -0.00090),
        [(0.0040, 0, 0.5), (0.0060, -0.0060, 0), (0.0200, 0, -0.3)],
        14,
    )
    bus(
        (0.0600, 0.0800), (0.00090, 0), [(0, 0.0040, 1.0), (0.0050, 0.0050, 0), (0.0300, 0, 0.5)], 7
    )
    bus(
        (0.0560, 0.0660),
        (0, -0.00095),
        [(-0.0060, 0, 0.8), (-0.0050, 0.0050, 0), (-0.0100, 0, 0.6)],
        18,
    )
    for _k in range(90):
        px, py = rng.uniform(0.006, 0.208), rng.uniform(0.006, 0.093)
        long, turn = rng.uniform(0.004, 0.018), rng.choice([-1, 1])
        bend = rng.uniform(0.001, 0.004)
        if rng.random() < 0.5:
            points = [(px, py), (px + long, py), (px + long + bend, py + turn * bend)]
        else:
            points = [(px, py), (px, py + turn * long), (px + bend, py + turn * (long + bend))]
        # Neither out of the board nor over its cut corner.
        if all(0.003 < a < 0.212 and 0.003 < b < 0.095 and a + b < 0.297 for a, b in points):
            lines.append(points)
            holes += [points[0], points[-1]]
    holes += [(rng.uniform(0.004, 0.210), rng.uniform(0.004, 0.094)) for _k in range(150)]
    _strips("trace", lines, 0.00040, 0.00003, mats["trace"], on(0, 0), rot)
    # Where current goes, the copper is wide.
    wide = [[(0.0040, 0.0040), (0.0390, 0.0040)], [(0.1340, 0.0045), (0.2100, 0.0045)],
            [(0.1300, 0.0940), (0.1900, 0.0940)], [(0.0100, 0.0060), (0.0100, 0.0240)]]  # fmt: skip
    _strips("trace", wide, 0.0030, 0.00002, mats["trace"], on(0, 0), rot)
    _discs("via", holes, 0.00046, 0.00004, mats["tin"], on(0, 0), rot)
    _discs("via hole", holes, 0.00020, 0.00005, mats["resistor"], on(0, 0), rot, 8)


# -- what is soldered to it -----------------------------------------------------


def _leads(name, sides, mats, place, rot, pitch, out, tall):
    """Gull wings: out of the body, down and flat on the board. `sides`, for each
    one: where its middle is, which way it looks and how many leads."""
    verts, faces = [], []
    half, thin = pitch * 0.26, 0.00015
    for (mx, my), (wx, wy), count in sides:
        for k in range(count):
            off = (k - (count - 1) / 2) * pitch
            px, py = mx - wy * off, my + wx * off
            path = [(-0.0002, tall), (out * 0.34, tall), (out * 0.58, thin), (out, thin)]
            n = len(verts)
            for far, high in path:
                for s in (-1, 1):
                    for drop in (0.0, thin):
                        verts.append(
                            (
                                px + wx * far - wy * half * s,
                                py + wy * far + wx * half * s,
                                high - drop,
                            )
                        )
            for j in range(len(path) - 1):
                a, b = n + j * 4, n + j * 4 + 4
                faces += [(a, b, b + 2, a + 2), (a, a + 1, b + 1, b), (a + 2, b + 2, b + 3, a + 3)]
            e = n + (len(path) - 1) * 4
            faces.append((e, e + 1, e + 3, e + 2))
    return add(name, _mesh(name, verts, faces), mats["tin"], place, rot)


def _flat_pack(mats, on, turn, middle, size, count, words, tall=0.0034):
    """A square chip with leads on its four sides."""
    rot, (px, py) = turn.to_euler(), middle
    outline = rounded(size, size, size * 0.03, 3)
    outline_plate("flat pack", outline, [], tall, mats["epoxy"], on(px, py, 0.0004), rot, 0.00035)
    pitch = size * 0.92 / count
    sides = [((0, size / 2), (0, 1), count), ((0, -size / 2), (0, -1), count),
             ((size / 2, 0), (1, 0), count), ((-size / 2, 0), (-1, 0), count)]  # fmt: skip
    _leads("lead", sides, mats, on(px, py), rot, pitch, 0.0016, 0.0019)
    top = tall + 0.00042
    lathe("dimple", [(0.0010, 0), (0.0010, 0.00004), (0, 0.00004)], mats["mark"],
          on(px - size * 0.40, py + size * 0.40, top - 0.00002), rot, 24)  # fmt: skip
    for word, high, off in words:
        text("chip mark", word, high, mats["mark"], on(px, py + off, top), rot, high * 0.012)


def _chips(mats, on, turn):
    rot = turn.to_euler()
    _flat_pack(mats, on, turn, (0.0830, 0.0560), 0.0360, 52, [])
    words = [
        (MAKER, 0.0062, 0.0054),
        ("TEXTURA · TEXTURE", 0.0021, -0.0004),
        ("3D-300", 0.0036, -0.0050),
        ("9734", 0.0022, -0.0092),
    ]
    _flat_pack(mats, on, turn, (0.1400, 0.0540), 0.0280, 44, words)
    # Its memory: two rows of four, and two lying down.
    spots = [(0.1790, 0.0220 + k * 0.0135, 0) for k in range(5)] + [
        (0.2020, 0.0220 + k * 0.0135, 0) for k in range(5)
    ]
    spots += [(0.1100 + k * 0.0205, 0.0850, 0) for k in range(3)]
    for k, (px, py, _way) in enumerate(spots):
        w, h = 0.0175, 0.0076
        outline_plate(
            "memory",
            rounded(w, h, 0.0003, 2),
            [],
            0.0011,
            mats["epoxy"],
            on(px, py, 0.0003),
            rot,
            0.00020,
        )
        sides = [((0, h / 2), (0, 1), 20), ((0, -h / 2), (0, -1), 20)]
        _leads("lead", sides, mats, on(px, py), rot, 0.00080, 0.0012, 0.0008)
        spot = on(px + 0.0010, py + 0.0010, 0.00141)
        text("chip mark", f"{MAKER} 1M", 0.0022, mats["mark"], spot, rot)
        text(
            "chip mark",
            f"-60  97{34 + k % 3}",
            0.0016,
            mats["mark"],
            on(px + 0.0010, py - 0.0017, 0.00141),
            rot,
        )
        _discs(
            "chip mark",
            [(px - 0.0074, py - 0.0024)],
            0.0005,
            0.00141,
            mats["mark"],
            on(0, 0),
            rot,
            20,
        )
    # What it runs when it wakes up, in its socket, with a label by hand.
    px, py = 0.0270, 0.0180
    outline_plate(
        "socket",
        rounded(0.0180, 0.0180, 0.0012, 3),
        [rounded(0.0150, 0.0150, 0.0008, 3)],
        0.0050,
        mats["plastic"],
        on(px, py),
        rot,
        0.0002,
    )
    outline_plate(
        "program",
        rounded(0.0140, 0.0140, 0.0006, 3),
        [],
        0.0044,
        mats["epoxy"],
        on(px, py, 0.0002),
        rot,
        0.0003,
    )
    outline_plate(
        "label",
        rounded(0.0118, 0.0090, 0.0004, 3),
        [],
        0.00012,
        mats["paper"],
        on(px, py, 0.0046),
        rot,
        0.00003,
    )
    text("label ink", "BIOS 1.04", 0.0020, mats["ink"], on(px, py + 0.0015, 0.00474), rot, 0.00004)
    text("label ink", "74589", 0.0024, mats["ink"], on(px, py - 0.0018, 0.00474), rot, 0.00004)
    # The crystal that beats the time.
    box("crystal", (0.0115, 0.0048, 0.0036), on(0.0330, 0.0420), mats["alloy"], 0.0016, rot)
    text("chip mark", "50.000", 0.0017, mats["resistor"], on(0.0330, 0.0420, 0.00362), rot)
    # Pins for a cable nobody ever bought.
    box("header", (0.0340, 0.0050, 0.0025), on(0.0330, 0.0900), mats["plastic"], 0.0002, rot)
    pins = [
        (0.0330 + (k - 6) * 0.00254, 0.0900 + s * 0.00127, 0.00064, 0.00064, 0.0025, 0.0086)
        for k in range(13)
        for s in (-1, 1)
    ]
    _blocks("header pin", pins, mats["gold"], on(0, 0), rot)
    box(
        "jumper",
        (0.0023, 0.0050, 0.0060),
        on(0.0330 + 6 * 0.00254, 0.0900, 0.0027),
        mats["blue"],
        0.0003,
        rot,
    )
    for body, size, place, bold in (
        (f"{MAKER} TRES-D 4 MB", 0.0052, (0.1610, 0.0100), 0.00006),
        ("REV 1.1", 0.0026, (0.2030, 0.0135), 0.0),
        ("HECHA DE NOCHE · MADE AT NIGHT", 0.0022, (0.1640, 0.0056), 0.0),
    ):
        text("silk", body, size, mats["silk"], on(*place, 0.00006), rot, bold)


def _fan(mats, on, turn, middle):
    """A sink of black fins and, on it, a fan as big as a coin."""
    rot, (px, py) = turn.to_euler(), middle
    size, base = 0.0400, 0.0042
    box("sink", (size, size, 0.0022), on(px, py, base), mats["sink"], 0.0003, rot)
    for k in range(13):
        off = (k - 6) * 0.00318
        box(
            "fin",
            (0.0010, size, 0.0070),
            on(px + off, py, base + 0.0020),
            mats["sink"],
            0.0002,
            rot,
        )
    low, thick = base + 0.0092, 0.0098
    frame = rounded(size, size, 0.0030, 5)
    holes = [(0, 0, 0.0187)] + [
        (sx * 0.0163, sy * 0.0163, 0.0016) for sx in (-1, 1) for sy in (-1, 1)
    ]
    for level, high in ((0.0, 0.0018), (thick - 0.0018, 0.0018)):
        outline_plate(
            "fan frame", frame, holes, high, mats["plastic"], on(px, py, low + level), rot, 0.0003
        )
    wall = [
        (0.0187, 0.0010),
        (0.0199, 0.0010),
        (0.0199, thick - 0.0010),
        (0.0187, thick - 0.0010),
        (0.0187, 0.0010),
    ]
    lathe("fan wall", wall, mats["plastic"], on(px, py, low), rot, 96)
    for sx in (-1, 1):
        for sy in (-1, 1):
            rod_at = on(px + sx * 0.0163, py + sy * 0.0163, low + thick)
            screw(mats["steel"], rod_at, 0.0024, turn @ Vector((0, 0, 1)), sx * 2 + sy, 0.0012)
    hub = [
        (0.0090, 0.0012),
        (0.0092, 0.0016),
        (0.0092, thick - 0.0016),
        (0.0086, thick - 0.0008),
        (0, thick - 0.0008),
    ]
    lathe("fan hub", hub, mats["plastic"], on(px, py, low), rot, 64)
    # Seven blades, each a twisted sheet.
    verts, faces, across, along = [], [], 10, 6
    for blade in range(7):
        n = len(verts)
        for i in range(across + 1):
            r = 0.0090 + (0.0182 - 0.0090) * i / across
            pitch = math.radians(48 - 16 * i / across)
            for j in range(along + 1):
                t = j / along - 0.5
                chord = 0.0098 + 0.0030 * i / across
                a = 2 * math.pi * blade / 7 + t * chord * math.cos(pitch) / r + 0.24 * i / across
                verts.append(
                    (
                        r * math.cos(a),
                        r * math.sin(a),
                        thick / 2 + t * chord * math.sin(pitch) * 0.72,
                    )
                )
        for i in range(across):
            for j in range(along):
                a = n + i * (along + 1) + j
                faces.append((a, a + along + 1, a + along + 2, a + 1))
    mesh = smooth(_mesh("fan blade", verts, faces), 60)
    blades = add("fan blade", mesh, mats["blade"], on(px, py, low), rot)
    solid = blades.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness, solid.offset = 0.0006, 0.0
    _lint(mats, on, middle, low, thick)
    # Half of its sticker went one day, with somebody's nail: under it, the glue.
    top = low + thick - 0.0008
    lathe("fan glue", [(0.0080, 0), (0.0080, 0.00004), (0, 0.00004)], mats["glue"], on(px, py, top),
          rot, 64)  # fmt: skip
    rng = np.random.default_rng(74)
    left = [
        (0.0080 * math.cos(a), 0.0080 * math.sin(a))
        for a in np.linspace(math.radians(128), math.radians(400), 60)
    ]
    # Torn: from one end of what is left to the other, in bites.
    (ax, ay), (bx, by) = left[-1], left[0]
    for t in np.linspace(0.04, 0.96, 22):
        bite = 0.0007 * math.sin(t * 9) + rng.normal(0, 0.00022)
        left.append((ax + (bx - ax) * t + bite, ay + (by - ay) * t - 0.0010 - bite))
    outline_plate("fan sticker", left, [], 0.00012, mats["accent"], on(px, py, top), rot, 0.00002)
    text("fan word", MAKER, 0.0046, mats["silk"], on(px + 0.0006, py - 0.0006, top + 0.00014), rot, 0.0001)  # fmt: skip
    text("fan word", "12 V  0.08 A", 0.0018, mats["silk"], on(px, py - 0.0044, top + 0.00014), rot)
    # Its two wires, twisted, to a little plug.
    plug = (0.0560, 0.0300)
    box("fan plug", (0.0062, 0.0050, 0.0064), on(*plug), mats["ivory"], 0.0004, rot)
    start = Vector((px - 0.0185, py - 0.0120, low + 0.0030))
    ways = [
        start,
        Vector((px - 0.0240, py - 0.0145, low - 0.0010)),
        Vector((0.0535, 0.0360, 0.0110)),
        Vector((*plug, 0.0058)),
    ]
    for s, mat in ((0, "red"), (math.pi, "resistor")):
        points = []
        for k in range(28):
            t = k / 27 * (len(ways) - 1)
            i = min(int(t), len(ways) - 2)
            here = ways[i].lerp(ways[i + 1], t - i)
            a = s + k * 0.95
            points.append(
                on(
                    here.x + 0.0007 * math.cos(a),
                    here.y + 0.0007 * math.sin(a),
                    here.z + 0.0007 * math.sin(a),
                )
            )
        tube("fan wire", points, 0.00058, mats[mat], 4)


def _lint(mats, on, middle, low, thick):
    """What a fan collects: threads caught in its rim and between the fins, and
    a roll of grey felt along the front of each blade."""
    rng, (px, py) = np.random.default_rng(12), middle
    for _k in range(120):
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0.0100, 0.0186)
        up = low + rng.uniform(0.0015, thick * 0.92)
        points = []
        for _step in range(4):
            points.append(on(px + r * math.cos(a), py + r * math.sin(a), up))
            a += rng.normal(0, 0.16)
            r = min(max(r + rng.normal(0, 0.0012), 0.0095), 0.0187)
            up += rng.normal(0, 0.0007)
        tube("lint", points, rng.uniform(0.00005, 0.00011), mats["fluff"], 4)
    for _k in range(90):
        side = rng.integers(0, 4)
        along, out = rng.uniform(-0.019, 0.019), rng.uniform(0.0188, 0.0212)
        spot = ((along, out), (along, -out), (out, along), (-out, along))[side]
        up, points = rng.uniform(0.0050, 0.0128), []
        for _step in range(4):
            points.append(on(px + spot[0], py + spot[1], up))
            spot = (spot[0] + rng.normal(0, 0.0013), spot[1] + rng.normal(0, 0.0013))
            up = max(up + rng.normal(0, 0.0009), 0.0046)
        tube("lint", points, rng.uniform(0.00005, 0.00012), mats["fluff"], 4)
    for blade in range(7):
        roll = []
        for i in range(9):
            r = 0.0098 + 0.0082 * i / 8
            pitch = math.radians(48 - 16 * i / 8)
            chord = 0.0098 + 0.0030 * i / 8
            a = 2 * math.pi * blade / 7 + 0.5 * chord * math.cos(pitch) / r + 0.24 * i / 8
            up = low + thick / 2 + 0.5 * chord * math.sin(pitch) * 0.72
            roll.append(on(px + r * math.cos(a), py + r * math.sin(a), up + rng.normal(0, 0.00012)))
        tube("felt", roll, 0.00052, mats["fluff"], 4)


def _repairs(mats, on, turn):
    """What somebody did to it to keep it going: a new capacitor put in by hand,
    with its flux still there, a wire where a trace had gone, and the sticker of
    the shop that did it, coming off at one end."""
    rot, rng = turn.to_euler(), np.random.default_rng(1999)

    def blob(px, py, r):
        dome = [(r * 1.35, 0.0), (r * 1.05, r * 0.22), (r * 0.62, r * 0.80), (r * 0.30, r * 1.15), (0, r * 1.22)]  # fmt: skip
        lathe("solder", dome, mats["solder"], on(px, py, 0.00004), rot, 28)

    def stain(px, py, r):
        edge = [
            (r * (1 + 0.16 * math.sin(3 * a + px * 900) + rng.normal(0, 0.03)) * math.cos(a),
             r * (1 + 0.16 * math.sin(2 * a + py * 700) + rng.normal(0, 0.03)) * math.sin(a), 0.0)
            for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)
        ]  # fmt: skip
        add("flux", _mesh("flux", edge, [tuple(range(40))]), mats["flux"], on(px, py, 0.00004), rot)

    stain(0.0310, 0.0712, 0.0042)
    for px in (0.0290, 0.0330):
        blob(px, 0.0702, 0.00125)
    ends = ((0.0635, 0.0792), (0.1052, 0.0300))
    for px, py in ends:
        stain(px, py, 0.0026)
        blob(px, py, 0.00085)
    (ax, ay), (bx, by) = ends
    path = [on(ax, ay, 0.0008), on(ax - 0.0020, ay + 0.0050, 0.0022), on(0.0800, 0.0800, 0.0012), on(0.1040, 0.0740, 0.0030),
            on(0.1090, 0.0560, 0.0014), on(0.1068, 0.0400, 0.0012), on(bx, by + 0.0022, 0.0018), on(bx, by, 0.0008)]  # fmt: skip
    tube("bodge wire", path, 0.00042, mats["bodge"], 12)
    # Across two of the memories, lifting at one end.
    wide, high, steps = 0.0330, 0.0125, 30
    lean = turn @ Matrix.Rotation(math.radians(-5), 3, "Z")
    place = on(0.1310, 0.0850, 0.00152)
    verts, faces = [], []
    for k in range(steps + 1):
        t = k / steps
        curl = max(t - 0.70, 0) / 0.30
        for j in range(7):
            s = j / 6 - 0.5
            up = 0.0042 * curl**2 * (1 + 0.5 * s) + 0.00010
            # A corner is missing.
            along = min((t - 0.5) * wide, wide / 2 - max(s - 0.10, 0) * 0.0090)
            verts.append(place + lean @ Vector((along - 0.0010 * curl**2, s * high, up)))
    for k in range(steps):
        for j in range(6):
            a, b = k * 7 + j, (k + 1) * 7 + j
            faces.append((a, b, b + 1, a + 1))
    add("shop label", smooth(_mesh("shop label", verts, faces), 60), mats["paper"])
    flat = lean.to_euler()
    for word, size, off, mat in (
        ("GARANTÍA · WARRANTY", 0.0021, 0.0038, "accent"),
        ("REVISADA 12-3-99", 0.0026, 0.0004, "ink"),
        ("NO DESPEGAR", 0.0018, -0.0036, "accent"),
    ):
        spot = place + lean @ Vector((-0.0045, off, 0.00016))
        text("label ink", word, size, mats[mat], spot, flat, 0.00004)


def _capacitors(mats, on, turn):
    rot = turn.to_euler()

    def can(px, py, r, tall, spin, sleeve="sleeve"):
        """Standing: a sleeve with its pale stripe, and a cross on top to open
        by if it ever has to."""
        body = [(r * 0.94, 0.0004), (r, 0.0010), (r, tall * 0.12), (r * 0.95, tall * 0.15), (r, tall * 0.18),
                (r, tall - 0.0008), (r * 0.97, tall - 0.0002), (r * 0.86, tall)]  # fmt: skip
        lathe("capacitor", body, mats[sleeve], on(px, py), rot, 48)
        lathe(
            "capacitor top",
            [(r * 0.87, tall - 0.0003), (0, tall - 0.0003)],
            mats["alloy"],
            on(px, py),
            rot,
            48,
        )
        cross = [[(-r * 0.6 * math.cos(a + spin), -r * 0.6 * math.sin(a + spin)), (r * 0.6 * math.cos(a + spin), r * 0.6 * math.sin(a + spin))]
                 for a in (0, math.pi / 2)]  # fmt: skip
        _strips(
            "capacitor cross", cross, r * 0.10, tall - 0.00026, mats["resistor"], on(px, py), rot
        )
        verts, faces = [], []
        for k in range(9):
            a = spin + (k / 8 - 0.5) * 0.9
            for high in (tall * 0.20, tall - 0.0010):
                verts.append((r * 1.004 * math.cos(a), r * 1.004 * math.sin(a), high))
        faces = [(2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1) for k in range(8)]
        add(
            "capacitor stripe",
            smooth(_mesh("capacitor stripe", verts, faces)),
            mats["mark"],
            on(px, py),
            rot,
        )

    for px, py, r, tall, spin in (
        (0.0180, 0.0560, 0.0050, 0.0125, 3.6), (0.0180, 0.0690, 0.0050, 0.0125, 3.5), (0.0310, 0.0640, 0.0040, 0.0112, 3.9),
        (0.0420, 0.0640, 0.0040, 0.0112, 3.4), (0.1520, 0.0230, 0.0040, 0.0112, 3.7), (0.1410, 0.0230, 0.0040, 0.0112, 3.6),
        (0.0480, 0.0780, 0.0032, 0.0085, 4.2),
    ):  # fmt: skip
        # The one that was changed is taller, and not of the same make.
        new = (px, py) == (0.0310, 0.0640)
        can(px, py, r, tall * (1.28 if new else 1), spin, "new sleeve" if new else "sleeve")
    # The low ones: a bare can on a black foot, half of its top painted.
    for px, py in (
        (0.1200, 0.0330),
        (0.1280, 0.0330),
        (0.1610, 0.0700),
        (0.1610, 0.0790),
        (0.1000, 0.0290),
        (0.1880, 0.0850),
    ):
        r = 0.0031
        outline_plate(
            "capacitor foot",
            rounded(0.0066, 0.0066, 0.0010, 3),
            [],
            0.0010,
            mats["plastic"],
            on(px, py),
            rot,
            0.0001,
        )
        lathe("low can", [(r, 0.0010), (r, 0.0014), (r * 0.94, 0.0018), (r, 0.0022), (r, 0.0050), (r * 0.94, 0.0054), (0, 0.0054)],
              mats["alloy"], on(px, py), rot, 48)  # fmt: skip
        half = [
            (r * 0.90 * math.cos(a), r * 0.90 * math.sin(a), 0.00543)
            for a in np.linspace(math.pi / 2, 3 * math.pi / 2, 20)
        ]
        add(
            "low can mark",
            _mesh("low can mark", half, [tuple(range(20))]),
            mats["resistor"],
            on(px, py),
            rot,
        )
        text("low can mark", "47", 0.0018, mats["resistor"], on(px + 0.0012, py, 0.00542), rot)
    # A choke: copper round a ring of ferrite, on its side.
    middle = on(0.0300, 0.0775, 0.0030)
    ring = [
        (0.0032 + 0.0014 * math.cos(a), 0.0014 * math.sin(a))
        for a in np.linspace(0, 2 * math.pi, 17)
    ]
    lathe("choke", ring, mats["resistor"], middle, rot, 40)
    for k in range(22):
        a = 2 * math.pi * k / 24
        spot = middle + turn @ Vector((0.0032 * math.cos(a), 0.0032 * math.sin(a), 0))
        loop = (turn @ Matrix.Rotation(a, 3, "Z") @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
        helix("choke wire", 0.0018, 1.0, 0.0003, 0.00032, mats["copper"], spot, loop, 14)


def _small_parts(mats, on, rot):
    """The crumbs: a hundred and some, each with its two ends of tin."""
    rng = np.random.default_rng(32)
    bodies, dark, ends, prints = [], [], [], []

    def crumb(px, py, up, w=0.0020, h=0.00125):
        size, ending = (h, w) if up else (w, h), 0.00042
        (dark if rng.random() < 0.42 else bodies).append(
            (px, py, size[0] * 0.96, size[1] * 0.96, 0.0, 0.00060)
        )
        for s in (-1, 1):
            off = s * (w / 2 - ending / 2)
            spot = (px, py + off, h, ending) if up else (px + off, py, ending, h)
            ends.append((*spot, 0.0, 0.00064))

    for k in range(14):
        crumb(0.0630 + k * 0.0031, 0.0315, True)
    for k in range(9):
        crumb(0.0600, 0.0420 + k * 0.0034, False)
        crumb(0.1060, 0.0425 + k * 0.0034, False)
    for k in range(10):
        crumb(0.1270 + k * 0.0030, 0.0368, True)
        crumb(0.1270 + k * 0.0030, 0.0718, True)
    for k in range(5):
        for px in (0.1675, 0.1905):
            crumb(px, 0.0190 + k * 0.0135, True)
            crumb(px, 0.0250 + k * 0.0135, True)
    for k in range(8):
        crumb(0.0440 + k * 0.0034, 0.0210 if k < 3 else 0.0240, True)
        crumb(0.0090 + (k % 4) * 0.0036, 0.0330 + (k // 4) * 0.0050, True)
    for k in range(6):
        crumb(0.0660 + k * 0.0042, 0.0870, False)
    # Rows of eight in one body, by the slot.
    for k in range(5):
        px = 0.0500 + k * 0.0150
        dark.append((px, 0.0125, 0.0100, 0.0030, 0.0, 0.0009))
        for j in range(8):
            for s in (-1, 1):
                ends.append(
                    (px + (j - 3.5) * 0.00125, 0.0125 + s * 0.0017, 0.0007, 0.0009, 0.0, 0.0004)
                )
    _blocks("crumb", bodies, mats["body"], on(0, 0), rot)
    _blocks("crumb", dark, mats["resistor"], on(0, 0), rot)
    _blocks("crumb end", ends, mats["tin"], on(0, 0), rot)
    # A frame of white ink round the big ones, and what each is called.
    for px, py, w in ((0.0830, 0.0560, 0.0430), (0.1400, 0.0540, 0.0338)):
        h = w / 2
        prints.append(
            [
                (px - h, py - h),
                (px + h, py - h),
                (px + h, py + h),
                (px - h + 0.003, py + h),
                (px - h, py + h - 0.003),
                (px - h, py - h),
            ]
        )
    _strips("silk", prints, 0.00022, 0.00005, mats["silk"], on(0, 0), rot)
    names = (("U1", 0.0640, 0.0800), ("U2", 0.1250, 0.0738), ("U3", 0.0150, 0.0290), ("Y1", 0.0245, 0.0420), ("C1", 0.0105, 0.0560),
             ("C2", 0.0105, 0.0690), ("J1", 0.0110, 0.0935), ("L1", 0.0370, 0.0785), ("C14", 0.1460, 0.0310), ("R47", 0.1080, 0.0320),
             ("RN1", 0.0500, 0.0160), ("RN3", 0.0800, 0.0160), ("RN5", 0.1100, 0.0160), ("U8", 0.1790, 0.0905), ("FAN", 0.0560, 0.0350))  # fmt: skip
    for word, px, py in names:
        text("silk", word, 0.0019, mats["silk"], on(px, py, 0.00005), rot)


# -- its end, its stand and its cable -------------------------------------------


def _port(mats, place, turn, socket=True):
    """Fifteen contacts in three rows, inside a D: facing what `turn` makes of
    +Z, with +X along it."""
    rot = turn.to_euler()

    def by(px, py, pz=0.0):
        return place + turn @ Vector((px, py, pz))

    def d(w, h, lean=0.0010):
        return [(-w / 2 + lean, -h / 2), (w / 2 - lean, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]

    outline_plate(
        "port flange",
        rounded(0.0308, 0.0125, 0.0014, 4),
        [],
        0.0010,
        mats["steel"],
        by(0, 0),
        rot,
        0.0002,
    )
    outline_plate(
        "port shell",
        d(0.0178, 0.0094),
        [d(0.0168, 0.0084)],
        0.0058,
        mats["steel"],
        by(0, 0, 0.0008),
        rot,
        0.0002,
    )
    face = 0.0052 if socket else 0.0014
    outline_plate(
        "port face", d(0.0166, 0.0082), [], face, mats["blue"], by(0, 0, 0.0008), rot, 0.0002
    )
    spots = [((k - 2) * 0.0023 + (0.0006 if row == 0 else -0.0006 if row == 2 else 0.0), (row - 1) * 0.0022)
             for row in range(3) for k in range(5)]  # fmt: skip
    if socket:
        _discs("port hole", spots, 0.00052, face + 0.00084, mats["resistor"], place, rot, 12)
    else:
        for px, py in spots:
            lathe(
                "port pin",
                [(0.00038, 0), (0.00038, 0.0032), (0.0002, 0.0036), (0, 0.0036)],
                mats["gold"],
                by(px, py, face + 0.0008),
                rot,
                10,
            )
    for s in (-1, 1):
        if socket:
            nut = [
                (0.0027 * math.cos(math.radians(60 * k)), 0.0027 * math.sin(math.radians(60 * k)))
                for k in range(6)
            ]
            outline_plate(
                "port nut",
                nut,
                [(0, 0, 0.0013)],
                0.0040,
                mats["steel"],
                by(s * 0.0125, 0, 0.0009),
                rot,
                0.0002,
            )


def _bracket(mats, on, turn):
    """The strip of steel that showed at the back of the computer, with its two
    ports: the picture came in by one and went out by the other."""
    # Flat against the board's end, looking away from it.
    aside = turn @ Matrix.Rotation(-math.pi / 2, 3, "Y") @ Matrix.Rotation(math.pi / 2, 3, "Z")
    stands = aside.to_euler()
    bottom, top = -0.0160, 0.1010
    plate = [
        (-0.0030, bottom),
        (0.0030, bottom),
        (0.0045, bottom + 0.008),
        (0.0150, bottom + 0.012),
        (0.0150, top),
        (-0.0040, top),
        (-0.0040, bottom + 0.010),
    ]
    # Its own X is out of the board and its Y up it.
    basis = Matrix(
        (turn @ Vector((0, 0, 1)), turn @ Vector((0, 1, 0)), turn @ Vector((-1, 0, 0)))
    ).transposed()
    if basis.determinant() < 0:
        plate = [(-px, py) for px, py in reversed(plate)]
        basis = Matrix(
            (turn @ Vector((0, 0, -1)), turn @ Vector((0, 1, 0)), turn @ Vector((-1, 0, 0)))
        ).transposed()
    stands = basis.to_euler()
    outline_plate("bracket", plate, [], 0.0010, mats["steel"], on(-0.0022, 0, 0), stands, 0.0002)
    box(
        "bracket lip",
        (0.0120, 0.0190, 0.0010),
        on(-0.0080, top, 0.0055),
        mats["steel"],
        0.0003,
        (turn @ Matrix.Rotation(-math.pi / 2, 3, "X")).to_euler(),
    )
    upright = basis @ Matrix.Rotation(math.pi / 2, 3, "Z")
    for py, word in ((0.0270, "ENTRA · IN"), (0.0700, "SALE · OUT")):
        _port(mats, on(-0.0032, py, 0.0066), upright)
        box(
            "port body",
            (0.0110, 0.0310, 0.0120),
            on(0.0050, py, 0.0006),
            mats["blue"],
            0.0006,
            turn.to_euler(),
        )
        text(
            "bracket word",
            word,
            0.0030,
            mats["resistor"],
            on(-0.00325, py + 0.0215, 0.0066),
            basis.to_euler(),
        )


def _stand(mats, on, foot):
    box("stand", (0.2080, 0.0900, 0.0090), foot + Vector((0.004, 0.012, 0)), mats["stand"], 0.0020)
    for px in (0.0250, 0.1980):
        low = on(px, 0.0, 0.0)
        box(
            "clamp",
            (0.0130, 0.0150, low.z - foot.z - 0.0030),
            (low.x, low.y + 0.0006, foot.z + 0.0080),
            mats["stand"],
            0.0014,
        )
        lip = on(px, 0.0020, 0.0030)
        box(
            "clamp lip",
            (0.0130, 0.0034, 0.0095),
            (lip.x, lip.y, low.z - 0.0050),
            mats["stand"],
            0.0010,
            (-LEAN, 0, 0),
        )
        high = on(px, 0.0520, -0.0030)
        base = Vector((px + low.x - px, foot.y + 0.0480, foot.z + 0.0085))
        way = high - base
        stay = rod("stay", 0.0021, way.length, (high + base) / 2, mats["steel"], "Z", 0.0005, 24)
        stay.rotation_euler = way.to_track_quat("Z", "Y").to_euler()


def _plug(mats, place, turn):
    """One end of the cable: a hood of grey plastic with its two screws."""

    def by(px, py, pz=0.0):
        return place + turn @ Vector((px, py, pz))

    rot = turn.to_euler()
    box("plug hood", (0.0330, 0.0145, 0.0260), by(0, 0, -0.0262), mats["beige"], 0.0030, rot)
    lathe("plug neck", [(0.0052, 0), (0.0056, 0.0020), (0.0050, 0.0040), (0.0054, 0.0060), (0.0048, 0.0080), (0.0052, 0.0100), (0.0060, 0.0130), (0, 0.0130)],
          mats["beige"], by(0, 0, -0.0385), rot, 40)  # fmt: skip
    for s in (-1, 1):
        lathe("plug screw", [(0, 0), (0.0026, 0), (0.0029, 0.0006), (0.0029, 0.0090), (0.0024, 0.0098), (0.0013, 0.0100), (0.0013, 0.0370), (0, 0.0376)],
              mats["alloy"], by(s * 0.0125, 0, -0.0330), rot, 24)  # fmt: skip
    _port(mats, place, turn, socket=False)


def _cable(mats, here):
    """The one that brought the picture of the other card."""
    ends = []
    for place, aim in (
        (here(-0.020, -0.112, 0.0082), (0.97, -0.22, 0.0)),
        (here(0.106, -0.094, 0.0082), (0.90, -0.44, 0.0)),
    ):
        ahead = Vector(aim).normalized()
        across = Vector((0, 0, 1)).cross(ahead)
        turn = Matrix((across, Vector((0, 0, 1)) * -1, ahead)).transposed()
        if turn.determinant() < 0:
            turn = Matrix((across, Vector((0, 0, 1)), ahead)).transposed()
        _plug(mats, place, turn)
        ends.append((place - ahead * 0.0370, ahead))
    (a, way_a), (b, way_b) = ends
    points = [a, a - way_a * 0.022 + Vector((0, 0, -0.0020)), here(-0.112, -0.094, 0.0034), here(-0.140, -0.072, 0.0034),
              here(-0.142, -0.046, 0.0034), here(-0.118, -0.040, 0.0040), here(-0.090, -0.062, 0.0046), here(-0.020, -0.078, 0.0034),
              here(0.022, -0.080, 0.0034), b - way_b * 0.020 + Vector((0, 0, -0.0020)), b]  # fmt: skip
    tube("picture cable", points, 0.0031, mats["beige"], 14)
