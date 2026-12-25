"""The paper tape: a reader that looks at its holes with a lamp, and the tape
folded in zigzag on both sides of it. What it says, over and over, is SILUX, in
the five-hole code of the teleprinters. Around 1944."""

import math

import bpy
import surfaces
from mathutils import Vector
from shapes import _mesh, add, box, emission, lamp, lathe, material, rod, text, tube

from pieces.parts import MAKER, Facing, gear, helix, outline_plate, rounded, screw, turned

SHOT = dict(
    cam=((0.090, -0.610, 1.260), (0.010, -0.004, 0.928), 43.5),
    focus=(0.010, -0.055, 0.955),
    stop=12.0,
    torch=((-0.460, -0.600, 1.420), (0.000, 0.0, 0.930), 40, 25, 60),
    spill=0.11,
    moon=2.0,
    exposure=1.35,
    board=(0.040, 0.020, 0.018),
)

# The tape, in metres, as the teleprinters' is: eleven sixteenths of an inch
# wide, a row every tenth, and the small holes that a wheel pulls it by between
# the second track and the third.
WIDE, PITCH, HOLE, PULL = 0.01746, 0.00254, 0.00092, 0.00059
TRACKS = (0.00254 * 2.5, 0.00254 * 1.5, -0.00254 * 0.5, -0.00254 * 1.5, -0.00254 * 2.5)
FEED = 0.00254 * 0.5
# International alphabet number 2: which of the five are punched.
CODE = {"S": "10100", "I": "01100", "L": "01001", "U": "11100", "X": "10111", " ": "00100"}
SAYS = "SILUX "

DECK = 0.1000
HEAD_X = 0.018


def materials():
    return {
        "paper": _paper(),
        "enamel": surfaces.painted_metal(
            "reader enamel", (0.045, 0.060, 0.062), wear=0.50, dust=0.35
        ),
        "deck": surfaces.brushed_aluminium("reader deck", 0.25),
        "steel": surfaces.valve_metal("reader steel", (0.52, 0.52, 0.53), 1.0, 0.18),
        "dark steel": surfaces.valve_metal("reader dark steel", (0.14, 0.14, 0.145), 1.0, 0.32),
        "brass": surfaces.brass("reader brass", 0.25),
        "bakelite": surfaces.bakelite("reader bakelite", dust=0.28, touched=0.8),
        "rubber": material("reader rubber", (0.016, 0.015, 0.015), 0.72),
        "light": emission("reader light", (1.0, 0.72, 0.40), 26.0),
        "lit": emission("reader pilot", (1.0, 0.30, 0.045), 2.6),
        "unlit": surfaces.bakelite("reader pilot off", (0.110, 0.030, 0.010), 0.15, 0.1),
        "white": material("reader print", (0.66, 0.62, 0.52), 0.6),
        "ink": material("reader ink", (0.03, 0.022, 0.018), 0.6),
        "cloth": surfaces.braided_cloth("reader cable"),
    }


def _paper():
    """Oiled paper, a little yellow: the light goes some way through it."""
    g = surfaces.Graph("tape paper")
    fibre = g.noise(0.0009, 4.0, 0.7)
    stain = g.noise(0.040, 4.0)
    tone = g.blend(stain, (0.66, 0.53, 0.33), (0.78, 0.66, 0.45))
    tone = g.blend(g.times(fibre, 0.25), tone, (0.52, 0.40, 0.23))
    front = g.principled(base_color=tone, roughness=0.62, normal=g.bump(fibre, 0.000012))
    through = g.node("BsdfTranslucent")
    g.put(through.inputs["Color"], (0.70, 0.50, 0.26))
    return g.done(g.layer(0.22, front, through.outputs[0]))


def build(at):
    mats = materials()
    x, y, z = at
    with Facing((x, y, z), math.radians(-5)):

        def here(px, py, pz=0.0):
            return Vector((x + px, y + py, z + pz))

        _reader(mats, here)
        _tape(mats, here)


