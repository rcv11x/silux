"""The street the museum gives on, to the west: what is seen of a wet night through its
windows. Old houses across a narrow road of setts, their balconies and shutters, four
lamps, a parked car and two bare trees.

    python3 tools/museum/street.py      checks it

Only numbers: `street_room.py` makes it in Blender.
It is a metre lower than the floors of the museum, so one looks down on it. The moon
comes over the roofs: none is so high that it takes a ray of it from a window (`check`).
"""

import math

import numpy as np
from heap import Heap

# Heights and distances in metres of the plan: the ground, and where the near pavement ends,
# the far one begins and the houses stand.
GROUND, KERB = -0.95, 0.13
NEAR, FAR, FRONT = -3.0, -9.3, -11.9
FROM, TO = -9.0, 47.0
# Where each house begins, its floors, how it is painted and what it has in the street.
HOUSES = (
    (-9.0, 3, "ochre", "door"),
    (-1.2, 2, "white", "shop"),
    (6.1, 3, "rose", "door"),
    (14.6, 3, "grey", "arch"),
    (22.9, 2, "ochre", "door"),
    (30.2, 3, "white", "shop"),
    (38.4, 3, "rose", "door"),
    (47.0, 0, "", ""),
)
# How high each floor is, the first and the others; and the most a roof may have.
FLOORS, SHOP = (3.35, 3.00), 2.55
# The lamps: where they stand along the street, on which side, and which one buzzes.
LAMPS = ((3.2, FAR - 0.45), (13.6, NEAR + 0.40), (24.2, FAR - 0.45), (36.0, FAR - 0.45))
LAMP_HIGH, BUZZES = 3.75, 2
TREES = ((17.2, NEAR + 0.75, 7.6), (32.0, NEAR + 0.75, 8.4))
# As near the museum's wall as a branch gets.
PRUNED = -0.55
CAR = (12.4, FAR + 1.02)
# Which windows have somebody behind, by house, floor and place: lit all the time, one that
# goes out, one that comes on, and one with a television.
LIT = {(0, 1, 1): "lit", (2, 1, 0): "goes out", (3, 2, 1): "comes on", (4, 1, 1): "television"}
LIT |= {(5, 2, 2): "lit", (6, 1, 0): "lit"}
# How steep the moon falls, and across: see `grey_museum._moon`.
MOON = (math.radians(38), math.radians(20))


class Street(Heap):
    """By stretches of the street. What is turned on a lathe stands in it: its profile says
    how high, and not from where."""

    def __init__(self):
        super().__init__(long=8.0, along=1, start=FROM, near=0.0008)

    def turned(self, mat, x, y, profile, steps=20):
        super().turned(mat, (x, y, 0.0), profile, steps)


# -- the ground ---------------------------------------------------------------


def camber(x):
    """How high the road is: more in its middle, for the water to go to its sides."""
    share = (x - FAR) / (NEAR - FAR)
    return GROUND + 0.075 * (1 - (2 * share - 1) ** 2)


def sunk(x, y):
    """Where so many years of wheels have pressed it down, that is where water stays."""
    found = 0.0
    for px, py, wide, long, deep in PUDDLES:
        found += deep * math.exp(-(((x - px) / wide) ** 2) - ((y - py) / long) ** 2)
    return found


PUDDLES = (
    (-4.6, 9.6, 0.75, 1.5, 0.040),
    (-7.9, 5.2, 0.55, 1.3, 0.034),
    (-6.2, 16.4, 0.85, 1.2, 0.040),
    (-4.2, 22.4, 0.60, 1.7, 0.038),
    (-7.2, 27.2, 0.90, 1.4, 0.042),
    (-5.0, 31.8, 0.70, 1.1, 0.036),
    (-6.8, 36.6, 0.65, 1.6, 0.036),
)


