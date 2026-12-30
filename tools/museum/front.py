"""The way in of the great museum: the hall one comes into from the street, with the last case
straight ahead through the way to the courtyard, the passage to the valves and the office of the
guard. What the old hall already had is made by `hall.py` and brought to where it goes here; the
lockers, the round settee, the list of the rooms and the office are new.

    python3 tools/museum/front.py        checks it

Only numbers, in the metres of `great.py`. `front_room.py` makes it in Blender.
"""

import contextlib
import math

import great
import hall
import numpy as np
from hall import TURN, Hall
from heap import Heap, back_to_back, bent, spun, walked

LEFT, _low, RIGHT, WIDE, HIGH = great.ROOMS["hall"]
PASS_LOW, PASS_HIGH = great.ROOMS["passage"][1], great.ROOMS["passage"][4]
OFFICE = great.ROOMS["office"]
UP = math.pi / 2
SOUTH, NORTH, EAST, WEST = (UP, 0, 0), (UP, 0, math.pi), (UP, 0, UP), (UP, 0, -UP)

# How far each thing of the old hall goes: the door with its mat, the box of the tickets, the
# counter with its clock, and the bench.
DOOR_BY, TICKETS_BY, COUNTER_BY, BENCH_BY = 12.0, 9.65, 9.80, 11.20
# The cloakroom looks the other way, from the corner by the office: round what it is turned, and
# how far from there.
COATS_ABOUT, COATS_BY = (8.90, 4.0), (0.0, 0.0)
# The shop is a little shorter, between the door and the wall of the lavatories.
SHOP, SHOP_BY = (6.98, 11.30), 10.80
# Its postcards, by the wall past the lavatories: anywhere else they are before the S.
CARDS = (21.88, 3.35)
# In the passage: how far its bench goes from where the old hall had it, and the poster at its
# end, by its middle along the wall and up it.
PASS_BENCH, POSTER = (0.95, PASS_LOW - 0.34), (6.86, 1.835)
# The S of the floor, before the way to the courtyard and right on its middle.
MEDAL = (20.0, 4.55)
# The settee: its middle, how far its seat gets and how high it is.
SETTEE, SEAT, SEAT_HIGH = (10.75, 4.05), 0.86, 0.445
# The lockers: from where to where along the wall of the office, how many and how big each is.
LOCKERS, COLUMNS, ROWS = (4.30, 5.50), 3, 4
LOCKER_LOW, LOCKER_TALL, LOCKER_DEEP = 0.14, 0.405, 0.44
# Which of them have no key, because somebody took it, and which was left open.
TAKEN, OPEN = {(0, 2), (2, 0), (1, 3)}, (1, 1)
# The list of the rooms: the middle of its frame, and how wide and tall it is.
LIST, LIST_WIDE, LIST_TALL = (7.02, WIDE, 1.91), 1.50, 1.20
ROOMS = (
    ("PLANTA BAJA", "GROUND FLOOR", None),
    ("LAS VÁLVULAS", "THE VALVES", "1"),
    ("LAS CINTAS", "THE TAPES", "2"),
    ("LA S", "THE S", None),
    ("LOS SERVIDORES", "THE SERVERS", "7"),
    ("PLANTA ALTA", "FIRST FLOOR", None),
    ("UNIX Y C", "UNIX AND C", "3"),
    ("GNU", "GNU", "4"),
    ("HELSINKI, 1991", "HELSINKI, 1991", "5"),
    ("DISTRIBUCIONES", "DISTRIBUTIONS", "6"),
)
# The keys of the office: how many rows of hooks and how many in each. The fourth isn't there:
# see what is asked on the board.
HOOKS, LOST = (4, 7), 4
CABINET = (1.52, OFFICE[3], 1.62)


@contextlib.contextmanager
def as_if(**those):
    """With some of the measures of the old hall changed: what it makes meanwhile has them."""
    before = {name: getattr(hall, name) for name in those}
    for name, value in those.items():
        setattr(hall, name, value)
    try:
        yield
    finally:
        for name, value in before.items():
            setattr(hall, name, value)


