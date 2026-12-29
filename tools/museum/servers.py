"""The room of the servers, behind the door with the blue light: an aisle between two rows of
black cabinets with doors of smoked glass, where all there is to see are their pilots, and
those of the other side in the glass. As a city from a plane.

    python3 tools/museum/servers.py     checks it

Only numbers, in metres of its own: the aisle goes along x from the door, at nought, and is
in the middle of y. `servers_room.py` makes it in Blender and `plan.SERVERS` says where it is.
"""

import math

import numpy as np
import open_server
from heap import Heap, bent, turned_away, walked

LONG, WIDE, HIGH = 14.0, 3.20, 3.00
# A cabinet: how wide, deep and tall, where the first is, how many to a side, and the aisle.
RACK, DEEP, TALL = 0.60, 0.84, 2.06
FIRST, MANY, AISLE = 1.30, 18, 1.52
# How tall a unit is, how many there are in a cabinet, and how high the first one is.
UNIT, UNITS, FOOT = 0.04445, 42, 0.105
# Which are special, by side and number: the one that is open with a server pulled out, the
# one cooled with water, and the one with nothing but what connects the rest.
OPEN, WATER, PATCH = (0, 9), (1, 5), (1, 12)
# In which unit the open one is, that is where the hands of whoever changes something get; how
# many are free, from it up; and how far out it comes.
AT, GAP, OUT = 19, 6, 0.70
# Those that are at work with no door before them, for what they have to be seen.
BARE = ((0, 2), (0, 3), (0, 6), (0, 12), (0, 13), (1, 1), (1, 2), (1, 7), (1, 8), (1, 12), (1, 15))
# What the front of a server is painted: most are black, and some makers liked them pale.
FRONTS = (("plate", 0.52), ("silver", 0.30), ("slate", 0.18))
# The door at the end, to the service stairs (`stairs.py`): from, to and how high.
SERVICE = (13.05, 13.95, 2.10)
# The way in, that is cut out of the wall of the courtyard (`apart.DOORS`): from where to where
# along x and across, and how high.
WAY_IN = (-0.38, 0.0), (-1.20, 1.20), 2.42
# How many pilots of each colour there are for each hundred.
COLOURS = (("green", 58), ("blue", 22), ("amber", 13), ("white", 7))


