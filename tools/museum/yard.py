"""The courtyard of the great museum, all of it but what stands in it: a floor of marble, a cloister
of twenty columns and over it a gallery with as many, the stairs that go up to a platform before
the S, the spiral ones, and the iron of the skylight.

    python3 tools/museum/yard.py        checks it

Only numbers, in the metres of `great.py`. `yard_room.py` makes it in Blender.
"""

import math

import cables
import gallery
import great
import numpy as np
from heap import Heap, back_to_back, bent

LEFT, LOW, RIGHT, _high, TOP = great.ROOMS["courtyard"]
# The inner face of the wall of the tapes, that is a hand further than the room is told to be.
HIGH = 27.88
# The floor upstairs, how thick it is, and the hole in it that is the courtyard itself.
UP, SLAB = 4.52, 0.22
A, B, C, D = 13.04, 11.04, 26.96, 24.96
# Odd, for no column to be before the S as one comes in.
ARCHES = 5
EACH = (C - A) / ARCHES
# Where the arches spring from and how high they get, downstairs and up.
DOWN, UPPER = (3.18, 0.68), (UP + 3.40, 0.90)
# The stairs: their first flight, the landing, the second and the platform; 28 steps. A hand off
# the columns, that would go through them.
CLEAR = 0.27
FLIGHT, LANDING, SECOND = (25.16, 12.84, C - CLEAR, 17.94), (25.16, B + CLEAR, C - CLEAR, 12.84), (22.16, B + CLEAR, 25.16, 12.84)  # fmt: skip
PLATFORM = (17.84, 11.04, 22.16, 12.84)
GOES, RISES = 0.30, UP / 28
# The spiral ones, where they always were: their post, and how far their steps go.
SPIRAL, FAR, TURNS = (14.55, 23.45), 1.30, 450.0
STEPS = 28
FOUNTAIN, POOL = great.LAST_CASE, 3.62
# How high the tiles get, and how big each is.
DADO, TILE = 1.20, 0.150
TURN = 2 * math.pi
# The holes of each wall: from, to, sill and head. `True`, that its frame is of another room.
WALLS = {
    "south": ((18.0, 22.0, 0.0, 3.30, True),),
    "north": ((15.2, 18.0, 0.0, 3.0, False), (11.2, 12.8, UP, UP + 2.4, False), (17.0, 18.6, UP, UP + 2.4, False)),
    "west": ((9.0, 11.0, 0.0, 2.6, False), (13.2, 22.2, 0.5, 3.6, False), (25.0, 27.0, 0.0, 2.6, False), (9.6, 11.6, UP, UP + 2.4, False), (25.6, 27.0, UP, UP + 2.4, False)),
    "east": ((13.2, 15.6, 0.0, 2.4, False), (23.0, 24.0, 0.0, 2.1, False), (20.02, 20.98, UP, UP + 2.1, False)),
}  # fmt: skip
# What shuts the ends of the steps, seen from its end: how far out, and over or under the line that
# goes by their feet. It stands higher than they do, and its bars stand on it.
STRING = ((0.0, -0.205), (0.030, -0.197), (0.040, -0.172), (0.040, 0.110), (0.026, 0.122), (0.026, 0.176), (0.040, 0.188), (0.040, 0.206), (0.030, 0.214), (-0.078, 0.214), (-0.088, 0.204), (-0.088, -0.020))  # fmt: skip
ON_IT = 0.214
# Which columns have a lantern, by their number from the corner nearest to the entrance.
LANTERNS = (1, 4, 6, 9, 11, 14, 16, 19)


def columns():
    """The middle of each, as one goes round."""
    for k in range(ARCHES):
        yield A + EACH * k, B
    for k in range(ARCHES):
        yield C, B + EACH * k
    for k in range(ARCHES):
        yield C - EACH * k, D
    for k in range(ARCHES):
        yield A, D - EACH * k


