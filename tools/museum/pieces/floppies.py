"""The floppy discs: 20 cm, 13 and 9, in a fan on a sloping board; the biggest
one half out of its sleeve, and a small one on its face, to see its steel hub.
From 1971 to 1995."""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, lathe, material, smooth, text

from pieces.parts import outline_plate, rounded, screw
from pieces.writing import underlined, written

SHOT = dict(
    cam=((0.050, -0.630, 1.330), (-0.004, 0.018, 0.936), 43),
    focus=(0.0, -0.020, 0.925),
    stop=13.0,
    torch=((-0.480, -0.640, 1.480), (-0.005, 0.0, 0.930), 48, 26, 60),
    spill=0.12,
    moon=2.0,
    exposure=1.10,
    board=(0.030, 0.026, 0.022),
)

SLOPE = math.radians(33)
BOARD = (0.530, 0.340, 0.016)


def _vinyl(name, tone=(0.0135, 0.0135, 0.0150)):
    """Black plastic, soft, with a leather grain so fine it only takes the
    shine away, and white where it has been bent."""
    g = surfaces.Graph(name)
    grain = g.noise(0.00055, 3.0, 0.6)
    marks = g.scan("Scratches003", "Opacity", wide=0.26)
    handled = g.scan("Fingerprints002", "Opacity", offset=(0.23, 0.41, 0.1))
    colour = g.blend(g.times(marks, 0.35), tone, tuple(c * 5 for c in tone))
    colour = g.blend(g.times(g.edges(0.0022), 0.35), colour, (0.075, 0.075, 0.078))
    rough = g.plus(g.plus(0.36, g.times(grain, 0.12)), g.times(handled, 0.18))
    normal = g.bump(grain, 0.000022, g.bump(g.noise(0.050, 2.0), 0.0010))
    shader = g.principled(
        base_color=colour, roughness=rough, normal=normal, specular_ior_level=0.28
    )
    return g.done(g.dusted(shader, 0.12))


def _magnetic():
    """What it is all for: a skin of oxide, dark and polished by the heads."""
    g = surfaces.Graph("magnetic")
    own = g.node("TexCoord").outputs["Object"]
    far = g.node("VectorMath", operation="LENGTH")
    g.put(far.inputs[0], own)
    rings = g.node("CombineXYZ")
    g.put(rings.inputs[0], far.outputs["Value"])
    fine = g.noise(0.0005, 4.0, 0.7, rings.outputs[0])
    shader = g.principled(
        base_color=g.blend(fine, (0.040, 0.025, 0.017), (0.075, 0.047, 0.032)),
        roughness=g.plus(0.14, g.times(fine, 0.10)),
        anisotropic=0.5,
        tangent=g.node("Tangent", direction_type="RADIAL", axis="Z").outputs[0],
        normal=g.bump(g.noise(0.030, 2.0), 0.0003),
    )
    return g.done(shader)


def _shell(name, tone):
    """Hard plastic from a mould, grained."""
    g = surfaces.Graph(name)
    grain = g.noise(0.00034, 2.0, 0.6)
    marks = g.scan("Scratches003", "Opacity", wide=0.20)
    colour = g.blend(g.times(marks, 0.25), tone, tuple(min(c * 2.2, 0.8) for c in tone))
    colour = g.blend(g.times(g.corners(0.003), 0.45), colour, tuple(c * 0.25 for c in tone))
    normal = g.bump(grain, 0.000030)
    return g.done(
        g.dusted(g.principled(base_color=colour, roughness=0.42, normal=normal, ior=1.5), 0.25)
    )