class Path:
    """Where the tape goes, seen from in front: points along and up, joined by
    a smooth line, and what is so many metres along it."""

    def __init__(self, points):
        fine = []
        padded = [points[0], *points, points[-1]]
        for a, b, c, d in zip(padded, padded[1:], padded[2:], padded[3:]):
            for k in range(24):
                t = k / 24
                fine.append(
                    tuple(
                        0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t
                               + (3 * q - p - 3 * r + s) * t**3)
                        for p, q, r, s in zip(a, b, c, d)
                    )
                )  # fmt: skip
        fine.append(tuple(points[-1]))
        self.points, self.far = fine, [0.0]
        for a, b in zip(fine, fine[1:]):
            self.far.append(self.far[-1] + math.dist(a, b))
        self.last = 0

    def at(self, far):
        """Asked for in order, so it only looks forward."""
        if self.far[self.last] > far:
            self.last = 0
        while self.last < len(self.far) - 2 and self.far[self.last + 1] < far:
            self.last += 1
        k = self.last
        long = self.far[k + 1] - self.far[k]
        t = (far - self.far[k]) / long if long else 0.0
        a, b = self.points[k], self.points[k + 1]
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _row(punched):
    """One row of the tape, flat: its holes, already cut in triangles. Its two
    ends are only their corners, to sew it to the next."""
    holes = [(0.0, FEED, PULL)]
    holes += [(0.0, y, HOLE) for y, one in zip(TRACKS, punched) if one == "1"]
    curve = bpy.data.curves.new("row", "CURVE")
    curve.dimensions, curve.fill_mode = "2D", "BOTH"
    half, edge = PITCH / 2, WIDE / 2
    loops = [[(-half, -edge), (half, -edge), (half, edge), (-half, edge)]]
    for x, y, r in holes:
        loops.append(
            [
                (x + r * math.cos(math.pi * k / 12), y - r * math.sin(math.pi * k / 12))
                for k in range(24)
            ]
        )
    for loop in loops:
        line = curve.splines.new("POLY")
        line.points.add(len(loop) - 1)
        for point, (x, y) in zip(line.points, loop):
            point.co = (x, y, 0, 1)
        line.use_cyclic_u = True
    flat = bpy.data.objects.new("row", curve)
    mesh = bpy.data.meshes.new_from_object(flat)
    found = ([tuple(v.co)[:2] for v in mesh.vertices], [tuple(f.vertices) for f in mesh.polygons])
    bpy.data.objects.remove(flat)
    bpy.data.curves.remove(curve)
    return found


def _zigzag(start, count, long, rise, lean, loose):
    """Folds one over another, from the lowest: the higher, the looser."""
    x, z = start
    points = []
    for k in range(count):
        up = z + rise * k + loose * (k / count) ** 3
        off = lean * math.sin(k * 1.9)
        side = 1 if k % 2 else -1
        belly = 0.0010 + loose * 0.55 * (k / count) ** 2
        points += [
            (x + off - side * long / 2, up + rise * 0.30),
            (x + off - side * long * 0.38, up + belly * 0.7),
            (x + off, up + belly),
            (x + off + side * long * 0.38, up + belly * 0.8),
            (x + off + side * long / 2, up + rise * 0.55),
        ]
    return points


