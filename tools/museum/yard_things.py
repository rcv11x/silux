"""What stands in the courtyard of the great museum and hangs on its walls: benches of wood and
iron, palms in their pots, the lift that doesn't work, radiators, a clock that goes and the way to
each room.

    python3 tools/museum/yard_things.py        checks it

Only numbers, in the metres of `great.py`. `yard_room.py` makes it in Blender.
"""

import math

import front
import great
import numpy as np
import yard
from heap import Heap, back_to_back, bent, spun, walked
from yard import HIGH, LEFT, LOW, RIGHT, TURN

# Where each bench is and which way one sits on it, in degrees from looking north; and those of
# the gallery.
BENCHES = ((10.68, 15.2, -90), (10.68, 20.8, -90), (13.8, 27.44, 180), (24.6, 27.44, 180), (13.6, 8.68, 0))  # fmt: skip
UPSTAIRS = ((10.68, 17.6, -90), (14.2, 8.68, 0), (23.2, 27.44, 180))
# What hangs in the gallery: on which wall, where along it, and which it is.
HANGS = (("west", 13.4, 0), ("west", 15.6, 1), ("west", 19.6, 2), ("west", 22.2, 3), ("south", 12.4, 4), ("south", 16.2, 5), ("south", 24.0, 0), ("north", 14.9, 2), ("north", 21.4, 3), ("north", 25.2, 4), ("east", 13.8, 1), ("east", 17.0, 5))  # fmt: skip
POTS = ((10.86, 8.86), (29.14, 8.86), (29.14, 27.26), (19.6, 27.36))
RADIATORS = ((24.4, 14), (27.4, 14))
# Where the skylight lets the rain in.
LEAK = (24.9, 23.3)
# The lift: from where to where along the wall of the servers, and how high its door is.
LIFT = next(hole for hole in yard.WALLS["east"] if hole[0] == 23.0)
CLOCK = (RIGHT, 18.6, 3.12)
# The doors that are shut by night, by their wall and their place in `yard.WALLS`: those of the
# tapes, of the servers and of every room upstairs. Whoever makes one of those opens its own.
SHUT = (("north", 0), ("north", 1), ("north", 2), ("west", 3), ("west", 4), ("east", 0), ("east", 2))  # fmt: skip


