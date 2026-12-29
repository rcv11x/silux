"""The museum's old lavatories: white tiles with their edges cut, a floor of little hexagons,
three basins under a long mirror, three stalls with their cisterns up high, and another
mirror right across from the first, for each to be in the other until they get lost.

    python3 tools/museum/baths.py       checks it

Only numbers, in metres of its own: the basins are along x at y nought, the stalls across
from them, and one comes in by x nought. `baths_room.py` makes it in Blender.
"""

import math

import numpy as np
from heap import Heap, back_to_back, bent, walked

LONG, WIDE, HIGH = 5.40, 4.20, 3.05
DOOR = (1.55, 2.45, 2.12)
# From where to where the wall between them and the hall goes, along x.
WALL = (-0.245, -0.004)
# How far up the tiles go, how big each is, and the ones that aren't as they were: by wall,
# row and place, the broken ones and the one that was changed for another.
TILED, TILE, GAP = 1.575, (0.150, 0.075), 0.0022
BROKEN = {("basins", 4, 27), ("end", 13, 9), ("stalls", 7, 30)}
CHANGED = {("basins", 9, 8)}
BASINS, BASIN_UP = (1.45, 2.55, 3.65), 0.815
TURN = 2 * math.pi
MIRROR = (0.85, 4.25, 1.16, 2.06)
# Where the stalls begin, how wide and how deep each is, and how far open each door is.
STALLS, STALL, FRONT = 0.95, 0.98, 2.88
AJAR = (0.0, 38.0, 4.0)
OTHER_MIRROR = (4.18, 5.18, 1.16, 2.06)
# Which basin drips.
DRIPS = 1
# And in how many steps the rust it leaves goes from none to brown.
RUSTY = 10


def hexagon(x, y, r, turn=math.pi / 6):
    return [(x + r * math.cos(turn + k * math.pi / 3), y + r * math.sin(turn + k * math.pi / 3)) for k in range(6)]  # fmt: skip


