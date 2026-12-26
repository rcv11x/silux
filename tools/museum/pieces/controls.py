"""What is on the front of a machine of the sixties: pilots in their rings, switches with
their nut and their collar, keys that light, knobs with a skirt of figures and engraved
plates with a screw at each end. And the parts of a telephone, that three of them share.

Everything stands on a `Front`: a flat piece of sheet, wherever it is and however it leans,
where one measures across, up and outwards. `museum_to_engine.py` reads what is alight.
"""

import math

import numpy as np
from mathutils import Matrix, Vector
from shapes import _mesh, add, lathe_mesh, smooth, text, tube

from pieces.great_machine import Stamp, tell
from pieces.parts import outline_plate, rounded

OUTWARDS = Matrix.Rotation(math.pi / 2, 3, "X")


def loft(name, rings, mat, at, rot=(0, 0, 0), degrees=38):
    """A solid that goes through several outlines, all with as many points, one over the
    other: each, its points and how high it is. The last one is closed, and so is the first."""
    count, verts, faces = len(rings[0][0]), [], []
    for outline, high in rings:
        verts += [(x, y, high) for x, y in outline]
    for ring in range(len(rings) - 1):
        for k in range(count):
            a, b = ring * count + k, ring * count + (k + 1) % count
            faces.append((a, b, b + count, a + count))
    last = (len(rings) - 1) * count
    faces += [tuple(range(count))[::-1], tuple(range(last, last + count))]
    return add(name, smooth(_mesh(name, verts, faces), degrees), mat, at, rot)


def fluted(name, radius, high, mat, at, rot, flutes=18, deep=0.0011):
    """A knob for fingers to hold: its side in flutes, and its top a little sunk."""

    def ring(r, bite):
        steps = flutes * 6
        return [
            (
                (r - bite * (0.5 + 0.5 * math.cos(2 * math.pi * k / 6)) ** 2) * math.cos(2 * math.pi * k / steps),
                (r - bite * (0.5 + 0.5 * math.cos(2 * math.pi * k / 6)) ** 2) * math.sin(2 * math.pi * k / steps),
            )
            for k in range(steps)
        ]  # fmt: skip

    rings = [
        (ring(radius, deep), 0.0),
        (ring(radius * 0.97, deep), high * 0.88),
        (ring(radius * 0.92, deep * 0.7), high * 0.97),
        (ring(radius * 0.86, 0.0), high),
        (ring(radius * 0.80, 0.0), high),
        (ring(radius * 0.76, 0.0), high - 0.0010),
    ]
    return loft(name, rings, mat, at, rot, 30)


