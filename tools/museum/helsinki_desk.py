"""The desk of the room in Helsinki, 1991: a 386 without a brand, its screen of fourteen inches, a
Finnish keyboard, a modem, a lamp and sixteen floppy disks. What is known of that room and what is
made up is in its label: it is a recreation.

    python3 tools/museum/helsinki_desk.py        checks it

Only numbers, in metres: x from the wall of the window towards whoever sits there, y to their right
and z from the floor. `helsinki_room.py` makes it in Blender.
"""

import math

import numpy as np
from heap import Heap, back_to_back, bent

UP = math.pi / 2
# Which way what is written looks: at whoever sits there, and up from the desk to be read by them.
FACING, LYING = (UP, 0.0, UP), (0.0, 0.0, UP)
TOP, DEEP, LONG = 0.74, 0.74, 1.50
# The computer: its front, its middle and its size; and the screen on it.
CASE_X, CASE_Y, CASE = 0.660, 1.020, (0.420, 0.400, 0.160)
SCREEN = (0.264, 0.198)
KEY, SLOPE = 0.01905, math.radians(6.5)
KEYBOARD = (0.735, 0.500)
MODEM, LAMP, MUG = (0.250, 0.300), (0.150, 0.600), (0.480, 0.300)
# Each row of the keyboard from the left: how wide each key is and what it says; without words, a
# gap. They are the 102 of the time, with the letters where Finnish has them.
MAIN = (
    ((1, "Esc"), (1, None), *((1, f"F{k}") for k in range(1, 5)), (0.5, None), *((1, f"F{k}") for k in range(5, 9)), (0.5, None), *((1, f"F{k}") for k in range(9, 13))),
    (*((1, k) for k in "§1234567890+´"), (2, "←")),
    ((1.5, "Tab"), *((1, k) for k in "QWERTYUIOPÅ¨"), (1.5, None)),
    ((1.75, "Caps"), *((1, k) for k in "ASDFGHJKLÖÄ'"), (1.25, None)),
    ((1.25, "Shift"), *((1, k) for k in "<ZXCVBNM,.-"), (2.75, "Shift")),
    ((1.5, "Ctrl"), (1, None), (1.5, "Alt"), (7, ""), (1.5, "AltGr"), (1, None), (1.5, "Ctrl")),
)  # fmt: skip
MIDDLE = (
    ((1, "PrtSc"), (1, "ScrLk"), (1, "Pause")), ((1, "Ins"), (1, "Home"), (1, "PgUp")), ((1, "Del"), (1, "End"), (1, "PgDn")),
    (), ((1, None), (1, "↑")), ((1, "←"), (1, "↓"), (1, "→")),
)  # fmt: skip
PAD = ((), ((1, "Num"), (1, "/"), (1, "*"), (1, "-")), tuple((1, k) for k in "789"), tuple((1, k) for k in "456"), tuple((1, k) for k in "123"), ((2, "0"), (1, ",")))  # fmt: skip


def rounded(corners, soft, many=4):
    """The outline of something with those corners, the way they go round, each of them round."""
    found = []
    for k, here in enumerate(corners):
        here, one, other = (np.array(corners[(k + d) % len(corners)], float) for d in (0, -1, 1))
        a, b = (here + (to - here) / np.linalg.norm(to - here) * soft for to in (one, other))
        for t in np.linspace(0, 1, many):
            found.append(tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * here + t * t * b))
    return found


def rectangle(wide, tall, soft, middle=(0.0, 0.0), many=4):
    (a, b), p, q = middle, wide / 2, tall / 2
    return rounded([(a - p, b - q), (a + p, b - q), (a + p, b + q), (a - p, b + q)], soft, many)


