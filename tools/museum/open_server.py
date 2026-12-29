"""The server that is open, in the room of the servers: out on its rails and with its lid off,
as whoever is changing one of its modules left it. All there is inside a machine that is at
work all day, each part in its place.

    python3 tools/museum/open_server.py     checks it

Its sizes are those of a machine two units tall as they are made: 437 mm wide and 715 deep,
modules 133 mm long and 31 tall, 60 mm fans, discs of three and a half inches. Its names and its
numbers are invented. Everything is told from its own front: `x` from its left as `servers.py`
goes, `d` towards its back and `h` up, in metres.
"""

import math

import numpy as np
from heap import Heap, bent

WIDE, DEEP, HIGH = 0.437, 0.715, 0.0855
# The board: where it begins, and how high its top is.
BOARD, TOP = 0.268, 0.0080
# What there is from its front to its back: the discs with what they plug into, the fans, the
# modules and the two processors between them.
CAGE, PLUGS = 0.150, 0.172
FANS = 0.226, 0.038
MODULES = 0.306, 0.1334
PROCESSORS = (0.112, 0.325)
SINK = 0.322, 0.100
# How far one module is from the next, how many there are at each side and how tall they are.
PITCH, EACH_SIDE, TALL = 0.0084, 6, 0.0312
# The one that is being changed: which processor, side and place.
CHANGED = 0, -1, 1
# The two flat cables: how deep they leave the card, along which way they go to the discs and
# how high they are where they turn.
FLAT = (0.4980, 0.2305, 0.0770), (0.4795, 0.2065, 0.0740)
# How fast its fans go, in radians a second: a hundred times slower than they do, for one to see
# that they turn.
FAST = 7.5
# The letters printed on its board are made of strokes, as a plotter drew them: where the pen goes
# in each, four wide and six tall, and `None` where it is lifted.
STROKES = {
    "0": ((0, 1), (1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1)),
    "1": ((1, 5), (2, 6), (2, 0), None, (1, 0), (3, 0)),
    "2": ((0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (0, 0), (4, 0)),
    "3": ((0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)),
    "4": ((3, 0), (3, 6), (0, 2), (4, 2)),
    "5": ((4, 6), (0, 6), (0, 3), (3, 3), (4, 2), (4, 1), (3, 0), (0, 0)),
    "6": ((4, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)),
    "7": ((0, 6), (4, 6), (1, 0)),
    "8": ((1, 3), (0, 4), (0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3), (1, 3), (0, 2), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (3, 3)),  # fmt: skip
    "9": ((4, 3), (1, 3), (0, 4), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (1, 0)),
    "C": ((4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1)),
    "D": ((0, 0), (0, 6), (2, 6), (4, 4), (4, 2), (2, 0), (0, 0)),
    "J": ((4, 6), (4, 1), (3, 0), (1, 0), (0, 1)),
    "R": ((0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3), None, (2, 3), (4, 0)),
    "T": ((0, 6), (4, 6), None, (2, 6), (2, 0)),
    "U": ((0, 6), (0, 1), (1, 0), (3, 0), (4, 1), (4, 6)),
    "Y": ((0, 6), (2, 3), (4, 6), None, (2, 3), (2, 0)),
}
# How far one letter begins from the one before, and how thick the pen is for how tall they are.
APART, PEN = 5.6, 0.085
# How tight its steel is bent.
BEND = 0.0014
# How high the card of the network lies.
CARD = 0.0560


class Frame:
    """Somewhere with its own three ways: where its nought is and where each of them goes."""

    def __init__(self, heap, at, *ways):
        self.heap, self.at = heap, np.array(at, dtype=np.float64)
        self.ways = np.array(ways, dtype=np.float64)
        self.mirror = np.linalg.det(self.ways) < 0

    def __call__(self, *place):
        return tuple(self.at + np.array(place, dtype=np.float64) @ self.ways)

    def add(self, mat, points, faces):
        points = self.at + np.asarray(points, dtype=np.float64) @ self.ways
        self.heap.add(mat, points, [face[::-1] for face in faces] if self.mirror else faces)

    def box(self, mat, x, y, z, soft=0.0):
        """`soft`, how much its top edges are cut, for the light to find them."""
        low, high = np.minimum((x[0], y[0], z[0]), (x[1], y[1], z[1])), np.maximum((x[0], y[0], z[0]), (x[1], y[1], z[1]))  # fmt: skip
        whole = Heap()
        if soft:
            whole.block("one", low, high, soft)
        else:
            whole.box("one", low, high, open_ends=False) if min(high - low) <= 0.007 else whole.block("one", low, high, 0.0004)  # fmt: skip
        for verts, faces in whole.parts.values():
            self.add(mat, np.concatenate(verts), faces)

    def grid(self, mat, corner, one, other, step=0.010):
        """A flat piece that looks where `one` turned towards `other` says, in squares: the
        light is kept in its corners, and one with four would have none."""
        corner, one, other = (np.array(v, dtype=np.float64) for v in (corner, one, other))
        many = [max(int(math.ceil(np.linalg.norm(v) / step)), 1) for v in (one, other)]
        points = [corner + one * a / many[0] + other * b / many[1] for b in range(many[1] + 1) for a in range(many[0] + 1)]  # fmt: skip
        row = many[0] + 1
        faces = [(b * row + a, b * row + a + 1, (b + 1) * row + a + 1, (b + 1) * row + a) for b in range(many[1]) for a in range(many[0])]  # fmt: skip
        self.add(mat, points, faces)

    def sheet(self, mat, rows, looks):
        """A thin piece, bent or not, told by its points in rows, that looks more or less that
        way."""
        rows = np.array(rows, dtype=np.float64)
        many, points = rows.shape[1], rows.reshape(-1, 3)
        faces = [(r * many + k, r * many + k + 1, (r + 1) * many + k + 1, (r + 1) * many + k) for r in range(len(rows) - 1) for k in range(many - 1)]  # fmt: skip
        a, b, _c, d = points[list(faces[len(faces) // 2])]
        turned = np.dot(np.cross(b - a, d - a), looks) < 0
        self.add(mat, points, [face[::-1] for face in faces] if turned else faces)

    def flat(self, mat, points, h):
        """Something of no thickness that lies at that height, whichever way it is told."""
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, [*points[1:], points[0]]))
        points = points if area > 0 else points[::-1]
        self.add(mat, [(*p, h) for p in points], [tuple(range(len(points)))])

    def disc(self, mat, x, y, h, r, sides=10):
        turns = [2 * math.pi * k / sides for k in range(sides)]
        self.flat(mat, [(x + r * math.cos(a), y + r * math.sin(a)) for a in turns], h)

    def pipe(self, mat, points, r, steps=8, shut=True):
        self.heap.pipe(mat, [self(*p) for p in points], r, steps, shut)

    def ribbon(self, mat, points, across, wide, ridges=10, thick=0.0011):
        """A flat cable along those points: as wide as that along `across`, and as many wires
        side by side."""
        points, across = np.array(points, dtype=np.float64), np.array(across, dtype=np.float64)
        ways = np.gradient(points, axis=0)
        rows = []
        for point, way in zip(points, ways):
            up = np.cross(across, way)
            up /= np.linalg.norm(up)
            up = up if up[2] >= 0 or abs(up[2]) < 1e-6 else -up
            ring = []
            for k in range(2 * ridges + 1):
                far = (k / (2 * ridges) - 0.5) * wide
                ring.append(point + across * far + up * thick * (0.5 if k % 2 else 0.22))
            for k in range(2 * ridges, -1, -1):
                far = (k / (2 * ridges) - 0.5) * wide
                ring.append(point + across * far - up * thick * (0.5 if k % 2 else 0.22))
            rows.append(ring)
        many = len(rows[0])
        faces = [(r * many + k, r * many + (k + 1) % many, (r + 1) * many + (k + 1) % many, (r + 1) * many + k) for r in range(len(rows) - 1) for k in range(many)]  # fmt: skip
        ends = [tuple(range(many))[::-1], tuple((len(rows) - 1) * many + k for k in range(many))]
        points = np.concatenate(rows)
        # Which way round it goes depends on how it is told: outwards, as what holds something.
        a, b, c, d = (points[[face[n] for face in faces]] for n in range(4))
        holds = sum((p * np.cross(q, r)).sum() for p, q, r in ((a, b, c), (a, c, d)))
        faces = [*faces, *ends]
        self.add(mat, points, faces if holds > 0 else [face[::-1] for face in faces])


class Server(Frame):
    """`at`, where its front's left foot is in the room, that looks along y."""

    def __init__(self, heap, at, seed=1991):
        super().__init__(heap, at, (1, 0, 0), (0, -1, 0), (0, 0, 1))
        self.rng, self.pen = np.random.default_rng(seed), np.random.default_rng(seed + 100)
        # What is written: on it, how tall, where, how it lies and of what. And what turns:
        # its faces, about where and along which way.
        self.words, self.rotors = [], []
        # What part of the board has something on it; and what is soldered on it, by the letter
        # of its name, for that to be printed beside it.
        self.busy, self.called = [], []
        self.shell()
        self.front()
        self.plugs()
        for k in range(6):
            self.fan(k)
        self.board()
        for n, x in enumerate(PROCESSORS):
            self.processor(n, x)
            self.modules(n, x)
        self.shroud()
        self.supplies()
        self.cards()
        self.chips()
        self.cables()
        self.leads()
        self.small_things()
        self.traces()
        self.printed()
        self.stickers()
        self.being_changed()
        self.rails()
        self.arm()

    def say(self, words, tall, place, lies="up", mat="ink"):
        """`lies`: up, that whoever is before it reads it on what is flat; front; or left, as
        whoever comes from its left reads it on what is flat."""
        self.words.append((words, tall, self(*place), lies, f"server {mat}"))

    def light(self, x, d, h, colour="green", size=(0.0016, 0.0009, 0.0007)):
        self.box("server chrome", (x - size[0], x + size[0]), (d - size[1] * 0.8, d + size[1] * 0.8), (h, h + size[2] * 0.6))  # fmt: skip
        whole = Heap()
        whole.box("one", (x - size[0] / 2, d - size[1] / 2, h), (x + size[0] / 2, d + size[1] / 2, h + size[2]))  # fmt: skip
        for verts, faces in whole.parts.values():
            self.add(f"server {colour} pilot", np.concatenate(verts), faces)

    def screw(self, x, d, h, r=0.0032, mat="server chrome"):
        """Its head, with its cross."""
        self.heap.turned(mat, self(x, d, h), [(r, 0.0), (r, r * 0.45), (r * 0.72, r * 0.72), (0.0, r * 0.72)], 14)  # fmt: skip
        for one, other in ((r * 0.52, r * 0.10), (r * 0.10, r * 0.52)):
            self.flat("server dark", [(x - one, d - other), (x + one, d - other), (x + one, d + other), (x - one, d + other)], h + r * 0.74)  # fmt: skip

    def vents(self, x, d, h, r=0.0021, apart=0.0052):
        """Holes in rows, each between two of the row before."""
        rows = int((d[1] - d[0]) / (apart * 0.866)) + 1
        for row in range(rows):
            at = d[0] + row * apart * 0.866
            off = apart / 2 if row % 2 else 0.0
            for left in np.arange(x[0] + off, x[1] + 1e-9, apart):
                self.disc("server dark", left, at, h, r, 6)

    # -- what holds it all ----------------------------------------------------------------

    def shell(self):
        zinc = "server zinc"
        self.grid(zinc, (0, 0, 0.0014), (WIDE, 0, 0), (0, DEEP, 0), 0.016)
        self.grid(zinc, (0, DEEP, 0), (WIDE, 0, 0), (0, -DEEP, 0), 0.05)
        for x, inwards in ((0.0, 1), (WIDE, -1)):
            thick = 0.0012 * inwards
            for left, way in ((x, -inwards), (x + thick, inwards)):
                # As tall as it is where the discs are, and from there on up to where it is bent.
                for d0, d1, tall in ((0.0, 0.156, HIGH), (0.156, DEEP, HIGH - BEND)):
                    low = (left, d0, 0) if way < 0 else (left, d1, 0)
                    self.grid(zinc, low, (0, 0, tall), (0, -way * (d1 - d0), 0), 0.016)
            self.lip(x, inwards)
        self.box(zinc, (0.0, WIDE), (DEEP - 0.0012, DEEP), (0.0, HIGH))
        self.back()
        # The lid of the discs, that stays: with its vents and what its places are called.
        self.grid(zinc, (0.0, 0.004, HIGH), (WIDE, 0, 0), (0, CAGE, 0), 0.010)
        self.box(zinc, (0.0, WIDE), (0.004, 0.004 + CAGE), (HIGH - 0.0012, HIGH - 0.0002))
        self.vents((0.018, 0.420), (0.134, 0.146), HIGH + 0.00015)
        for x in (0.010, 0.150, 0.290, WIDE - 0.010):
            self.screw(x, 0.014, HIGH)
        # Its edge is bent down, from under it: as high as it, the two were in the same place.
        self.box(zinc, (0.0, WIDE), (0.004 + CAGE - 0.0014, 0.004 + CAGE - 0.0002), (HIGH - 0.012, HIGH - 0.0012))  # fmt: skip

    def lip(self, x, inwards):
        """Its edge, bent inwards and down again, and there the lid slides: the slots its hooks
        go into are cut through, and one sees how thick the sheet is."""
        zinc, thick, begins = "server zinc", 0.0010, 0.156
        slots = [(d, d + 0.013) for d in np.arange(0.19, DEEP - 0.015, 0.085)]
        cuts = sorted({begins, DEEP, *(d for slot in slots for d in slot)})
        deeps = [d for a, b in zip(cuts, cuts[1:]) for d in np.linspace(a, b, int(math.ceil((b - a) / 0.016)) + 1)[:-1]]  # fmt: skip
        deeps.append(DEEP)
        inner, a, b = 0.0085, 0.0030, 0.0066
        turns = np.linspace(0, math.pi / 2, 5)

        def strip(across, looks, along=deeps):
            self.sheet(zinc, [[(x + off * inwards, d, h) for off, h in across] for d in along], looks)  # fmt: skip

        up = (0, 0, 1)
        strip([(BEND * (1 - math.cos(t)), HIGH - BEND * (1 - math.sin(t))) for t in turns] + [(a, HIGH)], (-inwards, 0, 1))  # fmt: skip
        strip([(b, HIGH)] + [(inner - BEND * (1 - math.sin(t)), HIGH - BEND * (1 - math.cos(t))) for t in turns] + [(inner, HIGH - 0.0044)], (inwards, 0, 1))  # fmt: skip
        strip([(inner - thick, HIGH - 0.0044), (inner, HIGH - 0.0044)], (0, 0, -1))
        strip([(inner - thick, HIGH - 0.0044), (inner - thick, HIGH - thick)], (-inwards, 0, 0))
        strip([(0.0012, HIGH - thick), (a, HIGH - thick)], (0, 0, -1))
        strip([(b, HIGH - thick), (inner - thick, HIGH - thick)], (0, 0, -1))
        for d0, d1 in zip([begins, *(slot[1] for slot in slots)], [*(slot[0] for slot in slots), DEEP]):  # fmt: skip
            along = [d for d in deeps if d0 - 1e-9 <= d <= d1 + 1e-9]
            strip([(a, HIGH), (b, HIGH)], up, along)
            strip([(a, HIGH - thick), (b, HIGH - thick)], (0, 0, -1), along)
        for d0, d1 in slots:
            for off, looks in ((a, inwards), (b, -inwards)):
                strip([(off, HIGH - thick), (off, HIGH)], (looks, 0, 0), (d0, d1))
            for d, looks in ((d0, 1), (d1, -1)):
                self.sheet(zinc, [[(x + off * inwards, d, h) for off in (a, b)] for h in (HIGH - thick, HIGH)], (0, looks, 0))  # fmt: skip

    def back(self):
        """Its back wall, from inside: what is open for each card, with the bright bracket that
        holds it, and all the holes the hot air goes out by."""
        d = DEEP - 0.00135

        def hole(x, h, r, sides=6):
            ring = [(x + r * math.cos(a), d, h + r * math.sin(a)) for a in [2 * math.pi * k / sides for k in range(sides)]]  # fmt: skip
            self.add("server dark", ring, [tuple(range(sides))])

        # From the lying card's bracket to the standing one's, and the empty places between.
        for a, b, low, high in ((0.0935, 0.2025, 0.0500, 0.0690), (0.0445, 0.0675, 0.0120, 0.0780), (0.0130, 0.0330, 0.0120, 0.0780)):  # fmt: skip
            self.box("server chrome", (a, b), (d - 0.0010, d), (low, high), 0.0003)
            for x, h in ((a + 0.0035, high - 0.0035), (b - 0.0035, high - 0.0035)):
                self.pipe("server steel", [(x, d - 0.0010, h), (x, d - 0.0030, h)], 0.0024, 14)
        for k in range(5):
            # The one of the place where there is none is all slots.
            h = 0.0200 + k * 0.0100
            self.add("server dark", [(0.0170, d - 0.0012, h), (0.0290, d - 0.0012, h), (0.0290, d - 0.0012, h + 0.0050), (0.0170, d - 0.0012, h + 0.0050)], [(0, 1, 2, 3)])  # fmt: skip
        for row in range(3):
            for k in range(25):
                hole(0.0960 + k * 0.0042 + 0.0021 * (row % 2), 0.0730 + row * 0.0036, 0.0016)
        for row in range(6):
            for k in range(28):
                hole(0.0760 + k * 0.0044 + 0.0022 * (row % 2), 0.0180 + row * 0.0038, 0.0017)

    def front(self):
        """Eight discs in their carriers, one half out, and over them what tells how it is."""
        resin = "server black resin"
        self.box("server slate", (-0.0225, WIDE + 0.0225), (-0.0015, 0.0), (0.0, HIGH), 0.0004)
        for x in (-0.0215, WIDE + 0.0045):
            # What it is held by, and what one pulls to take it out.
            self.box(resin, (x, x + 0.017), (-0.020, -0.0015), (0.002, HIGH - 0.002), 0.003)
            self.box("server blue touch", (x + 0.004, x + 0.013), (-0.0212, -0.020), (0.032, 0.050), 0.0005)  # fmt: skip
        each, tall = 0.1078, 0.0286
        for place in range(8):
            column, row = place % 4, place // 4
            x, h = 0.0036 + column * each, 0.0040 + (1 - row) * (tall + 0.0008)
            out = -0.070 if place == 1 else 0.0
            self.carrier(place, x, h, each - 0.0022, tall, out)
        low = 0.0040 + 2 * tall + 0.0030
        self.box(resin, (0.002, WIDE - 0.002), (-0.0090, -0.0015), (low, HIGH - 0.0012), 0.0012)
        for k in range(38):
            # Two rows of holes to breathe by.
            x = 0.142 + k * 0.0052
            for row in range(3):
                self.hole((x + (0.0026 if row % 2 else 0.0), low + 0.0050 + row * 0.0046), 0.0019)
        self.box("server screen", (0.052, 0.094), (-0.0093, -0.0089), (low + 0.0045, HIGH - 0.0065))
        self.words.append(("SLX-07  OPEN", 0.0062, self(0.073, -0.0096, (low + HIGH) / 2 - 0.0008), "front", "server ink"))  # fmt: skip
        ring = [(0.024 + 0.0052 * math.cos(a), -0.0094, (low + HIGH) / 2 + 0.0052 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 25)]  # fmt: skip
        self.pipe("server green pilot", ring, 0.00055, 6, False)
        for k, colour in enumerate(("green", "blue", "amber")):
            self.box(f"server {colour} pilot", (0.108 + k * 0.007, 0.1106 + k * 0.007), (-0.0094, -0.0090), (low + 0.0085, low + 0.0111))  # fmt: skip
        self.words.append(("SLX 2091", 0.0085, self(0.388, -0.0092, (low + HIGH) / 2 - 0.0008), "front", "server print"))  # fmt: skip

    def hole(self, at, r):
        """In its front, that looks the other way as `flat` does."""
        x, h = at
        ring = [(x + r * math.cos(a), -0.0092, h + r * math.sin(a)) for a in [math.pi * k / 3 for k in range(6)]]  # fmt: skip
        self.add("server dark", ring, [tuple(range(6))])

    def carrier(self, place, x, h, wide, tall, out):
        resin = "server black resin"
        front = -0.0110 + out
        self.box(resin, (x, x + wide), (front, front + 0.0095), (h, h + tall), 0.0012)
        self.box("server lever", (x + 0.020, x + wide - 0.004), (front - 0.0022, front), (h + 0.0035, h + tall - 0.0035), 0.0010)  # fmt: skip
        for k in range(9):
            left = x + 0.026 + k * 0.0066
            self.box("server dark", (left, left + 0.0046), (front - 0.00235, front - 0.0021), (h + 0.0065, h + tall - 0.0065))  # fmt: skip
        self.box("server orange tab", (x + 0.0045, x + 0.0125), (front - 0.0016, front), (h + 0.0050, h + 0.0130), 0.0006)  # fmt: skip
        label = x + wide - 0.0205
        self.box("server label", (label, label + 0.0150), (front - 0.0024, front - 0.0022), (h + 0.0080, h + tall - 0.0080))  # fmt: skip
        self.words.append((f"4TB\n{place}", 0.0046, self(label + 0.0075, front - 0.0026, h + tall / 2 - 0.0006), "front", "server ink"))  # fmt: skip
        for k, colour in enumerate(("green", "blue")):
            if out and k:
                continue
            self.box(f"server {colour} pilot", (x + 0.0050, x + 0.0072), (front - 0.0004, front - 0.0001), (h + 0.0170 + k * 0.0045, h + 0.0186 + k * 0.0045))  # fmt: skip
        # The disc, and the two arms that hold it.
        begins = front + 0.0095
        for left in (x + 0.0005, x + wide - 0.0025):
            self.box("server steel", (left, left + 0.0020), (begins, begins + 0.140), (h + 0.001, h + 0.018))  # fmt: skip
        if not out:
            return
        a, b = x + 0.0030, x + wide - 0.0030
        self.box("server aluminium", (a, b), (begins + 0.002, begins + 0.147), (h + 0.0015, h + 0.0215), 0.0012)  # fmt: skip
        self.box("server chrome", (a + 0.003, b - 0.003), (begins + 0.004, begins + 0.140), (h + 0.0215, h + 0.0228), 0.0008)  # fmt: skip
        self.box("server label", (a + 0.012, b - 0.012), (begins + 0.014, begins + 0.064), (h + 0.0228, h + 0.0230))  # fmt: skip
        middle = (a + b) / 2
        # What is read first is furthest from whoever reads it.
        self.say("SLX DISK  4 TB", 0.0078, (middle, begins + 0.054, h + 0.0231))
        self.say("7200 rpm   SN 0451-1991", 0.0042, (middle, begins + 0.043, h + 0.0231))
        self.bars(middle - 0.030, middle + 0.030, begins + 0.024, begins + 0.036, h + 0.0231)
        for px in (a + 0.007, b - 0.007):
            for d in (begins + 0.009, begins + 0.070):
                self.screw(px, d, h + 0.0226, 0.0021)

    def bars(self, a, b, d0, d1, h):
        """The bars of a label, that a machine reads."""
        x = a
        while x < b:
            thick = float(self.rng.choice((0.0004, 0.0008, 0.0012)))
            self.flat("server ink", [(x, d0), (x + thick, d0), (x + thick, d1), (x, d1)], h)
            x += thick + float(self.rng.choice((0.0005, 0.0009)))

    # -- from the discs to the fans ---------------------------------------------------------

    def plugs(self):
        """The board the discs plug into, seen from behind."""
        d = PLUGS
        self.box("server board", (0.006, WIDE - 0.006), (d, d + 0.0018), (0.004, 0.064))
        back = d + 0.0018
        for k in range(4):
            x = 0.057 + k * 0.1078
            for h in (0.012, 0.041):
                # Where the air goes through, and what is soldered between.
                for off in (-0.034, 0.016):
                    self.box("server dark", (x + off, x + off + 0.018), (back, back + 0.0002), (h, h + 0.013))  # fmt: skip
            for n in range(6):
                self.box("server chip", (x - 0.012 + n * 0.004, x - 0.0095 + n * 0.004), (back, back + 0.0011), (0.031, 0.0345))  # fmt: skip
        for x in (0.2065, 0.2305):
            # Where the flat ones come in.
            self.box("server chrome", (x - 0.0105, x + 0.0105), (back, back + 0.0125), (0.0440, 0.0545), 0.0006)  # fmt: skip
        for x in (0.404, 0.424):
            self.box("server white resin", (x - 0.0085, x + 0.0085), (back, back + 0.0110), (0.0150, 0.0256), 0.0006)  # fmt: skip
        self.light(0.150, d + 0.0009, 0.064, "green")

    def fan(self, k):
        """Sixty millimetres, in its frame, with what takes it out: its blades turn."""
        resin, (front, deep) = "server black resin", FANS
        left = 0.0085 + k * 0.0628 + (0.0430 if k >= 3 else 0.0)
        wide, low = 0.0600, 0.0040
        x, h, r = left + wide / 2, low + wide / 2, 0.0282
        many = 48
        for d, looks in ((front, -1), (front + deep, 1)):
            # A square with a round hole: from each point of the circle out to the edge.
            inner, outer = [], []
            for n in range(many):
                a = 2 * math.pi * n / many
                c, s = math.cos(a), math.sin(a)
                far = wide / 2 / max(abs(c), abs(s))
                inner.append((x + r * c, d, h + r * s))
                outer.append((x + far * c, d, h + far * s))
            faces = [(n, many + n, many + (n + 1) % many, (n + 1) % many) for n in range(many)]
            self.add(resin, inner + outer, faces if looks < 0 else [f[::-1] for f in faces])
        # Inside, where the air goes, and outside its four sides.
        steps = [front, front + 0.012, front + 0.026, front + deep]
        ring = [(x + r * math.cos(2 * math.pi * n / many), d, h + r * math.sin(2 * math.pi * n / many)) for d in steps for n in range(many)]  # fmt: skip
        faces = [(s * many + n, s * many + (n + 1) % many, (s + 1) * many + (n + 1) % many, (s + 1) * many + n) for s in range(3) for n in range(many)]  # fmt: skip
        self.add(resin, ring, faces)
        a, b = left, left + wide
        self.grid(resin, (a, front, low + wide), (wide, 0, 0), (0, deep, 0), 0.010)
        self.grid(resin, (a, front, low), (0, 0, wide), (0, deep, 0), 0.012)
        self.grid(resin, (b, front, low), (0, deep, 0), (0, 0, wide), 0.012)
        # The guard at both sides, that no finger gets past.
        for d in (front - 0.0016, front + deep + 0.0016):
            for ring in (0.0125, 0.0180, 0.0235, 0.0288):
                self.pipe("server chrome", [(x + ring * math.cos(t), d, h + ring * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 41)], 0.00055, 6, False)  # fmt: skip
            for n in range(4):
                t = math.pi * (n / 2 + 0.25)
                self.pipe("server chrome", [(x + q * math.cos(t), d - 0.0004, h + q * math.sin(t)) for q in (0.0125, 0.0345)], 0.0007, 6)  # fmt: skip
        # What one takes it out by, with its number.
        middle = front + deep / 2
        self.pipe(resin, bent([(a + 0.009, middle, low + wide), (a + 0.012, middle, low + wide + 0.0105), (x, middle, low + wide + 0.0130), (b - 0.012, middle, low + wide + 0.0105), (b - 0.009, middle, low + wide)], 6), 0.0019, 8)  # fmt: skip
        self.box("server orange tab", (x - 0.0090, x + 0.0090), (middle - 0.0042, middle + 0.0042), (low + wide + 0.0112, low + wide + 0.0152), 0.0010)  # fmt: skip
        self.say(f"FAN {k + 1}", 0.0050, (x, middle, low + wide + 0.0153), mat="print")
        self.light(b - 0.0060, front + 0.0060, low + wide, "green")
        self.rotor(x, middle, h)

    def rotor(self, x, d, h):
        """Seven blades that are bent and go aslant, on their hub."""
        heap = Heap()
        own = Frame(heap, self(x, d, h), *self.ways)
        phase = float(self.rng.uniform(0, 2 * math.pi))
        for blade in range(7):
            rows = []
            for r in np.linspace(0.0128, 0.0270, 6):
                share = (r - 0.0128) / 0.0142
                row = []
                for t in np.linspace(0, 1, 7):
                    # Further aslant by the hub than at its tip, and hollow as a spoon.
                    a = phase + 2 * math.pi * blade / 7 + 0.35 * share + (t - 0.5) * (0.86 + 0.10 * share)  # fmt: skip
                    along = (0.5 - t) * (0.0185 - 0.0060 * share) + 0.0022 * math.sin(math.pi * t)
                    row.append(own(r * math.cos(a), along, r * math.sin(a)))
                rows.append(row)
            heap.cloth("server blade", rows, thick=0.0009)
        axis = "y"
        at = own(0, 0.0125, 0)
        heap.turned("server blade", at, [(0.0, 0.0), (0.0118, 0.0), (0.0132, 0.0016), (0.0132, 0.0235), (0.0118, 0.0250), (0.0, 0.0250)], 40, axis)  # fmt: skip
        # A sticker on its hub, a little to one side: by it one sees that it turns.
        for side in (-1, 1):
            ring = [(0.0085 * math.cos(a), side * 0.01265, 0.0085 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 29)[:-1]]  # fmt: skip
            faces = [tuple(range(28))]
            own.add("server blade label", ring, faces if side < 0 else [faces[0][::-1]])
            for k in range(3):
                x0, z0 = -0.0045, -0.0030 + k * 0.0028
                four = [(x0, side * 0.01275, z0), (x0 + 0.0090 - 0.0024 * k, side * 0.01275, z0), (x0 + 0.0090 - 0.0024 * k, side * 0.01275, z0 + 0.0010), (x0, side * 0.01275, z0 + 0.0010)]  # fmt: skip
                own.add("server blade", four, [(0, 1, 2, 3) if side < 0 else (3, 2, 1, 0)])
        self.rotors.append((heap, self(x, d, h), (0.0, 1.0, 0.0), FAST * (1 + 0.04 * (len(self.rotors) % 3 - 1))))  # fmt: skip

    # -- the board ------------------------------------------------------------------------

    def board(self):
        self.box("server board", (0.0045, WIDE - 0.0045), (BOARD, DEEP - 0.004), (TOP - 0.0018, TOP - 0.0001))  # fmt: skip
        self.grid("server board", (0.0045, BOARD, TOP), (WIDE - 0.009, 0, 0), (0, DEEP - 0.004 - BOARD, 0), 0.0065)  # fmt: skip
        for x, d in ((0.010, 0.275), (0.010, 0.455), (0.2185, 0.300), (0.2185, 0.480), (0.427, 0.462), (0.012, 0.703), (0.245, 0.703)):  # fmt: skip
            self.disc("server chrome", x, d, TOP + 0.0001, 0.0048, 18)
            self.screw(x, d, TOP + 0.0001)
            self.busy.append((x - 0.006, d - 0.006, x + 0.006, d + 0.006))

    def takes(self, x0, d0, x1, d1):
        self.busy.append((x0, d0, x1, d1))

    def free(self, x, d, r=0.0012):
        return not any(a - r < x < c + r and b - r < d < e + r for a, b, c, e in self.busy)

    def processor(self, n, x):
        """What takes the heat away: a foot of copper, four pipes that come out of it and go
        back in higher up, and forty-four leaves of aluminium a third of a millimetre thick."""
        front, long = SINK
        self.takes(x - 0.046, front - 0.006, x + 0.046, front + long + 0.006)
        half, foot = 0.0330, TOP + 0.0105
        self.box("server black resin", (x - 0.040, x + 0.040), (front - 0.004, front + long + 0.004), (TOP, TOP + 0.0042), 0.0008)  # fmt: skip
        self.box("server steel", (x - 0.0385, x + 0.0385), (front - 0.002, front + long + 0.002), (TOP + 0.0042, TOP + 0.0056), 0.0004)  # fmt: skip
        self.box("server copper", (x - half, x + half), (front + 0.012, front + long - 0.012), (TOP + 0.0056, foot), 0.0008)  # fmt: skip
        top = 0.0665
        many = 40
        for k in range(many):
            left = x - half + (2 * half) * k / (many - 1)
            # At the four corners they are cut, for the screws to go down.
            cut = 0.0150 if abs(left - x) > half - 0.0105 else 0.0
            self.leaf(left, front + cut, front + long - cut, foot + 0.0004, top, k)
        for k, d in enumerate((0.026, 0.042, 0.058, 0.074)):
            high = foot + (0.0200 if k % 2 else 0.0370)
            r = 0.0027
            for side in (-1, 1):
                edge = x + side * half
                way = [(edge - side * 0.010, front + d, foot - 0.0010), (edge + side * 0.0010, front + d, foot - 0.0010), (edge + side * 0.0068, front + d, foot + 0.0045), (edge + side * 0.0072, front + d, (foot + high) / 2), (edge + side * 0.0060, front + d, high - 0.0045), (edge + side * 0.0005, front + d, high), (edge - side * 0.012, front + d, high)]  # fmt: skip
                self.pipe("server copper", bent(way, 9), r, 24)
                # Its end, that was shut with a drop of tin.
            self.pipe("server copper", [(x - half + 0.010, front + d, high), (x + half - 0.010, front + d, high)], r, 14)  # fmt: skip
        for sx in (-1, 1):
            for end in (0.0070, long - 0.0070):
                px, d = x + sx * 0.0285, front + end
                self.pipe("server steel", [(px, d, TOP + 0.005), (px, d, TOP + 0.0330)], 0.0018, 10)
                # The spring that presses it just as hard as it has to.
                coil = [(px + 0.0034 * math.cos(a), d + 0.0034 * math.sin(a), TOP + 0.0085 + 0.0170 * a / (12 * math.pi)) for a in np.linspace(0, 12 * math.pi, 97)]  # fmt: skip
                self.pipe("server chrome", coil, 0.00055, 5)
                self.screw(px, d, TOP + 0.0260, 0.0050, "server steel")
        # A sticker on its leaves, as thin as they are.
        self.box("server label", (x - 0.0180, x + 0.0180), (front + 0.038, front + 0.062), (top + 0.0002, top + 0.0004))  # fmt: skip
        self.say(f"CPU {n}", 0.0088, (x, front + 0.0535, top + 0.0005))
        self.say("HOT  -  32 cores  2.45 GHz", 0.0024, (x, front + 0.0435, top + 0.0005))

    def leaf(self, x, d0, d1, h0, h1, k):
        """One of them, in squares for the light to go down between them, and folded at its top
        over the next one."""
        thick, rows, along = 0.00034, 5, 7
        mat = "server aluminium"
        heights = [h0 + (h1 - h0) * (n / rows) ** 0.75 for n in range(rows + 1)]
        deeps = np.linspace(d0, d1, along + 1)
        for side in (-1, 1):
            points = [(x + side * thick / 2, d, h) for h in heights for d in deeps]
            row = along + 1
            faces = [(r * row + c, r * row + c + 1, (r + 1) * row + c + 1, (r + 1) * row + c) for r in range(rows) for c in range(along)]  # fmt: skip
            self.add(mat, points, faces if side > 0 else [f[::-1] for f in faces])
        a, b = x - thick / 2, x + thick / 2
        self.add(mat, [(a, d0, h1), (b, d0, h1), (b, d1, h1), (a, d1, h1)], [(0, 1, 2, 3)])
        self.add(mat, [(a, d0, h0), (b, d0, h0), (b, d0, h1), (a, d0, h1)], [(0, 1, 2, 3)])
        self.add(mat, [(a, d1, h0), (b, d1, h0), (b, d1, h1), (a, d1, h1)], [(3, 2, 1, 0)])
        for share in (0.16, 0.38, 0.62, 0.84):
            d = d0 + (d1 - d0) * share
            self.box(mat, (x, x + 0.0013), (d - 0.0030, d + 0.0030), (h1 - 0.0004, h1 - 0.0001))

    def modules(self, n, x):
        """Twelve to each processor, six at each side, and one that isn't there."""
        front, long = MODULES
        for side in (-1, 1):
            edge = x + side * (0.0462 if side > 0 else 0.0462)
            low = min(edge, edge + side * PITCH * (EACH_SIDE - 1)) - 0.004
            self.takes(low, front - 0.008, low + PITCH * (EACH_SIDE - 1) + 0.008, front + long + 0.008)  # fmt: skip
            for k in range(EACH_SIDE):
                left = edge + side * k * PITCH
                empty = (n, side, k) == CHANGED
                self.socket(left, k, empty)
                if empty:
                    continue
                own = Frame(self.heap, self(left, front, TOP + 0.0052), (0, -1, 0), (0, 0, 1), (-1, 0, 0))  # fmt: skip
                outer = k in (0, EACH_SIDE - 1) or (n, side) == CHANGED[:2]
                self.module(own, outer)
            name = "ABCD"[2 * n + (side > 0)]
            self.say(f"DIMM {name}1-{name}{EACH_SIDE}", 0.0036, (low + PITCH * (EACH_SIDE - 1) / 2 + 0.004, front + long + 0.0125, TOP + 0.0002), mat="print")  # fmt: skip

    def socket(self, x, k, empty):
        front, long = MODULES
        mat = "server black resin" if k % 2 else "server blue touch"
        for side in (-1, 1):
            a, b = sorted((x + side * 0.0009, x + side * 0.0031))
            self.box(mat, (a, b), (front - 0.0035, front + long + 0.0035), (TOP, TOP + 0.0088), 0.0004)  # fmt: skip
        self.box("server dark", (x - 0.0009, x + 0.0009), (front - 0.0035, front + long + 0.0035), (TOP, TOP + 0.0030))  # fmt: skip
        if empty:
            # What there is at the bottom, that touches the gold of the module.
            for n in range(60):
                d = front + 0.004 + n * (long - 0.008) / 59
                for px in (x - 0.0008, x + 0.0005):
                    self.box("server gold", (px, px + 0.0003), (d - 0.0004, d + 0.0004), (TOP + 0.0030, TOP + 0.0072))  # fmt: skip
        for end, way in ((front - 0.0035, -1), (front + long + 0.0035, 1)):
            # The two that hold it: shut on its notches, or open.
            low, high = end, end + way * 0.0062
            self.box("server black resin", (x - 0.0033, x + 0.0033), tuple(sorted((low, high))), (TOP, TOP + 0.0125), 0.0005)  # fmt: skip
            lean = 0.0125 if empty else -0.0012
            foot, tall = end + way * 0.0030, 0.0190
            verts = []
            for h, off in ((TOP + 0.0085, 0.0), (TOP + 0.0085 + tall, lean)):
                for px, d in ((-0.0024, -0.0024), (0.0024, -0.0024), (0.0024, 0.0024), (-0.0024, 0.0024)):  # fmt: skip
                    verts.append((x + px, foot + way * off + d, h))
            faces = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]
            self.add("server white resin", verts, faces)
            tip = foot + way * lean
            self.box("server white resin", (x - 0.0030, x + 0.0030), tuple(sorted((tip - way * 0.0020, tip + way * 0.0052))), (TOP + 0.0085 + tall - 0.0004, TOP + 0.0108 + tall), 0.0005)  # fmt: skip

    def module(self, own, outer, lies=False):
        """One of memory, from an end to the other, up, and out of the side one sees: with its
        chips, its gold and what it says."""
        long, thick = MODULES[1], 0.0013
        own.box("server memory", (0, long), (0, TALL), (-thick / 2, thick / 2))
        faces = ((1,), (-1,)) if outer else ((1,), (-1,))
        for (side,) in faces:
            skin = side * thick / 2
            out = lambda far, skin=skin, side=side: tuple(sorted((skin, skin + side * far)))  # noqa: E731, E501
            for k in range(10):
                if k == 5:
                    # The one that keeps the others in step, in the middle.
                    own.box("server chip", (long / 2 - 0.0045, long / 2 + 0.0045), (0.0095, 0.0150), out(0.0009))  # fmt: skip
                    continue
                at = 0.0050 + k * 0.0112 if k < 5 else long - 0.0050 - (9 - k) * 0.0126 - 0.0088
                own.box("server chip", (at, at + 0.0088), (0.0125, 0.0250), out(0.0011))
            if not outer:
                own.box("server gold", (0.004, long - 0.004), (0.0006, 0.0034), out(0.00005))
                continue
            for k in range(118):
                # Its contacts, and the notch by which it only goes in one way.
                at = 0.0040 + k * 0.001062
                if 0.0700 < at < 0.0730:
                    continue
                own.box("server gold", (at, at + 0.00072), (0.0005, 0.0036), out(0.00012))
            for k in range(34):
                at = 0.0065 + k * 0.0036
                own.box("server chip tan", (at, at + 0.0010), (0.0072, 0.0078), out(0.00045))
                own.box("server chip tan", (at + 0.0013, at + 0.0023), (0.0072, 0.0078), out(0.00045))  # fmt: skip
            if side > 0 or lies:
                own.box("server label", (0.0182, 0.0534), (0.0118, 0.0258), out(0.00125))

    def shroud(self):
        """What takes the air from the fans to where it is wanted, in two halves for the flat
        cables to go between them. Over the second processor it is whole; over the first one
        it is cut short, for one to see how it is done."""
        mat, thick = "server shroud", 0.0014
        begins = FANS[0] + FANS[1] + 0.0030
        for n, (a, b, ends) in enumerate(((0.0035, 0.1965, 0.2985), (0.2410, 0.4335, 0.3560))):
            top = 0.0735
            self.grid(mat, (a, begins, top), (b - a, 0, 0), (0, ends - begins, 0), 0.009)
            self.box(mat, (a, b), (begins, ends), (top - thick, top - 0.0001))
            for x in (a, b - thick):
                self.box(mat, (x, x + thick), (begins, ends), (TOP + 0.030, top - thick))
            # Its ribs, and the arrows that say which way the air goes.
            for k in (1, 2, 4, 5) if n else range(1, 6):
                x = a + (b - a) * k / 6
                self.box(mat, (x - 0.0006, x + 0.0006), (begins + 0.002, ends - 0.002), (top, top + 0.0012))  # fmt: skip
            for k in (0, 2, 4):
                x, d = a + (b - a) * (k + 0.5) / 6, (begins + 0.006)
                self.flat("server print", [(x - 0.0045, d), (x + 0.0045, d), (x, d + 0.0080)], top + 0.0002)  # fmt: skip
                self.flat("server print", [(x - 0.0014, d - 0.0040), (x + 0.0014, d - 0.0040), (x + 0.0014, d), (x - 0.0014, d)], top + 0.0002)  # fmt: skip
            self.box("server blue touch", ((a + b) / 2 - 0.0105, (a + b) / 2 + 0.0105), (ends - 0.0125, ends - 0.0025), (top, top + 0.0022), 0.0008)  # fmt: skip
        self.box("server label", (0.306, 0.368), (0.3180, 0.3400), (top, top + 0.0002))
        self.say("AIR FLOW   KEEP IN PLACE", 0.0042, (0.337, 0.3330, top + 0.0003))
        self.say("Close within 5 min", 0.0036, (0.337, 0.3250, top + 0.0003))

    def supplies(self):
        """Two that come out by the back, so that one can be changed with the other going."""
        zinc = "server zinc"
        for x in (0.2620, 0.3490):
            wide, low, tall = 0.0840, TOP + 0.0010, 0.0400
            a, b, d0, d1 = x, x + wide, 0.5080, DEEP - 0.0030
            self.takes(a, d0 - 0.022, b, d1)
            top = low + tall
            self.grid(zinc, (a, d0, top), (wide, 0, 0), (0, d1 - d0, 0), 0.010)
            self.box(zinc, (a, b), (d0, d1), (low, top - 0.0002))
            self.vents((a + 0.008, b - 0.008), (d0 + 0.008, d0 + 0.030), top + 0.0002)
            self.box("server label", (a + 0.006, b - 0.006), (d0 + 0.045, d0 + 0.128), (top + 0.0001, top + 0.0003))  # fmt: skip
            middle, at = (a + b) / 2, top + 0.0004
            self.say("SLX POWER 800 W", 0.0074, (middle, d0 + 0.1190, at))
            for k, words in enumerate(("INPUT 100-240 V~  10 A  50/60 Hz", "OUTPUT +12 V  66.7 A   +12 VSB  2 A", "EFFICIENCY 94 %   MADE FOR A MUSEUM")):  # fmt: skip
                self.say(words, 0.0034, (middle, d0 + 0.1090 - k * 0.0058, at))
            self.bars(a + 0.014, a + 0.052, d0 + 0.074, d0 + 0.084, at)
            sign = (b - 0.021, d0 + 0.072)
            self.flat("server yellow tab", [(sign[0] - 0.009, sign[1]), (sign[0] + 0.009, sign[1]), (sign[0], sign[1] + 0.0155)], at)  # fmt: skip
            self.say("!", 0.0110, (sign[0], sign[1] + 0.0055, at + 0.0001))
            self.say("NO USER-SERVICEABLE PARTS INSIDE", 0.0032, (middle, d0 + 0.0600, at))
            # What it plugs into, on the board.
            self.box("server black resin", (a + 0.010, b - 0.010), (d0 - 0.0200, d0 - 0.0010), (TOP, TOP + 0.0210), 0.0008)  # fmt: skip
            # Its contacts go into it, and all one sees are the ribs of its plug.
            for k in range(9):
                px = a + 0.0140 + k * 0.0066
                self.box("server black resin", (px, px + 0.0030), (d0 - 0.0190, d0 - 0.0020), (TOP + 0.0208, TOP + 0.0222), 0.0004)  # fmt: skip
            self.light(b - 0.0100, d0 + 0.0380, top, "green", (0.0022, 0.0022, 0.0009))
        self.box("server steel", (0.3462, 0.3488), (0.486, DEEP - 0.003), (TOP, TOP + 0.0560))

    def cards(self):
        """The one of the network, that lies on its riser; the one of the discs, that stands
        in the board; and the places where there is none."""
        for k, x in enumerate((0.0230, 0.0560, 0.2440)):
            length = 0.056 if k == 0 else 0.089
            self.takes(x - 0.004, 0.548, x + 0.004, 0.548 + length)
            for side in (-1, 1):
                a, b = sorted((x + side * 0.0009, x + side * 0.0038))
                self.box("server black resin" if k else "server blue touch", (a, b), (0.548, 0.548 + length), (TOP, TOP + 0.0112), 0.0004)  # fmt: skip
            self.box("server dark", (x - 0.0009, x + 0.0009), (0.548, 0.548 + length), (TOP, TOP + 0.0040))  # fmt: skip
        # The one of the discs: its chip under its own leaves, and what keeps it alive.
        x, low = 0.0560, TOP + 0.0060
        self.box("server black board", (x - 0.0008, x + 0.0008), (0.468, 0.668), (low + 0.004, low + 0.0560))  # fmt: skip
        self.box("server gold", (x - 0.0009, x + 0.0009), (0.550, 0.635), (low, low + 0.0050))
        skin = x - 0.0008
        self.box("server black resin", (skin - 0.0030, skin), (0.572, 0.608), (low + 0.018, low + 0.054))  # fmt: skip
        for k in range(12):
            h = low + 0.0190 + k * 0.0030
            self.box("server aluminium", (skin - 0.0150, skin - 0.0030), (0.573, 0.607), (h, h + 0.0009))  # fmt: skip
        for k in range(5):
            d = 0.520 + k * 0.0090
            self.box("server chip", (skin - 0.0011, skin), (d, d + 0.0070), (low + 0.012, low + 0.0225))  # fmt: skip
        for k in range(4):
            self.can(skin, 0.625 + k * 0.0092, low + 0.046, 0.0038, 0.0060, "-x")
        for d, _x, _high in FLAT:
            # The flat cables come out of its top.
            self.box("server chrome", (x - 0.0050, x + 0.0050), (d - 0.0087, d + 0.0087), (low + 0.0480, low + 0.0570), 0.0005)  # fmt: skip
        self.box("server steel", (x - 0.0100, x + 0.0100), (DEEP - 0.0040, DEEP - 0.0028), (low, low + 0.0680))  # fmt: skip
        # The one of the network, and what it stands on.
        riser = 0.2080
        self.takes(riser - 0.004, 0.514, riser + 0.004, 0.680)
        self.box("server board", (riser - 0.0008, riser + 0.0008), (0.514, 0.680), (TOP + 0.004, 0.0760))  # fmt: skip
        self.box("server black resin", (riser - 0.0040, riser + 0.0040), (0.518, 0.607), (TOP, TOP + 0.0110), 0.0004)  # fmt: skip
        self.box("server zinc", (riser + 0.0045, riser + 0.0057), (0.512, DEEP - 0.0030), (0.020, HIGH - 0.0050))  # fmt: skip
        self.box("server blue touch", (riser + 0.0010, riser + 0.0100), (0.5250, 0.5550), (HIGH - 0.0050, HIGH - 0.0015), 0.0008)  # fmt: skip
        h, a, b = CARD, 0.0960, 0.2000
        self.box("server black board", (a, b), (0.5300, 0.6960), (h - 0.0016, h - 0.0001))
        self.grid("server black board", (a, 0.5300, h), (b - a, 0, 0), (0, 0.1660, 0), 0.0065)
        self.box("server black resin", (b, b + 0.0072), (0.5500, 0.6390), (h - 0.0060, h + 0.0050), 0.0005)  # fmt: skip
        self.sink(0.1480, 0.5900, h, 0.040, 0.0125, 15, "server aluminium")
        for k, x in enumerate((0.1130, 0.1300)):
            # Where the fibre comes in, in cages of steel with their holes.
            self.box("server chrome", (x - 0.0072, x + 0.0072), (0.6440, DEEP - 0.0030), (h, h + 0.0098), 0.0005)  # fmt: skip
            self.vents((x - 0.0045, x + 0.0045), (0.6500, 0.6720), h + 0.0099, 0.0011, 0.0045)
            self.light(x, 0.6380, h, "green" if k else "blue")
        for k in range(5):
            self.can(0.1090 + k * 0.0100, 0.5400, h, 0.0040, 0.0062)
        for k in range(4):
            self.chip(0.1760, 0.5480 + k * 0.0180, h, 0.0100, 0.0120, None)
        self.scatter((0.0990, 0.1960), (0.5340, 0.6400), h, 120, ((0.126, 0.568, 0.170, 0.612), (0.103, 0.533, 0.156, 0.547), (0.168, 0.540, 0.184, 0.612), (0.130, 0.624, 0.199, 0.637)))  # fmt: skip
        self.say("SLX NET  2 x 25 Gb/s", 0.0052, (0.1660, 0.6300, h + 0.0002), mat="print")

    def sink(self, x, d, h, wide, tall, many, mat):
        """A small one, of leaves that stand on their foot, with its two pins."""
        half = wide / 2
        self.box("server chip", (x - half * 0.8, x + half * 0.8), (d - half * 0.8, d + half * 0.8), (h, h + 0.0022))  # fmt: skip
        self.box(mat, (x - half, x + half), (d - half, d + half), (h + 0.0022, h + 0.0044), 0.0004)
        for k in range(many):
            left = x - half + (wide - 0.0010) * k / (many - 1)
            self.box(mat, (left, left + 0.0010), (d - half, d + half), (h + 0.0044, h + tall))

    # -- what is soldered on it ----------------------------------------------------------------

    def can(self, x, d, h, r, tall, way="z"):
        """A capacitor: a can of aluminium with a black mark at one side and its three cuts."""
        self.heap.turned("server aluminium", self(x, d, h), [(r, 0.0), (r, tall * 0.10), (r * 0.94, tall * 0.14), (r, tall * 0.18), (r, tall - 0.0004), (r - 0.0004, tall), (0.0, tall)], 22, way)  # fmt: skip
        if way != "z":
            return
        self.box("server chip", (x - r - 0.0005, x + r + 0.0005), (d - r - 0.0005, d + r + 0.0005), (h, h + 0.0009))  # fmt: skip
        self.is_called("C", h, x - r - 0.0005, d - r - 0.0005, x + r + 0.0005, d + r + 0.0005)
        turns = np.linspace(-0.9, 0.9, 7)
        self.flat("server chip", [(x + r * 0.96 * math.cos(a), d + r * 0.96 * math.sin(a)) for a in turns], h + tall + 0.0001)  # fmt: skip

    def chip(self, x, d, h, wide, long, words, pins=True, mat="server chip"):
        self.box(mat, (x - wide / 2, x + wide / 2), (d - long / 2, d + long / 2), (h + 0.0003, h + 0.0019), 0.0003)  # fmt: skip
        self.disc("server dark", x - wide * 0.38, d - long * 0.38, h + 0.00195, min(wide, long) * 0.05, 10)  # fmt: skip
        legs = 0.0013 if pins else 0.0
        self.is_called("U", h, x - wide / 2 - legs, d - long / 2, x + wide / 2 + legs, d + long / 2)
        if words:
            for k, line in enumerate(words.split("\n")):
                size = min(wide * 0.17, 0.0030)
                self.say(line, size, (x, d + (0.5 - k) * size * 1.6, h + 0.0020), mat="print")
        if not pins:
            return
        for k in range(int(long / 0.0016)):
            at = d - long / 2 + 0.0008 + k * 0.0016
            for side in (-1, 1):
                a, b = sorted((x + side * wide / 2, x + side * (wide / 2 + 0.0012)))
                self.box("server chrome", (a, b), (at - 0.0003, at + 0.0003), (h, h + 0.0006))

    def scatter(self, x, d, h, many, busy=()):
        """The small ones there are hundreds of: tan or black, with both ends of tin."""
        for _ in range(many):
            px, pd = self.rng.uniform(*x), self.rng.uniform(*d)
            if any(a - 0.002 < px < c + 0.002 and b - 0.002 < pd < e + 0.002 for a, b, c, e in busy):  # fmt: skip
                continue
            if h == TOP and not self.free(px, pd, 0.0022):
                continue
            size = (0.0017, 0.0009) if self.rng.random() < 0.7 else (0.0011, 0.0006)
            mat = "server chip tan" if self.rng.random() < 0.62 else "server chip"
            across = self.rng.random() < 0.5
            row = int(self.rng.integers(1, 5))
            for k in range(row):
                # In a row, one beside the other.
                off = k * size[1] * 1.9
                at = (px, pd + off) if across else (px + off, pd)
                self.small(mat, *at, h, *size, across)
            half, far = (size[0] / 2, size[1] / 2) if across else (size[1] / 2, size[0] / 2), (row - 1) * size[1] * 1.9  # fmt: skip
            self.is_called("C" if mat.endswith("tan") else "R", h, px - half[0], pd - half[1], px + half[0] + (0 if across else far), pd + half[1] + (far if across else 0))  # fmt: skip

    def small(self, mat, x, d, h, long, wide, across):
        """One of them, that lies along x if `across`, and if not along d."""
        parts = [(mat, -0.30, 0.30, 0.55), ("server chrome", -0.50, -0.30, 0.56), ("server chrome", 0.30, 0.50, 0.56)]  # fmt: skip
        for what, a, b, tall in parts:
            one, other = (a * long, b * long), (-wide / 2, wide / 2)
            px, pd = (one, other) if across else (other, one)
            self.box(what, (x + px[0], x + px[1]), (d + pd[0], d + pd[1]), (h, h + wide * tall))

    def chips(self):
        """What feeds each processor, and all that isn't one."""
        for n, x in enumerate(PROCESSORS):
            row = 0.4540
            self.takes(x - 0.052, row - 0.008, x + 0.052, row + 0.0225)
            for k in range(8):
                left = x - 0.0455 + k * 0.0130
                self.box("server grey block", (left - 0.0050, left + 0.0050), (row - 0.0050, row + 0.0050), (TOP, TOP + 0.0068), 0.0008)  # fmt: skip
                self.say("R15", 0.0030, (left, row, TOP + 0.0069), mat="print")
                self.chip(left, row + 0.0105, TOP, 0.0062, 0.0052, None)
                self.can(left, row + 0.0185, TOP, 0.0040, 0.0082)
        # The one that looks after the rest, and the one that joins them.
        self.takes(0.2255, 0.6350, 0.2585, 0.6680)
        self.takes(0.0750, 0.4930, 0.0930, 0.5110)
        self.chip(0.1330, 0.5060, TOP, 0.0240, 0.0240, "SLX-BMC\n2400-C1", False)
        self.takes(0.1200, 0.4930, 0.1460, 0.5190)
        self.sink(0.1780, 0.5050, TOP, 0.0320, 0.0170, 12, "server aluminium")
        self.takes(0.1610, 0.4880, 0.1950, 0.5220)
        self.chip(0.0290, 0.5050, TOP, 0.0140, 0.0200, "SLX\n1000A")
        self.takes(0.0190, 0.4930, 0.0390, 0.5170)
        for k in range(3):
            self.chip(0.0815, 0.5000 + k * 0.0130, TOP, 0.0052, 0.0050, None)
            self.takes(0.0770, 0.4960 + k * 0.0130, 0.0860, 0.5040 + k * 0.0130)
        # The battery of its clock.
        x, d = 0.2350, 0.5250
        self.takes(x - 0.013, d - 0.013, x + 0.013, d + 0.013)
        self.heap.turned("server black resin", self(x, d, TOP), [(0.0122, 0.0), (0.0122, 0.0036), (0.0106, 0.0036), (0.0106, 0.0020)], 36)  # fmt: skip
        self.heap.turned("server chrome", self(x, d, TOP), [(0.0100, 0.0010), (0.0100, 0.0040), (0.0095, 0.0045), (0.0, 0.0045)], 36)  # fmt: skip
        self.box("server chrome", (x - 0.0020, x + 0.0020), (d - 0.0125, d - 0.0040), (TOP + 0.0046, TOP + 0.0050))  # fmt: skip
        self.say("+  3 V  LITHIUM", 0.0020, (x, d + 0.0040, TOP + 0.0046))
        # Rows of pins, with a jumper or two, and where the discs of the system would go.
        for x, d, rows in ((0.0140, 0.5350, 10), (0.2210, 0.5700, 12), (0.2470, 0.4860, 9)):
            self.takes(x - 0.004, d - 0.003, x + 0.004, d + rows * 0.00254 + 0.003)
            self.is_called("J", TOP, x - 0.0025, d - 0.0013, x + 0.0025, d + rows * 0.00254 - 0.0013)  # fmt: skip
            self.box("server black resin", (x - 0.0025, x + 0.0025), (d - 0.0013, d + rows * 0.00254 - 0.0013), (TOP, TOP + 0.0025))  # fmt: skip
            for k in range(rows):
                for px in (x - 0.00127, x + 0.00127):
                    self.box("server gold", (px - 0.0003, px + 0.0003), (d + k * 0.00254 - 0.0003, d + k * 0.00254 + 0.0003), (TOP + 0.0025, TOP + 0.0085))  # fmt: skip
            self.box("server blue touch", (x - 0.0025, x + 0.0025), (d + 0.00254 * 3 - 0.0012, d + 0.00254 * 3 + 0.0012), (TOP + 0.0030, TOP + 0.0090), 0.0003)  # fmt: skip
        for k in range(2):
            x = 0.0740 + k * 0.0125
            self.takes(x - 0.005, 0.6680, x + 0.005, 0.6900)
            self.box("server orange tab", (x - 0.0045, x + 0.0045), (0.6700, 0.6880), (TOP, TOP + 0.0085), 0.0005)  # fmt: skip
            self.box("server dark", (x - 0.0030, x + 0.0030), (0.6720, 0.6860), (TOP + 0.0085, TOP + 0.0086))  # fmt: skip
        for x, d in ((0.0130, 0.6050), (0.2320, 0.6250), (0.0900, 0.5450)):
            # Crystals, that beat for all of it.
            self.takes(x - 0.003, d - 0.006, x + 0.003, d + 0.006)
            self.is_called("Y", TOP, x - 0.0022, d - 0.0052, x + 0.0022, d + 0.0052)
            self.box("server chrome", (x - 0.0022, x + 0.0022), (d - 0.0052, d + 0.0052), (TOP, TOP + 0.0032), 0.0010)  # fmt: skip
        self.say("SLX 2091 REV 1.3   (C) THE MUSEUM", 0.0034, (0.1360, 0.4838, TOP + 0.0002), mat="print")  # fmt: skip
        self.takes(0.0980, 0.4812, 0.1740, 0.4866)
        self.scatter((0.010, 0.258), (0.4830, 0.7050), TOP, 520)
        self.scatter((0.060, 0.420), (0.4760, 0.4860), TOP, 60)
        for x, d, colour in ((0.0100, 0.4860, "green"), (0.1520, 0.4930, "green"), (0.1100, 0.5250, "blue"), (0.0420, 0.6900, "green"), (0.2500, 0.5420, "amber"), (0.2185, 0.4500, "green"), (0.2520, 0.6750, "green"), (0.1000, 0.7000, "green"), (0.4290, 0.4800, "green")):  # fmt: skip
            self.light(x, d, TOP, colour)
            self.is_called("D", TOP, x - 0.0016, d - 0.0008, x + 0.0016, d + 0.0008)

    # -- what is printed on it -----------------------------------------------------------------

    def is_called(self, letter, h, x0, d0, x1, d1):
        """Something that is soldered on a board: what kind of thing, how high and where."""
        self.called.append((letter, h, (x0, d0, x1, d1)))

    def line(self, a, b, wide, h):
        """One stroke of the pen, as thick at its ends as along it."""
        a, b = np.array(a, dtype=np.float64), np.array(b, dtype=np.float64)
        way = (b - a) / np.linalg.norm(b - a) * wide / 2
        side = np.array([-way[1], way[0]])
        self.flat("server print", [tuple(p) for p in (a - way - side, b + way - side, b + way + side, a - way + side)], h)  # fmt: skip

    def mark(self, words, tall, x, d, turned=False, h=TOP):
        """A name drawn with strokes, with its middle there: read from the aisle or, `turned`,
        from its left."""
        unit, long = tall / 6, APART * len(words) - (APART - 4)
        for k, letter in enumerate(words):
            pen = None
            for spot in STROKES[letter]:
                if spot is None:
                    pen = None
                    continue
                u, v = (k * APART + spot[0] - long / 2) * unit, (spot[1] - 3) * unit
                at = (x + v, d + u) if turned else (x - u, d + v)
                if pen:
                    self.line(pen, at, tall * PEN, h + 0.00020)
                pen = at

    def printed(self):
        """Beside each thing that is soldered on the board, its name, wherever it fits; round the
        big ones, where they go; and what whoever tests it needs: its gold points and the three
        marks the machine that put it all there looked for."""
        pen, h = 0.00016, TOP + 0.00020
        # What there is on each board, and where there is board to be seen: of the big one, before
        # the supplies and beside them; and all of the network's card but under its own sink, by
        # the cages of the fibre and where its name is.
        on = {TOP: list(self.busy), CARD: [(0.1270, 0.5690, 0.1690, 0.6110), (0.0960, 0.6370, 0.1380, 0.6960), (0.1380, 0.6260, 0.1960, 0.6340)]}  # fmt: skip
        seen = {TOP: ((0.0075, 0.4500, 0.2590, 0.7060), (0.0075, 0.4500, 0.4300, 0.4860), (0.2010, 0.2700, 0.2360, 0.4860)), CARD: ((0.0965, 0.5305, 0.1995, 0.6955),)}  # fmt: skip
        for _letter, high, box in self.called:
            on[high].append(box)
        used, done = {}, []
        for letter, high, (x0, d0, x1, d1) in self.called:
            full, where = on[high], seen[high]
            # They aren't numbered in a row, as some were taken out before it was made.
            used[letter] = used.get(letter, 0) + int(self.pen.integers(1, 4))
            name, big = f"{letter}{used[letter]}", letter in "UJY"
            tall = 0.0018 if big else 0.0013
            long = tall / 6 * (APART * len(name) - (APART - 4))
            x, d, gap = (x0 + x1) / 2, (d0 + d1) / 2, 0.0007 + tall / 2
            for px, pd, turned in ((x, d1 + gap, False), (x, d0 - gap, False), (x1 + gap, d, True), (x0 - gap, d, True)):  # fmt: skip
                half = (tall / 2, long / 2) if turned else (long / 2, tall / 2)
                box = (px - half[0], pd - half[1], px + half[0], pd + half[1])
                if not any(a < box[0] and b < box[1] and c > box[2] and e > box[3] for a, b, c, e in where):  # fmt: skip
                    continue
                own = (x0, d0, x1, d1)
                if any(a - 0.0003 < box[2] and c + 0.0003 > box[0] and b - 0.0003 < box[3] and e + 0.0003 > box[1] for a, b, c, e in full if (a, b, c, e) != own and not (a <= x0 and b <= d0 and c >= x1 and e >= d1)):  # fmt: skip
                    continue
                self.mark(name, tall, px, pd, turned, high)
                full.append(box)
                done.append(name)
                break
            if big:
                a, b, c, e = x0 - 0.0005, d0 - 0.0005, x1 + 0.0005, d1 + 0.0005
                for one, other in (((a, b), (c, b)), ((c, b), (c, e)), ((c, e), (a, e)), ((a, e), (a, b))):  # fmt: skip
                    self.line(one, other, pen, high + 0.00020)
                # Which of its corners is the first.
                self.flat("server print", [(a - 0.0011, b - 0.0004), (a - 0.0002, b + 0.0003), (a - 0.0011, b + 0.0010)], high + 0.00020)  # fmt: skip
        for n, x in enumerate(PROCESSORS):
            # Where the sockets of the modules go, up to where they are told from.
            for side in (-1, 1):
                a, b = sorted((x + side * (0.0462 - 0.0042), x + side * (0.0462 + PITCH * (EACH_SIDE - 1) + 0.0042)))  # fmt: skip
                self.line((a, MODULES[0] + MODULES[1] + 0.0105), (b, MODULES[0] + MODULES[1] + 0.0105), pen, h)  # fmt: skip
        for _ in range(70):
            x, d = self.pen.uniform(0.012, 0.255), self.pen.uniform(0.486, 0.700)
            box = (x - 0.0008, d - 0.0008, x + 0.0008, d + 0.0008)
            if not any(a < box[2] and c > box[0] and b < box[3] and e > box[1] for a, b, c, e in on[TOP]):  # fmt: skip
                self.disc("server gold", x, d, TOP + 0.00016, 0.00055, 12)
                on[TOP].append(box)
        for x, d in ((0.0200, 0.6985), (0.2520, 0.6985), (0.2070, 0.4700)):
            self.disc("server dark", x, d, TOP + 0.00016, 0.0016, 24)
            self.disc("server chrome", x, d, TOP + 0.00020, 0.0006, 16)
        self.names = done

    def stickers(self):
        """What somebody stuck on it: at the factory, and at the museum."""
        # On the board, what it is and which one.
        h = TOP + 0.0003
        self.box("server label", (0.1500, 0.1740), (0.6880, 0.6965), (TOP + 0.0001, h))
        self.bars(0.1512, 0.1728, 0.6925, 0.6955, h + 0.0001)
        self.say("SN 2091-0451-07", 0.0020, (0.1620, 0.6902, h + 0.0001))
        # On the shroud, whose it is. It isn't quite straight: no two of those are.
        top, turn = 0.0735 + 0.0014, 0.03
        c, s = math.cos(turn), math.sin(turn)
        corner = lambda u, v: (0.0560 + u * c - v * s, 0.2850 + u * s + v * c)  # noqa: E731
        four = [corner(u, v) for u, v in ((-0.0170, -0.0062), (0.0170, -0.0062), (0.0170, 0.0062), (-0.0170, 0.0062))]  # fmt: skip
        self.flat("server label", four, top)
        self.words.append(("MUSEO   INV. 0451-07", 0.0026, self(*corner(0, 0.0026), top + 0.0001), ("turned", math.pi - turn), "server ink"))  # fmt: skip
        for k, wide in enumerate((0.0008, 0.0004, 0.0012, 0.0004, 0.0008, 0.0008, 0.0004, 0.0012, 0.0008, 0.0004, 0.0004, 0.0012)):  # fmt: skip
            u = -0.0140 + k * 0.0024
            self.flat("server ink", [corner(u, -0.0048), corner(u + wide, -0.0048), corner(u + wide, -0.0008), corner(u, -0.0008)], top + 0.0001)  # fmt: skip
        # On each flat cable, where it goes.
        for n, (_d, x, _level) in enumerate(FLAT):
            self.box("server label", (x - 0.0068, x + 0.0068), (0.3500, 0.3640), (0.0564, 0.0568))
            self.say(f"DISKS\n{4 * n}-{4 * n + 3}", 0.0036, (x, 0.3570, 0.0569))
        # And on each fan, what it eats.
        for k in range(6):
            x, d, h = 0.0385 + k * 0.0628 + (0.0430 if k >= 3 else 0.0), FANS[0] + 0.0070, 0.0640
            self.box("server label", (x - 0.0140, x + 0.0140), (d - 0.0042, d + 0.0042), (h, h + 0.0002))  # fmt: skip
            self.say("SLX 6038   12 V   1.60 A", 0.0019, (x, d + 0.0017, h + 0.0003))
            self.bars(x - 0.0110, x + 0.0110, d - 0.0032, d - 0.0008, h + 0.0003)

    def traces(self):
        """Its copper, under the green: in bundles that turn all at once, at half a right angle,
        and end where they go through the board."""
        jogs = [(0.4760, 0.0), (0.4900, 0.0), (0.4965, 0.0065), (0.5230, 0.0065), (0.5300, -0.0005), (0.5700, -0.0005), (0.5790, 0.0085), (0.6200, 0.0085), (0.6260, 0.0025), (0.7060, 0.0025)]  # fmt: skip
        self.wires((0.008, 0.255), jogs, 0.00095)
        jogs = [(0.2700, 0.0), (0.3400, 0.0), (0.3440, 0.0040), (0.4000, 0.0040), (0.4050, -0.0010), (0.4400, -0.0010), (0.4440, 0.0030), (0.4760, 0.0030)]  # fmt: skip
        self.wires((0.2070, 0.2290), jogs, 0.0008)

    def wires(self, across, jogs, pitch):
        x, h, half = across[0], TOP + 0.00010, 0.00019
        while x < across[1]:
            bundle = int(self.rng.integers(3, 11))
            first = int(self.rng.integers(0, len(jogs) - 3))
            last = int(self.rng.integers(first + 2, len(jogs)))
            way = jogs[first : last + 1]
            if self.rng.random() < 0.88:
                for k in range(bundle):
                    left = x + k * pitch
                    cut = 0.0011 * (k % 3)
                    points = [(left + off, d) for d, off in way]
                    points[0] = (points[0][0], points[0][1] + cut)
                    points[-1] = (points[-1][0], points[-1][1] - cut)
                    for (a, d0), (b, d1) in zip(points, points[1:]):
                        self.flat("server trace", [(a - half, d0), (a + half, d0), (b + half, d1), (b - half, d1)], h)  # fmt: skip
                    for px, pd in (points[0], points[-1]):
                        if self.free(px, pd, 0.0):
                            self.disc("server via", px, pd, h + 0.00004, 0.00042, 8)
            x += bundle * pitch + float(self.rng.uniform(0.0012, 0.0042))

    # -- what goes from one to another ---------------------------------------------------------

    def cables(self):
        """Two flat ones from the card to the discs, folded where they turn as those are; and
        the thick one that feeds them, by the wall, in its sleeve."""
        for n, (d, x, level) in enumerate(FLAT):
            wide = 0.0165
            low = TOP + 0.0060 + 0.0560
            way = [(0.0560, d, low), (0.0560, d, level - 0.006), (0.0580, d, level - 0.0016), (0.0630, d, level)]  # fmt: skip
            far = [(px, d, level) for px in np.linspace(0.070, x - wide / 2, 9)]
            self.ribbon("server ribbon", [*bent(way, 5), *far], (0, 1, 0), wide)
            # The fold: a square of it, over what comes and under what goes.
            self.ribbon("server ribbon", [(x - wide / 2, d, level), (x + wide / 2, d, level)], (0, 1, 0), wide)  # fmt: skip
            down = [(x, d + wide / 2, level - 0.0013), (x, d - wide / 2, level - 0.0013), (x, 0.4600, level - 0.0060), (x, 0.4300, 0.0600), (x, 0.380, 0.0560), (x, 0.300, 0.0560), (x, 0.240, 0.0530), (x, 0.205, 0.0500), (x, PLUGS + 0.0142, 0.0493)]  # fmt: skip
            self.ribbon("server ribbon", bent(down, 6), (1, 0, 0), wide)
        for d in (0.330, 0.405):
            # What holds them down: a post that goes between both.
            self.box("server black resin", (0.1970, 0.2400), (d - 0.0030, d + 0.0030), (0.0572, 0.0586), 0.0004)  # fmt: skip
            self.pipe("server black resin", [(0.2185, d, TOP), (0.2185, d, 0.0580)], 0.0018, 10)
        x = 0.4300
        for n, end in enumerate((0.404, 0.424)):
            way = [(x - 0.0020 - 0.0035 * n, 0.4900, TOP + 0.010 + 0.004 * n), (x, 0.4700, 0.0300 + 0.0060 * n), (x, 0.4300, 0.0520 + 0.0068 * n), (x, 0.3000, 0.0520 + 0.0068 * n), (x, 0.2300, 0.0520 + 0.0068 * n), (x, 0.2140, 0.0470 + 0.0068 * n), ((x + end) / 2, 0.2030, 0.0300), (end, 0.1960, 0.0210), (end, PLUGS + 0.0125, 0.0200)]  # fmt: skip
            self.pipe("server sleeve", bent(way, 7), 0.0031, 12)
        for d in (0.285, 0.345, 0.405):
            self.box("server strap", (x - 0.0036, x + 0.0036), (d - 0.0013, d + 0.0013), (0.0484, 0.0626), 0.0006)  # fmt: skip
        # A line of another colour along one side of each flat one, that tells its first wire. Where
        # it is folded it goes from the outside of the turn to the inside, and under it.
        for d, x, level in FLAT:
            aside, thin = 0.0165 / 2 - 0.0010, 0.0014
            way = [(0.0560, d + aside, 0.0620), (0.0560, d + aside, level - 0.006), (0.0580, d + aside, level - 0.0016), (0.0630, d + aside, level)]  # fmt: skip
            far = [(px, d + aside, level) for px in np.linspace(0.070, x - 0.0165 / 2, 9)]
            self.ribbon("server red cord", [*bent(way, 5), *far], (0, 1, 0), thin, 1, 0.00125)
            down = [(x, d + 0.00825, level - 0.0013), (x, d - 0.00825, level - 0.0013), (x, 0.4600, level - 0.0060), (x, 0.4300, 0.0600), (x, 0.380, 0.0560), (x, 0.300, 0.0560), (x, 0.240, 0.0530), (x, 0.205, 0.0500), (x, PLUGS + 0.0142, 0.0493)]  # fmt: skip
            self.ribbon("server red cord", bent([(px - aside, pd, h) for px, pd, h in down], 6), (1, 0, 0), thin, 1, 0.00125)  # fmt: skip

    def tie(self, x, d, h, r, way="d"):
        """What holds some wires together, pulled tight round them, and its end, that was cut."""
        turns = np.linspace(0, 2 * math.pi, 21)
        for off in (-0.0006, 0.0, 0.0006):
            ring = [(x + r * math.cos(t), d + off, h + r * math.sin(t)) if way == "d" else (x + off, d + r * math.cos(t), h + r * math.sin(t)) for t in turns]  # fmt: skip
            self.pipe("server black resin", ring, 0.00045, 6, False)
        size = (0.0014, 0.0016) if way == "d" else (0.0016, 0.0014)
        top = h + r
        self.box("server black resin", (x - size[0], x + size[0]), (d - size[1], d + size[1]), (top, top + 0.0022), 0.0004)  # fmt: skip
        end = (x + 0.0034, d, top + 0.0020) if way == "d" else (x, d + 0.0034, top + 0.0020)
        self.pipe("server black resin", [(x, d, top + 0.0010), end], 0.0007, 6)

    def leads(self):
        """The wires of each fan, in their channel and down to their plug, each with its clip; and
        the four from the board to the card of the network and to the discs."""
        colours = ("server black resin", "server red cord", "server yellow cord", "server blue cord")
        top, back = 0.0640, FANS[0] + FANS[1]
        for k in range(6):
            right = 0.0685 + k * 0.0628 + (0.0430 if k >= 3 else 0.0)
            self.box("server dark", (right - 0.0068, right - 0.0012), (0.2350, 0.2368), (top, top + 0.0002))  # fmt: skip
            for n, mat in enumerate(colours):
                x = right - 0.0059 + n * 0.0013
                way = [(x, 0.2360, top - 0.0008), (x, 0.2374, top + 0.0007), (x, 0.2450, top + 0.0007), (x, back - 0.0020, top + 0.0007), (x, back + 0.0024, top - 0.0016), (x, back + 0.0030, 0.0500), (x, 0.2692, 0.0280), (x, 0.2732, TOP + 0.0150), (x, 0.2732, TOP + 0.0080)]  # fmt: skip
                self.pipe(mat, bent(way, 5), 0.00056, 6)
            a, b = right - 0.0074, right - 0.0008
            self.box("server black resin", (a, b), (0.2560, 0.2590), (top, top + 0.0018), 0.0005)
            # Its plug, with the tongue one presses to take it out, in its own on the board.
            self.box("server black resin", (a - 0.0008, b + 0.0008), (0.2704, 0.2762), (TOP, TOP + 0.0040), 0.0004)  # fmt: skip
            self.box("server white resin", (a, b), (0.2712, 0.2752), (TOP + 0.0030, TOP + 0.0092), 0.0004)  # fmt: skip
            self.box("server white resin", (a + 0.0020, b - 0.0020), (0.2752, 0.2768), (TOP + 0.0046, TOP + 0.0088), 0.0004)  # fmt: skip
        ends = ([(0.2850, 0.4808, TOP + 0.0230), (0.2760, 0.4800, TOP + 0.0250), (0.2560, 0.4800, TOP + 0.0240), (0.2360, 0.4870, TOP + 0.0215), (0.2190, 0.5010, TOP + 0.0230), (0.2140, 0.5140, TOP + 0.0250), (0.2138, 0.5200, TOP + 0.0250)],
                [(0.3750, 0.4808, TOP + 0.0210), (0.3840, 0.4800, TOP + 0.0230), (0.4100, 0.4800, TOP + 0.0220), (0.4215, 0.4820, TOP + 0.0190), (0.4262, 0.4880, TOP + 0.0140)])  # fmt: skip
        for x, way in zip((0.285, 0.375), ends):
            self.box("server black resin", (x - 0.0105, x + 0.0105), (0.4758, 0.4857), (TOP, TOP + 0.0060), 0.0005)  # fmt: skip
            self.box("server white resin", (x - 0.0095, x + 0.0095), (0.4765, 0.4850), (TOP + 0.0050, TOP + 0.0125), 0.0006)  # fmt: skip
            self.box("server white resin", (x - 0.0030, x + 0.0030), (0.4742, 0.4766), (TOP + 0.0040, TOP + 0.0120), 0.0005)  # fmt: skip
            for n, mat in enumerate(("server yellow cord", "server yellow cord", "server black resin", "server black resin")):  # fmt: skip
                # Each out of its own hole, and from there on two by two.
                out, off = x - 0.0066 + n * 0.0044, (((n % 2) - 0.5) * 0.0019, ((n // 2) - 0.5) * 0.0019)  # fmt: skip
                mine = [(px, pd + off[0], h + off[1]) for px, pd, h in way]
                self.pipe(mat, bent([(out, 0.4808, TOP + 0.0115), (out, 0.4808, TOP + 0.0170), (x + (out - x) * 0.45, 0.4808, TOP + 0.0205), *mine[1:]], 6), 0.00095, 8)  # fmt: skip
        self.tie(0.2560, 0.4800, TOP + 0.0240, 0.0024, "x")
        self.tie(0.4000, 0.4800, TOP + 0.0224, 0.0024, "x")
        # Where they go in on the card that stands, and where they get into the sleeve.
        self.box("server white resin", (0.2090, 0.2170), (0.5190, 0.5290), (TOP + 0.0205, TOP + 0.0295), 0.0006)  # fmt: skip
        self.pipe("server black resin", [(0.4262, 0.4880, TOP + 0.0140), (0.4275, 0.4905, TOP + 0.0118)], 0.0040, 14)  # fmt: skip

    def small_things(self):
        """A sensor on its wire, and the switch that knows that its lid is off."""
        self.box("server black resin", (0.0030, 0.0125), (0.6500, 0.6720), (0.0600, 0.0780), 0.0008)
        self.box("server orange tab", (0.0050, 0.0105), (0.6560, 0.6650), (0.0780, 0.0850), 0.0008)
        way = [(0.0080, 0.6500, 0.0660), (0.0080, 0.6420, 0.0640), (0.0070, 0.6100, 0.0400), (0.0085, 0.5750, 0.0250), (0.0140, 0.5650, 0.0190), (0.0140, 0.5590, TOP + 0.0080)]  # fmt: skip
        for off, mat in ((-0.0007, "server red cord"), (0.0007, "server grey cord")):
            self.pipe(mat, bent([(x + off, d, h) for x, d, h in way], 6), 0.0007, 6)

    # -- why it is open ----------------------------------------------------------------------------

    def being_changed(self):
        """On the lid of its discs, what whoever is at it left there: a module out of its bag,
        a dish with its screws and the screwdriver."""
        top = HIGH + 0.0002
        # The bag, that lets nothing jump to it; it doesn't lie quite flat.
        a, b, c, d = 0.0300, 0.1980, 0.0280, 0.1020
        rows = []
        for v in np.linspace(0, 1, 15):
            row = []
            for u in np.linspace(0, 1, 31):
                edge = min(u, 1 - u, v, 1 - v)
                lift = 0.0011 + 0.0016 * (0.5 + 0.5 * math.sin(u * 17 + 4 * v) * math.cos(v * 9 - 3 * u)) * min(edge * 9, 1)  # fmt: skip
                x, y = a + (b - a) * u, c + (d - c) * v
                turn = 0.10
                mx, my = (a + b) / 2, (c + d) / 2
                row.append(self(mx + (x - mx) * math.cos(turn) - (y - my) * math.sin(turn), my + (x - mx) * math.sin(turn) + (y - my) * math.cos(turn), top + lift))  # fmt: skip
            rows.append(row)
        self.heap.cloth("server bag", rows, thick=0.0004)
        turn = 0.16
        c, s = math.cos(turn), math.sin(turn)
        # It lies on it with its chips up.
        long = MODULES[1]
        x0, d0 = 0.1140 + long / 2 * c, 0.0500 + long / 2 * s
        own = Frame(self.heap, self(x0, d0, top + 0.0048), (-c, s, 0), (-s, -c, 0), (0, 0, 1))
        self.module(own, True, lies=True)
        x, y = 0.0380, 0.0208
        self.words.append(("SLX  32GB  2Rx4  ECC", 0.0031, own(x, y + 0.0020, 0.0021), ("turned", math.pi - turn), "server ink"))  # fmt: skip
        self.words.append(("PC4-3200   MADE FOR A MUSEUM", 0.0020, own(x, y - 0.0026, 0.0021), ("turned", math.pi - turn), "server ink"))  # fmt: skip
        # The dish, that has a magnet, and the screws of its lid.
        x, d = 0.2620, 0.0700
        self.heap.turned("server black resin", self(x, d, top), [(0.0, 0.0), (0.0300, 0.0), (0.0330, 0.0020), (0.0370, 0.0110), (0.0378, 0.0114)], 56)  # fmt: skip
        self.heap.turned("server black resin", self(x, d, top), [(0.0378, 0.0114), (0.0366, 0.0112), (0.0326, 0.0026), (0.0296, 0.0010), (0.0, 0.0010)], 56)  # fmt: skip
        for k in range(9):
            a, r = float(self.rng.uniform(0, 6.28)), 0.0215 * math.sqrt(float(self.rng.uniform(0, 1)))  # fmt: skip
            px, pd, turn = x + r * math.cos(a), d + r * math.sin(a), float(self.rng.uniform(0, 6.28))  # fmt: skip
            c, s = math.cos(turn), math.sin(turn)
            low = top + 0.0032
            self.pipe("server chrome", [(px, pd, low), (px + 0.0014 * c, pd + 0.0014 * s, low), (px + 0.0015 * c, pd + 0.0015 * s, low), (px + 0.0066 * c, pd + 0.0066 * s, low - 0.0010)], [0.0030, 0.0030, 0.0014, 0.0013], 12)  # fmt: skip
        # The screwdriver, its steel and its grip.
        a, b = (0.3180, 0.1130), (0.4060, 0.0270)
        way = np.subtract(b, a) / np.linalg.norm(np.subtract(b, a))
        r = 0.0105
        on = lambda far, h: (a[0] + way[0] * far, a[1] + way[1] * far, top + h)  # noqa: E731
        self.pipe("server chrome", [on(0.0, 0.0030), on(0.010, 0.0044), on(0.066, 0.0092)], [0.0012, 0.0024, 0.0024], 14)  # fmt: skip
        grip = [(0.060, 0.0055), (0.064, 0.0072), (0.072, 0.0074), (0.080, 0.0100), (0.095, r), (0.110, 0.0100), (0.119, 0.0088), (0.123, 0.0050)]  # fmt: skip
        self.pipe("server grip", [on(far, 0.0098) for far, _r in grip], [size for _far, size in grip], 28)  # fmt: skip
        self.pipe("server orange tab", [on(0.0725, 0.0098), on(0.0775, 0.0098)], 0.0092, 28)

    # -- what it slides on -------------------------------------------------------------------------

    def rails(self):
        """Three to each side, one in another, with the balls they run on."""
        for x, way in ((0.0, -1), (WIDE, 1)):
            put = lambda near, far, x=x, way=way: tuple(sorted((x + way * near, x + way * far)))  # noqa: E731, E501
            self.box("server steel", put(0.0002, 0.0022), (0.012, DEEP), (0.026, 0.060), 0.0005)
            self.box("server zinc", put(0.0056, 0.0070), (0.250, 1.090), (0.020, 0.066))
            self.box("server zinc", put(0.0104, 0.0120), (DEEP - 0.010, 1.340), (0.014, 0.072))
            for low in (0.020, 0.0635):
                self.box("server zinc", put(0.0024, 0.0070), (0.250, 1.090), (low, low + 0.0025))
            for low in (0.014, 0.0697):
                self.box("server zinc", put(0.0072, 0.0120), (DEEP - 0.010, 1.340), (low, low + 0.0023))  # fmt: skip
            for k in range(30):
                for h in (0.0242, 0.0618):
                    at = 0.262 + k * 0.0150
                    middle = x + way * 0.0037
                    ball = [(0.0, -0.0016), (0.0011, -0.0011), (0.0016, 0.0), (0.0011, 0.0011), (0.0, 0.0016)]  # fmt: skip
                    self.heap.turned("server chrome", self(middle, at, h), ball, -8)
            for at in (0.040, 0.140, 0.420, 0.640):
                self.pipe("server chrome", [(x + way * 0.0022, at, 0.043), (x + way * 0.0034, at, 0.043)], 0.0036, 14)  # fmt: skip
            # What one presses for it to go back in.
            self.box("server blue touch", put(0.0070, 0.0110), (0.300, 0.336), (0.034, 0.052), 0.0010)  # fmt: skip

    def arm(self):
        """What takes its cables from it to the back of the cabinet, folded as an elbow, so
        that it can come out with all of it plugged in."""
        joints = [(0.4080, 0.7600), (0.0500, 1.0300), (0.3950, 1.3000)]
        for (x0, d0), (x1, d1) in zip(joints, joints[1:]):
            way = np.array([x1 - x0, d1 - d0])
            long = float(np.linalg.norm(way))
            way /= long
            own = Frame(self.heap, self(x0, d0, 0.0200), (way[0], -way[1], 0), (way[1], way[0], 0), (0, 0, 1))  # fmt: skip
            own.box("server zinc", (0.0, long), (-0.0008, 0.0008), (0.0, 0.0420))
            for h in (0.0, 0.0405):
                own.box("server zinc", (0.0, long), (0.0, 0.0260), (h, h + 0.0014))
            for k in range(int(long / 0.026)):
                at = 0.014 + k * 0.026
                own.box("server dark", (at, at + 0.015), (0.0060, 0.0190), (0.0419, 0.0421))
                if k % 3 == 1:
                    own.box("server strap", (at, at + 0.006), (0.0015, 0.0250), (0.0100, 0.0330), 0.001)  # fmt: skip
        for x, d in joints:
            self.pipe("server steel", [(x, d, 0.012), (x, d, 0.070)], 0.0070, 20)
        self.box("server zinc", (0.4010, 0.4150), (DEEP, 0.7600), (0.030, 0.048))
        cords = (("blue cord", 0.0026), ("blue cord", 0.0026), ("yellow cord", 0.0019), ("grip", 0.0042), ("grip", 0.0042))  # fmt: skip
        for k, (mat, r) in enumerate(cords):
            off, h = 0.0070 + 0.0048 * (k % 3), 0.0310 + 0.0085 * (k // 3) - 0.004 * (k % 2)
            begins = (0.070, 0.090, 0.118, 0.300, 0.388)[k]
            up = 0.062 if k == 2 else 0.028
            way = [(begins, DEEP, up), (begins, DEEP + 0.022, up), (begins + (0.380 - begins) * 0.4, DEEP + 0.034 + 0.004 * k, (up + h) / 2 + 0.01)]  # fmt: skip
            for (x0, d0), (x1, d1) in zip(joints, joints[1:]):
                a = np.array([x1 - x0, d1 - d0])
                a /= np.linalg.norm(a)
                side = np.array([-a[1], a[0]]) * (1 if a[0] > 0 else -1)
                for share in (0.14, 0.5, 0.86):
                    x, d = x0 + (x1 - x0) * share + side[0] * off, d0 + (d1 - d0) * share + side[1] * off  # fmt: skip
                    way.append((x, d, 0.020 + h * 0.6))
            way.append((0.4100, 1.335, 0.020 + h * 0.5))
            self.pipe(f"server {mat}", bent(way, 5), r, 8)


def lid(heap, foot, top):
    """What it was covered with, that somebody leant against the cabinet beside it: `foot` and
    `top`, the middles of its two ends in the room. One sees its inside, where it says how all
    of it is taken out."""
    foot, top = np.array(foot, dtype=np.float64), np.array(top, dtype=np.float64)
    long = float(np.linalg.norm(top - foot))
    up = tuple((top - foot) / long)
    aside = np.array([-1.0, 0.0, 0.0])
    own = Frame(heap, foot, aside, up, np.cross(aside, up))
    half, words = WIDE / 2, []
    own.grid("server zinc", (-half, 0, 0), (WIDE, 0, 0), (0, long, 0), 0.014)
    own.grid("server zinc", (-half, 0, -0.0012), (0, long, 0), (WIDE, 0, 0), 0.05)
    for x in (-half, half - 0.0012):
        own.box("server zinc", (x, x + 0.0012), (0.0, long), (-0.0012, 0.0105))
    own.box("server zinc", (-half, half), (0.0, 0.0012), (-0.0012, 0.0105))
    own.box("server zinc", (-half, half), (long - 0.0012, long), (-0.0012, 0.0060))
    # The label, with a drawing of what is under it.
    a, b, c, d = -0.175, 0.175, 0.200, 0.460
    out = 0.0003
    own.box("server label", (a, b), (c, d), (0.0, 0.0002))
    line = lambda x0, y0, x1, y1, w=0.0008: own.flat("server ink", [(x0 - (w if x0 == x1 else 0), y0 - (w if y0 == y1 else 0)), (x1 + (w if x0 == x1 else 0), y0 - (w if y0 == y1 else 0)), (x1 + (w if x0 == x1 else 0), y1 + (w if y0 == y1 else 0)), (x0 - (w if x0 == x1 else 0), y1 + (w if y0 == y1 else 0))], out)  # noqa: E731, E501  # fmt: skip

    def square(x0, y0, x1, y1, fill=None):
        if fill:
            own.flat(fill, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], out - 0.00004)
        for one in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)):
            line(*one, 0.0004)

    # As big as a quarter of it, and as it lies: its back up.
    s, ox, oy = 0.255, -0.160, 0.235
    at = lambda x, y: (ox + x * s, oy + y * s)  # noqa: E731
    square(*at(0, 0), *at(WIDE, DEEP))
    for k in range(4):
        square(*at(0.004 + k * 0.108, 0.004), *at(0.108 + k * 0.108, 0.150))
    for k in range(6):
        left = 0.0085 + k * 0.0628 + (0.0430 if k >= 3 else 0.0)
        square(*at(left, 0.226), *at(left + 0.060, 0.264))
    for n, x in enumerate(PROCESSORS):
        square(*at(x - 0.036, 0.322), *at(x + 0.036, 0.422), "server yellow tab" if n == 0 else None)  # fmt: skip
        for side in (-1, 1):
            for k in range(EACH_SIDE):
                px = x + side * (0.0462 + k * PITCH)
                line(*at(px, 0.306), at(px, 0)[0], at(0, 0.439)[1], 0.0003)
    for x in (0.262, 0.349):
        square(*at(x, 0.508), *at(x + 0.084, 0.700))
    square(*at(0.096, 0.530), *at(0.200, 0.696))
    say = lambda words_, tall, x, y: words.append((words_, tall, own(x, y, out + 0.0001), up, "server ink"))  # noqa: E731, E501  # fmt: skip
    say("SLX 2091   QUÉ HAY DENTRO   WHAT IS INSIDE", 0.0100, 0.0, 0.446)
    lines = ("1  Discos  Discs", "2  Ventiladores  Fans", "3  Procesadores  Processors", "4  Memoria  Memory", "5  Fuentes  Power supplies", "6  Tarjeta de red  Network card")  # fmt: skip
    for k, words_ in enumerate(lines):
        say(words_, 0.0074, 0.072, 0.407 - k * 0.0145)
    for k, words_ in enumerate(("Sin la tapa, el aire no va por donde debe.", "Póngala antes de cinco minutos.", "Without its lid the air goes astray.", "Put it back within five minutes.")):  # fmt: skip
        say(words_, 0.0052, 0.070, 0.298 - k * 0.0098 - (0.004 if k > 1 else 0.0))
    for name, x, y in (("1", 0.1660, 0.075), ("2", 0.2185, 0.245), ("3", 0.112, 0.372), ("3", 0.325, 0.372), ("4", 0.2185, 0.372), ("5", 0.304, 0.604), ("5", 0.391, 0.604), ("6", 0.148, 0.613)):  # fmt: skip
        say(name, 0.0100, *at(x, y))
    # The handle that shuts it, and the holes where the air of the discs comes out.
    own.box("server blue touch", (-0.030, 0.030), (long - 0.075, long - 0.030), (0.0, 0.0042), 0.0015)  # fmt: skip
    own.box("server dark", (-0.020, 0.020), (long - 0.064, long - 0.042), (0.0042, 0.0043))
    for x in (-0.150, 0.150):
        for y in (0.040, 0.160):
            own.box("server steel", (x - 0.012, x + 0.012), (y - 0.004, y + 0.004), (0.0, 0.0030), 0.0008)  # fmt: skip
    return words


def check():
    """Its parts are inside it, look outwards, and are as many as the drawing says."""
    heap = Heap()
    one = Server(heap, (0.0, 0.0, 0.0))
    for (mat, _stretch), (verts, _faces) in heap.parts.items():
        points = np.concatenate(verts)
        assert np.isfinite(points).all(), mat
        assert points[:, 0].min() > -0.024 and points[:, 0].max() < WIDE + 0.024, f"{mat} is too wide"  # fmt: skip
        assert points[:, 2].min() > -0.001 and points[:, 2].max() < 0.108, f"{mat} is too tall"
    assert len(one.rotors) == 6
    # What is on its board has its name beside it, each of them once.
    assert len(one.names) == len(set(one.names)) and len(one.names) > 120, f"{len(one.names)} names"
    # Nothing goes through what is beside it: from one processor's modules to the other's.
    edges = sorted(
        (x + side * (0.0462 + k * PITCH) - 0.0033, x + side * (0.0462 + k * PITCH) + 0.0033)
        for x in PROCESSORS for side in (-1, 1) for k in range(EACH_SIDE)
    )  # fmt: skip
    assert all(a[1] < b[0] for a, b in zip(edges, edges[1:])), "two modules touch"
    assert edges[0][0] > 0.0012 and edges[-1][1] < WIDE - 0.0112, "no room for the thick cable"
    turning = sum(rotor.triangles() for rotor, *_ in one.rotors)
    print(f"{len(heap.parts)} shapes, {heap.triangles()} triangles, {turning} of fans, {len(one.words)} words")  # fmt: skip


if __name__ == "__main__":
    check()