def ground(heap, rng):
    """Setts in fans no more than rows, each a little lower or higher than the next; the two
    kerbs, the flags of the pavements, and what the rain has left."""
    each, wide = 0.118, 0.158
    rows = int((TO - FROM) / each)
    for row in range(rows):
        y = FROM + (row + 0.5) * each
        x = FAR + 0.02 + (row % 2) * wide / 2
        while x < NEAR - 0.02:
            long = wide * rng.uniform(0.86, 1.12)
            mid = x + long / 2
            top = camber(mid) - sunk(mid, y) + rng.normal(0, 0.0032)
            heap.stone(
                "street sett" if rng.random() > 0.16 else "street pale sett",
                mid,
                y + rng.normal(0, 0.003),
                long - 0.011,
                each - 0.010,
                top,
                0.030,
                0.013,
                (rng.normal(0, 0.030), rng.normal(0, 0.030)),
                rng.normal(0, 0.02),
            )
            x += long
    # What is between them, which is only seen where they are apart.
    n = 24
    xs = np.linspace(FAR, NEAR, n)
    for y in np.arange(FROM, TO, 1.0):
        verts = [(x, py, camber(x) - sunk(x, py) - 0.014) for py in (y, y + 1.0) for x in xs]
        heap.add("street joint", verts, [(k, k + 1, k + 1 + n, k + n) for k in range(n - 1)])
    for px, py, wide, long, deep in PUDDLES:
        # Flat, as high as its lowest side: the setts come out of it by themselves.
        level = camber(px) - deep * 0.42
        around = [
            (px + 1.7 * wide * math.cos(a), py + 1.7 * long * math.sin(a), level)
            for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)
        ]
        heap.add("street puddle", around, [tuple(range(40))])
    for side, x in ((1, NEAR + 0.07), (-1, FAR - 0.07)):
        y = FROM
        while y < TO:
            long = rng.uniform(0.82, 1.04)
            top = GROUND + KERB + rng.normal(0, 0.003)
            heap.stone("street kerb", x, y + long / 2, 0.15, long - 0.008, top, 0.22, 0.014)
            y += long
        low, high = (NEAR + 0.15, -0.12) if side > 0 else (FRONT, FAR - 0.15)
        across = int(round((high - low) / 0.40))
        flag = (high - low) / across
        for row in range(int((TO - FROM) / 0.40)):
            for column in range(across):
                heap.stone(
                    "street flag" if rng.random() > 0.10 else "street new flag",
                    low + (column + 0.5) * flag,
                    FROM + (row + 0.5) * 0.40,
                    flag - 0.007,
                    0.393,
                    GROUND + KERB + 0.002 + rng.normal(0, 0.0016),
                    0.03,
                    0.005,
                    (rng.normal(0, 0.004), rng.normal(0, 0.004)),
                )
    # A drain at the foot of the near kerb, and a cover in the road.
    for y in (8.1, 25.6):
        x = NEAR - 0.19
        heap.box(
            "street iron", (x - 0.17, y - 0.26, GROUND - 0.03), (x + 0.17, y + 0.26, GROUND - 0.012)
        )
        for k in range(9):
            on = y - 0.22 + k * 0.055
            heap.box(
                "street iron",
                (x - 0.15, on - 0.012, GROUND - 0.012),
                (x + 0.15, on + 0.012, GROUND + 0.006),
            )
    heap.turned(
        "street iron",
        -6.3,
        20.1,
        [(0.36, GROUND), (0.36, GROUND + 0.079), (0.33, GROUND + 0.082), (0.0, GROUND + 0.082)],
        40,
    )
    for a in np.arange(0, 2 * math.pi, math.pi / 9):
        for r in (0.12, 0.21, 0.30):
            x, y = -6.3 + r * math.cos(a), 20.1 + r * math.sin(a)
            z = GROUND + 0.082
            heap.box("street iron", (x - 0.016, y - 0.016, z), (x + 0.016, y + 0.016, z + 0.004), a)


# -- the houses ---------------------------------------------------------------


