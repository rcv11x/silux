"""The way in: a floor of black and cream with the S in brass, the box where tickets are sold,
the counter with the museum in small, the cloakroom with a coat nobody came back for, and a
little shop with its shutter half down, where the only light is.

    python3 tools/museum/hall.py        checks it

Only numbers, in metres of its own: x goes from the guard's room to the lavatories, and y
from the street in. `hall_room.py` makes it in Blender and `plan.HALL` says where it is.
"""

import math

import logo
import numpy as np
import plan
from heap import Heap, back_to_back, spun, walked
from till import Till

LONG, WIDE, HIGH = 12.0, 8.0, 4.20
TURN = 2 * math.pi
# The street door, the one of the guard's room and the one of the lavatories: from, to and
# how high, along their walls.
STREET, GUARD, BATHS = (3.00, 5.40, 2.95), (3.30, 4.50, 2.30), (1.85, 2.75, 2.12)
# From where to where the wall between it and the guard's room goes, along x.
GUARD_WALL = (-plan.HALL[0][0] + 10.0 - plan.THICK / 2, 0.0)
# The S of the floor: its middle and how big its ring is.
MEDAL, RING = (4.20, 3.60), 1.15
# The shop: from where to where, how deep, and how far down its shutter is.
SHOP, SHOP_DEEP, SHUTTER = (6.70, 11.30), 1.55, 1.98


def letter(size, coarse=1):
    """The S of the logo, `size` tall, as what one has to draw to get it: its track and its
    two rings, each a way and half as wide as its line is. `coarse`, one point of every so
    many of each ring."""
    unit = size / (2 * logo.TALL)
    track, *rings = logo.lines(4.0)
    ways = [(track, logo.HALF)]
    ways += [(ring[::coarse], (logo.OUTER - logo.HOLE) / 2) for ring in rings]
    return [([(x * unit, y * unit) for x, y in way], half * unit) for way, half in ways]