def _tape(mats, here):
    left = _zigzag((-0.226, 0.0016), 18, 0.122, 0.0017, 0.0022, 0.012)
    right = _zigzag((0.228, 0.0016), 14, 0.118, 0.0017, 0.0030, 0.016)
    deck = DECK + 0.0009
    points = [*left, (-0.222, 0.0740), (-0.192, 0.1090), (-0.156, 0.1230), (-0.128, 0.1140),
              (-0.112, deck + 0.0006), (-0.085, deck), (-0.040, deck), (0.0, deck), (0.040, deck), (0.085, deck),
              (0.112, deck + 0.0008), (0.130, 0.1130), (0.156, 0.1210), (0.184, 0.1050), (0.196, 0.0760),
              *reversed(right)]  # fmt: skip
    path = Path(points)
    total = path.far[-1]
    rows = int(total / PITCH)
    # The S goes right under the lamp.
    under = min(
        range(len(path.points)),
        key=lambda k: abs(path.points[k][0] - HEAD_X) + abs(path.points[k][1] - deck) * 4,
    )
    lit = round(path.far[under] / PITCH - 0.5)
    kinds = {code: _row(code) for code in CODE.values()}
    verts, faces = [], []
    for row in range(rows):
        letter = SAYS[(row - lit) % len(SAYS)]
        cell, cuts = kinds[CODE[letter]]
        base = len(verts)
        for u, v in cell:
            px, pz = path.at(max((row + 0.5) * PITCH + u, 0.0))
            verts.append(here(px, v - 0.034, pz))
        faces += [tuple(base + k for k in face) for face in cuts]
    mesh = _mesh("tape", verts, faces)
    mesh.shade_smooth()
    tape = add("tape", mesh, mats["paper"])
    weld = tape.modifiers.new("Weld", "WELD")
    weld.merge_threshold = 0.00004
    tape.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.00010
    edges = tape.modifiers.new("Edges", "EDGE_SPLIT")
    edges.split_angle = math.radians(45)


def _reader(mats, here):
    wide, deep = 0.236, 0.150
    box("body", (wide, deep, DECK - 0.012), here(0, 0, 0.0080), mats["enamel"], 0.0070)
    box("plinth", (wide - 0.012, deep - 0.012, 0.0070), here(0, 0, 0.0020), mats["rubber"], 0.0010)
    # The deck, with a slot where the lamp shines through and one for the
    # wheel; two guides keep the tape between them.
    y = -0.034
    slot = [(HEAD_X - 0.0055, y - 0.0078), (HEAD_X + 0.0055, y - 0.0078), (HEAD_X + 0.0055, y + 0.0078),
            (HEAD_X - 0.0055, y + 0.0078)]  # fmt: skip
    teeth = [(-0.052, y + FEED - 0.0013), (-0.026, y + FEED - 0.0013), (-0.026, y + FEED + 0.0013),
             (-0.052, y + FEED + 0.0013)]  # fmt: skip
    outline_plate("deck", rounded(wide - 0.010, deep - 0.010, 0.006), [slot, teeth], 0.0040, mats["deck"],
                  here(0, 0, DECK - 0.0040), bevel=0.0006)  # fmt: skip
    for px in (-0.106, 0.106):
        for py in (-0.063, 0.063):
            screw(mats["dark steel"], here(px, py, DECK), 0.0034, spin=px * 40 + py * 60)
    for side in (-1, 1):
        box(
            "guide",
            (0.196, 0.0040, 0.0044),
            here(0, y + side * (WIDE / 2 + 0.0024), DECK),
            mats["steel"],
            0.0007,
        )
        for px in (-0.088, 0.088):
            screw(
                mats["steel"],
                here(px, y + side * (WIDE / 2 + 0.0024), DECK + 0.0044),
                0.0014,
                spin=px * 90,
            )
    box("light", (0.0100, 0.0146, 0.0006), here(HEAD_X, y, DECK - 0.0060), mats["light"], 0.0)
    _head(mats, here, y)
    _wheel(mats, here, y)
    for side in (-1, 1):
        _roller(mats, here(side * 0.1330, y, DECK + 0.0010))
    _front(mats, here, deep)
    _motor(mats, here)


