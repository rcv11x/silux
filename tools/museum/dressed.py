"""What there is on the walls that were bare: on the balcony, the plans of what is shown below,
each in its frame, hung from a rail as in any old gallery; and in the guards' room, what guards
have. The keys of everything, the round drawn on a plan, the first aid, their ledgers and the
wires somebody has been adding for eighty years.

    python3 tools/museum/dressed.py     checks it

Only numbers, in the metres of the plan. `grey_museum.py` puts it where it goes.
"""

import math

import logo
import numpy as np
import plan
from finishes import ENAMEL
from heap import Heap

TURN = 2 * math.pi
FACE = plan.THICK / 2
ON = plan.BALCONY[4] + 0.22


class Wall:
    """A wall one hangs things on: from where, which way it goes and which way it looks. Each
    place of it is so far along, so high and so far out."""

    def __init__(self, heap, start, along, out, up=0.0):
        # To the right of whoever looks at it, or what is drawn would be the wrong way round.
        assert along == (-out[1], out[0]), (along, out)
        self.heap, self.start, self.along, self.out, self.up = heap, start, along, out, up
        self.words = []

    def __call__(self, u, v, w=0.0):
        (x, y), (a, b), (c, d) = self.start, self.along, self.out
        return x + a * u + c * w, y + b * u + d * w, self.up + v

    def slab(self, mat, u, v, w, soft=0.002):
        one, other = self(u[0], v[0], w[0]), self(u[1], v[1], w[1])
        self.heap.block(mat, np.minimum(one, other), np.maximum(one, other), soft)

    def turned(self, mat, u, v, w, profile, steps=12):
        axis = ("-" if sum(self.out) < 0 else "") + ("x" if self.out[0] else "y")
        self.heap.turned(mat, self(u, v, w), profile, steps, axis)

    def line(self, mat, points, r=0.0011):
        """A stroke on something flat, `points` as places of the wall."""
        self.heap.pipe(mat, [self(*p) for p in points], r, 4)

    def say(self, words, size, u, v, w, mat):
        """Written there, with its middle at that place."""
        turn = math.atan2(self.out[0], -self.out[1])
        self.words.append((words, size, self(u, v, w), (math.pi / 2, 0.0, turn), mat))

    # -- wires --------------------------------------------------------------------

    def conduit(self, points, r=0.0085):
        """A steel tube with its clips, along those places; it turns in a bend."""
        way = []
        for n, (u, v) in enumerate(points):
            if 0 < n < len(points) - 1:
                here = np.array((u, v))
                before, after = (np.array(p) - here for p in (points[n - 1], points[n + 1]))
                a, b = (here + q / np.linalg.norm(q) * 0.055 for q in (before, after))
                way += [tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * here + t * t * b) for t in np.linspace(0, 1, 7)]  # fmt: skip
            else:
                way.append((u, v))
        self.heap.pipe("dressed steel", [self(u, v, r + 0.004) for u, v in way], r, 12)
        for (a, b), (c, d) in zip(points, points[1:]):
            long, flat = math.hypot(c - a, d - b), abs(d - b) < abs(c - a)
            for k in range(max(int(long / 0.55), 0)):
                share = (k + 0.5) / max(int(long / 0.55), 1)
                u, v, wide, high = a + (c - a) * share, b + (d - b) * share, 0.008, 0.019
                wide, high = (wide, high) if flat else (high, wide)
                self.slab("dressed steel", (u - wide, u + wide), (v - high, v + high), (0.0, 0.0022), 0.0006)  # fmt: skip
                ring = [(math.cos(t) * (r + 0.0016), r + 0.004 + math.sin(t) * (r + 0.0016)) for t in np.linspace(0, math.pi, 9)]  # fmt: skip
                for off in (-0.005, 0.005):
                    self.heap.pipe("dressed steel", [self(u + (off if flat else q), v + (q if flat else off), w) for q, w in ring], 0.0011, 6)  # fmt: skip

    def box(self, u, v, wide=0.085):
        """Where wires meet: its lid, with four screws and one of them missing."""
        half = wide / 2
        self.slab("dressed steel", (u - half, u + half), (v - half, v + half), (0.0, 0.034), 0.004)
        self.slab("dressed steel", (u - half * 0.94, u + half * 0.94), (v - half * 0.94, v + half * 0.94), (0.034, 0.0365), 0.001)  # fmt: skip
        for k, (a, b) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
            mat = "dressed dark" if k == 2 else "dressed brass"
            self.turned(mat, u + a * half * 0.72, v + b * half * 0.72, 0.0365, [(0.0034, 0.0), (0.0030, 0.0012), (0.0, 0.0014)])  # fmt: skip

    def socket(self, u, v):
        """Of bakelite and round, with its two holes; the plate has a chip."""
        rim = [(0.0425, 0.0), (0.0425, 0.006), (0.0395, 0.011), (0.0230, 0.0125), (0.0215, 0.0085), (0.0205, 0.0025), (0.0, 0.0025)]  # fmt: skip
        self.turned("dressed bakelite", u, v, 0.0, rim, 40)
        for side in (-1, 1):
            self.turned("dressed brass", u + side * 0.0095, v, 0.0026, [(0.0031, 0.0), (0.0031, 0.0004), (0.0024, 0.0004), (0.0, 0.0003)])  # fmt: skip
            self.turned("dressed brass", u, v + side * 0.031, 0.0106, [(0.0030, 0.0), (0.0024, 0.0014), (0.0, 0.0016)])  # fmt: skip

    def switch(self, u, v):
        """The kind one turns: a round foot and a little handle."""
        foot = [(0.036, 0.0), (0.036, 0.005), (0.030, 0.016), (0.012, 0.021), (0.011, 0.026), (0.0, 0.0265)]  # fmt: skip
        self.turned("dressed bakelite", u, v, 0.0, foot, 40)
        self.slab("dressed bakelite", (u - 0.0052, u + 0.0052), (v - 0.017, v + 0.017), (0.024, 0.040), 0.0045)  # fmt: skip

    # -- frames -------------------------------------------------------------------

    def frame(self, u, v, wide, tall, paper, hangs=None):
        """A picture frame with what is in it, of that paper; `hangs`, how high the rail is
        it hangs from by two wires."""
        for a, b, c, d in ((-1, 1, -1, -1), (-1, 1, 1, 1), (-1, -1, -1, 1), (1, 1, -1, 1)):
            us = sorted((u + a * wide / 2, u + b * wide / 2))
            vs = sorted((v + c * tall / 2, v + d * tall / 2))
            for off, deep, soft in ((0.026, 0.018, 0.004), (0.012, 0.024, 0.005)):
                self.slab("dressed oak", (us[0] - off, us[1] + off), (vs[0] - off, vs[1] + off), (0.004, deep), soft)  # fmt: skip
        self.slab(paper, (u - wide / 2, u + wide / 2), (v - tall / 2, v + tall / 2), (0.004, 0.0085), 0.0004)  # fmt: skip
        if hangs:
            for side in (-1, 1):
                a = u + side * wide * 0.36
                self.heap.pipe("dressed brass", [self(a, v + tall / 2 + 0.02, 0.012), self(a, hangs - 0.012, 0.020)], 0.0008, 6)  # fmt: skip
                hook = [(0.0, 0.020), (0.010, 0.026), (0.022, 0.026), (0.030, 0.018), (0.026, 0.008)]  # fmt: skip
                self.heap.pipe("dressed brass", [self(a, hangs - 0.014 + q, w) for q, w in hook], 0.0022, 8)  # fmt: skip

    def drawing(self, name, u, v, wide, tall):
        """What one of the plans has on it, in chalk on blue: strokes, a border and its name in
        both languages."""
        w = 0.0094
        size = min(wide * 0.36, tall * 0.33)
        for line in STROKES[name]():
            self.line("dressed chalk", [(u + x * size, v + 0.035 + y * size, w) for x, y in line])
        for off, r in ((0.022, 0.0011), (0.030, 0.0006)):
            a, b = wide / 2 - off, tall / 2 - off
            edge = [(-a, -b), (a, -b), (a, b), (-a, b), (-a, -b)]
            self.line("dressed chalk", [(u + x, v + y, w) for x, y in edge], r)
        foot = v - tall / 2 + 0.030
        self.line("dressed chalk", [(u - wide / 2 + 0.030, foot + 0.060, w), (u + wide / 2 - 0.030, foot + 0.060, w)], 0.0006)  # fmt: skip
        spanish, english = NAMES[name]
        self.say(spanish, 0.026, u, foot + 0.030, w + 0.0006, "dressed chalk")
        self.say(english, 0.018, u, foot + 0.008, w + 0.0006, "dressed chalk")