class Things:
    # A plate of enamel is the same here as by the way in, and so is the lamp of a picture.
    enamel, over_it = front.Front.enamel, front.Front.over_it

    def __init__(self, seed=1933):
        self.heap, self.rng = Heap(long=5.0, along=0), np.random.default_rng(seed)
        self.words, self.turning = [], []
        for x, y, turn in BENCHES:
            self.stood(self.bench, x, y, turn)
        for x, y, turn in UPSTAIRS:
            self.stood(self.bench, x, y, turn, yard.UP)
        for side, u, n in HANGS:
            self.picture(side, u, n)
        for n, (x, y) in enumerate(POTS):
            self.pot(x, y, n)
        for x, many in RADIATORS:
            self.radiator(x, LOW, many)
        self.lift()
        for side, n in SHUT:
            self.door(side, yard.WALLS[side][n])
        self.clock()
        self.signs()
        self.leak(*LEAK)
        self.left_there()

    def leak(self, x, y):
        """A pane of the skylight that nobody finds: a bucket of zinc under it with its water, what
        falls out of it and the sign for nobody to slip."""
        heap = self.heap
        profile = [(0.0, 0.004), (0.104, 0.004), (0.108, 0.0), (0.112, 0.004), (0.112, 0.016), (0.150, 0.262), (0.156, 0.266), (0.156, 0.276), (0.149, 0.278), (0.145, 0.268), (0.128, 0.150)]  # fmt: skip
        heap.turned("yard zinc", (x, y, 0.0), profile, 40)
        heap.turned("yard water", (x, y, 0.0), [(0.1275, 0.150), (0.0, 0.150)], 32)
        hoop = [(x + 0.156 * math.cos(a) * 1.0, y + 0.156 * math.sin(a) * 0.35 + 0.12 * math.sin(a), 0.250 + 0.020 * math.sin(a) + 0.012) for a in np.linspace(0, math.pi, 21)]  # fmt: skip
        heap.pipe("yard zinc", hoop, 0.0032, 6)
        # What falls beside it: a sheet of water a couple of millimetres thick, all of it on one
        # slab, round where it ends, and the drops that jumped out.
        px, py = x + 0.370, y + 0.062
        edge = lambda a: 0.222 * (1 + 0.12 * math.sin(a + 0.8) + 0.13 * math.sin(2 * a + 2.0) + 0.08 * math.sin(3 * a + 0.5) + 0.04 * math.sin(5 * a))  # noqa: E731, E501  # fmt: skip
        round_it = np.linspace(0, TURN, 121)
        # The last drop has just fallen, by its middle: its rings go out to the edge and die there.
        ripple = lambda r: 0.00042 * math.sin(r * TURN / 0.034) * math.exp(-r / 0.11) * min(r / 0.012, 1.0)  # noqa: E731, E501  # fmt: skip
        rows = [(1.0, 0.0002), (0.994, 0.0012), (0.984, 0.0019), (0.968, 0.0023), (0.94, 0.0025), *((k, 0.0026) for k in np.linspace(0.90, 0.0, 56))]  # fmt: skip
        grid = [[(px + 1.18 * edge(a) * k * math.cos(a), py + edge(a) * k * math.sin(a), up + (ripple(edge(a) * k * math.hypot(1.18 * math.cos(a), math.sin(a))) if k < 0.92 else 0.0)) for a in round_it] for k, up in rows]  # fmt: skip
        heap.sheet("yard wet marble", grid)
        for a, far, r in ((0.3, 0.335, 0.0070), (1.15, 0.330, 0.0050), (1.9, 0.310, 0.0085), (5.2, 0.300, 0.0060), (5.9, 0.345, 0.0045)):  # fmt: skip
            heap.turned("yard wet marble", (px + far * math.cos(a), py + far * 0.88 * math.sin(a), 0.0004), [(r, 0.0), (r * 0.9, r * 0.12), (r * 0.6, r * 0.20), (0.0, r * 0.24)], 24)  # fmt: skip
        # The sign: two boards of yellow, hinged at their top.
        px, py = x - 0.52, y - 0.34
        c, s = math.cos(-0.5), math.sin(-0.5)
        there = lambda u, w, z: (px + u * c - w * s, py + u * s + w * c, z)  # noqa: E731
        for side in (-1, 1):
            board = [[there(u, side * (0.150 * (1 - t) + 0.008), 0.010 + 0.600 * t) for u in np.linspace(-0.140 + 0.022 * t, 0.140 - 0.022 * t, 5)] for t in np.linspace(0, 1, 7)]  # fmt: skip
            heap.cloth("yard yellow", board, thick=0.0050)
        heap.pipe("yard dark", [there(-0.10, 0.0, 0.612), there(0.10, 0.0, 0.612)], 0.0075, 8, shut=True)  # fmt: skip
        lean = math.atan2(0.150, 0.600)
        for words, size, t in (("SUELO", 0.050, 0.66), ("MOJADO", 0.050, 0.555), ("WET FLOOR", 0.034, 0.43)):  # fmt: skip
            at = there(0.0, -(0.150 * (1 - t) + 0.008) - 0.0034, 0.010 + 0.600 * t)
            self.words.append((words, size, at, (front.UP - lean, 0.0, -0.5), "hall ink"))

    def left_there(self):
        """What the day has left: leaves by the palms, a programme on a bench, and the machine that
        tells one the museum, with its cord, that somebody didn't take back."""
        heap, rng = self.heap, np.random.default_rng(77)
        for x, y in POTS:
            for _ in range(5):
                a, r, turn = rng.uniform(0, TURN), rng.uniform(0.36, 0.75), rng.uniform(0, TURN)
                px, py = x + r * math.cos(a), y + r * math.sin(a)
                if not (LEFT + 0.2 < px < RIGHT - 0.2 and LOW + 0.2 < py < HIGH - 0.2):
                    continue
                c, s, long = math.cos(turn), math.sin(turn), float(rng.uniform(0.10, 0.19))
                grid = []
                for t in np.linspace(-0.5, 0.5, 7):
                    half = 0.010 * math.cos(math.pi * t * 0.96)
                    grid.append([(px + t * long * c - u * s, py + t * long * s + u * c, 0.004 + 0.020 * (2 * t) ** 2 * float(0.4 + 0.6 * (t > 0)) + 0.002 * abs(u) / 0.01) for u in (-half, 0.0, half)])  # fmt: skip
                heap.cloth("yard dry leaf", grid, thick=0.0006)
        x, y, turn = BENCHES[0]
        px, py, z = x + 0.05, y - 0.46, 0.4455
        fold = [(-0.100, 0.000), (0.0, 0.0030), (0.004, 0.0034), (0.098, 0.030)]
        heap.cloth("hall cream paper", [[(px + v, py + u, z + up) for u, up in fold] for v in np.linspace(0.105, -0.105, 5)], thick=0.0006)  # fmt: skip
        for words, size, off in (("DE LA VÁLVULA", 0.0092, -0.030), ("AL CHIP", 0.0092, -0.016), ("Programa de mano", 0.0056, 0.012), ("What is on", 0.0050, 0.022)):  # fmt: skip
            self.words.append((words, size, (px + off, py - 0.050, z + 0.0032), (0.0, 0.0, front.UP), "hall ink"))  # fmt: skip
        gx, gy = x + 0.02, y + 0.38
        heap.block("yard dark", (gx - 0.028, gy - 0.075, z - 0.002), (gx + 0.028, gy + 0.075, z + 0.018), 0.008)  # fmt: skip
        heap.block("hall ivory", (gx - 0.018, gy + 0.020, z + 0.018), (gx + 0.018, gy + 0.058, z + 0.0186), 0.0002)  # fmt: skip
        for k in range(9):
            heap.turned("hall ivory", (gx - 0.014 + 0.014 * (k % 3), gy + 0.004 - 0.016 * (k // 3), z + 0.018), [(0.0044, 0.0), (0.0040, 0.0016), (0.0, 0.0018)], 10)  # fmt: skip
        cord = bent([(gx, gy + 0.075, z + 0.008), (gx + 0.03, gy + 0.15, z + 0.004), (gx + 0.10, gy + 0.17, z + 0.002), (gx + 0.185, gy + 0.12, z - 0.004), (gx + 0.235, gy + 0.09, z - 0.05), (gx + 0.243, gy + 0.07, z - 0.16), (gx + 0.243, gy + 0.03, z - 0.21), (gx + 0.243, gy - 0.02, z - 0.15), (gx + 0.232, gy - 0.05, z - 0.03), (gx + 0.16, gy - 0.03, z + 0.002), (gx + 0.03, gy + 0.078, z + 0.012)], 6)  # fmt: skip
        heap.pipe("front rubber", cord, 0.0028, 6)

    def stood(self, make, x, y, turn, up=0.0):
        """What `make` makes round its own nought, turned and taken there."""
        whole, self.heap = self.heap, Heap(long=50.0, along=0)
        make()
        some, self.heap = self.heap, whole
        for (mat, _stretch), (verts, faces) in some.parts.items():
            self.heap.add(mat, spun(np.concatenate(verts), math.radians(turn), (0.0, 0.0)) + (x, y, up), faces)  # fmt: skip

    def bench(self):
        """Slats of wood on three sides of cast iron, that end in a scroll: one sits looking at +y."""
        heap, rng, long = self.heap, self.rng, 0.90
        for k in range(5):
            y = 0.215 - k * 0.092
            z = 0.432 - 0.010 * k + 0.012 * (k == 0) * -1
            heap.block("yard wood", (-long, y - 0.036, z - 0.014 + float(rng.normal(0, 0.0008))), (long, y + 0.036, z + 0.014), 0.006)  # fmt: skip
        for k in range(4):
            up = 0.535 + k * 0.098
            back = -0.222 - 0.030 * k
            grid = [[(x, back + w, up + v) for x in (-long, long)] for w, v in ((0.011, -0.036), (0.013, 0.0), (0.011, 0.036), (-0.013, 0.036), (-0.013, -0.036), (0.011, -0.036))]  # fmt: skip
            heap.sheet("yard wood", grid, turned=True)
            for x, turned in ((-long, True), (long, False)):
                side = [(x, back + w, up + v) for w, v in ((0.011, -0.036), (0.011, 0.036), (-0.013, 0.036), (-0.013, -0.036))]  # fmt: skip
                heap.add("yard wood", side, [(3, 2, 1, 0) if turned else (0, 1, 2, 3)])
        for x in (-0.72, 0.0, 0.72):
            leg = bent([(x, 0.235, 0.012), (x, 0.215, 0.12), (x, 0.235, 0.27), (x, 0.245, 0.395)], 6)  # fmt: skip
            hind = bent([(x, -0.300, 0.012), (x, -0.245, 0.14), (x, -0.215, 0.38), (x, -0.255, 0.62), (x, -0.340, 0.885), (x, -0.372, 0.905), (x, -0.385, 0.880), (x, -0.368, 0.868)], 6)  # fmt: skip
            for way in (leg, hind):
                heap.pipe("yard iron", way, 0.0165, 10, shut=True)
            heap.pipe("yard iron", [(x, 0.245, 0.400), (x, 0.05, 0.396), (x, -0.215, 0.372)], 0.0150, 8)  # fmt: skip
            heap.pipe("yard iron", bent([(x, 0.225, 0.20), (x, 0.06, 0.27), (x, -0.10, 0.27), (x, -0.235, 0.18)], 6), 0.0100, 8)  # fmt: skip
            for y in (0.235, -0.300):
                heap.turned("yard iron", (x, y, 0.0), [(0.036, 0.0), (0.036, 0.008), (0.020, 0.020), (0.016, 0.026)], 16)  # fmt: skip
        for x in (-0.72, 0.72):
            arm = bent([(x, 0.245, 0.400), (x, 0.262, 0.520), (x, 0.262, 0.625), (x, 0.220, 0.655), (x, 0.05, 0.655), (x, -0.262, 0.640)], 6)  # fmt: skip
            heap.pipe("yard iron", arm, 0.0145, 10, shut=True)

    def pot(self, x, y, n):
        """Of glazed clay, green and as high as one's knee, with a palm that has seen better days."""
        heap, rng = self.heap, np.random.default_rng(100 + n)
        profile = [(0.175, 0.0), (0.185, 0.012), (0.180, 0.030), (0.205, 0.060), (0.262, 0.220), (0.285, 0.370), (0.278, 0.420), (0.262, 0.440), (0.270, 0.452), (0.306, 0.462), (0.314, 0.482), (0.306, 0.500), (0.282, 0.502), (0.268, 0.480), (0.262, 0.440)]  # fmt: skip
        heap.turned("yard green tile", (x, y, 0.0), profile, 48)
        heap.turned("yard earth", (x, y, 0.0), [(0.266, 0.440), (0.12, 0.452), (0.0, 0.450)], 32)
        for k in range(5):
            a, r = TURN * k / 5 + n, 0.055 if k else 0.0
            px, py = x + r * math.cos(a), y + r * math.sin(a)
            high = float(rng.uniform(0.35, 0.80))
            stalk = [(px, py, 0.44), (px + 0.03 * math.cos(a), py + 0.03 * math.sin(a), 0.44 + high)]  # fmt: skip
            heap.pipe("yard cane", stalk, [0.017, 0.011], 8)
            for f in range(5):
                self.frond(stalk[1], a + f * 2.4 + float(rng.normal(0, 0.2)), float(rng.uniform(0.70, 1.05)), rng, f == 4 and k % 2 == 0)  # fmt: skip

    def frond(self, foot, way, long, rng, dry):
        """A leaf of a palm: its rib, that bends, and its leaflets to both sides."""
        c, s = math.cos(way), math.sin(way)
        lean, bend = float(rng.uniform(0.15, 0.55)), float(rng.uniform(1.2, 1.9))
        rib, r, z, angle, steps = [], 0.0, foot[2] - 0.01, lean, 22
        for k in range(steps + 1):
            rib.append((r, z, angle))
            r += math.sin(angle) * long / steps
            z += math.cos(angle) * long / steps
            angle += bend / steps * (0.4 + 1.2 * k / steps)
        # By a wall it is bent along it, and doesn't go through.
        there = lambda r, u, z: (min(max(foot[0] + r * c - u * s, LEFT + 0.015), RIGHT - 0.015), min(max(foot[1] + r * s + u * c, LOW + 0.015), HIGH - 0.015), max(z, 0.03))  # noqa: E731, E501  # fmt: skip
        mat = "yard dry leaf" if dry else "yard leaf"
        self.heap.pipe(mat, [there(r, 0.0, z) for r, z, _a in rib[::2]], [0.0065 * (1 - 0.8 * k / (steps // 2)) + 0.0008 for k in range(steps // 2 + 1)], 5)  # fmt: skip
        for k in range(5, steps + 1):
            r, z, angle = rib[k]
            share = (k - 5) / (steps - 5)
            size = 0.30 * long * math.sin(math.pi * (0.16 + 0.80 * share)) ** 0.8
            for side in (-1, 1):
                sag = float(rng.uniform(0.25, 0.60))
                row = []
                for t in np.linspace(0, 1, 6):
                    out, on = side * size * t * 0.80, size * t * 0.60
                    half = 0.0115 * math.sin(math.pi * min(0.12 + 0.88 * t, 0.985))
                    drop = sag * size * t**2 * 0.6
                    px, pz = r + on * math.sin(angle), z + on * math.cos(angle) - drop
                    row.append((there(px - half, out, pz - 0.004), there(px, out, pz), there(px + half, out, pz - 0.004)))  # fmt: skip
                self.heap.cloth(mat, row, thick=0.0006)

    def radiator(self, x, y, many):
        """Of cast iron, on its feet, painted as the wall so many times that it has no edges."""
        heap, each = self.heap, 0.060
        for k in range(many):
            px = x + (k - (many - 1) / 2) * each
            for depth in (0.075, 0.150):
                heap.pipe("yard cream paint", bent([(px, y + depth, 0.150), (px, y + depth, 0.42), (px, y + depth, 0.700)], 2), 0.0185, 10)  # fmt: skip
            for z in (0.140, 0.710):
                heap.block("yard cream paint", (px - 0.0285, y + 0.050, z - 0.040), (px + 0.0285, y + 0.175, z + 0.040), 0.018)  # fmt: skip
            if k in (0, many - 1):
                for depth in (0.075, 0.150):
                    heap.pipe("yard cream paint", [(px, y + depth, 0.105), (px, y + depth, 0.0)], [0.014, 0.019], 8, shut=True)  # fmt: skip
        end = x + many * each / 2
        heap.pipe("yard cream paint", bent([(end - 0.02, y + 0.112, 0.140), (end + 0.055, y + 0.112, 0.140), (end + 0.075, y + 0.112, 0.110), (end + 0.075, y + 0.112, 0.0)], 5), 0.0115, 10)  # fmt: skip
        heap.turned("yard brass", (end + 0.028, y + 0.112, 0.140), [(0.017, 0.0), (0.017, 0.030), (0.011, 0.036), (0.011, 0.050)], 14, "y")  # fmt: skip
        heap.turned("yard black marble", (end + 0.028, y + 0.160, 0.140), [(0.019, 0.0), (0.022, 0.006), (0.022, 0.022), (0.0, 0.026)], 16, "y")  # fmt: skip

    def lift(self):
        """Its two leaves of brass lattice, shut, the dark behind, its plate with a button, and the
        note that says that it is being looked into: since when, nobody remembers."""
        heap, (a, b, _sill, top, _own) = self.heap, LIFT
        x = RIGHT
        heap.box("yard dark", (x + 0.200, a + 0.02, 0.0), (x + 0.212, b - 0.02, top))
        for y0, y1 in ((a + 0.022, a + 0.050), (b - 0.050, b - 0.022), ((a + b) / 2 - 0.016, (a + b) / 2 + 0.016)):  # fmt: skip
            heap.block("yard brass", (x + 0.060, y0, 0.012), (x + 0.092, y1, top - 0.024), 0.004)
        for z in (0.030, 0.70, 1.40, top - 0.045):
            heap.block("yard brass", (x + 0.066, a + 0.050, z - 0.014), (x + 0.086, b - 0.050, z + 0.014), 0.003)  # fmt: skip
        y0, y1, each = a + 0.05, b - 0.05, 0.105
        for off, way in ((0.070, 1), (0.081, -1)):
            for k in np.arange(-(top // each) - 1, (y1 - y0) / each + top // each + 2):
                # Each bar goes up at 60 degrees, and is cut where the leaf ends.
                slope, foot = 1.732 * way, y0 + k * each
                ends = []
                for y in (y0, y1):
                    ends.append((y, 0.03 + (y - foot) * slope))
                (p, q), (r, s) = sorted(ends, key=lambda e: e[1])
                low, high = 0.03, top - 0.045
                if s <= low or q >= high:
                    continue
                if q < low:
                    p, q = p + (low - q) / (s - q) * (r - p), low
                if s > high:
                    r, s = p + (high - q) / (s - q) * (r - p), high
                if s - q > 0.02:
                    heap.pipe("yard brass", [(x + off, p, q), (x + off, r, s)], 0.0036, 5)
        plate = (a - 0.34, 1.12)
        heap.block("yard brass", (x - 0.016, plate[0] - 0.045, plate[1] - 0.085), (x - 0.0005, plate[0] + 0.045, plate[1] + 0.085), 0.003)  # fmt: skip
        heap.turned("yard black marble", (x - 0.016, plate[0], plate[1] - 0.02), [(0.021, 0.0), (0.020, 0.006), (0.0, 0.008)], 24, "-x")  # fmt: skip
        self.paper(x + 0.055, (a + b) / 2 - 0.23, 1.47)

    def door(self, side, hole):
        """Of walnut, in two leaves if it is wide, each of three panels with their mouldings, a
        plate of brass where one pushes and another at its foot."""
        a, b, sill, top, _own = hole
        near, out = {"north": (HIGH, -1), "west": (LEFT, 1), "east": (RIGHT, -1)}[side]
        along = side == "north"

        def slab(mat, u, w, z, soft=0.003):
            """From where to where along the wall, out of the middle of the leaf, and up."""
            q = sorted(near - out * 0.130 + out * v for v in w)
            low, high = ((u[0], q[0], z[0]), (u[1], q[1], z[1])) if along else ((q[0], u[0], z[0]), (q[1], u[1], z[1]))  # fmt: skip
            self.heap.block(mat, low, high, soft)

        a, b, foot, top = a + 0.026, b - 0.026, sill + 0.010, top - 0.026
        many = 2 if b - a > 1.2 else 1
        wide = (b - a) / many
        for n in range(many):
            u0, u1 = a + n * wide + 0.0015, a + (n + 1) * wide - 0.0015
            tall = top - foot
            rails = ((0.0, 0.24), (0.42 * tall, 0.42 * tall + 0.15), (0.80 * tall, 0.80 * tall + 0.11), (tall - 0.12, tall))  # fmt: skip
            for low, high in rails:
                slab("yard walnut", (u0 + 0.105, u1 - 0.105), (-0.022, 0.022), (foot + low, foot + high))  # fmt: skip
            for one, other in ((u0, u0 + 0.105), (u1 - 0.105, u1)):
                slab("yard walnut", (one, other), (-0.0222, 0.0222), (foot, top))
            for (_l, low), (high, _h) in zip(rails, rails[1:]):
                slab("yard walnut", (u0 + 0.105, u1 - 0.105), (-0.008, 0.008), (foot + low, foot + high), 0.001)  # fmt: skip
                slab("yard walnut", (u0 + 0.150, u1 - 0.150), (-0.015, 0.015), (foot + low + 0.045, foot + high - 0.045), 0.007)  # fmt: skip
                if u1 - u0 > 1.0:
                    middle = (u0 + u1) / 2
                    slab("yard walnut", (middle - 0.045, middle + 0.045), (-0.0218, 0.0218), (foot + low, foot + high))  # fmt: skip
            hand = u1 - 0.052 if n == 0 else u0 + 0.052
            slab("yard brass", (hand - 0.034, hand + 0.034), (0.022, 0.0255), (foot + 0.92, foot + 1.24), 0.0012)  # fmt: skip
            slab("yard brass", (u0 + 0.02, u1 - 0.02), (0.022, 0.0245), (foot + 0.02, foot + 0.20), 0.0010)  # fmt: skip
            slab("yard brass", (hand - 0.010, hand + 0.010), (0.050, 0.072), (foot + 0.96, foot + 1.20), 0.009)  # fmt: skip
            for z in (0.985, 1.175):
                slab("yard brass", (hand - 0.008, hand + 0.008), (0.025, 0.055), (foot + z - 0.008, foot + z + 0.008), 0.003)  # fmt: skip

    def paper(self, x, y, z):
        """Hung from the lattice by a string: a card, a little to one side."""
        heap, half, tall, lean = self.heap, 0.105, 0.076, 0.045
        there = lambda u, v, w=0.0: (x - w, y - u * math.cos(lean) + v * math.sin(lean), z + v * math.cos(lean) + u * math.sin(lean))  # noqa: E731, E501  # fmt: skip
        heap.cloth("hall cream paper", [[there(u, v) for u in np.linspace(-half, half, 5)] for v in (-tall, 0.0, tall)], thick=0.0012)  # fmt: skip
        heap.pipe("hall cream paper", [there(-half + 0.012, tall - 0.008, 0.001), (x + 0.010, y, z + 0.150), there(half - 0.012, tall - 0.008, 0.001)], 0.0009, 4)  # fmt: skip
        for words, size, up in (("NO FUNCIONA", 0.0205, 0.030), ("OUT OF ORDER", 0.0135, 0.008), ("Usen la escalera. Lo estamos mirando.", 0.0088, -0.022), ("Please take the stairs. We are looking into it.", 0.0068, -0.040)):  # fmt: skip
            self.words.append((words, size, there(0.0, up, 0.0016), (front.UP, lean, -front.UP), "hall ink"))  # fmt: skip

    def clock(self):
        """Big and plain, over the way to the servers, for the guard to see it from the fountain."""
        x, y, z = CLOCK
        heap, r = self.heap, 0.36
        heap.turned("yard iron", (x, y, z), [(r + 0.055, 0.0), (r + 0.055, 0.050), (r + 0.040, 0.075), (r + 0.008, 0.080), (r, 0.066), (r, 0.052)], 64, "-x")  # fmt: skip
        heap.turned("hall ivory", (x - 0.052, y, z), [(r, 0.0), (0.0, 0.0006)], 64, "-x")
        # Whoever looks at it has the north on their left: from twelve on, towards the south.
        there = lambda a, far, out: (x - out, y - far * math.sin(a), z + far * math.cos(a))  # noqa: E731, E501  # fmt: skip
        for k in range(60):
            hour = k % 5 == 0
            a, long = TURN * k / 60, 0.060 if hour else 0.022
            heap.pipe("hall dark", [there(a, r - 0.022, 0.0536), there(a, r - 0.022 - long, 0.0536)], 0.0070 if hour else 0.0022, 4)  # fmt: skip
        parts = [Heap(long=50.0, along=0) for _ in range(3)]
        for part, a, long, wide, out in ((parts[0], TURN / 4, 0.190, 0.0100, 0.060), (parts[1], 0.0, 0.292, 0.0070, 0.063)):  # fmt: skip
            part.pipe("hall dark", [there(a, -0.045, out), there(a, long, out)], [wide, wide * 0.45], 6)  # fmt: skip
        parts[2].pipe("front rubber", [there(0.0, -0.085, 0.066), there(0.0, 0.305, 0.066)], [0.0035, 0.0014], 6)  # fmt: skip
        parts[2].turned("front rubber", (x - 0.0645, y, z), [(0.013, 0.0), (0.012, 0.004), (0.0, 0.005)], 20, "-x")  # fmt: skip
        for part, lasts in zip(parts, (43200, 3600, 60)):
            self.turning.append((part, (x, y, z), (1.0, 0.0, 0.0), TURN / lasts))

    def signs(self):
        """White on blue, over each way out: which room it is, and in English under it."""
        west, east, north, south = (1, 0), (-1, 0), (0, -1), (0, 1)
        up = yard.UP
        for (x, y, z), out, wide, words in (
            ((LEFT + 0.004, 10.0, 3.14), west, 1.62, ("1 · LAS VÁLVULAS", "THE VALVES")),
            ((LEFT + 0.004, 26.0, 3.14), west, 1.62, ("1 Y 2 · VÁLVULAS Y CINTAS", "VALVES AND TAPES")),
            ((16.6, HIGH - 0.004, 3.52), north, 1.62, ("2 · LAS CINTAS", "THE TAPES")),
            ((RIGHT - 0.004, 14.4, 2.94), east, 1.62, ("7 · LOS SERVIDORES", "THE SERVERS")),
            ((RIGHT - 0.004, 23.5, 2.62), east, 1.05, ("ASCENSOR", "LIFT")),
            ((20.0, LOW + 0.004, 3.70), south, 1.40, ("SALIDA", "WAY OUT")),
            ((LEFT + 0.004, 10.6, up + 2.92), west, 1.40, ("3 · UNIX Y C", "UNIX AND C")),
            ((LEFT + 0.004, 26.3, up + 2.92), west, 1.40, ("5 · HELSINKI, 1991", "HELSINKI, 1991")),
            ((12.0, HIGH - 0.004, up + 2.92), north, 1.62, ("6 · DISTRIBUCIONES", "DISTRIBUTIONS")),
            ((17.8, HIGH - 0.004, up + 2.92), north, 1.40, ("SALIDA DE LA 6", "WAY OUT OF 6")),
            ((RIGHT - 0.004, 20.5, up + 2.62), east, 1.40, ("7 · SERVIDORES", "SERVERS")),
        ):  # fmt: skip
            # As they are read from across the fountain.
            size = 0.104 if len(words[0]) < 20 else 0.076
            self.enamel((x, y, z), out, wide, 0.29, ((words[0], size, 0.034), (words[1], 0.056, -0.092)))  # fmt: skip

    def picture(self, side, u, n):
        """In the gallery, what the rooms are about, drawn as in a book of the time: ink on cream,
        in a frame of walnut, with its name on a plate of brass."""
        heap, big, tall, z = self.heap, 0.86, 0.66, yard.UP + 1.72
        near, out = {"west": (LEFT, 1), "north": (HIGH, -1), "east": (RIGHT, -1), "south": (LOW, 1)}[side]  # fmt: skip
        along = side in ("north", "south")
        # To the right of whoever looks at it.
        hand = {"west": 1, "north": 1, "east": -1, "south": -1}[side]

        def there(p, q, w):
            way = u + hand * p
            return (way, near + out * w, z + q) if along else (near + out * w, way, z + q)

        def slab(mat, p, q, w, soft=0.0):
            one, other = np.array(there(p[0], q[0], w[0])), np.array(there(p[1], q[1], w[1]))
            low, high = np.minimum(one, other), np.maximum(one, other)
            heap.block(mat, low, high, soft) if soft else heap.box(mat, low, high)

        half, high = big / 2, tall / 2
        for p, q in (((-half - 0.05, half + 0.05), (high, high + 0.05)), ((-half - 0.05, half + 0.05), (-high - 0.05, -high)), ((-half - 0.05, -half), (-high, high)), ((half, half + 0.05), (-high, high))):  # fmt: skip
            slab("yard walnut", p, q, (0.002, 0.036), 0.008)
        slab("hall cream paper", (-half, half), (-high, high), (0.002, 0.010), 0.0005)
        slab("yard brass", (-0.13, 0.13), (-high - 0.155, -high - 0.095), (0.0005, 0.005), 0.0015)

        def line(points, much=0.0045):
            heap.pipe("hall ink", [there(p, q, 0.0106) for p, q in points], much, 5)

        def ring(p, q, r, start=0.0, goes=TURN, many=40):
            line([(p + r * math.cos(start + goes * k / many), q + r * math.sin(start + goes * k / many)) for k in range(many + 1)])  # fmt: skip

        turn = {"west": front.EAST, "north": front.SOUTH, "east": front.WEST, "south": front.NORTH}[side]  # fmt: skip
        ways = {"west": ("x", "y", "-y"), "north": ("-y", "x", "-x"), "east": ("-x", "-y", "y"), "south": ("y", "-x", "x")}[side]  # fmt: skip

        def dot(p, q, r):
            heap.turned("hall ink", there(p, q, 0.0104), [(r, 0.0), (r, 0.0046), (r * 0.7, 0.0050), (0.0, 0.0050)], 28, ways[0])  # fmt: skip

        def fill(p, q):
            slab("hall ink", p, q, (0.0102, 0.0108))

        def say(p, q, words, size):
            self.words.append((words, size, there(p, q, 0.0106), turn, "hall ink"))

        # Its lamp, that stays on: up there it is what there is to walk by.
        top = z + high + 0.170
        self.over_it(lambda off, v, up: there(v, up - z, off), top, 0.20, ways)
        heap.light(side, *there(0.0, top - 0.026 - z, 0.196))
        PICTURES[n][0](line, ring, dot, fill, say)
        for words, size, v in zip(PICTURES[n][1:], (0.0200, 0.0150), (-0.120, -0.143)):
            self.words.append((words, size, there(0.0, -high + v, 0.0056), turn, "hall ink"))


def triode(line, ring, *_):
    """As it is drawn: its glass, the plate over the grid and the filament under it."""
    ring(0.0, 0.0, 0.235)
    line([(-0.10, 0.105), (0.10, 0.105)], 0.009)
    line([(0.0, 0.105), (0.0, 0.305)])
    for k in range(4):
        line([(-0.135 + 0.075 * k, 0.0), (-0.095 + 0.075 * k, 0.0)], 0.006)
    line([(-0.145, 0.0), (-0.36, 0.0)])
    line([(-0.09, -0.305), (-0.09, -0.125), (0.0, -0.080), (0.09, -0.125), (0.09, -0.305)])


def waves(line, *_):
    """A round one and, under it, the same made square."""
    for v in (0.135, -0.155):
        line([(-0.38, v), (0.38, v)], 0.0018)
    line([(-0.36 + 0.72 * k / 90, 0.135 + 0.115 * math.sin(TURN * 3 * k / 90)) for k in range(91)])
    square = []
    for k in range(6):
        up = -0.155 + (0.10 if k % 2 == 0 else -0.10)
        square += [(-0.36 + 0.12 * k, up), (-0.36 + 0.12 * (k + 1), up)]
    line(square)


# What the card says, printed over its holes as the machines that punched it did.
SAYS = "    DE LA VALVULA AL CHIP    MUSEO DE SILUX    CODIGO HOLLERITH    80 COLUMNAS"


def punched(letter):
    """In which of its twelve rows a column has a hole, for each letter: of 1931, a zone and a digit
    (en.wikipedia.org/wiki/Punched_card, after Mackenzie, 1980)."""
    if letter == " ":
        return ()
    if letter.isdigit():
        return (int(letter),)
    for zone, first, letters in ((12, 1, "ABCDEFGHI"), (11, 1, "JKLMNOPQR"), (0, 2, "STUVWXYZ")):
        if letter in letters:
            return (zone, first + letters.index(letter))
    raise ValueError(letter)


def card(line, _ring, _dot, fill, say):
    """Of eighty columns and twelve rows, as wide and as tall as they were (187.3 by 82.6 mm) and
    with its holes where they go: 1.4 by 3.2 mm, 2.21 apart and 6.35 from row to row."""
    big = 0.74 / 187.3
    half, high = 0.37, 82.6 * big / 2
    line([(-half, -high), (half, -high), (half, high), (-half + 0.030, high), (-half, high - 0.050), (-half, -high)], 0.0032)  # fmt: skip
    for k, letter in enumerate(SAYS):
        p = -half + (6.38 + 2.21 * k) * big
        for row in punched(letter):
            q = high - 6.35 * big * {12: 1, 11: 2}.get(row, 3 + row)
            fill((p - 0.70 * big, p + 0.70 * big), (q - 1.59 * big, q + 1.59 * big))
        if letter != " ":
            say(p, high - 2.6 * big, letter, 0.0082)


def adder(line, ring, dot, _fill, say):
    """Half of one: two wires in, a gate that says if they differ, S, and one that says if both are,
    C. The first is an exclusive or: its back is hollow and has another line behind, and its front
    ends in a point. Where two wires are joined there is a dot; where they only cross, none."""
    v, half = 0.13, 0.085
    back = lambda q: 0.032 * (1 - (q / half) ** 2)  # noqa: E731
    for off in (0.0, -0.024):
        line([(off + back(q), v + q) for q in np.linspace(-half, half, 17)])
    for hand in (1, -1):
        curve = [((1 - t) * 2 * t * 0.105 + t * t * 0.170, v + hand * half * ((1 - t) ** 2 + 2 * t * (1 - t))) for t in np.linspace(0, 1, 17)]  # fmt: skip
        line(curve)
    line([(0.170, v), (0.325, v)])
    line([(0.055, -v + half), (0.0, -v + half), (0.0, -v - half), (0.055, -v - half)])
    ring(0.055, -v, half, -math.pi / 2, math.pi, 20)
    line([(0.140, -v), (0.325, -v)])
    for w, down in ((0.045, -0.20), (-0.045, -0.13)):
        line([(-0.325, v + w), (back(w) - 0.024, v + w)])
        line([(down, v + w), (down, -v + w), (0.0, -v + w)])
        dot(down, v + w, 0.0115)
    for words, p, q in (("A", -0.350, v + 0.045), ("B", -0.350, v - 0.045), ("S", 0.350, v), ("C", 0.350, -v)):  # fmt: skip
        say(p, q, words, 0.036)


def disc(line, ring, *_):
    """Its tracks, and one of its sectors told apart."""
    for r in (0.045, 0.110, 0.155, 0.200, 0.245, 0.285):
        ring(0.0, 0.0, r)
    for k in range(8):
        a = TURN * k / 8
        line([(0.110 * math.cos(a), 0.110 * math.sin(a)), (0.285 * math.cos(a), 0.285 * math.sin(a))])  # fmt: skip
    for r in (0.208, 0.216, 0.224, 0.232, 0.239):
        ring(0.0, 0.0, r, TURN / 8, TURN / 8, 10)


def tree(line, ring, *_):
    """Of two in two, that is how one finds a thing among a thousand in ten steps."""
    rows = [[(0.0, 0.235)], [(-0.19, 0.085), (0.19, 0.085)], [(-0.285, -0.075), (-0.095, -0.075), (0.095, -0.075), (0.285, -0.075)]]  # fmt: skip
    rows.append([(-0.335 + 0.0957 * k, -0.235) for k in range(8)])
    for one, other in zip(rows, rows[1:]):
        for k, (p, q) in enumerate(other):
            a, b = one[k // 2]
            long = math.hypot(p - a, q - b)
            line([(a + (p - a) * 0.030 / long, b + (q - b) * 0.030 / long), (p - (p - a) * 0.030 / long, q - (q - b) * 0.030 / long)])  # fmt: skip
    for row in rows:
        for p, q in row:
            ring(p, q, 0.029, many=20)


PICTURES = (
    (triode, "Triodo", "Triode"), (waves, "Onda y pulso", "Wave and pulse"), (card, "Tarjeta perforada", "Punched card"),
    (adder, "Semisumador", "Half adder"), (disc, "Pista y sector", "Track and sector"), (tree, "Árbol binario", "Binary tree"),
)  # fmt: skip


def solid():
    """What one bumps into: left, bottom, right and top of each thing."""
    found = []
    for x, y, turn in BENCHES:
        wide, deep = (0.92, 0.40) if turn in (0, 180) else (0.40, 0.92)
        found.append((x - wide, y - deep, x + wide, y + deep))
    found += [(x - 0.32, y - 0.32, x + 0.32, y + 0.32) for x, y in POTS]
    found += [(LEAK[0] - 0.70, LEAK[1] - 0.50, LEAK[0] + 0.18, LEAK[1] + 0.18)]
    found += [(x - 0.5, LOW, x + 0.55, LOW + 0.19) for x, _many in RADIATORS]
    found += [(x - 0.24, y - 0.24, x + 0.24, y + 0.24) for x, y in yard.columns()]
    x, y = yard.FOUNTAIN
    for k in range(16):
        low, high = (yard.POOL * math.sin(math.pi * (n / 16 - 0.5)) for n in (k, k + 1))
        half = math.sqrt(yard.POOL**2 - min(abs(low), abs(high)) ** 2)
        found.append((x - half, y + low, x + half, y + high))
    # The rails of the first steps, that are low enough to be stepped on from their side. What is
    # under the stairs is in `floors`: whoever climbs them would bump into it here.
    for x in (yard.FLIGHT[0] + 0.040, yard.FLIGHT[2] - 0.040):
        found.append((x - 0.01, yard.FLIGHT[3] - 0.90, x + 0.01, yard.FLIGHT[3] - 0.06))
    # The two that are shut down here.
    a, b = yard.WALLS["north"][0][:2]
    found.append((a, HIGH + 0.05, b, HIGH + 0.30))
    a, b = yard.WALLS["east"][0][:2]
    found.append((RIGHT + 0.05, a, RIGHT + 0.30, b))
    return found


def floors():
    """What one stands on, as `floors.rs` reads it, and what is in the way only for those at one
    height: something flat between their knees and their head, that nobody gets to stand on."""
    x0, y0, x1, _ = yard.FLIGHT
    # Within the wall of the first flight, where there would be room for a head.
    found = [*yard.floors(), [0, x0, y0, x1, y0 + 1.40, 1.0, 0, 0]]
    for x, y, turn in UPSTAIRS:
        wide, deep = (0.92, 0.40) if turn in (0, 180) else (0.40, 0.92)
        found.append([0, x - wide, y - deep, x + wide, y + deep, yard.UP + 1.0, 0, 0])
    return found


def walks(way, foot=0.0, step=0.04):
    """Where whoever goes straight from each of those places to the next gets, and how high, as the
    engine has it: a step at a time, with room for their head, and into nothing on the ground."""

    def stands(x, y, foot):
        up = [0.0]
        for kind, a, b, c, d, one, other, _ in floors():
            if kind < 3 and a <= x <= c and b <= y <= d:
                share = (0.0, (x - a) / (c - a), (y - b) / (d - b))[kind]
                up.append(one + (other - one) * share if kind else one)
        on = max((each for each in up if each <= foot + 0.36), default=-1.0)
        bumps = any(on + 0.36 < each < on + 2.15 for each in up)
        return None if on < foot - 0.36 or bumps else on

    things, at = np.array(solid()), np.array(way[0], dtype=float)
    for to in way[1:]:
        for there in np.linspace(at, to, max(int(math.dist(at, to) / step), 1) + 1)[1:]:
            on = stands(*there, foot)
            sides = ((0.24, 0.0), (-0.24, 0.0), (0.0, 0.24), (0.0, -0.24))
            if on is None or any(stands(*(there + side), on) is None for side in sides):
                return (*at, foot)
            away = np.maximum(np.maximum(things[:, :2] - there, there - things[:, 2:]), 0.0)
            if on <= 2.6 and np.hypot(*away.T).min() < 0.27:
                return (*at, foot)
            at, foot = there, on
    return (*at, foot)


def check_stairs():
    """One goes up them to the platform and down again, and neither through their wall, under
    their steps, over their rails nor through a bench upstairs."""
    x, y, up = (yard.FLIGHT[0] + yard.FLIGHT[2]) / 2, (yard.SECOND[1] + yard.SECOND[3]) / 2, yard.UP
    way = [(x, 18.6), (x, y), (20.0, y)]
    assert np.allclose(walks(way), (20.0, y, up)), walks(way)
    assert np.allclose(walks(way[::-1], up), (x, 18.6, 0.0)), walks(way[::-1], up)
    for k in np.arange(13.0, 17.8, 0.2):
        assert walks([(24.4, k), (x, k)])[0] < yard.FLIGHT[0], k
    for low in (12.0, 12.6):
        assert walks([(x, low), (x, 15.0)])[1] < 13.0, low
    for a, b, turn in UPSTAIRS:
        off = np.array((1.2, 0.0) if turn == -90 else (0.0, 1.2 if turn == 0 else -1.2))
        assert math.dist(walks([(a, b) + off, (a, b)], up)[:2], (a, b)) > 0.4, (a, b)


def check_pictures():
    """Whoever knows what they are about finds nothing wrong: the card says what is printed on it,
    and the wires of the adder get to their gates and are joined where there is a dot."""
    rows = {letter: punched(letter) for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"}
    assert len(set(rows.values())) == len(rows) and len(SAYS) <= 80
    assert (rows["A"], rows["R"], rows["S"], rows["Z"], rows["7"]) == ((12, 1), (11, 9), (0, 2), (0, 9), (7,))  # fmt: skip
    lines, dots = [], []
    adder(lambda points, *_: lines.append(points), lambda *_, **__: None, lambda p, q, _r: dots.append((p, q)), None, lambda *_: None)  # fmt: skip
    ends = [tuple(np.round(end, 6)) for line in lines for end in (line[0], line[-1])]
    assert len(dots) == 2 and all(tuple(np.round(dot, 6)) in ends for dot in dots), dots


def check():
    check_stairs()
    check_pictures()
    things = Things()
    for (mat, _stretch), (verts, _faces) in things.heap.parts.items():
        points = np.concatenate(verts)
        assert np.isfinite(points).all(), mat
        assert points[:, 0].min() > LEFT - 0.16 and points[:, 0].max() < RIGHT + 0.23, mat
        assert points[:, 1].min() > LOW - 0.01 and points[:, 1].max() < HIGH + 0.16, mat
        assert points[:, 2].min() > -0.01, mat
    twice = back_to_back(things.heap)
    assert not twice, twice
    walls = [(LEFT - 0.3, LOW - 0.3, LEFT, HIGH + 0.3), (RIGHT, LOW - 0.3, RIGHT + 0.3, HIGH + 0.3), (LEFT, LOW - 0.3, RIGHT, LOW), (LEFT, HIGH, RIGHT, HIGH + 0.3)]  # fmt: skip
    gets_to = walked([*walls, *solid()], (20.0, 8.9))
    ways = {"valves": (10.7, 10.0), "tapes": (16.6, 27.3), "servers": (29.3, 14.4), "stairs": (26.0, 18.4), "S": (20.0, 13.9), "spiral": (16.0, 23.4), "lift": (29.2, 23.5), "beyond": (10.7, 25.8)}  # fmt: skip
    for name, (x, y) in ways.items():
        assert gets_to(x, y), f"nobody gets to the {name}"
    assert great.ROOMS["courtyard"][0] == LEFT
    print(f"{len(things.heap.parts)} shapes, {things.heap.triangles()} triangles and {len(things.words)} words")  # fmt: skip


if __name__ == "__main__":
    check()