def _head(mats, here, y):
    """Five cells that look at the light through the holes, on an arm that
    lifts to put the tape in."""
    back = y + 0.0400
    box("arm foot", (0.034, 0.022, 0.0300), here(HEAD_X, back, DECK), mats["enamel"], 0.0026)
    box(
        "arm",
        (0.026, 0.056, 0.0090),
        here(HEAD_X, back - 0.0200, DECK + 0.0300),
        mats["enamel"],
        0.0026,
    )
    rod(
        "hinge",
        0.0050,
        0.042,
        here(HEAD_X, back + 0.0040, DECK + 0.0345),
        mats["steel"],
        "X",
        0.0008,
    )
    box(
        "cells",
        (0.0220, 0.0230, 0.0130),
        here(HEAD_X, y + 0.0020, DECK + 0.0165),
        mats["bakelite"],
        0.0014,
    )
    for track in TRACKS:
        rod(
            "cell",
            0.00115,
            0.0060,
            here(HEAD_X, y + track, DECK + 0.0148),
            mats["brass"],
            "Z",
            0.0002,
            24,
        )
    for k, track in enumerate(TRACKS):
        points = [here(HEAD_X + 0.0110, y + 0.0020 + track, DECK + 0.0240),
                  here(HEAD_X + 0.0210, y + 0.0060 + track * 0.8, DECK + 0.0300),
                  here(HEAD_X + 0.0230, back - 0.0040 + track * 0.3, DECK + 0.0270 + k * 0.0004),
                  here(HEAD_X + 0.0190, back + 0.0060, DECK + 0.0100)]  # fmt: skip
        tube("cell wire", points, 0.00075, mats["cloth"], 12)
    knob = [
        (0.0, 0.0),
        (0.0030, 0.0),
        (0.0030, 0.0040),
        (0.0062, 0.0056),
        (0.0066, 0.0090),
        (0.0052, 0.0114),
        (0, 0.0120),
    ]
    lathe("lift", knob, mats["bakelite"], here(HEAD_X, y - 0.0040, DECK + 0.0390), steps=48)
    for py in (-0.0070, 0.0110):
        for px in (-0.0080, 0.0080):
            screw(
                mats["steel"],
                here(HEAD_X + px, y + py + 0.0010, DECK + 0.0295),
                0.0016,
                spin=px * 200 + py * 90,
            )


def _wheel(mats, here, y):
    """The one with pins, that pulls it row by row, and the shoe that keeps the
    tape on it."""
    r = 12 * PITCH / (2 * math.pi) * 2
    middle = here(-0.039, y + FEED, DECK + 0.0009 - r)
    rim = [(0.0, -0.0009), (r - 0.0002, -0.0009), (r - 0.0002, 0.0009), (0.0, 0.0009)]
    lathe("pin wheel", rim, mats["steel"], middle, turned((0, 1, 0)), 96)
    for k in range(24):
        a = 2 * math.pi * k / 24 + math.pi / 2
        out = Vector((math.cos(a), 0, math.sin(a)))
        pin = [(0.00050, -0.0004), (0.00046, 0.0010), (0.00022, 0.0017), (0.0, 0.0018)]
        lathe("pin", pin, mats["steel"], middle + out * r, turned(out), 16)
    x = -0.039
    box(
        "shoe arm",
        (0.0100, 0.0480, 0.0050),
        here(x, y + 0.0190, DECK + 0.0130),
        mats["brass"],
        0.0012,
    )
    box("shoe foot", (0.0140, 0.0120, 0.0140), here(x, y + 0.0380, DECK), mats["brass"], 0.0014)
    for side in (-1, 1):
        lathe("shoe", [(0.0, -0.0012), (0.0062, -0.0012), (0.0066, -0.0008), (0.0066, 0.0008), (0.0062, 0.0012), (0, 0.0012)],
              mats["rubber"], here(x, y + FEED + side * 0.0036, DECK + 0.0078), turned((0, 1, 0)), 48)  # fmt: skip
    rod("shoe axle", 0.0014, 0.0140, here(x, y + FEED, DECK + 0.0078), mats["steel"], "Y", 0.0002)
    for side in (-1, 1):
        box(
            "shoe side",
            (0.0050, 0.0010, 0.0110),
            here(x, y + FEED + side * 0.0062, DECK + 0.0050),
            mats["brass"],
            0.0003,
        )
    screw(mats["steel"], here(x, y + 0.0380, DECK + 0.0180), 0.0030, spin=0.7)
    helix(
        "shoe spring",
        0.0026,
        6,
        0.0080,
        0.00030,
        mats["steel"],
        here(x, y + 0.0270, DECK + 0.0180),
        ends=0.8,
    )