class Front(Hall):
    def __init__(self, seed=1957):
        self.heap, self.rng = Heap(long=3.0, along=0), np.random.default_rng(seed)
        self.words = []
        # What goes round: what it is, round where and how fast, in radians a second.
        self.turning = []
        self.floor()
        self.walls()
        self.brought(self.street_door, by=(DOOR_BY, 0.0))
        self.brought(self.tickets, by=(TICKETS_BY, 0.0))
        self.brought(self.counter, by=(COUNTER_BY, 0.0))
        # Of all the lamps of the hall, the one somebody forgot: the green one of the counter,
        # over the museum in small. Its tube is under its shade.
        x, y = 5.60 - 1.02 + COUNTER_BY, 7.35 - 1.12
        self.heap.pipe("front tube", [(x - 0.105, y, 1.404), (x + 0.105, y, 1.404)], 0.0105, 14, shut=True)  # fmt: skip
        # A little before its foot: right over it, that shone as another tube.
        self.heap.light("desk", x, y - 0.045, 1.386)
        self.brought(self.cloakroom, by=COATS_BY, turn=math.pi, about=COATS_ABOUT)
        with as_if(SHOP=SHOP):
            self.brought(self.shop, by=(SHOP_BY, 0.0))
        Hall.postcards(self, *CARDS)
        self.rest()
        self.signs()
        self.lockers()
        self.settee()
        self.rooms()
        self.office()

    def brought(self, make, by, turn=0.0, about=(0.0, 0.0)):
        """What `make` makes, where the old hall had it, turned round `about` and as far as `by`."""
        whole, said = self.heap, self.words
        self.heap, self.words = Heap(long=3.0, along=0), []
        make()
        some, those = self.heap, self.words
        self.heap, self.words = whole, said

        def there(points):
            points = np.asarray(points, dtype=np.float64)
            return (spun(points, turn, about) if turn else points) + (*by, 0.0)

        for (mat, _stretch), (verts, faces) in some.parts.items():
            whole.add(mat, there(np.concatenate(verts)), faces)
        for what, *place in some.lights:
            whole.light(what, *there([place])[0])
        for words, size, place, (up, lean, round_it), mat in those:
            said.append((words, size, tuple(there([place])[0]), (up, lean, round_it + turn), mat))

    def hands(self, x, y, z):
        """Those of the clock over the counter, that goes: at three as one gets there, and with
        one for the seconds."""
        heaps = [Heap(long=3.0, along=0) for _ in range(3)]
        for heap, turns, long, wide, out in ((heaps[0], 3 / 12, 0.18, 0.0085, 0.036), (heaps[1], 0.0, 0.27, 0.0055, 0.0375)):  # fmt: skip
            s, c = math.sin(TURN * turns), math.cos(TURN * turns)
            heap.pipe("hall dark", [(x - 0.03 * s, y - out, z - 0.03 * c), (x + long * s, y - out, z + long * c)], [wide, wide * 0.4], 6)  # fmt: skip
        heaps[2].pipe("front rubber", [(x, y - 0.042, z - 0.075), (x, y - 0.042, z + 0.285)], [0.0030, 0.0012], 6)  # fmt: skip
        heaps[2].turned("front rubber", (x, y - 0.0405, z), [(0.0105, 0.0), (0.0095, 0.0035), (0.0, 0.0040)], 20, "-y")  # fmt: skip
        for heap, lasts in zip(heaps, (43200, 3600, 60)):
            for verts, _faces in heap.parts.values():
                verts[:] = [np.asarray(some) + (COUNTER_BY, 0.0, 0.0) for some in verts]
            self.turning.append((heap, (x + COUNTER_BY, y, z), TURN / lasts))

    def postcards(self, x, y):
        """The shop puts them by the lavatories, where here there is no room: see `CARDS`."""

    # -- all round ----------------------------------------------------------------------

    def floor(self):
        """The squares of the hall and of the passage go on without a cut from one to the other;
        and the ring with the S."""
        heap, rng = self.heap, self.rng
        wide, long = (RIGHT - LEFT) / 35, WIDE / 17
        # What they are laid on: through their joints one saw the sky.
        for low, up in (((LEFT, 0.0), (RIGHT, WIDE)), ((0.0, PASS_LOW), (LEFT, WIDE))):
            heap.box("front bed", (*low, -0.030), (*up, -0.012))
        for i in range(-13, 35):
            for k in range(17):
                x, y = LEFT + i * wide, k * long
                if i < 0 and y + long / 2 < PASS_LOW:
                    continue
                left, low = max(x, 0.0), y if i >= 0 else max(y, PASS_LOW)
                if x + wide - left < 0.02:
                    continue
                mat = "hall black marble" if (i + k) % 2 else "hall cream marble"
                heap.stone(mat, (left + x + wide) / 2, (low + y + long) / 2, x + wide - left - 0.0016, y + long - low - 0.0016, rng.normal(0, 0.0003), 0.012, 0.0014)  # fmt: skip
        with as_if(MEDAL=MEDAL, LONG=0.0):
            Hall.floor(self)

    def walls(self):
        """Each of the hall, of the passage and of what is over the way from one to the other."""
        heap = self.heap
        a, b, top = great.STREET[2:]
        self.wall((LEFT, 0), (1, 0), RIGHT - LEFT, (0, 1), ((a - LEFT, b - LEFT, top),))
        a, b, top = great.BATHS[2:]
        self.wall((RIGHT, 0), (0, 1), WIDE, (-1, 0), ((a, b, top),))
        a, b, top = great.COURTYARD[2:]
        self.wall((RIGHT, WIDE), (-1, 0), RIGHT - LEFT, (0, -1), ((RIGHT - b, RIGHT - a, top),))
        self.through((a, b, top), WIDE, WIDE + great.THICK)
        # That of the office, with the way to the passage and the hatch of the guard.
        way, (c, d, sill, head) = WIDE - PASS_LOW, great.HATCH[2:]
        self.wall((LEFT, WIDE), (0, -1), WIDE, (1, 0), ((0.0, way, PASS_HIGH),), ((WIDE - d, WIDE - c, sill, head),))  # fmt: skip
        self.hatch(c, d, sill, head)
        with as_if(HIGH=PASS_HIGH):
            a, b, top = great.OFFICE[2:]
            self.wall((0, PASS_LOW), (1, 0), LEFT, (0, 1), ((a, b, top),))
            self.wall((0, WIDE), (0, -1), way, (1, 0))
            a, b, top = great.VALVES[2:]
            self.wall((LEFT, WIDE), (-1, 0), LEFT, (0, -1), ((LEFT - b, LEFT - a, top),))
            self.through((a, b, top), WIDE, WIDE + great.THICK)
        # The two cornices of the passage end where the hall begins: shut, or one sees that they are
        # hollow.
        curve = [(0.0, 0.26), (0.022, 0.255), (0.026, 0.225), (0.050, 0.210), (0.075, 0.165), (0.130, 0.080), (0.175, 0.055), (0.185, 0.020), (0.210, 0.0)]  # fmt: skip
        for y, way in ((WIDE, -1), (PASS_LOW, 1)):
            end = [(LEFT, y, PASS_HIGH), *((LEFT, y + way * w, PASS_HIGH - v) for w, v in curve)]
            faces = [(0, k, k + 1) if way > 0 else (0, k + 1, k) for k in range(1, len(end) - 1)]
            heap.add("hall plaster", end, faces)
        # The corner where the two meet, and the end of what is over the way.
        heap.block("hall walnut", (LEFT - 0.036, PASS_LOW - 0.036, 0.0), (LEFT + 0.036, PASS_LOW + 0.036, PASS_HIGH), 0.006)  # fmt: skip
        for (x0, x1, y0, y1), z in (((LEFT, RIGHT, 0.0, WIDE), HIGH), ((0.0, LEFT, PASS_LOW, WIDE), PASS_HIGH)):  # fmt: skip
            many = max(int((x1 - x0) / 0.4), 2), max(int((y1 - y0) / 0.4), 2)
            grid = [[(x, y, z) for x in np.linspace(x0, x1, many[0] + 1)] for y in np.linspace(y0, y1, many[1] + 1)]  # fmt: skip
            heap.sheet("hall plaster", grid, turned=True)
        self.lamp(*MEDAL)
        self.lamp(*SETTEE)
        # Of the one over the settee, two bulbs are left on all night, for whoever goes round to
        # see where they step.
        for k in (2, 4):
            a = TURN * k / 6 + 0.26
            x, y = SETTEE[0] + 0.50 * math.cos(a), SETTEE[1] + 0.50 * math.sin(a)
            # Its shade, lit from inside: a hair over the one that is off.
            glow = [(0.0, 2.997), (0.0205, 2.9985), (0.0415, 3.0085), (0.0768, 3.0485), (0.0998, 3.1095), (0.1078, 3.1815)]  # fmt: skip
            heap.turned("front glow", (x, y, 0.0), glow, 32)
            heap.light("night", x, y, 2.93)

    def through(self, hole, near, far, mat="hall walnut"):
        """What a wall along x is lined with where a door goes through it, and its threshold."""
        (a, b, top), heap = hole, self.heap
        for x0, x1 in ((a - 0.004, a + 0.024), (b - 0.024, b + 0.004)):
            heap.block(mat, (x0, near - 0.012, 0.0), (x1, far, top), 0.003)
        heap.block(
            mat, (a + 0.024, near - 0.012, top - 0.024), (b - 0.024, far, top + 0.004), 0.003
        )
        heap.block("hall black marble", (a + 0.024, near, -0.015), (b - 0.024, far, 0.004), 0.002)

    def lamp(self, x, y):
        """One of the two of the ceiling: of the old hall, that had only one, and as dark."""
        with as_if(MEDAL=(x, y)):
            self.chandelier()

    def model(self, x, y, z):
        """The museum in small on the counter, out of its own plan: whoever comes in has the
        street at their back, and so has it."""
        # No deeper than the counter: any bigger, and it would stick out behind it.
        # And a hair over its marble, a little back from its edge.
        heap, small, y, z = self.heap, 1 / 90, y + 0.034, z + 0.0012
        wide, deep = 44.36 * small, 37.72 * small
        for grow, low, high, mat, soft in ((0.020, 0.0, 0.022, "hall walnut", 0.004), (0.010, 0.022, 0.0268, "hall felt", 0.0)):  # fmt: skip
            one = (x - wide / 2 - grow, y - deep / 2 - grow, z + low)
            other = (x + wide / 2 + grow, y + deep / 2 + grow, z + high)
            heap.block(mat, one, other, soft) if soft else heap.box(mat, one, other)

        def there(px, py):
            return x + (px - 22.06) * small, y + (py - 18.74) * small

        half = great.THICK / 2
        for axis, across, start, end, high, holes in great.WALLS:
            pieces, here = [], start
            for low, top, sill, head in sorted(holes):
                pieces += [(here, low, 0.0, high), (low, top, 0.0, sill), (low, top, head, high)]
                here = top
            pieces.append((here, end, 0.0, high))
            for a, b, low, top in pieces:
                if b - a < 0.02 or top - low < 0.02:
                    continue
                one, other = ((a, across - half), (b, across + half)) if axis == "x" else ((across - half, a), (across + half, b))  # fmt: skip
                heap.box("hall pale wood", (*there(*one), z + 0.0268 + low * small), (*there(*other), z + 0.0268 + top * small))  # fmt: skip
        u, v = there(*great.LAST_CASE)
        rim = 3.62 * small
        heap.turned("hall cream marble", (u, v, z + 0.0268), [(rim, 0.0), (rim, 0.007), (rim - 0.005, 0.007), (rim - 0.005, 0.002), (0.009, 0.002), (0.009, 0.022), (0.018, 0.025), (0.0, 0.027)], 36)  # fmt: skip
        heap.turned("hall lit valve", (u, v, z + 0.053), [(0.008, 0.0), (0.010, 0.005), (0.010, 0.022), (0.005, 0.029), (0.0, 0.031)], 20)  # fmt: skip

    def rest(self):
        """The bench, by the door; the posts with their rope before the tickets; and the clock
        over the counter: each where what it goes with is."""
        by = {"bench": BENCH_BY, "posts": TICKETS_BY, "clock": COUNTER_BY}
        for name, far in by.items():
            self.brought(getattr(self, name), by=(far, 0.0))
        # And another bench in the passage, before what is seen at its end.
        self.brought(self.bench, by=PASS_BENCH)
        self.poster()

    def poster(self):
        """At the end of the passage and with its own lamp on: a valve, as wide as a door, that
        says what is behind the next one. It is what there is to walk to from the hall."""
        heap, (y, z), big = self.heap, POSTER, 0.80
        wide, tall = 0.98 * big, 1.36 * big
        half, high = wide / 2, tall / 2
        for v0, v1, z0, z1 in ((-half - 0.050, half + 0.050, high, high + 0.050), (-half - 0.050, half + 0.050, -high - 0.050, -high), (-half - 0.050, -half, -high, high), (half, half + 0.050, -high, high)):  # fmt: skip
            heap.block("hall walnut", (0.002, y + v0, z + z0), (0.038, y + v1, z + z1), 0.008)
        heap.box("front green cloth", (0.002, y - half, z - high), (0.010, y + half, z + high))
        heap.box("hall pane", (0.0235, y - half, z - high), (0.0255, y + half, z + high))
        # From here on, across and up from its middle, as it is seen: `y` goes to one's right.
        # What is drawn is a little under its middle, for its name to be over it.
        there = lambda u, v, w=0.0112: (w, y + u * big, z + (v - 0.055) * big)  # noqa: E731

        def line(points, much, mat="hall cream paper", over=0.0):
            """As if drawn with a brush: a strip as wide as `much`, and `over` what is already
            there."""
            points = [np.array(p, dtype=np.float64) for p in points]
            left, right = [], []
            for n, here in enumerate(points):
                way = points[min(n + 1, len(points) - 1)] - points[max(n - 1, 0)]
                way /= np.linalg.norm(way)
                across = np.array((-way[1], way[0])) * much / 2
                left.append(there(*(here + across), 0.0112 + over))
                right.append(there(*(here - across), 0.0112 + over))
            heap.sheet(mat, [left, right], turned=True)

        # Its glass, its plate with the grid round the filament, its foot and its pins.
        glass = [(0.150, -0.260), (0.205, -0.180), (0.215, 0.050), (0.205, 0.230), (0.150, 0.350), (0.070, 0.410), (0.030, 0.440), (0.022, 0.480), (0.0, 0.492)]  # fmt: skip
        smooth = []
        ends = [glass[0], *glass, glass[-1]]
        for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:]):
            for t in np.linspace(0, 1, 10, endpoint=False):
                smooth.append(tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t**3) for p, q, r, s in zip(a, b, c, d)))  # fmt: skip
        for side in (-1, 1):
            line([(side * u, v) for u, v in smooth][::side], 0.0110)
            line([(side * 0.118, -0.150), (side * 0.118, 0.205)][::side], 0.0200)
            line([(side * 0.100, -0.262), (side * 0.100, -0.150)][::side], 0.0070)
            line([(side * 0.040, -0.262), (side * 0.040, -0.180), (side * 0.020, -0.150)][:: side], 0.0060)  # fmt: skip
        for n in range(17):
            line([(-0.072, -0.140 + n * 0.0205), (0.072, -0.132 + n * 0.0205)], 0.0042)
        line([(0.020 * math.sin(n * 1.05), -0.150 + n * 0.0082) for n in range(45)], 0.0085, "hall lit valve", 0.0008)  # fmt: skip
        for low, up, u in ((-0.300, -0.262, 0.172), (-0.392, -0.304, 0.160)):
            heap.sheet("hall cream paper", [[there(u, low), there(u, up)], [there(-u, low), there(-u, up)]])  # fmt: skip
        for u in (-0.112, -0.038, 0.038, 0.112):
            line([(u, -0.392), (u, -0.440)], 0.0160)
        for words, size, up, mat in (("DE LA VÁLVULA", 0.086, 0.640, "hall cream paper"), ("AL CHIP", 0.086, 0.552, "hall cream paper"), ("FROM THE VALVE TO THE CHIP", 0.0420, -0.510, "hall cream paper"), ("Empieza en la sala 1  ·  Starts in room 1", 0.0290, -0.572, "front dim")):  # fmt: skip
            self.words.append((words, size * big, there(0.0, up, 0.0114), EAST, mat))
        self.over_it(lambda out, v, up: (out, y + v, up), z + high + 0.175, 0.30, ("x", "y", "-y"))
        heap.light("picture", 0.196, y, z + high + 0.149)

    def over_it(self, there, top, half, ways):
        """The lamp of what hangs on a wall: a bar on two bent arms, and its shade that looks down
        and at the wall. `there`, where something is that is so far out of it, along it and up;
        `half`, how long it is to each side; and `ways`, what is out of the wall, along it and
        back."""
        heap, (out, along, back) = self.heap, ways
        for v in (-half * 2 / 3, half * 2 / 3):
            arm = [there(0.0, v, top - 0.075), there(0.060, v, top - 0.070), there(0.150, v, top - 0.030), there(0.205, v, top + 0.012)]  # fmt: skip
            heap.pipe("hall brass", arm, 0.0065, 12)
            heap.turned("hall brass", there(0.0, v, top - 0.075), [(0.024, 0.0), (0.022, 0.006), (0.0, 0.010)], 28, out)  # fmt: skip
        turned = np.linspace(-0.55, math.pi - 0.15, 15)
        shade = [[there(0.205 + 0.036 * math.cos(a), v, top + 0.036 * math.sin(a)) for v in np.linspace(-half, half, 7)] for a in turned]  # fmt: skip
        heap.cloth("hall brass", shade, "hall opal", 0.0016)
        for v in (-half, half):
            heap.turned("hall brass", there(0.205, v, top), [(0.0365, 0.0), (0.0, 0.0012)], 28, along if v > 0 else back)  # fmt: skip
        long = half - 0.03
        heap.pipe("front tube", [there(0.202, -long, top - 0.004), there(0.202, long, top - 0.004)], 0.0105, 14, shut=True)  # fmt: skip

    def signs(self):
        """What the old hall says over each thing, where each is now; and the way to each room."""
        x = 1.50 + TICKETS_BY
        self.words += [
            ("TAQUILLA · TICKETS", 0.105, (x, 6.35 - 0.0415, 2.46), SOUTH, "hall gilt"),
            ("ABRIMOS A LAS DIEZ", 0.034, (x, 6.35 + 0.0405, 1.92), SOUTH, "hall ivory"),
            ("WE OPEN AT TEN", 0.028, (x, 6.35 + 0.0405, 1.87), SOUTH, "hall ivory"),
            ("GUARDARROPA · CLOAKROOM", 0.090, (2 * COATS_ABOUT[0] - 10.17, 2.70 + 0.0175, 2.55), NORTH, "hall gilt"),
            ("RECUERDOS · GIFT SHOP", 0.120, ((SHOP[0] + SHOP[1]) / 2 + SHOP_BY, 1.55 + 0.0315, 2.71), NORTH, "hall gilt"),
        ]  # fmt: skip
        # Enamel, white on blue, as those of a street: over the way to the valves, over that of
        # the lavatories and over the door only the guard goes through.
        a, b, top = great.VALVES[2:]
        self.enamel(((a + b) / 2, WIDE - 0.004, top + 0.235), (0, -1), 1.06, 0.20, (("1 · LAS VÁLVULAS", 0.070, 0.026), ("THE VALVES", 0.038, -0.062)))  # fmt: skip
        a, b, top = great.BATHS[2:]
        self.enamel((RIGHT - 0.004, (a + b) / 2, top + 0.245), (-1, 0), 0.62, 0.20, (("BAÑOS", 0.070, 0.026), ("LAVATORIES", 0.038, -0.062)))  # fmt: skip
        # Over it, as the others: the door is open, and where it would be shut there is only air.
        a, b, top = great.OFFICE[2:]
        self.enamel(((a + b) / 2, PASS_LOW + 0.004, top + 0.235), (0, 1), 0.62, 0.20, (("PRIVADO", 0.070, 0.026), ("STAFF ONLY", 0.038, -0.062)))  # fmt: skip

    def enamel(self, at, out, wide, tall, lines):
        """A plate of enamel on what looks at `out`: a hair domed, with its white edge and a
        screw at each end."""
        heap, (x, y, z), (p, q) = self.heap, at, out
        along = (-q, p)

        def there(u, v, w):
            return x + along[0] * u + p * w, y + along[1] * u + q * w, z + v

        for grow, lift, mat in ((0.0, 0.0, "hall ivory"), (-0.011, 0.0008, "front enamel")):
            half, high = wide / 2 + grow, tall / 2 + grow
            grid = []
            for v in np.linspace(-1, 1, 9):
                row = []
                for u in np.linspace(-1, 1, 25):
                    # Of the plate and not of each colour: they would go through one another.
                    p4, q4 = (u * half / wide * 2) ** 4, (v * high / tall * 2) ** 4
                    dome = 0.0055 * (1 - p4) * (1 - q4)
                    row.append(there(u * half, v * high, 0.004 + lift + dome))
                grid.append(row)
            heap.sheet(mat, grid)
        rim = [there(u * wide / 2, v * tall / 2, 0.0025) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]  # fmt: skip
        heap.pipe("hall ivory", rim, 0.0022, 6)
        way = {(0, -1): "-y", (0, 1): "y", (-1, 0): "-x", (1, 0): "x"}[out]
        for u in (-wide / 2 + 0.024, wide / 2 - 0.024):
            heap.turned("hall brass", there(u, 0.0, 0.0065), [(0.0062, 0.0), (0.0058, 0.0016), (0.0, 0.0026)], 14, way)  # fmt: skip
        turn = {(0, -1): SOUTH, (0, 1): NORTH, (-1, 0): WEST, (1, 0): EAST}[out]
        for words, size, up in lines:
            self.words.append((words, size, there(0.0, up, 0.0112), turn, "hall ivory"))

    # -- the lockers ----------------------------------------------------------------------------

    def lockers(self):
        """For what one doesn't carry round a museum: twelve doors of grey green, each with its
        number, its lock and its key on a band. A coin opens one and comes back with its key."""
        heap, (y0, y1) = self.heap, LOCKERS
        front, top = LEFT + LOCKER_DEEP, LOCKER_LOW + ROWS * LOCKER_TALL
        wide = (y1 - y0) / COLUMNS
        heap.block("hall walnut", (LEFT, y0 - 0.03, 0.0), (front - 0.02, y1 + 0.03, LOCKER_LOW - 0.012), 0.005)  # fmt: skip
        heap.block("hall walnut", (LEFT, y0 - 0.045, top), (front + 0.022, y1 + 0.045, top + 0.034), 0.008)  # fmt: skip
        for y in (y0 - 0.028, y1):
            heap.block("hall walnut", (LEFT, y, LOCKER_LOW - 0.012), (front, y + 0.028, top), 0.004)
        for k in range(COLUMNS + 1):
            y = y0 + k * wide
            low, high = max(y - 0.009, y0), min(y + 0.009, y1)
            heap.box("front steel", (LEFT + 0.004, low, LOCKER_LOW), (front - 0.003, high, top))
        for k in range(ROWS + 1):
            z = LOCKER_LOW + k * LOCKER_TALL
            for n in range(COLUMNS):
                a = y0 + n * wide + 0.009
                heap.box("front steel", (LEFT + 0.004, a, max(z - 0.008, LOCKER_LOW)), (front - 0.004, a + wide - 0.018, min(z + 0.008, top)))  # fmt: skip
        # Before the panels of the wall, that come out further than its plaster.
        heap.box("front inside", (LEFT + 0.036, y0, LOCKER_LOW), (LEFT + 0.040, y1, top))
        for n in range(COLUMNS):
            for k in range(ROWS):
                self.locker(
                    front, y0 + (n + 0.5) * wide, LOCKER_LOW + k * LOCKER_TALL, wide, (n, k)
                )
        # What they are, over them, and how they go.
        middle = (y0 + y1) / 2
        self.enamel((LEFT + 0.004, middle, 2.10), (1, 0), 0.86, 0.20, (("CONSIGNA", 0.070, 0.026), ("LOCKERS", 0.038, -0.062)))  # fmt: skip

    def locker(self, x, y, z, wide, which):
        """One door, that turns on its left: pressed, with three slits to breathe by."""
        heap, number = Heap(long=3.0, along=0), which[0] * ROWS + (ROWS - which[1])
        half, tall = wide / 2 - 0.013, LOCKER_TALL - 0.024
        low, taken = z + 0.012, which in TAKEN
        # The sheet of the door: its edge, a step, and its face a little out.
        rings = ((half, 0.0, -0.016), (half, 0.0, 0.0), (half - 0.030, 0.030, 0.0), (half - 0.036, 0.036, 0.0045))  # fmt: skip
        grid = [[(x + out, y + s * h, low + (tall - i if t > 0 else i)) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))] for h, i, out in rings]  # fmt: skip
        heap.sheet("front green", grid, turned=True)
        h, i, out = rings[-1]
        heap.add("front green", [(x + out, y + s * h, low + (tall - i if t > 0 else i)) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 1, 2, 3)])  # fmt: skip
        heap.box("front green", (x - 0.0165, y - half, low), (x - 0.0155, y + half, low + tall))
        for k in range(3):
            up = low + tall - 0.062 - k * 0.020
            lip = [[(x + 0.0046 + 0.0072 * math.sin(math.pi * t), v, up + 0.0085 - 0.013 * t) for v in np.linspace(y - 0.066, y + 0.066, 9)] for t in np.linspace(0, 1, 6)]  # fmt: skip
            heap.sheet("front green", lip)
            heap.box("front inside", (x + 0.0044, y - 0.066, up - 0.0075), (x + 0.0049, y + 0.066, up - 0.0045))  # fmt: skip
        # Its number, on an oval of brass, and its lock.
        plate = [(0.0, 0.0020), (0.0225, 0.0020), (0.0245, 0.0012), (0.0250, 0.0)]
        up = low + tall * 0.50
        heap.turned("hall brass", (x + 0.0045, y, up), plate, 36, "x")
        # Enamelled in white: of brass all of it, in the dark it was a hole in the door.
        heap.turned("hall ivory", (x + 0.0065, y, up), [(0.0205, 0.0), (0.0200, 0.0007), (0.0, 0.0010)], 36, "x")  # fmt: skip
        self.words_of_door = [(str(number), 0.026, (x + 0.0077, y, up), EAST, "hall ink")]
        lock = (x + 0.0045, y + half - 0.062, low + tall * 0.28)
        heap.turned("hall steel", lock, [(0.0145, 0.0), (0.0145, 0.0035), (0.0115, 0.0060), (0.0100, 0.0060), (0.0100, 0.0045), (0.0, 0.0045)], 28, "x")  # fmt: skip
        if taken:
            heap.box("hall dark", (lock[0] + 0.0044, lock[1] - 0.0009, lock[2] - 0.0042), (lock[0] + 0.0049, lock[1] + 0.0009, lock[2] + 0.0042))  # fmt: skip
        else:
            self.key(heap, lock)
        for up in (0.075, tall - 0.075):
            heap.pipe("hall steel", [(x + 0.002, y - half - 0.004, low + up - 0.022), (x + 0.002, y - half - 0.004, low + up + 0.022)], 0.0042, 10, shut=True)  # fmt: skip
        turn = math.radians(-104) if which == OPEN else 0.0
        about = (x - 0.008, y - half)
        for (mat, _stretch), (verts, faces) in heap.parts.items():
            points = np.concatenate(verts)
            self.heap.add(mat, spun(points, turn, about) if turn else points, faces)
        for words, size, place, (up, lean, round_it), mat in self.words_of_door:
            place = spun(np.array([place]), turn, about)[0] if turn else place
            self.words.append((words, size, tuple(place), (up, lean, round_it + turn), mat))
        if which == OPEN:
            self.scarf(x, y, low, half)

    def key(self, heap, lock):
        """In its lock, with its number on a tag and the band one wears round the wrist."""
        x, y, z = lock
        heap.pipe("hall steel", [(x + 0.004, y, z), (x + 0.018, y, z)], 0.0022, 8)
        bow = [(x + 0.029 + 0.0115 * math.cos(a), y, z + 0.0115 * math.sin(a)) for a in np.linspace(math.pi, -math.pi, 25)]  # fmt: skip
        heap.pipe("hall steel", bow, 0.0019, 8)
        sway = float(self.rng.normal(0, 0.006))
        band = []
        for a in np.linspace(0, TURN, 41):
            drop = 0.052 * (1 - math.cos(a))
            band.append((x + 0.036 + 0.004 * math.sin(a), y + 0.027 * math.sin(a) + sway * drop * 8, z - 0.010 - drop))  # fmt: skip
        heap.pipe("front rubber", band, 0.0030, 8)

    def scarf(self, x, y, low, half):
        """Somebody's, of wool in two colours, that hangs out of the one that was left open."""
        heap, rng = self.heap, np.random.default_rng(74)
        way = [(x - 0.30, low + 0.052), (x - 0.18, low + 0.060), (x - 0.06, low + 0.046), (x + 0.004, low + 0.030), (x + 0.024, low - 0.010), (x + 0.028, low - 0.110), (x + 0.026, low - 0.230), (x + 0.030, low - 0.330)]  # fmt: skip
        ends = [way[0], *way, way[-1]]
        points = []
        for p, q, r, s in zip(ends, ends[1:], ends[2:], ends[3:]):
            for t in np.linspace(0, 1, 12, endpoint=False):
                points.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3) for a, b, c, d in zip(p, q, r, s)))  # fmt: skip
        middle, wide = y - 0.02, half * 0.62
        folds = rng.uniform(0, TURN, 3)
        grid = []
        for n, (px, pz) in enumerate(points):
            share = n / (len(points) - 1)
            row = []
            for u in np.linspace(-1, 1, 33):
                fold = 0.0085 * math.sin(u * 7 + folds[0] + share * 2.2) + 0.005 * math.sin(u * 13 + folds[1])  # fmt: skip
                lying = min(max((0.45 - share) / 0.15, 0.0), 1.0)
                row.append((px + fold * (1 - lying), middle + u * wide * (0.86 + 0.14 * share), pz + abs(fold) * 1.6 * lying))  # fmt: skip
            grid.append(row)
        each = 8
        for n in range(0, len(grid) - 1, each):
            mat = "hall rose cloth" if n // each % 2 else "hall cream cloth"
            heap.cloth(mat, grid[n : n + each + 1], thick=0.0050)
        for k, (px, py, pz) in enumerate(grid[-1]):
            swing = float(rng.normal(0, 0.004))
            heap.pipe("hall rose cloth" if k % 2 else "hall cream cloth", [(px, py, pz + 0.003), (px + swing, py + swing, pz - 0.024), (px + swing * 1.4, py + swing * 0.6, pz - 0.046)], [0.0026, 0.0022, 0.0010], 6)  # fmt: skip

    # -- the settee -------------------------------------------------------------------------------

    def settee(self):
        """Round, for one to sit looking at any side of the hall, as those of the old museums:
        eight cushions of leather, a back with its buttons and a vase of brass on top."""
        heap, (x, y) = self.heap, SETTEE
        foot = [(0.0, 0.0), (SEAT - 0.115, 0.0), (SEAT - 0.115, 0.012), (SEAT - 0.095, 0.020), (SEAT - 0.095, 0.082), (SEAT - 0.080, 0.092), (SEAT - 0.080, 0.110)]  # fmt: skip
        heap.turned("hall walnut", (x, y, 0.0), foot[1:], 96)
        # Its skirt of leather, nailed along its foot.
        skirt = []
        for z, r in ((0.110, SEAT - 0.076), (0.125, SEAT - 0.062), (0.200, SEAT - 0.048), (0.300, SEAT - 0.044), (0.350, SEAT - 0.050)):  # fmt: skip
            skirt.append([(x + r * math.cos(a), y + r * math.sin(a), z) for a in np.linspace(0, TURN, 145)])  # fmt: skip
        heap.sheet("front leather", skirt)
        for k in range(150):
            a = TURN * k / 150
            r = SEAT - 0.0665
            self.nail(x + r * math.cos(a), y + r * math.sin(a), 0.121, a)
        for k in range(8):
            self.cushion(TURN * k / 8, TURN / 8)
        self.back()
        crown = [(0.0, 0.0), (0.292, 0.0), (0.304, 0.006), (0.306, 0.020), (0.294, 0.032), (0.262, 0.040), (0.0, 0.044)]  # fmt: skip
        heap.turned("hall walnut", (x, y, 1.075), crown[1:], 80)
        vase = [(0.105, 0.0), (0.105, 0.012), (0.060, 0.026), (0.038, 0.050), (0.048, 0.066), (0.110, 0.110), (0.150, 0.180), (0.158, 0.250), (0.132, 0.310), (0.112, 0.335), (0.126, 0.356), (0.146, 0.364), (0.140, 0.368), (0.110, 0.352), (0.100, 0.330), (0.0, 0.322)]  # fmt: skip
        heap.turned("hall brass", (x, y, 1.117), vase, 64)
        heap.turned("front earth", (x, y, 1.117), [(0.108, 0.338), (0.0, 0.344)], 40)
        self.leaves(x, y, 1.455)
        self.leaflet(x + 0.62 * math.cos(-1.15), y + 0.62 * math.sin(-1.15), SEAT_HIGH + 0.012, 0.7)

    def leaves(self, x, y, z):
        """An aspidistra, that lives with hardly any light and forgives whoever forgets it: broad
        leaves on their stalks, that bend under their own weight, and two that have dried."""
        heap, rng = self.heap, np.random.default_rng(1912)
        for n in range(30):
            a = n * 2.39996 + float(rng.normal(0, 0.18))
            old = n / 29
            long, wide = float(rng.uniform(0.34, 0.50)) * (0.72 + 0.28 * old), float(rng.uniform(0.034, 0.047))  # fmt: skip
            lean, bend = 0.22 + 0.62 * old, 0.9 + 1.2 * old + float(rng.normal(0, 0.15))
            c, s, foot = math.cos(a), math.sin(a), 0.012 + 0.070 * old
            far, up, way, spine = foot, z, lean, []
            steps = 26
            for k in range(steps + 1):
                t = k / steps
                spine.append((far, up, way, t))
                far += math.sin(way) * long / steps
                up += math.cos(way) * long / steps
                way += bend * t / steps * 2
            twist, mat = float(rng.normal(0, 0.35)), "front dry leaf" if n in (24, 28) else "front leaf"  # fmt: skip
            grid = []
            for r, h, way, t in spine:
                # A stalk for a third of the way, and from there a blade with its point.
                blade = max((t - 0.26) / 0.74, 0.0)
                half = (
                    0.0030 + wide * math.sin(math.pi * blade**0.80) ** 0.75 if blade < 1 else 0.0006
                )
                row = []
                for u in np.linspace(-1, 1, 9):
                    fold = 0.32 * abs(u) * half + 0.0016 * math.sin(u * 11) * min(blade * 4, 1.0)
                    ripple = 0.004 * math.sin(t * 17 + n) * u * u * min(blade * 3, 1.0)
                    out, side, lift = r - math.cos(way) * (fold + ripple), u * half, h + math.sin(way) * (fold + ripple)  # fmt: skip
                    turn = twist * blade * u * half * 0.8
                    row.append((x + out * c - side * s, y + out * s + side * c, lift + turn))
                grid.append(row)
            heap.cloth(mat, grid, thick=0.0010)

    def nail(self, x, y, z, a):
        """With a round head of brass, on something round: it looks where that does."""
        c, s, rows = math.cos(a), math.sin(a), ((0.0052, 0.0), (0.0040, 0.0022), (0.0, 0.0030))
        verts, faces = [], []
        for r, out in rows[:2]:
            for k in range(8):
                b = TURN * k / 8
                verts.append((x + c * out - s * r * math.cos(b), y + s * out + c * r * math.cos(b), z + r * math.sin(b)))  # fmt: skip
        verts.append((x + c * rows[2][1], y + s * rows[2][1], z))
        for k in range(8):
            n = (k + 1) % 8
            faces += [(k, n, 8 + n, 8 + k), (8 + k, 8 + n, 16)]
        self.heap.add("hall brass", verts, faces)

    def cushion(self, start, wide):
        """An eighth of the seat: fat in its middle, with a cord along its edges and a little
        sunk where people have sat."""
        heap, (x, y), rng = self.heap, SETTEE, self.rng
        inner, outer, worn = 0.372, SEAT - 0.012, float(rng.uniform(0.004, 0.011))
        rows = []
        for v in np.linspace(0, 1, 30):
            row = []
            for u in np.linspace(0, 1, 26):
                gap = 0.0042 / (inner + (outer - inner) * v)
                a = start + gap + (wide - 2 * gap) * u
                edge = (1 - abs(2 * u - 1) ** 7) * (1 - abs(2 * v - 1) ** 7)
                sat = worn * math.exp(-((u - 0.5) ** 2) / 0.05 - ((v - 0.52) ** 2) / 0.06)
                r = inner + (outer - inner) * v
                row.append((x + r * math.cos(a), y + r * math.sin(a), SEAT_HIGH - 0.052 + 0.060 * max(edge, 0.0) ** 0.42 - sat))  # fmt: skip
            rows.append(row)
        heap.sheet("front leather", rows, turned=True)
        # Its front and its two sides, down to the skirt.
        for line, turned in ((rows[-1], False), ([row[0] for row in rows], False), ([row[-1] for row in rows], True)):  # fmt: skip
            low = [(px, py, 0.345) for px, py, _z in line]
            heap.sheet("front leather", [low, line], turned=turned)
        around_it = [*rows[-1]]
        heap.pipe("front leather", [(px, py, pz + 0.001) for px, py, pz in around_it], 0.0046, 8)
        for side in (0, -1):
            heap.pipe("front leather", [(row[side][0], row[side][1], row[side][2] + 0.001) for row in rows], 0.0040, 7)  # fmt: skip

    def back(self):
        """What one leans on, all round: drawn in by its buttons, in diamonds."""
        heap, (x, y) = self.heap, SETTEE
        low, high, across, up = SEAT_HIGH - 0.03, 1.078, 24, 4
        each = 11
        fine, verts, faces = across * each, [], []

        def there(a, v, out):
            r = 0.386 - 0.092 * v + 0.012 * math.sin(math.pi * v) + out
            return x + r * math.cos(a), y + r * math.sin(a), low + (high - low) * v

        for v in np.linspace(0, 1, up * each + 1):
            for k in range(fine + 1):
                a, p, q = TURN * k / fine, across * k / fine, up * v
                # Between the folds that go from each button to the four beside it.
                one, other = (
                    abs(math.sin(math.pi * (p + q) / 2)),
                    abs(math.sin(math.pi * (p - q) / 2)),
                )
                fat = (one * other) ** 0.36
                ends = min(v / 0.10, (1 - v) / 0.10, 1.0)
                verts.append(there(a, v, 0.034 * fat * ends**0.5 - 0.006))
        # Each square is cut along the fold it is nearest to: across, it would have teeth.
        far = lambda n: abs((n + each) % (2 * each) - each)  # noqa: E731
        for i in range(up * each):
            for k in range(fine):
                a = i * (fine + 1) + k
                b, c, d = a + 1, a + fine + 2, a + fine + 1
                falls = far(k + i + 1) < far(k - i)
                faces += [(a, b, d), (b, c, d)] if falls else [(a, b, c), (a, c, d)]
        heap.add("front leather", verts, faces)
        for row in range(1, up):
            for k in range(across):
                if (k + row) % 2:
                    continue
                a, v = TURN * k / across, row / up
                px, py, pz = there(a, v, -0.004)
                self.button(px, py, pz, a)
        cord = [there(a, 1.0, 0.004) for a in np.linspace(0, TURN, 121)]
        heap.pipe("front leather", cord, 0.0065, 10)

    def button(self, x, y, z, a, mat="front leather"):
        """Round and flat, on something that looks that way."""
        c, s, verts, faces = math.cos(a), math.sin(a), [], []
        rings = ((0.0125, 0.0), (0.0120, 0.0045), (0.0080, 0.0078))
        for r, out in rings:
            for k in range(14):
                b = TURN * k / 14
                verts.append((x + c * out - s * r * math.cos(b), y + s * out + c * r * math.cos(b), z + r * math.sin(b)))  # fmt: skip
        verts.append((x + c * 0.0088, y + s * 0.0088, z))
        for row in range(2):
            for k in range(14):
                n = (k + 1) % 14
                faces.append((row * 14 + k, row * 14 + n, row * 14 + 14 + n, row * 14 + 14 + k))
        faces += [(28 + k, 28 + (k + 1) % 14, 42) for k in range(14)]
        self.heap.add(mat, verts, faces)

    def leaflet(self, x, y, z, turn):
        """What one is given with the ticket, folded in three and left there half open."""
        c, s = math.cos(turn), math.sin(turn)
        fold = [(-0.150, 0.000), (-0.050, 0.004), (-0.049, 0.0045), (0.030, 0.052), (0.0305, 0.0520), (0.124, 0.022)]  # fmt: skip
        grid = [[(x + p * c - v * s, y + p * s + v * c, z + q) for p, q in fold] for v in np.linspace(-0.105, 0.105, 5)]  # fmt: skip
        self.heap.cloth("hall cream paper", grid, thick=0.0006)
        place = lambda p, q: (
            x + (p * 0.9 - 0.100) * c - (q + 0.030) * s,
            y + (p * 0.9 - 0.100) * s + (q + 0.030) * c,
            z + 0.0034,
        )  # noqa: E731
        self.mark("hall green cloth", 0.052, place, 0.5, 5)
        for words, size, down in (("MUSEO", 0.0150, -0.030), ("Planta baja y alta", 0.0072, -0.048), ("Ground floor and upstairs", 0.0060, -0.060)):  # fmt: skip
            at = (x - 0.100 * c - down * s, y - 0.100 * s + down * c, z + 0.0036)
            self.words.append((words, size, at, (0.0, 0.0, turn), "hall ink"))

    # -- the list of the rooms -------------------------------------------------------------------------

    def rooms(self):
        """On a board of black felt with grooves, in letters of ivory that one puts by hand. With
        its own lamp, that is on all night, and no glass: the torch shone in it, right where one
        was reading."""
        heap, (x, y, z), wide, tall = self.heap, LIST, LIST_WIDE, LIST_TALL
        half, high = wide / 2, tall / 2
        for u0, u1, v0, v1 in ((-half - 0.055, half + 0.055, high, high + 0.055), (-half - 0.055, half + 0.055, -high - 0.055, -high), (-half - 0.055, -half, -high, high), (half, half + 0.055, -high, high)):  # fmt: skip
            heap.block("hall walnut", (x + u0, y - 0.052, z + v0), (x + u1, y - 0.002, z + v1), 0.009)  # fmt: skip
        heap.block("hall gilt", (x - half, y - 0.040, z + high - 0.006), (x + half, y - 0.018, z + high), 0.001)  # fmt: skip
        many = int(tall / 0.0105)
        grid = []
        for k in range(many):
            foot = z - high + tall * k / many
            for t, deep in ((0.0, 0.0), (0.62, 0.0), (0.70, 0.0032), (0.92, 0.0032)):
                grid.append([(u, y - 0.016 + deep, foot + t * tall / many) for u in np.linspace(x - half, x + half, 3)])  # fmt: skip
        heap.sheet("front felt", grid)
        up = z + high - 0.110
        self.letters("MUSEO DE LA INFORMÁTICA", 0.066, x, up)
        up -= 0.050
        for spanish, english, number in ROOMS:
            head = number is None and spanish != "LA S"
            up -= 0.104 if head else 0.082
            size = 0.036 if head else 0.049
            left = x - half + (0.070 if head else 0.180)
            if number:
                self.letters(number, size, x - half + 0.095, up)
            self.letters(spanish, size, left, up, "LEFT")
            # By the Spanish, for one to go from one to the other without a finger.
            self.letters(english, 0.034, x + 0.14, up, "LEFT", "front dim")
        top = z + high + 0.215
        self.over_it(lambda out, v, up: (x + v, y - out, up), top, 0.44, ("-y", "x", "-x"))
        heap.light("list", x, y - 0.196, top - 0.026)

    def letters(self, words, size, x, up, align="CENTER", mat="hall ivory"):
        self.words.append((words, size, (x, LIST[1] - 0.0172, up), SOUTH, mat, align))

    # -- the office --------------------------------------------------------------------------------------

    def office(self):
        """The guard's: paint up to one's shoulder and lime over it, boards that creak, and
        round the desk, that `grey_museum.py` has, what somebody needs to spend the night."""
        x0, y0, x1, y1, high = OFFICE
        heap = self.heap
        self.boards()
        a, b, top = great.OFFICE[2:]
        c, d, sill, head = great.HATCH[2:]
        e, f, low, over = great.WINDOW[2:]
        self.painted((x0, y0), (1, 0), x1 - x0, (0, 1))
        self.painted((x1, y0), (0, 1), y1 - y0, (-1, 0), ((c, d, sill, head),))
        self.painted((x1, y1), (-1, 0), x1 - x0, (0, -1), ((x1 - b, x1 - a, 0.0, top),))
        self.painted((x0, y1), (0, -1), y1 - y0, (1, 0), ((y1 - f, y1 - e, low, over),))
        grid = [[(x, y, high) for x in np.linspace(x0, x1, 15)] for y in np.linspace(y0, y1, 15)]
        heap.sheet("front lime", grid, turned=True)
        self.door(a, b, top)
        self.window(e, f, low, over)
        self.keys()
        self.coffee_lamp(1.10)
        self.cabinet(0.36, 5.05)
        self.stand(5.22, 1.05)

    def coffee_lamp(self, x):
        """On the wall over the hotplate, of green enamel, on a pipe that bends like a swan's neck.
        It is never put out: without it, whoever comes in sees nothing until they are at the desk."""
        heap, high = self.heap, 2.02
        heap.turned("front green", (x, 0.0, high), [(0.0, 0.0), (0.052, 0.0), (0.054, 0.004), (0.046, 0.012), (0.018, 0.020), (0.012, 0.030), (0.0, 0.030)], 40, "y")  # fmt: skip
        neck = [(x, 0.026, high), (x, 0.090, high + 0.050), (x, 0.190, high + 0.110), (x, 0.290, high + 0.095), (x, 0.330, high + 0.020), (x, 0.332, high - 0.030)]  # fmt: skip
        heap.pipe("front green", bent(neck, 8), 0.0075, 14)
        # Its shade, by both sides, from the collar down.
        shade = [(0.132, -0.150), (0.134, -0.148), (0.120, -0.120), (0.070, -0.074), (0.030, -0.052), (0.028, -0.026), (0.0, -0.022)]  # fmt: skip
        heap.turned("front green", (x, 0.332, high), shade, 56)
        heap.turned("hall ivory", (x, 0.332, high), [(0.0, -0.056), (0.028, -0.056), (0.068, -0.078), (0.118, -0.123), (0.132, -0.150)], 56)  # fmt: skip
        bulb = [(0.0, -0.150), (0.016, -0.146), (0.028, -0.130), (0.030, -0.114), (0.022, -0.090), (0.013, -0.072), (0.013, -0.057)]  # fmt: skip
        heap.turned("front glow", (x, 0.332, high), bulb, 28)
        heap.light("cup", x, 0.332, high - 0.158)

    def boards(self):
        """Of oak, as long as they came, with their nails and the gap time has opened."""
        x0, y0, x1, y1, _high = OFFICE
        heap, rng, wide = self.heap, self.rng, 0.112
        many = round((y1 - y0) / wide)
        wide = (y1 - y0) / many
        heap.box("front bed", (x0, y0, -0.030), (x1, y1, -0.0135))
        for k in range(many):
            x, y = x0 - float(rng.uniform(0.0, 1.6)), y0 + k * wide
            while x < x1:
                long = float(rng.uniform(1.1, 2.3))
                # Their ends go under the skirting, and not as far as the wall: right on it, a
                # corner has the light there is on its other side.
                a, b = max(x, x0 + 0.006), min(x + long, x1 - 0.006)
                if b - a > 0.03:
                    gap, up = float(rng.uniform(0.0008, 0.0026)), float(rng.normal(0, 0.0006))
                    mat = f"front board {int(rng.integers(3))}"
                    heap.stone(mat, (a + b) / 2, y + wide / 2, b - a - 0.0014, wide - gap, up, 0.014, 0.0022)  # fmt: skip
                    for end in (a + 0.022, b - 0.022):
                        for side in (0.26, 0.74):
                            heap.turned("hall steel", (end, y + wide * side, up - 0.0006), [(0.0028, 0.0), (0.0, 0.0004)], -8)  # fmt: skip
                x += long

    def painted(self, start, way, long, out, holes=()):
        """A wall of the office: a skirting, green paint with its line, and lime over it. Its
        holes are cut: from, to, sill and head."""
        heap, high, line = self.heap, OFFICE[4], 1.32
        turned = way[0] * out[1] - way[1] * out[0] > 0

        def on(u, v, w):
            return (start[0] + way[0] * u + out[0] * w, start[1] + way[1] * u + out[1] * w, v)

        def slab(mat, u, v, w, soft):
            one, other = np.array(on(u[0], v[0], w[0])), np.array(on(u[1], v[1], w[1]))
            heap.block(mat, np.minimum(one, other), np.maximum(one, other), soft)

        def patch(mat, u, v):
            if u[1] - u[0] < 0.004 or v[1] - v[0] < 0.004:
                return
            many = max(int((u[1] - u[0]) / 0.30), 1), max(int((v[1] - v[0]) / 0.30), 1)
            grid = [[on(p, q, 0.0) for p in np.linspace(*u, many[0] + 1)] for q in np.linspace(*v, many[1] + 1)]  # fmt: skip
            heap.sheet(mat, grid, turned=turned)

        def column(u, v):
            """Of one stretch of it, from a height to another, in the two colours."""
            patch("front paint", u, (v[0], min(v[1], line)))
            patch("front lime", u, (max(v[0], line), v[1]))

        here = 0.0
        for a, b, sill, head in sorted(holes):
            column((here, a), (0.0, high))
            column((a, b), (0.0, sill))
            column((a, b), (head, high))
            here = b
        column((here, long), (0.0, high))
        doors = [(a, b) for a, b, sill, _head in sorted(holes) if sill <= 0.0]
        edges = [0.0, *(v for a, b in doors for v in (a - 0.09, b + 0.09)), long]
        for a, b in zip(edges[::2], edges[1::2]):
            slab("front skirting", (a, b), (0.0, 0.130), (0.0, 0.018), 0.004)
        edges = [0.0, *(v for a, b, sill, head in sorted(holes) if sill < line < head for v in (a, b)), long]  # fmt: skip
        for a, b in zip(edges[::2], edges[1::2]):
            slab("front skirting", (a, b), (line - 0.006, line + 0.006), (-0.002, 0.0016), 0.0006)

    def door(self, a, b, top):
        """To the passage, and open: the guard has gone out on his round, or is about to."""
        heap, y0, y1 = self.heap, OFFICE[3], PASS_LOW
        for x0, x1 in ((a - 0.075, a + 0.026), (b - 0.026, b + 0.075)):
            heap.block(
                "front skirting", (x0, y0 - 0.018, 0.0), (x1, y0 + 0.004, top + 0.075), 0.004
            )
        heap.block("front skirting", (a + 0.026, y0 - 0.018, top - 0.026), (b - 0.026, y0 + 0.004, top + 0.075), 0.004)  # fmt: skip
        for x0, x1 in ((a - 0.004, a + 0.026), (b - 0.026, b + 0.004)):
            heap.block("front skirting", (x0, y0 + 0.004, 0.0), (x1, y1 + 0.012, top), 0.003)
        heap.block("front skirting", (a + 0.026, y0 + 0.004, top - 0.026), (b - 0.026, y1 + 0.012, top + 0.004), 0.003)  # fmt: skip
        heap.block("hall black marble", (a + 0.026, y0, -0.015), (b - 0.026, y1, 0.004), 0.002)
        # The leaf, of four panels, that turns on its left into the office, back to the wall.
        leaf, wide, deep = Heap(long=3.0, along=0), b - a - 0.058, 0.040
        x, y = a + 0.029, y0 + 0.004
        rails, stiles = ((0.0, 0.22), (0.92, 1.06), (top - 0.15, top - 0.032)), (0.0, wide / 2 - 0.045, wide - 0.09)  # fmt: skip
        for low, high in rails:
            leaf.block("front skirting", (x, y - deep / 2, low + 0.008), (x + wide, y + deep / 2, high), 0.003)  # fmt: skip
        for u in stiles:
            for (_l, low), (high, _h) in zip(rails, rails[1:]):
                leaf.block("front skirting", (x + u, y - deep / 2 + 0.0004, low), (x + u + 0.09, y + deep / 2 - 0.0004, high), 0.003)  # fmt: skip
        for (_l, low), (high, _h) in zip(rails, rails[1:]):
            for u in stiles[:2]:
                left, right = x + u + 0.09, x + u + wide / 2 - 0.045
                leaf.block(
                    "front skirting", (left, y - 0.009, low), (right, y + 0.009, high), 0.001
                )
                leaf.block("front skirting", (left + 0.035, y - 0.015, low + 0.035), (right - 0.035, y + 0.015, high - 0.035), 0.006)  # fmt: skip
        for side in (-1, 1):
            way = "y" if side > 0 else "-y"
            spot = (x + wide - 0.052, y + side * deep / 2, 1.00)
            leaf.turned("hall brass", spot, [(0.027, 0.0), (0.026, 0.004), (0.011, 0.008), (0.010, 0.028), (0.024, 0.040), (0.029, 0.054), (0.024, 0.068), (0.0, 0.073)], 32, way)  # fmt: skip
            leaf.turned("hall brass", (spot[0], spot[1], 0.905), [(0.013, 0.0), (0.012, 0.003), (0.0, 0.004)], 24, way)  # fmt: skip
        # Right back: half open, it was a black board before whoever came in.
        turn, about = math.radians(-128), (x - 0.004, y - deep / 2 - 0.004)
        for (mat, _stretch), (verts, faces) in leaf.parts.items():
            heap.add(mat, spun(np.concatenate(verts), turn, about), faces)

    def hatch(self, a, b, sill, head):
        """By which the guard sees who comes in, and they, that there is a light on: its two
        panes, one slid half over the other, and a shelf at each side."""
        heap, x0, x1 = self.heap, OFFICE[2], LEFT
        for y0, y1 in ((a, a + 0.030), (b - 0.030, b)):
            heap.block("hall walnut", (x0 - 0.022, y0, sill), (x1 + 0.022, y1, head), 0.004)
        heap.block("hall walnut", (x0 - 0.022, a + 0.030, head - 0.030), (x1 + 0.022, b - 0.030, head), 0.004)  # fmt: skip
        heap.block("hall walnut", (x0 - 0.150, a - 0.050, sill - 0.034), (x1 + 0.170, b + 0.050, sill), 0.008)  # fmt: skip
        for x in (x0 - 0.022, x1 - 0.004):
            for y0, y1, z0, z1 in ((a - 0.075, a + 0.004, sill, head + 0.075), (b - 0.004, b + 0.075, sill, head + 0.075), (a + 0.004, b - 0.004, head - 0.004, head + 0.075)):  # fmt: skip
                heap.block("hall walnut", (x, y0, z0), (x + 0.026, y1, z1), 0.004)
        middle, half = (x0 + x1) / 2, (b - a - 0.060) / 2
        for off, y0 in ((-0.016, a + 0.030), (0.016, a + 0.030 + half * 0.42)):
            x, y1 = middle + off, y0 + half + 0.020
            heap.box("hall pane", (x - 0.003, y0 + 0.030, sill + 0.034), (x + 0.003, y1 - 0.030, head - 0.064))  # fmt: skip
            for v0, v1, z0, z1 in ((y0, y0 + 0.030, sill + 0.004, head - 0.032), (y1 - 0.030, y1, sill + 0.004, head - 0.032), (y0 + 0.030, y1 - 0.030, sill + 0.004, sill + 0.034), (y0 + 0.030, y1 - 0.030, head - 0.064, head - 0.032)):  # fmt: skip
                heap.block("hall walnut", (x - 0.013, v0, z0), (x + 0.013, v1, z1), 0.003)
        self.enamel((x1 + 0.024, (a + b) / 2, head + 0.180), (1, 0), 0.78, 0.17, (("INFORMACIÓN", 0.058, 0.020), ("INFORMATION", 0.032, -0.052)))  # fmt: skip

    def window(self, a, b, sill, head):
        """On the street, with its bars outside and its blind half down."""
        heap, x = self.heap, 0.0
        heap.block("front skirting", (x - 0.20, a - 0.05, sill - 0.040), (x + 0.070, b + 0.05, sill), 0.008)  # fmt: skip
        for y0, y1 in ((a, a + 0.022), (b - 0.022, b)):
            heap.block("front skirting", (x - 0.24, y0, sill), (x + 0.004, y1, head), 0.003)
        heap.block("front skirting", (x - 0.24, a + 0.022, head - 0.022), (x + 0.004, b - 0.022, head), 0.003)  # fmt: skip
        middle, out = (a + b) / 2, x - 0.150
        for y0, y1 in ((a + 0.022, middle - 0.002), (middle + 0.002, b - 0.022)):
            for v0, v1, z0, z1 in ((y0, y0 + 0.045, sill, head - 0.022), (y1 - 0.045, y1, sill, head - 0.022), (y0 + 0.045, y1 - 0.045, sill, sill + 0.055), (y0 + 0.045, y1 - 0.045, head - 0.070, head - 0.022), (y0 + 0.045, y1 - 0.045, 1.72, 1.75)):  # fmt: skip
                heap.block("front skirting", (out - 0.020, v0, z0), (out + 0.020, v1, z1), 0.004)
            heap.box("hall pane", (out - 0.002, y0 + 0.045, sill + 0.055), (out + 0.002, y1 - 0.045, head - 0.070))  # fmt: skip
        for k in range(8):
            y = a + 0.075 + k * (b - a - 0.15) / 7
            heap.pipe("hall dark", [(x - 0.225, y, sill), (x - 0.225, y, head - 0.02)], 0.0075, 10)
        slats = []
        for k in range(17):
            z = head - 0.060 - k * 0.026
            slats.append([[(x - 0.095 + p * 0.0125, v, z - p * 0.0085 + 0.0016 * (1 - p * p)) for v in np.linspace(a + 0.030, b - 0.030, 5)] for p in (-1.0, -0.3, 0.3, 1.0)])  # fmt: skip
        for slat in slats:
            heap.cloth("front blind", slat, thick=0.0006)
        for y in (a + 0.18, b - 0.18):
            heap.pipe("hall ivory", [(x - 0.095, y, head - 0.03), (x - 0.095, y, head - 0.50)], 0.0010, 5)  # fmt: skip
        heap.block("front blind", (x - 0.110, a + 0.028, head - 0.520), (x - 0.080, b - 0.028, head - 0.504), 0.003)  # fmt: skip

    def keys(self):
        """The cupboard of the keys, open: a hook to each door of the museum, with its tag."""
        heap, (x, y, z), (rows, each) = self.heap, CABINET, HOOKS
        half, high, deep = 0.36, 0.30, 0.062
        heap.block("front green", (x - half, y - 0.006, z - high), (x + half, y, z + high), 0.001)
        for u0, u1, v0, v1 in ((-half, half, high - 0.004, high), (-half, half, -high, -high + 0.004), (-half, -half + 0.004, -high + 0.004, high - 0.004), (half - 0.004, half, -high + 0.004, high - 0.004)):  # fmt: skip
            heap.box("front green", (x + u0, y - deep, z + v0), (x + u1, y - 0.006, z + v1))
        # Its door, folded back against the wall.
        heap.block("front green", (x - 2 * half - 0.006, y - 0.030, z - high), (x - half - 0.006, y - 0.014, z + high), 0.003)  # fmt: skip
        self.words.append(("LLAVES", 0.034, (x - 1.5 * half - 0.006, y - 0.0312, z + 0.18), SOUTH, "hall ivory"))  # fmt: skip
        self.words.append(("Toda la que sale, vuelve", 0.0165, (x - 1.5 * half - 0.006, y - 0.0312, z + 0.14), SOUTH, "hall ivory"))  # fmt: skip
        for row in range(rows):
            up = z + high - 0.085 - row * 0.138
            heap.block("hall walnut", (x - half + 0.012, y - 0.016, up - 0.012), (x + half - 0.012, y - 0.006, up + 0.012), 0.002)  # fmt: skip
            for k in range(each):
                number, px = row * each + k + 1, x - half + 0.062 + k * (2 * half - 0.124) / (each - 1)  # fmt: skip
                hook = [(px, y - 0.016, up), (px, y - 0.030, up - 0.001), (px, y - 0.037, up + 0.004), (px, y - 0.038, up + 0.011)]  # fmt: skip
                heap.pipe("hall brass", hook, 0.0016, 7)
                # Beside its hook: over it, the hook is before it.
                self.words.append((str(number), 0.0135, (px - 0.0195, y - 0.0164, up), SOUTH, "hall ivory"))  # fmt: skip
                if number != LOST:
                    self.hanging(px, y - 0.0335, up - 0.002, number)

    def hanging(self, x, y, z, number):
        """A key on its hook, with the tag that says which: old ones, with a round bow."""
        heap, rng = self.heap, self.rng
        mat, lean = ("hall steel", "hall brass")[number % 2], float(rng.normal(0, 0.10))
        long, c, s = float(rng.uniform(0.046, 0.062)), math.cos(lean), math.sin(lean)
        there = lambda u, v, w=0.0: (x + u * c + v * s, y + w, z - v * c + u * s)  # noqa: E731
        bow = [there(0.0092 * math.cos(a), 0.0092 - 0.0092 * math.sin(a)) for a in np.linspace(0, TURN, 21)]  # fmt: skip
        heap.pipe(mat, bow, 0.0017, 7)
        heap.pipe(mat, [there(0, 0.018), there(0, 0.018 + long)], 0.0020, 8, shut=True)
        for k in range(2 + number % 2):
            v = 0.018 + long - 0.004 - k * 0.0055
            one, other = (
                there(0.0, v - 0.0018, -0.0010),
                there(0.0105 - 0.002 * k, v + 0.0018, 0.0010),
            )
            low, high = np.minimum(one, other), np.maximum(one, other)
            heap.box(mat, low, high)
        # The tag, on a loop of string, a little to one side.
        side = 0.010 if number % 3 else -0.010
        heap.pipe("hall cream paper", [there(0, 0.016), there(side * 0.6, 0.030, -0.004), there(side, 0.040, -0.005)], 0.0006, 4)  # fmt: skip
        tag = there(side, 0.049, -0.0052)
        heap.turned(("hall cream paper", "hall rose paper", "hall blue paper")[number % 3], tag, [(0.0105, 0.0), (0.0105, 0.0011), (0.0, 0.0011)], 20, "-y")  # fmt: skip

    def cabinet(self, x, y):
        """Four drawers of grey green steel, with their labels: the last didn't shut, that what
        is in it doesn't fit any more."""
        heap, wide, deep, tall = self.heap, 0.47, 0.62, 1.32
        # It looks at +x, from the wall of the street.
        back, front = x - 0.35, x - 0.35 + deep
        y0, y1 = y - wide / 2, y + wide / 2
        heap.block("front steel", (back, y0, 0.030), (front - 0.020, y1, tall), 0.006)
        heap.block("hall dark", (back + 0.02, y0 + 0.02, 0.0), (front - 0.05, y1 - 0.02, 0.030), 0.002)  # fmt: skip
        each, labels = (tall - 0.062) / 4, ("RONDAS", "AVERÍAS", "OBJETOS PERDIDOS", "VARIOS")
        for k, label in enumerate(labels):
            out = 0.115 if k == 3 else 0.0
            low = 0.046 + (3 - k) * each
            high = low + each - 0.010
            heap.block("front steel", (front - 0.019 + out, y0 + 0.012, low), (front + 0.003 + out, y1 - 0.012, high), 0.005)  # fmt: skip
            if out:
                for v in (y0 + 0.020, y1 - 0.024):
                    heap.box("front steel", (front - 0.30, v, low + 0.02), (front - 0.018 + out, v + 0.004, high - 0.070))  # fmt: skip
                self.folders(front - 0.012 + out, (y0 + 0.03, y1 - 0.03), low + 0.015, high)
            z = (low + high) / 2
            grip = [(front + 0.003 + out, y - 0.052, z - 0.050), (front + 0.028 + out, y - 0.046, z - 0.050), (front + 0.028 + out, y + 0.046, z - 0.050), (front + 0.003 + out, y + 0.052, z - 0.050)]  # fmt: skip
            heap.pipe("hall steel", grip, 0.0050, 10, shut=True)
            face = front + 0.003 + out
            heap.block("hall cream paper", (face, y - 0.044, z + 0.012), (face + 0.0008, y + 0.044, z + 0.044), 0.0002)  # fmt: skip
            for z0, z1 in ((z + 0.008, z + 0.013), (z + 0.043, z + 0.048)):
                heap.block("hall steel", (face, y - 0.050, z0), (face + 0.0030, y + 0.050, z1), 0.0010)  # fmt: skip
            self.words.append((label, 0.0125 if len(label) < 10 else 0.0082, (face + 0.0011, y, z + 0.0235), EAST, "hall ink"))  # fmt: skip

    def folders(self, front, across, low, high):
        """What is in the open drawer, seen by its top: folders, each with a tongue, and papers
        that somebody put in crooked."""
        rng, (y0, y1) = np.random.default_rng(1961), across
        for k in range(9):
            x = front - 0.030 - k * 0.0115
            mat = ("hall cream paper", "front manila", "front manila", "hall rose paper")[k % 4]
            top = high + 0.004 + float(rng.uniform(-0.010, 0.006))
            lean = float(rng.normal(0, 0.003))
            grid = [[(x + lean * t, v, low + (top - low) * t) for v in np.linspace(y0, y1, 6)] for t in (0.0, 0.5, 1.0)]  # fmt: skip
            self.heap.cloth(mat, grid, thick=0.0016)
            tongue = y0 + 0.03 + (k * 0.083) % (y1 - y0 - 0.11)
            self.heap.cloth(mat, [[(x + lean, v, z) for v in (tongue, tongue + 0.06)] for z in (top, top + 0.012)], thick=0.0016)  # fmt: skip
        slip = [[(front - 0.055 - 0.02 * t, v + 0.05 * t, high - 0.03 + 0.062 * t) for v in np.linspace(y0 + 0.10, y1 - 0.08, 5)] for t in (0.0, 0.5, 1.0)]  # fmt: skip
        self.heap.cloth("hall cream paper", slip, thick=0.0008)

    def stand(self, x, y):
        """Of bent wood, as those of a café: with the raincoat of whoever is on duty."""
        heap = self.heap
        heap.turned("hall walnut", (x, y, 0.0), [(0.021, 0.02), (0.021, 0.60), (0.024, 0.62), (0.021, 0.64), (0.020, 1.60), (0.026, 1.66), (0.024, 1.72), (0.012, 1.76), (0.018, 1.785), (0.012, 1.81), (0.0, 1.815)], 28)  # fmt: skip
        for k in range(4):
            a = TURN * k / 4 + 0.35
            c, s = math.cos(a), math.sin(a)
            leg = [(0.018, 0.46), (0.070, 0.42), (0.150, 0.24), (0.215, 0.07), (0.250, 0.014)]
            hook = [(0.018, 1.55), (0.070, 1.56), (0.130, 1.60), (0.165, 1.68), (0.150, 1.745), (0.118, 1.750)]  # fmt: skip
            # As wood that has been in steam bends: without a corner anywhere.
            for points, thick in ((leg, 0.0130), (hook, 0.0110)):
                way = bent(points, 8)
                heap.pipe("hall walnut", [(x + r * c, y + r * s, z) for r, z in way], thick, 14, shut=True)  # fmt: skip
        hoop = [(x + 0.148 * math.cos(a), y + 0.148 * math.sin(a), 0.245) for a in np.linspace(0, TURN, 41)]  # fmt: skip
        heap.pipe("hall walnut", hoop, 0.0085, 12)
        self.raincoat(x, y)

    def raincoat(self, x, y):
        """Hung by its loop from one of the hooks, with nobody's shoulders in it: they fall, its
        sleeves hang straight down, and its belt is only held by its loops."""
        a = TURN * 2 / 4 + 0.35
        # How far down, how wide to each side and how deep it is there.
        rows = ((0.0, 0.060, 0.044), (0.02, 0.072, 0.050), (0.05, 0.100, 0.057), (0.09, 0.140, 0.063), (0.14, 0.172, 0.068), (0.20, 0.188, 0.074), (0.35, 0.192, 0.083), (0.50, 0.186, 0.084), (0.64, 0.206, 0.094), (0.85, 0.236, 0.110), (1.06, 0.262, 0.124))  # fmt: skip
        self.garment(x + 0.182 * math.cos(a), y + 0.182 * math.sin(a), a, 1.700, "front raincoat", rows, 0.0)  # fmt: skip

    def coat(self, x, y, z):
        """The one nobody came back for: of grey wool, on its hanger, that gives it shoulders."""
        rows = ((0.0, 0.058, 0.046), (0.015, 0.090, 0.050), (0.04, 0.140, 0.055), (0.075, 0.190, 0.062), (0.12, 0.212, 0.069), (0.20, 0.214, 0.078), (0.35, 0.206, 0.086), (0.50, 0.200, 0.088), (0.64, 0.216, 0.097), (0.85, 0.242, 0.110), (1.06, 0.264, 0.124))  # fmt: skip
        self.garment(x, y, 0.0, z - 0.080, "hall coat", rows, 0.034)

    def hanger(self, x, y, z, number):
        """Of bent wood, flat and thin, with its bar, its hook over the rail and its number on a
        round of brass."""
        heap, turn = self.heap, float(self.rng.normal(0, 0.10))
        c, s = math.cos(turn), math.sin(turn)
        there = lambda p, q, w=0.0: (x - p * s + w * c, y + p * c + w * s, z + q)  # noqa: E731
        hook = [(0.0, -0.105), (0.0, -0.030), (0.006, -0.012), (0.017, 0.004), (0.014, 0.022), (0.0, 0.028), (-0.013, 0.020)]  # fmt: skip
        heap.pipe("hall steel", [there(p, q) for p, q in hook], 0.0019, 6)
        over, under = [], []
        for p in np.linspace(-0.212, 0.212, 25):
            far = abs(p) / 0.212
            top = -0.098 - 0.074 * far**1.55
            over.append(there(p, top))
            under.append(there(p, top - 0.0225 * (1 - 0.45 * far**3)))
        heap.cloth("hall pale wood", [over, under], thick=0.0085)
        heap.pipe("hall pale wood", [there(-0.176, -0.176), there(0.176, -0.176)], 0.0042, 8, shut=True)  # fmt: skip
        if number % 3 != 2:
            heap.turned("hall brass", (x + 0.014, y, z - 0.150), [(0.017, 0.0), (0.017, 0.0014), (0.0, 0.0014)], 18, "x")  # fmt: skip
            heap.pipe("hall steel", [(x + 0.014, y, z - 0.134), (x + 0.004, y, z - 0.112)], 0.0008, 4)  # fmt: skip

    def garment(self, x, y, a, top, mat, rows, out_to):
        """A long coat that hangs from there and looks at `a`: how it falls, by rows; and how much
        further out its sleeves begin than with nothing in its shoulders."""
        heap, rows = self.heap, np.array(rows)
        c, s = math.cos(a), math.sin(a)

        def there(u, v, z):
            """Across it, out from the stand and up."""
            return x - u * s + v * c, y + u * c + v * s, z

        def on(down, b, off=0.0):
            """A place of its cloth: how far down, how far round and how far out of it."""
            wide, deep = (np.interp(down, rows[:, 0], rows[:, k]) for k in (1, 2))
            t = down / 1.06
            fold = 1 + 0.15 * t**1.3 * math.sin(9 * b + 0.6) + 0.055 * t * math.sin(17 * b + 1.3)
            # Before the belt it is gathered.
            fold += 0.05 * math.exp(-(((down - 0.50) / 0.07) ** 2)) * math.sin(23 * b)
            u, v = wide * math.cos(b) * fold, deep * math.sin(b) * fold
            long = math.hypot(math.cos(b) / wide, math.sin(b) / deep)
            u += off * math.cos(b) / wide / long
            v += off * math.sin(b) / deep / long
            return there(u, v + 0.012 * t, top - down - 0.010 * t * math.sin(3 * b))

        front = UP
        # From one edge of its front, all the way round, and over the other.
        turns = np.linspace(front - 0.10, front - 0.10 + TURN + 0.30, 122)
        grid = []
        for down in np.linspace(0.0, 1.06, 46):
            grid.append([on(down, b, 0.0075 * max((b - turns[0] - TURN + 0.10) / 0.40, 0.0)) for b in turns])  # fmt: skip
        heap.cloth(mat, grid, thick=0.0024)
        for down in (0.10, 0.23, 0.36, 0.63, 0.77):
            px, py, pz = on(down, turns[-1] - 0.10, 0.0088)
            self.button(px, py, pz, a, "hall dark")
        # Its collar, up behind and folded over before.
        collar = []
        for r, z in ((1.00, 0.004), (1.02, 0.030), (1.10, 0.046), (1.28, 0.040), (1.52, 0.012), (1.76, -0.030)):  # fmt: skip
            row = []
            for b in np.linspace(front + 0.34, front - 0.34 + TURN, 49):
                before = max(math.cos(b - front), 0.0)
                low = z - 0.030 * before * (r - 1.0) / 0.76
                row.append(there(0.062 * r * math.cos(b), 0.046 * r * math.sin(b), top + low))
            collar.append(row)
        heap.cloth(mat, collar, thick=0.0026)
        for side in (-1, 1):
            arm = [(side * 0.092, 0.000, top - 0.070), (side * 0.152, 0.002, top - 0.112), (side * 0.196, 0.008, top - 0.205), (side * 0.214, 0.015, top - 0.345), (side * 0.220, 0.026, top - 0.500), (side * 0.226, 0.034, top - 0.660)]  # fmt: skip
            arm = [(u + side * out_to, v, z) for u, v, z in arm]
            way = bent(arm, 7)
            # It comes out of the shoulder, narrow and from inside it.
            wide = [0.050 * min((k + 1) / 11, 1.0) ** 0.5 + 0.004 * math.sin(k * 1.1 + side) * min(k / 14, 1.0) for k in range(len(way))]  # fmt: skip
            heap.pipe(mat, [there(*point) for point in way], wide, 28)
            # The strap of its cuff, and inside, the dark.
            for up, far in ((0.050, 0.004), (0.078, 0.004)):
                u, v, z = arm[-1]
                ring = [there(u + (0.050 + far) * math.cos(b), v + (0.050 + far) * math.sin(b), z + up) for b in np.linspace(0, TURN, 33)]  # fmt: skip
                heap.pipe(mat, ring, 0.0030, 6)
            u, v, z = arm[-1]
            heap.turned("front inside", there(u, v, z + 0.012), [(0.049, 0.0), (0.0, 0.0001)], 24, "-z")  # fmt: skip
        # The belt, in its loops, and its two ends that hang from the buckle.
        # Over the folds, and not in them.
        band = [[there(0.202 * math.cos(b), 0.006 + 0.099 * math.sin(b), top - 0.50 - side) for b in np.linspace(0, TURN, 97)] for side in (-0.019, 0.0, 0.019)]  # fmt: skip
        heap.cloth(mat, band, thick=0.0030)
        for off, long in ((0.44, 0.30), (0.54, 0.23)):
            strip = [[on(0.50 + long * t, front + off + side + 0.05 * math.sin(3 * t), 0.024 + 0.010 * math.sin(2.4 * t)) for side in (-0.085, 0.085)] for t in np.linspace(0, 1, 14)]  # fmt: skip
            heap.cloth(mat, strip, thick=0.0030)
        hold = [there(0.206 * math.cos(b), 0.006 + 0.104 * math.sin(b), top - 0.50 - v) for b, v in ((2.17, -0.026), (1.95, -0.026), (1.95, 0.026), (2.17, 0.026), (2.17, -0.026))]  # fmt: skip
        heap.pipe("hall brass", hold, 0.0024, 8)
        # The loop it hangs by.
        heap.pipe(mat, bent([there(-0.018, -0.046, top + 0.012), there(-0.010, -0.050, top + 0.044), there(0.010, -0.050, top + 0.044), there(0.018, -0.046, top + 0.012)], 6), 0.0022, 6)  # fmt: skip