# -- what the plans say -----------------------------------------------------------


def _ring(x, y, r, a=0.0, b=TURN, each=0.16):
    many = max(int(abs(b - a) / each), 4)
    return [(x + r * math.cos(t), y + r * math.sin(t)) for t in np.linspace(a, b, many + 1)]


def _square(x, y, w, h):
    return [(x - w, y - h), (x + w, y - h), (x + w, y + h), (x - w, y + h), (x - w, y - h)]


def _valve():
    glass = [(-0.42, -0.72), (-0.46, -0.30), (-0.50, 0.25), *_ring(0.0, 0.42, 0.50, math.pi, 0.0), (0.50, 0.25), (0.46, -0.30), (0.42, -0.72)]  # fmt: skip
    found = [glass, _square(0.0, -0.80, 0.46, 0.08), [(0.0, 0.92), (0.0, 1.02)]]
    found += [_square(0.0, 0.05, 0.27, 0.42), _square(0.0, 0.05, 0.16, 0.42), [(-0.36, 0.47), (0.36, 0.47)], [(-0.36, -0.37), (0.36, -0.37)]]  # fmt: skip
    found += [[(-0.16, 0.05 + y), (0.16, 0.05 + y)] for y in np.linspace(-0.36, 0.36, 13)]
    return found + [[(x, -0.88), (x, -1.02)] for x in (-0.34, -0.17, 0.0, 0.17, 0.34)]


