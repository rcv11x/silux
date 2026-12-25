"""The guard's keys: six on a ring, each with its number, as they fell."""

import math

import surfaces
from mathutils import Euler, Matrix, Vector
from shapes import box, material, rod, text

from pieces.parts import outline_plate, swept, turned

RING, WIRE = 0.0290, 0.00155
# Where each one hangs from the ring and which way it points, in degrees, how
# far its bow is from the desk, its length, and the cuts of its bit.
KEYS = (
    ("1", 168, 176, 0.0030, 0.062, (0.30, 0.62), "brass"),
    ("2", -146, -153, 0.0054, 0.070, (0.45,), "steel"),
    ("3", -106, -114, 0.0030, 0.057, (0.25, 0.55, 0.80), "brass"),
    ("4", -66, -76, 0.0056, 0.066, (0.36, 0.70), "steel"),
    ("5", -28, -41, 0.0030, 0.060, (0.58,), "brass"),
    ("6", 118, 129, 0.0030, 0.054, (0.32, 0.50, 0.74), "steel"),
)


def materials():
    return {
        "steel": surfaces.valve_metal("key steel", (0.58, 0.57, 0.55), 1.0, 0.34),
        "brass": surfaces.brass("key brass", 0.06),
        # Stamped, and filled with paint: in the dark, one tells them by it.
        "mark": material("key mark", (0.620, 0.560, 0.420), 0.60),
    }


def bunch(mats, at):
    """Lying on `at`, the ring's middle."""
    at = Vector(at)
    steps = 72
    wire = [
        (WIRE * math.cos(2 * math.pi * k / 12), WIRE * math.sin(2 * math.pi * k / 12))
        for k in range(12)
    ]
    ring = []
    for k in range(steps):
        a = 2 * math.pi * k / steps
        # Propped on the keys that are under it.
        up = 0.0042 + 0.0022 * math.cos(a + 0.9)
        ring.append(at + Vector((RING * math.cos(a), RING * math.sin(a), up)))
    swept("key ring", wire, ring, mats["steel"], closed=True)
    # Where its two ends meet.
    seam = at + Vector((RING * math.cos(1.9), RING * math.sin(1.9), 0.0058))
    joint = rod("key ring joint", WIRE * 1.35, 0.0075, seam, mats["steel"], "X", 0.0004, 16)
    joint.rotation_euler = turned((-math.sin(1.9), math.cos(1.9), 0))
    for number, place, points, up, long, cuts, metal in KEYS:
        a = math.radians(place)
        hole = at + Vector((RING * math.cos(a), RING * math.sin(a), up))
        dip = math.atan2(up - 0.0018, long)
        _key(mats, number, hole, math.radians(points), dip, long, cuts, mats[metal])


def _key(mats, number, hole, points, dip, long, cuts, metal):
    """`hole`, where the ring goes through it; `dip`, how much it leans for its
    far end to rest on the desk."""
    bow, thick = 0.0118, 0.0026
    turn = Matrix.Rotation(points, 3, "Z") @ Matrix.Rotation(dip, 3, "Y")
    rot = turn.to_euler()

    def on(along, aside, up):
        return hole + turn @ Vector((along, aside, up))

    middle = bow - 0.0042
    rim = [
        (middle + bow * math.cos(b) * (1.0 if math.cos(b) < 0 else 0.96), bow * 1.06 * math.sin(b))
        for b in (2 * math.pi * k / 64 for k in range(64))
    ]
    outline_plate("key bow", rim, [(0, 0, 0.0030)], thick, metal, on(0, 0, -thick / 2), rot, 0.0006)
    # Its number, stamped, and read from the tip.
    flat = (turn @ Euler((0, 0, math.pi / 2)).to_matrix()).to_euler()
    place = on(middle + 0.0034, 0, thick / 2 + 0.00012)
    made = text("key number", number, 0.0125, mats["mark"], place, flat, 0.00032)
    made.data.resolution_u, made.data.extrude = 4, 0.0
    if number in "69":
        # A line under it tells one from the other.
        line = on(middle + 0.0034 + 0.0058, 0, thick / 2 + 0.00004)
        box("key number", (0.0011, 0.0066, 0.00010), line, mats["mark"], 0.0, rot)
    start, end = middle + bow * 0.90, long
    shank = rod(
        "key shank", 0.0021, end - start, on((start + end) / 2, 0, 0), metal, "X", 0.0008, 24
    )
    shank.rotation_euler = (turn @ Euler((0, math.pi / 2, 0)).to_matrix()).to_euler()
    for along, r in ((start + 0.0012, 0.0033), (start + 0.0042, 0.0028)):
        collar = rod("key collar", r, 0.0018, on(along, 0, 0), metal, "X", 0.0006, 24)
        collar.rotation_euler = shank.rotation_euler
    # The bit, with what the lock asks of it cut out.
    wide, deep = 0.0125, 0.0102
    outline, base = [(end - 0.0030 - wide, 0.0008)], 0.0020 + deep
    here = end - 0.0030 - wide
    outline.append((here, base))
    for cut in cuts:
        x = here + wide * cut
        outline += [
            (x - 0.0008, base),
            (x - 0.0008, base - 0.0042),
            (x + 0.0008, base - 0.0042),
            (x + 0.0008, base),
        ]
    outline += [(here + wide, base), (here + wide, 0.0008)]
    outline_plate("key bit", outline[::-1], [], 0.0022, metal, on(0, 0, -0.0011), rot, 0.0003)