def solid(alone=True):
    """What one bumps into: left, bottom, right and top of each thing. `alone`, with its ways to
    the other rooms shut, as if there were nothing beyond them."""
    found = []
    for axis, across, start, end, _high, holes in great.WALLS:
        here, pieces = start, []
        for a, b, sill, _head in sorted(holes):
            if sill <= 0.01:
                pieces.append((here, a))
                here = b
        for a, b in [*pieces, (here, end)]:
            half = great.THICK / 2
            box = (a, across - half, b, across + half) if axis == "x" else (across - half, a, across + half, b)  # fmt: skip
            if box[0] < RIGHT + 0.3 and box[1] < WIDE + 0.3:
                found.append((box[0], box[1], min(box[2], RIGHT + 0.24), min(box[3], WIDE + 0.24)))
    # The street door is shut, and the way out by the others is of the rooms beyond them.
    found.append((great.STREET[2], -0.24, great.STREET[3], 0.0))
    if alone:
        for a, b in (great.VALVES[2:4], great.COURTYARD[2:4]):
            found.append((a, WIDE + 0.20, b, WIDE + 0.24))
        found.append((RIGHT + 0.20, great.BATHS[2], RIGHT + 0.24, great.BATHS[3]))
    # The tickets with the posts of their rope, the counter, the cloakroom and the shop.
    by = TICKETS_BY
    found += [(0.50 + by, 6.19, 2.50 + by, WIDE), (2.85 + by, 5.45, 3.05 + by, 5.65), (4.00 + by, 5.05, 4.20 + by, 5.25)]  # fmt: skip
    x0, y0 = 5.60 + COUNTER_BY, 7.35
    for k in range(10):
        a, b = (math.radians(195 + 15 * n) for n in (k, k + 1))
        xs = [r * math.cos(t) for r in (1.30, 1.76) for t in (a, b)]
        ys = [r * math.sin(t) for r in (1.30, 1.76) for t in (a, b)]
        found.append((x0 + min(xs), y0 + min(ys), x0 + max(xs), y0 + max(ys)))
    for a, b, c, d in ((8.40, 5.24, 11.14, 5.72), (8.40, 5.30, 8.50, 7.96), (8.70, 6.40, 11.36, 6.84), (8.70, 7.28, 11.36, 7.72), (7.94, 5.44, 8.26, 5.76)):  # fmt: skip
        found.append((2 * COATS_ABOUT[0] - c, 8.0 - d, 2 * COATS_ABOUT[0] - a, 8.0 - b))
    found.append((SHOP[0] + SHOP_BY, 0.0, SHOP[1] + SHOP_BY, hall.SHOP_DEEP + 0.03))
    found.append((CARDS[0] - 0.21, CARDS[1] - 0.21, CARDS[0] + 0.21, CARDS[1] + 0.21))
    for x, y in ((BENCH_BY, 0.0), PASS_BENCH):
        found.append((0.50 + x, 0.38 + y, 2.29 + x, 0.90 + y))
    # The lockers, with the door that is open, and the settee, that is round.
    found.append((LEFT, LOCKERS[0] - 0.05, LEFT + LOCKER_DEEP + 0.03, LOCKERS[1] + 0.05))
    for k in range(8):
        low, high = (SEAT * math.sin(math.pi * (n / 8 - 0.5)) for n in (k, k + 1))
        half = math.sqrt(SEAT**2 - ((low + high) / 2) ** 2)
        found.append((SETTEE[0] - half, SETTEE[1] + low, SETTEE[0] + half, SETTEE[1] + high))
    # The office: its door, the desk, the chair, the heater, the drawers, the stand and what
    # the guards make their coffee on.
    found += [(3.60, 4.94, 3.98, 5.42), (3.28, 4.60, 3.66, 5.02), (0.53, 0.0, 1.67, 0.52)]
    return [*found,(2.40, 2.80, 4.00, 3.60), (2.25, 1.51, 2.83, 2.09), (1.40, 2.38, 1.84, 2.82), (0.0, 4.80, 0.75, 5.30), (5.00, 0.83, 5.44, 1.27)]  # fmt: skip