def _relay():
    coil = [[(-0.62 + k * 0.095, -0.30), (-0.62 + k * 0.095, 0.30)] for k in range(11)]
    found = [_square(-0.145, 0.0, 0.50, 0.31), [(-0.80, 0.0), (0.52, 0.0)], *coil]
    found += [[(-0.86, -0.55), (0.62, -0.55), (0.62, 0.72)], [(0.50, 0.30), (0.50, 0.86), (-0.55, 0.86)]]  # fmt: skip
    return found + [_ring(-0.55, 0.72, 0.045), _ring(0.62, 0.78, 0.055), [(-0.86, 0.62), (-0.40, 0.62)], [(-0.86, -0.55), (-0.86, -0.75), (0.80, -0.75)]]  # fmt: skip


def _core():
    lines = np.linspace(-0.72, 0.72, 5)
    found = [[(-0.98, y), (0.98, y)] for y in lines] + [[(x, -0.98), (x, 0.98)] for x in lines]
    found += [_ring(x + 0.055, y + 0.055, 0.105) for x in lines for y in lines]
    return found + [[(x, y) for y, x in zip(np.linspace(0.98, -0.98, 11), (-0.90, -0.54, -0.90, -0.18, -0.54, 0.18, -0.18, 0.54, 0.18, 0.90, 0.54))]]  # fmt: skip


def _reel():
    found = [_ring(0.0, 0.0, r, each=0.09) for r in (0.96, 0.90, 0.60, 0.26, 0.12)]
    for k in range(3):
        a = TURN * k / 3 + 0.5
        c, s = math.cos(a), math.sin(a)
        found.append(_ring(0.43 * c, 0.43 * s, 0.135))
        found.append([(0.60 * c - 0.10 * s, 0.60 * s + 0.10 * c), (0.90 * c - 0.10 * s, 0.90 * s + 0.10 * c)])  # fmt: skip
    return found + [[(0.90, 0.33), (1.24, -0.62)], [(0.0, -0.96), (0.0, 0.96)], [(-0.96, 0.0), (0.96, 0.0)]]  # fmt: skip


def _gate():
    body = [(0.0, -0.46), (-0.46, -0.46), (-0.46, 0.46), (0.0, 0.46), *_ring(0.0, 0.0, 0.46, math.pi / 2, -math.pi / 2)]  # fmt: skip
    found = [[(x + 0.05, y + 0.34) for x, y in body], [(-1.0, 0.56), (-0.41, 0.56)], [(-1.0, 0.12), (-0.41, 0.12)], [(0.51, 0.34), (1.0, 0.34)]]  # fmt: skip
    # And how it is made, with two valves: each a ring with what it has in it.
    for x in (-0.42, 0.42):
        found += [_ring(x, -0.52, 0.27), [(x - 0.14, -0.40), (x + 0.14, -0.40)], [(x - 0.16, -0.66), (x + 0.16, -0.66)], [(x, -0.40), (x, -0.12)], [(x, -0.66), (x, -0.98)]]  # fmt: skip
        found += [[(x - 0.16 + k * 0.09, -0.53), (x - 0.11 + k * 0.09, -0.53)] for k in range(4)]
    return found + [[(-0.42, -0.12), (0.42, -0.12)], [(-0.42, -0.98), (0.42, -0.98)]]