def materials():
    return {
        "vinyl": _vinyl("jacket"),
        "vinyl 2": _vinyl("small jacket", (0.0170, 0.0165, 0.0180)),
        "magnetic": _magnetic(),
        "blue": _shell("blue shell", (0.030, 0.070, 0.165)),
        "rail": _shell("rubbed shell", (0.016, 0.040, 0.100)),
        "grey": _shell("grey shell", (0.235, 0.225, 0.195)),
        "shutter": surfaces.brushed_aluminium("shutter", 0.10),
        "hub": surfaces.valve_metal("hub steel", (0.56, 0.56, 0.57), 1.0, 0.24),
        "ring": material("hub ring", (0.55, 0.53, 0.47), 0.35),
        "sleeve": surfaces.old_paper("sleeve", (0.74, 0.71, 0.62)),
        "label": surfaces.old_paper("floppy label", (0.80, 0.77, 0.68)),
        "print": material("sleeve print", (0.055, 0.115, 0.190), 0.7),
        "red print": material("red print", (0.460, 0.052, 0.034), 0.7),
        "ink": material("floppy ink", (0.018, 0.026, 0.110), 0.45),
        "pencil": material("floppy pencil", (0.060, 0.060, 0.064), 0.38),
        "white": material("white print", (0.70, 0.68, 0.62), 0.6),
        "wood": surfaces.varnished_wood("floppy wood", dark=0.50, dust=0.16),
        "cloth": surfaces.lining("floppy cloth", (0.050, 0.060, 0.058)),
        "brass": surfaces.brass("floppy brass", 0.20),
        "dark": material("floppy inside", (0.010, 0.010, 0.011), 0.7),
    }


class Sheet:
    """A place on the sloping board, turned as one leaves things on it:
    `on(across, up, out)` is a point of it."""

    def __init__(self, origin, slope, middle, spin, out=0.0):
        self.turn = slope @ Matrix.Rotation(math.radians(spin), 3, "Z")
        self.origin = origin + slope @ Vector((*middle, out))
        self.rot = self.turn.to_euler()

    def on(self, px, py, out=0.0):
        return self.origin + self.turn @ Vector((px, py, out))


def build(at):
    mats = materials()
    rng = np.random.default_rng(1971)
    slope = Matrix.Rotation(SLOPE, 3, "X")
    wide, deep, thick = BOARD
    low = Vector(at) + Vector((0, -deep / 2 * math.cos(SLOPE), 0.0100))
    origin = low + slope @ Vector((0, deep / 2, thick))

    def sheet(px, py, spin, out=0.0):
        return Sheet(origin, slope, (px, py), spin, out)

    _easel(mats, at, origin, slope)
    _eight(mats, sheet, rng)
    _five(mats, sheet(0.036, -0.018, -5, 0.0040), rng)
    three(mats, sheet(0.150, -0.058, -16, 0.0034), rng, "blue")
    _three_back(mats, sheet(0.198, 0.070, 8, 0.0002))


def _easel(mats, at, origin, slope):
    wide, deep, thick = BOARD
    rot = slope.to_euler()
    down = origin + slope @ Vector((0, 0, -thick))
    box("board", (wide, deep, thick - 0.0014), down, mats["wood"], 0.0040, rot)
    box(
        "cloth",
        (wide - 0.024, deep - 0.024, 0.0014),
        origin + slope @ Vector((0, 0, -0.0014)),
        mats["cloth"],
        0.0004,
        rot,
    )
    ledge = origin + slope @ Vector((0, -deep / 2 + 0.0030, -0.0010))
    box("ledge", (wide - 0.004, 0.0100, 0.0110), ledge, mats["wood"], 0.0030, rot)
    for side in (-1, 1):
        px = side * (wide / 2 - 0.050)
        top = origin + slope @ Vector((px, deep / 2 - 0.050, -thick))
        tall = top.z - at[2]
        verts = [(-0.007, 0, 0), (0.007, 0, 0), (0.007, -0.120, 0), (-0.007, -0.120, 0),
                 (-0.007, 0, tall), (0.007, 0, tall), (0.007, -0.120, tall - 0.120 * math.tan(SLOPE)),
                 (-0.007, -0.120, tall - 0.120 * math.tan(SLOPE))]  # fmt: skip
        faces = [(0, 1, 2, 3), (7, 6, 5, 4), (1, 0, 4, 5), (2, 1, 5, 6), (3, 2, 6, 7), (0, 3, 7, 4)]
        add(
            "prop",
            smooth(_mesh("prop", verts, faces)),
            mats["wood"],
            (top.x, top.y, at[2]),
            bevel=0.002,
        )
        screw(mats["brass"], origin + slope @ Vector((side * (wide / 2 - 0.010), -deep / 2 + 0.0030, 0.0100)), 0.0024,
              slope @ Vector((0, 0, 1)), spin=side)  # fmt: skip