class Baths:
    def __init__(self, seed=1931):
        self.heap, self.rng = Heap(long=2.7, along=0), np.random.default_rng(seed)
        self.floor()
        self.walls()
        self.mirrors()
        for n, x in enumerate(BASINS):
            self.basin(n, x)
        for n in range(3):
            self.stall(n)
        self.ends()
        self.above()
        self.things()

    # -- what is all round ----------------------------------------------------------

    def floor(self):
        """Hexagons as wide as three fingers, white, with a black flower now and then and a
        border; each a little lower or higher, and three that are gone."""
        r, rng, heap = 0.0262, self.rng, self.heap
        across, down = r * math.sqrt(3), r * 1.5
        heap.add("bath grout", [(0, 0, -0.0016), (LONG, 0, -0.0016), (LONG, WIDE, -0.0016), (0, WIDE, -0.0016)], [(0, 1, 2, 3)])  # fmt: skip
        gone = {(40, 60), (41, 60), (40, 61)}
        for row in range(int(WIDE / down) + 1):
            for k in range(int(LONG / across) + 1):
                x, y = (k + 0.5 * (row % 2)) * across, row * down
                if x > LONG - r or y > WIDE - r or x < r or y < r or (row, k) in gone:
                    continue
                edge = min(x, y, LONG - x, WIDE - y)
                # A flower every ten, each row of them between two of the one before: the six
                # round one that stays white. And a line at the border.
                lines = round(y / (12 * down))
                nearest = (round(x / (10 * across) - 0.5 * (lines % 2)) + 0.5 * (lines % 2)) * 10
                away = math.hypot(x - nearest * across, y - lines * 12 * down) / across
                dark = (0.8 < away < 1.2 and edge > 0.30) or 0.16 < edge < 0.20
                mat = "bath dark tile" if dark else "bath floor tile"
                up, lean = rng.normal(0, 0.0004), rng.normal(0, 0.006, 2)
                outer, inner = hexagon(x, y, r - 0.0011), hexagon(x, y, r - 0.0030)
                rise = lambda p: up + (p[0] - x) * lean[0] + (p[1] - y) * lean[1]  # noqa: B023, E731
                verts = [(*p, rise(p) - 0.0016) for p in outer] + [(*p, rise(p)) for p in inner]
                faces = [(i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6) for i in range(6)]
                heap.add(mat, verts, [*faces, tuple(range(6, 12))])
        # The drain everything goes to, in the middle.
        x, y = 2.55, 1.55
        heap.turned("bath brass", (x, y, 0.0), [(0.062, 0.0), (0.062, 0.0022), (0.050, 0.0030), (0.0, 0.0030)], 32)  # fmt: skip
        for ring, many in ((0.016, 5), (0.034, 11)):
            for k in range(many):
                a = 2 * math.pi * k / many
                heap.turned("bath dark", (x + ring * math.cos(a), y + ring * math.sin(a), 0.0), [(0.0042, 0.0032), (0.0, 0.0033)], 8)  # fmt: skip

    def tiled(self, name, start, way, long, out, holes=()):
        """A wall of them, laid as bricks, from `start` that `way`; `out`, to the room. Where
        there is a hole, none."""
        rng, heap = self.rng, self.heap
        (wide, tall), n = TILE, 0
        for row in range(int(TILED / tall)):
            z, k = row * tall, 0
            band = row == int(TILED / tall) - 2
            along = -(row % 2) * wide / 2
            while along < long - 1e-6:
                a, b = max(along, 0.0) + GAP / 2, min(along + wide, long) - GAP / 2
                along += wide
                k += 1
                for p, q, top in holes:
                    if z < top and a < q and b > p:
                        # Cut where the hole begins, or where it ends; and none in it.
                        a, b = (a, p - GAP / 2) if a < p else (max(a, q + GAP / 2), b)
                        # What is left of one has to have room for its slanting edges.
                        b = a if b - a < 0.022 else b
                if b - a < 0.012:
                    continue
                mat = "bath green tile" if band else "bath tile"
                if (name, row, k) in CHANGED:
                    mat = "bath other tile"
                low, high = z + GAP / 2, z + tall - GAP / 2
                deep = 0.0085 + rng.normal(0, 0.0003)
                lean = rng.normal(0, 0.004, 2)
                if (name, row, k) in BROKEN:
                    self.broken(start, way, out, a, b, low, high)
                    continue
                cut = 0.0095
                ring = [(a, low, 0.0), (b, low, 0.0), (b, high, 0.0), (a, high, 0.0), (a, low, deep * 0.45), (b, low, deep * 0.45), (b, high, deep * 0.45), (a, high, deep * 0.45), (a + cut, low + cut, deep), (b - cut, low + cut, deep), (b - cut, high - cut, deep), (a + cut, high - cut, deep)]  # fmt: skip
                mid = ((a + b) / 2, (low + high) / 2)
                verts = [self.on(start, way, out, u, v, w + (u - mid[0]) * lean[0] + (v - mid[1]) * lean[1]) for u, v, w in ring]  # fmt: skip
                faces = [(i + r, (i + 1) % 4 + r, (i + 1) % 4 + r + 4, i + r + 4) for r in (0, 4) for i in range(4)]  # fmt: skip
                heap.add(mat, verts, self.facing([*faces, (8, 9, 10, 11)], way, out))
                n += 1
        # What they are stuck with, and the moulding that ends them.
        for p, q, top in [(0.0, 0.0, 0.0), *holes]:
            if q > p and top < TILED:
                raise ValueError("a hole ends before the tiles do")
        edges = [0.0, *(v for p, q, _t in holes for v in (p, q)), long]
        for a, b in zip(edges[::2], edges[1::2]):
            # Up into the moulding: ending where it begins, a hair was left to see through.
            four = [self.on(start, way, out, u, v, 0.0012) for u, v in ((a, 0), (b, 0), (b, TILED + 0.006), (a, TILED + 0.006))]  # fmt: skip
            heap.add("bath grout", four, self.facing([(0, 1, 2, 3)], way, out))
            if name == "basins":
                # It stops at the mirror, that covers that much of the wall.
                self.moulding(start, way, out, a, MIRROR[0] - 0.005)
                self.moulding(start, way, out, MIRROR[1] + 0.005, b)
            else:
                self.moulding(start, way, out, a, b)

    def moulding(self, start, way, out, a, b):
        """What ends the tiles, from `a` to `b` along that wall, with both its ends shut."""
        curve = [(0.0, TILED), (0.013, TILED + 0.003), (0.020, TILED + 0.014), (0.014, TILED + 0.026), (0.0, TILED + 0.030)]  # fmt: skip
        grid = [[self.on(start, way, out, u, v, w) for u in (a, b)] for w, v in curve]
        self.heap.sheet("bath green tile", grid, turned=self.turns(way, out))
        many = len(curve)
        for u, faces in ((a, [tuple(range(many))]), (b, [tuple(range(many))[::-1]])):
            end = [self.on(start, way, out, u, v, w) for w, v in curve]
            self.heap.add("bath green tile", end, self.facing(faces, way, out))

    @staticmethod
    def on(start, way, out, u, v, w):
        return (start[0] + way[0] * u + out[0] * w, start[1] + way[1] * u + out[1] * w, v)

    @staticmethod
    def turns(way, out):
        """Whether going along it with the room ahead goes the other way round."""
        return way[0] * out[1] - way[1] * out[0] > 0

    def facing(self, faces, way, out):
        return [face[::-1] for face in faces] if self.turns(way, out) else faces

    def broken(self, start, way, out, a, b, low, high):
        """What is left of one: two bits by a corner, and behind them the mortar with the
        lines of the trowel."""
        bits = (
            [
                (a, low),
                (a + 0.050, low),
                (a + 0.034, low + 0.030),
                (a + 0.012, low + 0.041),
                (a, low + 0.036),
            ],  # fmt: skip
            [(b - 0.038, high), (b - 0.021, high - 0.019), (b, high - 0.031), (b, high)],
        )
        for bit in bits:
            many = len(bit)
            verts = [self.on(start, way, out, u, v, w) for w in (0.0, 0.0078) for u, v in bit]
            faces = [(i, (i + 1) % many, (i + 1) % many + many, i + many) for i in range(many)]
            top = tuple(range(many, 2 * many))
            self.heap.add("bath tile", verts, self.facing([*faces, top], way, out))
        for k in range(9):
            v = low + 0.006 + k * (high - low - 0.012) / 8
            four = [self.on(start, way, out, u, z, w) for u, z, w in ((a, v - 0.002, 0.0014), (b, v - 0.001, 0.0014), (b, v + 0.001, 0.0032), (a, v + 0.002, 0.0032))]  # fmt: skip
            self.heap.add("bath mortar", four, self.facing([(0, 1, 2, 3)], way, out))

    def walls(self):
        """Tiles up to one's shoulder and plaster over them, that has seen some damp."""
        sides = (
            ("basins", (0, 0), (1, 0), LONG, (0, 1), ()),
            ("end", (LONG, 0), (0, 1), WIDE, (-1, 0), ()),
            ("stalls", (LONG, WIDE), (-1, 0), LONG, (0, -1), ()),
            (
                "door",
                (0, WIDE),
                (0, -1),
                WIDE,
                (1, 0),
                ((WIDE - DOOR[1], WIDE - DOOR[0], DOOR[2]),),
            ),  # fmt: skip
        )
        for name, start, way, long, out, holes in sides:
            self.tiled(name, start, way, long, out, holes)
            edges = [0.0, *(v for p, q, _t in holes for v in (p, q)), long]
            pieces = [(a, b, TILED) for a, b in zip(edges[::2], edges[1::2])]
            pieces += [(p, q, top) for p, q, top in holes]
            for a, b, foot in pieces:
                many = max(int((b - a) / 0.30), 1)
                grid = [[self.on(start, way, out, u, v, 0.0) for u in np.linspace(a, b, many + 1)] for v in np.linspace(foot, HIGH, 6)]  # fmt: skip
                self.heap.sheet("bath plaster", grid, turned=self.turns(way, out))
        grid = [[(x, y, HIGH) for x in np.linspace(0, LONG, 13)] for y in np.linspace(0, WIDE, 11)]
        self.heap.sheet("bath plaster", grid, turned=True)

    # -- the mirrors ------------------------------------------------------------------

    def mirrors(self):
        """Old silver with its edges eaten away, held by clips: the long one over the basins,
        and across from it, one as tall, on the wall that ends the stalls."""
        for (a, b, low, high), y, out in ((MIRROR, 0.012, 1), (OTHER_MIRROR, FRONT - 0.012, -1)):
            face = [(a, y, low), (b, y, low), (b, y, high), (a, y, high)]
            self.heap.add("bath mirror", face, [(3, 2, 1, 0) if out > 0 else (0, 1, 2, 3)])
            back = y - out * 0.006
            for u, v in (((a - 0.004, b + 0.004), (low - 0.004, low)), ((a - 0.004, b + 0.004), (high, high + 0.004)), ((a - 0.004, a), (low, high)), ((b, b + 0.004), (low, high))):  # fmt: skip
                self.heap.box("bath dark", (u[0], min(y, back), v[0]), (u[1], max(y, back), v[1]))
            for x in np.linspace(a + 0.25, b - 0.25, 4 if b - a > 2 else 2):
                for z, up in ((low, -1), (high, 1)):
                    lo, hi = sorted((z - up * 0.014, z + up * 0.012))
                    y0, y1 = sorted((y - out * 0.004, y + out * 0.0035))
                    self.heap.block("bath chrome", (x - 0.013, y0, lo), (x + 0.013, y1, hi), 0.0012)
            self.tarnish(a, b, low, high, y + out * 0.0003, out)
        # The wall the second hangs from, that closes the row of stalls.
        x = STALLS + 3 * STALL
        self.heap.block("bath stall", (x + 0.018, FRONT, 0.0), (LONG, FRONT + 0.05, 2.30), 0.002)

    def tarnish(self, a, b, low, high, y, out):
        """Where damp has got behind its silver: in from its corners, as islands with ragged
        shores, dark in their middle and brown at their edge, and a few drops by themselves."""
        rng = np.random.default_rng(int(a * 1000))
        for u, v, across, up in ((a, low, 1, 1), (b, low, -1, 1), (a, high, 1, -1), (b, high, -1, -1)):  # fmt: skip
            for k in range(int(rng.integers(9, 16))):
                # The nearer the corner the bigger, along one edge or the other.
                far = 0.012 + 0.26 * rng.random() ** 2.4
                aside = 0.004 + 0.030 * rng.random() ** 2
                p, q = (far, aside) if rng.random() < 0.5 else (aside, far)
                size = (0.020 * (1 - far / 0.34) + 0.0025) * rng.uniform(0.35, 1.0)
                x, z = u + across * p, v + up * q
                waves = [(n, rng.uniform(0, TURN), rng.uniform(0.05, 0.26) / n**0.45) for n in (2, 3, 5, 7, 11, 17)]  # fmt: skip
                for scale, mat, lift in ((1.0, "bath brown silver", 0.0), (0.74, "bath dead silver", 0.0002)):  # fmt: skip
                    ring = []
                    for t in np.linspace(0, TURN, 41)[:-1]:
                        r = size * scale * max(1 + sum(much * math.sin(n * t + at) for n, at, much in waves), 0.25)  # fmt: skip
                        ring.append((min(max(x + r * math.cos(t), a), b), y + out * lift, min(max(z + r * math.sin(t), low), high)))  # fmt: skip
                    many = len(ring)
                    faces = [(n, (n + 1) % many, many) for n in range(many)]
                    faces = [f[::-1] for f in faces] if out > 0 else faces
                    self.heap.add(mat, [*ring, (x, y + out * lift, z)], faces)

    # -- the basins -------------------------------------------------------------------

    def basin(self, n, x):
        """Porcelain on its foot: the rim, the bowl with its soap dish, and two taps."""
        heap, up = self.heap, BASIN_UP
        half, deep = 0.300, 0.440
        middle = deep * 0.54

        def oval(a, wide, long, power=2.7):
            c, s = math.cos(a), math.sin(a)
            return (wide * math.copysign(abs(c) ** (2 / power), c), long * math.copysign(abs(s) ** (2 / power), s))  # fmt: skip

        rings = (
            # Out and in, and how high: from under it, over its rim and down to the drain.
            (0.090, 0.085, -0.200), (0.170, 0.130, -0.150), (0.265, 0.196, -0.075), (0.292, 0.212, -0.030), (half, 0.220, -0.012), (half - 0.003, 0.217, 0.000), (half - 0.012, 0.209, 0.006), (0.262, 0.176, 0.003), (0.252, 0.166, -0.006), (0.236, 0.152, -0.050), (0.196, 0.122, -0.100), (0.120, 0.076, -0.128), (0.030, 0.026, -0.136),
        )  # fmt: skip
        # Its curve, with three points to each of those, and as many round as it takes for its
        # rim not to have corners.
        curve = bent(rings, 3)
        grid = []
        for wide, long, z in curve:
            row = []
            for a in np.linspace(0, 2 * math.pi, 113):
                px, py = oval(a, wide, long)
                # Its back is straight against the wall, and the bowl is nearer to who washes.
                py = max(middle + py + (0.018 if wide < 0.27 and z > -0.14 else 0.0), 0.012)
                row.append((x + px, py, up + z))
            grid.append(row)
        heap.sheet("bath porcelain", grid)
        foot = [(0.112, 0.0), (0.112, 0.020), (0.092, 0.055), (0.074, 0.16), (0.068, 0.40), (0.078, 0.56), (0.096, 0.635)]  # fmt: skip
        heap.turned("bath porcelain", (x, 0.205, 0.0), foot, 28)
        # The drain with its cross, the hole near the rim, and what rust draws from the tap.
        heap.turned("bath chrome", (x, middle + 0.018, up - 0.1362), [(0.029, 0.0), (0.027, 0.0028), (0.019, 0.0030), (0.017, 0.0)], 24)  # fmt: skip
        heap.turned("bath dark", (x, middle + 0.018, up - 0.1362), [(0.018, 0.0008), (0.0, 0.0009)], 16)  # fmt: skip
        for turn in (0.0, math.pi / 2):
            c, s = 0.018 * math.cos(turn + 0.5), 0.018 * math.sin(turn + 0.5)
            heap.pipe("bath chrome", [(x - c, middle + 0.018 - s, up - 0.1340), (x + c, middle + 0.018 + s, up - 0.1340)], 0.0016, 5)  # fmt: skip
        for side in (-1, 1):
            self.tap(x + side * 0.165, 0.058, up + 0.004, -side, n == DRIPS and side > 0, side)
        if n == DRIPS:
            # Down the inside of the bowl, from where the drops hit it to the drain: hardly any
            # at its edges, and browner the nearer to the middle. In bands, one beside another:
            # one over another, each would take its light from the one under it.
            inside = curve[27:]
            last = len(inside) - 1

            def bowl(t, a, lift):
                k = min(int(t * last), last - 1)
                wide, long, z = (p + (q - p) * (t * last - k) for p, q in zip(inside[k], inside[k + 1]))  # fmt: skip
                px, py = oval(a, wide, long)
                return x + px, middle + 0.018 + py, up + z + lift, math.hypot(px, py)

            def stained(t, w):
                """Where it is that far down and that far aside, from its middle to its edge."""
                wide = 0.0135 - 0.0050 * t + w * w * (0.0016 * math.sin(23 * t) + 0.0011 * math.sin(61 * t))  # fmt: skip
                # Round where the drops fall, that is where it starts.
                wide *= math.sqrt(min(max(t - 0.035, 0.0) / 0.10, 1.0))
                a = -0.98 + 0.05 * math.sin(5 * t) * (1 - t)
                return bowl(t, a + w * wide / bowl(t, a, 0.0)[3], 0.00030)[:3]

            for step in range(RUSTY):
                out, into = 1 - step / RUSTY, 1 - (step + 1) / RUSTY
                for one, other in ((-out, -into), (into, out)):
                    down = np.linspace(0.036, 0.985, 72)
                    heap.sheet(f"bath rust {step}", [[stained(t, w) for w in (one, other)] for t in down])  # fmt: skip
        # Its waste, that goes round before it gets to the wall.
        way = [(x + 0.10, 0.20, up - 0.19), (x + 0.10, 0.20, 0.52), (x + 0.10, 0.17, 0.485), (x + 0.10, 0.13, 0.485), (x + 0.10, 0.10, 0.52), (x + 0.10, 0.075, 0.555), (x + 0.10, 0.0, 0.56)]  # fmt: skip
        heap.pipe("bath chrome", way, 0.0165, 12)
        if n != 1:
            heap.block("bath soap", (x - 0.260, 0.085, up + 0.004), (x - 0.196, 0.128, up + 0.021), 0.007, 0.2)  # fmt: skip

    def tap(self, x, y, z, turn, drips, side):
        """A body, its bridge out over the bowl, and a cross to turn it by."""
        heap = self.heap
        body = [(0.024, 0.0), (0.024, 0.006), (0.016, 0.012), (0.0135, 0.030), (0.0165, 0.046), (0.0165, 0.062), (0.011, 0.070), (0.007, 0.076), (0.007, 0.094)]  # fmt: skip
        heap.turned("bath chrome", (x, y, z), body, 24)
        lean = turn * 0.047
        way = [(x, y, z + 0.052), (x + lean * 0.4, y + 0.030, z + 0.062), (x + lean * 0.8, y + 0.062, z + 0.056), (x + lean, y + 0.076, z + 0.040), (x + lean, y + 0.078, z + 0.028)]  # fmt: skip
        way = bent([(*p, r) for p, r in zip(way, (0.0105, 0.0100, 0.0095, 0.0092, 0.0098))])
        heap.pipe("bath chrome", [p[:3] for p in way], [p[3] for p in way], 16)
        # Where the water comes out: its ring, and the dark inside.
        end = (x + lean, y + 0.078, z + 0.0285)
        heap.turned("bath chrome", end, [(0.0096, 0.0), (0.0106, 0.0010), (0.0106, 0.0048), (0.0076, 0.0050), (0.0074, 0.0010)], 20, "-z")  # fmt: skip
        heap.turned("bath dark", end, [(0.0076, 0.0016), (0.0, 0.0017)], 16, "-z")
        for k in range(4):
            a = k * math.pi / 2 + 0.35 * side
            tip = (x + 0.026 * math.cos(a), y + 0.026 * math.sin(a), z + 0.088)
            heap.pipe("bath chrome", [(x, y, z + 0.088), tip], [0.0048, 0.0060], 8, shut=True)
        cap = "bath red" if side < 0 else "bath blue"
        heap.turned("bath porcelain", (x, y, z + 0.094), [(0.0085, 0.0), (0.0080, 0.002), (0.0, 0.003)], 16)  # fmt: skip
        heap.turned(cap, (x, y, z + 0.094), [(0.0040, 0.0029), (0.0, 0.0034)], 12)
        if drips:
            heap.light("drip", x + lean, y + 0.078, z + 0.026)

    # -- the stalls ---------------------------------------------------------------------

    def stall(self, n):
        """Boards painted green on two brass feet, a door with its bolt, and what is in it."""
        heap, left = self.heap, STALLS + n * STALL
        for x in (left, left + STALL) if n == 2 else (left,):
            self.boards((x - 0.018, x + 0.018), (FRONT, WIDE), 0.16, 2.14, along=1)
            heap.pipe("bath brass", [(x, FRONT + 0.05, 0.0), (x, FRONT + 0.05, 0.17)], 0.013, 12)
        post = 0.11
        for a, b in ((left + 0.018, left + post), (left + STALL - post, left + STALL - 0.018)):
            heap.block("bath stall", (a, FRONT, 0.16), (b, FRONT + 0.034, 2.14), 0.002)
        heap.block("bath stall", (left - 0.02, FRONT - 0.006, 2.14), (left + STALL + 0.02, FRONT + 0.042, 2.20), 0.003)  # fmt: skip
        self.leaf(n, left + post + 0.004, left + STALL - post - 0.004)
        self.closet(left + STALL / 2)

    def boards(self, x, y, low, high, along):
        """Tongue and groove, each board with the line that parts it from the next."""
        each = 0.092
        many = round((y[1] - y[0]) / each)
        for k in range(many):
            a = y[0] + (y[1] - y[0]) * k / many
            b = y[0] + (y[1] - y[0]) * (k + 1) / many
            self.heap.block("bath stall", (x[0], a, low), (x[1], b, high), 0.0032)

    def leaf(self, n, a, b):
        """Its door, on the hinge at its left, as far open as somebody left it."""
        turn, y = math.radians(AJAR[n]), FRONT + 0.004
        many, heap = 8, self.heap
        for k in range(many):
            p, q = a + (b - a) * k / many, a + (b - a) * (k + 1) / many
            heap.block("bath stall", (p, y, 0.20), (q, y + 0.022, 2.06), 0.0032, turn, (a, y))
        for z in (0.36, 1.10, 1.86):
            heap.block("bath stall", (a + 0.01, y + 0.022, z), (b - 0.01, y + 0.040, z + 0.10), 0.003, turn, (a, y))  # fmt: skip
        # The bolt says whether there is somebody: white, or red. Nobody is ever red here.
        cos, sin = math.cos(turn), math.sin(turn)

        def there(u, w, z):
            return (a + (u - a) * cos - (w - y) * sin, y + (u - a) * sin + (w - y) * cos, z)

        x, w, z = there(b - 0.045, y - 0.001, 1.07)
        heap.turned("bath brass", (x, w, z), [(0.027, 0.0), (0.027, 0.0035), (0.022, 0.0050), (0.0, 0.0050)], 28, "-y")  # fmt: skip
        heap.turned("bath porcelain", (x, w - 0.0052, z), [(0.0125, 0.0), (0.0, 0.0006)], 20, "-y")
        for z in (0.44, 1.78):
            for one in range(3):
                x, w, _z = there(a - 0.002, y - 0.004, z)
                heap.pipe("bath brass", [(x, w, z + one * 0.026), (x, w, z + one * 0.026 + 0.024)], 0.0055, 10, shut=True)  # fmt: skip

    def closet(self, x):
        """The bowl with its wooden seat, the cistern up by the ceiling and its chain."""
        heap, back = self.heap, WIDE - 0.010
        middle = back - 0.42

        def egg(a, wide, long):
            c, s = math.cos(a), math.sin(a)
            return wide * c, long * s * (1.0 if s > 0 else 1.18)

        rings = (
            (0.130, 0.170, 0.0), (0.122, 0.162, 0.030), (0.100, 0.135, 0.090), (0.105, 0.140, 0.190), (0.150, 0.185, 0.300), (0.178, 0.215, 0.372), (0.182, 0.220, 0.392), (0.176, 0.214, 0.400), (0.140, 0.172, 0.398), (0.130, 0.160, 0.360), (0.105, 0.125, 0.265), (0.060, 0.075, 0.210), (0.004, 0.006, 0.200),
        )  # fmt: skip
        grid = []
        for wide, long, z in rings:
            row = []
            for a in np.linspace(0, 2 * math.pi, 41):
                px, py = egg(a, wide, long)
                row.append((x + px, middle + py, z))
            grid.append(row)
        heap.sheet("bath porcelain", grid)
        heap.turned("bath water", (x, middle, 0.262), [(0.100, 0.0), (0.0, 0.0002)], 32)
        # The seat: a ring of wood worn by so many years, and its lid leaning on the pipe.
        seat = []
        for wide, long, z in ((0.120, 0.150, 0.404), (0.120, 0.150, 0.420), (0.132, 0.163, 0.427), (0.180, 0.218, 0.427), (0.190, 0.229, 0.419), (0.190, 0.229, 0.404)):  # fmt: skip
            seat.append([(x + egg(a, wide, long)[0], middle + egg(a, wide, long)[1], z) for a in np.linspace(0, 2 * math.pi, 41)])  # fmt: skip
        heap.sheet("bath wood", seat, turned=True)
        lid = []
        for wide, long, w in ((0.186, 0.216, 0.0), (0.190, 0.220, 0.006), (0.184, 0.214, 0.014), (0.0, 0.0, 0.015)):  # fmt: skip
            row = []
            for a in np.linspace(0, 2 * math.pi, 41):
                px, py = egg(a, wide, long)
                row.append((x + px, back - 0.175 - w + (0.24 - py) * 0.16, 0.44 + 0.24 - py))
            lid.append(row)
        heap.sheet("bath wood", lid)
        # The cistern on its two brackets, the pipe down from it, and the chain with its handle.
        top = 2.18
        heap.block("bath cistern", (x - 0.23, back - 0.200, top), (x + 0.23, back - 0.004, top + 0.27), 0.012)  # fmt: skip
        heap.block("bath cistern", (x - 0.245, back - 0.215, top + 0.262), (x + 0.245, back - 0.002, top + 0.285), 0.006)  # fmt: skip
        for side in (-1, 1):
            ends = [(x + side * 0.17, back, top - 0.16), (x + side * 0.17, back - 0.05, top - 0.09), (x + side * 0.17, back - 0.17, top - 0.012), (x + side * 0.17, back, top - 0.006)]  # fmt: skip
            heap.pipe("bath cistern", ends, 0.0085, 8)
        heap.pipe("bath brass", [(x, back - 0.09, top), (x, back - 0.07, top - 0.10), (x, back - 0.055, 1.90), (x, back - 0.055, 0.40), (x, back - 0.10, 0.34)], 0.0165, 12)  # fmt: skip
        for z in (0.95, 1.65):
            heap.turned("bath brass", (x, back - 0.055, z), [(0.0165, -0.010), (0.022, -0.008), (0.022, 0.008), (0.0165, 0.010)], 16)  # fmt: skip
        lever = [(x + 0.10, back - 0.10, top + 0.300), (x + 0.32, back - 0.10, top + 0.315), (x + 0.345, back - 0.10, top + 0.300)]  # fmt: skip
        heap.pipe("bath cistern", lever, 0.0060, 8)
        z, k = top + 0.300, 0
        while z > 1.36:
            # Links, each across the one before.
            wide, long = 0.0046, 0.0100
            ring = []
            for a in np.linspace(0, 2 * math.pi, 11):
                c, s = wide * math.cos(a), long * math.sin(a)
                ring.append((x + 0.345 + (c if k % 2 else 0.0), back - 0.10 + (0.0 if k % 2 else c), z + s))  # fmt: skip
            heap.pipe("bath brass", ring, 0.0012, 4)
            z, k = z - 0.0165, k + 1
        handle = [(0.0, 0.0), (0.009, 0.003), (0.012, 0.022), (0.010, 0.060), (0.014, 0.092), (0.010, 0.108), (0.0, 0.112)]  # fmt: skip
        heap.turned("bath wood", (x + 0.345, back - 0.10, z - 0.098), handle, 16)
        # And its paper, that hangs a little.
        px, py = x - 0.40, middle - 0.02
        heap.turned("bath paper", (px + 0.004, py, 0.78), [(0.020, 0.0), (0.056, 0.0), (0.056, 0.100), (0.020, 0.100)], 28, "x")  # fmt: skip
        heap.pipe("bath brass", [(px - 0.072, py, 0.78), (px + 0.112, py, 0.78)], 0.0055, 8)
        fall = [[(px + 0.004 + w, py - 0.056 - 0.003 * math.sin(t * 5), 0.78 - t * 0.16) for w in (0.0, 0.100)] for t in np.linspace(0, 1, 8)]  # fmt: skip
        heap.cloth("bath paper", fall)

    # -- the rest ------------------------------------------------------------------------

    def ends(self):
        """The frame of the way in, and a little window up at the end, of ribbed glass."""
        a, b, top = DOOR
        heap = self.heap
        for y in ((a - 0.09, a), (b, b + 0.09)):
            heap.block("bath stall", (-0.02, y[0], 0.0), (0.030, y[1], top + 0.09), 0.006)
        heap.block("bath stall", (-0.02, a, top), (0.030, b, top + 0.09), 0.006)
        heap.lining("bath stall", WALL, (a, b), top)
        heap.block("bath marble", (-0.24, a, -0.02), (0.02, b, 0.004), 0.004)
        low, high, y0, y1, x = 2.02, 2.66, 1.05, 2.05, LONG
        for y in ((y0 - 0.05, y0), ((y0 + y1) / 2 - 0.018, (y0 + y1) / 2 + 0.018), (y1, y1 + 0.05)):
            heap.block("bath stall", (x - 0.045, y[0], low - 0.05), (x + 0.02, y[1], high + 0.05), 0.004)  # fmt: skip
        for z in ((low - 0.05, low), (high, high + 0.05)):
            heap.block("bath stall", (x - 0.045, y0, z[0]), (x + 0.02, y1, z[1]), 0.004)
        many = 80
        grid = [[(x - 0.012 - 0.0022 * abs(math.sin(k * math.pi / 2)), y0 + (y1 - y0) * k / many, z) for k in range(many + 1)] for z in (low, high)]  # fmt: skip
        heap.sheet("bath ribbed glass", grid, turned=True)

    def above(self):
        """The lamp: two tubes in a tin tray, on two chains. One is failing."""
        x, y, z = 2.60, 1.62, 2.58
        heap = self.heap
        heap.block("bath tray", (x - 0.64, y - 0.085, z), (x + 0.64, y + 0.085, z + 0.045), 0.006)
        for side, mat in ((-1, "bath tube"), (1, "bath failing tube")):
            tube = [(0.013, 0.0), (0.013, 1.20)]
            heap.turned(mat, (x - 0.60, y + side * 0.045, z - 0.026), tube, 16, "x")
            for end in (-0.612, 0.598):
                heap.turned("bath chrome", (x + end, y + side * 0.045, z - 0.026), [(0.0, 0.0), (0.0135, 0.0), (0.0135, 0.014), (0.0, 0.014)], 16, "x")  # fmt: skip
                heap.block("bath tray", (x + end - 0.004, y + side * 0.045 - 0.013, z - 0.042), (x + end + 0.018, y + side * 0.045 + 0.013, z + 0.002), 0.002)  # fmt: skip
            heap.light("tube" if side < 0 else "failing tube", x, y + side * 0.045, z - 0.045)
        for off in (-0.45, 0.45):
            heap.pipe("bath brass", [(x + off, y, z + 0.045), (x + off, y, HIGH)], 0.0022, 6)
            heap.turned("bath tray", (x + off, y, HIGH - 0.022), [(0.018, 0.0), (0.040, 0.012), (0.044, 0.022)], 20)  # fmt: skip
        # The pipes that come in along the ceiling.
        for k, r in enumerate((0.022, 0.016)):
            heap.pipe("bath pipe", [(0.0, 0.10 + k * 0.07, 2.86), (LONG, 0.10 + k * 0.07, 2.86)], r, 12)  # fmt: skip

    def things(self):
        """A towel on its roller, a bin, and the mop as it was left."""
        heap, x = self.heap, LONG - 0.012
        y0, y1 = 0.42, 0.80
        heap.block("bath stall", (x - 0.030, y0 - 0.05, 1.70), (x, y1 + 0.05, 1.80), 0.004)
        heap.pipe("bath wood", [(x - 0.055, y0 - 0.03, 1.735), (x - 0.055, y1 + 0.03, 1.735)], 0.017, 14)  # fmt: skip
        many, grid = 40, []
        for t in np.linspace(0, 1, 61):
            # Down in front, round its foot and up behind, over the roller.
            a = t * 2 * math.pi
            row = []
            for k in range(many + 1):
                u = k / many
                fold = 0.006 * math.sin(u * 19 + 3 * math.cos(a)) * (0.5 - 0.5 * math.cos(a))
                px = x - 0.055 - 0.021 * math.sin(a) * (1 + 0.4 * (0.5 - 0.5 * math.cos(a))) + fold
                row.append((px, y0 + (y1 - y0) * u, 1.752 - 0.70 * (0.5 - 0.5 * math.cos(a)) ** 0.8))  # fmt: skip
            grid.append(row)
        heap.cloth("bath towel", grid, thick=0.0012)
        # The bin, of enamel with its lid by a pedal.
        bx, by = 4.86, 0.26
        heap.turned("bath enamel", (bx, by, 0.0), [(0.125, 0.0), (0.132, 0.010), (0.132, 0.315), (0.138, 0.320), (0.138, 0.330), (0.100, 0.352), (0.0, 0.362)], 36)  # fmt: skip
        heap.pipe("bath chrome", [(bx, by + 0.12, 0.022), (bx, by + 0.175, 0.018)], 0.010, 8, shut=True)  # fmt: skip
        # A mop in its bucket, by the way in.
        mx, my = 0.36, 0.42
        heap.turned("bath zinc", (mx, my, 0.0), [(0.115, 0.0), (0.118, 0.006), (0.152, 0.262), (0.160, 0.268), (0.156, 0.274), (0.146, 0.262), (0.110, 0.010), (0.0, 0.010)], 32)  # fmt: skip
        heap.pipe("bath wood", [(mx + 0.02, my + 0.01, 0.14), (mx - 0.27, my - 0.385, 1.46)], 0.0115, 12, shut=True)  # fmt: skip
        for k in range(70):
            a, out = 2.399 * k, 0.045 + 0.055 * (k % 9) / 9
            way = [(mx + 0.02, my + 0.01, 0.20), (mx + 0.02 + 0.6 * out * math.cos(a), my + 0.01 + 0.6 * out * math.sin(a), 0.175), (mx + 0.02 + out * math.cos(a), my + 0.01 + out * math.sin(a), 0.06 + 0.03 * math.sin(k))]  # fmt: skip
            heap.pipe("bath mop", way, 0.0042, 5)