def _disc():
    found = [_ring(0.0, 0.0, r, each=0.08) for r in (0.98, 0.94, 0.30, 0.24, 0.10)]
    found += [_ring(0.0, 0.0, r, 0.4, 2.6, 0.08) for r in np.linspace(0.40, 0.86, 9)]
    a, b = np.array((1.02, -0.86)), np.array((0.42, 0.18))
    aside = np.array((0.86, 0.50)) * 0.07
    return found + [[tuple(a - aside), tuple(b), tuple(a + aside)], _ring(*a, 0.12), _square(*b, 0.035, 0.035)]  # fmt: skip


def _chip():
    found = [_square(0.0, 0.0, 0.42, 0.42), _square(0.0, 0.0, 0.86, 0.50), _ring(-0.78, 0.40, 0.035)]  # fmt: skip
    for k in range(9):
        x = -0.72 + k * 0.18
        for side in (-1, 1):
            found += [_square(x, side * 0.60, 0.034, 0.10), [(x, side * 0.50), (x * 0.52, side * 0.42)]]  # fmt: skip
    rng = np.random.default_rng(4004)
    for _ in range(26):
        x, y = rng.uniform(-0.34, 0.34, 2)
        w, h = rng.uniform(0.02, 0.09), rng.uniform(0.02, 0.07)
        if abs(x) + w < 0.40 and abs(y) + h < 0.40:
            found.append(_square(x, y, w, h))
    return found


def _letter():
    way = [(x / logo.TALL, y / logo.TALL) for x, y in logo.TRACK]
    found = [way]
    for x, y in logo.RINGS:
        found += [_ring(x / logo.TALL, y / logo.TALL, r / logo.TALL) for r in (logo.OUTER, logo.HOLE)]  # fmt: skip
    return found + [[(-1.0, 0.0), (1.0, 0.0)], [(0.0, -1.05), (0.0, 1.05)], _ring(0.0, 0.0, 1.0, each=0.09)]  # fmt: skip


STROKES = {
    "valve": _valve, "relay": _relay, "core": _core, "reel": _reel,
    "gate": _gate, "disc": _disc, "chip": _chip, "letter": _letter,
}  # fmt: skip
NAMES = {
    "valve": ("Válvula de vacío", "Vacuum tube"),
    "relay": ("Relé", "Relay"),
    "core": ("Memoria de núcleos", "Core memory"),
    "reel": ("Carrete de cinta", "Tape reel"),
    "gate": ("Una puerta lógica, con dos válvulas", "A logic gate, out of two tubes"),
    "disc": ("Disco magnético", "Magnetic disk"),
    "chip": ("Circuito integrado", "Integrated circuit"),
    "letter": ("La S", "The S"),
}