class Front:
    """`low`, the middle of its foot in the scene; `tilt`, how it leans; `mats`, by the names
    `tapes_things.materials` gives them."""

    def __init__(self, low, tilt, mats):
        self.low, self.tilt, self.mats = Vector(low), tilt, mats
        self.face = tilt @ OUTWARDS
        self.stamps = {}
        self._made()

    def there(self, x, up, off=0.0):
        return self.low + self.tilt @ Vector((x, -off, up))

    def _made(self):
        def stamp(name, profile, mat, steps=16):
            self.stamps[name] = Stamp(name, lathe_mesh(name, profile, None, steps), self.mats[mat])

        # A pilot: a ring that was turned and chromed, and in it a cap of glass with its step.
        ring = [(0.0074, 0.0), (0.0108, 0.0), (0.0108, 0.0012), (0.0098, 0.0030), (0.0086, 0.0038), (0.0076, 0.0036), (0.0074, 0.0016)]  # fmt: skip
        cap = [(0.0073, 0.0014), (0.0072, 0.0040), (0.0064, 0.0062), (0.0044, 0.0079), (0.0020, 0.0087), (0, 0.0089)]  # fmt: skip
        stamp("ring", ring, "chrome", 22)
        for name in ("neon", "lamp", "off"):
            stamp(name, cap, name, 18)
        # A switch: its washer, a nut with six sides, the collar with its thread, and the bat.
        stamp("washer", [(0.0062, 0), (0.0088, 0), (0.0088, 0.0007), (0.0062, 0.0009)], "steel", 24)
        stamp("nut", [(0.0040, 0.0008), (0.0072, 0.0008), (0.0072, 0.0030), (0.0066, 0.0036), (0.0040, 0.0036)], "steel", 6)  # fmt: skip
        collar = [(0.0040, 0.0030)]
        for k in range(4):
            z = 0.0036 + k * 0.0010
            collar += [(0.0043, z), (0.0040, z + 0.0005)]
        stamp("collar", [*collar, (0.0040, 0.0080), (0.0034, 0.0086), (0.0018, 0.0082)], "chrome", 18)  # fmt: skip
        bat = [(0.0017, 0.0060), (0.0020, 0.0110), (0.0034, 0.0205), (0.0036, 0.0232), (0.0028, 0.0252), (0.0012, 0.0260), (0, 0.0261)]  # fmt: skip
        stamp("bat", bat, "chrome", 16)
        # A screw with its slot, that is a groove of ink: no wider than a nail's edge.
        head = [(0.0030, 0.0), (0.0030, 0.0009), (0.0025, 0.0015), (0.0012, 0.0019), (0, 0.0020)]
        stamp("screw", head, "steel", 18)
        slot = _mesh("slot", [(-0.0027, -0.00035, 0.0014), (0.0027, -0.00035, 0.0014), (0.0027, 0.00035, 0.0014), (-0.0027, 0.00035, 0.0014),
                              (-0.0024, -0.00035, 0.00212), (0.0024, -0.00035, 0.00212), (0.0024, 0.00035, 0.00212), (-0.0024, 0.00035, 0.00212)],
                     [(4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)])  # fmt: skip
        self.stamps["slot"] = Stamp("slot", slot, self.mats["ink"])

    def pilot(self, x, up, kind="off", told=None, size=1.0):
        spot = self.there(x, up)
        self.stamps["ring"].put(spot, self.face, size)
        self.stamps[kind].put(spot, self.face, size, told or (0.0, 0.0, 0.0))

    def switch(self, x, up, thrown, size=1.0):
        """`thrown`, up or down."""
        spot = self.there(x, up)
        turn = self.face @ Matrix.Rotation(x * 37.0, 3, "Z")
        for part in ("washer", "nut", "collar"):
            self.stamps[part].put(spot, turn if part == "nut" else self.face, size)
        lean = self.face @ Matrix.Rotation(-0.40 if thrown else 0.40, 3, "X")
        self.stamps["bat"].put(spot, lean, size)

    def screw(self, x, up, spin=None, off=0.0, size=1.0):
        spot = self.there(x, up, off)
        self.stamps["screw"].put(spot, self.face, size)
        spin = math.sin(x * 91.0 + up * 57.0) * 1.6 if spin is None else spin
        self.stamps["slot"].put(spot, self.face @ Matrix.Rotation(spin, 3, "Z"), size)

    def plate(self, x, up, wide, tall, words, size, mat="black", ink="pale", screws=True):
        """An engraved plate."""
        rot = self.face.to_euler()
        outline_plate("engraved plate", rounded(wide, tall, tall * 0.14), [], 0.0014, self.mats[mat], self.there(x, up), rot, 0.0003)  # fmt: skip
        self.words(words, size, x, up, 0.00145, ink)
        if screws:
            for side in (-1, 1):
                self.screw(x + side * (wide / 2 - tall * 0.30), up, None, 0.0010, 0.62)

    def words(self, body, size, x, up, off=0.0004, mat="ink", left=False):
        made = text("words", body, size, self.mats[mat], self.there(x, up, off), self.face.to_euler(), size * 0.012)  # fmt: skip
        made.data.resolution_u = 3
        if left:
            made.data.align_x = "LEFT"
        return made

    def key(self, x, up, wide, tall, mat, words, told=None):
        """A key as big as two fingers in its frame: what it says is on it."""
        rot = self.face.to_euler()
        outer, inner = rounded(wide + 0.012, tall + 0.012, 0.005), rounded(wide + 0.002, tall + 0.002, 0.003)  # fmt: skip
        outline_plate("key frame", outer, [inner], 0.0050, self.mats["chrome"], self.there(x, up), rot, 0.0009)  # fmt: skip
        outline_plate("key well", rounded(wide + 0.004, tall + 0.004, 0.003), [], 0.0006, self.mats["black"], self.there(x, up), rot, 0.0001)  # fmt: skip
        rings = [(rounded(wide, tall, 0.0030), 0.0006), (rounded(wide, tall, 0.0030), 0.0085), (rounded(wide - 0.0016, tall - 0.0016, 0.0030), 0.0098),
                 (rounded(wide - 0.0050, tall - 0.0050, 0.0030), 0.0103), (rounded(wide - 0.014, tall - 0.014, 0.0030), 0.0099)]  # fmt: skip
        made = loft("console key", rings, self.mats[mat], self.there(x, up), rot, 30)
        if told:
            tell(made, told)
        self.words(words, 0.0108, x, up, 0.01045, "ink")
        return made

    def knob(self, x, up, radius=0.017, points=11, at_point=3, mat="key"):
        """With its skirt, its figures round it and the white line that points at one."""
        spot, rot = self.there(x, up), self.face.to_euler()
        skirt = [(0.0, 0.0006), (radius * 1.28, 0.0006), (radius * 1.24, 0.0024), (radius * 1.04, 0.0044), (0, 0.0044)]  # fmt: skip
        add("knob skirt", lathe_mesh("knob skirt", skirt, self.mats[mat], 40), None, spot, rot)
        turn = math.radians(225 - 270 * at_point / (points - 1))
        fluted("knob", radius, radius * 1.05, self.mats[mat], self.there(x, up, 0.0040), rot)
        c, s = math.cos(turn), math.sin(turn)
        ends = [
            (radius * 0.30, radius * 1.05 + 0.0032),
            (radius * 0.72, radius * 1.05 + 0.0032),
            (radius * 0.98, radius * 0.95 + 0.0038),
        ]
        tube("knob line", [self.there(x + r * c, up + r * s, off) for r, off in ends], 0.00055, self.mats["pale"], 2)  # fmt: skip
        for k in range(points):
            a = math.radians(225 - 270 * k / (points - 1))
            near, far = radius * 1.38, radius * 1.52
            tube("knob mark", [self.there(x + r * math.cos(a), up + r * math.sin(a), 0.0002) for r in (near, far)], 0.00035, self.mats["ink"], 1)  # fmt: skip
            if k % 2 == 0:
                self.words(str(k), radius * 0.32, x + radius * 1.80 * math.cos(a), up + radius * 1.80 * math.sin(a))  # fmt: skip

    def groove(self, x, up, wide, tall):
        """Where one plate ends and the next begins: a gap that nobody looks into."""
        outline_plate("groove", rounded(wide, tall, min(wide, tall) * 0.4), [], 0.0003, self.mats["ink"], self.there(x, up), self.face.to_euler(), 0.00005)  # fmt: skip

    def done(self):
        for stamp in self.stamps.values():
            stamp.done()