def _slot(x, low, high, wide, steps=10):
    """A window with round ends, along Y."""
    r = wide / 2
    top = [
        (x + r * math.cos(math.pi * k / steps), high - r + r * math.sin(math.pi * k / steps))
        for k in range(steps + 1)
    ]
    under = [
        (x - r * math.cos(math.pi * k / steps), low + r - r * math.sin(math.pi * k / steps))
        for k in range(steps + 1)
    ]
    return top + under


def _jacket(mats, place, side, thick, hub, slot, index, mat, notches=()):
    """The envelope of plastic with its windows, what turns inside, and the
    three flaps glued over its back edge that show at the rim."""
    r = side / 2
    outline = rounded(side, side, 0.0022, 5)
    cut = []
    for px, py in outline:
        cut.append((px, py))
    for px, py, half in notches:
        at = min(range(len(cut)), key=lambda k: (cut[k][0] - px) ** 2 + (cut[k][1] - py) ** 2)
        way = 1 if px > 0 else -1
        bite = [
            (px, py - half),
            (px - way * half, py - half),
            (px - way * half, py + half),
            (px, py + half),
        ]
        after = at + 1 if abs(cut[at][0] - px) < 1e-6 and cut[at][1] < py else at
        cut[after:after] = bite if way > 0 else list(reversed(bite))
    holes = [(0, 0, hub), _slot(0, *slot), (*index, 0.0030)]
    outline_plate("jacket", cut, holes, thick, mats[mat], place.on(0, 0), place.rot, 0.00042)
    # It bulges a little: the middle of the disc shows between its two faces.
    disc = [(r - 0.0016, thick * 0.42), (r - 0.0016, thick * 0.58), (hub * 0.52, thick * 0.58)]
    lathe("magnetic", disc, mats["magnetic"], place.on(0, 0), place.rot, 256)
    lathe(
        "under",
        [(hub * 0.52, 0.0001), (hub + 0.003, 0.0001)],
        mats["dark"],
        place.on(0, 0),
        place.rot,
        64,
    )


def _label(mats, place, px, py, wide, high, out, rows=0, head=None):
    """A sticker, with its lines printed and one of its corners lifting."""
    outline_plate("label", rounded(wide, high, 0.0016, 4), [], 0.00016, mats["label"], place.on(px, py, out),
                  place.rot, 0.00004)  # fmt: skip
    for k in range(rows):
        up = py + high / 2 - high * 0.44 - k * high * 0.22
        box(
            "rule",
            (wide - 0.008, 0.00022, 0.00002),
            place.on(px, up, out + 0.00016),
            mats["print"],
            0.0,
            place.rot,
        )
    if head:
        band = high * 0.20
        box("band", (wide - 0.0030, band, 0.00002), place.on(px, py + high / 2 - band / 2 - 0.0015, out + 0.00016),
            mats[head], 0.0, place.rot)  # fmt: skip