def balcony():
    """Its four walls: a rail for pictures all round, eight plans hung from it, the grilles the
    warm air goes out by, and the lamps nobody turns on, with their wires."""
    heap, words = Heap(long=9.0, along=0), []
    left, bottom, right, top, _high = plan.ROOMS["courtyard"]
    door = STAIRS_DOOR
    walls = (
        # From where, which way, how long; where its plans are and where its grille is.
        ((right, bottom + FACE), (-1, 0), (0, 1), right - left, (("gate", 1.40), ("core", 7.45), ("relay", 8.45), ("valve", 14.45)), 11.0, ()),
        ((right - FACE, top), (0, -1), (-1, 0), top - bottom, (("letter", 2.70), ("disc", 10.70)), 14.0, (door,)),
        ((left, top - FACE), (1, 0), (0, -1), right - left, (("reel", 6.40), ("chip", 11.10)), 8.8, ()),
        ((left + FACE, bottom), (0, 1), (1, 0), top - bottom, (), 6.6, ()),
    )  # fmt: skip
    rail = 2.28
    for start, along, out, long, plans, grille, holes in walls:
        wall = Wall(heap, start, along, out, ON)
        edges = [FACE, *(v for a, b in holes for v in (a - 0.12, b + 0.12)), long - FACE]
        for a, b in zip(edges[::2], edges[1::2]):
            wall.slab("dressed oak", (a, b), (rail - 0.035, rail + 0.012), (0.0, 0.014), 0.003)
            wall.slab("dressed oak", (a, b), (rail - 0.004, rail + 0.018), (0.0, 0.030), 0.007)
        for name, u in plans:
            wide, tall = (0.62, 0.80) if name not in ("gate", "chip") else (0.86, 0.66)
            wall.frame(u, 1.52, wide, tall, "dressed navy paper", rail)
            wall.drawing(name, u, 1.52, wide, tall)
        # A grille of bars, as long as an arm.
        wall.slab("dressed iron", (grille - 0.27, grille + 0.27), (2.62, 2.92), (0.0, 0.008), 0.003)
        for k in range(17):
            u = grille - 0.232 + k * 0.029
            wall.slab("dressed iron", (u - 0.004, u + 0.004), (2.645, 2.895), (0.008, 0.016), 0.002)
        # A tube along, over the rail, from its box down to a socket.
        u = grille + (1.9 if grille < long / 2 else -1.9)
        ends = (max(FACE + 0.4, u - 3.2), min(long - FACE - 0.4, u + 3.0))
        clear = not any(ends[0] < b and ends[1] > a for a, b in holes)
        if clear:
            wall.conduit(((ends[0], 2.46), (u - 0.045, 2.46)))
            wall.conduit(((u + 0.045, 2.46), (ends[1], 2.46)))
        wall.box(u, 2.46)
        wall.conduit(((u, 2.415), (u, rail + 0.03)))
        wall.conduit(((u, rail - 0.045), (u, 0.44)))
        wall.socket(u, 0.395)
        words += wall.words
    return heap, words


# On the wall of the balcony the service stairs come out by, from its north end: see `stairs.py`.
STAIRS_DOOR = (5.02, 5.98)


def _keys(wall, u, v):
    """The keys of everything, on their board: forty hooks, each with its number, and four of
    them with nothing on. Somebody has them."""
    wide, tall = 0.74, 0.52
    wall.slab("dressed oak", (u - wide / 2, u + wide / 2), (v - tall / 2, v + tall / 2), (0.0, 0.018), 0.004)  # fmt: skip
    for off in (-1, 1):
        wall.slab("dressed oak", (u - wide / 2 - 0.014, u + wide / 2 + 0.014), (v + off * tall / 2 - 0.014, v + off * tall / 2 + 0.014), (0.0, 0.032), 0.006)  # fmt: skip
    rng, number = np.random.default_rng(40), 0
    for row in range(5):
        for column in range(8):
            number += 1
            x, y = u - 0.308 + column * 0.088, v + 0.190 - row * 0.096
            hook = [
                (0.0, 0.018),
                (-0.002, 0.030),
                (-0.010, 0.034),
                (-0.014, 0.030),
                (-0.010, 0.025),
            ]
            wall.heap.pipe("dressed brass", [wall(x, y + q, w) for q, w in hook], 0.0014, 8)
            wall.say(str(number), 0.0105, x, y + 0.012, 0.0186, "dressed ink")
            if number in (4, 11, 26, 33):
                continue
            # A ring, the key and its tag of brass or of card; it hangs a little aside.
            lean, big = rng.normal(0, 0.10), rng.uniform(0.85, 1.15)

            def on(p, q, w=0.030, x=x, y=y, lean=lean):
                c, s = math.cos(lean), math.sin(lean)
                return wall(x + p * c - q * s, y - 0.012 + p * s + q * c, w)

            steel = "dressed steel" if rng.random() < 0.6 else "dressed brass"
            ring = _ring(0.0, -0.007, 0.007)
            wall.heap.pipe("dressed steel", [on(p, q) for p, q in ring], 0.0007, 6)
            bow = _ring(0.0, -0.020 * big, 0.0075 * big)
            wall.heap.pipe(steel, [on(p, q, 0.032) for p, q in bow], 0.0016, 8)
            wall.heap.pipe(steel, [on(0, -0.0275 * big, 0.032), on(0, -0.062 * big, 0.032)], 0.0016, 10, shut=True)  # fmt: skip
            for k in range(int(rng.integers(2, 4))):
                q = -0.0605 * big + k * 0.0042
                wall.heap.pipe(steel, [on(0, q, 0.032), on(rng.uniform(0.005, 0.0085), q, 0.032)], 0.0014, 6, shut=True)  # fmt: skip