def _roller(mats, at):
    """A bobbin at each end, for the tape to turn over."""
    r, wide = 0.0095, WIDE / 2 + 0.0012
    shape = [(0.0, -wide - 0.0014), (r + 0.0040, -wide - 0.0014), (r + 0.0042, -wide - 0.0004), (r, -wide), (r, wide),
             (r + 0.0042, wide + 0.0004), (r + 0.0040, wide + 0.0014), (0, wide + 0.0014)]  # fmt: skip
    middle = at + Vector((0, 0, 0.0020))
    lathe("roller", shape, mats["steel"], middle, turned((0, 1, 0)), 96)
    rod(
        "roller axle",
        0.0026,
        0.052,
        middle + Vector((0, 0.0130, 0)),
        mats["dark steel"],
        "Y",
        0.0004,
    )
    side = 1 if at.x > 0 else -1
    box(
        "roller arm",
        (0.034, 0.0050, 0.0130),
        middle + Vector((-side * 0.0110, 0.0300, -0.0065)),
        mats["enamel"],
        0.0016,
    )
    rod(
        "roller cap",
        0.0044,
        0.0030,
        middle + Vector((0, -wide - 0.0028, 0)),
        mats["brass"],
        "Y",
        0.0008,
        32,
    )


def _front(mats, here, deep):
    """Five lamps that say what it reads, a switch and its name."""
    y = -deep / 2
    face = turned((0, -1, 0))
    up = 0.0610
    for k, one in enumerate(CODE["S"]):
        px = -0.0790 + k * 0.0190
        bezel = [(0.0050, 0.0), (0.0074, 0.0), (0.0074, 0.0016), (0.0062, 0.0030), (0.0050, 0.0030)]
        lathe("bezel", [*bezel, bezel[0]], mats["brass"], here(px, y, up), face, 48)
        dome = [
            (
                0.0050 * math.cos(math.pi / 2 * j / 8),
                0.0012 + 0.0034 * math.sin(math.pi / 2 * j / 8),
            )
            for j in range(9)
        ]
        lathe("pilot", dome, mats["lit" if one == "1" else "unlit"], here(px, y, up), face, 40)
        text(
            "track",
            str(k + 1),
            0.0062,
            mats["white"],
            here(px, y - 0.00012, up - 0.0160),
            (math.pi / 2, 0, 0),
        )
        if one == "1":
            lamp(
                "POINT",
                "pilot glow",
                0.0065,
                (1.0, 0.36, 0.06),
                here(px, y - 0.0140, up),
                shadow_soft_size=0.004,
            )
    ribs = []
    for k in range(36 * 4):
        r = 0.0158 if k % 4 in (0, 1) else 0.0151
        ribs.append((r * math.cos(2 * math.pi * k / 144), r * math.sin(2 * math.pi * k / 144)))
    dial = here(0.0720, y, 0.0530)
    outline_plate(
        "dial plate",
        rounded(0.0540, 0.0540, 0.0060),
        [],
        0.0012,
        mats["brass"],
        dial,
        (math.pi / 2, 0, 0),
        0.0003,
    )
    outline_plate(
        "knob",
        ribs,
        [],
        0.0140,
        mats["bakelite"],
        dial + Vector((0, -0.0012, 0)),
        (math.pi / 2, 0, 0),
        0.0014,
    )
    rod("knob top", 0.0105, 0.0016, dial + Vector((0, -0.0158, 0)), mats["bakelite"], "Y", 0.0006)
    box(
        "mark", (0.0012, 0.0006, 0.0088), dial + Vector((0, -0.0168, 0.0016)), mats["white"], 0.0001
    )
    for k in range(6):
        a = math.radians(210 - 48 * k)
        place = dial + Vector((0.0215 * math.cos(a), -0.00130, 0.0215 * math.sin(a)))
        text("speed", str(k), 0.0054, mats["white"], place, (math.pi / 2, 0, 0))
    plate = here(-0.0410, y, 0.0250)
    outline_plate(
        "plate",
        rounded(0.0960, 0.0150, 0.0024),
        [],
        0.0010,
        mats["brass"],
        plate,
        (math.pi / 2, 0, 0),
        0.0003,
    )
    text(
        "name",
        f"{MAKER} · 5000 / s · Nº 0022",
        0.0060,
        mats["white"],
        plate + Vector((0, -0.00112, 0)),
        (math.pi / 2, 0, 0),
    )
    for px in (-0.0435, 0.0435):
        screw(mats["brass"], plate + Vector((px, -0.0010, 0)), 0.0017, (0, -1, 0), spin=px * 50)