# -- a telephone --------------------------------------------------------------


def dial(at, turn, mats, radius=0.0400, words="11"):
    """The dial of a telephone: a plate with its figures and, over it, the wheel with a hole
    for each, the stop a finger ends at, and what number it is in the middle. `turn` takes
    up to what looks at whoever dials."""
    at, rot = Vector(at), turn.to_euler()

    def on(x, y, off):
        return at + turn @ Vector((x, y, off))

    r = radius
    rim = [(r * 0.98, 0.0), (r * 1.20, 0.0), (r * 1.21, 0.0020), (r * 1.17, 0.0046), (r * 1.09, 0.0058), (r * 1.03, 0.0050), (r * 1.01, 0.0020)]  # fmt: skip
    add("dial rim", lathe_mesh("dial rim", rim, mats["chrome"], 64), None, at, rot)
    add("dial plate", lathe_mesh("dial plate", [(r * 1.02, 0.0014), (0, 0.0014)], mats["china"], 48), None, at, rot)  # fmt: skip
    first, step, far = math.radians(62), math.radians(27.6), r * 0.735
    places = [(far * math.cos(first + k * step), far * math.sin(first + k * step)) for k in range(10)]  # fmt: skip
    for k, (x, y) in enumerate(places):
        made = text("dial figure", str((k + 1) % 10), r * 0.235, mats["ink"], on(x, y - r * 0.005, 0.00155), rot, 0.0001)  # fmt: skip
        made.data.resolution_u = 4
    # The wheel, with holes one sees the figures through, their edges soft from use.
    hole = r * 0.150
    outline = [(r * 0.965 * math.cos(2 * math.pi * k / 72), r * 0.965 * math.sin(2 * math.pi * k / 72)) for k in range(72)]  # fmt: skip
    outline_plate("dial wheel", outline, [(x, y, hole) for x, y in places], 0.0020, mats["wheel"], on(0, 0, 0.0052), rot, 0.0006)  # fmt: skip
    for x, y in places:
        edge = [(hole * 0.98, 0.0), (hole * 1.12, 0.0004), (hole * 1.15, 0.0), (hole * 1.05, -0.0004)]  # fmt: skip
        add("dial hole", lathe_mesh("dial hole", edge[::-1], mats["wheel"], 22), None, on(x, y, 0.0071), rot)  # fmt: skip
    # In the middle, the number under its window, in its ring.
    middle = [(r * 0.44, 0.0), (r * 0.44, 0.0016), (r * 0.41, 0.0026), (r * 0.37, 0.0026), (r * 0.36, 0.0016)]  # fmt: skip
    add("dial ring", lathe_mesh("dial ring", middle, mats["chrome"], 40), None, on(0, 0, 0.0070), rot)  # fmt: skip
    add("dial card", lathe_mesh("dial card", [(r * 0.37, 0.0), (0, 0.0)], mats["paper"], 32), None, on(0, 0, 0.0084), rot)  # fmt: skip
    said = text("dial number", words, r * 0.30, mats["ink"], on(0, 0, 0.0085), rot, 0.0001)
    said.data.resolution_u = 4
    # The stop, between the nought and the one: it comes over the wheel, and bends.
    a = first - step * 1.35
    c, s = math.cos(a), math.sin(a)
    tube("dial stop", [on(r * 1.06 * c, r * 1.06 * s, 0.0050), on(r * 0.98 * c, r * 0.98 * s, 0.0098), on(r * 0.72 * c, r * 0.72 * s, 0.0096), on(r * 0.64 * c, r * 0.64 * s, 0.0084)],
         0.0011, mats["chrome"], 6)  # fmt: skip