def _shelf(wall, u, v, wide, seed):
    """A board on two brackets, with the ledgers of the rounds of so many years and what gets
    left on any shelf."""
    rng = np.random.default_rng(seed)
    wall.slab("dressed oak", (u, u + wide), (v - 0.024, v), (0.0, 0.215), 0.003)
    for x in (u + 0.12, u + wide - 0.12):
        wall.slab(
            "dressed iron", (x - 0.012, x + 0.012), (v - 0.20, v - 0.024), (0.0, 0.006), 0.002
        )
        wall.slab("dressed iron", (x - 0.012, x + 0.012), (v - 0.030, v - 0.024), (0.0, 0.185), 0.002)  # fmt: skip
        wall.heap.pipe("dressed iron", [wall(x, v - 0.175, 0.006), wall(x, v - 0.085, 0.060), wall(x, v - 0.030, 0.160)], 0.0055, 10)  # fmt: skip
    x, year = u + 0.03, 1961
    while x < u + wide * 0.70:
        thick, tall, deep = rng.uniform(0.026, 0.050), rng.uniform(0.235, 0.285), 0.185
        mat = ("dressed red cloth", "dressed green cloth", "dressed black cloth")[int(rng.integers(3))]  # fmt: skip
        wall.slab(mat, (x, x + thick), (v, v + tall), (0.012, deep), 0.0035)
        wall.slab("dressed paper", (x + 0.003, x + thick - 0.003), (v + 0.004, v + tall + 0.0006), (0.014, deep - 0.012), 0.0008)  # fmt: skip
        wall.slab("dressed paper", (x + thick * 0.14, x + thick * 0.86), (v + tall * 0.66, v + tall * 0.80), (deep - 0.0010, deep + 0.0006), 0.0002)  # fmt: skip
        wall.say(str(year), min(0.0125, thick * 0.30), x + thick / 2, v + tall * 0.715, deep + 0.0010, "dressed ink")  # fmt: skip
        x, year = x + thick + rng.uniform(0.0006, 0.004), year + 1
    # Two that lie, a tin and a bulb for when one goes.
    for k in range(2):
        wall.slab("dressed green cloth" if k else "dressed red cloth", (x + 0.02 + 0.008 * k, x + 0.27), (v + 0.036 * k, v + 0.036 * (k + 1) - 0.001), (0.018 + 0.010 * k, 0.200), 0.004)  # fmt: skip
    tin = wall(x + 0.10, v + 0.072, 0.10)
    wall.heap.turned("dressed steel", tin, [(0.036, 0.0), (0.0365, 0.004), (0.0365, 0.086), (0.038, 0.087), (0.038, 0.093), (0.034, 0.0935), (0.034, 0.030), (0.0, 0.030)])  # fmt: skip
    for k in range(5):
        a = k * 1.3
        foot = np.array(tin) + (0.010 * math.cos(a), 0.010 * math.sin(a), 0.034)
        tip = np.array(tin) + (0.032 * math.cos(a), 0.032 * math.sin(a), 0.165 + 0.010 * (k % 3))
        wall.heap.pipe(
            "dressed red" if k % 2 else "dressed oak", [foot, tip], 0.0036, -6, shut=True
        )


def _first_aid(wall, u, v):
    """A white box with its cross, that has been painted more than once."""
    wall.slab("dressed white enamel", (u - 0.17, u + 0.17), (v - 0.21, v + 0.21), (0.0, 0.125), 0.008)  # fmt: skip
    wall.slab("dressed white enamel", (u - 0.160, u + 0.160), (v - 0.200, v + 0.200), (0.125, 0.134), 0.004)  # fmt: skip
    for wide, tall in ((0.026, 0.078), (0.078, 0.026)):
        wall.slab("dressed green", (u - wide, u + wide), (v + 0.045 - tall, v + 0.045 + tall), (0.133, 0.1346), 0.0004)  # fmt: skip
    wall.say("BOTIQUÍN", 0.030, u, v - 0.105, 0.1346, "dressed green")
    wall.say("First aid", 0.021, u, v - 0.142, 0.1346, "dressed green")
    wall.turned("dressed brass", u + 0.137, v, 0.134, [(0.010, 0.0), (0.010, 0.004), (0.005, 0.006), (0.0085, 0.014), (0.0085, 0.019), (0.0, 0.021)])  # fmt: skip
    for side in (-1, 1):
        wall.slab("dressed brass", (u - 0.176, u - 0.160), (v + side * 0.13 - 0.024, v + side * 0.13 + 0.024), (0.118, 0.137), 0.002)  # fmt: skip