def _motor(mats, here):
    """What moves it, behind: seen between the arm and the end of the deck."""
    y = 0.0420
    shell = [
        (0.0, -0.034),
        (0.0215, -0.034),
        (0.0230, -0.0325),
        (0.0230, 0.0325),
        (0.0215, 0.034),
        (0, 0.034),
    ]
    lathe("motor", shell, mats["enamel"], here(-0.0640, y, DECK + 0.0232), turned((1, 0, 0)), 96)
    for k in range(9):
        a = math.radians(-60 + 15 * k)
        out = Vector((0, -math.sin(a), math.cos(a)))
        slit = here(-0.0640, y, DECK + 0.0232) + out * 0.02292
        box("slit", (0.0420, 0.0016, 0.0003), slit, mats["rubber"], 0.0, (a, 0, 0))
    rod("motor shaft", 0.0026, 0.024, here(-0.0220, y, DECK + 0.0232), mats["steel"], "X", 0.0004)
    gear(
        "motor gear",
        0.0085,
        22,
        0.0060,
        mats["brass"],
        here(-0.0190, y, DECK + 0.0232),
        (0, math.pi / 2, 0),
        0.0024,
    )
    for px in (-0.090, -0.038):
        box("motor foot", (0.0100, 0.0400, 0.0060), here(px, y, DECK), mats["enamel"], 0.0014)
        for py in (-0.0150, 0.0150):
            screw(mats["steel"], here(px, y + py, DECK + 0.0060), 0.0022, spin=px * 40 + py * 90)
    # A bobbin of what it has already read, on the other side.
    reel = here(0.0760, y, DECK + 0.0300)
    for off in (-0.0100, 0.0100):
        outline_plate("reel", [(0.0280 * math.cos(2 * math.pi * k / 72), 0.0280 * math.sin(2 * math.pi * k / 72)) for k in range(72)],
                      [(0.0165 * math.cos(2 * math.pi * k / 3), 0.0165 * math.sin(2 * math.pi * k / 3), 0.0062) for k in range(3)],
                      0.0010, mats["deck"], reel + Vector((0, off, 0)), (math.pi / 2, 0, 0), 0.0002)  # fmt: skip
    rings = [(0.0, -0.0088)]
    for k in range(18):
        rings += [
            (0.0210 + 0.00016 * math.sin(k * 2.3), -0.0088 + k * 0.00098),
            (0.02095, -0.0088 + k * 0.00098 + 0.00049),
        ]
    lathe("rolled", [*rings, (0.0, 0.0088)], mats["paper"], reel, turned((0, 1, 0)), 96)
    rod("reel axle", 0.0032, 0.030, reel, mats["steel"], "Y", 0.0005)
    box(
        "reel post",
        (0.0100, 0.0050, 0.0340),
        here(0.0760, y + 0.0150, DECK),
        mats["enamel"],
        0.0016,
    )
