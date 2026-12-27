"""The till where tickets are sold: of cast brass, from when they weighed as much as whoever
used them. Its keys in rows with what each is for, the window where everybody saw what it came
to, the crank that opens it and its drawer, that is out by a hand: whoever shut the museum
took all there was, but for a coin.

    python3 tools/museum/till.py        checks it

Only numbers, round its own nought: its front looks towards y getting smaller, and it stands
on what is under it. `hall.py` puts it where it is, and its words are made by `hall_room.py`.
"""

import math

import numpy as np
from heap import Heap, volume

# Its cabinet, from the drawer up: how high, how far from its middle its front and its back
# are, and half as wide as it is there.
CABINET = (
    (0.122, -0.184, 0.206, 0.206), (0.130, -0.190, 0.210, 0.211), (0.138, -0.190, 0.210, 0.211),
    (0.146, -0.184, 0.205, 0.204), (0.152, -0.181, 0.202, 0.199), (0.186, -0.180, 0.200, 0.194),
    (0.190, -0.180, 0.199, 0.193), (0.330, -0.034, 0.192, 0.187), (0.338, -0.026, 0.190, 0.185),
    (0.366, -0.020, 0.182, 0.180), (0.374, -0.030, 0.190, 0.188), (0.384, -0.031, 0.191, 0.189),
    (0.392, -0.024, 0.186, 0.183), (0.396, -0.020, 0.182, 0.180),
)  # fmt: skip
# Where the keys are: the foot of their slope, and its top.
FOOT, TOP = np.array((0.0, -0.180, 0.190)), np.array((0.0, -0.034, 0.330))
# What each is for, from the lowest row up: hundredths, pesetas, and what is done with it. And
# how wide apart they are, across and up.
KEYS = (
    ("5", "10", "15", "20", "25", "50", "75"),
    ("1", "2", "3", "4", "5", "6", "7"),
    ("8", "9", "10", "15", "20", "25", "50"),
    ("NIÑO", "ADULTO", "GRUPO", "ABONO", "CAJA", "NO", "VENTA"),
)
OF_ROW = ("hall cream glaze", "hall ivory", "hall ivory", "hall green glaze")
ACROSS, UP = 0.0445, 0.0385
# How far its drawer is out, and what the window says.
OUT, SAYS = 0.165, ("0", "0", "00")
FLAT = (math.pi / 2, 0.0)


def ring(high, front, back, half, soft=0.016, many=5):
    """All round it at that height, to the left as seen from above, with its corners round."""
    found = []
    corners = ((half - soft, front + soft, -90), (half - soft, back - soft, 0), (soft - half, back - soft, 90), (soft - half, front + soft, 180))  # fmt: skip
    for x, y, begins in corners:
        for k in range(many + 1):
            a = math.radians(begins + 90 * k / many)
            found.append((x + soft * math.cos(a), y + soft * math.sin(a), high))
    return [*found, found[0]]