def _round(wall, u, v):
    """The museum on a plan, with the way the guard goes in red, as whoever is new needs it."""
    from walk import round_of

    size, w = 0.0225, 0.0094
    wide, tall = 28 * size + 0.10, 37.6 * size + 0.16
    wall.frame(u, v, wide, tall, "dressed paper")
    on = lambda x, y, off=0.0: (u + (x - 14) * size, v + (y - 18.8) * size + 0.02, w + off)  # noqa: E731
    for axis, across, start, end, _high, holes in plan.WALLS:
        here = start
        pieces = []
        for low, far, sill, _head in sorted(holes):
            pieces.append((here, low, 0.0016))
            if sill > 0.01:
                pieces.append((low, far, 0.0006))
            here = far
        for a, b, r in [*pieces, (here, end, 0.0016)]:
            if b - a > 0.05:
                ends = (on(a, across), on(b, across)) if axis == "x" else (on(across, a), on(across, b))  # fmt: skip
                wall.line("dressed ink", ends, r)
    x, y = plan.LAST_CASE
    wall.line("dressed ink", [on(x + p, y + q) for p, q in _ring(0, 0, plan.RIM)], 0.0008)
    way = [picture["eye"][:2] for picture in round_of(1)]
    wall.line("dressed red", [on(x, y, 0.0004) for x, y in way], 0.0010)
    for number, _name, (x, y), _along in plan.CASES[::3]:
        wall.line("dressed ink", [on(x + p, y + q) for p, q in _ring(0, 0, 0.55)], 0.0006)
    wall.say("LA RONDA", 0.034, u, v + tall / 2 - 0.045, w, "dressed ink")
    wall.say("The round", 0.022, u, v + tall / 2 - 0.074, w, "dressed ink")
    wall.say("Que no se te olvide el patio.", 0.0165, u, v - tall / 2 + 0.030, w, "dressed red")


def _fuses(wall, u, v):
    """A slab of slate with its two knives, six fuses of china and a meter that says nothing."""
    wall.slab("dressed oak", (u - 0.27, u + 0.27), (v - 0.33, v + 0.33), (0.0, 0.022), 0.004)
    wall.slab("dressed slate", (u - 0.24, u + 0.24), (v - 0.30, v + 0.30), (0.022, 0.044), 0.004)
    for k in range(6):
        x, y = u - 0.175 + (k % 6) * 0.070, v - 0.155
        body = [(0.022, 0.0), (0.024, 0.006), (0.020, 0.030), (0.024, 0.034), (0.024, 0.052), (0.013, 0.058), (0.0, 0.058)]  # fmt: skip
        wall.turned("dressed china", x, y, 0.044, body, 24)
        wall.slab("dressed paper", (x - 0.020, x + 0.020), (y - 0.052, y - 0.034), (0.0438, 0.0444), 0.0001)  # fmt: skip
    for side in (-1, 1):
        x = u + side * 0.075
        for y in (v - 0.045, v + 0.075):
            wall.slab("dressed brass", (x - 0.013, x + 0.013), (y - 0.011, y + 0.011), (0.044, 0.066), 0.002)  # fmt: skip
        wall.slab("dressed brass", (x - 0.0035, x + 0.0035), (v - 0.050, v + 0.100), (0.056, 0.074), 0.001)  # fmt: skip
        wall.heap.pipe("dressed bakelite", [wall(x, v + 0.100, 0.065), wall(x, v + 0.150, 0.071)], [0.0075, 0.0100], 16, shut=True)  # fmt: skip
    wall.turned("dressed bakelite", u, v + 0.225, 0.044, [(0.060, 0.0), (0.060, 0.022), (0.054, 0.026), (0.052, 0.020), (0.0, 0.020)], 48)  # fmt: skip
    wall.turned("dressed paper", u, v + 0.225, 0.0642, [(0.0505, 0.0), (0.0, 0.0004)], 48)
    wall.line("dressed ink", [(u - 0.030, v + 0.232, 0.0654), (u + 0.006, v + 0.200, 0.0654)], 0.0009)  # fmt: skip