def check():
    """All of it is inside of its walls, one gets from the street to every room, and how much
    there is."""
    front = Front()
    heap = front.heap
    for (mat, _stretch), (verts, _faces) in heap.parts.items():
        points = np.concatenate(verts)
        assert np.isfinite(points).all(), mat
        assert points[:, 0].min() > -0.26 and points[:, 0].max() < RIGHT + 0.03, mat
        assert points[:, 1].min() > -0.20 and points[:, 1].max() < WIDE + great.THICK + 0.01, mat
        assert points[:, 2].min() > -0.04 and points[:, 2].max() < HIGH + 0.01, mat
    twice = back_to_back(heap)
    assert not twice, twice
    gets_to = walked(solid(), (16.2, 1.6))
    places = {
        "S": (20.0, 5.0), "lavatories": (22.1, 2.30), "shop": (20.0, 1.95), "counter": (15.4, 5.2), "tickets": (11.15, 5.8),
        "coats": (7.6, 3.05), "lockers": (6.7, 4.9), "list": (7.0, 7.4), "valves": (4.5, 7.8), "courtyard": (20.0, 7.9),
        "office": (4.4, 5.0), "keys": (1.6, 4.6), "hatch": (6.3, 3.4), "bench": (12.6, 1.3),
    }  # fmt: skip
    for name, (x, y) in places.items():
        assert gets_to(x, y), f"nobody gets to the {name}"
    print(f"{len(heap.parts)} shapes, {heap.triangles()} triangles and {len(front.words)} words")


if __name__ == "__main__":
    check()