def solid():
    """What one bumps into: left, bottom, right and top of each thing."""
    a, b, _top = DOOR
    found = [(0.0, -0.2, LONG, 0.0), (0.0, WIDE, LONG, WIDE + 0.2), (LONG, 0.0, LONG + 0.2, WIDE)]
    found += [(-0.24, -0.2, 0.0, a), (-0.24, b, 0.0, WIDE + 0.2)]
    found += [(x - 0.30, 0.0, x + 0.30, 0.45) for x in BASINS]
    # The stalls whole, but for the one that is open: there one gets in as far as the bowl.
    for n, open_ in enumerate(AJAR):
        left = STALLS + n * STALL
        if open_ < 20:
            found.append((left, FRONT, left + STALL, WIDE))
        else:
            found += [(left - 0.02, FRONT, left + 0.10, WIDE), (left + STALL - 0.10, FRONT, left + STALL + 0.02, WIDE), (left + 0.20, WIDE - 0.70, left + STALL - 0.20, WIDE)]  # fmt: skip
    return [*found, (STALLS + 3 * STALL, FRONT, LONG, FRONT + 0.05), (4.72, 0.12, 5.00, 0.44), (0.20, 0.0, 0.52, 0.58)]  # fmt: skip


def check():
    """All of it is inside of its walls, and how much there is."""
    baths = Baths()
    heap = baths.heap
    for (mat, _stretch), (verts, _faces) in heap.parts.items():
        points = np.concatenate(verts)
        assert np.isfinite(points).all(), mat
        assert points[:, 0].min() > -0.26 and points[:, 0].max() < LONG + 0.03, mat
        assert points[:, 1].min() > -0.02 and points[:, 1].max() < WIDE + 0.02, mat
        assert points[:, 2].min() > -0.03 and points[:, 2].max() < HIGH + 0.01, mat
    assert not back_to_back(heap), back_to_back(heap)
    assert heap.lines(WALL, DOOR[:2], DOOR[2]), "one sees that the wall is hollow"
    # No tile is in the way of whoever comes in.
    tiles = [np.concatenate(v) for (mat, _s), (v, _f) in heap.parts.items() if mat.endswith(" tile") and "floor" not in mat and "dark" not in mat]  # fmt: skip
    points = np.concatenate(tiles)
    by_it = (points[:, 0] < 0.05) & (points[:, 2] < DOOR[2])
    assert not (by_it & (points[:, 1] > DOOR[0]) & (points[:, 1] < DOOR[1])).any()
    # Nothing goes across the long mirror: only its clips and what has got behind its silver.
    a, b, low, high = MIRROR
    for (mat, _stretch), (verts, faces) in heap.parts.items():
        points = np.concatenate(verts)
        near = np.flatnonzero((points[:, 1] > 0.0126) & (points[:, 1] < 0.04))
        near = set(near.tolist())
        for face in faces:
            if near.isdisjoint(face):
                continue
            (x0, _, z0), (x1, _, z1) = (
                points[list(face)].min(axis=0),
                points[list(face)].max(axis=0),
            )
            over = x1 > a + 0.02 and x0 < b - 0.02 and z1 > low + 0.02 and z0 < high - 0.02
            assert not over, f"{mat} goes across the mirror"
    # Each mirror sees the other: they are as high, and one is across from the other.
    assert MIRROR[2:] == OTHER_MIRROR[2:] and OTHER_MIRROR[0] < MIRROR[1]
    assert STALLS + 3 * STALL < OTHER_MIRROR[0]
    gets_to = walked(solid(), (0.30, 2.0))
    for name, x, y in (("basins", 2.55, 0.90), ("open stall", 2.42, 3.15), ("mirrors", 4.70, 2.40)):
        assert gets_to(x, y), f"nobody gets to the {name}"
    print(f"{len(heap.parts)} shapes and {heap.triangles()} triangles")


if __name__ == "__main__":
    check()