def _eight(mats, sheet, rng):
    side, thick = 0.2032, 0.0017
    place = sheet(-0.126, 0.040, 7, 0.0006)
    _jacket(mats, place, side, thick, 0.0190, (-0.0890, -0.0510, 0.0125), (0.0265, -0.0265), "vinyl",
            ((side / 2, -0.060, 0.0032),))  # fmt: skip
    _label(mats, place, -0.050, 0.0760, 0.086, 0.038, thick, 2, "red print")
    out = thick + 0.00034

    def on(px, py):
        return place.on(px, py, out)

    text("maker", "SLX  ·  DISCO FLEXIBLE  ·  FLEXIBLE DISK  8″", 0.0036, mats["white"],
         place.on(-0.050, 0.0898, thick + 0.0002), place.rot)  # fmt: skip
    written("COPIA 3", 0.0105, mats["ink"], on, (-0.0880, 0.0708), rng, 0.00044)
    written("12-5-71", 0.0070, mats["ink"], on, (-0.0540, 0.0606), rng, 0.00036)
    # Its sleeve, that it is coming out of: two leaves of paper with a bite
    # for the thumb, and on it what one mustn't do.
    cover = sheet(-0.126, 0.040, 7, 0.0)
    down = -0.0560
    w, h = side + 0.0050, 0.1400
    low = down - h / 2 + 0.0220
    back = rounded(w, h + 0.006, 0.0014, 4)
    outline_plate(
        "sleeve back",
        back,
        [],
        0.00016,
        mats["sleeve"],
        cover.on(0, low + 0.003, 0.0002),
        cover.rot,
        0.00004,
    )
    front = [(px, py) for px, py in rounded(w, h, 0.0014, 4)]
    bite = [
        (0.0190 * math.cos(math.pi * k / 20), h / 2 - 0.0190 * math.sin(math.pi * k / 20) * 0.72)
        for k in range(21)
    ]
    turn = next(k for k, (px, py) in enumerate(front) if px < 0 and py > h / 2 - 0.0015)
    front[turn:turn] = bite
    face = 0.0006 + thick + 0.0007
    leaf = outline_plate(
        "sleeve front",
        front,
        [],
        0.00016,
        mats["sleeve"],
        cover.on(0, low, face),
        cover.rot,
        0.00004,
    )
    leaf.name = "sleeve front"
    for edge in (-1, 1):
        size = (0.0010, h - 0.004, face)
        box(
            "sleeve edge",
            size,
            cover.on(edge * (w / 2 - 0.0008), low, 0.0002),
            mats["sleeve"],
            0.0004,
            cover.rot,
        )
    _dont(mats, cover, low, face + 0.00017)


def _dont(mats, place, low, out):
    """Five small drawings: what a disc can't stand. Lines and circles."""
    size = 0.0205

    def line(cx, a, b, thick=0.0007, mat="print", up=0.0):
        (ax, ay), (bx, by) = a, b
        long, angle = math.hypot(bx - ax, by - ay), math.atan2(by - ay, bx - ax)
        middle = place.on(cx + (ax + bx) / 2 * size, low + 0.004 + (ay + by) / 2 * size, out + up)
        rot = (place.turn @ Matrix.Rotation(angle, 3, "Z")).to_euler()
        box("line", (long * size + thick * 0.6, thick, 0.00002), middle, mats[mat], 0.0, rot)

    def path(cx, points, **how):
        for a, b in zip(points, points[1:]):
            line(cx, a, b, **how)

    def round_(cx, x, y, r, first=0, last=360, **how):
        steps = max(int((last - first) / 24), 4)
        angles = [math.radians(first + (last - first) * k / steps) for k in range(steps + 1)]
        path(cx, [(x + r * math.cos(a), y + r * math.sin(a)) for a in angles], **how)

    for k in range(5):
        cx = -0.0780 + k * 0.0390
        path(
            cx,
            [(-0.62, -0.62), (0.62, -0.62), (0.62, 0.62), (-0.62, 0.62), (-0.62, -0.62)],
            thick=0.0009,
        )
        if k == 0:
            # Fingers on it.
            path(cx, [(-0.40, -0.45), (0.15, -0.45), (0.15, 0.15), (-0.40, 0.15), (-0.40, -0.45)])
            path(cx, [(0.48, 0.52), (0.02, 0.10), (0.10, 0.02), (0.50, 0.36)])
        elif k == 1:
            # Bending it.
            path(
                cx,
                [(-0.45, -0.25), (-0.20, 0.10), (0.0, 0.20), (0.20, 0.10), (0.45, -0.25)],
                thick=0.0011,
            )
            path(cx, [(-0.45, 0.10), (-0.42, -0.12), (-0.28, 0.0)])
            path(cx, [(0.45, 0.10), (0.42, -0.12), (0.28, 0.0)])
        elif k == 2:
            # A magnet.
            round_(cx, 0.0, 0.05, 0.30, 0, 180, thick=0.0022)
            path(cx, [(-0.30, 0.05), (-0.30, -0.30)], thick=0.0022)
            path(cx, [(0.30, 0.05), (0.30, -0.30)], thick=0.0022)
        elif k == 3:
            # The sun, and how hot it can be.
            round_(cx, 0.0, 0.0, 0.20)
            for ray in range(8):
                a = math.pi / 4 * ray
                path(
                    cx,
                    [
                        (0.28 * math.cos(a), 0.28 * math.sin(a)),
                        (0.44 * math.cos(a), 0.44 * math.sin(a)),
                    ],
                )
        else:
            # And back in its sleeve.
            path(cx, [(-0.35, 0.20), (-0.35, -0.45), (0.35, -0.45), (0.35, 0.20)])
            path(cx, [(0.0, 0.50), (0.0, -0.10)])
            path(cx, [(-0.14, 0.06), (0.0, -0.10), (0.14, 0.06)])
        if k < 4:
            path(cx, [(-0.62, -0.62), (0.62, 0.62)], thick=0.0009, mat="red print", up=0.00002)
    for body, tall, up in (
        ("TRÁTALO CON CARIÑO", 0.0052, -0.0240),
        ("HANDLE WITH CARE", 0.0040, -0.0320),
    ):
        text("care", body, tall, mats["print"], place.on(0, low + up, out), place.rot)