class Hall:
    def __init__(self, seed=1957):
        self.heap, self.rng = Heap(long=3.0, along=0), np.random.default_rng(seed)
        # What has words of its own: which, how big, where, which way they look and of what.
        self.words = []
        self.floor()
        self.walls()
        self.street_door()
        self.tickets()
        self.counter()
        self.cloakroom()
        self.shop()
        self.rest()

    # -- all round ----------------------------------------------------------------------

    def floor(self):
        """Squares of marble as wide as a step, and the ring with the S let into them."""
        heap, rng, each = self.heap, self.rng, 0.50
        x0, y0 = MEDAL
        for i in range(int(LONG / each)):
            for k in range(int(WIDE / each)):
                x, y = i * each, k * each
                mat = "hall black marble" if (i + k) % 2 else "hall cream marble"
                up = rng.normal(0, 0.0003)
                heap.stone(mat, x + each / 2, y + each / 2, each - 0.0016, each - 0.0016, up, 0.012, 0.0014)  # fmt: skip
        for r, wide in ((RING, 0.040), (RING - 0.09, 0.012), (RING - 0.62, 0.012)):
            a = np.linspace(0, TURN, 121)
            grid = [[(x0 + q * math.cos(t), y0 + q * math.sin(t), 0.0014) for t in a] for q in (r + wide / 2, r - wide / 2)]  # fmt: skip
            heap.sheet("hall brass", grid)
        # Between its rings, one ray to each hour of the round.
        for k in range(48):
            a, far = TURN * k / 48, RING - 0.10
            near = RING - (0.30 if k % 4 else 0.52)
            ends = [(x0 + q * math.cos(a), y0 + q * math.sin(a)) for q in (near, far)]
            self.strip("hall brass", ends, 0.007 if k % 4 else 0.016, 0.0014)
        for way, half in letter(0.92):
            self.strip("hall brass", [(x0 + x, y0 + y) for x, y in way], 2 * half, 0.0016)

    def mark(self, mat, size, place, thick=1.0, sides=6):
        """A little S of metal: `place` takes each of its points to where it goes, and `thick`,
        how round its line is for how wide it should be."""
        for way, half in letter(size, 4):
            self.heap.pipe(mat, [place(p, q) for p, q in way], half * thick, sides)

    def strip(self, mat, points, wide, up):
        points = [np.array(p) for p in points]
        left, right = [], []
        for n, here in enumerate(points):
            way = points[min(n + 1, len(points) - 1)] - points[max(n - 1, 0)]
            way = way / np.linalg.norm(way)
            across = np.array((-way[1], way[0])) * wide / 2
            left.append((*(here + across), up))
            right.append((*(here - across), up))
        self.heap.sheet(mat, [left, right], turned=True)

    def wall(self, start, way, long, out, holes=(), windows=()):
        """Panels of walnut up to one's waist, plaster with a moulding over them, and what
        runs along its top. `holes`, its doors: from, to and how high; `windows`, over the
        panels: from, to, sill and head."""
        heap = self.heap
        turned = way[0] * out[1] - way[1] * out[0] > 0

        def on(u, v, w):
            return (start[0] + way[0] * u + out[0] * w, start[1] + way[1] * u + out[1] * w, v)

        def slab(mat, u, v, w, soft=0.0):
            one, other = np.array(on(u[0], v[0], w[0])), np.array(on(u[1], v[1], w[1]))
            low, high = np.minimum(one, other), np.maximum(one, other)
            heap.block(mat, low, high, soft) if soft else heap.box(mat, low, high)

        edges = [0.0, *(v for a, b, _t in holes for v in (a, b)), long]
        for a, b in zip(edges[::2], edges[1::2]):
            # Under the board that goes round each door, and not as far as its edge: there would be
            # two faces in the same place.
            a, b = a + 0.10 * (a > 0.0), b - 0.10 * (b < long)
            if b - a < 0.02:
                continue
            slab("hall walnut", (a, b), (0.0, 0.16), (0.0, 0.028), 0.004)
            slab("hall walnut", (a, b), (0.16, 1.16), (0.0, 0.012))
            slab("hall walnut", (a, b), (1.16, 1.22), (0.0, 0.034), 0.006)
            many = max(round((b - a) / 0.62), 1)
            for k in range(many):
                left, right = a + (b - a) * k / many + 0.055, a + (b - a) * (k + 1) / many - 0.055
                if right - left < 0.12:
                    continue
                for low, high in ((0.26, 1.06),):
                    slab("hall walnut", (left, right), (low, low + 0.022), (0.012, 0.024), 0.003)
                    slab("hall walnut", (left, right), (high - 0.022, high), (0.012, 0.024), 0.003)
                    # Between those two: over them, each corner would have two faces in one place.
                    for u in ((left, left + 0.022), (right - 0.022, right)):
                        slab("hall walnut", u, (low + 0.022, high - 0.022), (0.012, 0.024), 0.003)
                    slab("hall burr", (left + 0.05, right - 0.05), (low + 0.05, high - 0.05), (0.012, 0.018), 0.003)  # fmt: skip
        pieces = [(a, b, 1.22, HIGH) for a, b in zip(edges[::2], edges[1::2]) if b - a >= 0.02]
        pieces += [(a, b, top, HIGH) for a, b, top in holes]
        for c, d, sill, head in windows:
            a, b, foot, top = next(piece for piece in pieces if piece[0] <= c and d <= piece[1])
            pieces.remove((a, b, foot, top))
            pieces += [(a, c, foot, top), (d, b, foot, top), (c, d, foot, sill), (c, d, head, top)]
        for a, b, foot, top in pieces:
            many = max(int((b - a) / 0.35), 1)
            grid = [[on(u, v, 0.0) for u in np.linspace(a, b, many + 1)] for v in np.linspace(foot, top, 10)]  # fmt: skip
            heap.sheet("hall plaster", grid, turned=turned)
        # The cornice: a curve out to the ceiling.
        curve = [(0.0, HIGH - 0.26), (0.022, HIGH - 0.255), (0.026, HIGH - 0.225), (0.050, HIGH - 0.210), (0.075, HIGH - 0.165), (0.130, HIGH - 0.080), (0.175, HIGH - 0.055), (0.185, HIGH - 0.020), (0.210, HIGH)]  # fmt: skip
        grid = [[on(u, v, w) for u in np.linspace(0.0, long, 25)] for w, v in curve]
        heap.sheet("hall plaster", grid, turned=turned)
        for a, b, top in holes:
            for u in ((a - 0.11, a), (b, b + 0.11)):
                # Where a wall ends in its door, that side is of the next wall.
                if u[0] >= 0.0 and u[1] <= long:
                    slab("hall walnut", u, (0.0, top + 0.11), (-0.02, 0.040), 0.006)
            slab("hall walnut", (a, b), (top, top + 0.11), (-0.02, 0.040), 0.006)

    def walls(self):
        a, b, top = GUARD
        self.wall((0, 0), (1, 0), LONG, (0, 1), (STREET,))
        self.wall((LONG, 0), (0, 1), WIDE, (-1, 0), (BATHS,))
        self.wall((LONG, WIDE), (-1, 0), LONG, (0, -1))
        self.wall((0, WIDE), (0, -1), WIDE, (1, 0), ((WIDE - b, WIDE - a, top),))
        # The wall it is cut out of is the museum's, as thick as two, and on its other side there
        # is no frame either.
        near = GUARD_WALL[0]
        self.heap.lining("hall walnut", GUARD_WALL, (a, b), top + 0.022)
        for y in ((a - 0.090, a + 0.004), (b - 0.004, b + 0.090)):
            self.heap.block("hall walnut", (near - 0.032, y[0], 0.0), (near + 0.002, y[1], top + 0.010), 0.005)  # fmt: skip
        self.heap.block("hall black marble", (near, a + 0.022, -0.015), (0.0, b - 0.022, 0.004), 0.002)  # fmt: skip
        grid = [[(x, y, HIGH) for x in np.linspace(0, LONG, 31)] for y in np.linspace(0, WIDE, 21)]
        self.heap.sheet("hall plaster", grid, turned=True)
        self.chandelier()

    def chandelier(self):
        """A rose on the ceiling, and from it the lamp: six arms, that nobody has turned on."""
        x, y = MEDAL
        rose = [(0.0, HIGH - 0.050), (0.06, HIGH - 0.048), (0.10, HIGH - 0.030), (0.22, HIGH - 0.026), (0.30, HIGH - 0.012), (0.40, HIGH - 0.010), (0.44, HIGH)]  # fmt: skip
        self.heap.turned("hall plaster", (x, y, 0.0), rose, 48)
        self.heap.pipe("hall brass", [(x, y, HIGH - 0.05), (x, y, 3.10)], 0.012, 12)
        body = [(0.0, 2.74), (0.020, 2.755), (0.034, 2.80), (0.020, 2.85), (0.060, 2.90), (0.072, 2.95), (0.040, 3.01), (0.018, 3.04), (0.026, 3.08), (0.012, 3.12)]  # fmt: skip
        self.heap.turned("hall brass", (x, y, 0.0), body, 28)
        for k in range(6):
            a = TURN * k / 6 + 0.26
            c, s = math.cos(a), math.sin(a)
            arm = [(0.05, 2.94), (0.20, 2.86), (0.36, 2.84), (0.48, 2.91), (0.50, 3.00)]
            self.heap.pipe("hall brass", [(x + r * c, y + r * s, z) for r, z in arm], 0.0085, 10)
            shade = [(0.020, 3.00), (0.040, 3.01), (0.075, 3.05), (0.098, 3.11), (0.106, 3.18), (0.103, 3.18), (0.094, 3.11), (0.071, 3.055), (0.038, 3.016)]  # fmt: skip
            self.heap.turned("hall opal", (x + 0.50 * c, y + 0.50 * s, 0.0), shade, 24)

    def street_door(self):
        """Two leaves of glass and walnut with their bars of brass, shut; and over them a
        window the name of the museum is on, to be read from outside."""
        a, b, top = STREET
        heap, y = self.heap, -0.12
        middle, sill = (a + b) / 2, 2.32
        heap.block("hall walnut", (a, y - 0.05, sill), (b, y + 0.05, sill + 0.09), 0.005)
        for x0, x1 in ((a, middle - 0.003), (middle + 0.003, b)):
            for u in ((x0, x0 + 0.105), (x1 - 0.105, x1)):
                heap.block("hall walnut", (u[0], y - 0.024, 0.008), (u[1], y + 0.024, sill), 0.004)
            for v in ((0.008, 0.34), (0.98, 1.08), (sill - 0.115, sill)):
                heap.block("hall walnut", (x0 + 0.105, y - 0.024, v[0]), (x1 - 0.105, y + 0.024, v[1]), 0.004)  # fmt: skip
            heap.block("hall brass", (x0 + 0.02, y + 0.024, 0.03), (x1 - 0.02, y + 0.027, 0.28), 0.0012)  # fmt: skip
            for low, high in ((0.34, 0.98), (1.08, sill - 0.115)):
                heap.box("hall pane", (x0 + 0.105, y - 0.004, low), (x1 - 0.105, y + 0.004, high))
            # To push by: a bar across, on two brackets.
            for x in (x0 + 0.15, x1 - 0.15):
                heap.pipe("hall brass", [(x, y + 0.024, 1.03), (x, y + 0.085, 1.03)], 0.010, 10)
            heap.pipe("hall brass", [(x0 + 0.13, y + 0.085, 1.03), (x1 - 0.13, y + 0.085, 1.03)], 0.0165, 16, shut=True)  # fmt: skip
        heap.box("hall pane", (a, y - 0.004, sill + 0.09), (b, y + 0.004, top))
        # What the wall is lined with where the door goes through it, and its sill: with none,
        # one saw the sky all round it.
        for x0, x1 in ((a - 0.030, a + 0.006), (b - 0.006, b + 0.030)):
            heap.block("hall walnut", (x0, -0.198, -0.004), (x1, 0.004, top), 0.001)
        heap.block("hall walnut", (a, -0.198, top - 0.006), (b, 0.004, top + 0.030), 0.001)
        heap.block("hall steel", (a, -0.198, -0.015), (b, 0.030, 0.0030), 0.001)
        # Shut for the night: behind the glass, the shutter of the street, down to the ground.
        # Through it one saw that there is no street there, but the sky as far as the floor.
        out, each, grid = -0.176, 0.076, []
        for k in range(math.ceil(sill / each)):
            for t in (0.0, 0.25, 0.60, 0.92):
                z = max(sill - each * (k + t), 0.045)
                grid.append([(x, out + 0.011 * math.sin(math.pi * t), z) for x in np.linspace(a + 0.02, b - 0.02, 13)])  # fmt: skip
        heap.cloth("hall shutter", grid, thick=0.0012)
        heap.block("hall steel", (a + 0.02, out - 0.012, 0.002), (b - 0.02, out + 0.016, 0.062), 0.004)  # fmt: skip
        for x in (a, b - 0.034):
            heap.block("hall steel", (x, out - 0.022, 0.002), (x + 0.034, out + 0.024, sill - 0.002), 0.002)  # fmt: skip
        # The mat, sunk in the floor, with its frame.
        heap.block("hall brass", (a + 0.10, 0.10, -0.004), (b - 0.10, 1.30, 0.0024), 0.001)
        for k in range(56):
            x = a + 0.14 + k * (b - a - 0.28) / 55
            heap.box("hall mat", (x - 0.013, 0.14, 0.0), (x + 0.013, 1.26, 0.0060))

    def joinery(self, x, out, across, high, low=0.0, dado=1.06):
        """The side of a piece of furniture as big as a wall, as a joiner of its time would
        have left it: a plinth, a rail at one's elbow and another on top, and between its
        uprights, raised panels of burr with their mouldings. It looks at `out`, along x."""
        (y0, y1), heap = across, self.heap

        def slab(mat, y, z, w, soft, tuck=0.0):
            # No two of its parts end in the same place, nor where the furniture does: they
            # would be seen now one and now the other. `tuck`, how much less than the others.
            a, b = sorted((x + out * w[0], x + out * (w[1] - tuck)))
            left, right = max(y[0], y0 + 0.0005 + tuck), min(y[1], y1 - 0.0005 - tuck)
            heap.block(mat, (a, left, z[0]), (b, right, z[1]), soft)

        slab("hall walnut", (y0, y1), (low, low + 0.15), (-0.002, 0.030), 0.006)
        slab("hall walnut", (y0, y1), (high - 0.13, high), (-0.002, 0.016), 0.003, 0.0006)
        slab("hall walnut", (y0 - 0.0, y1), (high - 0.028, high + 0.012), (-0.002, 0.046), 0.013)
        rows = [(low + 0.15, high - 0.13)]
        if high > dado + 0.6:
            slab("hall walnut", (y0, y1), (dado, dado + 0.10), (-0.002, 0.016), 0.003, 0.0006)
            slab("hall walnut", (y0, y1), (dado + 0.036, dado + 0.064), (-0.002, 0.034), 0.010)
            rows = [(low + 0.15, dado), (dado + 0.10, high - 0.13)]
        many = max(round((y1 - y0) / 0.66), 1)
        stops = np.linspace(y0, y1 - 0.085, many + 1)
        for y in stops:
            slab("hall walnut", (y, y + 0.085), (low + 0.15, high - 0.13), (-0.002, 0.016), 0.003, 0.0012)  # fmt: skip
        for a, b in zip(stops, stops[1:]):
            left, right = a + 0.085, b
            for foot, top in rows:
                # The moulding, that catches the light on two of its sides and not on the others.
                for y, z in (((left, right), (foot, foot + 0.020)), ((left, right), (top - 0.020, top)), ((left, left + 0.020), (foot, top)), ((right - 0.020, right), (foot, top))):  # fmt: skip
                    slab("hall walnut", y, z, (-0.002, 0.024), 0.008)
                slab("hall burr", (left + 0.055, right - 0.055), (foot + 0.055, top - 0.055), (-0.002, 0.011), 0.009)  # fmt: skip

    def notice(self, x, out, y, z, size, lines):
        """A frame of brass with its glass, hung on something that looks at `out`, along x,
        and what it says: each line, how big and how high it is."""
        heap, (wide, tall) = self.heap, size
        for off, grow, mat, soft in ((0.0, 0.0, "hall brass", 0.004), (0.008, -0.016, "hall cream paper", 0.001)):  # fmt: skip
            a, b = sorted((x, x + out * (0.010 + off * 0.6)))
            half = wide / 2 + grow, tall / 2 + grow
            heap.block(mat, (a, y - half[0], z - half[1]), (b, y + half[0], z + half[1]), soft)
        for words, big, up in lines:
            place = (x + out * 0.0156, y, z + up)
            self.words.append((words, big, place, (math.pi / 2, 0.0, out * math.pi / 2), "hall ink"))  # fmt: skip

    # -- where tickets are sold ------------------------------------------------------------

    def tickets(self):
        """A box of walnut and glass in the corner, with its little arch, its grille and its
        rolls of tickets. On the glass, when it opens."""
        heap, x0, x1, y0, y1 = self.heap, 0.55, 2.45, 6.35, 7.98
        for x in (x0, x1 - 0.09):
            for y in (y0, y1 - 0.09):
                heap.block("hall walnut", (x, y, 0.0), (x + 0.09, y + 0.09, 2.625), 0.006)
        # What joins them under the roof, that would be in the air without it.
        for x in (x0 + 0.015, x1 - 0.065):
            heap.block("hall walnut", (x, y0 + 0.095, 2.48), (x + 0.05, y1 - 0.085, 2.625), 0.004)
        heap.block("hall walnut", (x0 + 0.085, y1 - 0.07, 2.48), (x1 - 0.085, y1 - 0.02, 2.625), 0.004)  # fmt: skip
        heap.block("hall walnut", (x0 + 0.02, y0 + 0.02, 0.0), (x1 - 0.02, y1 - 0.02, 0.10), 0.006)
        # Below, panels; at one's elbow, a shelf of marble on both sides of the glass.
        for a, b in ((x0 + 0.09, (x0 + x1) / 2 - 0.02), ((x0 + x1) / 2 + 0.02, x1 - 0.09)):
            heap.block("hall walnut", (a, y0 + 0.025, 0.10), (b, y0 + 0.055, 1.02), 0.004)
            heap.block("hall burr", (a + 0.09, y0 + 0.017, 0.20), (b - 0.09, y0 + 0.027, 0.92), 0.005)  # fmt: skip
        for x in (x0 + 0.025, x1 - 0.055):
            heap.block("hall walnut", (x, y0 + 0.09, 0.10), (x + 0.030, y1 - 0.09, 1.02), 0.004)
        for x, out in ((x0 + 0.025, -1), (x1 - 0.025, 1)):
            self.joinery(x, out, (y0 + 0.09, y1 - 0.09), 1.015)
        heap.block("hall cream marble", (x0 - 0.05, y0 - 0.16, 1.02), (x1 + 0.05, y0 + 0.34, 1.055), 0.006)  # fmt: skip
        # The glass: with an arch to talk through, that a grille of brass closes.
        middle, half, foot, spring = (x0 + x1) / 2, 0.20, 1.055, 1.30
        y = y0 + 0.045
        arch = [(middle + half * math.cos(a), spring + half * math.sin(a)) for a in np.linspace(math.pi, 0, 19)]  # fmt: skip
        left = [(x0 + 0.09, foot), (middle - half, foot), *arch[:10], (middle, 2.30), (x0 + 0.09, 2.30)]  # fmt: skip
        right = [(x1 - 0.09, 2.30), (middle, 2.30), *arch[9:], (middle + half, foot), (x1 - 0.09, foot)]  # fmt: skip
        for outline in (left, right):
            self.pane(outline, y)
        heap.pipe("hall brass", [(middle - half, y, foot), *((a, y, b) for a, b in arch), (middle + half, y, foot)], 0.0085, 10)  # fmt: skip
        for k in range(1, 9):
            x = middle - half + k * 2 * half / 9
            high = spring + math.sqrt(max(half**2 - (x - middle) ** 2, 0.0))
            heap.pipe("hall brass", [(x, y, 1.16), (x, y, high)], 0.0032, 8)
        for z in (1.16, 1.30):
            heap.pipe("hall brass", [(middle - half, y, z), (middle + half, y, z)], 0.0040, 8)
        for x in (x0 + 0.045, x1 - 0.045):
            heap.box("hall pane", (x - 0.003, y0 + 0.09, 1.055), (x + 0.003, y1 - 0.09, 2.30))
        # What it is, over it, on a board with its own cornice.
        heap.block("hall walnut", (x0 - 0.02, y0 - 0.03, 2.30), (x1 + 0.02, y0 + 0.10, 2.62), 0.005)
        heap.block("hall gilt", (x0 + 0.06, y0 - 0.036, 2.35), (x1 - 0.06, y0 - 0.028, 2.57), 0.002)
        heap.block("hall dark", (x0 + 0.075, y0 - 0.040, 2.365), (x1 - 0.075, y0 - 0.034, 2.555), 0.002)  # fmt: skip
        heap.block("hall walnut", (x0 - 0.07, y0 - 0.08, 2.62), (x1 + 0.07, y1, 2.68), 0.014)
        # Inside: four rolls of tickets on their rod, the till, a stool and the stamp.
        for k, colour in enumerate(("rose", "blue", "cream", "green")):
            x = middle + 0.34 + k * 0.075
            heap.turned(f"hall {colour} paper", (x, y0 + 0.22, 1.135), [(0.010, 0.0), (0.050, 0.0), (0.050, 0.048), (0.010, 0.048)], 28, "x")  # fmt: skip
            tail = [[(x + w, y0 + 0.17 - 0.004 * math.sin(t * 3), 1.135 - 0.078 * t) for w in (0.0, 0.048)] for t in np.linspace(0, 1, 6)]  # fmt: skip
            heap.cloth(f"hall {colour} paper", tail)
        heap.pipe("hall brass", [(middle + 0.30, y0 + 0.22, 1.135), (middle + 0.68, y0 + 0.22, 1.135)], 0.006, 8)  # fmt: skip
        # The till looks at whoever sits there, and a little at whoever comes: on a stand, that
        # the shelf isn't as deep as it is.
        heap.block("hall walnut", (middle - 0.80, y0 + 0.335, 0.10), (middle - 0.22, y0 + 0.50, 1.055), 0.005)  # fmt: skip
        self.till(middle - 0.53, y0 + 0.275, 1.055, math.radians(74))
        heap.turned("hall walnut", (middle, y0 + 0.90, 0.0), [(0.19, 0.10), (0.19, 0.12), (0.06, 0.15), (0.030, 0.30), (0.030, 0.62), (0.16, 0.70), (0.18, 0.72), (0.18, 0.745), (0.0, 0.752)], 32)  # fmt: skip

    def pane(self, outline, y):
        """Glass with that outline, as wide as nothing: seen from both sides."""
        many = len(outline)
        for off, turned in ((-0.003, False), (0.003, True)):
            verts = [(x, y + off, z) for x, z in outline]
            middle = np.mean(verts, axis=0)
            faces = [(k, (k + 1) % many, many) for k in range(many)]
            self.heap.add("hall pane", [*verts, tuple(middle)], [f if turned else f[::-1] for f in faces])  # fmt: skip

    def till(self, x, y, z, turn):
        """What `till.py` has, turned as far as that, and what it says."""
        made, c, s = Till(letter), math.cos(turn), math.sin(turn)
        for (mat, _stretch), (verts, faces) in made.heap.parts.items():
            self.heap.add(mat, spun(np.concatenate(verts), turn, (0.0, 0.0)) + (x, y, z), faces)
        for words, size, (px, py, pz), (up, round_it), mat in made.words:
            place = (x + px * c - py * s, y + px * s + py * c, z + pz)
            self.words.append((words, size, place, (up, 0.0, round_it + turn), mat))

    # -- the counter --------------------------------------------------------------------------

    def counter(self):
        """Round, of walnut with ribs, with its top of marble. On it, all of the museum in
        small, a bell, and a lamp of green glass."""
        heap, (x0, y0) = self.heap, (5.60, 7.35)
        a0, a1, far, near = math.radians(195), math.radians(345), 1.75, 1.30
        ribs = 84
        grid = []
        for z in (0.0, 0.10, 0.1001, 1.00):
            row = []
            for k in range(ribs * 6 + 1):
                a = a0 + (a1 - a0) * k / (ribs * 6)
                r = far - 0.06 + (0.016 * abs(math.sin(math.pi * k / 6)) if z > 0.1 else -0.02)
                row.append((x0 + r * math.cos(a), y0 + r * math.sin(a), z))
            grid.append(row)
        heap.sheet("hall walnut", grid)
        arc = np.linspace(a0, a1, 73)
        ring = lambda r, z: [(x0 + r * math.cos(a), y0 + r * math.sin(a), z) for a in arc]  # noqa: E731
        heap.sheet("hall cream marble", [ring(far, 1.00), ring(far + 0.006, 1.008), ring(far + 0.006, 1.036), ring(far - 0.002, 1.044), ring(near, 1.044)])  # fmt: skip
        heap.sheet("hall walnut", [ring(near, 1.044), ring(near, 0.0)])
        for a in (a0, a1):
            c, s = math.cos(a), math.sin(a)
            side = [(x0 + r * c, y0 + r * s, z) for r, z in ((near, 0.0), (far - 0.05, 0.0), (far - 0.05, 1.0), (near, 1.0))]  # fmt: skip
            heap.add("hall walnut", side, [(0, 1, 2, 3) if a == a0 else (3, 2, 1, 0)])
        self.model(x0 - 0.02, y0 - 1.53, 1.044)
        # The bell, and the lamp on its bent arm.
        bx, by = x0 + 0.72, y0 - 1.36
        heap.turned("hall dark", (bx, by, 1.044), [(0.045, 0.0), (0.045, 0.008), (0.036, 0.014), (0.0, 0.014)], 28)  # fmt: skip
        heap.turned("hall brass", (bx, by, 1.060), [(0.040, 0.0), (0.041, 0.003), (0.034, 0.020), (0.018, 0.031), (0.004, 0.034), (0.004, 0.042), (0.008, 0.044), (0.007, 0.050), (0.0, 0.052)], 28)  # fmt: skip
        lx, ly = x0 - 1.02, y0 - 1.12
        heap.turned("hall brass", (lx, ly, 1.044), [(0.085, 0.0), (0.085, 0.010), (0.050, 0.022), (0.014, 0.034)], 32)  # fmt: skip
        # Its stem, dark: right under the tube, one of brass was as another.
        heap.turned("hall dark", (lx, ly, 1.044), [(0.0125, 0.032), (0.0110, 0.20), (0.0110, 0.33)], 32)  # fmt: skip
        shade = []
        for k in range(13):
            a = math.pi * k / 12
            shade.append([(lx + u, ly - 0.075 * math.cos(a), 1.384 + 0.055 * math.sin(a)) for u in np.linspace(-0.135, 0.135, 9)])  # fmt: skip
        heap.cloth("hall green glass", shade, "hall opal", 0.0030)

    def model(self, x, y, z):
        """The museum itself, out of its own plan: its walls in pale wood on a board, with a
        valve as big as a thumb where the last one is."""
        heap, small = self.heap, 1 / 46
        wide, deep = 28.0 * small, 37.6 * small
        # Its long side goes along the counter.
        heap.block("hall walnut", (x - deep / 2 - 0.035, y - wide / 2 - 0.035, z), (x + deep / 2 + 0.035, y + wide / 2 + 0.035, z + 0.026), 0.004)  # fmt: skip
        heap.box("hall felt", (x - deep / 2 - 0.02, y - wide / 2 - 0.02, z + 0.026), (x + deep / 2 + 0.02, y + wide / 2 + 0.02, z + 0.0268))  # fmt: skip

        def there(px, py):
            return x + (py - 18.8) * small, y - (px - 14.0) * small

        for axis, across, start, end, high, holes in plan.WALLS:
            pieces, here = [], start
            for low, top, sill, head in sorted(holes):
                pieces += [(here, low, 0.0, high), (low, top, 0.0, sill), (low, top, head, high)]
                here = top
            pieces.append((here, end, 0.0, high))
            for a, b, low, top in pieces:
                if b - a < 0.02 or top - low < 0.02:
                    continue
                half = plan.THICK / 2
                one, other = ((a, across - half), (b, across + half)) if axis == "x" else ((across - half, a), (across + half, b))  # fmt: skip
                (u0, v0), (u1, v1) = there(*one), there(*other)
                # Cut at a height one sees into it from, as in any model.
                top = min(top, 4.6)
                heap.box("hall pale wood", (min(u0, u1), min(v0, v1), z + 0.0268 + low * small), (max(u0, u1), max(v0, v1), z + 0.0268 + top * small))  # fmt: skip
        u, v = there(*plan.LAST_CASE)
        heap.turned("hall cream marble", (u, v, z + 0.0268), [(plan.RIM * small, 0.0), (plan.RIM * small, 0.010), (plan.RIM * small - 0.006, 0.010), (plan.RIM * small - 0.006, 0.003), (0.012, 0.003), (0.012, 0.030), (0.024, 0.034), (0.0, 0.036)], 36)  # fmt: skip
        heap.turned("hall lit valve", (u, v, z + 0.062), [(0.010, 0.0), (0.012, 0.006), (0.012, 0.028), (0.006, 0.037), (0.0, 0.039)], 20)  # fmt: skip

    # -- the cloakroom ---------------------------------------------------------------------------

    def cloakroom(self):
        """A counter with a flap, two rails of hangers with their numbers, an umbrella and a
        coat that has been there since who knows when."""
        heap, (x0, x1, y0, y1) = self.heap, (8.40, 11.94, 5.30, 7.96)
        heap.block("hall walnut", (x0, y0, 0.0), (x0 + 0.10, y1, 2.70), 0.005)
        for x, out in ((x0, -1), (x0 + 0.10, 1)):
            self.joinery(x, out, (y0, y1), 2.70)
        self.notice(x0 - 0.011, -1, y0 + 0.98, 1.62, (0.34, 0.46), (
            ("GUARDARROPA", 0.036, 0.155), ("Cloakroom", 0.026, 0.108),
            ("Gratis con tu entrada", 0.0190, 0.030), ("Free with your ticket", 0.0165, 0.000),
            ("Lo que nadie recoja en un mes", 0.0165, -0.080), ("pasa a ser de la colección", 0.0165, -0.106),
            ("After a month, what nobody claims", 0.0145, -0.148), ("joins the collection", 0.0145, -0.170),
        ))  # fmt: skip
        heap.block("hall walnut", (x0, y0 - 0.01, 2.40), (x1, y0 + 0.10, 2.70), 0.005)
        heap.block("hall dark", (x0 + 0.40, y0 - 0.016, 2.47), (x1 - 0.40, y0 - 0.008, 2.63), 0.002)
        # Of leaves of walnut, that so big a board has to be: a grain drawn as that of a moulding
        # looked like scratches on it. And before them its plinth, its rails and its uprights.
        heap.block("hall shop back", (x0 + 0.10, y0 + 0.02, 0.0), (x1 - 0.80, y0 + 0.07, 0.98), 0.004)  # fmt: skip
        a, b = x0 + 0.1005, x1 - 0.8005
        for low, high, out in ((0.0, 0.110, 0.024), (0.110, 0.180, 0.014), (0.905, 0.979, 0.014)):
            heap.block("hall walnut", (a, y0 + 0.02 - out, low), (b, y0 + 0.0215, high), 0.005)
        for k in range(5):
            x = a + (b - a - 0.070) * k / 4
            heap.block("hall walnut", (x, y0 + 0.006, 0.1805), (x + 0.070, y0 + 0.0215, 0.9045), 0.005)  # fmt: skip
        heap.block("hall shop back", (x0 + 0.08, y0 - 0.06, 0.98), (x1 - 0.80, y0 + 0.42, 1.020), 0.006)  # fmt: skip
        # The flap, up: somebody went in and didn't lower it.
        heap.block("hall shop back", (x1 - 0.795, y0 + 0.36, 1.03), (x1 - 0.02, y0 + 0.395, 1.50), 0.005)  # fmt: skip
        for row, y in enumerate((6.62, 7.50)):
            for x in (x0 + 0.40, x1 - 0.62):
                heap.pipe("hall steel", [(x, y, 0.0), (x, y, 1.78)], 0.014, 12)
                heap.pipe("hall steel", [(x, y - 0.24, 0.012), (x, y + 0.24, 0.012)], 0.014, 12, shut=True)  # fmt: skip
            heap.pipe("hall steel", [(x0 + 0.36, y, 1.78), (x1 - 0.58, y, 1.78)], 0.014, 12, shut=True)  # fmt: skip
            number = row * 24
            x = x0 + 0.52
            while x < x1 - 0.72:
                self.hanger(x, y, 1.78, number)
                number += 1
                x += float(self.rng.uniform(0.07, 0.17))
        self.coat(x0 + 1.18, 6.62, 1.78)
        # The stand, with the one umbrella.
        ux, uy = x0 - 0.30, y0 + 0.30
        for z in (0.03, 0.62):
            ring = [(ux + 0.15 * math.cos(a), uy + 0.15 * math.sin(a), z) for a in np.linspace(0, TURN, 33)]  # fmt: skip
            heap.pipe("hall brass", ring, 0.0065, 8)
        for k in range(8):
            c, s = 0.15 * math.cos(TURN * k / 8), 0.15 * math.sin(TURN * k / 8)
            heap.pipe("hall brass", [(ux + c, uy + s, 0.03), (ux + c, uy + s, 0.62)], 0.0045, 8)
        way = [(ux - 0.05, uy, 0.035), (ux + 0.02, uy + 0.01, 0.30), (ux + 0.10, uy + 0.03, 0.72), (ux + 0.125, uy + 0.036, 0.86)]  # fmt: skip
        heap.pipe("hall umbrella", way[:3], [0.008, 0.036, 0.022], 12)
        crook = [way[2], way[3], (ux + 0.140, uy + 0.040, 0.945), (ux + 0.175, uy + 0.045, 0.975), (ux + 0.212, uy + 0.050, 0.955), (ux + 0.215, uy + 0.050, 0.915)]  # fmt: skip
        heap.pipe("hall walnut", crook, 0.0090, 10, shut=True)

    def hanger(self, x, y, z, number):
        """Wood, with its hook over the rail and its number on a round of brass."""
        turn = float(self.rng.normal(0, 0.10))
        c, s = math.cos(turn), math.sin(turn)
        hook = [(0.0, -0.105), (0.0, -0.030), (0.006, -0.012), (0.017, 0.004), (0.014, 0.022), (0.0, 0.028), (-0.013, 0.020)]  # fmt: skip
        self.heap.pipe("hall steel", [(x + p * s, y + p * c, z + q) for p, q in hook], 0.0019, 6)
        arms = [(-0.205, -0.182), (-0.12, -0.135), (0.0, -0.104), (0.12, -0.135), (0.205, -0.182)]
        self.heap.pipe("hall pale wood", [(x - p * s, y + p * c, z + q) for p, q in arms], [0.009, 0.0105, 0.012, 0.0105, 0.009], 8, shut=True)  # fmt: skip
        if number % 3 != 2:
            self.heap.turned("hall brass", (x + 0.012, y, z - 0.150), [(0.017, 0.0), (0.017, 0.0014), (0.0, 0.0014)], 18, "x")  # fmt: skip
            self.heap.pipe("hall steel", [(x + 0.012, y, z - 0.134), (x + 0.004, y, z - 0.112)], 0.0008, 4)  # fmt: skip

    def coat(self, x, y, z):
        """Long, of grey wool, on its hanger: two shoulders, its sleeves down and its folds."""
        heap, top = self.heap, z - 0.125
        grid = []
        rows = [(0.0, 0.055, 0.045), (0.02, 0.12, 0.060), (0.07, 0.205, 0.075), (0.16, 0.222, 0.085), (0.40, 0.215, 0.090), (0.70, 0.235, 0.105), (0.95, 0.262, 0.125), (1.12, 0.280, 0.140)]  # fmt: skip
        for down, wide, deep in rows:
            row = []
            for k in range(73):
                a = TURN * k / 72
                fold = 1 + 0.16 * (down / 1.12) ** 1.4 * math.sin(a * 9 + 0.6) + 0.05 * down * math.sin(a * 17)  # fmt: skip
                row.append((x + deep * math.sin(a) * fold, y + wide * math.cos(a) * (0.96 + 0.04 * fold), top - down - 0.010 * down * math.sin(3 * a)))  # fmt: skip
            grid.append(row)
        heap.cloth("hall coat", grid, thick=0.0020)
        for side in (-1, 1):
            sleeve = [(x, y + side * 0.195, top - 0.055), (x + 0.02, y + side * 0.245, top - 0.20), (x + 0.03, y + side * 0.262, top - 0.42), (x + 0.035, y + side * 0.262, top - 0.63)]  # fmt: skip
            heap.pipe("hall coat", sleeve, [0.060, 0.062, 0.057, 0.060], 16)
        for k in range(4):
            heap.turned("hall dark", (x + 0.085 + 0.012 * k, y - 0.020, top - 0.26 - 0.17 * k), [(0.0125, 0.0), (0.0110, 0.004), (0.0, 0.005)], 16, "x")  # fmt: skip

    # -- the shop ------------------------------------------------------------------------------------

    def shop(self):
        """Three shelves behind a counter, and the shutter that somebody left half way down.
        In the middle, the S in small, and on."""
        heap, (a, b), deep = self.heap, SHOP, SHOP_DEEP
        for x in (a, b - 0.12):
            heap.block("hall walnut", (x, 0.02, 0.0), (x + 0.12, deep, 2.62), 0.005)
        for x, out in ((a, -1), (b, 1)):
            self.joinery(x, out, (0.05, deep), 2.62)
        self.notice(a - 0.011, -1, 0.82, 1.64, (0.32, 0.40), (
            ("ABIERTO", 0.030, 0.135), ("Open", 0.022, 0.098),
            ("De martes a domingo", 0.0185, 0.030), ("Tuesday to Sunday", 0.0160, 0.002),
            ("10.00 – 19.00", 0.034, -0.060), ("Los lunes, cerrado", 0.0165, -0.125), ("Closed on Mondays", 0.0145, -0.150),
        ))  # fmt: skip
        heap.block("hall walnut", (a, deep - 0.10, 2.52), (b, deep + 0.02, 2.90), 0.006)
        heap.block("hall gilt", (a + 0.10, deep + 0.018, 2.59), (b - 0.10, deep + 0.026, 2.83), 0.002)  # fmt: skip
        heap.block("hall dark", (a + 0.12, deep + 0.024, 2.61), (b - 0.12, deep + 0.030, 2.81), 0.002)  # fmt: skip
        # The shutter: slats that bend a little, its foot and its two pulls.
        each, z = 0.058, 2.52
        grid = []
        while z > SHUTTER + 0.05:
            for t in (0.0, 0.3, 0.7):
                grid.append([(x, deep - 0.040 + 0.0085 * math.sin(math.pi * t), z - each * t) for x in (a + 0.12, b - 0.12)])  # fmt: skip
            z -= each
        heap.cloth("hall shutter", grid, thick=0.0010)
        heap.block("hall steel", (a + 0.12, deep - 0.055, SHUTTER), (b - 0.12, deep - 0.025, SHUTTER + 0.055), 0.004)  # fmt: skip
        for x in ((a + b) / 2 - 0.7, (a + b) / 2 + 0.7):
            heap.pipe("hall steel", [(x - 0.06, deep - 0.025, SHUTTER + 0.028), (x - 0.05, deep + 0.012, SHUTTER + 0.028), (x + 0.05, deep + 0.012, SHUTTER + 0.028), (x + 0.06, deep - 0.025, SHUTTER + 0.028)], 0.0065, 8)  # fmt: skip
        # The counter, of glass over drawers.
        heap.block(
            "hall walnut", (a + 0.12, deep - 0.52, 0.0), (b - 0.75, deep - 0.06, 0.62), 0.005
        )
        for k in range(6):
            x = a + 0.20 + k * (b - a - 1.03) / 6
            heap.block("hall burr", (x, deep - 0.066, 0.10), (x + (b - a - 1.03) / 6 - 0.05, deep - 0.054, 0.54), 0.004)  # fmt: skip
        heap.block("hall walnut", (a + 0.12, deep - 0.52, 0.92), (b - 0.75, deep - 0.48, 0.96), 0.003)  # fmt: skip
        heap.box("hall pane", (a + 0.14, deep - 0.072, 0.62), (b - 0.77, deep - 0.066, 0.945))
        heap.box("hall pane", (a + 0.12, deep - 0.52, 0.945), (b - 0.75, deep - 0.060, 0.953))
        heap.box("hall pane", (a + 0.14, deep - 0.48, 0.78), (b - 0.77, deep - 0.10, 0.786))
        self.shelves(a + 0.14, b - 0.14)
        self.trinkets(a + 0.24, b - 0.90, deep)
        self.postcards(b + 0.46, deep + 0.30)
        # The S, as it will never be so near: of the same glass as the one on the fountain, on
        # a foot of black wood.
        x, y, z, size = (a + b) / 2 - 0.10, 0.34, 1.42, 0.40
        unit, low = size / (2 * logo.TALL), z - size / 2 - 0.055
        heap.block("hall dark", (x - 0.15, y - 0.075, low - 0.050), (x + 0.15, y + 0.075, low), 0.006)  # fmt: skip
        heap.block("hall gilt", (x - 0.060, y + 0.074, low - 0.036), (x + 0.060, y + 0.0765, low - 0.014), 0.001)  # fmt: skip
        # Whoever looks at the shop has the street before them, and x on their left.
        verts, faces = logo.mesh()
        turned = np.array(verts) @ np.array(((-1.0, 0, 0), (0, 0, 1.0), (0, 1.0, 0))) * unit
        heap.add("hall amber s", turned + (x, y, z), [tuple(face) for face in faces])
        # What holds it, under its lower ring and under its last bend, each in its collar.
        for p, q in ((logo.RINGS[1][0], logo.RINGS[1][1] - logo.OUTER), (logo.TRACK[8][0], logo.TRACK[8][1] - logo.HALF)):  # fmt: skip
            foot = (x - p * unit, y, low)
            heap.pipe("hall gilt", [foot, (*foot[:2], z + q * unit + 0.002)], 0.0045, 12)
            heap.turned("hall gilt", foot, [(0.013, 0.0), (0.013, 0.003), (0.0065, 0.008)], 20)
            heap.turned("hall gilt", (*foot[:2], z + q * unit - 0.006), [(0.0045, 0.0), (0.0095, 0.002), (0.0100, 0.007), (0.0060, 0.012)], 20)  # fmt: skip
        heap.light("s", x, y + 0.10, z)

    def shelves(self, a, b):
        """What one takes home: mugs, balls with snow, T-shirts, and books with the S."""
        heap, rng = self.heap, self.rng
        heap.box("hall shop back", (a, 0.034, 0.50), (b, 0.042, 2.50))
        for z in (0.98, 1.78, 2.14):
            heap.block("hall walnut", (a, 0.04, z), (b, 0.34, z + 0.026), 0.003)
        middle = (a + b) / 2 - 0.10
        for z in (1.006, 1.806):
            self.mugs(a + 0.12, b - 0.10, z, middle if z < 1.5 else None)
        x = a + 0.16
        for k in range(9):
            if x > b - 0.30:
                break
            if k % 3 == 1:
                for n in range(5):
                    colour = ("cream", "blue", "dark", "rose", "green")[(n + k) % 5]
                    z = 2.166 + n * 0.030
                    heap.block(f"hall {colour} cloth", (x - 0.02 + rng.normal(0, 0.003), 0.07, z), (x + 0.24, 0.30, z + 0.028), 0.010)  # fmt: skip
                x += 0.34
            elif k % 3 == 0:
                for n in range(3):
                    self.globe(x + 0.05 + n * 0.125, 0.19, 2.166)
                x += 0.44
            else:
                for n in range(9):
                    tall, thick = float(rng.uniform(0.20, 0.25)), float(rng.uniform(0.016, 0.030))
                    colour = ("blue", "rose", "cream", "green", "dark")[int(rng.integers(5))]
                    heap.block(f"hall {colour} paper", (x, 0.11, 2.166), (x + thick, 0.11 + tall * 0.72, 2.166 + tall), 0.0015)  # fmt: skip
                    x += thick + 0.0008
                x += 0.12

    def mugs(self, a, b, z, middle):
        """A shelf of them, as it is at the end of a day: some were bought, some were looked at
        and left anyhow, a few are piled up, and one lies on its side. `middle`, where the S
        is, that has nothing before it."""
        rng, colours = self.rng, ("cream", "blue", "rose", "green", "dark")
        x, colour, fallen = a, 0, middle is None
        while x < b:
            if middle is not None and abs(x - middle) < 0.32:
                x = middle + 0.32
                continue
            # They come in sixes of a colour, more or less.
            if rng.random() < 0.38:
                colour = int(rng.integers(5))
            what, name = rng.random(), colours[colour]
            aside, y = rng.normal(0, 0.006), 0.225 + rng.normal(0, 0.014)
            turn = rng.normal(0.35, 0.75)
            if what < 0.17:
                # Somebody took one, or two.
                x += rng.uniform(0.09, 0.21)
                continue
            if what < 0.36:
                # Mouth to mouth, one on the other.
                self.mug(x + aside, y, z, name, turn)
                self.mug(x + aside + rng.normal(0, 0.002), y + rng.normal(0, 0.002), z + 0.1865, name, turn + rng.uniform(-1.2, 1.2), over=True)  # fmt: skip
            elif what < 0.60:
                # Two deep.
                self.mug(x + aside, 0.115 + rng.normal(0, 0.005), z, name, rng.normal(0.2, 0.5))
                self.mug(x + rng.normal(0.012, 0.012), 0.262 + rng.normal(0, 0.010), z, colours[int(rng.integers(5))], turn)  # fmt: skip
            elif what < 0.70 and not fallen:
                self.lying(x + 0.03, y, z, name)
                x, fallen = x + 0.06, True
            else:
                self.mug(x + aside, y, z, name, turn)
            x += rng.uniform(0.112, 0.150)

    def mug(self, x, y, z, colour, turn, over=False):
        """`over`, upside down: then `z` is where its foot is."""
        place = lambda px, py, up: (x + px, y + py, z + (-up if over else up))  # noqa: E731
        self.of_china(place, colour, turn, over)

    def lying(self, x, y, z, colour):
        """On its side, held by its handle."""
        a = 0.62
        c, s = math.cos(a), math.sin(a)

        def place(px, py, up):
            # Its axis goes along the shelf and a little out of it.
            along, across = up - 0.046, px
            return x + along * c - across * s, y + along * s + across * c, z + 0.0397 + py

        self.of_china(place, colour, -0.42)

    def of_china(self, place, colour, turn, mirrored=False):
        """The mug itself, with its thick lip, its foot and the ring inside it: `place` takes
        across, deep and up to where it is, and turns it inside out if it is `mirrored`."""
        heap, steps, mat = self.heap, 36, f"hall {colour} glaze"
        cup = [(0.0, 0.0030), (0.0270, 0.0030), (0.0285, 0.0), (0.0325, 0.0), (0.0360, 0.0025), (0.0390, 0.0090), (0.0396, 0.0170), (0.0396, 0.0880), (0.0390, 0.0920),
               (0.0378, 0.0932), (0.0364, 0.0920), (0.0358, 0.0880), (0.0355, 0.0180), (0.0330, 0.0105), (0.0270, 0.0075), (0.0, 0.0070)]  # fmt: skip
        turns = [TURN * k / steps for k in range(steps + 1)]
        grid = [[place(r * math.cos(t), r * math.sin(t), up) for t in turns] for r, up in cup]
        heap.sheet(mat, grid, turned=not mirrored)
        c, s = math.cos(turn), math.sin(turn)
        ear = [(0.0370, 0.0780), (0.0480, 0.0800), (0.0600, 0.0760), (0.0665, 0.0640), (0.0665, 0.0480), (0.0600, 0.0330), (0.0480, 0.0230), (0.0370, 0.0190)]  # fmt: skip
        heap.pipe(mat, [place(r * c, r * s, up) for r, up in ear], [0.0062, 0.0054, 0.0048, 0.0046, 0.0046, 0.0048, 0.0054, 0.0062], 10)  # fmt: skip
        # Its S goes round it, a quarter of the way from its handle.
        gilt, faces = "hall gilt" if colour != "cream" else "hall dark", turn + math.pi / 2

        def on_it(p, q):
            a = faces - p / 0.0398 * (1 if mirrored else -1)
            return place(0.0398 * math.cos(a), 0.0398 * math.sin(a), 0.052 + q)

        self.mark(gilt, 0.046, on_it, 0.45, 5)

    def globe(self, x, y, z):
        """A ball with snow, and in it the valve with its S."""
        heap = self.heap
        heap.turned("hall dark", (x, y, z), [(0.040, 0.0), (0.042, 0.006), (0.036, 0.022), (0.031, 0.030), (0.0, 0.031)], 28)  # fmt: skip
        ball = [(0.044 * math.sin(a), 0.066 - 0.044 * math.cos(a)) for a in np.linspace(0.75, math.pi, 20)]  # fmt: skip
        heap.turned("hall ball", (x, y, z), ball, 32)
        heap.turned("hall snow", (x, y, z + 0.0345), [(0.0315, 0.0), (0.024, 0.008), (0.010, 0.012), (0.0, 0.013)], 24)  # fmt: skip
        self.mark("hall gilt", 0.040, lambda p, q: (x - p, y, z + 0.071 + q), 0.8)

    def trinkets(self, a, b, deep):
        """In the counter: key rings, magnets and pencils, in rows on their cloth."""
        heap, rng = self.heap, self.rng
        for z, back, front in ((0.622, deep - 0.46, deep - 0.10), (0.7865, deep - 0.46, deep - 0.12)):  # fmt: skip
            heap.box("hall felt", (a, back, z), (b, front, z + 0.003))
            for column in np.arange(a + 0.05, b - 0.04, 0.075):
                for line in np.arange(back + 0.05, front - 0.03, 0.085):
                    # Some have been sold, and nobody puts them back with a ruler.
                    if rng.random() < 0.20:
                        continue
                    x, y = column + float(rng.normal(0, 0.0035)), line + float(rng.normal(0, 0.0045))  # fmt: skip
                    kind = int((x * 7 + y * 13) % 3)
                    if kind == 0:
                        ring = [(x + 0.011 * math.cos(t), y + 0.026 + 0.011 * math.sin(t), z + 0.0048) for t in np.linspace(0, TURN, 15)]  # fmt: skip
                        heap.pipe("hall steel", ring, 0.0010, 5)
                        self.mark("hall gilt", 0.040, lambda p, q, x=x, y=y, z=z: (x - p, y - q - 0.006, z + 0.0055), 0.8)  # fmt: skip
                    elif kind == 1:
                        colour = ("rose", "blue", "green", "cream")[int(rng.integers(4))]
                        heap.block(f"hall {colour} glaze", (x - 0.021, y - 0.026, z + 0.003), (x + 0.021, y + 0.026, z + 0.0075), 0.0020)  # fmt: skip
                        self.mark("hall gilt", 0.034, lambda p, q, x=x, y=y, z=z: (x - p, y - q, z + 0.0076), 0.6, 5)  # fmt: skip
                    else:
                        for k in range(3):
                            px = x - 0.013 + k * 0.013
                            heap.pipe("hall green cloth", [(px, y - 0.036, z + 0.0068), (px, y + 0.030, z + 0.0068)], 0.0036, 6)  # fmt: skip
                            heap.pipe("hall pale wood", [(px, y + 0.030, z + 0.0068), (px, y + 0.040, z + 0.0068)], [0.0036, 0.0008], 6)  # fmt: skip

    def postcards(self, x, y):
        """On a rack that turns, by the shop: four sides, with their pockets of wire."""
        heap, rng = self.heap, self.rng
        heap.turned("hall steel", (x, y, 0.0), [(0.21, 0.0), (0.21, 0.010), (0.05, 0.022), (0.016, 0.030), (0.016, 1.78), (0.0, 1.79)], 32)  # fmt: skip
        turn = 0.42
        for side in range(4):
            a = turn + side * math.pi / 2
            out, along = np.array((math.cos(a), math.sin(a))), np.array((-math.sin(a), math.cos(a)))
            for column in (-0.085, 0.085):
                for row in range(7):
                    z = 0.62 + row * 0.165
                    foot = np.array((x, y)) + out * 0.115 + along * column
                    if rng.random() > 0.10:
                        mat = f"hall card {int(rng.integers(6))}"
                        for n in range(int(rng.integers(1, 5))):
                            base = foot + out * (0.004 + 0.0016 * n)
                            lean = out * 0.020
                            sides = (base - along * 0.0525, base + along * 0.0525)
                            low, high = ([(*spot - tips, up) for spot in sides] for tips, up in ((0.0 * lean, z), (lean, z + 0.148)))  # fmt: skip
                            heap.cloth(mat, [low, high], thick=0.0008)
                    front = foot + out * 0.020
                    wire = [(*(foot - along * 0.060), z + 0.045), (*(front - along * 0.060), z + 0.030), (*(front + along * 0.060), z + 0.030), (*(foot + along * 0.060), z + 0.045)]  # fmt: skip
                    heap.pipe("hall steel", wire, 0.0014, 5)
                    heap.pipe("hall steel", [(*(front - along * 0.060), z - 0.004), (*(front + along * 0.060), z - 0.004)], 0.0014, 5)  # fmt: skip

    # -- the rest ----------------------------------------------------------------------------------------

    def rest(self):
        """A bench by the door, two posts with their rope, and the clock over the counter."""
        self.bench()
        self.posts()
        self.clock()

    def bench(self):
        heap = self.heap
        for x in (0.62, 2.10):
            for y in (0.42, 0.80):
                heap.block("hall walnut", (x, y, 0.0), (x + 0.07, y + 0.07, 0.42), 0.004)
        for k in range(5):
            heap.block("hall walnut", (0.50, 0.38 + k * 0.105, 0.42), (2.29, 0.475 + k * 0.105, 0.455), 0.006)  # fmt: skip

    def posts(self):
        heap, posts = self.heap, ((2.95, 5.55), (4.10, 5.15))
        for x, y in posts:
            heap.turned("hall brass", (x, y, 0.0), [(0.15, 0.0), (0.15, 0.012), (0.10, 0.026), (0.022, 0.040), (0.018, 0.10), (0.018, 0.90), (0.030, 0.915), (0.030, 0.945), (0.018, 0.955), (0.030, 0.985), (0.022, 1.010), (0.0, 1.016)], 32)  # fmt: skip
        (x, y), (p, q) = posts
        rope = [(x + (p - x) * t, y + (q - y) * t, 0.90 - 0.95 * t * (1 - t)) for t in np.linspace(0, 1, 25)]  # fmt: skip
        heap.pipe("hall rope", rope, 0.0165, 12)

    def clock(self):
        """Stopped at the hour the round begins."""
        heap = self.heap
        x, y, z, r = 5.60, WIDE - 0.02, 3.05, 0.34
        heap.turned("hall walnut", (x, y, z), [(r + 0.05, 0.0), (r + 0.05, 0.030), (r + 0.020, 0.052), (r, 0.046), (r, 0.030)], 60, "-y")  # fmt: skip
        heap.turned("hall ivory", (x, y - 0.030, z), [(r, 0.0), (0.0, 0.0006)], 60, "-y")
        for k in range(60):
            a, long = TURN * k / 60, 0.045 if k % 5 == 0 else 0.018
            c, s = math.sin(a), math.cos(a)
            wide = 0.0045 if k % 5 == 0 else 0.0016
            heap.pipe("hall dark", [(x - (r - 0.02) * c, y - 0.0316, z + (r - 0.02) * s), (x - (r - 0.02 - long) * c, y - 0.0316, z + (r - 0.02 - long) * s)], wide, 4)  # fmt: skip
        self.hands(x, y, z)

    def hands(self, x, y, z):
        """Those of the clock, at three."""
        heap = self.heap
        for turns, long, wide in ((3 / 12, 0.18, 0.0085), (0.0, 0.27, 0.0055)):
            a = TURN * turns
            heap.pipe("hall dark", [(x - 0.03 * math.sin(a), y - 0.036, z - 0.03 * math.cos(a)), (x + long * math.sin(a), y - 0.036, z + long * math.cos(a))], [wide, wide * 0.4], 6)  # fmt: skip