def handset(place, mats, long=0.150):
    """What one speaks into: a grip with a ridge along its back, and a cap at each end with
    the holes one hears and speaks through. `place(x, y, z)`, along it, across and from the
    ear outwards, as it lies on its fork with its caps down. Gives its parts."""
    parts, half = [], long / 2
    # The grip: three-sided, thicker by its ends, and bent like a bow.
    around_, rows, verts, faces = 28, 34, [], []
    for j in range(rows + 1):
        s = 2 * j / rows - 1
        bow, thick = 0.030 * (1 - abs(s) ** 2.2), 1.0 + 0.34 * abs(s) ** 4
        for k in range(around_):
            a = 2 * math.pi * k / around_
            r = 0.0118 * thick * (1 + 0.13 * math.cos(3 * (a - math.pi / 2)))
            verts.append(tuple(place(s * half, r * math.cos(a), 0.010 + bow + r * math.sin(a) * 0.94)))  # fmt: skip
    for j in range(rows):
        for k in range(around_):
            a, b = j * around_ + k, j * around_ + (k + 1) % around_
            faces.append((a, a + around_, b + around_, b))
    parts.append(add("handset", smooth(_mesh("handset", verts, faces), 60), mats["bakelite"]))
    for side in (-1, 1):
        # The cup leans a little to the other one. The mouth's is deeper.
        deep = 0.024 if side < 0 else 0.017
        lean = Matrix.Rotation(side * 0.17, 3, "Y")

        def cup(x, y, z, side=side, lean=lean):
            spot = lean @ Vector((x, y, z))
            return place(side * half + spot.x, spot.y, 0.014 + spot.z)

        shape = [(0.0, 0.0125), (0.0110, 0.0120), (0.0190, 0.0070), (0.0232, 0.0), (0.0238, -deep * 0.42), (0.0232, -deep * 0.46), (0.0232, -deep * 0.50),
                 (0.0243, -deep * 0.53), (0.0247, -deep * 0.80), (0.0232, -deep * 0.97), (0.0205, -deep), (0.0180, -deep * 0.93), (0.0, -deep * 0.86)]  # fmt: skip
        parts.append(_turned(cup, "handset cup", shape, mats["bakelite"], 48))
        for ring, many in ((0.0, 1), (0.0060, 6), (0.0118, 12 if side > 0 else 10)):
            for k in range(many):
                a = 2 * math.pi * k / many
                x, y = ring * math.cos(a), ring * math.sin(a)
                far = -deep * (0.86 + 0.07 * ring / 0.018) - 0.0002
                parts.append(_turned(lambda px, py, pz, x=x, y=y, cup=cup, far=far: cup(x + px, y + py, far + pz), "handset hole", [(0.0, 0.0), (0.00125, 0.0)], mats["ink"], 10))  # fmt: skip
    return parts


def _turned(place, name, profile, mat, steps):
    """As `lathe`, wherever `place` puts each corner."""
    verts, faces = [], []
    for r, z in profile:
        for k in range(steps):
            a = 2 * math.pi * k / steps
            verts.append(tuple(place(r * math.cos(a), r * math.sin(a), z)))
    for ring in range(len(profile) - 1):
        for k in range(steps):
            a, b = ring * steps + k, ring * steps + (k + 1) % steps
            faces.append((a, a + steps, b + steps, b))
    mesh = _mesh(name, np.array(verts).tolist(), faces)
    return add(name, smooth(mesh, 40), mat)