def _five(mats, place, rng):
    side, thick = 0.1334, 0.0015
    _jacket(mats, place, side, thick, 0.0143, (-0.0620, -0.0300, 0.0125), (0.0200, -0.0160), "vinyl 2",
            ((side / 2, 0.0380, 0.0032),))  # fmt: skip
    ring = [(0.0218, 0.00001), (0.0144, 0.00001)]
    lathe("ring", ring, mats["ring"], place.on(0, 0, thick * 0.60), place.rot, 96)
    _label(mats, place, -0.0220, 0.0470, 0.0720, 0.0300, thick, 2, "print")
    out = thick + 0.00032

    def on(px, py):
        return place.on(px, py, out)

    text(
        "maker",
        "SLX 5¼  ·  2 CARAS  ·  2 SIDES",
        0.0033,
        mats["white"],
        place.on(-0.0220, 0.0575, thick + 0.0002),
        place.rot,
    )
    end = written("JUEGOS", 0.0088, mats["ink"], on, (-0.0530, 0.0430), rng, 0.00040)
    underlined(end + 0.0530, mats["ink"], on, (-0.0530, 0.0412), rng, 0.00034)
    written("1984", 0.0066, mats["pencil"], on, (-0.0130, 0.0342), rng, 0.00030)


def three(mats, place, rng, tone, says=("RONDA", "DISCO 1/3", "1995")):
    """The hard one: 90 by 94 mm, its sliding door shut."""
    wide, high, thick = 0.0900, 0.0940, 0.0033
    outline = rounded(wide, high, 0.0022, 5)
    # One corner is cut, for it to go in only one way.
    outline = [p for p in outline if not (p[0] > wide / 2 - 0.004 and p[1] < -high / 2 + 0.004)]
    corner = next(k for k, p in enumerate(outline) if p[0] > 0 and p[1] > 0)
    outline[corner:corner] = [(wide / 2 - 0.0050, -high / 2), (wide / 2, -high / 2 + 0.0050)]
    square = [(-0.0420, 0.0400), (-0.0380, 0.0400), (-0.0380, 0.0440), (-0.0420, 0.0440)]
    other = [(-px, py) for px, py in reversed(square)]
    outline_plate(
        "shell", outline, [square, other], thick, mats[tone], place.on(0, 0), place.rot, 0.0005
    )
    box(
        "tab",
        (0.0038, 0.0038, 0.0014),
        place.on(-0.0400, 0.0398, 0.0006),
        mats[tone],
        0.0002,
        place.rot,
    )
    # The hollow of its label, and the paper.
    box(
        "label", (0.0700, 0.0540, 0.0001), place.on(0, 0.0195, thick), mats["label"], 0.0, place.rot
    )
    box(
        "band",
        (0.0700, 0.0060, 0.00004),
        place.on(0, 0.0435, thick + 0.0001),
        mats["print"],
        0.0,
        place.rot,
    )
    text(
        "maker",
        "SLX  ·  1,44 MB",
        0.0036,
        mats["white"],
        place.on(0, 0.0435, thick + 0.0002),
        place.rot,
    )
    for k in range(4):
        box("rule", (0.0640, 0.0002, 0.00002), place.on(0, 0.0290 - k * 0.0098, thick + 0.0001), mats["print"], 0.0,
            place.rot)  # fmt: skip

    def on(px, py):
        return place.on(px, py, thick + 0.00030)

    end = written(says[0], 0.0096, mats["ink"], on, (-0.0300, 0.0296), rng, 0.00042)
    underlined(end + 0.0290, mats["ink"], on, (-0.0300, 0.0276), rng, 0.00034)
    written(says[1], 0.0068, mats["ink"], on, (-0.0300, 0.0100), rng, 0.00034)
    written(says[2], 0.0060, mats["pencil"], on, (0.0080, 0.0002), rng, 0.00027)
    # The steel door over its window, with the hole that shows it when it slides.
    door = [(-0.0240, -0.0465), (0.0130, -0.0465), (0.0130, -0.0170), (-0.0240, -0.0170)]
    slit = [(0.0010, -0.0425), (0.0095, -0.0425), (0.0095, -0.0195), (0.0010, -0.0195)]
    outline_plate(
        "door",
        door,
        [slit],
        0.00030,
        mats["shutter"],
        place.on(0, 0, thick - 0.00002),
        place.rot,
        0.00008,
    )
    box(
        "through",
        (0.0084, 0.0229, 0.00004),
        place.on(0.00525, -0.0310, thick),
        mats[tone],
        0.0,
        place.rot,
    )
    box(
        "rail",
        (0.0520, 0.0304, 0.00012),
        place.on(0.0060, -0.0318, thick - 0.00004),
        mats["rail"],
        0.0,
        place.rot,
    )
    arrow = [
        place.on(px, py, thick + 0.00003)
        for px, py in ((-0.0330, -0.0400), (-0.0300, -0.0400), (-0.0315, -0.0440))
    ]
    add("arrow", _mesh("arrow", arrow, [(2, 1, 0)]), mats["white"])