def solid():
    """What one bumps into: left, bottom, right and top of each thing."""
    found = [(0.0, -0.24, LONG, 0.0), (0.0, WIDE, LONG, WIDE + 0.24)]
    for x, (a, b, _top) in ((-0.24, GUARD), (LONG, BATHS)):
        found += [(x, -0.24, x + 0.24, a), (x, b, x + 0.24, WIDE + 0.24)]
    # The tickets, the cloakroom with its counter and its two rails, and the shop.
    found += [(0.50, 6.19, 2.50, WIDE), (8.40, 5.24, 11.14, 5.72), (8.40, 5.30, 8.50, WIDE)]
    found += [(8.70, 6.40, 11.36, 6.84), (8.70, 7.28, 11.36, 7.72),(SHOP[0], 0.0, *(SHOP[1], SHOP_DEEP))]  # fmt: skip
    # The counter is round, and these are straight: a slice of it each.
    x0, y0 = 5.60, 7.35
    for k in range(10):
        a, b = (math.radians(195 + 15 * n) for n in (k, k + 1))
        xs = [r * math.cos(t) for r in (1.30, 1.76) for t in (a, b)]
        ys = [r * math.sin(t) for r in (1.30, 1.76) for t in (a, b)]
        found.append((x0 + min(xs), y0 + min(ys), x0 + max(xs), y0 + max(ys)))
    # The bench, the posts of the rope, the postcards and the umbrella.
    found += [(0.50, 0.38, 2.29, 0.90), (2.85, 5.45, 3.05, 5.65), (4.00, 5.05, 4.20, 5.25)]
    return [*found, (11.55, 1.64, 11.97, 1.80), (7.94, 5.44, 8.26, 5.76)]