class Desk:
    def __init__(self, seed=1991):
        self.heap, self.rng = Heap(long=3.0, along=1), np.random.default_rng(seed)
        # What is written: the words, how tall, where, which way it looks and what of.
        self.words = []
        self.table()
        self.computer()
        self.screen()
        self.keyboard()
        self.modem()
        self.lamp()
        self.disks()
        self.mug()
        self.small()

    def loft(self, mat, rings, shut=(False, False)):
        """Through those outlines, all of as many points: looking outwards if they turn to the left
        as seen from where they go to. `shut`, whether its first and its last are closed."""
        rings = [np.array(ring, float) for ring in rings]
        self.heap.sheet(mat, [[*ring, ring[0]] for ring in rings])
        for ring, wanted, back in ((rings[0], shut[0], True), (rings[-1], shut[1], False)):
            if wanted:
                around = tuple(range(len(ring)))
                self.heap.add(mat, ring, [around[::-1] if back else around])

    def front(self, mat, x, y, z, wide, tall, out, soft=0.0015):
        """A plate on something that looks at whoever sits there."""
        ring = lambda less, off: [(x + off, y + p, z + q) for p, q in rectangle(wide - less, tall - less, max(soft, 0.0004))]  # noqa: E731, E501  # fmt: skip
        self.loft(mat, [ring(0.0, 0.0), ring(0.0, out * 0.6), ring(abs(out) * 0.8, out)], (False, True))  # fmt: skip

    def table(self):
        """Of chipboard with a sheet of birch and its edges of the same: two sides, a board behind
        and three drawers. It is worn where the wrists go."""
        heap = self.heap
        heap.block("hki birch", (0.0, 0.0, TOP - 0.025), (DEEP, LONG, TOP), 0.0025)
        for y in (0.030, LONG - 0.048):
            heap.block("hki birch", (0.030, y, 0.0), (DEEP - 0.050, y + 0.018, TOP - 0.0255), 0.0015)  # fmt: skip
        heap.block("hki birch", (0.050, 0.0485, 0.330), (0.066, LONG - 0.0485, TOP - 0.026), 0.0015)
        a, b = LONG - 0.450, LONG - 0.0485
        heap.block("hki birch", (0.070, a - 0.018, 0.0), (DEEP - 0.050, a, TOP - 0.0255), 0.0015)
        for k, (low, high) in enumerate(((0.070, 0.330), (0.334, 0.520), (0.524, 0.708))):
            # The one in the middle was never shut all the way.
            out = 0.026 if k == 1 else 0.0
            heap.block("hki birch", (DEEP - 0.068 + out, a + 0.003, low), (DEEP - 0.050 + out, b - 0.003, high), 0.0018)  # fmt: skip
            heap.box("hki dark", (0.080, a + 0.004, low + 0.004), (DEEP - 0.069 + out, b - 0.004, high - 0.012))  # fmt: skip
            heap.pipe("hki steel", bent([(DEEP - 0.050 + out, (a + b) / 2 + p, (low + high) / 2 + 0.02) if abs(p) > 0.047 else (DEEP - 0.026 + out, (a + b) / 2 + p, (low + high) / 2 + 0.02) for p in (-0.048, -0.046, 0.046, 0.048)], 6), 0.0040, 10)  # fmt: skip

    # -- the computer ----------------------------------------------------------------------------

    def computer(self):
        """A case of bent sheet, painted, and a front of plastic that has gone yellow sooner."""
        heap, (deep, wide, tall) = self.heap, CASE
        x, y, z = CASE_X, CASE_Y, TOP + 0.010
        for a in (-1, 1):
            for b in (0.045, deep - 0.045):
                heap.turned("hki rubber", (x - b, y + a * (wide / 2 - 0.04), TOP), [(0.0, 0.0), (0.010, 0.0), (0.009, 0.0102), (0.0, 0.0102)], 16)  # fmt: skip
        heap.block("hki sheet", (x - deep, y - wide / 2 + 0.002, z), (x - 0.0205, y + wide / 2 - 0.002, z + tall - 0.012), 0.0022)  # fmt: skip
        ring = lambda less, off: [(x + off, y + p, z + (tall - 0.010) / 2 + q) for p, q in rectangle(wide - less, tall - 0.010 - less, 0.0050 - less * 0.2, many=6)]  # noqa: E731, E501  # fmt: skip
        self.loft("hki plastic", [ring(0.0, -0.022), ring(0.0, -0.004), ring(0.0025, -0.001), ring(0.007, 0.0)], (True, True))  # fmt: skip
        # Three bays: a drive for the big disks, a lid that was never taken off and one for the small.
        for kind, foot, high, long in (("big", 0.100, 0.0415, 0.147), ("lid", 0.0565, 0.0415, 0.147), ("small", 0.0205, 0.0255, 0.1015)):  # fmt: skip
            p, q = y + 0.105, z + foot + high / 2
            self.front("hki dark", x, p, q, long + 0.0022, high + 0.0022, 0.0003, 0.001)
            self.front("hki drive" if kind != "lid" else "hki plastic", x + 0.0002, p, q, long, high, 0.0028)  # fmt: skip
            f = x + 0.0031
            if kind == "big":
                self.front("hki dark", f, p, q + 0.0040, long - 0.012, 0.0042, 0.0002, 0.0008)
                heap.block("hki drive", (f, p - 0.010, q - 0.0110), (f + 0.0110, p + 0.010, q + 0.0085), 0.0018)  # fmt: skip
                self.front("hki led off", f, p - 0.060, q - 0.012, 0.0060, 0.0030, 0.0010, 0.0008)
            elif kind == "small":
                self.front("hki dark", f, p, q + 0.0035, long - 0.009, 0.0036, 0.0002, 0.0008)
                self.front("hki plastic", f, p + 0.036, q - 0.0055, 0.0125, 0.0055, 0.0030, 0.0010)
                self.front("hki led off", f, p - 0.038, q - 0.0055, 0.0046, 0.0024, 0.0008, 0.0006)
        # What there is to press, on the left: its switch, the two buttons and the lock.
        left = y - 0.120
        self.front("hki dark", x, left - 0.030, z + 0.048, 0.034, 0.034, 0.0004, 0.002)
        self.front("hki red", x + 0.0004, left - 0.030, z + 0.048, 0.030, 0.030, 0.0060, 0.0020)
        for n, (words, much) in enumerate((("TURBO", 0.0030), ("RESET", 0.0045))):
            p = left + 0.014 + 0.026 * n
            self.front("hki dark", x, p, z + 0.0480, 0.0165, 0.0115, 0.0003, 0.0010)
            self.front("hki plastic", x + 0.0002, p, z + 0.0480, 0.0150, 0.0100, much, 0.0010)
            self.words.append((words, 0.0034, (x + 0.0002, p, z + 0.0365), FACING, "hki print"))
        heap.turned("hki steel", (x, left + 0.027, z + 0.0820), [(0.0085, 0.0), (0.0085, 0.0020), (0.0076, 0.0030), (0.0040, 0.0030), (0.0040, 0.0010), (0.0, 0.0010)], 28, "x")  # fmt: skip
        self.front("hki dark", x + 0.0012, left + 0.027, z + 0.0820, 0.0014, 0.0058, 0.0004, 0.0004)
        # How fast it goes, in green, and its three lights.
        self.front("hki dark", x, left - 0.026, z + 0.1130, 0.040, 0.023, 0.0010, 0.0014)
        for n in range(2):
            self.digit(x + 0.0012, left - 0.0345 + 0.0170 * n, z + 0.1130)
        for n, (mat, words) in enumerate((("hki green", "POWER"), ("hki amber", "TURBO"), ("hki led off", "HDD"))):  # fmt: skip
            p = left + 0.012 + 0.0150 * n
            heap.turned(mat, (x, p, z + 0.1150), [(0.0024, 0.0), (0.0024, 0.0014), (0.0017, 0.0026), (0.0, 0.0032)], 18, "x")  # fmt: skip
            self.words.append((words, 0.0030, (x + 0.0002, p, z + 0.1075), FACING, "hki print"))
        # Where it breathes in, under it all.
        for k in range(13):
            self.front("hki dark", x, left - 0.045 + 0.0085 * k, z + 0.0170, 0.0036, 0.0150, 0.0003, 0.0014)  # fmt: skip

    def digit(self, x, y, z, high=0.0130, wide=0.0068):
        """A three, of seven strokes: the two on the left are off."""
        slant = 0.10
        for p, q, lying, lit in ((0, 1, 1, 1), (0, 0, 1, 1), (0, -1, 1, 1), (1, 0.5, 0, 1), (1, -0.5, 0, 1), (-1, 0.5, 0, 0), (-1, -0.5, 0, 0)):  # fmt: skip
            a, b = p * wide / 2 + q * high / 2 * slant, q * high / 2
            long, thick = (wide * 0.40, 0.0007) if lying else (0.0007, high * 0.20)
            corner = [(a - long, b - thick), (a + long, b - thick), (a + long, b + thick), (a - long, b + thick)]  # fmt: skip
            self.heap.add("hki seven" if lit else "hki led off", [(x, y + s, z + t) for s, t in corner], [(0, 1, 2, 3)])  # fmt: skip

    def screen(self):
        """A tube of fourteen inches in its box: round in front, narrower behind, on a foot that
        turns. The glass is part of a ball, and what is written is on it."""
        heap = self.heap
        x, y = CASE_X - 0.020, CASE_Y
        foot = TOP + 0.010 + CASE[2] - 0.012
        heap.turned("hki plastic", (x - 0.190, y, foot), [(0.0, 0.0), (0.118, 0.0), (0.120, 0.004), (0.118, 0.010), (0.100, 0.016), (0.075, 0.019), (0.0, 0.019)], 60)  # fmt: skip
        heap.turned("hki plastic", (x - 0.190, y, foot + 0.0192), [(0.070, 0.0), (0.082, 0.004), (0.096, 0.016), (0.0, 0.016)], 60)  # fmt: skip
        wide, tall = 0.352, 0.312
        z = foot + 0.034 + tall / 2
        self.middle = z + 0.012

        def ring(off, p, q, soft, lift=0.0):
            return [(x + off, y + a, z + b + lift) for a, b in rectangle(p, q, soft, many=8)]

        # From behind to the front, over its edge and in as far as the glass.
        self.loft("hki plastic", [ring(-0.365, 0.190, 0.150, 0.016, 0.004), ring(-0.358, 0.204, 0.164, 0.022, 0.004), ring(-0.235, 0.262, 0.226, 0.026, 0.002), ring(-0.212, 0.318, 0.284, 0.022), ring(-0.070, 0.336, 0.300, 0.020), ring(-0.066, 0.334, 0.298, 0.020)], (True, False))  # fmt: skip
        over = (0.0, 0.012)
        hole = [(0.0, 0.0), (-0.006, 0.010), (-0.017, 0.016), (-0.026, 0.018)]
        rings = [ring(-0.066, 0.334, 0.298, 0.020), ring(-0.064, wide, tall, 0.018), ring(-0.010, wide, tall, 0.018), ring(-0.003, wide - 0.004, tall - 0.004, 0.017), ring(0.0, wide - 0.014, tall - 0.014, 0.014)]  # fmt: skip
        rings += [ring(off, SCREEN[0] + 0.034 - 2 * less, SCREEN[1] + 0.034 - 2 * less, 0.020, over[1]) for off, less in hole]  # fmt: skip
        self.loft("hki plastic", rings)
        # The glass, of as big a ball as those of then.
        p, q = SCREEN[0] / 2 + 0.006, SCREEN[1] / 2 + 0.006
        grid = [[(x + self.glass(a, b), y + a, self.middle + b) for a in np.linspace(-p, p, 25)] for b in np.linspace(-q, q, 19)]  # fmt: skip
        heap.sheet("hki glass", grid)
        self.face = x
        # What Linux 0.01 has written (`boot.s` and `hd.c`) while it mounts its disk. What comes next
        # is how many blocks, i-nodes and buffers there are: nobody knows how many his had.
        for n, words in enumerate(("Loading system ...", "", "Partition tables ok.")):
            if words:
                self.line(words, n)
        a, b = -SCREEN[0] / 2 + 0.0184, SCREEN[1] / 2 - 0.0225 - 0.0078 * 3
        self.front("hki phosphor", x + self.glass(a, b) + 0.0004, y + a, self.middle + b - 0.0022, 0.0030, 0.0009, 0.0001, 0.0002)  # fmt: skip
        # Its button, its light and two wheels, under the glass on the right.
        low = z - tall / 2 + 0.020
        self.front("hki dark", x, y + 0.140, low, 0.0200, 0.0120, 0.0003, 0.0010)
        self.front("hki plastic", x + 0.0002, y + 0.140, low, 0.0185, 0.0105, 0.0040, 0.0012)
        heap.turned("hki green", (x - 0.0002, y + 0.121, low), [(0.0016, 0.0), (0.0016, 0.0010), (0.0, 0.0016)], 16, "x")  # fmt: skip
        for k in range(2):
            heap.turned("hki drive", (x - 0.0060, y + 0.070 + 0.022 * k, low - 0.0025), [(0.0, 0.0), (0.0085, 0.0), (0.0090, 0.0006), (0.0090, 0.0044), (0.0085, 0.0050), (0.0, 0.0050)], 40)  # fmt: skip
        # Where the heat goes out, on its back.
        for k in range(15):
            p = -0.105 + 0.015 * k
            heap.box("hki dark", (x - 0.200, y + p - 0.0028, z + 0.1425), (x - 0.090, y + p + 0.0028, z + 0.1470))  # fmt: skip

    def glass(self, a, b, ball=0.62):
        """How far behind the front the glass is, so far from its middle."""
        return -0.0165 - (ball - math.sqrt(ball * ball - a * a - b * b))

    def line(self, words, row):
        """A row of the eighty by twenty-five: each letter in its place, on the glass."""
        wide, tall = (SCREEN[0] - 0.034) / 80, 0.0078
        for k, letter in enumerate(words):
            if letter != " ":
                a, b = -SCREEN[0] / 2 + 0.0170 + wide * (k + 0.5), SCREEN[1] / 2 - 0.0225 - tall * row  # fmt: skip
                self.words.append((letter, 0.0052, (self.face + self.glass(a, b) + 0.0005, CASE_Y + a, self.middle + b), FACING, "hki phosphor"))  # fmt: skip

    # -- the keyboard ----------------------------------------------------------------------------

    def keyboard(self):
        """Of the 102 keys there were, each with its top hollowed by a finger."""
        x, y = KEYBOARD
        deep, wide = 0.178, 0.468
        z = TOP + 0.004
        high = lambda back: 0.0170 + back * math.tan(SLOPE)  # noqa: E731
        ring = lambda less, h: [(x - deep / 2 + p, y + q, z + (0.0 if h is None else high(deep / 2 - p) + h)) for p, q in rectangle(deep - less, wide - less, 0.008)]  # noqa: E731, E501  # fmt: skip
        self.loft("hki plastic", [ring(0.004, None), ring(0.0, -0.010), ring(0.0, -0.0020), ring(0.004, 0.0)], (True, True))  # fmt: skip
        left = y - 11.25 * KEY
        for block, start in ((MAIN, 0.0), (MIDDLE, 15.25), (PAD, 18.5)):
            for row, keys in enumerate(block):
                # The row of the F keys stands apart from the others.
                back = (5 - row) * KEY + 0.031 + (0.5 * KEY if row == 0 else 0.0)
                at = start
                for size, words in keys:
                    if words is not None:
                        self.key(x - back, left + (at + size / 2) * KEY, size * KEY, KEY, z + high(back), words, row)  # fmt: skip
                    at += size
        # The two tall ones of the pad, and the one that is like an L.
        for row, words in ((2, "+"), (4, "↵")):
            back = (4.5 - row) * KEY + 0.031
            self.key(x - back, left + 22.0 * KEY, KEY, 2 * KEY, z + high(back), words, row)
        back = 3 * KEY + 0.031
        a, b, c, d = (left + k * KEY for k in (13.5, 13.75, 15.0, 15.0))
        near, step, far = x - back + KEY * 1.0, x - back, x - back - KEY * 1.0
        shape = lambda less: [(near - less, b + less), (near - less, d - less), (far + less, c - less), (far + less, a + less), (step - less, a + less), (step - less, b + less)]  # noqa: E731, E501  # fmt: skip
        self.cap(shape, z + high(back))
        self.words.append(("↵", 0.0060, (far + 0.012, c - 0.0145, z + high(back + KEY * 0.5) + 0.0084), (SLOPE, 0.0, UP), "hki print"))  # fmt: skip
        # Its three lights, and the wire that goes behind.
        for k, lit in enumerate((True, False, False)):
            back = 5.5 * KEY + 0.031
            self.heap.turned("hki green" if lit else "hki led off", (x - back, left + (19.2 + k) * KEY, z + high(back) - 0.0002), [(0.0019, 0.0), (0.0019, 0.0010), (0.0, 0.0020)], 16)  # fmt: skip
            self.words.append((("Num", "Caps", "Scroll")[k], 0.0026, (x - back + 0.0052, left + (19.2 + k) * KEY, z + high(back - 0.005) + 0.0002), (SLOPE, 0.0, UP), "hki print"))  # fmt: skip
        coil = [(0.560, 0.640, TOP + 0.012), (0.500, 0.665, TOP + 0.006), (0.400, 0.700, TOP + 0.004), (0.250, 0.740, TOP + 0.004), (0.140, 0.860, TOP + 0.004), (0.090, 0.960, TOP + 0.020)]  # fmt: skip
        self.heap.pipe("hki wire", bent(coil, 8), 0.0026, 10, shut=True)

    def key(self, x, y, wide, deep, z, words, row):
        shape = lambda less: [(x + deep / 2 - less, y - wide / 2 + less), (x + deep / 2 - less, y + wide / 2 - less), (x - deep / 2 + less, y + wide / 2 - less), (x - deep / 2 + less, y - wide / 2 + less)]  # noqa: E731, E501  # fmt: skip
        self.cap(shape, z, words == "")
        if words:
            one = len(words) == 1
            size = 0.0056 if one else 0.0032
            p, q = (0.0018, -0.0026) if one and wide < 1.2 * KEY else (0.0, 0.0)
            if not one and wide > 1.2 * KEY:
                q = -wide / 2 + 0.0045 + 0.0010 * len(words)
            self.words.append((words, size, (x - p, y + q, z + p * math.tan(SLOPE) + 0.00845), (SLOPE, 0.0, UP), "hki print"))  # fmt: skip

    def cap(self, shape, z, full=False):
        """A key, from its foot: narrower the higher, and its top hollow. The space bar is the other
        way round."""
        middle = np.mean(shape(0.0), axis=0)
        slope = lambda p: (middle[0] - p) * math.tan(SLOPE)  # noqa: E731
        rows = []
        for less, up, soft in ((0.0005, 0.0010, 0.0012), (0.0012, 0.0052, 0.0014), (0.0026, 0.0080, 0.0022), (0.0032, 0.0084, 0.0022), (0.0052, 0.0087 if full else 0.0083, 0.0012)):  # fmt: skip
            rows.append([(p, q, z + up + slope(p)) for p, q in rounded(shape(less), soft)])
        self.loft("hki key", rows, (False, True))

    # -- what is beside it -----------------------------------------------------------------------

    def modem(self):
        """Its box, with a row of lights that say what the line does."""
        heap, (x, y) = self.heap, MODEM
        z = TOP + 0.004
        heap.block(
            "hki sheet", (x - 0.200, y - 0.080, z), (x - 0.0065, y + 0.080, z + 0.040), 0.003
        )
        self.front("hki dark", x - 0.0065, y, z + 0.020, 0.158, 0.038, 0.0060, 0.0020)
        for k, (words, lit) in enumerate((("HS", 1), ("AA", 0), ("CD", 1), ("OH", 1), ("RD", 1), ("SD", 0), ("TR", 1), ("MR", 1))):  # fmt: skip
            p = y - 0.056 + 0.016 * k
            self.front("hki ruby" if lit else "hki led off", x - 0.0006, p, z + 0.0225, 0.0050, 0.0026, 0.0009, 0.0006)  # fmt: skip
            self.words.append((words, 0.0036, (x - 0.0002, p, z + 0.0130), FACING, "hki pale print"))  # fmt: skip
        heap.pipe("hki wire", bent([(x - 0.199, y - 0.03, z + 0.018), (0.030, y - 0.05, z + 0.014), (0.012, y - 0.12, TOP + 0.004), (0.006, y - 0.20, TOP + 0.003)], 8), 0.0022, 10, shut=True)  # fmt: skip

    def tilted(self, mat, at, way, profile, steps=40):
        """What is turned on a lathe, along any way."""
        own = Heap(long=99.0, along=0)
        own.turned(mat, (0.0, 0.0, 0.0), profile, steps)
        way = np.array(way, float) / np.linalg.norm(way)
        side = np.cross((0.0, 1.0, 0.0), way)
        side /= np.linalg.norm(side)
        turn = np.stack([side, np.cross(way, side), way], axis=1)
        for (name, _stretch), (verts, faces) in own.parts.items():
            self.heap.add(name, np.concatenate(verts) @ turn.T + np.array(at), faces)

    def lamp(self):
        """One of those with springs: a heavy foot, two pairs of bars and a shade of enamel."""
        heap, (x, y) = self.heap, LAMP
        heap.turned("hki enamel", (x, y, TOP), [(0.0, 0.0), (0.086, 0.0), (0.088, 0.004), (0.086, 0.016), (0.078, 0.022), (0.020, 0.026), (0.012, 0.030), (0.012, 0.052), (0.0, 0.054)], 64)  # fmt: skip
        foot, elbow, head = np.array((x, y, TOP + 0.050)), np.array((x - 0.035, y + 0.020, TOP + 0.330)), np.array((0.400, 0.540, TOP + 0.500))  # fmt: skip
        across = np.array((0.0, 0.0085, 0.0))
        for one, other in ((foot, elbow), (elbow, head)):
            for hand in (-1, 1):
                heap.pipe("hki steel", [one + across * hand, other + across * hand], 0.0032, 12, shut=True)  # fmt: skip
            # And its spring, along the first third.
            way, long = (other - one) / np.linalg.norm(other - one), 0.095
            side = np.cross(way, (0.0, 1.0, 0.0))
            side /= np.linalg.norm(side)
            up = np.cross(side, way)
            turns = 22
            coil = [one + side * 0.013 + way * (0.030 + long * t) + 0.0042 * (math.cos(2 * math.pi * turns * t) * side + math.sin(2 * math.pi * turns * t) * up) for t in np.linspace(0, 1, turns * 10 + 1)]  # fmt: skip
            heap.pipe("hki steel", coil, 0.0007, 5, shut=True)
        for at in (elbow, head):
            heap.turned("hki enamel", at - (0.0, 0.016, 0.0), [(0.0, 0.0), (0.011, 0.0), (0.012, 0.002), (0.012, 0.030), (0.011, 0.032), (0.0, 0.032)], 28, "y")  # fmt: skip
        way = np.array((0.40, -0.10, -1.0))
        way /= np.linalg.norm(way)
        shade = [(0.0, -0.006), (0.021, -0.006), (0.024, 0.0), (0.024, 0.046), (0.034, 0.056), (0.066, 0.120), (0.073, 0.140), (0.0745, 0.1415), (0.0735, 0.1400), (0.0650, 0.1195), (0.0330, 0.0575)]  # fmt: skip
        self.tilted("hki enamel", head, way, shade[:8], 64)
        self.tilted("hki white", head, way, [*shade[7:], (0.0, 0.0560)], 64)
        self.tilted("hki bulb", head, way, [(0.012, 0.0565), (0.014, 0.070), (0.027, 0.092), (0.030, 0.108), (0.024, 0.124), (0.012, 0.133), (0.0, 0.1355)], 36)  # fmt: skip
        self.bulb, self.shines = head + way * 0.112, way
        heap.pipe("hki wire", bent([(x - 0.080, y, TOP + 0.006), (0.040, y + 0.03, TOP + 0.003), (0.004, y + 0.05, TOP + 0.003), (-0.010, y + 0.06, TOP - 0.06)], 8), 0.0024, 10, shut=True)  # fmt: skip

    def disks(self):
        """The sixteen that MINIX came in, in two heaps nobody squared, and a last one apart."""
        for n in range(16):
            heap_, k = (0, n) if n < 9 else (1, n - 9)
            if n == 15:
                x, y, z, turn = 0.560, 0.120, TOP, 0.5
            else:
                x, y = ((0.480, 0.110), (0.375, 0.085))[heap_]
                x, y = x + self.rng.normal(0, 0.0022), y + self.rng.normal(0, 0.0022)
                z, turn = TOP + 0.0034 * k, self.rng.normal(0.06, 0.05)
            self.disk(x, y, z + 0.0001, turn, n + 1)

    def disk(self, x, y, z, turn, number):
        """Of three and a half inches: its shell, the shutter of steel and a label with its number."""
        c, s = math.cos(turn), math.sin(turn)
        there = lambda p, q, h: (x + p * c - q * s, y + p * s + q * c, z + h)  # noqa: E731
        shape = [(0.047, -0.045), (0.047, 0.045), (-0.043, 0.045), (-0.047, 0.041), (-0.047, -0.045)]  # fmt: skip
        small = lambda k: rounded([(p * k, q * k) for p, q in shape], 0.0018, 3)  # noqa: E731
        self.loft("hki disk", [[there(p, q, h) for p, q in small(k)] for k, h in ((0.994, 0.0), (1.0, 0.0004), (1.0, 0.0029), (0.994, 0.0033))], (True, True))  # fmt: skip
        plate = lambda mat, a, b, w, d, h: self.heap.add(mat, [there(p, q, h) for p, q in ((a - w, b - d), (a + w, b - d), (a + w, b + d), (a - w, b + d))], [(0, 1, 2, 3)])  # noqa: E731, E501  # fmt: skip
        plate("hki steel", -0.0315, 0.004, 0.0150, 0.0240, 0.00345)
        plate("hki paper", 0.0180, 0.0, 0.0260, 0.0350, 0.00342)
        for words, size, p in (("MINIX", 0.0085, 0.004), (f"{number} / 16", 0.0070, 0.020)):
            self.words.append((words, size, there(p, 0.0, 0.0035), (0.0, 0.0, UP + turn), "hki pen"))  # fmt: skip

    def mug(self):
        """Half full, cold, and the rings of others beside it."""
        heap, (x, y) = self.heap, MUG
        heap.turned("hki china", (x, y, TOP), [(0.0, 0.002), (0.026, 0.002), (0.027, 0.0), (0.030, 0.0), (0.0385, 0.008), (0.0405, 0.020), (0.0405, 0.088), (0.0397, 0.0905), (0.0385, 0.0900), (0.0375, 0.086), (0.0375, 0.0440)], 72)  # fmt: skip
        heap.turned("hki coffee", (x, y, TOP + 0.0440), [(0.0376, 0.0), (0.0, 0.0002)], 72)
        handle = [(x + 0.012, y + 0.0385, TOP + 0.076), (x + 0.016, y + 0.056, TOP + 0.077), (x + 0.019, y + 0.067, TOP + 0.060), (x + 0.018, y + 0.064, TOP + 0.037), (x + 0.012, y + 0.0385, TOP + 0.024)]  # fmt: skip
        heap.pipe("hki china", bent(handle, 8), 0.0056, 16)

    def pen(self, x, y, z, turn, mat, long=0.138, r=0.0036):
        """Without its cap, that nobody finds."""
        c, s = math.cos(turn), math.sin(turn)
        there = lambda far: (x + far * c, y + far * s, z + r)  # noqa: E731
        self.heap.pipe(mat, [there(k) for k in (0.0, 0.0004, long - 0.018, long - 0.004)], [r * 0.8, r, r, r * 0.42], 14, shut=True)  # fmt: skip
        self.heap.pipe("hki steel", [there(long - 0.0041), there(long)], [r * 0.40, r * 0.12], 10, shut=True)  # fmt: skip

    def small(self):
        """What is left on a desk by whoever has had the lid of that computer off: its four screws in
        an ashtray, the screwdriver, what was written down and what was in a pocket."""
        heap, rng = self.heap, self.rng
        x, y = 0.300, 1.370
        heap.turned("hki amber glass", (x, y, TOP), [(0.0, 0.0), (0.044, 0.0), (0.048, 0.004), (0.052, 0.024), (0.0505, 0.0262), (0.0455, 0.0250), (0.0400, 0.0090), (0.0, 0.0075)], 64)  # fmt: skip
        for k in range(4):
            a, far = 1.7 * k + 0.4, 0.013 + 0.005 * (k % 2)
            p, q, turn = x + far * math.cos(a), y + far * math.sin(a), rng.uniform(0, 6.28)
            heap.turned("hki steel", (p, q, TOP + 0.0086), [(0.0, 0.0), (0.0034, 0.0), (0.0036, 0.0008), (0.0026, 0.0022), (0.0, 0.0025)], -18)  # fmt: skip
            way = np.array((math.cos(turn), math.sin(turn), 0.0))
            heap.pipe("hki steel", [np.array((p, q, TOP + 0.0104)) + way * d for d in (0.0, 0.0075)], 0.0014, 8, shut=True)  # fmt: skip
        # The screwdriver, of red plastic with its grooves.
        at, way = np.array((0.420, 1.265, TOP + 0.0112)), np.array((math.cos(1.15), math.sin(1.15), 0.0))  # fmt: skip
        heap.pipe("hki red", [at + way * d for d in (0.0, 0.004, 0.020, 0.064, 0.078, 0.084)], [0.0070, 0.0098, 0.0110, 0.0104, 0.0078, 0.0070], -8, shut=True)  # fmt: skip
        blade = np.array((0.0, 0.0, -0.0080))
        heap.pipe("hki steel", [at + way * 0.0835, at + way * 0.150 + blade * 0.7, at + way * 0.166 + blade], [0.0030, 0.0030, 0.0016], 12, shut=True)  # fmt: skip
        # A pad, with where the memory of that machine begins and ends, as its own code has it.
        x, y, turn = 0.560, 1.345, 0.12
        heap.block("hki paper", (x - 0.074, y - 0.052, TOP), (x + 0.074, y + 0.052, TOP + 0.0082), 0.0006, turn)  # fmt: skip
        c, s = math.cos(turn), math.sin(turn)
        for k, words in enumerate(("0x0A0000", "0x100000", "0x200000  end of buffers", "0x800000  = 8 Mb")):  # fmt: skip
            p, q = -0.050 + 0.0170 * k, -0.042 + 0.0021 * len(words)
            self.words.append((words, 0.0078, (x + p * c - q * s, y + p * s + q * c, TOP + 0.0084), (0.0, 0.0, UP + turn), "hki pen"))  # fmt: skip
        self.pen(0.605, 1.300, TOP + 0.0083, 1.05, "hki pen")
        self.pen(0.690, 1.250, TOP, 1.42, "hki red", 0.132)
        self.pen(0.300, 0.400, TOP, 0.75, "hki dark", 0.146, 0.0040)
        # Two tapes in their boxes, one on the other, and what was left of some bus.
        for k, turn in enumerate((0.05, -0.16)):
            z = TOP + 0.0166 * k
            heap.block("hki pane", (0.075, 1.310, z), (0.183, 1.379, z + 0.0160), 0.0010, turn)
            heap.block("hki paper", (0.078, 1.313, z + 0.0161), (0.180, 1.376, z + 0.01645), 0.0001, turn)  # fmt: skip
        for p, q, r, mat in ((0.215, 1.255, 0.0125, "hki steel"), (0.238, 1.272, 0.0105, "hki copper"), (0.226, 1.236, 0.0105, "hki copper")):  # fmt: skip
            heap.turned(mat, (p, q, TOP), [(0.0, 0.0), (r - 0.0002, 0.0), (r, 0.0003), (r, 0.0015), (r - 0.0004, 0.0018), (r - 0.0012, 0.0016), (0.0, 0.0016)], 40)  # fmt: skip
        # Where other mugs stood.
        for p, q in ((0.520, 0.395), (0.440, 0.470), (0.452, 0.484)):
            heap.turned("hki stain", (p, q, TOP), [(0.0302, 0.00025), (0.0281, 0.00025)], 56)