class Yard:
    def __init__(self, seed=1890):
        self.heap, self.rng = Heap(long=5.0, along=0), np.random.default_rng(seed)
        self.floor()
        self.upstairs()
        for (x, y), n in zip(columns(), range(4 * ARCHES)):
            self.column(x, y, 0.0, DOWN[0], 1.0)
            self.column(x, y, UP, UPPER[0], 0.86)
            if n in LANTERNS:
                # The one by the first flight would be in its steps.
                if not (x == C and y < FLIGHT[3]):
                    self.lantern(x, y, 2.42)
                self.lantern(x, y, UP + 2.42)
        self.arcades()
        for side in WALLS:
            self.wall(side)
        self.stairs()
        self.spiral()
        self.railings()
        self.skylight()
        self.cables()

    def cables(self):
        """Those that feed the S: they come with it as far as over the edge of the pool, and from
        there on, along the same curve, up to the rail of the gallery, that is further now."""
        for k, (degrees, hangs) in enumerate(cables.CABLES):
            line = cables.cable(degrees, hangs, 64)
            c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
            far = np.hypot(line[:, 0] - FOUNTAIN[0], line[:, 1] - FOUNTAIN[1])
            line = line[far > POOL + 0.10]
            # It is as far to every side.
            end = (C - FOUNTAIN[0]) / max(abs(c), abs(s))
            rail = (FOUNTAIN[0] + end * c, FOUNTAIN[1] + end * s, UP + 0.985)
            wide = (0.021, 0.016, 0.019, 0.014, 0.017)[k]
            self.heap.pipe("yard flex" if k in (1, 4) else "yard cable", [rail, *line], wide, 10)
            self.heap.turned("yard brass", (rail[0], rail[1], UP + 0.930), [(0.0, 0.0), (0.034, 0.004), (0.036, 0.040), (0.030, 0.074), (0.0, 0.080)], -28)  # fmt: skip
            # From there, under the rail to the nearest column and down it, held by its clamps, to
            # a box on the floor of the gallery.
            px, py = min(columns(), key=lambda p: math.hypot(p[0] - rail[0], p[1] - rail[1]))
            out = np.array((px - FOUNTAIN[0], py - FOUNTAIN[1]))
            out = np.sign(np.where(abs(out) > 0.98 * abs(out).max(), out, 0.0))
            out = out / np.linalg.norm(out)
            foot = np.array((px, py)) + out * 0.175
            goes = [(rail[0], rail[1], UP + 0.940), (*(np.array(rail[:2]) + out * 0.045), UP + 0.890), (*(np.array((px, py)) + out * 0.150 + (np.array(rail[:2]) - (px, py)) * 0.18), UP + 0.860), (*foot, UP + 0.800), (*foot, UP + 0.500), (*foot, UP + 0.200)]  # fmt: skip
            self.heap.pipe("yard flex" if k in (1, 4) else "yard cable", bent(goes, 6), wide * 0.8, 10)  # fmt: skip
            box = np.array((px, py)) + out * 0.290
            self.heap.block("yard iron", (box[0] - 0.085, box[1] - 0.085, UP + 0.001), (box[0] + 0.085, box[1] + 0.085, UP + 0.225), 0.006)  # fmt: skip
            self.heap.block("yard brass", (box[0] - 0.05, box[1] - 0.05, UP + 0.225), (box[0] + 0.05, box[1] + 0.05, UP + 0.2275), 0.001)  # fmt: skip

    # -- what one stands on ----------------------------------------------------------------------

    def floor(self):
        """Slabs of cream marble with their corners cut, a small black one where four meet, and a
        band of black under the columns. None is as level as the next."""
        heap, rng = self.heap, self.rng
        many = 24
        wide, long = (RIGHT - LEFT) / many, (HIGH - LOW) / many
        cut, joint = 0.085, 0.0011
        heap.box("yard bed", (LEFT, LOW, -0.040), (RIGHT, HIGH, -0.016))
        for i in range(many):
            for k in range(many):
                x, y = LEFT + (i + 0.5) * wide, LOW + (k + 0.5) * long
                if math.hypot(x - FOUNTAIN[0], y - FOUNTAIN[1]) < POOL - 0.75:
                    continue
                half, tall, top = wide / 2 - joint, long / 2 - joint, float(rng.normal(0, 0.0003))
                corner = [(-half + cut, -tall), (half - cut, -tall), (half, -tall + cut), (half, tall - cut), (half - cut, tall), (-half + cut, tall), (-half, tall - cut), (-half, -tall + cut)]  # fmt: skip
                self.slab("yard marble" if rng.random() > 0.13 else "yard grey marble", x, y, corner, top)  # fmt: skip
        for i in range(many + 1):
            for k in range(many + 1):
                x, y = LEFT + i * wide, LOW + k * long
                if math.hypot(x - FOUNTAIN[0], y - FOUNTAIN[1]) < POOL - 0.3:
                    continue
                small = cut - 0.0022
                corner = [(0.0, -small), (small, 0.0), (0.0, small), (-small, 0.0)]
                corner = [(min(max(p, LEFT - x), RIGHT - x), min(max(q, LOW - y), HIGH - y)) for p, q in corner]  # fmt: skip
                if len(set(corner)) > 2:
                    self.slab("yard black marble", x, y, corner, 0.0004)

    def slab(self, mat, x, y, corner, top, soft=0.0016):
        """Flat, with as many sides as that and its edge worn."""
        rows, many = [], len(corner)
        for shrink, z in ((0.0, top - 0.014), (0.0, top - soft), (soft, top)):
            for p, q in corner:
                far = math.hypot(p, q) or 1.0
                rows.append((x + p - p / far * shrink, y + q - q / far * shrink, z))
        faces = [(r * many + k, r * many + (k + 1) % many, (r + 1) * many + (k + 1) % many, (r + 1) * many + k) for r in range(2) for k in range(many)]  # fmt: skip
        self.heap.add(mat, rows, [*faces, tuple(2 * many + k for k in range(many))])

    def upstairs(self):
        """The floor of the gallery, its ceiling downstairs with a beam from each column, and what
        runs along its edge."""
        heap, rng, foot = self.heap, self.rng, UP - SLAB
        parts = ((LEFT, LOW, RIGHT, B), (LEFT, D, RIGHT, HIGH), (LEFT, B, A, D), (C, B, RIGHT, D))
        for x0, y0, x1, y1 in parts:
            across, along = max(round((x1 - x0) / 0.60), 1), max(round((y1 - y0) / 0.60), 1)
            wide, long = (x1 - x0) / across, (y1 - y0) / along
            for i in range(across):
                for k in range(along):
                    mat = "yard marble" if (i + k) % 2 else "yard grey marble"
                    heap.stone(mat, x0 + (i + 0.5) * wide, y0 + (k + 0.5) * long, wide - 0.0018, long - 0.0018, UP + float(rng.normal(0, 0.0003)), 0.014, 0.0016)  # fmt: skip
            for z, mat in ((foot, "yard plaster"), (TOP - 0.20, "yard plaster")):
                many = max(round((x1 - x0) / 0.35), 1), max(round((y1 - y0) / 0.35), 1)
                grid = [[(x, y, z) for x in np.linspace(x0, x1, many[0] + 1)] for y in np.linspace(y0, y1, many[1] + 1)]  # fmt: skip
                heap.sheet(mat, grid, turned=True)
        # From each column to the wall, with its two edges cut.
        for z in (foot, TOP - 0.20):
            for k in range(ARCHES + 1):
                x, y = A + EACH * k, B + EACH * k
                for low, up in (((x - 0.11, LOW), (x + 0.11, B)), ((x - 0.11, D), (x + 0.11, HIGH)), ((LEFT, y - 0.11), (A, y + 0.11)), ((C, y - 0.11), (RIGHT, y + 0.11))):  # fmt: skip
                    heap.block("yard plaster", (*low, z - 0.16), (*up, z + 0.040), 0.014)
        # Its edge, round the hole: three steps of stone and a round one.
        edge = [(-0.13, foot - 0.002), (0.030, foot - 0.002), (0.036, foot + 0.020), (0.060, foot + 0.030), (0.066, foot + 0.075), (0.105, foot + 0.110), (0.122, foot + 0.140), (0.122, foot + 0.150), (0.150, foot + 0.158), (0.158, foot + 0.180), (0.150, UP - 0.006), (0.140, UP + 0.0015), (-0.13, UP + 0.0015)]  # fmt: skip
        self.round_it("yard stone", (A, B, C, D), edge)
        # And under the skylight, the same twice as big.
        crown = [(0.0, TOP - 0.62), (0.020, TOP - 0.61), (0.030, TOP - 0.55), (0.060, TOP - 0.53), (0.085, TOP - 0.44), (0.150, TOP - 0.33), (0.185, TOP - 0.28), (0.185, TOP - 0.24), (0.215, TOP - 0.22), (0.225, TOP - 0.12), (0.210, TOP)]  # fmt: skip
        self.round_it("yard plaster", (A + 0.128, B + 0.128, C - 0.128, D - 0.128), crown)

    def round_it(self, mat, box, profile):
        """Something of the same section all along the inside of a rectangle, cut at its corners:
        how far in, and how high."""
        x0, y0, x1, y1 = box
        many, grid = 40, []
        for out, z in profile:
            corner = [(x0 + out, y0 + out), (x1 - out, y0 + out), (x1 - out, y1 - out), (x0 + out, y1 - out)]  # fmt: skip
            row = []
            for (a, b), (c, d) in zip(corner, [*corner[1:], corner[0]]):
                row += [(a + (c - a) * k / many, b + (d - b) * k / many, z) for k in range(many)]
            grid.append([*row, row[0]])
        self.heap.sheet(mat, grid, turned=True)

    # -- the columns ------------------------------------------------------------------------------

    def column(self, x, y, foot, top, big):
        """Turned out of one stone, a little fat in its middle, on its square and with another on
        top; and round its neck, a ring of plain leaves."""
        heap, tall = self.heap, top - foot
        half = 0.240 * big
        heap.block("yard stone", (x - half, y - half, foot - 0.002), (x + half, y + half, foot + 0.100), 0.008)  # fmt: skip
        base = [(0.228, 0.100), (0.240, 0.112), (0.243, 0.128), (0.234, 0.146), (0.206, 0.154), (0.200, 0.166), (0.188, 0.180), (0.190, 0.192), (0.206, 0.200), (0.211, 0.212), (0.204, 0.226), (0.176, 0.234), (0.166, 0.250), (0.160, 0.290)]  # fmt: skip
        shaft = [(0.160 - 0.028 * t**2.0 + 0.004 * math.sin(math.pi * t), 0.290 + (tall - 0.290 - 0.330) * t) for t in np.linspace(0, 1, 9)[1:]]  # fmt: skip
        neck = tall - 0.330
        head = [(0.150, neck + 0.004), (0.156, neck + 0.014), (0.150, neck + 0.026), (0.133, neck + 0.032), (0.133, neck + 0.075), (0.142, neck + 0.120), (0.162, neck + 0.170), (0.194, neck + 0.212), (0.212, neck + 0.232), (0.214, neck + 0.244), (0.200, neck + 0.250)]  # fmt: skip
        profile = [(r * big, z) for r, z in (*base, *shaft, *head)]
        heap.turned("yard stone", (x, y, foot), profile, 36 if big == 1.0 else 26)
        heap.block("yard stone", (x - half, y - half, top - 0.080), (x + half, y + half, top + 0.001), 0.010)  # fmt: skip
        for k in range(8):
            a = TURN * k / 8
            c, s = math.cos(a), math.sin(a)
            grid = []
            for t in (0.0, 0.25, 0.5, 0.7, 0.84, 1.0):
                z = foot + neck + 0.036 + 0.196 * t - 0.040 * max(t - 0.8, 0.0) / 0.2
                r = (0.136 + 0.010 * t + 0.075 * t**2.4 + 0.034 * max(t - 0.75, 0.0) / 0.25) * big
                wide = 0.060 * math.sin(math.pi * min(0.30 + 0.62 * t, 1.0)) * big
                grid.append([(x + (r - 0.010 * u * u) * c - wide * u * s, y + (r - 0.010 * u * u) * s + wide * u * c, z) for u in (-1.0, 0.0, 1.0)])  # fmt: skip
            heap.cloth("yard stone", grid, thick=0.006 * big)

    def arcades(self):
        for spring, high in (DOWN, UPPER):
            # As far as the ceiling: short of it, the moon came in over them.
            top = UP - SLAB if spring < UP else TOP - 0.19
            for k in range(ARCHES):
                for y in (B, D):
                    self.arch(lambda u, s, z, y=y: (u, y + s, z), A + EACH * k, spring, high, top, 1)  # fmt: skip
                for x in (A, C):
                    self.arch(lambda u, s, z, x=x: (x + s, u, z), B + EACH * k, spring, high, top, -1)  # fmt: skip

    def arch(self, there, start, spring, high, top, hand):
        """One arch between two columns, and the wall over it: `there`, where something is that is
        so far along, so far out of its middle and so high."""
        heap = self.heap
        a, b = start + 0.150, start + EACH - 0.150
        middle, half = (a + b) / 2, (b - a) / 2
        turns = np.linspace(math.pi, 0.0, 33)
        # What goes round it: under, its edge, a band, a groove and a bead.
        section = ((0.0, 0.0), (0.0, 0.140), (0.010, 0.152), (0.085, 0.152), (0.092, 0.143), (0.100, 0.143), (0.112, 0.160), (0.128, 0.158), (0.136, 0.130))  # fmt: skip
        for side in (-1, 1):
            grid = []
            for out, off in section:
                grid.append([there(middle + (half + out) * math.cos(t), side * off, spring + (high + out) * math.sin(t)) for t in turns])  # fmt: skip
            heap.sheet("yard stone", grid, turned=side * hand > 0)
            # And from there up, the wall.
            wide, tall = half + 0.136, high + 0.136
            along = np.unique(np.concatenate([np.linspace(start, start + EACH, 13), middle + wide * np.cos(turns)]))  # fmt: skip
            along = along[(along >= start - 1e-9) & (along <= start + EACH + 1e-9)]
            foot = [spring + tall * math.sqrt(max(1 - ((u - middle) / wide) ** 2, 0.0)) for u in along]  # fmt: skip
            grid = [[there(u, side * 0.130, z + (top - z) * t) for u, z in zip(along, foot)] for t in np.linspace(0, 1, 5)]  # fmt: skip
            heap.sheet("yard plaster", grid, turned=side * hand > 0)
        # The stone it is shut by, one to each side: whole, what hung under the arch was as lit by
        # the moon as its face.
        for near, far in ((-0.176, -0.125), (0.125, 0.176)):
            low, up = there(middle - 0.080, near, spring + high - 0.030), there(middle + 0.080, far, spring + high + 0.190)  # fmt: skip
            heap.block("yard stone", np.minimum(low, up), np.maximum(low, up), 0.010)

    def lantern(self, x, y, z):
        """Of brass and four panes, on an arm that comes out of the column towards the S."""
        heap = self.heap
        way = np.array(FOUNTAIN) - (x, y)
        # Straight out: of a corner, slanting.
        way = np.where(abs(way) > 0.92 * abs(way).max(), np.sign(way), 0.0)
        way = way / np.linalg.norm(way)
        there = lambda r, up: (x + way[0] * r, y + way[1] * r, z + up)  # noqa: E731
        heap.turned("yard brass", (x, y, z + 0.02), [(0.146, 0.0), (0.152, 0.006), (0.152, 0.040), (0.146, 0.046)], 36)  # fmt: skip
        arm = bent([there(0.145, 0.04), there(0.165, 0.15), there(0.215, 0.235), there(0.285, 0.262), there(0.335, 0.235), there(0.345, 0.182)], 6)  # fmt: skip
        heap.pipe("yard brass", arm, 0.0085, 10, shut=True)
        px, py, pz = there(0.345, 0.0)
        heap.pipe("yard brass", [there(0.345, 0.185), there(0.345, 0.115)], 0.0045, 8)
        low, up, narrow, wide = pz - 0.170, pz + 0.050, 0.052, 0.078
        corner = [(math.cos(TURN * (k + 0.5) / 4), math.sin(TURN * (k + 0.5) / 4)) for k in range(4)]  # fmt: skip
        for c, s in corner:
            heap.pipe("yard brass", [(px + c * narrow * 1.414, py + s * narrow * 1.414, low), (px + c * wide * 1.414, py + s * wide * 1.414, up)], 0.0050, 6)  # fmt: skip
        for half, h, thick in ((narrow + 0.007, low, 0.014), (wide + 0.010, up, 0.016)):
            heap.block("yard brass", (px - half, py - half, h - thick / 2), (px + half, py + half, h + thick / 2), 0.003)  # fmt: skip
        roof = [[(px + c * r * 1.414, py + s * r * 1.414, up + h) for c, s in (*corner, corner[0])] for r, h in ((wide + 0.012, 0.008), (0.040, 0.052), (0.018, 0.064), (0.010, 0.080), (0.0005, 0.084))]  # fmt: skip
        heap.sheet("yard brass", roof)
        heap.turned("yard glow", (px, py, low + 0.040), [(0.0, 0.0), (0.020, 0.004), (0.031, 0.030), (0.032, 0.045), (0.026, 0.066), (0.013, 0.086), (0.0, 0.090)], -22)  # fmt: skip
        heap.turned("yard brass", (px, py, low + 0.006), [(0.014, 0.0), (0.014, 0.036), (0.0, 0.037)], 14)  # fmt: skip
        heap.light("lantern", px, py, low + 0.085)

    # -- the walls -----------------------------------------------------------------------------------

    def wall(self, side):
        """Black marble at its foot, tiles as high as one's waist, plaster and a moulding under
        each ceiling; and its holes, with their frames of stone."""
        heap, holes = self.heap, WALLS[side]
        start, way, long, out, near = {
            "south": ((LEFT, LOW), (1, 0), RIGHT - LEFT, (0, 1), LEFT),
            "north": ((RIGHT, HIGH), (-1, 0), RIGHT - LEFT, (0, -1), -RIGHT),
            "west": ((LEFT, HIGH), (0, -1), HIGH - LOW, (1, 0), -HIGH),
            "east": ((RIGHT, LOW), (0, 1), HIGH - LOW, (-1, 0), LOW),
        }[side]
        hand = way[0] + way[1]
        spans = [(*sorted((hand * a - near, hand * b - near)), sill, head, own) for a, b, sill, head, own in holes]  # fmt: skip
        turned = way[0] * out[1] - way[1] * out[0] > 0

        def on(u, v, w):
            return (start[0] + way[0] * u + out[0] * w, start[1] + way[1] * u + out[1] * w, v)

        def slab(mat, u, v, w, soft):
            one, other = np.array(on(u[0], v[0], w[0])), np.array(on(u[1], v[1], w[1]))
            heap.block(mat, np.minimum(one, other), np.maximum(one, other), soft)

        def patch(u0, u1, v0, v1):
            if u1 - u0 < 0.004 or v1 - v0 < 0.004:
                return
            many = max(int((u1 - u0) / 0.32), 1), max(int((v1 - v0) / 0.32), 1)
            grid = [[on(u, v, 0.0) for u in np.linspace(u0, u1, many[0] + 1)] for v in np.linspace(v0, v1, many[1] + 1)]  # fmt: skip
            heap.sheet("yard plaster", grid, turned=turned)

        for foot, top in ((0.0, UP - SLAB), (UP, TOP - 0.20)):
            here, mine = 0.0, sorted(hole for hole in spans if foot <= hole[2] < top)
            for a, b, sill, head, _own in mine:
                patch(here, a, foot, top)
                patch(a, b, foot, sill)
                patch(a, b, head, top)
                here = b
            patch(here, long, foot, top)
            # Its foot and its tiles, but where a door is.
            gaps = [0.0]
            for a, b, sill, _head, _own in mine:
                if sill <= foot + 0.01:
                    gaps += [a - 0.150, b + 0.150]
            gaps.append(long)
            for a, b in zip(gaps[::2], gaps[1::2]):
                if b - a < 0.02:
                    continue
                slab("yard black marble", (a, b), (foot, foot + 0.150), (0.0, 0.026), 0.006)
                if foot > 0:
                    slab("yard stone", (a, b), (foot + 0.95, foot + 1.00), (0.0, 0.022), 0.006)
                    continue
                self.tiles(on, turned, a, b, [hole for hole in mine if hole[2] > 0.01 and a < hole[0] < b])  # fmt: skip
            curve = [(0.0, top - 0.24), (0.020, top - 0.235), (0.024, top - 0.205), (0.046, top - 0.190), (0.068, top - 0.150), (0.118, top - 0.075), (0.158, top - 0.050), (0.166, top - 0.018), (0.190, top)]  # fmt: skip
            heap.sheet("yard plaster", [[on(u, v, w) for u in np.linspace(0.0, long, 57)] for w, v in curve], turned=turned)  # fmt: skip
            for a, b, sill, head, own in mine:
                if not own:
                    self.frame(slab, a, b, sill, head, foot)

    def tiles(self, on, turned, a, b, windows):
        """Of the size of a hand, in cream and green, on their mortar; over them a row of narrow
        ones and a round moulding of stone."""
        heap, rng = self.heap, self.rng
        many = round((b - a) / TILE)
        wide, rows = (b - a) / many, round((DADO - 0.150 - 0.075) / TILE)
        tall = (DADO - 0.150 - 0.075) / rows

        def hidden(u, v):
            return any(c - 0.16 < u < d + 0.16 and v > sill - 0.02 for c, d, sill, _h, _o in windows)  # fmt: skip

        def mortar(u0, u1, top):
            grid = [[on(u, v, 0.0020) for u in np.linspace(u0, u1, max(int((u1 - u0) / 0.4), 1) + 1)] for v in (0.150, top)]  # fmt: skip
            heap.sheet("yard mortar", grid, turned=turned)

        here = a
        for c, d, sill, *_ in windows:
            mortar(here, c - 0.15, DADO)
            mortar(c - 0.15, d + 0.15, sill - 0.05)
            here = d + 0.15
        mortar(here, b, DADO)
        for k in range(many):
            for row in range(rows + 1):
                narrow = row == rows
                low = 0.150 + row * tall
                high = low + (0.075 if narrow else tall)
                u0, u1 = a + k * wide, a + (k + 1) * wide
                if hidden((u0 + u1) / 2, (low + high) / 2):
                    continue
                mat = "yard blue tile" if narrow else "yard green tile" if (k + row) % 2 else "yard cream tile"  # fmt: skip
                lean = rng.normal(0, 0.00035, 2)
                verts = []
                for shrink, w in ((0.0009, 0.002), (0.0009, 0.0072), (0.0030, 0.0090)):
                    for p, q in ((u0 + shrink, low + shrink), (u1 - shrink, low + shrink), (u1 - shrink, high - shrink), (u0 + shrink, high - shrink)):  # fmt: skip
                        verts.append(on(p, q, w + (lean[0] * (1 if p > u0 + wide / 2 else -1) + lean[1] * (1 if q > (low + high) / 2 else -1)) * (w > 0.003)))  # fmt: skip
                faces = [(r + n, r + (n + 1) % 4, r + 4 + (n + 1) % 4, r + 4 + n) for r in (0, 4) for n in range(4)]  # fmt: skip
                faces = [*faces, (8, 9, 10, 11)]
                heap.add(mat, verts, [face[::-1] for face in faces] if turned else faces)
        curve = [(0.0, DADO), (0.020, DADO), (0.030, DADO + 0.010), (0.034, DADO + 0.024), (0.028, DADO + 0.038), (0.016, DADO + 0.044), (0.014, DADO + 0.056), (0.0, DADO + 0.060)]  # fmt: skip
        gaps = [a, *(v for c, d, *_ in windows for v in (c - 0.15, d + 0.15)), b]
        for one, other in zip(gaps[::2], gaps[1::2]):
            heap.sheet("yard stone", [[on(u, v, w) for u in np.linspace(one, other, max(int((other - one) / 0.4), 1) + 1)] for w, v in curve], turned=turned)  # fmt: skip

    def frame(self, slab, a, b, sill, head, foot):
        """Of stone, round a hole: its two sides with their feet, what goes over them and what the
        wall's thickness has inside."""
        deep = -great.THICK
        for u in ((a - 0.150, a + 0.002), (b - 0.002, b + 0.150)):
            slab("yard stone", u, (sill, head + 0.002), (-0.010, 0.046), 0.007)
            if sill <= foot + 0.01:
                slab("yard stone", (u[0] - 0.008, u[1] + 0.008), (sill, sill + 0.200), (-0.008, 0.056), 0.007)  # fmt: skip
        slab("yard stone", (a - 0.150, b + 0.150), (head, head + 0.170), (-0.010, 0.048), 0.007)
        slab("yard stone", (a - 0.190, b + 0.190), (head + 0.168, head + 0.215), (-0.008, 0.095), 0.012)  # fmt: skip
        for u in ((a - 0.004, a + 0.022), (b - 0.022, b + 0.004)):
            slab("yard stone", u, (sill, head), (deep, -0.004), 0.003)
        slab("yard stone", (a + 0.022, b - 0.022), (head - 0.022, head + 0.004), (deep, -0.004), 0.003)  # fmt: skip
        if sill > foot + 0.01:
            slab("yard stone", (a - 0.170, b + 0.170), (sill - 0.050, sill), (deep, 0.085), 0.010)
        else:
            slab("yard black marble", (a + 0.022, b - 0.022), (sill - 0.015, sill + 0.004), (deep, 0.0), 0.002)  # fmt: skip

    # -- the stairs ----------------------------------------------------------------------------------

    def stairs(self):
        """Of stone, with the edge of each step round and worn where one treads; the wall under the
        first flight, and the platform on two brackets."""
        heap = self.heap
        x0, y0, x1, y1 = FLIGHT
        worn = lambda u: 0.0045 * math.exp(-(((u - 0.5) / 0.22) ** 2))  # noqa: E731
        for k in range(17):
            y, z = y1 - GOES * k, RISES * (k + 1)
            self.step(lambda u, v, w, y=y: (x0 + (x1 - x0) * u, y - v, w), z, worn)
        for k in range(10):
            x, z = SECOND[2] - GOES * k, RISES * (18 + k)
            self.step(lambda u, v, w, x=x: (x - v, SECOND[1] + (SECOND[3] - SECOND[1]) * (1 - u), w), z, worn)  # fmt: skip
        level = RISES * 17
        for x, y in ((i, k) for i in range(3) for k in range(3)):
            each = (LANDING[2] - LANDING[0]) / 3
            a, b = LANDING[0] + each * (x + 0.5), LANDING[1] + each * (y + 0.5)
            heap.stone("yard marble" if (x + y) % 2 else "yard grey marble", a, b, each - 0.0015, each - 0.0015, level, 0.016, 0.0016)  # fmt: skip
        heap.block("yard stone", (LANDING[0], LANDING[1] - 0.02, level - 0.200), (LANDING[2] + 0.02, LANDING[3], level - 0.015), 0.012)  # fmt: skip
        # The string of the first flight on the side of the S: its wall, with a moulding that goes
        # up with the steps. On the other side, one of its own.
        for x, out in ((x0, -1), (x1, 1)):
            grid = []
            for t in np.linspace(0, 1, 18):
                y, top = y1 - (y1 - y0) * t, level * t + 0.02
                grid.append([(x, y, top * s) for s in np.linspace(0, 1, 9)])
            heap.sheet("yard plaster", grid, turned=out < 0)
            rail = [((x + out * w), v) for w, v in STRING]
            rows = [[(p, y1 - (y1 - y0) * t, max(level * t + v + 0.004, 0.0)) for t in np.linspace(-0.004, 1, 24)] for p, v in rail]  # fmt: skip
            heap.sheet("yard stone", rows, turned=out > 0)
        # Under the second, its slab.
        a, b = SECOND[2], SECOND[0]
        foot = [[(a + (b - a) * t, y, level - 0.200 + (UP - level) * t) for y in np.linspace(SECOND[1], SECOND[3], 6)] for t in np.linspace(0, 1, 12)]  # fmt: skip
        heap.sheet("yard plaster", foot, turned=True)
        for y, out in ((SECOND[3], 1), (SECOND[1], -1)):
            rows = [[(a + (b - a) * t, y + out * w, level + (UP - level) * t + v + 0.004) for t in np.linspace(0, 1, 12)] for w, v in STRING]  # fmt: skip
            heap.sheet("yard stone", rows, turned=out < 0)
        self.platform()

    def step(self, there, z, worn):
        """One: `there`, where something is so much across, so far in and so high."""
        across = np.linspace(0, 1, 13)
        nose = ((-0.004, z - RISES + 0.002), (-0.004, z - 0.052), (-0.020, z - 0.046), (-0.030, z - 0.034), (-0.032, z - 0.020), (-0.026, z - 0.006), (-0.012, z), (0.06, z), (0.18, z), (GOES - 0.002, z))  # fmt: skip
        grid = [[there(u, v, w - (worn(u) if w > z - 0.02 else 0.0) * (1 - max(v, 0.0) / GOES)) for u in across] for v, w in nose]  # fmt: skip
        self.heap.sheet("yard stone", grid, turned=True)

    def platform(self):
        """Where one has the S before one's eyes: with its edge as the gallery's, on two brackets
        that come out over the columns."""
        heap, foot = self.heap, UP - SLAB
        x0, y0, x1, y1 = PLATFORM
        across, along = 7, 3
        wide, long = (x1 - x0) / across, (y1 - y0) / along
        for i in range(across):
            for k in range(along):
                heap.stone("yard marble" if (i + k) % 2 else "yard grey marble", x0 + (i + 0.5) * wide, y0 + (k + 0.5) * long, wide - 0.0018, long - 0.0018, UP, 0.014, 0.0016)  # fmt: skip
        heap.block("yard stone", (x0 + 0.02, y0 + 0.16, foot), (x1 - 0.02, y1 - 0.02, UP - 0.013), 0.010)  # fmt: skip
        heap.block("yard stone", (x0 - 0.03, y0 + 0.16, UP - 0.070), (x1 + 0.03, y1 + 0.04, UP - 0.012), 0.014)  # fmt: skip
        for x in (x0 + 0.42, x1 - 0.42):
            side = [(y0 + 0.12, foot + 0.002), (y1 - 0.12, foot + 0.002), (y1 - 0.12, foot - 0.075), (y1 - 0.30, foot - 0.110), (y1 - 0.62, foot - 0.190), (y0 + 0.62, foot - 0.330), (y0 + 0.30, foot - 0.520), (y0 + 0.12, foot - 0.700)]  # fmt: skip
            curve = bent([(y, 0.0, z) for y, z in side[2:]], 5)
            line = [side[0], side[1], *((p[0], p[2]) for p in curve)]
            many = len(line)
            verts = [(x + half, y, z) for half in (-0.085, 0.085) for y, z in line]
            faces = [(k, many + k, many + (k + 1) % many, (k + 1) % many) for k in range(many)]
            # Its two sides in slices: whole, it is as lit as its few corners.
            for m, (y, z) in enumerate(line[2:]):
                if m + 1 < many - 2:
                    p, q = line[m + 3]
                    for half, hand in ((-0.0852, 1), (0.0852, -1)):
                        grid = [[(x + half, u, w + (foot + 0.002 - w) * t) for t in np.linspace(0, 1, 5)] for u, w in ((y, z), (p, q))]  # fmt: skip
                        heap.sheet("yard stone", grid, turned=hand > 0)
            heap.add("yard stone", verts, faces)

    def spiral(self):
        """Of cast iron, where the old one was: a step to each wedge, its bars and a rail that
        climbs; and the plate from its last step to the gallery."""
        heap, (x, y) = self.heap, SPIRAL
        heap.turned("yard iron", (x, y, 0.0), [(0.19, 0.0), (0.19, 0.018), (0.12, 0.030), (0.082, 0.060), (0.070, 0.090), (0.070, UP + 1.02), (0.080, UP + 1.03), (0.080, UP + 1.05), (0.055, UP + 1.07), (0.062, UP + 1.11), (0.045, UP + 1.16), (0.0, UP + 1.18)], 28)  # fmt: skip
        each = math.radians(TURNS / STEPS)
        there = lambda r, a, z: (x + r * math.cos(a), y + r * math.sin(a), z)  # noqa: E731
        rail = []
        for k in range(STEPS):
            a, z = each * k, UP * (k + 1) / STEPS
            wide = each * 1.12
            for up, back in ((z, False), (z - 0.012, True)):
                grid = [[there(r, a + wide * t, up) for r in np.linspace(0.07, FAR, 6)] for t in np.linspace(0, 1, 5)]  # fmt: skip
                heap.sheet("yard iron", grid, turned=back)
            for r in np.linspace(0.32, FAR - 0.06, 9):
                heap.pipe("yard iron", [there(r, a + wide * t, z + 0.0015) for t in (0.06, 0.35, 0.65, 0.94)], 0.0035, 4)  # fmt: skip
            for t in (0.0, 1.0):
                heap.pipe("yard iron", [there(0.07, a + wide * t, z - 0.018), there(FAR, a + wide * t, z - 0.018)], 0.0130, 6, shut=True)  # fmt: skip
            edge = [there(FAR, a + wide * t, z - 0.018) for t in np.linspace(0, 1, 5)]
            heap.pipe("yard iron", edge, 0.0130, 6)
            for t in (0.10, 0.60):
                foot = there(FAR - 0.028, a + wide * t, z)
                climbs = UP / STEPS * t / 1.12 * 1.0
                heap.pipe("yard iron", [foot, (*foot[:2], z + 0.93 + climbs)], 0.0075, 8)
                heap.turned("yard iron", (foot[0], foot[1], z + 0.45), gallery.KNOP, -10)
        for t in np.linspace(0.0, 1.0, STEPS * 4 + 1):
            a = each * STEPS * t
            rail.append(there(FAR - 0.028, a + each * 0.1, UP * t + UP / STEPS + 0.935 - UP / STEPS * 0.1))  # fmt: skip
        rail = [point for point in rail if point[2] < UP + 0.98]
        heap.pipe("yard brass", rail, 0.0200, 14, shut=True)
        # The plate, up to the edge of the gallery.
        gate = (x + 0.02, x + 0.92)
        front = lambda px: y + math.sqrt(max(FAR**2 - (px - x) ** 2, 0.0)) - 0.02  # noqa: E731
        xs = np.linspace(*gate, 24)
        for up, back in ((UP, False), (UP - 0.016, True)):
            heap.sheet("yard iron", [[(px, front(px), up) for px in xs], [(px, D - 0.10, up) for px in xs]], turned=back)  # fmt: skip
        for px in np.arange(gate[0] + 0.02, gate[1] - 0.01, 0.030):
            heap.block("yard iron", (px - 0.004, front(px) + 0.012, UP), (px + 0.004, D - 0.145, UP + 0.0035), 0.0012)  # fmt: skip

    # -- what one leans on -----------------------------------------------------------------------------

    def rail(self, one, other, foot=(0.0, 0.0), posts=(True, True)):
        """Iron and brass, from there to there: `foot`, how high each end stands."""
        heap = self.heap
        (a, b), (c, d) = one, other
        long = math.hypot(c - a, d - b)
        if long < 0.05:
            return
        there = lambda t, up: (a + (c - a) * t, b + (d - b) * t, foot[0] + (foot[1] - foot[0]) * t + up)  # noqa: E731, E501  # fmt: skip
        heap.pipe("yard brass", [there(t, 0.955) for t in (0.0, 0.25, 0.5, 0.75, 1.0)], 0.0230, 14, shut=True)  # fmt: skip
        for up in (0.925, 0.100):
            heap.pipe("yard iron", [there(0.0, up), there(1.0, up)], 0.0105, 6)
        many = max(round(long / 0.118), 1)
        for k in range(1, many):
            foot_, top = there(k / many, 0.100), there(k / many, 0.925)
            heap.pipe("yard iron", [foot_, top], 0.0072, 8)
            for up in (0.50,) if k % 2 else (0.36, 0.64):
                heap.turned("yard iron", there(k / many, up), gallery.KNOP, -10)
        ball = [(0.024, 0.0), (0.030, 0.006), (0.016, 0.014), (0.028, 0.031), (0.028, 0.045), (0.014, 0.060), (0.0, 0.063)]  # fmt: skip
        for t, has in zip((0.0, 1.0), posts):
            if has:
                x, y, z = there(t, 0.0)
                heap.block("yard iron", (x - 0.026, y - 0.026, z), (x + 0.026, y + 0.026, z + 1.00), 0.004)  # fmt: skip
                heap.block("yard iron", (x - 0.045, y - 0.045, z), (x + 0.045, y + 0.045, z + 0.014), 0.003)  # fmt: skip
                heap.turned("yard brass", (x, y, z + 1.00), bent(ball, 3), -26)

    def railings(self):
        """Between each two columns of the gallery; by the stairs, and on the platform, of glass,
        for it not to be before the S."""
        heap, near = self.heap, 0.190
        gate = (SPIRAL[0] + 0.02, SPIRAL[0] + 0.92)
        for k in range(ARCHES):
            a, b = A + EACH * k + near, A + EACH * (k + 1) - near
            # On the side of the entrance only the platform is open: over the stairs one falls too.
            for c, d in self.without((a, b), (PLATFORM[0], PLATFORM[2])):
                self.rail((c, B), (d, B), (UP, UP), (c > a + 0.01, d < b - 0.01))
            for c, d in self.without((a, b), gate):
                self.rail((c, D), (d, D), (UP, UP), (c > a + 0.01, d < b - 0.01))
            a, b = B + EACH * k + near, B + EACH * (k + 1) - near
            for x in (A, C):
                self.rail((x, a), (x, b), (UP, UP), (False, False))
        level = RISES * 17
        for x in (FLIGHT[0] + 0.040, FLIGHT[2] - 0.040):
            climbs = lambda y: level * (FLIGHT[3] - y) / (FLIGHT[3] - FLIGHT[1]) + ON_IT  # noqa: E731, E501  # fmt: skip
            one, other = FLIGHT[3] - 0.06, FLIGHT[1] + 0.05
            self.rail((x, one), (x, other), (climbs(one), climbs(other)))
        for y in (SECOND[3] - 0.040, SECOND[1] + 0.040):
            climbs = lambda x: level + (UP - level) * (SECOND[2] - x) / (SECOND[2] - SECOND[0]) + ON_IT  # noqa: E731, E501  # fmt: skip
            one, other = SECOND[2] - 0.05, SECOND[0] + 0.04
            self.rail((one, y), (other, y), (climbs(one), climbs(other)))
        # Round the landing as high as those that get to it: on a kerb of the same stone.
        kerb, x, y = level + ON_IT, LANDING[2] - 0.040, LANDING[1] + 0.040
        for low, up in (((LANDING[0], LANDING[1] - 0.030), (LANDING[2] + 0.030, LANDING[1] + 0.088)), ((LANDING[2] - 0.088, LANDING[1] + 0.088), (LANDING[2] + 0.030, LANDING[3]))):  # fmt: skip
            heap.block("yard stone", (*low, level - 0.180), (*up, kerb), 0.008)
        self.rail((LANDING[0] + 0.02, y), (x, y), (kerb, kerb), (False, True))
        self.rail((x, y), (x, LANDING[3] - 0.02), (kerb, kerb), (False, False))
        # The one of glass: four posts of brass, its panes and what one holds.
        x0, y0, x1, y1 = PLATFORM
        way = [(x0 + 0.03, y0 + 0.17), (x0 + 0.03, y1 - 0.03), (x1 - 0.03, y1 - 0.03)]
        for (a, b), (c, d) in zip(way, way[1:]):
            many = max(round(math.hypot(c - a, d - b) / 1.45), 1)
            for k in range(many + 1):
                x, y = a + (c - a) * k / many, b + (d - b) * k / many
                if k or (a, b) == way[0]:
                    heap.pipe("yard brass", [(x, y, UP), (x, y, UP + 0.945)], 0.0170, 14)
                    heap.turned("yard brass", (x, y, UP), [(0.046, 0.0), (0.046, 0.008), (0.022, 0.018), (0.017, 0.022)], 24)  # fmt: skip
                if k < many:
                    p, q = a + (c - a) * (k + 1) / many, b + (d - b) * (k + 1) / many
                    tx, ty = np.sign(p - x) * 0.030, np.sign(q - y) * 0.030
                    low = np.minimum((x + tx, y + ty), (p - tx, q - ty)) - 0.004 * (np.array((tx, ty)) == 0)  # fmt: skip
                    high = np.maximum((x + tx, y + ty), (p - tx, q - ty)) + 0.004 * (np.array((tx, ty)) == 0)  # fmt: skip
                    heap.box("yard pane", (*low, UP + 0.080), (*high, UP + 0.880))
            heap.pipe("yard brass", [(a, b, UP + 0.955), (c, d, UP + 0.955)], 0.0230, 14, shut=True)  # fmt: skip

    @staticmethod
    def without(span, hole):
        """What is left of a stretch with that taken away."""
        (a, b), (c, d) = span, hole
        return [(p, q) for p, q in ((a, min(b, c)), (max(a, d), b)) if q - p > 0.12]

    def skylight(self):
        """The iron it is made of, that goes up a little to its middle: what the moon draws on the
        floor. Its panes aren't there, as nobody sees them by night."""
        heap, high = self.heap, 1.05
        x0, y0, x1, y1 = A - 0.12, B - 0.12, C + 0.12, D + 0.12
        middle = ((x0 + x1) / 2, (y0 + y1) / 2)
        flat = 2.4

        def up(x, y):
            far = max(abs(x - middle[0]), abs(y - middle[1]))
            return TOP - 0.02 + high * min((x1 - middle[0] - far) / (x1 - middle[0] - flat), 1.0)

        def bar(points, wide, deep):
            for (a, b), (c, d) in zip(points, points[1:]):
                p, q = np.array((a, b, up(a, b))), np.array((c, d, up(c, d)))
                heap.pipe("yard iron", [p, q], wide / 2, 6)
                heap.pipe("yard iron", [p - (0, 0, deep), q - (0, 0, deep)], wide / 3, 6)

        many = 10
        for k in range(1, many):
            x, y = x0 + (x1 - x0) * k / many, y0 + (y1 - y0) * k / many
            off = abs(x - middle[0])
            inner = max(off, flat)
            bar([(x, y0), (x, middle[1] - inner), (x, middle[1] + inner), (x, y1)] if off < flat else [(x, y0), (x, middle[1] - off), (x, middle[1] + off), (x, y1)], 0.040, 0.090)  # fmt: skip
            bar([(x0, y), (middle[0] - inner, y), (middle[0] + inner, y), (x1, y)] if off < flat else [(x0, y), (middle[0] - off, y), (middle[0] + off, y), (x1, y)], 0.040, 0.090)  # fmt: skip
        for sx in (-1, 1):
            for sy in (-1, 1):
                corner = (x1 if sx > 0 else x0, y1 if sy > 0 else y0)
                bar([corner, (middle[0] + sx * flat, middle[1] + sy * flat)], 0.080, 0.140)
        for far in (flat, 4.7, x1 - middle[0]):
            ring = [(middle[0] + p * far, middle[1] + q * far) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]  # fmt: skip
            bar(ring, 0.070, 0.120)