def check():
    """All of it is inside of its walls, one can walk from any door to any other, and how much
    there is."""
    heap = Hall().heap
    for (mat, _stretch), (verts, _faces) in heap.parts.items():
        points = np.concatenate(verts)
        assert np.isfinite(points).all(), mat
        # But for the boards round the guard's door, that go through the wall.
        by_it = abs(points[:, 1] - (GUARD[0] + GUARD[1]) / 2) < 0.71
        assert points[~by_it, 0].min(initial=0.0) > -0.03 and points[:, 0].max() < LONG + 0.03, mat
        assert points[:, 0].min() > GUARD_WALL[0] - 0.04, mat
        assert points[:, 1].min() > -0.20 and points[:, 1].max() < WIDE + 0.03, mat
        assert points[:, 2].min() > -0.02 and points[:, 2].max() < HIGH + 0.01, mat
    assert not back_to_back(heap), back_to_back(heap)
    assert heap.lines(GUARD_WALL, GUARD[:2], GUARD[2]), "one sees that the wall is hollow"
    gets_to = walked(solid(), (0.30, 3.90))
    for name, x, y in (("lavatories", 11.9, 2.30), ("shop", 9.0, 2.0), ("tickets", 1.5, 5.8), ("coats", 10.0, 6.0), ("street door", 4.2, 0.4), ("counter", 5.6, 5.2)):  # fmt: skip
        assert gets_to(x, y), f"nobody gets to the {name}"
    print(f"{len(heap.parts)} shapes and {heap.triangles()} triangles")


if __name__ == "__main__":
    check()