class Till:
    def __init__(self, letter):
        """`letter`, what gives the S of the logo as so many lines: `hall.letter`."""
        self.heap = Heap()
        # What it says: the words, how big, where, how far up and round they look, and of what.
        self.words = []
        self.cabinet()
        self.drawer()
        self.keys()
        self.window(letter)
        self.crank()
        self.cast()

    def disc(self, mat, at, way, profile, steps=24):
        """Something turned, as `Heap.turned`, that looks any way."""
        way = np.array(way, dtype=np.float64)
        way /= np.linalg.norm(way)
        one = np.cross((0.0, 0.0, 1.0), way)
        one = one / np.linalg.norm(one) if np.linalg.norm(one) > 1e-6 else np.array((1.0, 0, 0))
        other = np.cross(way, one)
        verts, faces = [], []
        for r, far in profile:
            for k in range(steps):
                a = 2 * math.pi * k / steps
                verts.append(at + r * (math.cos(a) * one + math.sin(a) * other) + far * way)
        for row in range(len(profile) - 1):
            for k in range(steps):
                n = (k + 1) % steps
                faces.append(tuple(row * steps + i for i in (k, n, n + steps, k + steps)))
        self.heap.add(mat, verts, faces)

    def side(self, z):
        """How far from its middle its front and its back are at that height, and its side."""
        highs = [row[0] for row in CABINET]
        return [float(np.interp(z, highs, [row[k] for row in CABINET])) for k in (1, 2, 3)]

    def cabinet(self):
        heap = self.heap
        heap.sheet("hall brass", [ring(*row) for row in CABINET])
        top = ring(*CABINET[-1])[:-1]
        heap.add("hall brass", top, [tuple(range(len(top)))])
        # Where coins were left, before the keys: marble, for a false one to ring false.
        heap.block("hall cream marble", (-0.200, -0.213, 0.1215), (0.200, -0.180, 0.1310), 0.003)
        heap.block("hall gilt", (-0.082, -0.1885, 0.1535), (0.082, -0.1800, 0.1805), 0.002)
        heap.block("hall dark", (-0.079, -0.1892, 0.1565), (0.079, -0.1840, 0.1775), 0.0008)
        self.words.append(("SLX · CAJA REGISTRADORA N.º 11", 0.0082, (0.0, -0.1895, 0.1670), FLAT, "hall gilt"))  # fmt: skip
        self.words.append(("GRACIAS POR SU VISITA", 0.0170, (0.0, 0.2010, 0.262), (math.pi / 2, math.pi), "hall dark"))  # fmt: skip
        self.words.append(("THANK YOU", 0.0120, (0.0, 0.2015, 0.238), (math.pi / 2, math.pi), "hall dark"))  # fmt: skip
        # Where the slip comes out, with the last one still in it.
        heap.block("hall steel", (0.066, -0.0345, 0.3415), (0.150, -0.0200, 0.3625), 0.002)
        heap.block("hall dark", (0.072, -0.0352, 0.3490), (0.144, -0.0300, 0.3545), 0.0006)
        slip = [[(x, -0.034 - 0.030 * math.sin(1.5 * t), 0.3520 - 0.034 * t * t) for x in (0.0755, 0.1405)] for t in np.linspace(0, 1, 9)]  # fmt: skip
        heap.sheet("hall cream paper", slip, turned=True)
        heap.sheet("hall cream paper", slip)

    def drawer(self):
        """The case it runs in, of walnut, and the drawer: four cups for coins, three places
        for notes with their clips, and its front with a knob and a lock."""
        heap = self.heap
        heap.block("hall walnut", (-0.222, -0.218, 0.0), (0.222, 0.222, 0.016), 0.005)
        heap.block("hall walnut", (-0.220, -0.216, 0.110), (0.220, 0.220, 0.122), 0.004)
        for a, b in ((-0.212, -0.194), (0.194, 0.212)):
            heap.block("hall burr", (a, -0.205, 0.016), (b, 0.212, 0.110), 0.002)
        heap.block("hall burr", (-0.212, 0.194, 0.016), (0.212, 0.212, 0.110), 0.002)
        heap.box("hall dark", (-0.194, -0.200, 0.016), (0.194, 0.194, 0.018))
        face = -0.205 - OUT
        heap.block("hall burr", (-0.193, face - 0.018, 0.020), (0.193, face, 0.106), 0.003)
        for low, high in (((-0.180, 0.030), (0.180, 0.036)), ((-0.180, 0.090), (0.180, 0.096)), ((-0.180, 0.036), (-0.174, 0.090)), ((0.174, 0.036), (0.180, 0.090))):  # fmt: skip
            heap.block("hall walnut", (low[0], face - 0.0215, low[1]), (high[0], face - 0.016, high[1]), 0.0015)  # fmt: skip
        out = (0.0, -1.0, 0.0)
        self.disc("hall brass", (0.0, face - 0.018, 0.058), out, [(0.017, 0.0), (0.016, 0.003), (0.008, 0.006), (0.007, 0.014), (0.015, 0.022), (0.0165, 0.028), (0.013, 0.033), (0.0, 0.0345)], 28)  # fmt: skip
        self.disc("hall brass", (0.0, face - 0.018, 0.0835), out, [(0.0070, 0.0), (0.0066, 0.0012), (0.0, 0.0014)], 20)  # fmt: skip
        self.disc("hall dark", (0.0, face - 0.0194, 0.0845), out, [(0.0016, 0.0), (0.0, 0.0002)], 12)  # fmt: skip
        heap.box("hall dark", (-0.0007, face - 0.0197, 0.0800), (0.0007, face - 0.0190, 0.0840))
        # Its box.
        back = -0.020
        heap.box("hall felt", (-0.180, face, 0.022), (0.180, back, 0.027))
        for a, b in ((-0.188, -0.180), (0.180, 0.188)):
            heap.block("hall walnut", (a, face, 0.022), (b, back, 0.088), 0.0015)
        half_way = face + 0.106
        heap.block("hall walnut", (-0.180, half_way, 0.027), (0.180, half_way + 0.006, 0.080), 0.0015)  # fmt: skip
        for x in (-0.060, 0.060):
            heap.block("hall walnut", (x - 0.003, half_way + 0.006, 0.027), (x + 0.003, back, 0.078), 0.0015)  # fmt: skip
        cup = [(0.0415, 0.027), (0.0415, 0.0560), (0.0400, 0.0585), (0.0375, 0.0585), (0.0355, 0.0560), (0.0280, 0.0390), (0.0140, 0.0325), (0.0, 0.0315)]  # fmt: skip
        for k in range(4):
            heap.turned("hall walnut", (-0.132 + k * 0.088, face + 0.054, 0.0), cup, 32)
        heap.turned("hall brass", (0.051, face + 0.049, 0.0), [(0.0108, 0.0325), (0.0112, 0.0332), (0.0112, 0.0340), (0.0104, 0.0345), (0.0, 0.0343)], 28)  # fmt: skip
        for x in (-0.120, 0.0, 0.120):
            y = half_way + 0.008
            heap.pipe("hall steel", [(x, y, 0.0815), (x, y + 0.030, 0.0740), (x, y + 0.085, 0.0400), (x, y + 0.105, 0.0345)], 0.0020, 8)  # fmt: skip
            heap.pipe("hall steel", [(x - 0.020, y + 0.105, 0.0330), (x + 0.020, y + 0.105, 0.0330)], 0.0042, 10, shut=True)  # fmt: skip
        # What was in it, for the one who counts it tomorrow.
        heap.box("hall cream paper", (-0.043, half_way + 0.020, 0.0272), (0.043, half_way + 0.140, 0.0278))  # fmt: skip
        self.words.append(("EN CAJA: 0,25", 0.0100, (0.0, half_way + 0.090, 0.0280), (0.0, 0.0), "hall dark"))  # fmt: skip

    def keys(self):
        """On their stems, each with its ring of nickel and what it is for under its glass."""
        along = (TOP - FOOT) / np.linalg.norm(TOP - FOOT)
        out = np.cross((1.0, 0.0, 0.0), along)
        lean = math.atan2(-out[1], out[2])
        shows = [(0.0, 0.0120), (0.0125, 0.0120), (0.0138, 0.0132), (0.0138, 0.0158), (0.0128, 0.0168), (0.0117, 0.0168), (0.0117, 0.0160)]  # fmt: skip
        for row, (names, mat) in enumerate(zip(KEYS, OF_ROW)):
            up = FOOT + along * (0.030 + UP * row)
            # The slit all of a row comes out of.
            middle = up + out * 0.0004
            corners = [middle + (x, 0, 0) + along * w for x, w in ((-0.152, -0.0040), (0.152, -0.0040), (0.152, 0.0040), (-0.152, 0.0040))]  # fmt: skip
            self.heap.add("hall dark", corners, [(0, 1, 2, 3)])
            for k, name in enumerate(names):
                at = up + ((k - 3) * ACROSS, 0.0, 0.0)
                self.heap.pipe("hall steel", [at - out * 0.002, at + out * 0.0125], 0.0034, 8)
                self.disc("hall steel", at, out, shows, 24)
                self.disc(mat, at, out, [(0.0117, 0.0160), (0.0080, 0.0164), (0.0, 0.0165)], 24)
                size = 0.0125 if len(name) < 2 else 0.0105 if len(name) < 3 else 0.0044
                ink = "hall ivory" if row == 3 else "hall dark"
                self.words.append((name, size, tuple(at + out * 0.0168), (lean, 0.0), ink))

    def window(self, letter):
        """Over it all, what it comes to, for whoever pays and for whoever is paid: three
        plates behind their glass, and on its crest, the S."""
        heap, low, high, half, front, back = self.heap, 0.404, 0.486, 0.165, -0.004, 0.150
        heap.block("hall brass", (-half - 0.006, front - 0.006, 0.394), (half + 0.006, back + 0.006, low), 0.003)  # fmt: skip
        for x in (-half, half - 0.014):
            for y in (front, back - 0.014):
                heap.block("hall brass", (x, y, low), (x + 0.014, y + 0.014, high), 0.002)
        for y in (front + 0.006, back - 0.008):
            heap.box("hall pane", (-half + 0.014, y, low), (half - 0.014, y + 0.002, high))
        arch = [((half + 0.008) * math.sin(a), high + 0.010 + 0.046 * math.cos(a) ** 1.4) for a in np.linspace(-math.pi / 2, math.pi / 2, 25)]  # fmt: skip
        near, far = front - 0.008, back + 0.008
        heap.sheet("hall brass", [[(x, y, z) for x, z in arch] for y in (near, far)])
        outline = [(-half - 0.008, high), (half + 0.008, high), *arch[::-1]]
        heap.add("hall brass", [(x, near, z) for x, z in outline], [tuple(range(len(outline)))])
        heap.add("hall brass", [(x, far, z) for x, z in outline], [tuple(range(len(outline)))[::-1]])  # fmt: skip
        heap.box("hall brass", (-half - 0.008, near, high - 0.004), (half + 0.008, far, high))
        for turned in (1, -1):
            y = near - 0.0006 if turned > 0 else far + 0.0006
            heap.pipe("hall gilt", [(x * 0.90, y, high + 0.007 + (z - high - 0.010) * 0.80) for x, z in arch], 0.0022, 6)  # fmt: skip
            for way, r in letter(0.030, 2):
                heap.pipe("hall gilt", [(turned * a, y, high + 0.026 + b) for a, b in way], r, 6)
        for k, says in enumerate(SAYS):
            x = -0.098 + k * 0.098
            heap.pipe("hall steel", [(x, 0.073, low), (x, 0.073, low + 0.012)], 0.0024, 6)
            heap.block("hall ivory", (x - 0.040, 0.071, low + 0.010), (x + 0.040, 0.075, high - 0.006), 0.0012)  # fmt: skip
            middle = (low + high) / 2 + 0.002
            self.words.append((says, 0.060, (x, 0.0706, middle), FLAT, "hall dark"))
            self.words.append((says, 0.060, (-x, 0.0754, middle), (math.pi / 2, math.pi), "hall dark"))  # fmt: skip

    def crank(self):
        """At its right, and a turn of it opens the drawer."""
        heap, y, z = self.heap, 0.060, 0.245
        x = self.side(z)[2]
        self.disc("hall steel", (x - 0.002, y, z), (1, 0, 0), [(0.0240, 0.0), (0.0240, 0.004), (0.0170, 0.008), (0.0150, 0.018), (0.0100, 0.026), (0.0, 0.028)], 28)  # fmt: skip
        arm = [(x + 0.012, y, z), (x + 0.026, y - 0.016, z + 0.006), (x + 0.032, y - 0.060, z + 0.030), (x + 0.032, y - 0.112, z + 0.060)]  # fmt: skip
        heap.pipe("hall steel", arm, [0.0085, 0.0075, 0.0062, 0.0058], 12, shut=True)
        self.disc("hall ivory", (x + 0.030, y - 0.112, z + 0.060), (1, 0, 0), [(0.0060, 0.0), (0.0110, 0.004), (0.0145, 0.020), (0.0135, 0.038), (0.0080, 0.050), (0.0, 0.052)], 24)  # fmt: skip

    def cast(self):
        """What came out of the sand with it: on each side, a frame and two scrolls."""
        heap = self.heap
        for hand in (-1, 1):

            def on(y, z, hand=hand):
                return hand * (self.side(z)[2] + 0.0004), y, z

            highs = np.linspace(0.166, 0.352, 15)
            frame = [on(self.side(z)[0] + 0.024, z) for z in highs]
            frame += [on(self.side(z)[1] - 0.022, z) for z in highs[::-1]]
            heap.pipe("hall gilt", [*frame, frame[0], frame[1]], 0.0026, 6)
            for y, way in ((0.018, 1), (0.112, -1)):
                scroll = []
                for t in np.linspace(0, 1, 60):
                    a, r = math.radians(100) + way * t * 2.3 * 2 * math.pi, 0.043 * (1 - t) ** 0.8 + 0.004  # fmt: skip
                    scroll.append(on(y + r * math.cos(a), 0.232 + r * math.sin(a)))
                if hand < 0 or way < 0:
                    # Not where the crank is.
                    heap.pipe("hall gilt", scroll, [0.0034 - 0.0016 * k / 59 for k in range(60)], 6)  # fmt: skip


def check():
    import hall

    till = Till(hall.letter)
    points = np.concatenate([np.concatenate(verts) for verts, _faces in till.heap.parts.values()])
    assert np.isfinite(points).all()
    (left, front, low), (right, back, high) = points.min(axis=0), points.max(axis=0)
    # It stands on its foot, and only its drawer and its crank come out of it.
    assert abs(low) < 1e-9 and 0.52 < high < 0.56, (low, high)
    assert -0.23 < left and right < 0.29 and back < 0.23 and front > -0.45, (left, right, front)
    # What it is made of looks outwards.
    assert volume(till.heap) > 0
    # Each key stands out of the slope, by as much as the others, and there is one word on it.
    slope = np.cross((1.0, 0.0, 0.0), TOP - FOOT)
    slope /= np.linalg.norm(slope)
    names = [name for row in KEYS for name in row]
    out = [np.dot(np.array(at) - FOOT, slope) for name, _size, at, _way, _mat in till.words if name in names]  # fmt: skip
    assert len(out) >= len(names) and np.allclose(out[: len(names)], 0.0168)
    print(f"{till.heap.triangles()} triangles, {len(names)} keys and {len(till.words)} words")


if __name__ == "__main__":
    check()