def check():
    # What stands on it, each in its own place: left, near the window, and right, towards one.
    things = {
        "case": (CASE_X - CASE[0], CASE_Y - CASE[1] / 2, CASE_X + 0.012, CASE_Y + CASE[1] / 2),
        "keyboard": (KEYBOARD[0] - 0.178, KEYBOARD[1] - 0.234, *np.add(KEYBOARD, (0.0, 0.234))),
        "modem": (MODEM[0] - 0.200, MODEM[1] - 0.080, MODEM[0], MODEM[1] + 0.080),
        "lamp": (*np.subtract(LAMP, 0.088), *np.add(LAMP, 0.088)),
        "mug": (MUG[0] - 0.041, MUG[1] - 0.041, MUG[0] + 0.041, MUG[1] + 0.073),
        "disks": (0.325, 0.030, 0.530, 0.165),
        "ashtray": (0.248, 1.318, 0.352, 1.422),
        "pad": (0.480, 1.283, 0.640, 1.407),
        "tapes": (0.068, 1.300, 0.190, 1.390),
    }
    for one, (a, b, c, d) in things.items():
        for other, (e, f, g, h) in things.items():
            apart = one == other or c <= e or g <= a or d <= f or h <= b
            assert apart, f"the {one} is in the {other}"
    desk = Desk()
    for (mat, _stretch), (verts, _faces) in desk.heap.parts.items():
        points = np.concatenate(verts)
        assert np.isfinite(points).all(), mat
        assert points[:, 0].min() > -0.02 and points[:, 0].max() < DEEP + 0.03, mat
        assert points[:, 1].min() > -0.01 and points[:, 1].max() < LONG + 0.01, mat
        assert points[:, 2].min() > -0.01 and points[:, 2].max() < TOP + 0.62, mat
    twice = back_to_back(desk.heap)
    assert not twice, twice
    # The 102 of then, each once: four of them come out apart from the rows.
    keys = sum(words is not None for block in (MAIN, MIDDLE, PAD) for row in block for _, words in row)  # fmt: skip
    assert keys + 3 == 102, keys + 3
    print(f"{len(desk.heap.parts)} shapes, {desk.heap.triangles()} triangles and {len(desk.words)} words")  # fmt: skip


if __name__ == "__main__":
    check()