class Cabinet:
    """One of them, told from its own front: `u` across it, `v` up and `w` into it."""

    def __init__(self, heap, rng, side, number):
        self.heap, self.rng, self.side, self.number = heap, rng, side, number
        self.left = FIRST + number * RACK
        # Which way it looks: those of the right, to the left.
        self.front = AISLE / 2 if side else -AISLE / 2
        self.out = -1 if side else 1
        self.open, self.star = (side, number) == OPEN, None
        self.front_of = "plate"
        self.frame()
        self.fill()
        # What tells from afar that it is on: a line of light over its door.
        self.box("server status pilot", (0.20, RACK - 0.20), (TALL - 0.0165, TALL - 0.0125), (-0.0012, 0.0))  # fmt: skip
        if (side, number) not in BARE:
            self.door()

    def at(self, u, v, w):
        """From its front, in the room: each side is the other one turned round."""
        x = self.left + (RACK - u if self.out < 0 else u)
        return (x, self.front - self.out * w, v)

    def box(self, mat, u, v, w, soft=0.0):
        one, other = self.at(u[0], v[0], w[0]), self.at(u[1], v[1], w[1])
        low, high = np.minimum(one, other), np.maximum(one, other)
        if soft:
            self.heap.block(mat, low, high, soft)
        else:
            self.heap.box(mat, low, high)

    def face(self, mat, u, v, w):
        """Only the side that is seen, for what is behind a door."""
        four = [self.at(*p, w) for p in ((u[0], v[0]), (u[1], v[0]), (u[1], v[1]), (u[0], v[1]))]
        self.heap.add(mat, four, [(0, 1, 2, 3)])

    def pipe(self, mat, points, r, sides=6):
        self.heap.pipe(mat, [self.at(*p) for p in points], r, sides)

    # -- what holds it ------------------------------------------------------------

    def frame(self):
        for u in ((0.004, 0.034), (RACK - 0.034, RACK - 0.004)):
            for w in ((0.0, 0.045), (DEEP - 0.045, DEEP)):
                self.box("server frame", u, (0.045, TALL), w, 0.0025)
        # Between the uprights, and a hair behind their front: in the same place, now one was seen
        # and now the other.
        for v in ((TALL - 0.052, TALL - 0.0006), (0.0456, 0.100)):
            self.box("server frame", (0.030, RACK - 0.030), v, (0.0006, 0.0444), 0.0025)
        self.box("server panel", (0.004, RACK - 0.004), (TALL - 0.004, TALL + 0.004), (0.04, DEEP))
        # The two sides aren't seen but at the ends of the row and where one is open.
        for u in ((0.004, 0.007), (RACK - 0.007, RACK - 0.004)):
            self.box("server panel", u, (0.06, TALL), (0.045, DEEP - 0.045))
        self.face("server back", (0.007, RACK - 0.007), (0.06, TALL), DEEP - 0.10)
        for u in (0.055, RACK - 0.055):
            for w in (0.07, DEEP - 0.07):
                x, y, _z = self.at(u, 0, w)
                self.heap.turned("server foot", (x, y, 0.0), [(0.026, 0.0), (0.026, 0.012), (0.012, 0.018), (0.012, 0.050)], 12)  # fmt: skip
        # The rails with their square holes, that the units are screwed to.
        for u in ((0.052, 0.068), (RACK - 0.068, RACK - 0.052)):
            self.box("server rail", u, (FOOT, FOOT + UNIT * UNITS), (0.080, 0.084))
        self.words = f"{'AB'[self.side]}{self.number + 1:02d}"

    def door(self):
        """Of smoked glass in a thin frame. The open one, right back over the one beside it, for
        nobody to have it before them."""
        swing = math.radians(178) if self.open else 0.0
        hinge = self.at(0.002, 0, -0.042 if self.open else -0.004)

        def turned(u, v, w):
            x, y, z = self.at(u, v, w - 0.004)
            px, py = x - hinge[0], y - hinge[1]
            a = swing * self.out
            return (hinge[0] + px * math.cos(a) + py * math.sin(a), hinge[1] - px * math.sin(a) + py * math.cos(a), z)  # fmt: skip

        def part(mat, u, v, w):
            verts = [turned(a, b, c) for c in w for a, b in ((u[0], v[0]), (u[1], v[0]), (u[1], v[1]), (u[0], v[1]))]  # fmt: skip
            faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]  # fmt: skip
            self.heap.add(mat, verts, [face[::-1] for face in faces])

        low, high = 0.075, TALL - 0.030
        for u in ((0.006, 0.034), (RACK - 0.034, RACK - 0.006)):
            part("server door", u, (low, high), (-0.022, 0.0))
        for v in ((low, low + 0.030), (high - 0.030, high)):
            part("server door", (0.034, RACK - 0.034), v, (-0.022, 0.0))
        # Of one face: two would be twice as dark.
        pane = [turned(u, v, -0.012) for u, v in ((0.034, low + 0.030), (RACK - 0.034, low + 0.030), (RACK - 0.034, high - 0.030), (0.034, high - 0.030))]  # fmt: skip
        self.heap.add("server glass", pane, [(0, 1, 2, 3)])
        # Its handle, with the lock.
        part("server handle", (RACK - 0.030, RACK - 0.012), (0.96, 1.14), (-0.036, -0.022))
        x, y, z = turned(RACK - 0.021, 1.11, -0.036)
        self.heap.turned("server chrome", (x, y, z), [(0.0065, 0.0), (0.0065, 0.002), (0.0, 0.002)], 12, "y" if self.out > 0 else "-y")  # fmt: skip

    # -- what is in it ---------------------------------------------------------------

    def fill(self):
        """From the bottom up, what its row asks for and then whatever there is."""
        kinds = {
            "discs": (self.discs, 2),
            "server": (self.server, 1),
            "wide": (self.wide, 2),
            "switch": (self.switch, 1),
            "blank": (self.blank, 1),
            "power": (self.power, 2),
        }
        rng, at = self.rng, 0
        if (self.side, self.number) == PATCH:
            wanted = ["switch", "blank"] * 21
        else:
            wanted = ["power"]
            theme = rng.choice(["discs", "server", "wide"], p=[0.36, 0.44, 0.20])
            while len(wanted) < 60:
                run = int(rng.integers(2, 7))
                wanted += [theme] * run
                wanted += ["switch"] if rng.random() < 0.20 else []
                wanted += ["blank"] * int(rng.integers(0, 3))
                theme = rng.choice(["discs", "server", "wide"], p=[0.30, 0.48, 0.22])
        before = None
        for kind in wanted:
            make, tall = kinds[kind]
            if at + tall > UNITS:
                break
            if self.open and at <= AT < at + tall:
                self.pulled(AT)
                at = AT + GAP
                continue
            if kind != before:
                # One maker's, one after another.
                names, share = zip(*FRONTS)
                self.front_of = str(rng.choice(names, p=share))
            before = kind
            make(FOOT + at * UNIT, tall)
            at += tall
        self.loom()

    def pilot(self, u, v, colour=None, size=(0.0030, 0.0018), on=0.0755):
        """A tiny light, a little out of what it is `on`: its panel, if nothing is said."""
        if colour is None:
            names, share = zip(*COLOURS)
            colour = self.rng.choice(names, p=np.array(share) / 100)
        self.box(f"server {colour} pilot", (u, u + size[0]), (v, v + size[1]), (on - 0.0008, on + 0.0004))

    def label(self, u, v, wide=0.034, ink=True):
        """A sticker with its bars, that whoever counts them reads one by one."""
        # Stuck on whatever there is there, a vent too.
        self.face("server label", (u, u + wide), (v, v + 0.0100), 0.0741)
        if not ink:
            return
        at = u + 0.003
        while at < u + wide * 0.62:
            thick = float(self.rng.choice((0.0004, 0.0007, 0.0011)))
            self.face("server ink", (at, at + thick), (v + 0.0020, v + 0.0082), 0.0738)
            at += thick + float(self.rng.choice((0.0005, 0.0009)))
        # And under them what they say, too small to be read from anywhere.
        for k in range(3):
            self.face("server ink", (u + wide * 0.70, u + wide * (0.95 - 0.08 * (k % 2))), (v + 0.0070 - 0.0023 * k, v + 0.0077 - 0.0023 * k), 0.0738)  # fmt: skip

    def fan(self, u, v, r):
        """One of those that take the air in: its blades, its middle and the rings that keep
        fingers out."""
        round_it = lambda r, many: [(u + r * math.cos(a), v + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, many)]  # noqa: E731, E501  # fmt: skip
        disc = [self.at(*p, 0.0753) for p in round_it(r, 21)[:-1]]
        self.heap.add("server dark", disc, [tuple(range(20))])
        turn = float(self.rng.uniform(0, 1))
        for blade in range(7):
            a = 2 * math.pi * (blade + turn) / 7
            four = [(0.012, a, 0.0748), (r * 0.93, a + 0.16, 0.0742), (r * 0.93, a + 0.78, 0.0750), (0.012, a + 0.62, 0.0751)]  # fmt: skip
            self.heap.add("server blade", [self.at(u + q * math.cos(b), v + q * math.sin(b), w) for q, b, w in four], [(0, 1, 2, 3)])  # fmt: skip
        hub = [self.at(*p, 0.0740) for p in round_it(0.0125, 13)[:-1]]
        self.heap.add("server caddy", hub, [tuple(range(12))])
        for ring in (0.45, 0.72, 1.0):
            self.pipe("server chrome", [(*p, 0.0726) for p in round_it(r * ring, 21)], 0.0007, 4)
        for k in range(4):
            a = math.pi * (k / 2 + 0.25)
            ends = [(u + q * math.cos(a), v + q * math.sin(a), 0.0722) for q in (0.010, r)]
            self.pipe("server chrome", ends, 0.0008, 4)

    def ears(self, v, tall):
        """Its front, screwed to both rails."""
        self.box(f"server {self.front_of}", (0.050, RACK - 0.050), (v + 0.0006, v + tall * UNIT - 0.0006), (0.0755, 0.0800))  # fmt: skip
        for u in (0.060, RACK - 0.060):
            for k in range(tall):
                self.box("server chrome", (u - 0.003, u + 0.003), (v + (k + 0.5) * UNIT - 0.003, v + (k + 0.5) * UNIT + 0.003), (0.0738, 0.0755))  # fmt: skip

    def grille(self, u, v, step=0.0062):
        """Slots, that is what a vent is from a step away."""
        self.face("server dark", u, v, 0.0752)
        many = int((u[1] - u[0]) / step)
        for k in range(many + 1):
            at = u[0] + (u[1] - u[0]) * k / many
            self.face("server plate", (at - step * 0.20, at + step * 0.20), v, 0.0746)
        for share in (1 / 3, 2 / 3):
            at = v[0] + (v[1] - v[0]) * share
            self.face("server plate", u, (at - 0.0008, at + 0.0008), 0.0745)

    def server(self, v, tall):
        self.ears(v, tall)
        low, high = v + 0.0065, v + UNIT - 0.0065
        self.grille((0.200, 0.500), (low, high))
        for k in range(2):
            u = 0.082 + k * 0.055
            self.box("server caddy", (u, u + 0.050), (low, high), (0.0725, 0.0755))
            self.box("server lever", (u + 0.004, u + 0.046), (low + 0.003, low + 0.008), (0.0710, 0.0725))  # fmt: skip
            self.box(self.tab(), (u + 0.036, u + 0.044), (low + 0.0095, low + 0.0140), (0.0712, 0.0725))  # fmt: skip
            for n in range(5):
                self.face("server dark", (u + 0.006 + n * 0.0056, u + 0.0095 + n * 0.0056), (low + 0.012, high - 0.010), 0.0722)  # fmt: skip
            self.pilot(u + 0.008, high - 0.006, on=0.0725)
            if self.rng.random() < 0.6:
                self.pilot(u + 0.015, high - 0.006, on=0.0725)
        self.pilot(0.508, (low + high) / 2, "blue" if self.rng.random() < 0.3 else "green", (0.0040, 0.0040))  # fmt: skip
        self.pilot(0.518, (low + high) / 2 + 0.004)
        if self.rng.random() < 0.7:
            self.label(0.404 + float(self.rng.uniform(-0.05, 0.05)), low + 0.004)

    def tab(self):
        """What one presses to take a disc out: of another colour on those that can be taken
        out with all of it going."""
        return "server blue tab" if self.number % 3 else "server orange tab"

    def wide(self, v, tall):
        self.ears(v, tall)
        low, high = v + 0.007, v + tall * UNIT - 0.007
        if self.rng.random() < 0.5:
            # Its fans are right behind its front.
            for k in range(4):
                self.fan(0.126 + k * 0.1020, (low + high) / 2, 0.0365)
            self.label(0.4815, low + 0.004, 0.024, ink=False)
        else:
            for u in ((0.080, 0.215), (0.226, 0.361), (0.372, 0.507)):
                self.grille(u, (low, high), 0.0075)
            self.box("server badge", (0.250, 0.336), (high - 0.016, high - 0.004), (0.0725, 0.0745))
            self.label(0.090, low + 0.003)
        for k in range(4):
            self.pilot(0.514, low + 0.010 + k * 0.012)

    def discs(self, v, tall):
        """Twelve discs standing, each with its lever and its two pilots."""
        self.ears(v, tall)
        low, high, each = v + 0.006, v + tall * UNIT - 0.006, 0.0360
        for k in range(12):
            u = 0.084 + k * each
            self.box("server caddy", (u, u + each - 0.0025), (low, high), (0.0715, 0.0755))
            self.box("server lever", (u + 0.006, u + each - 0.0085), (low + 0.010, high - 0.022), (0.0695, 0.0715))  # fmt: skip
            self.box(self.tab(), (u + 0.009, u + each - 0.0115), (low + 0.0035, low + 0.0085), (0.0700, 0.0715))  # fmt: skip
            # The air goes in through its lever, and what it is is written under it.
            for n in range(6):
                self.face("server dark", (u + 0.0095, u + each - 0.0120), (low + 0.018 + n * 0.0048, low + 0.0205 + n * 0.0048), 0.0692)  # fmt: skip
            self.face("server label", (u + 0.0085, u + each - 0.0110), (low + 0.0115, low + 0.0155), 0.0692)  # fmt: skip
            # On the disc itself: a panel's were inside it, and nobody had ever seen them.
            self.pilot(u + 0.008, high - 0.012, "blue", (0.0026, 0.0040), 0.0715)
            if self.rng.random() < 0.72:
                self.pilot(u + 0.020, high - 0.012, None, (0.0026, 0.0040), 0.0715)

    def switch(self, v, tall):
        """Two rows of sockets, with a pilot over each and a cord in most of them."""
        self.ears(v, tall)
        colours = ("blue cord", "blue cord", "grey cord", "yellow cord")
        mat = f"server {self.rng.choice(colours)}"
        for k in range(24):
            u = 0.090 + k * 0.0168 + (0.006 if k >= 12 else 0.0)
            for row in range(2):
                low = v + 0.0065 + row * 0.0165
                self.face("server dark", (u, u + 0.0125), (low, low + 0.0110), 0.0752)
                if self.rng.random() < 0.82:
                    self.pilot(u + 0.002, low + 0.0122, None, (0.0022, 0.0014))
                if self.rng.random() < 0.45:
                    # It comes out, turns to its nearest side and goes down with the rest.
                    side = -1 if k < 12 else 1
                    end = 0.044 if side < 0 else RACK - 0.044
                    drop = float(self.rng.uniform(0.02, 0.06))
                    way = [(u + 0.006, low + 0.005, 0.0745), (u + 0.006, low + 0.004, 0.056), (u + 0.006 + side * 0.03, low - drop * 0.4, 0.043), ((u + end) / 2, low - drop, 0.040), (end, low - drop * 1.3, 0.046), (end, low - 0.16, 0.050)]  # fmt: skip
                    self.pipe(mat, bent(way, 4), 0.0023, 5)

    def blank(self, v, tall):
        self.ears(v, tall)
        if self.rng.random() < 0.35:
            # Where the cords are kept in order: a duct with its teeth.
            self.box("server caddy", (0.080, 0.520), (v + 0.006, v + UNIT - 0.006), (0.060, 0.0755))
            for k in range(30):
                u = 0.086 + k * 0.0146
                self.face("server dark", (u, u + 0.0062), (v + 0.010, v + UNIT - 0.010), 0.0596)

    def power(self, v, tall):
        """What keeps it all alive when the light goes: the only one with a screen."""
        self.ears(v, tall)
        low, high = v + 0.009, v + tall * UNIT - 0.009
        self.grille((0.080, 0.230), (low, high), 0.0085)
        self.grille((0.370, 0.520), (low, high), 0.0085)
        self.face("server screen", (0.262, 0.338), (low + 0.016, high - 0.016), 0.0748)
        # What it says: how much there is in its batteries, by its fifths, and how much it gives.
        foot, full = low + 0.016, int(self.rng.integers(3, 6))
        for k in range(full):
            self.face("server ink", (0.267 + k * 0.0075, 0.273 + k * 0.0075), (foot + 0.0050, foot + 0.0130), 0.0745)  # fmt: skip
        for k in range(3):
            long = float(self.rng.uniform(0.35, 1.0)) * 0.022
            self.face("server ink", (0.311, 0.311 + long), (foot + 0.0050 + k * 0.0055, foot + 0.0072 + k * 0.0055), 0.0745)  # fmt: skip
        self.face("server ink", (0.267, 0.300), (foot + 0.0180, foot + 0.0205), 0.0745)
        for k in range(5):
            self.pilot(0.268 + k * 0.014, low + 0.004, "green" if k < 4 else "amber", (0.0045, 0.0045))  # fmt: skip

    def loom(self):
        """The cords that go up at both sides, combed and tied, and out by the top."""
        for u, many in ((0.030, 9), (RACK - 0.030, 7)):
            mat = f"server {self.rng.choice(('blue cord', 'grey cord', 'yellow cord'))}"
            for k in range(many):
                du, dw = (k % 3 - 1) * 0.0052, (k // 3) * 0.0052
                way = [(u + du, 0.30, 0.056 + dw), (u + du, 1.0, 0.056 + dw), (u + du, 1.75, 0.056 + dw), (u + du, TALL - 0.08, 0.10 + dw), (u + du * 1.4, TALL + 0.10, 0.24 + dw), (u + du * 1.4, TALL + 0.36, 0.30 + dw)]  # fmt: skip
                self.pipe(mat, [way[0], *bent(way[1:], 4)], 0.0024, 5)
            for v in np.arange(0.42, TALL - 0.15, 0.24):
                self.box("server strap", (u - 0.0095, u + 0.0095), (v, v + 0.014), (0.051, 0.072))
                # And here and there a little flag that says where that one goes.
                if self.rng.random() < 0.45:
                    aside = 0.004 if u < 0.3 else -0.028
                    mat = "server label" if self.rng.random() < 0.6 else "server yellow tab"
                    self.box(mat, (u + aside, u + aside + 0.024), (v + 0.030, v + 0.042), (0.0480, 0.0490))  # fmt: skip

    def pulled(self, at):
        """The one that is open, out on its rails: `open_server.py`. What is over it and under
        it in the cabinet, and nothing before the arm that takes its cables."""
        low, high = FOOT + at * UNIT, FOOT + (at + GAP) * UNIT
        x, y, z = self.at((RACK - open_server.WIDE) / 2, low + 0.002, 0.075 - OUT)
        self.star = open_server.Server(self.heap, (x, y, z))
        for v in ((low - 0.0030, low - 0.0010), (high + 0.0010, high + 0.0030)):
            self.box("server zinc", (0.052, RACK - 0.052), v, (0.0850, DEEP - 0.104))
        # Its lid leans on the cabinet beside it.
        middle = self.left + RACK * 1.5
        foot, top = (middle, self.front + 0.140, 0.001), (middle, self.front + 0.048, 0.553)
        self.star.words += open_server.lid(self.heap, foot, top)


# -- the room ----------------------------------------------------------------------------


def grating(heap, x0, y0, side, deep=0.020):
    """A tile that lets the cold air through, `side` to a side: its slots go down into it, with
    the bright edge that whatever rolls over them leaves, and there is nothing at the bottom."""
    slots = [
        [(0.063 + i * 0.0672 - 0.024, 0.063 + i * 0.0672 + 0.024) for i in range(8)],
        [(0.048 + j * 0.0620 - 0.0085, 0.048 + j * 0.0620 + 0.0085) for j in range(9)],
    ]
    cuts = [[0.0, *(v for slot in way for v in slot), side] for way in slots]
    for i, (a, b) in enumerate(zip(cuts[0], cuts[0][1:])):
        for j, (c, d) in enumerate(zip(cuts[1], cuts[1][1:])):
            four = [(x0 + a, y0 + c), (x0 + b, y0 + c), (x0 + b, y0 + d), (x0 + a, y0 + d)]
            if not (i % 2 and j % 2):
                heap.add("server floor", [(*p, 0.0) for p in four], [(0, 1, 2, 3)])
                continue
            heap.add("server dark", [(*p, -deep) for p in four], [(0, 1, 2, 3)])
            for mat, top, foot in (("server rail", 0.0, -0.0016), ("server foot", -0.0016, -deep)):
                ring = [(*p, z) for z in (foot, top) for p in four]
                heap.add(mat, ring, [(k, k + 4, (k + 1) % 4 + 4, (k + 1) % 4) for k in range(4)])
    for a, b, c, d in ((0, 0, 1, 0), (1, 0, 1, 1), (1, 1, 0, 1), (0, 1, 0, 0)):
        ends = [(x0 + a * side, y0 + b * side), (x0 + c * side, y0 + d * side)]
        foot, top = ([(*p, z) for p in ends] for z in (-0.03, 0.0))
        heap.add("server floor", [*foot, *top[::-1]], [(0, 1, 2, 3)])


def shell(heap, rng):
    """Black all round, and a floor of loose tiles where half let the cold air through."""
    half, e = WIDE / 2, 0.002
    each = 0.60
    for k in range(int(LONG / each) + 1):
        left, right = k * each, min((k + 1) * each, LONG)
        if right - left < 0.05:
            continue
        for row in range(6):
            low = -1.8 + row * each
            a, b = max(low, -half), min(low + each, half)
            if b - a < 0.05:
                continue
            if row in (2, 3) and (k + row) % 2 == 0 and right - left > each - 0.01:
                grating(heap, left + e, a + e, each - 2 * e)
            else:
                heap.block("server floor", (left + e, a + e, -0.03), (right - e, b - e, 0.0), 0.0025)  # fmt: skip
    heap.add("server under", [(0, -half, -0.03), (LONG, -half, -0.03), (LONG, half, -0.03), (0, half, -0.03)], [(0, 1, 2, 3)])  # fmt: skip
    a, b, top = SERVICE
    walls = (
        ((0, half), (a, half), 0), ((a, half), (b, half), top), ((b, half), (LONG, half), 0),
        ((LONG, half), (LONG, -half), 0), ((LONG, -half), (0, -half), 0),
    )  # fmt: skip
    for (x, y), (p, q), low in walls:
        heap.add("server wall", [(x, y, low), (p, q, low), (p, q, HIGH), (x, y, HIGH)], [(0, 1, 2, 3)])  # fmt: skip
    heap.add("server ceiling", [(0, -half, HIGH), (LONG, -half, HIGH), (LONG, half, HIGH), (0, half, HIGH)], [(3, 2, 1, 0)])  # fmt: skip
    # The trays the cables go along, over each row, with what they carry.
    for side in (-1, 1):
        y = side * (AISLE / 2 + 0.30)
        for edge in (-0.15, 0.15):
            heap.box("server tray", (0.6, y + edge - 0.002, 2.42), (LONG - 0.3, y + edge + 0.002, 2.48))  # fmt: skip
        for x in np.arange(0.75, LONG - 0.3, 0.30):
            heap.box("server tray", (x - 0.010, y - 0.15, 2.42), (x + 0.010, y + 0.15, 2.425))
        for x in np.arange(1.2, LONG - 0.3, 1.8):
            for edge in (-0.155, 0.155):
                heap.pipe("server tray", [(x, y + edge, 2.42), (x, y + edge, HIGH)], 0.004, 6)
        for bundle in range(5):
            mat = ("blue cord", "blue cord", "grey cord", "yellow cord", "grey cord")[bundle]
            for k in range(7):
                dy, dz = (k % 4 - 1.5) * 0.0105, (k // 4) * 0.0095
                off = -0.115 + bundle * 0.056
                sag = rng.normal(0, 0.002, 12)
                way = [(x, y + off + dy + s, 2.433 + dz) for x, s in zip(np.linspace(0.7, LONG - 0.4, 12), sag)]  # fmt: skip
                heap.pipe(f"server {mat}", way, 0.0046, 5)
    # And the one that goes where it shouldn't: from one row to the other, over one's head.
    # It hangs as a chain would, and lies on both trays.
    way = [(6.35 + 0.25 * u, u, 2.27 + 0.20 * (math.cosh(1.4 * u) - 1) / (math.cosh(1.4) - 1)) for u in np.linspace(-1, 1, 33)]  # fmt: skip
    way = [(6.02, -1.10, 2.462), *way, (6.68, 1.10, 2.462)]
    heap.pipe("server yellow cord", way, 0.0042, 8)
    # Its lamps, that go out as one gets in.
    for k in range(4):
        x = 2.0 + k * 3.2
        heap.block("server frame", (x - 0.60, -0.075, HIGH - 0.055), (x + 0.60, 0.075, HIGH), 0.004)
        heap.box("server tube", (x - 0.57, -0.055, HIGH - 0.0565), (x + 0.57, 0.055, HIGH - 0.0550))
        heap.light("tube", x, 0.0, HIGH - 0.075)


# Where the cart stands, and what its screen says: where each line begins, its left and how high.
CART = 12.75, 0.42
SAYS = (
    f"SLX cluster: {2 * MANY} nodes, all up",
    "load 0.04  0.02  0.01",
    "last seen: 14 Nov 2006, 23:58",
    "",
    "login: _",
)


def written():
    """The lines of its screen, that `servers_room.py` writes on it."""
    x, y = CART
    return [(line, x - 0.0312, y + 0.190, 1.352 - 0.030 * n) for n, line in enumerate(SAYS) if line]


def cart(heap):
    """A screen and its keyboard on wheels, waiting for a name."""
    x, y = CART
    for px in (-0.21, 0.21):
        for py in (-0.17, 0.17):
            heap.pipe("server steel", [(x + px, y + py, 0.07), (x + px, y + py, 0.93)], 0.011, 10)
            wheel = [(0.0, -0.011), (0.034, -0.011), (0.036, 0.0), (0.034, 0.011), (0.0, 0.011)]
            heap.turned("server foot", (x + px, y + py, 0.036), wheel, 16, "y")
    for z in (0.22, 0.92):
        heap.block("server plate", (x - 0.24, y - 0.20, z), (x + 0.24, y + 0.20, z + 0.016), 0.004)
    # The screen looks back at whoever comes in.
    heap.block("server frame", (x - 0.030, y - 0.225, 1.10), (x, y + 0.225, 1.40), 0.005)
    heap.add("server console", [(x - 0.0305, y + 0.212, 1.115), (x - 0.0305, y - 0.212, 1.115), (x - 0.0305, y - 0.212, 1.388), (x - 0.0305, y + 0.212, 1.388)], [(0, 1, 2, 3)])  # fmt: skip
    heap.box("server frame", (x - 0.018, y - 0.022, 0.935), (x - 0.004, y + 0.022, 1.14))
    heap.block("server frame", (x - 0.09, y - 0.11, 0.936), (x + 0.07, y + 0.11, 0.946), 0.003)
    heap.block("server caddy", (x - 0.225, y - 0.185, 0.937), (x - 0.105, y + 0.185, 0.951), 0.004)
    for row in range(5):
        for key in range(15):
            px, py = x - 0.213 + row * 0.0205, y - 0.166 + key * 0.0225
            heap.block("server key", (px, py, 0.951), (px + 0.0165, py + 0.0185, 0.9565), 0.0020)


def water(heap):
    """The cabinet cooled with water: two pipes that come down by its side, each with its
    valve and its drops."""
    side, number = WATER
    x = FIRST + number * RACK + RACK / 2
    for off, mat in ((-0.09, "server blue pipe"), (0.09, "server red pipe")):
        y = AISLE / 2 + 0.34
        way = [(x + off, y, HIGH), (x + off, y, 2.34), (x + off, y - 0.04, 2.20), (x + off, y - 0.04, TALL)]  # fmt: skip
        heap.pipe(mat, way, 0.019, 12)
        heap.turned("server chrome", (x + off, y, 2.52), [(0.019, -0.03), (0.030, -0.026), (0.030, 0.026), (0.019, 0.03)], 16)  # fmt: skip
        heap.pipe(
            "server chrome", [(x + off, y - 0.03, 2.52), (x + off, y - 0.075, 2.52)], 0.006, 8
        )
        heap.block(mat, (x + off - 0.045, y - 0.085, 2.512), (x + off + 0.045, y - 0.072, 2.528), 0.003)  # fmt: skip


def made(seed=2006):
    heap, rng = Heap(long=1.8, along=0), np.random.default_rng(seed)
    shell(heap, rng)
    heap.lining("server frame", *WAY_IN)
    names, star = [], None
    for side in range(2):
        for number in range(MANY):
            one = Cabinet(heap, np.random.default_rng(seed + 100 * side + number), side, number)
            names.append((one.words, *one.at(RACK / 2, TALL - 0.026, -0.0005), one.out))
            star = one.star or star
    cart(heap)
    water(heap)
    return heap, names, star


def solid():
    """What one bumps into: left, bottom, right and top of each thing."""
    half, end = WIDE / 2, FIRST + MANY * RACK
    a, b, _top = SERVICE
    walls = [(0.0, half, a, half + 0.2), (b, half, LONG, half + 0.2), (0.0, -half - 0.2, LONG, -half), (LONG, -half, LONG + 0.2, half)]  # fmt: skip
    # On both sides of the door, that is narrower than the room.
    rows = [(FIRST, AISLE / 2, end, half), (FIRST, -half, end, -AISLE / 2)]
    left = FIRST + OPEN[1] * RACK
    pulled = (left, -AISLE / 2, left + RACK, -AISLE / 2 + OUT + 0.02)
    lid = (left + RACK, -AISLE / 2, left + 2 * RACK, -AISLE / 2 + 0.16)
    return [*walls, *rows, pulled, lid, (12.50, 0.20, 13.00, 0.64)]


def check():
    """Every cabinet has its place and leaves the aisle free, and how much there is."""
    heap, names, star = made()
    assert star and len(star.rotors) == 6 and len(star.words) > 60
    assert len(names) == 2 * MANY and len({name for name, *_ in names}) == 2 * MANY
    assert FIRST + MANY * RACK < LONG - 1.4, "there is no room for the cart"
    assert heap.lines(*WAY_IN), "one sees that the wall is hollow"
    gets_to = walked(solid(), (0.40, 0.0))
    assert gets_to(13.40, -0.60) and gets_to(6.20, 0.30), "nobody gets to the end"
    for (mat, _stretch), (verts, _faces) in heap.parts.items():
        points = np.concatenate(verts)
        assert np.isfinite(points).all(), mat
        assert abs(points[:, 1]).max() < WIDE / 2 + 0.01, f"{mat} goes through the wall"
        assert points[:, 2].max() < HIGH + 0.01 and points[:, 2].min() > -0.05, mat
    room = lambda x, y, z: 0 < x < LONG and abs(y) < WIDE / 2 and 0 < z < HIGH  # noqa: E731
    away = turned_away(heap, ("server wall", "server ceiling"), room)
    assert not away, f"{len(away)} faces look out of the room: {away[:4]}"
    pilots = sum(len(f) // 6 for (mat, _s), (_v, f) in heap.parts.items() if "pilot" in mat)
    print(f"{len(heap.parts)} shapes, {heap.triangles()} triangles and {pilots} pilots")


if __name__ == "__main__":
    check()