class House:
    """One of them: what it is made of is told in its own front, `u` along the street from
    its corner, `v` up from the pavement and `w` out of the wall."""

    def __init__(self, heap, rng, number):
        self.heap, self.rng, self.number = heap, rng, number
        self.left, self.floors, self.paint, self.below = HOUSES[number]
        self.wide = HOUSES[number + 1][0] - self.left
        self.foot = GROUND + KERB
        self.wall = f"street {self.paint}"
        self.tall = FLOORS[0] + FLOORS[1] * (self.floors - 1) + 0.35
        self.shutters = "street green" if number % 2 else "street brown"
        self.openings = []

    def box(self, mat, u, v, w, **more):
        low = (FRONT + w[0], self.left + u[0], self.foot + v[0])
        high = (FRONT + w[1], self.left + u[1], self.foot + v[1])
        self.heap.box(mat, low, high, **more)

    def at(self, u, v, w):
        return (FRONT + w, self.left + u, self.foot + v)

    def build(self):
        many = 3 if self.wide > 7.9 else 2
        gap = self.wide / many
        for floor in range(1, self.floors):
            low = FLOORS[0] + FLOORS[1] * (floor - 1)
            for k in range(many):
                mid = gap * (k + 0.5)
                balcony = floor == 1 or (k == 1 and many == 3)
                self.window(mid, low, balcony, LIT.get((self.number, floor, k)), floor)
        self.street_floor()
        self.front()
        self.roof()

    def front(self):
        """The wall with its holes, how deep they are, the stone at its foot and between
        its floors."""
        us = sorted({0.0, self.wide, *(o[k] for o in self.openings for k in (0, 1))})
        vs = sorted({0.0, 0.85, self.tall, *(o[k] for o in self.openings for k in (2, 3))})
        for a, b in zip(us, us[1:]):
            for c, d in zip(vs, vs[1:]):
                mid = ((a + b) / 2, (c + d) / 2)
                if any(o[0] < mid[0] < o[1] and o[2] < mid[1] < o[3] for o in self.openings):
                    continue
                mat = "street stone" if d <= 0.86 else self.wall
                out = 0.035 if d <= 0.86 else 0.0
                # Bits of a metre at most, for the light of the lamps to have where to fall.
                for p, q in stretches(a, b):
                    for r, s in stretches(c, d):
                        four = [
                            self.at(p, r, out),
                            self.at(q, r, out),
                            self.at(q, s, out),
                            self.at(p, s, out),
                        ]
                        self.heap.add(mat, four, [(0, 1, 2, 3)])
        for a, b, c, d in self.openings:
            deep = -0.30
            around = [(a, c), (b, c), (b, d), (a, d)]
            verts = [self.at(u, v, w) for w in (0.0, deep) for u, v in around]
            self.heap.add(
                self.wall, verts, [(k, k + 4, (k + 1) % 4 + 4, (k + 1) % 4) for k in range(4)]
            )
        # The moulding over the stone, from one door to the next and never across one.
        doors = sorted((a - 0.17, b + 0.17) for a, b, c, d in self.openings if c < 0.85 < d)
        begins = 0.0
        for a, b in [*doors, (self.wide, self.wide)]:
            if a > begins:
                self.box("street stone", (begins, a), (0.85, 0.93), (0.0, 0.060))
            begins = b
        for floor in range(1, self.floors):
            v = FLOORS[0] + FLOORS[1] * (floor - 1) - 0.16
            self.box("street stone", (0, self.wide), (v, v + 0.05), (0.0, 0.075))
            self.box("street stone", (0, self.wide), (v + 0.05, v + 0.12), (0.0, 0.045))
        # The corner stones, long and short, where one house ends and the next begins.
        for k in range(int(self.tall / 0.42) - 1):
            v, long = 0.95 + k * 0.42, 0.42 if k % 2 else 0.28
            self.box("street stone", (0.0, long), (v, v + 0.40), (0.0, 0.028))
        # Down the other end, the pipe that takes the rain, with its clips.
        u = self.wide - 0.16
        ends = [
            self.at(u, self.tall - 0.10, 0.30),
            self.at(u, self.tall - 0.42, 0.075),
            self.at(u, 0.45, 0.075),
            self.at(u, 0.16, 0.16),
        ]
        self.heap.pipe("street zinc", ends, 0.046, 10)
        for v in np.arange(1.2, self.tall - 0.6, 1.9):
            self.box("street iron", (u - 0.062, u + 0.062), (v, v + 0.035), (0.0, 0.128))

    # -- windows ---------------------------------------------------------------

    def window(self, mid, floor, balcony, inside, storey):
        half = 0.53 if balcony else 0.50
        low, high = (floor + 0.06, floor + 2.42) if balcony else (floor + 0.92, floor + 2.42)
        a, b = mid - half, mid + half
        self.openings.append((a, b, low, high))
        # Its frame of stone, a little out of the wall, with a key in the middle.
        for u in ((a - 0.13, a), (b, b + 0.13)):
            self.box("street stone", u, (low, high), (0.0, 0.030))
        self.box("street stone", (a - 0.13, b + 0.13), (high, high + 0.16), (0.0, 0.034))
        self.box("street stone", (mid - 0.08, mid + 0.08), (high - 0.01, high + 0.20), (0.0, 0.055))
        if not balcony:
            self.box("street stone", (a - 0.17, b + 0.17), (low - 0.07, low), (-0.02, 0.095))
        self.sash(a, b, low, high, inside)
        # How far down each shutter is: whoever is up hasn't let theirs down.
        down = 0.18 if inside else float(self.rng.choice((0.22, 0.45, 0.70, 1.0, 1.0)))
        self.shutter(a, b, low, high, down)
        if balcony:
            self.balcony(a - 0.34, b + 0.34, floor, storey)

    def sash(self, a, b, low, high, inside):
        """Two leaves of painted wood with their panes, and what is behind them."""
        wood, w = "street white wood", (-0.225, -0.180)
        mid = (a + b) / 2
        for u in ((a, a + 0.05), (mid - 0.045, mid + 0.045), (b - 0.05, b)):
            self.box(wood, u, (low, high), w)
        rows = [
            low,
            *np.linspace(low + (0.55 if high - low > 2 else 0.0), high, 4)[
                1 if high - low <= 2 else 0 :
            ],
        ]
        for v in rows:
            v = min(max(v, low + 0.03), high - 0.03)
            self.box(wood, (a, b), (v - 0.020, v + 0.020), (-0.220, -0.186))
        if inside:
            # A clean pane with light behind isn't seen from across the street.
            self.home(a, b, low, high, inside)
            return
        four = [self.at(u, v, -0.205) for u, v in ((a, low), (b, low), (b, high), (a, high))]
        self.heap.add("street pane", four, [(0, 1, 2, 3)])

    def home(self, a, b, low, high, inside):
        """A room as deep as it needs: its walls, its lamp, and a curtain to each side."""
        glow = f"street {inside}"
        u, v, w = (
            (a - 0.7, b + 0.7),
            (low - (0.9 if high - low < 2 else 0.0), high + 0.25),
            (-2.9, -0.31),
        )
        verts = [
            self.at(x, y, z)
            for z in w
            for x, y in ((u[0], v[0]), (u[1], v[0]), (u[1], v[1]), (u[0], v[1]))
        ]
        self.heap.add(f"{glow} wall", verts, [(0, 1, 2, 3), (0, 3, 7, 4), (1, 5, 6, 2)])
        self.heap.add(f"{glow} ceiling", verts, [(3, 2, 6, 7)])
        self.heap.add("street brown", verts, [(0, 4, 5, 1)])
        mid = (a + b) / 2
        self.heap.light(inside, *self.at(mid + 0.18, high - 0.42, -1.5))
        if inside == "television":
            self.box(
                f"{glow} set", (mid + 0.05, mid + 0.62), (v[0] + 0.62, v[0] + 1.04), (-2.10, -2.02)
            )
            self.box("street brown", (mid - 0.02, mid + 0.70), (v[0], v[0] + 0.60), (-2.40, -1.96))
        else:
            x, y, _z = self.at(mid + 0.18, 0, -1.5)
            z = self.foot + high - 0.36
            self.heap.pipe("street iron", [(x, y, z + 0.60), (x, y, z + 0.16)], 0.006, 5)
            shade = [(0.20, z), (0.12, z + 0.16), (0.02, z + 0.18)]
            self.heap.turned(f"{glow} lamp", x, y, shade, 20)
            # A sideboard against the wall and a picture over it, a little crooked.
            self.box("street brown", (a - 0.3, mid + 0.1), (v[0], v[0] + 0.86), (-2.88, -2.45))
            self.box("street brown", (a, a + 0.52), (v[0] + 1.35, v[0] + 1.75), (-2.88, -2.85))
        # The curtains: folds as deep as a hand is wide, gathered at the sides.
        for side, edge in ((1, a - 0.02), (-1, b + 0.02)):
            folds = np.linspace(0, 0.30, 25)
            verts = []
            for t in folds:
                deep = -0.40 + 0.035 * math.sin(t * 95) + 0.010 * math.sin(t * 37)
                verts += [
                    self.at(edge + side * t * 0.94, low - 0.02, deep),
                    self.at(edge + side * t, high + 0.05, deep),
                ]
            faces = [(2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1) for k in range(len(folds) - 1)]
            self.heap.add(f"{glow} curtain", verts, faces if side > 0 else [f[::-1] for f in faces])

    def shutter(self, a, b, low, high, down):
        """Wooden slats on cords, rolled up over the window; some come down crooked."""
        each, w = 0.046, -0.115
        self.heap.pipe(
            self.shutters,
            [self.at(a + 0.02, high - 0.07, w), self.at(b - 0.02, high - 0.07, w)],
            0.062,
            12,
        )
        many = int((high - low - 0.10) * down / each)
        slope = 0.0 if down > 0.95 else float(self.rng.normal(0, 0.010))
        verts, faces = [], []
        for k in range(many):
            top = high - 0.10 - k * each
            base = len(verts)
            for out, v in ((0.004, top), (0.016, top - each * 0.55), (0.004, top - each + 0.005)):
                for u, sway in ((a + 0.025, -1), (b - 0.025, 1)):
                    verts.append(self.at(u, v + sway * slope * k / max(many, 1), w + out))
            faces += [
                (base, base + 2, base + 3, base + 1),
                (base + 2, base + 4, base + 5, base + 3),
            ]
        if many:
            self.heap.add(self.shutters, verts, faces)
            end = high - 0.10 - many * each
            self.box(
                self.shutters, (a + 0.02, b - 0.02), (end - 0.035, end), (w - 0.012, w + 0.024)
            )

    def balcony(self, a, b, floor, storey):
        """A slab with its moulding on two brackets, and a railing of iron."""
        out, v = 0.62 if storey == 1 else 0.48, floor + 0.05
        for low, high, more in (
            (v - 0.055, v, 0.0),
            (v - 0.100, v - 0.055, -0.035),
            (v - 0.130, v - 0.100, -0.070),
        ):
            self.box("street stone", (a - more, b + more), (low, high), (0.0, out + more))
        for u in (a + 0.10, b - 0.20):
            for k in range(4):
                deep = (out - 0.10) * (1 - k / 4)
                self.box(
                    "street stone",
                    (u, u + 0.10),
                    (v - 0.13 - (k + 1) * 0.055, v - 0.13 - k * 0.055),
                    (0.0, deep),
                )
        rail, iron, w = v + 0.98, "street iron", out - 0.055
        corners = [(a + 0.05, 0.0), (a + 0.05, w), (b - 0.05, w), (b - 0.05, 0.0)]
        for high, r in ((rail, 0.019), (rail - 0.13, 0.007), (v + 0.09, 0.009)):
            for (p, q), (s, t) in zip(corners, corners[1:]):
                self.heap.pipe(iron, [self.at(p, high, q), self.at(s, high, t)], r, 8)
        for (p, q), (s, t) in zip(corners, corners[1:]):
            many = max(round(math.hypot(s - p, t - q) / 0.105), 2)
            for k in range(many + 1):
                u, deep = p + (s - p) * k / many, q + (t - q) * k / many
                self.heap.pipe(iron, [self.at(u, v, deep), self.at(u, rail, deep)], 0.0065, 6)
                x, y, z = self.at(u, v + 0.52, deep)
                knob = [
                    (0.006, z - 0.030),
                    (0.015, z - 0.012),
                    (0.015, z + 0.012),
                    (0.006, z + 0.030),
                ]
                self.heap.turned(iron, x, y, knob, 8)
        if self.rng.random() < 0.6:
            for k in range(int(self.rng.integers(1, 4))):
                self.pot(a + 0.25 + k * 0.30, v, w - 0.14)

    def pot(self, u, v, w):
        """A geranium, or what December has left of it."""
        x, y, z = self.at(u, v, w)
        self.heap.turned(
            "street clay",
            x,
            y,
            [
                (0.062, z),
                (0.085, z + 0.130),
                (0.097, z + 0.130),
                (0.097, z + 0.160),
                (0.080, z + 0.160),
                (0.0, z + 0.145),
            ],
            16,
        )
        for _ in range(46):
            a, r, up = (
                self.rng.uniform(0, 2 * math.pi),
                0.16 * math.sqrt(self.rng.random()),
                self.rng.uniform(0.17, 0.42),
            )
            px, py, pz = x + r * math.cos(a), y + r * math.sin(a), z + up
            s, lean = self.rng.uniform(0.020, 0.038), self.rng.normal(0, 0.5, 2)
            verts = [
                (
                    px + s * math.cos(t),
                    py + s * math.sin(t),
                    pz + s * (lean[0] * math.cos(t) + lean[1] * math.sin(t)),
                )
                for t in np.linspace(0, 2 * math.pi, 6, endpoint=False)
            ]
            self.heap.add("street leaf", verts, [tuple(range(6))])

    # -- at the level of the street ---------------------------------------------

    def street_floor(self):
        third = self.wide / 3
        if self.below == "shop":
            self.shop(0.65, self.wide - 2.05)
            self.door(self.wide - 1.05, 0.50, 2.35)
        elif self.below == "arch":
            self.gate(self.wide / 2, 1.30, 2.75)
            for u in (third * 0.42, self.wide - third * 0.42):
                self.barred(u)
        else:
            self.door(third / 2 + 0.2, 0.56, 2.45)
            for k in (1, 2):
                self.barred(third * (k + 0.5))

    def door(self, mid, half, high):
        """Two leaves with their panels, a light over them behind iron, and its step."""
        a, b, top = mid - half, mid + half, high + 0.42
        self.openings.append((a, b, 0.0, top))
        for u in ((a - 0.17, a), (b, b + 0.17)):
            self.box("street stone", u, (0.0, top), (0.0, 0.055))
        self.box("street stone", (a - 0.17, b + 0.17), (top, top + 0.22), (0.0, 0.065))
        self.box("street stone", (a - 0.10, b + 0.10), (0.0, 0.075), (-0.25, 0.17))
        self.box("street brown", (a, b), (high, high + 0.06), (-0.27, -0.17))
        for side in (-1, 1):
            u = (a, mid - 0.004) if side < 0 else (mid + 0.004, b)
            self.box("street brown", u, (0.075, high), (-0.26, -0.215))
            for v in ((0.20, 0.78), (0.90, 1.55), (1.67, high - 0.12)):
                self.box("street brown", (u[0] + 0.09, u[1] - 0.09), v, (-0.215, -0.197))
                self.box(
                    "street brown",
                    (u[0] + 0.13, u[1] - 0.13),
                    (v[0] + 0.04, v[1] - 0.04),
                    (-0.197, -0.187),
                )
        x, y, z = self.at(mid + 0.07, 1.16, -0.19)
        self.heap.pipe(
            "street brass",
            [
                (x, y, z - 0.09),
                (x + 0.045, y, z - 0.07),
                (x + 0.045, y, z + 0.07),
                (x, y, z + 0.09),
            ],
            0.009,
            8,
        )
        four = [
            self.at(u, v, -0.24)
            for u, v in ((a, high + 0.06), (b, high + 0.06), (b, top), (a, top))
        ]
        self.heap.add("street pane", four, [(0, 1, 2, 3)])
        for k in range(1, 8):
            u = a + (b - a) * k / 8
            self.heap.pipe(
                "street iron", [self.at(u, high + 0.06, -0.20), self.at(u, top, -0.20)], 0.007, 6
            )
        # Its number, on a tile by the door.
        self.box("street tile", (b + 0.25, b + 0.40), (1.85, 2.00), (0.0, 0.012))

    def barred(self, mid):
        """A window of the ground floor, behind a cage of iron."""
        a, b, low, high = mid - 0.47, mid + 0.47, 1.12, 2.55
        self.openings.append((a, b, low, high))
        for u in ((a - 0.12, a), (b, b + 0.12)):
            self.box("street stone", u, (low, high), (0.0, 0.032))
        for v in ((high, high + 0.15), (low - 0.09, low)):
            self.box("street stone", (a - 0.15, b + 0.15), v, (0.0, 0.085))
        self.sash(a, b, low, high, None)
        self.shutter(a, b, low, high, float(self.rng.choice((0.6, 1.0))))
        for v in (low + 0.10, (low + high) / 2, high - 0.10):
            ends = [
                self.at(a - 0.05, v, 0.0),
                self.at(a - 0.05, v, 0.15),
                self.at(b + 0.05, v, 0.15),
                self.at(b + 0.05, v, 0.0),
            ]
            for one, two in zip(ends, ends[1:]):
                self.heap.pipe("street iron", [one, two], 0.010, 6)
        for k in range(9):
            u = a - 0.05 + (b - a + 0.10) * k / 8
            self.heap.pipe(
                "street iron",
                [self.at(u, low + 0.02, 0.15), self.at(u, high - 0.02, 0.15)],
                0.0085,
                6,
            )

    def shop(self, a, b):
        """Shut long ago or only for the night: a rolled blind, and the board over it."""
        self.openings.append((a, b, 0.10, SHOP))
        for u in ((a - 0.16, a), (b, b + 0.16)):
            self.box(self.shutters, u, (0.0, SHOP + 0.10), (0.0, 0.090))
            self.box(
                self.shutters, (u[0] + 0.035, u[1] - 0.035), (0.30, SHOP - 0.2), (0.090, 0.104)
            )
        self.box(self.shutters, (a - 0.22, b + 0.22), (SHOP + 0.10, SHOP + 0.60), (0.0, 0.110))
        self.box(self.shutters, (a - 0.28, b + 0.28), (SHOP + 0.60, SHOP + 0.67), (0.0, 0.190))
        each, count = 0.075, 0
        verts, faces = [], []
        v = 0.10
        while v < SHOP:
            # A wave to each slat of the blind.
            for step in range(4):
                out = -0.17 + 0.011 * math.sin(math.pi * step / 3)
                for u in (a, b):
                    verts.append(self.at(u, min(v + each * step / 3, SHOP), out))
                if step:
                    faces.append((count - 2, count - 1, count + 1, count))
                count += 2
            v += each
        self.heap.add("street blind", verts, faces)
        self.box("street iron", (a, b), (0.10, 0.155), (-0.19, -0.145))
        self.box(
            "street iron", ((a + b) / 2 - 0.07, (a + b) / 2 + 0.07), (0.19, 0.27), (-0.155, -0.125)
        )

    def gate(self, mid, half, spring):
        """Where carts went in: an arch of cut stone and two leaves with their nails."""
        a, b, top = mid - half, mid + half, spring + half * 0.42
        self.openings.append((a, b, 0.0, top))
        steps = 15
        arc = [
            (mid + half * math.cos(t), spring + half * 0.42 * math.sin(t))
            for t in np.linspace(0, math.pi, steps + 1)
        ]
        out = [
            (mid + (half + 0.30) * math.cos(t), spring + (half * 0.42 + 0.30) * math.sin(t))
            for t in np.linspace(0, math.pi, steps + 1)
        ]
        for k in range(steps):
            # Each stone of the arch, with its joint; the one in the middle comes out more.
            w = 0.085 if k == steps // 2 else 0.055
            mix = lambda p, q, s: (p[0] + (q[0] - p[0]) * s, p[1] + (q[1] - p[1]) * s)  # noqa: E731
            four = [
                mix(arc[k], arc[k + 1], 0.02),
                mix(arc[k], arc[k + 1], 0.98),
                mix(out[k], out[k + 1], 0.98),
                mix(out[k], out[k + 1], 0.02),
            ]
            verts = [self.at(*p, d) for d in (-0.30, w) for p in four]
            self.heap.add(
                "street stone",
                verts,
                [(7, 6, 5, 4), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
            )
            # And the wall that fills what is left over it, up to its square hole.
            if arc[k][1] < top:
                up = [
                    (arc[k][0], arc[k][1]),
                    (arc[k + 1][0], arc[k + 1][1]),
                    (arc[k + 1][0], top),
                    (arc[k][0], top),
                ]
                self.heap.add(self.wall, [self.at(*p, 0.0) for p in up], [(3, 2, 1, 0)])
        for u in ((a - 0.30, a), (b, b + 0.30)):
            for k in range(6):
                self.box(
                    "street stone", u, (k * spring / 6 + 0.004, (k + 1) * spring / 6), (0.0, 0.055)
                )
        for side in (-1, 1):
            u = (a, mid - 0.006) if side < 0 else (mid + 0.006, b)
            many = 6
            for k in range(many):
                p, q = u[0] + (u[1] - u[0]) * k / many, u[0] + (u[1] - u[0]) * (k + 1) / many
                self.box("street brown", (p + 0.004, q - 0.004), (0.03, top), (-0.29, -0.235))
                for v in np.arange(0.35, spring, 0.48):
                    x, y, z = self.at((p + q) / 2, v, -0.235)
                    self.heap.pipe(
                        "street iron", [(x, y, z), (x + 0.012, y, z), (x + 0.020, y, z)], 0.021, 8
                    )
            for v in (0.55, 2.10):
                self.box(
                    "street iron", (u[0] + 0.03, u[1] - 0.10), (v, v + 0.055), (-0.235, -0.222)
                )
        x, y, z = self.at(mid + 0.20, 1.28, -0.20)
        ring = [
            (x + 0.012, y + 0.062 * math.sin(t), z - 0.062 * math.cos(t))
            for t in np.linspace(0, 2 * math.pi, 17)
        ]
        self.heap.pipe("street iron", ring, 0.010, 8)

    # -- the roof --------------------------------------------------------------

    def roof(self):
        """Its eaves on the ends of the beams, the gutter, and row over row of curved tiles
        that the moon grazes."""
        v, out, back, rise = self.tall, 0.46, -4.6, 1.75
        slope = rise / (out - back)
        self.box("street brown", (0, self.wide), (v - 0.02, v + 0.02), (0.0, out - 0.02))
        for u in np.arange(0.20, self.wide - 0.05, 0.46):
            self.box("street brown", (u, u + 0.085), (v - 0.13, v - 0.02), (0.0, out - 0.06))
        self.heap.pipe(
            "street zinc",
            [self.at(0.0, v - 0.015, out + 0.055), self.at(self.wide, v - 0.030, out + 0.055)],
            0.062,
            10,
        )
        wide, long = 0.215, 0.44
        rows, columns = int((out - back) / 0.36), int(self.wide / wide)
        turns = np.linspace(math.pi, 0, 6)
        for column in range(columns):
            verts, faces = [], []
            mid = (column + 0.5) * self.wide / columns
            for row in range(rows):
                near = out + 0.05 - row * 0.36 + self.rng.normal(0, 0.008)
                aside, base = mid + self.rng.normal(0, 0.006), len(verts)
                for w, r, up in ((near, 0.100, 0.030), (near - long, 0.082, 0.0)):
                    high = v + 0.045 + (out - w) * slope + up
                    verts += [
                        self.at(aside + r * math.cos(t), high + 0.72 * r * math.sin(t), w)
                        for t in turns
                    ]
                n = len(turns)
                faces += [
                    (base + k, base + k + 1, base + k + 1 + n, base + k + n) for k in range(n - 1)
                ]
                # The mouth of each, that is what is seen from below.
                faces.append(tuple(base + k for k in range(n)))
            self.heap.add("street roof tile" if column % 5 else "street old tile", verts, faces)
        four = [
            self.at(0, v + 0.03, out),
            self.at(self.wide, v + 0.03, out),
            self.at(self.wide, v + 0.03 + rise, back),
            self.at(0, v + 0.03 + rise, back),
        ]
        self.heap.add("street old tile", four, [(0, 1, 2, 3)])
        for u in self.rng.uniform(0.9, self.wide - 0.9, 2):
            self.chimney(float(u), v + 0.6 * rise, back * 0.42)
        self.aerial(self.wide * float(self.rng.uniform(0.3, 0.7)), v + rise * 0.9, back * 0.8)

    def chimney(self, u, v, w):
        self.box(self.wall, (u - 0.28, u + 0.28), (v - 0.4, v + 0.75), (w - 0.21, w + 0.21))
        self.box("street stone", (u - 0.34, u + 0.34), (v + 0.75, v + 0.82), (w - 0.27, w + 0.27))
        for side in (-1, 1):
            x, y, z = self.at(u + side * 0.13, v + 0.82, w)
            self.heap.turned(
                "street clay",
                x,
                y,
                [(0.085, z), (0.075, z + 0.26), (0.095, z + 0.28), (0.0, z + 0.27)],
                12,
            )

    def aerial(self, u, v, w):
        """For the television, as there is on every roof: a mast, its boom and its rods."""
        x, y, z = self.at(u, v, w)
        self.heap.pipe("street zinc", [(x, y, z - 0.5), (x, y, z + 1.10)], 0.014, 6)
        turn = float(self.rng.uniform(-0.6, 0.6))
        way, aside = (
            np.array((math.sin(turn), math.cos(turn), 0)),
            np.array((math.cos(turn), -math.sin(turn), 0)),
        )
        mid = np.array((x, y, z + 1.02))
        self.heap.pipe("street zinc", [mid - 0.55 * way, mid + 0.65 * way], 0.010, 6)
        for k in range(7):
            on, half = mid + (-0.50 + 0.18 * k) * way, 0.42 - 0.030 * k
            self.heap.pipe("street zinc", [on - half * aside, on + half * aside], 0.005, 5)


def stretches(a, b, most=1.0):
    ends = np.linspace(a, b, max(math.ceil((b - a) / most), 1) + 1)
    return list(zip(ends, ends[1:]))


# -- what stands in it ---------------------------------------------------------


def lamp_post(heap, x, y, lit):
    """Cast iron: a foot with its mouldings, a fluted shaft, two arms for the ladder of
    who used to light it, and a lantern of six panes."""
    foot, iron = GROUND + KERB, "street iron"
    profile = [(0.170, 0.0), (0.170, 0.10), (0.140, 0.13), (0.132, 0.42), (0.150, 0.46), (0.120, 0.52), (0.078, 0.62), (0.072, 0.70), (0.086, 0.73), (0.060, 0.78)]  # fmt: skip
    heap.turned(iron, x, y, [(r, foot + z) for r, z in profile], 24)
    high = LAMP_HIGH - 0.55
    verts, faces, around = [], [], 32
    for z in np.linspace(0.78, high, 9):
        r = 0.056 - 0.016 * (z - 0.78) / (high - 0.78)
        for k in range(around):
            a = 2 * math.pi * k / around
            flute = r * (1 - 0.10 * (k % 4 == 2) - 0.05 * (k % 4 in (1, 3)))
            verts.append((x + flute * math.cos(a), y + flute * math.sin(a), foot + z))
    for row in range(8):
        for k in range(around):
            n = (k + 1) % around
            faces.append(tuple(row * around + i for i in (k, n, n + around, k + around)))
    heap.add(iron, verts, faces)
    neck = [(0.040, high), (0.066, high + 0.03), (0.066, high + 0.06), (0.030, high + 0.10), (0.026, high + 0.18), (0.120, high + 0.24), (0.125, high + 0.255)]  # fmt: skip
    heap.turned(iron, x, y, [(r, foot + z) for r, z in neck], 24)
    heap.pipe(
        iron, [(x, y - 0.30, foot + high - 0.16), (x, y + 0.30, foot + high - 0.16)], 0.011, 8
    )
    for side in (-1, 1):
        knob = [(0.0, foot + high - 0.185), (0.024, foot + high - 0.16), (0.0, foot + high - 0.135)]
        heap.turned(iron, x, y + side * 0.31, knob, 10)
    # The lantern opens upwards: six bars, six panes and a roof with its chimney.
    low, top, r, s = foot + high + 0.255, foot + high + 0.72, 0.120, 0.205
    corner = lambda k, r, z: (
        x + r * math.cos(k * math.pi / 3),
        y + r * math.sin(k * math.pi / 3),
        z,
    )  # noqa: E731
    for k in range(6):
        heap.pipe(iron, [corner(k, r, low), corner(k, s, top)], 0.008, 6)
        four = [corner(k, r, low), corner(k + 1, r, low), corner(k + 1, s, top), corner(k, s, top)]
        heap.add("street lantern pane", four, [(0, 1, 2, 3)])
        heap.pipe(iron, [corner(k, s, top), corner(k + 1, s, top)], 0.012, 6)
    cap = [(0.250, top - 0.01), (0.235, top + 0.03), (0.110, top + 0.17), (0.075, top + 0.18), (0.075, top + 0.25), (0.100, top + 0.26), (0.030, top + 0.33), (0.018, top + 0.40), (0.0, top + 0.42)]  # fmt: skip
    heap.turned(iron, x, y, cap, 24)
    bulb = [(0.0, low + 0.10), (0.030, low + 0.11), (0.052, low + 0.17), (0.052, low + 0.22), (0.030, low + 0.28), (0.020, low + 0.33)]  # fmt: skip
    heap.turned(lit, x, y, bulb, 16)
    return low + 0.20


def wires(heap, rng):
    """From house to house along the front, and one across to the museum."""
    for v, sag in ((4.9, 0.05), (4.96, 0.07), (7.6, 0.06)):
        for (a, *_a), (b, *_b) in zip(HOUSES, HOUSES[1:]):
            points = []
            for t in np.linspace(0, 1, 9):
                points.append(
                    (FRONT + 0.10, a + (b - a) * t, GROUND + KERB + v - sag * 4 * t * (1 - t))
                )
            heap.pipe("street wire", points, 0.008, 5)


def tree(heap, rng, x, y, tall):
    """Bare, in its square of earth, with the ring of iron round it."""
    foot = GROUND + KERB
    heap.box("street earth", (x - 0.42, y - 0.42, foot - 0.02), (x + 0.42, y + 0.42, foot + 0.012))
    for k in range(4):
        cos, sin = (1, 0, -1, 0)[k], (0, 1, 0, -1)[k]
        mid = (x + 0.45 * cos, y + 0.45 * sin)
        half = (0.03, 0.48) if cos else (0.48, 0.03)
        heap.box(
            "street kerb",
            (mid[0] - half[0], mid[1] - half[1], foot - 0.02),
            (mid[0] + half[0], mid[1] + half[1], foot + 0.022),
        )

    def grow(where, way, long, r, depth):
        points = [where]
        for _ in range(4):
            way = way + rng.normal(0, 0.07 + 0.03 * depth, 3) + np.array((0, 0, 0.05))
            if where[0] + way[0] * long / 4 > PRUNED:
                # It is kept off the museum's windows, as any gardener would.
                way[0] = -abs(way[0]) - 0.1
            way /= np.linalg.norm(way)
            where = where + way * long / 4
            points.append(where)
        taper(heap, "street bark", points, r, r * 0.68, 9 if depth < 2 else 6 if depth < 4 else 4)
        if depth >= 7 or r < 0.0035:
            return
        side = np.cross(way, (0.3, 0.2, 1.0))
        side /= np.linalg.norm(side)
        other = np.cross(way, side)
        start = rng.uniform(0, 2 * math.pi)
        for k in range(3 if depth in (1, 2, 3) else 2):
            a = start + k * 2 * math.pi / (3 if depth in (1, 2, 3) else 2) + rng.normal(0, 0.3)
            lean = rng.uniform(0.38, 0.85)
            on = way + lean * (math.cos(a) * side + math.sin(a) * other)
            grow(
                where,
                on / np.linalg.norm(on),
                long * rng.uniform(0.66, 0.84),
                r * rng.uniform(0.56, 0.70),
                depth + 1,
            )

    grow(np.array((x, y, foot)), np.array((0.0, 0.0, 1.0)), tall * 0.31, tall * 0.0145, 0)


def taper(heap, mat, points, r, end, sides):
    verts, faces, many = [], [], len(points)
    for n, here in enumerate(points):
        way = points[min(n + 1, many - 1)] - points[max(n - 1, 0)]
        way = way / np.linalg.norm(way)
        side = np.cross(way, (1.0, 0.0, 0.0) if abs(way[0]) < 0.8 else (0.0, 1.0, 0.0))
        side /= np.linalg.norm(side)
        up = np.cross(way, side)
        thick = r + (end - r) * n / (many - 1)
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append(here + thick * (math.cos(a) * side + math.sin(a) * up))
    for n in range(many - 1):
        for k in range(sides):
            m = (k + 1) % sides
            faces.append(tuple(n * sides + i for i in (k, m, m + sides, k + sides)))
    heap.add(mat, verts, faces)


# -- all of it -------------------------------------------------------------------


def made(seed=1961):
    """The heap with all of the street but its car, and where the light of each lamp is."""
    heap, rng = Street(), np.random.default_rng(seed)
    ground(heap, rng)
    for number in range(len(HOUSES) - 1):
        House(heap, np.random.default_rng(seed + number), number).build()
    glows = []
    for k, (y, x) in enumerate(LAMPS):
        glows.append(
            (x, y, lamp_post(heap, x, y, "street buzzing bulb" if k == BUZZES else "street bulb"))
        )
    for y, x, tall in TREES:
        tree(heap, np.random.default_rng(seed + int(y)), x, y, tall)
    wires(heap, rng)
    return heap, glows


def check():
    """No house takes the moon from a window, every face looks out, and how many there are."""
    down, side = MOON
    rises = math.tan(down) / math.cos(side)
    for number in range(len(HOUSES) - 1):
        _left, floors, _paint, _below = HOUSES[number]
        tall = GROUND + KERB + FLOORS[0] + FLOORS[1] * (floors - 1) + 0.35
        # The lowest a ray that gets into the museum can be over the wall, at its sill.
        for back, high in ((0.52, tall + 0.05), (-4.6, tall + 1.85), (-1.93, tall + 1.05 + 1.10)):
            free = 0.8 + (0.12 - FRONT - back) * rises
            assert high < free, f"house {number} is {high:.2f} m high there: {free:.2f} at most"
    heap, glows = made()
    count = 0
    for (mat, _stretch), (verts, faces) in heap.parts.items():
        points = np.concatenate(verts)
        assert np.isfinite(points).all(), mat
        count += sum(len(face) - 2 for face in faces)
        assert points[:, 0].max() < -0.11, f"{mat} goes into the museum"
    assert len(glows) == len(LAMPS)
    stones = sum(len(faces) for (mat, _s), (_v, faces) in heap.parts.items() if "sett" in mat)
    print(f"{len(heap.parts)} shapes, {count} triangles, {stones // 9} setts, and the moon goes by")


if __name__ == "__main__":
    check()