def guard():
    """The guards' room: on the wall at its south, that was all bare, and on the one to the
    east, where the hall is."""
    heap = Heap(long=9.0, along=0)
    south = Wall(heap, (10.0, FACE), (-1, 0), (0, 1))
    _shelf(south, 7.70, 1.86, 1.35, 7)
    # Over the rail the enamel ends in, that is thicker than a frame is deep.
    _round(south, 6.45, 1.81)
    _keys(south, 5.05, 1.60)
    _first_aid(south, 3.90, 1.58)
    _fuses(south, 1.45, 1.66)
    # What feeds it, from the ceiling, and what goes from it to a socket by the skirting and to
    # the switch by the door of the hall.
    south.conduit(((1.60, 2.93), (1.60, 1.99)))
    south.conduit(((1.38, 1.33), (1.38, 0.74), (2.70, 0.74)), 0.0070)
    south.box(2.74, 0.74, 0.075)
    south.conduit(((2.74, 0.70), (2.74, 0.36)), 0.0070)
    south.socket(2.74, 0.315)
    east = Wall(heap, (10.0 - FACE, 8.0), (0, -1), (-1, 0))
    east.conduit(((0.55, 2.93), (0.55, 1.44)), 0.0070)
    east.switch(0.55, 1.40)
    east.conduit(((6.10, 2.93), (6.10, 0.36)), 0.0070)
    east.socket(6.10, 0.315)
    # A heating pipe that goes through, with its collar where it leaves by the ceiling.
    for k, u in enumerate((7.45, 7.56)):
        heap.pipe("dressed pipe", [east(u, 0.0, 0.055), east(u, 2.998, 0.055)], 0.0215, 20)
        for v in (0.012, 1.55, 2.960):
            heap.turned("dressed pipe", east(u, v - 0.012, 0.055), [(0.030, 0.0), (0.032, 0.004), (0.032, 0.020), (0.030, 0.024)], 24)  # fmt: skip
        east.slab("dressed pipe", (u - 0.008, u + 0.008), (1.40 + 0.2 * k, 1.42 + 0.2 * k), (0.0, 0.040), 0.002)  # fmt: skip
    return heap, south.words + east.words


def check():
    """All of it is on its wall and not in it, under the ceiling and out of the doors."""
    for name, (heap, words) in (("balcony", balcony()), ("guard", guard())):
        left, bottom, right, top, high = plan.ROOMS["courtyard" if name == "balcony" else "guard"]
        points = np.concatenate([p for verts, _f in heap.parts.values() for p in verts])
        assert np.isfinite(points).all()
        low, far = points.min(axis=0), points.max(axis=0)
        assert low[0] > left + FACE - 1e-6 and far[0] < right - FACE + 1e-6, (name, low, far)
        assert low[1] > bottom + FACE - 1e-6 and far[1] < top - FACE + 1e-6, (name, low, far)
        assert low[2] > (ON if name == "balcony" else 0) - 0.02 and far[2] < high, (name, low, far)
        for _words, size, (x, y, z), _turn, mat in words:
            assert left < x < right and bottom < y < top and 0 < z < high and size > 0.005, mat
        print(f"{name}: {heap.triangles()} triangles and {len(words)} words")
    heap, _words = guard()
    # The rail of the wall at its south comes further out than a sheet of paper lies.
    paper = [p for (mat, _s), (verts, _f) in heap.parts.items() if mat.endswith(" paper") for p in verts]  # fmt: skip
    paper = np.concatenate(paper)
    under = (paper[:, 1] < FACE + 0.0135) & (paper[:, 2] < ENAMEL + 0.015)
    assert not under.any(), "the rail goes through something that hangs there"
    points = np.concatenate([p for verts, _f in heap.parts.values() for p in verts])
    a, b = 3.30, 4.50
    door = (points[:, 0] > 9.7) & (points[:, 1] > a) & (points[:, 1] < b) & (points[:, 2] < 2.3)
    assert not door.any(), "something hangs where the door of the hall is"


if __name__ == "__main__":
    check()