def _three_back(mats, place):
    """The same from behind: its hub of steel, that the motor holds by."""
    wide, high, thick = 0.0900, 0.0940, 0.0033
    outline = rounded(wide, high, 0.0022, 5)
    round_hole = (0.0, 0.0010, 0.0128)
    outline_plate(
        "shell", outline, [round_hole], thick, mats["grey"], place.on(0, 0), place.rot, 0.0005
    )
    hub = [
        (0.0, 0.0020),
        (0.0105, 0.0020),
        (0.0118, 0.0024),
        (0.0122, 0.0028),
        (0.0118, 0.0031),
        (0.0100, 0.0030),
    ]
    del hub
    middle = place.on(0, 0.0010)
    plate = [(0.0121, 0.0018), (0.0121, 0.0024), (0.0112, 0.0030), (0.0, 0.0030)]
    lathe("hub", plate, mats["hub"], middle, place.rot, 96)
    s = 0.0021
    box(
        "spindle hole",
        (2 * s, 2 * s, 0.00006),
        place.on(0, 0.0010, 0.0030),
        mats["dark"],
        0.0,
        place.rot,
    )
    box("drive hole", (0.0042, 0.0072, 0.00006), place.on(0.0066, -0.0006, 0.0030), mats["dark"], 0.0,
        (place.turn @ Matrix.Rotation(math.radians(-14), 3, "Z")).to_euler())  # fmt: skip
    door = [(-0.0130, -0.0465), (0.0240, -0.0465), (0.0240, -0.0170), (-0.0130, -0.0170)]
    slit = [(-0.0095, -0.0425), (-0.0010, -0.0425), (-0.0010, -0.0195), (-0.0095, -0.0195)]
    outline_plate(
        "door",
        door,
        [slit],
        0.00030,
        mats["shutter"],
        place.on(0, 0, thick - 0.00002),
        place.rot,
        0.00008,
    )
    box(
        "through",
        (0.0084, 0.0229, 0.00004),
        place.on(-0.00525, -0.0310, thick),
        mats["grey"],
        0.0,
        place.rot,
    )
    for px in (-0.0385, 0.0385):
        box(
            "notch",
            (0.0040, 0.0040, 0.00006),
            place.on(px, 0.0400, thick),
            mats["dark"],
            0.0,
            place.rot,
        )
    box(
        "ridge",
        (0.0660, 0.0008, 0.00025),
        place.on(0, 0.0300, thick),
        mats["grey"],
        0.0002,
        place.rot,
    )