def floors():
    """What one stands on up there, as `floors.rs` reads it, in the plan's metres."""
    west, south, east, north = LEFT + 0.03, LOW + 0.03, RIGHT - 0.03, HIGH - 0.03
    level, (x, y) = RISES * 17, SPIRAL
    return [
        [0, west, south, east, B, UP, 0, 0],
        [0, west, D, east, north, UP, 0, 0],
        [0, west, B - 0.5, A, D + 0.5, UP, 0, 0],
        [0, C, B - 0.5, east, D + 0.5, UP, 0, 0],
        [0, PLATFORM[0], B - 0.5, PLATFORM[2], PLATFORM[3], UP, 0, 0],
        # Up the stairs: along y as far as the landing, and from it along x.
        [2, *FLIGHT, level, 0.0, 0],
        [0, *LANDING, level, 0, 0],
        [1, *SECOND, UP, level, 0],
        [0, x, D - 0.50, x + 0.95, D + 0.05, UP, 0, 0],
        [3, x, y, 0.075, FAR, 0.0, math.radians(TURNS), UP],
    ]


def check():
    yard = Yard()
    heap = yard.heap
    for (mat, _stretch), (verts, _faces) in heap.parts.items():
        points = np.concatenate(verts)
        assert np.isfinite(points).all(), mat
        assert points[:, 0].min() > LEFT - 0.26 and points[:, 0].max() < RIGHT + 0.26, mat
        assert points[:, 1].min() > LOW - 0.02 and points[:, 1].max() < HIGH + 0.26, mat
        assert points[:, 2].min() > -0.05 and points[:, 2].max() < TOP + 1.2, mat
    twice = back_to_back(heap)
    assert not twice, twice
    # Nothing of it is before the S as one comes in, up to where one's eyes are.
    for x, _y in columns():
        assert abs(x - FOUNTAIN[0]) > 1.2, x
    print(f"{len(heap.parts)} shapes, {heap.triangles()} triangles and {len(heap.lights)} lanterns")


if __name__ == "__main__":
    check()
