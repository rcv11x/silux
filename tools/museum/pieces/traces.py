"""What people leave behind in a museum, and what an old building does by itself: the
ticket desk with its plan on the wall, the visitors' book and a child's drawing, an
umbrella, a glove, an audio guide, the guard's flask, emptier in each room, the
bucket under the leak, the wet floor, and the fuse box and the taped cable that
throw sparks.

Made as in `tapes_things.py`: square on, facing -Y, with `at` the middle of the
foot, or of the back on a wall.
"""

import math

import bpy
import numpy as np
import plan
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, emission, lathe, material, rod, smooth, tube

from pieces import hand, supper
from pieces.great_sketches import shot
from pieces.parts import MAKER, Facing
from pieces.tapes_things import UPRIGHT, Room

SHOT = shot((0.0, -2.4, 1.55), (0.0, 0.0, 0.95), 28)


def more_materials():
    return {
        "bakelite": material("office bakelite", (0.020, 0.0105, 0.0070), 0.20),
        "copper": material("office copper", (0.72, 0.33, 0.17), 0.32, 1.0),
        "brass": material("office brass", (0.62, 0.42, 0.17), 0.28, 1.0),
        "china": material("office china", (0.56, 0.54, 0.48), 0.22),
        "yellow": material("office yellow", (0.560, 0.330, 0.020), 0.38),
        "zinc": material("office zinc", (0.30, 0.31, 0.31), 0.42, 0.85),
        "wet": material("office water", (0.004, 0.006, 0.007), 0.035),
        "wool": knitting("mitten wool", (0.210, 0.026, 0.022)),
        "darn": knitting("mitten darn", (0.052, 0.062, 0.105)),
        # The lines of a page, that are hardly seen.
        "rule": material("office page ink", (0.33, 0.39, 0.46), 0.95),
        "nylon": material("office nylon", (0.012, 0.016, 0.034), 0.42),
        "cane": material("office cane", (0.180, 0.082, 0.030), 0.30),
        "string": material("office string", (0.430, 0.395, 0.320), 0.88),
        "old string": material("office old string", (0.225, 0.198, 0.150), 0.82),
        "ribbon": material("office ribbon", (0.260, 0.018, 0.022), 0.55),
        "tape": material("office tape", (0.030, 0.026, 0.020), 0.70),
        "cloth": material("office flex", (0.105, 0.072, 0.036), 0.90),
        "wax 0": material("office wax red", (0.420, 0.050, 0.030), 0.55),
        "wax 1": material("office wax blue", (0.040, 0.110, 0.360), 0.55),
        "wax 2": material("office wax green", (0.050, 0.240, 0.070), 0.55),
        "wax 3": material("office wax sun", (0.620, 0.360, 0.030), 0.55),
        "ember": emission("office ember", (1.0, 0.34, 0.06), 1.2),
    }


def knitting(name, tone):
    """Wool: darker down between its stitches, and paler where it has been rubbed."""
    g = surfaces.Graph(name)
    stands_out = g.between(g.geometry.outputs["Pointiness"], 0.46, 0.55)
    # Not black down there: what light doesn't get in is worked out by itself.
    colour = g.blend(stands_out, tuple(c * 0.70 for c in tone), tuple(c * 1.40 for c in tone))
    fluff = g.times(g.noise(0.0022, 3.0), 0.35)
    colour = g.blend(fluff, colour, tuple(min(c * 1.9 + 0.02, 1.0) for c in tone))
    return g.done(g.principled(base_color=colour, roughness=0.95, specular_ior_level=0.15))


class Traces(Room):
    def __init__(self):
        super().__init__()
        self.mats |= more_materials()

    def scrawl(self, points, mat, pen, steps=4):
        return tube("scrawl", points, pen, self.mats[mat], steps)

    # -- the way in -----------------------------------------------------------

    def tickets(self, at):
        """Where one pays: a counter with a roll of each kind of ticket, the bell,
        the tin and the leaflets, and over it, on the wall behind, the plan."""
        self.at = Vector(at)
        self.put("counter", (1.40, 0.46, 0.900), 0, 0, 0.0, "wood", 0.008)
        self.put("counter top", (1.48, 0.54, 0.032), 0, -0.01, 0.900, "wood", 0.006)
        self.put("counter foot", (1.36, 0.42, 0.080), 0, -0.012, 0.0, "black", 0.0)
        for x in (-0.46, 0.0, 0.46):
            self.put("counter panel", (0.40, 0.010, 0.62), x, -0.233, 0.17, "wood", 0.004)
        self.words("ENTRADAS  ·  TICKETS", 0.062, 0, -0.2392, 0.560, "brass", bold=0.0012)
        top = 0.932
        for k, (mat, word) in enumerate((("red", "GENERAL · ADULT"), ("blue", "NIÑOS · CHILD"), ("pale", "GRUPOS · GROUP"))):  # fmt: skip
            x = -0.520 + k * 0.135
            self.put("ticket block", (0.110, 0.060, 0.034 + 0.012 * k), x, -0.100, top, mat, 0.0015, (0, 0, 0.05 * (k - 1)))  # fmt: skip
            self.put("ticket", (0.104, 0.055, 0.0008), x + 0.004, -0.106, top + 0.036 + 0.012 * k, "paper", 0.0, (0.05, 0.08, 0.10 * (k - 1)))  # fmt: skip
            self.words(word, 0.0088, x, -0.108, top + 0.0385 + 0.012 * k, "ink", (0.05, 0.08, 0.10 * (k - 1)))  # fmt: skip
        bell = [(0.040, 0.0), (0.042, 0.004), (0.034, 0.010), (0.036, 0.014), (0.030, 0.032), (0.012, 0.042), (0.005, 0.044), (0.005, 0.052), (0, 0.054)]  # fmt: skip
        self.turned("bell", bell, 0.02, -0.120, top, "brass", steps=36)
        self.put("tin", (0.200, 0.140, 0.075), 0.330, 0.060, top, "green", 0.006, (0, 0, -0.1))
        self.put("tin handle", (0.080, 0.010, 0.008), 0.330, 0.060, top + 0.084, "chrome", 0.003, (0, 0, -0.1))  # fmt: skip
        for k in range(14):
            slip = self.rng.normal(0, 0.004, 2)
            self.put("leaflet", (0.100, 0.210, 0.0022), 0.560 + slip[0], -0.080 + slip[1], top + k * 0.0023, "paper", 0.0,
                     (0, 0, self.rng.normal(0, 0.04)))  # fmt: skip
        self.words("MUSEO DE", 0.0125, 0.560, -0.030, top + 0.0334, "ink", (0, 0, 0))
        self.words("INFORMÁTICA", 0.0125, 0.560, -0.047, top + 0.0334, "ink", (0, 0, 0))
        self.words("COMPUTER MUSEUM", 0.0072, 0.560, -0.062, top + 0.0334, "red", (0, 0, 0))
        # What it costs, in a frame that stands.
        lean = (-0.22, 0, 0)
        self.put("price", (0.190, 0.008, 0.150), 0.160, 0.110, top, "black", 0.003, lean)
        self.put("price", (0.174, 0.002, 0.134), 0.160, 0.1045, top + 0.009, "paper", 0.0, lean)
        turn = Matrix.Rotation(-0.22, 3, "X")
        flat = (turn @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
        for k, words in enumerate(("General  4 €", "Niños  2 €", "Lunes, gratis", "Mondays free")):
            spot = Vector((0.160, 0.1045, top + 0.009)) + turn @ Vector((0, -0.0012, 0.112 - k * 0.027))  # fmt: skip
            self.words(words, 0.0165, *spot, "ink" if k < 3 else "red", flat)
        # Behind it, a stool nobody has put away.
        self.turned("stool", [(0.150, 0.600), (0.160, 0.612), (0.150, 0.632), (0, 0.636)], 0.30, 0.0, 0.0, "red", steps=36)  # fmt: skip

    def map(self, at):
        """The museum as `plan.py` has it, and where one is."""
        self.at = Vector(at)
        wide, high = 1.12, 1.24
        self.put("map frame", (wide, 0.030, high), 0, -0.015, -high / 2, "wood", 0.006)
        self.put("map", (wide - 0.07, 0.004, high - 0.07), 0, -0.030, -high / 2 + 0.035, "paper", 0.0)  # fmt: skip
        y, scale = -0.0330, 0.0305
        x0, z0 = -28.0 * scale / 2, -0.545

        def on(px, py):
            return x0 + px * scale, z0 + py * scale

        tones = {"guard": "wax 2", "valves": "wax 3", "tapes": "wax 1", "courtyard": "pale"}
        names = {"guard": ("Guardia", "Guard"), "valves": ("Las válvulas", "Vacuum tubes"), "tapes": ("Las cintas", "Tapes"),
                 "courtyard": ("El patio", "Courtyard")}  # fmt: skip
        for name, (left, bottom, right, top, _h) in plan.ROOMS.items():
            (a, c), (b, d) = on(left, bottom), on(right, top)
            strip = 0.016
            self.put("map room", (b - a - 0.01, 0.0006, strip), (a + b) / 2, y + 0.0006, d - strip - 0.008, tones[name], 0.0)  # fmt: skip
            for k, words in enumerate(names[name]):
                self.words(words, 0.0250 - 0.0070 * k, (a + b) / 2, y, d - 0.058 - k * 0.026, "ink")
        for axis, across, start, end, _h, holes in plan.WALLS:
            here = start
            for low, far, sill, _head in [*sorted(holes), (end, end, 1.0, 0)]:
                if sill > 0.01 and far < end:
                    continue
                if low - here > 0.05:
                    if axis == "x":
                        (a, c), (b, _d) = on(here, across), on(low, across)
                        self.put("map wall", (b - a, 0.0010, 0.006), (a + b) / 2, y, c - 0.003, "ink", 0.0)  # fmt: skip
                    else:
                        (a, c), (_b, d) = on(across, here), on(across, low)
                        self.put("map wall", (0.006, 0.0010, d - c), a, y, c, "ink", 0.0)
                here = far
        for _n, _what, (px, py), _along in plan.CASES:
            a, c = on(px, py)
            self.put("map case", (0.018, 0.0008, 0.014), a, y, c - 0.007, "pale", 0.0)
        px, py = on(*plan.LAST_CASE)
        self.put("map case", (0.040, 0.0008, 0.040), px, y, py - 0.020, "ink", 0.0, (0, math.pi / 4, 0))  # fmt: skip
        px, pz = on(9.0, 26.4)
        lathe("map dot", [(0.017, 0.0), (0.017, 0.0016), (0, 0.0020)], self.mats["red"], self.on(px, y, pz), UPRIGHT, 28)  # fmt: skip
        self.scrawl([self.on(px + 0.018, y - 0.0008, pz), self.on(0.03, y - 0.0008, pz - 0.05), self.on(0.055, y - 0.0008, -0.300)], "red", 0.0016)  # fmt: skip
        self.words("Usted está aquí", 0.0300, 0.16, y, -0.318, "red", bold=0.0006)
        self.words("You are here", 0.0220, 0.16, y, -0.350, "red", bold=0.0004)
        self.words("PLANO DEL MUSEO  ·  MUSEUM MAP", 0.0310, 0, y, 0.545, "ink", bold=0.0008)

    # -- the visitors' book ---------------------------------------------------

    def book(self, at):
        """Open where the last ones signed, with its pen on a chain, and on the
        front of the stand what a child drew that afternoon."""
        self.at, rng = Vector(at), np.random.default_rng(2024)
        self.put("stand", (0.40, 0.34, 0.030), 0, 0, 0, "wood", 0.006)
        self.put("stand", (0.110, 0.090, 0.900), 0, 0.02, 0.030, "wood", 0.004)
        lean = math.radians(24)
        tilt = Matrix.Rotation(lean, 3, "X")
        top = Vector((0, 0.0, 0.985))

        def there(x, y, z=0.0):
            return self.at + top + tilt @ Vector((x, y, z))

        rot = tilt.to_euler()
        box("stand", (0.560, 0.400, 0.024), there(0, 0, -0.026), self.mats["wood"], 0.005, rot)
        box("stand", (0.560, 0.018, 0.020), there(0, -0.190, 0.0), self.mats["wood"], 0.004, rot)
        # A moulding under the board, and another step to its foot.
        box("stand", (0.440, 0.290, 0.012), there(0, 0, -0.038), self.mats["wood"], 0.004, rot)
        self.put("stand", (0.180, 0.160, 0.018), 0, 0.02, 0.030, "wood", 0.006)
        box("book cover", (0.496, 0.340, 0.0044), there(0, 0.005, -0.002), self.mats["red"], 0.0014, rot)  # fmt: skip

        def lift(x):
            """How high its leaves are there: they come out of its back, go up at once and from
            there down to their edge, as those of any book that is open by the middle."""
            far = abs(x) / 0.236
            return 0.0050 + 0.0185 * (1 - math.exp(-far * 13)) * (1 - 0.34 * far**1.6)

        across = [0.236 * (k / 26) ** 1.5 for k in range(27)]
        for side in (-1, 1):
            # A few leaves at a time, none quite over the one before, and the last one alone: by
            # its edge one sees that it is all leaves.
            for n in range(7):
                share, slip = (n + 1) / 7, self.rng.uniform(-0.0010, 0.0010, 2)
                wide = 1 - 0.0050 * (n % 3) / 2 + slip[0]
                low, high = -0.155 + slip[1], 0.165 + slip[1]
                rows = [[there(side * x * wide, y, 0.0026 + (lift(x) - 0.0026) * share + (0.0022 * ((x / 0.236) ** 8) * max(0.0, -y / 0.155) if n == 6 and side > 0 else 0.0)) for x in across] for y in np.linspace(low, high, 12)]  # fmt: skip
                many = len(across)
                verts = [p for row in rows for p in row]
                top_of = [(r * many + k, r * many + k + 1, (r + 1) * many + k + 1, (r + 1) * many + k) for r in range(11) for k in range(many - 1)]  # fmt: skip
                under = len(verts)
                thick = tilt @ Vector((0, 0, 0.0022 if n < 6 else 0.0003))
                verts += [p - thick for p in verts]
                rim = [k for k in range(many)] + [r * many + many - 1 for r in range(1, 12)] + [11 * many + k for k in range(many - 2, -1, -1)]  # fmt: skip
                edges = [(rim[k], rim[k + 1]) for k in range(len(rim) - 1)]
                faces = top_of + [(b, a, a + under, b + under) for a, b in edges]
                if side < 0:
                    faces = [face[::-1] for face in faces]
                add("book", smooth(_mesh("book", verts, faces), 40), self.mats["paper"], (0, 0, 0))
        for side, title in ((-1, "LIBRO DE VISITAS"), (1, "VISITORS' BOOK")):
            slope = math.atan((lift(0.150) - lift(0.090)) / 0.060)
            leaf = tilt @ Matrix.Rotation(-side * slope, 3, "Y")
            place = there(side * 0.119, 0.143, lift(0.119)) - self.at
            self.words(title, 0.0110, *(place + leaf @ Vector((0, 0, 0.0005))), "ink", leaf.to_euler())  # fmt: skip
            for row in range(8):
                line = [there(side * x, 0.104 - row * 0.034, lift(x) + 0.00005) for x in np.linspace(0.024, 0.222, 9)]  # fmt: skip
                self.scrawl(line, "rule", 0.00018, 2).data.bevel_resolution = 1
        # The ribbon that keeps the place, out by its foot and over the edge of the board.
        ribbon = [(0.004, 0.060, 0.0066), (0.006, -0.080, 0.0066), (0.010, -0.158, 0.0050), (0.016, -0.186, 0.0125), (0.020, -0.2005, 0.0110), (0.021, -0.2045, -0.0080), (0.018, -0.2060, -0.0500)]  # fmt: skip
        verts = [there(x + off, y, z) for x, y, z in ribbon for off in (-0.0035, 0.0035)]
        faces = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(ribbon) - 1)]
        made = add("book ribbon", smooth(_mesh("book ribbon", verts, faces), 80), self.mats["ribbon"], (0, 0, 0))  # fmt: skip
        made.modifiers.new("Thick", "SOLIDIFY").thickness = 0.0005

        def signed(words, hand_, mat, x, y):
            for line in hand.written(words, hand_):
                points = [there(x + px, y + py, lift(x + px)) for px, py in line]
                self.scrawl(points, mat, hand_.pen, 4)

        # Each in their own hand, and hardly ever right on the line.
        for n, (words, whose, mat) in enumerate(hand.GUESTS):
            side, row = (-1, n) if n < 8 else (1, n - 8)
            x = side * 0.119 - 0.096 + rng.uniform(0.0, 0.040)
            signed(words, whose, mat, x, 0.106 - row * 0.034 + rng.normal(0, 0.0012))
        for row, (words, whose, mat) in enumerate(hand.SAID):
            signed(words, whose, mat, 0.030 + 0.012 * (row % 2), -0.012 - row * 0.043)
        # The pen: its point, its grip, a ring and the button, across the leaf on the right.
        a, b = there(0.176, -0.006, lift(0.176) + 0.0048), there(0.238, -0.118, lift(0.236) + 0.0052)  # fmt: skip
        way = (b - a).normalized()
        lies = way.to_track_quat("Z", "Y").to_euler()
        lathe("pen", [(0.0004, 0.0), (0.0008, 0.0030), (0.0024, 0.0100), (0.0036, 0.0150)], self.mats["chrome"], a, lies, 20)  # fmt: skip
        grip = [(0.0036, 0.0150)] + [(0.0041 - 0.0004 * (k % 2), 0.0160 + 0.0011 * k) for k in range(18)] + [(0.0041, 0.0370), (0.0043, 0.0600), (0.0042, 0.1120), (0.0036, 0.1140)]  # fmt: skip
        lathe("pen", grip, self.mats["blue"], a, lies, 24)
        lathe("pen", [(0.0044, 0.0660), (0.0046, 0.0664), (0.0046, 0.0690), (0.0044, 0.0694)], self.mats["chrome"], a, lies, 24)  # fmt: skip
        lathe("pen", [(0.0036, 0.1140), (0.0028, 0.1150), (0.0026, 0.1230), (0.0018, 0.1240), (0, 0.1240)], self.mats["chrome"], a, lies, 20)  # fmt: skip
        # It is tied to the stand with a chain of little balls, as those of a bank.
        chain = [a + way * 0.1240, there(0.258, -0.160, 0.026), there(0.272, -0.186, 0.004), self.on(0.268, -0.205, 0.800), self.on(0.180, -0.125, 0.690), self.on(0.085, -0.040, 0.780), self.on(0.056, -0.020, 0.850)]  # fmt: skip
        line = [chain[0], *chain, chain[-1]]
        smoothed = [0.5 * (2 * line[k] + (line[k + 1] - line[k - 1]) * t + (2 * line[k - 1] - 5 * line[k] + 4 * line[k + 1] - line[k + 2]) * t**2 + (3 * line[k] - line[k - 1] - 3 * line[k + 1] + line[k + 2]) * t**3) for k in range(1, len(line) - 2) for t in np.linspace(0, 1, 40, endpoint=False)]  # fmt: skip
        ball = [(0.0, -0.0014), (0.0010, -0.0010), (0.0014, 0.0), (0.0010, 0.0010), (0.0, 0.0014)]
        balls, gone, last = self.stamp("chain", ball, "chrome", 8), 0.0, smoothed[0]
        for spot in smoothed[1:]:
            gone += (spot - last).length
            last = spot
            if gone >= 0.0034:
                balls.put(spot, Matrix.Identity(3), 1.0)
                gone = 0.0
        balls.done()
        self.scrawl(chain, "chrome", 0.0004, 8).data.bevel_resolution = 1
        self.drawing()

    def drawing(self):
        """A robot, a sun, and whoever drew it by the hand of somebody taller."""
        z0, y, rng = 0.40, -0.0262, np.random.default_rng(7)
        self.put("drawing", (0.297, 0.0008, 0.210), 0, y + 0.0006, z0, "paper", 0.0, (0, 0.05, 0))
        self.put("drawing tape", (0.045, 0.0010, 0.016), 0, y - 0.0004, z0 + 0.202, "tape", 0.0, (0, -0.2, 0))  # fmt: skip

        def on(px, pz):
            return self.on(px + rng.normal(0, 0.0007), y - 0.0006, z0 + pz + rng.normal(0, 0.0007))

        def ring(cx, cz, r, mat):
            self.scrawl([on(cx + r * math.cos(a), cz + r * math.sin(a)) for a in np.linspace(0, 6.6, 14)], mat, 0.0011)  # fmt: skip

        def line(points, mat):
            self.scrawl([on(*p) for p in points], mat, 0.0011, 3)

        for x, z, w, h in ((-0.030, 0.065, 0.055, 0.050), (-0.022, 0.120, 0.039, 0.030)):
            line([(x, z), (x + w, z), (x + w, z + h), (x, z + h), (x, z)], "wax 1")
        for x in (-0.012, 0.006):
            ring(x, 0.137, 0.0040, "wax 0")
            line([(x, 0.065), (x, 0.040), (x + 0.010, 0.039)], "wax 1")
        line([(-0.030, 0.100), (-0.052, 0.080)], "wax 1")
        line([(0.025, 0.100), (0.046, 0.122)], "wax 1")
        line([(-0.012, 0.126), (0.000, 0.124), (0.010, 0.127)], "wax 0")
        ring(0.110, 0.168, 0.016, "wax 3")
        for k in range(8):
            a = 2 * math.pi * k / 8
            line([(0.110 + 0.021 * math.cos(a), 0.168 + 0.021 * math.sin(a)), (0.110 + 0.032 * math.cos(a), 0.168 + 0.032 * math.sin(a))], "wax 3")  # fmt: skip
        for x, tall, mat in ((-0.105, 0.105, "wax 0"), (-0.076, 0.072, "wax 2")):
            ring(x, tall, 0.0085, mat)
            line([(x, tall - 0.009), (x, 0.060)], mat)
            line([(x - 0.008, 0.039), (x, 0.060), (x + 0.008, 0.039)], mat)
            line([(x - 0.013, tall - 0.024), (x, tall - 0.018), (x + 0.015, 0.070)], mat)
        line([(-0.130, 0.036), (-0.040, 0.038), (0.040, 0.035), (0.130, 0.037)], "wax 2")
        self.words("MI ROBOT", 0.0160, 0.0, y - 0.0006, z0 + 0.020, "wax 0", bold=0.0005)

    # -- what was forgotten ---------------------------------------------------

    def umbrella(self, at):
        """Shut, hanging by its handle from the end of a bench; `at`, where it
        hangs from."""
        self.at = Vector(at)
        crook = [self.on(0.0, -0.030, 0.012 - 0.030), self.on(0.0, -0.026, 0.004), self.on(0.0, 0.0, 0.014), self.on(0.0, 0.024, 0.0), self.on(0.0, 0.026, -0.090)]  # fmt: skip
        tube("umbrella handle", crook, 0.0085, self.mats["cane"], 10)
        rod("umbrella", 0.0050, 0.22, self.on(0.0, 0.026, -0.18), self.mats["chrome"], "Z", 0.001, 12)  # fmt: skip
        verts, faces, n, m = [], [], 40, 9
        for j in range(m):
            share = j / (m - 1)
            r = 0.012 + 0.030 * math.sin(math.pi * min(share * 0.75 + 0.10, 1.0)) * (1 - 0.35 * share)  # fmt: skip
            for k in range(n):
                a = 2 * math.pi * k / n
                fold = 1 + 0.26 * math.sin(a * 8 + share * 1.2)
                verts.append((r * fold * math.cos(a), 0.026 + r * fold * math.sin(a), -0.195 - share * 0.360))  # fmt: skip
        for j in range(m - 1):
            for k in range(n):
                a, b = j * n + k, j * n + (k + 1) % n
                faces.append((a, a + n, b + n, b))
        add("umbrella", smooth(_mesh("umbrella", verts, faces), 70), self.mats["nylon"], self.at)
        rod("umbrella tip", 0.0040, 0.060, self.on(0, 0.026, -0.580), self.mats["chrome"], "Z", 0.002, 12)  # fmt: skip
        self.turned("umbrella strap", [(0.0320, -0.420), (0.0335, -0.424), (0.0335, -0.440), (0.0320, -0.444)], 0, 0.026, 0, "black", steps=24)  # fmt: skip

    def glove(self, at, turn=0.0):
        """One, of red wool, knitted by somebody: palm down on the slats, empty and so
        nearly flat, with its creases, a ribbed cuff that is turned up, the seam of its
        thumb and a fingertip mended with what wool there was."""
        self.at = Vector(at)
        around = Matrix.Rotation(turn, 3, "Z")
        # How wide each stitch is and how high, and how much it stands out.
        STITCH, ROW, OUT = 0.0042, 0.0036, 0.00085

        def there(x, y, z):
            return self.at + around @ Vector((x, y, z))

        def knitted(place, long, girth, mat, ribbed=False, darned=None):
            """A sleeve of knitting: `place`, of how far along it is, its middle, which way is
            aside, how wide it is there and how high. In columns of stitches, like plaits;
            or in ribs, that go in and out."""
            columns = max(round(girth / STITCH), 6)
            n, m = columns * 4, max(round(long / ROW) * 4, 6)
            verts, faces = [], ([], [])
            for j in range(m + 1):
                share = j / m
                middle, aside, wide, high = place(share)
                for k in range(n):
                    a = 2 * math.pi * k / n
                    in_it = (k % 4) / 4
                    if ribbed:
                        up = 0.0009 * (1 if (k // 4) % 2 else -1) * math.sin(math.pi * in_it)
                        up += 0.0004 * math.sin(2 * math.pi * share * long / ROW)
                    else:
                        # The two threads of each stitch lean towards each other.
                        lean = abs(in_it - 0.5)
                        up = OUT * (0.55 * abs(math.sin(math.pi * in_it)) + 0.45 * math.sin(2 * math.pi * (share * long / ROW + lean)))  # fmt: skip
                    out = Vector((0, 0, 1)) * (math.sin(a) * (high + up)) + aside * (math.cos(a) * (wide + up))  # fmt: skip
                    spot = middle + out
                    # It lies on wood: nothing of it is under it.
                    spot.z = max(spot.z, 0.0004 + 0.0004 * abs(math.sin(math.pi * in_it)))
                    verts.append(there(*spot))
            for j in range(m):
                for k in range(n):
                    a, b = j * n + k, j * n + (k + 1) % n
                    mended = darned is not None and j / m > darned
                    faces[mended].append((a, a + n, b + n, b))
            faces[darned is not None].append(tuple(range(m * n, (m + 1) * n))[::-1])
            for some, tone in zip(faces, (mat, "darn"), strict=True):
                if some:
                    add("glove", smooth(_mesh("glove", verts, some), 80), self.mats[tone])

        def finger(way, r, darned=None):
            curve = [Vector(p) for p in way]
            long = (curve[1] - curve[0]).length + (curve[2] - curve[1]).length

            def place(t):
                spot = curve[0] * (1 - t) ** 2 + curve[1] * 2 * t * (1 - t) + curve[2] * t * t
                along = ((curve[1] - curve[0]) * (1 - t) + (curve[2] - curve[1]) * t).normalized()
                # Round at the tip; and bent twice, where it is always bent.
                thick = r * math.sqrt(max(1 - max((t - 0.86) / 0.14, 0.0) ** 2, 0.0004))
                creased = sum(math.exp(-(((t - at_) / 0.035) ** 2)) for at_ in (0.42, 0.68))
                side = along.cross(Vector((0, 0, 1))).normalized()
                return spot, side, thick * (1 + 0.05 * creased), thick * (0.62 - 0.17 * creased)

            knitted(place, long, 2 * math.pi * r * 0.85, "wool", darned=darned)

        fingers = ((-0.034, 0.028, 0.060, 0.0104, -0.16), (-0.012, 0.038, 0.072, 0.0110, -0.05), (0.011, 0.038, 0.068, 0.0110, 0.06), (0.033, 0.026, 0.053, 0.0098, 0.20))  # fmt: skip
        for n, (x, y, long, r, lean) in enumerate(fingers):
            up = 0.0125 if n == 2 else 0.0098
            finger(((x * 0.92, y - 0.030, 0.0085), (x, y + long * 0.45, up), (x + long * lean, y + long, 0.0070)), r,
                   0.80 if n == 1 else None)  # fmt: skip
        finger(((0.024, -0.050, 0.0085), (0.060, -0.030, 0.0125), (0.076, 0.018, 0.0075)), 0.0115)

        def palm(t):
            y = -0.090 + t * 0.126
            wide = 0.0300 + 0.0165 * math.sin(math.pi / 2 * min(t * 1.5, 1.0))
            wide *= math.sqrt(max(1 - max((t - 0.90) / 0.10, 0.0) ** 2 * 0.35, 0.0))
            high = 0.0092 + 0.0022 * math.sin(math.pi * t)
            # Three folds across it, none straight, from the hand that was in it.
            folds = sum(math.exp(-(((t - at_) / 0.030) ** 2)) for at_ in (0.22, 0.55, 0.74))
            high *= (1 - 0.24 * folds) * (0.55 if t > 0.97 else 1.0)
            return Vector((0.0015 * math.sin(t * 9), y, high * 0.96)), Vector((1, 0, 0)), wide, high

        knitted(palm, 0.126, 0.20, "wool")

        def cuff(t):
            """Up from the wrist, and turned back over itself at its end."""
            wide = 0.0300 + 0.0030 * t + (0.0022 if t > 0.45 else 0.0)
            high = 0.0092 + 0.0010 * t + (0.0020 if t > 0.45 else 0.0)
            return Vector((0, -0.084 - 0.052 * t, high)), Vector((1, 0, 0)), wide, high

        knitted(cuff, 0.052, 0.17, "wool", ribbed=True)
        # Where the thumb was sewn on: a darker thread, in and out.
        for k in range(11):
            a = -1.15 + k * 0.21
            spot = Vector((0.0335 + 0.0105 * math.cos(a), -0.040 + 0.0150 * math.sin(a), 0.0172 - 0.0050 * abs(math.sin(a))))  # fmt: skip
            along = Vector((-math.sin(a) * 0.0105, math.cos(a) * 0.0150, 0)).normalized() * 0.0013
            self.scrawl([there(*(spot - along)), there(*(spot + Vector((0, 0, 0.0005)))), there(*(spot + along))], "darn", 0.0004, 2)  # fmt: skip

    def audio_guide(self, at):
        """On its lanyard, round the top of a post; `at`, that top."""
        self.at = Vector(at)
        loop = [self.on(0.020 * math.cos(a), 0.020 * math.sin(a), 0.004) for a in np.linspace(-2.4, 2.4, 12)]  # fmt: skip
        ends = [self.on(-0.018, -0.030, -0.050), self.on(-0.006, -0.038, -0.260)]
        other = [self.on(-0.018, 0.022, -0.030), self.on(0.004, -0.034, -0.260)]
        self.scrawl([*ends[::-1], *loop, *other], "blue", 0.0030, 8)
        self.put("guide", (0.052, 0.020, 0.150), -0.001, -0.040, -0.415, "black", 0.008, (0.04, 0.06, 0))  # fmt: skip
        self.put("guide screen", (0.038, 0.002, 0.030), -0.001, -0.0505, -0.310, "tube", 0.0, (0.04, 0.06, 0))  # fmt: skip
        for row in range(4):
            for k in range(3):
                self.put("guide key", (0.0090, 0.003, 0.0075), -0.014 + k * 0.0135, -0.0512, -0.336 - row * 0.0130, "pale", 0.001, (0.04, 0.06, 0))  # fmt: skip
        self.words(MAKER, 0.0070, -0.001, -0.0520, -0.394, "pale")

    def flask(self, at, turn, left):
        """The guard's, in another room, with what is `left` in its cup: one, all
        of it; nought, and it lies on its side, empty."""
        self.at = Vector(at)
        mats, before = supper.flask_materials(), set(bpy.data.objects)
        with Facing(self.at, turn):
            supper.flask(mats, self.at)
            made = set(bpy.data.objects) - before
            if left <= 0:
                lying = Matrix.Rotation(math.pi / 2, 3, "Y")
                for obj in made:
                    off = Vector(obj.location) - self.at
                    obj.location = self.at + Vector((0, 0, 0.0470)) + lying @ off
                    obj.rotation_euler = (lying @ obj.rotation_euler.to_matrix()).to_euler()
        c, s = math.cos(turn), math.sin(turn)
        cx, cy = 0.105 * c + 0.03 * s, 0.105 * s - 0.03 * c
        if left <= 0:
            cx, cy = -0.02 * c + 0.11 * s, -0.02 * s - 0.11 * c
        cup = [(0.030, 0.0), (0.036, 0.003), (0.040, 0.060), (0.0415, 0.062), (0.0385, 0.060), (0.0345, 0.006), (0, 0.006)]  # fmt: skip
        self.turned("flask cup", cup, cx, cy, 0.0, "zinc", steps=40)
        if left > 0:
            z = 0.008 + 0.044 * left
            r = 0.0347 + 0.0038 * left
            self.turned("flask coffee", [(r, z), (0, z)], cx, cy, 0.0, "wet", steps=40)

    # -- the leak and the mop -------------------------------------------------

    def bucket(self, at, water=0.13):
        """Of zinc, under a leak, with what has fallen so far."""
        self.at = Vector(at)
        body = [(0.0, 0.004), (0.105, 0.004), (0.108, 0.0), (0.112, 0.004), (0.150, 0.262), (0.156, 0.268), (0.152, 0.274), (0.146, 0.266), (0.108, 0.012), (0, 0.012)]  # fmt: skip
        self.turned("bucket", body, 0, 0, 0, "zinc", steps=56)
        for z in (0.070, 0.200):
            r = 0.112 + 0.038 * z / 0.262
            self.turned("bucket", [(r, z - 0.004), (r + 0.004, z), (r, z + 0.004)], 0, 0, 0, "zinc", steps=56)  # fmt: skip
        self.turned("bucket water", [(0.108 + 0.038 * water / 0.262, water), (0, water)], 0, 0, 0, "wet", steps=56)  # fmt: skip
        # Its handle, let down outside it, from an ear on each side.
        for side in (-1, 1):
            self.put("bucket ear", (0.004, 0.026, 0.030), side * 0.1535, 0, 0.238, "zinc", 0.001)
        arc = [self.on(0.158 * math.cos(a), -0.166 * math.sin(a), 0.254 - 0.072 * math.sin(a)) for a in np.linspace(0, math.pi, 17)]  # fmt: skip
        tube("bucket handle", arc, 0.0034, self.mats["chrome"], 6)

    def mop(self, at):
        """Its bucket, the mop leaning in it, and the sign that opens like an A."""
        self.bucket(at, 0.17)
        lean = Matrix.Rotation(0.16, 3, "Y")
        foot = self.on(-0.05, 0.02, 0.10)
        stick = rod("mop", 0.0115, 1.24, foot + lean @ Vector((0, 0, 0.66)), self.mats["cane"], "Z", 0.003, 16)  # fmt: skip
        stick.rotation_euler = lean.to_euler()
        # The clamp that holds the strands, and all of them, wet and heavy over its edge.
        clamp = [(0.0, 0.0), (0.024, 0.0), (0.030, 0.006), (0.028, 0.030), (0.016, 0.052), (0.013, 0.070), (0, 0.070)]  # fmt: skip
        lathe("mop clamp", clamp, self.mats["bakelite"], foot + Vector((0, 0, 0.100)), lean.to_euler(), 24)  # fmt: skip
        # In locks of a few that the water keeps together, each strand thinner than a pencil: they
        # come out over the edge, fall by their own weight and lie on the water, turned aside, as
        # far as the bucket lets them. Those that have been there longer are darker.
        (ox, oy, _z), inside, floats = foot - self.at, 0.124, 0.17 - 0.10 + 0.0010

        def reaches(far, a):
            along = ox * math.cos(a) + oy * math.sin(a)
            return min(far, -along + math.sqrt(along**2 + inside**2 - ox**2 - oy**2))

        for lock in range(46):
            a, out = 2.399 * lock + self.rng.normal(0, 0.10), self.rng.uniform(0.45, 1.0)
            turns, reach = self.rng.normal(0, 0.55), 0.030 + 0.058 * out
            for k in range(7):
                b, off = a + self.rng.normal(0, 0.055), self.rng.normal(0, 0.0026, 4)
                r = reach + off[0]
                path = [(0.020, 0.106, 0.0), (0.027 + 0.2 * r, 0.111 + off[1], 0.04), (0.60 * r + 0.014, 0.094 + off[2], 0.10), (0.90 * r + 0.004, 0.077, 0.20), (r + 0.010 * out, floats, 0.36), (r + 0.024 * out, floats - 0.0012, 0.70)]  # fmt: skip
                line = []
                for far, z, by in path:
                    goes = b + turns * by
                    far = reaches(far, goes)
                    line.append(foot + Vector((far * math.cos(goes), far * math.sin(goes), z)))
                strand = self.scrawl(line, "string" if lock % 3 else "old string", 0.0016 + 0.0003 * (k % 2), 2)  # fmt: skip
                strand.data.bevel_resolution = 1
        # And what it is wrung out in, that hangs from the edge: a cone of zinc full of holes.
        cx, top = 0.076, 0.262
        cone = [(0.0360, -0.0700), (0.0600, 0.0), (0.0640, 0.0020), (0.0640, 0.0060), (0.0600, 0.0060), (0.0585, 0.0010), (0.0348, -0.0690)]  # fmt: skip
        self.turned("wringer", cone, cx, 0, top, "zinc", steps=48)
        for row in range(5):
            share = (row + 0.8) / 5.6
            for k in range(18):
                # Seen from inside it and from outside.
                a = 2 * math.pi * (k + 0.5 * (row % 2)) / 18
                for out, off in ((-1, -0.0022), (1, 0.0003)):
                    r, z = 0.0600 - 0.0240 * share + off, top - 0.0700 * share
                    way = Vector((math.cos(a), math.sin(a), -0.34)) * out
                    lathe("wringer hole", [(0.0034, 0.0), (0, 0.0002)], self.mats["black"], self.on(cx + r * math.cos(a), r * math.sin(a), z), way.to_track_quat("Z", "Y").to_euler(), 10)  # fmt: skip
        for side in (-1, 1):
            self.put("wringer hook", (0.018, 0.014, 0.003), cx + 0.066, side * 0.018, top + 0.003, "zinc", 0.0008)  # fmt: skip

    def wet_floor(self, at):
        self.at = Vector(at)
        for side in (-1, 1):
            lean = Matrix.Rotation(side * 0.20, 3, "X")
            foot = Vector((0, side * 0.130, 0.0))
            verts = [(-0.150, 0.03), (-0.135, 0.0), (-0.075, 0.0), (-0.060, 0.03), (0.060, 0.03), (0.075, 0.0), (0.135, 0.0), (0.150, 0.03),
                     (0.105, 0.600), (0.085, 0.625), (-0.085, 0.625), (-0.105, 0.600)]  # fmt: skip
            n = len(verts)
            points = [(x, d, z) for d in (-0.004, 0.004) for x, z in verts]
            faces = [tuple(range(n)), tuple(range(n, 2 * n))[::-1]]
            faces += [(k, n + k, n + (k + 1) % n, (k + 1) % n) for k in range(n)]
            add("wet floor", _mesh("wet floor", points, faces), self.mats["yellow"], self.at + foot, lean.to_euler())  # fmt: skip
            front = Matrix.Rotation(math.pi if side > 0 else 0, 3, "Z") @ Matrix.Rotation(-0.20, 3, "X")  # fmt: skip
            out = (front @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
            for words, size, up in (("SUELO", 0.046, 0.330), ("MOJADO", 0.046, 0.280), ("WET FLOOR", 0.033, 0.225)):  # fmt: skip
                spot = foot + front @ Vector((0, -0.0046, up))
                self.words(words, size, *spot, "ink", out, 0.0009)
            for a, b in (((-0.050, 0.400), (0.050, 0.400)), ((0.050, 0.400), (0.0, 0.485)), ((0.0, 0.485), (-0.050, 0.400))):  # fmt: skip
                self.scrawl([self.at + foot + front @ Vector((p[0], -0.0046, p[1])) for p in (a, b)], "ink", 0.0034, 1)  # fmt: skip
            self.words(
                "!", 0.055, *(foot + front @ Vector((0, -0.0046, 0.428))), "ink", out, 0.0012
            )

    # -- what throws sparks ---------------------------------------------------

    def fuse_box(self, at):
        """An old switchboard with its door left open: slate, china fuses, one of
        them gone black, and a cable that touches where it shouldn't."""
        self.at = Vector(at)
        for size, x, z in (((0.560, 0.150, 0.016), 0, -0.392), ((0.560, 0.150, 0.016), 0, 0.376), ((0.016, 0.150, 0.752), -0.272, -0.376), ((0.016, 0.150, 0.752), 0.272, -0.376)):  # fmt: skip
            self.put("fuse box", size, x, -0.075, z, "green", 0.002)
        self.put("fuse box back", (0.530, 0.012, 0.750), 0, -0.010, -0.376, "black", 0.0)
        # Its door, open towards the light, and what it says on it.
        lean = Matrix.Rotation(math.radians(-118), 3, "Z")
        hinge = self.on(-0.276, -0.152, 0)
        turned = lean.to_euler()
        box("fuse box", (0.548, 0.012, 0.772), hinge + lean @ Vector((0.274, 0, -0.384)), self.mats["green"], 0.003, turned)  # fmt: skip
        plate = hinge + lean @ Vector((0.274, 0.0072, 0.0))
        box("warning", (0.250, 0.002, 0.300), plate + Vector((0, 0, -0.080)), self.mats["yellow"], 0.0, turned)  # fmt: skip
        out = (lean @ Matrix.Rotation(math.pi, 3, "Z") @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()  # fmt: skip
        ahead = lean @ Vector((0, 0.0024, 0))
        for words, size, up in (("NO TOCAR", 0.042, 0.010), ("DO NOT TOUCH", 0.0270, -0.036)):
            self.words(words, size, *(plate + ahead + Vector((0, 0, up)) - self.at), "ink", out, 0.0009)  # fmt: skip
        side = lean @ Vector((1, 0, 0))
        bolt = [(0.012, 0.185), (-0.026, 0.120), (0.000, 0.122), (-0.014, 0.062), (0.028, 0.136), (0.004, 0.134), (0.012, 0.185)]  # fmt: skip
        self.scrawl([plate + ahead + side * -p + Vector((0, 0, q)) for p, q in bolt], "ink", 0.0040, 1)  # fmt: skip
        for row, z in enumerate((0.215, 0.085)):
            for k in range(5):
                x = -0.200 + k * 0.100
                burnt = (row, k) == (1, 3)
                self.put("fuse", (0.060, 0.044, 0.090), x, -0.040, z - 0.045, "black" if burnt else "china", 0.008)  # fmt: skip
                self.put("fuse handle", (0.026, 0.030, 0.052), x, -0.072, z - 0.026, "bakelite" if burnt else "china", 0.008)  # fmt: skip
                for up in (-0.058, 0.058):
                    rod("fuse post", 0.0070, 0.030, self.on(x, -0.030, z + up), self.mats["brass"], "Y", 0.002, 14)  # fmt: skip
        for k in range(3):
            x = -0.150 + k * 0.150
            self.put("knife switch", (0.090, 0.018, 0.150), x, -0.026, -0.255, "black", 0.002)
            for dx in (-0.024, 0.024):
                self.put("knife", (0.007, 0.050, 0.110), x + dx, -0.058, -0.235, "copper", 0.001, (0.30 if k == 1 else 0, 0, 0))  # fmt: skip
            self.put("knife bar", (0.070, 0.012, 0.012), x, -0.090 - 0.028 * (k == 1), -0.128, "bakelite", 0.004)  # fmt: skip
            self.put("knife grip", (0.018, 0.016, 0.050), x, -0.092 - 0.040 * (k == 1), -0.118, "bakelite", 0.006)  # fmt: skip
        # Each cable goes from one screw to another: down from the pipes to the first row,
        # from that one to the second, and from there to the switches.
        nut = [(0.0, 0.0), (0.0098, 0.0), (0.0092, 0.0050), (0.0052, 0.0072), (0.0, 0.0076)]
        for k in range(5):
            x, sag = -0.200 + k * 0.100, self.rng.normal(0, 0.006, 4)
            pipe, blade = (-0.120, 0.0, 0.120)[min(k * 3 // 5, 2)], -0.150 + round(k / 2) * 0.150
            foot = blade + (-0.024 if k % 2 == 0 else 0.024)
            ways = (
                [(pipe + (k - 2) * 0.006, -0.040, 0.372), (pipe * 0.6 + x * 0.4 + sag[0], -0.036, 0.335), (x + sag[1], -0.034, 0.300), (x, -0.044, 0.273)],
                [(x, -0.044, 0.157), (x + 0.010 + sag[2], -0.050, 0.150), (x + 0.004, -0.044, 0.143)],
                [(x, -0.044, 0.027), (x + sag[3], -0.036, -0.004), (x * 0.5 + foot * 0.5, -0.034, -0.050), (foot, -0.040, -0.088), (foot, -0.050, -0.112)],
            )  # fmt: skip
            for way in ways:
                tube("fuse cable", [self.on(*p) for p in way], 0.0046, self.mats["cloth"], 8)
            for z in (0.273, 0.157, 0.143, 0.027):
                self.turned("fuse nut", nut, x, -0.043, z, "brass", UPRIGHT, 6)
            # Which one is which, in the hand of three electricians.
            for row, z in enumerate((0.2015, 0.0715)):
                self.put("fuse label", (0.030, 0.0008, 0.0130), x, -0.0628, z - 0.0400, "paper", 0.0)  # fmt: skip
                self.words(str(row * 5 + k + 1), 0.0098, x, -0.0636, z - 0.0335, "ink")
        for k, (word, other) in enumerate((("SALA 3", "ROOM 3"), ("PATIO", "COURTYARD"), ("CINTAS", "TAPES"))):  # fmt: skip
            x = -0.150 + k * 0.150
            self.put("fuse label", (0.092, 0.0010, 0.030), x, -0.0180, -0.300, "paper", 0.0)
            self.words(word, 0.0120, x, -0.0190, -0.2790, "ink")
            self.words(other, 0.0078, x, -0.0190, -0.2925, "ink")
        # What the burnt one left on the wall behind it.
        for r, up in ((0.045, 0.02), (0.062, 0.06), (0.040, 0.11)):
            soot = [self.on(0.100 + r * 0.7 * math.cos(a), -0.0168, 0.085 + up + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 19)[:-1]]  # fmt: skip
            add("soot", _mesh("soot", soot, [tuple(range(18))]), self.mats["black"])
        # The one that came loose, with its bare end by the black fuse.
        loose = [self.on(0.170, -0.040, -0.100), self.on(0.225, -0.120, -0.060), self.on(0.200, -0.130, 0.020), self.on(0.145, -0.082, 0.052)]  # fmt: skip
        tube("fuse cable", loose, 0.0052, self.mats["cloth"], 8)
        for k in range(5):
            tip = Vector((0.118 + 0.010 * k, -0.066 - 0.004 * (k % 2), 0.070 - 0.006 * k))
            self.scrawl([loose[-1], self.at + tip], "copper", 0.0010, 1)
        for x in (-0.12, 0.0, 0.12):
            rod("conduit", 0.0150, 2.272, self.on(x, -0.060, 1.512), self.mats["zinc"], "Z", 0.002, 18)  # fmt: skip
            for z in (0.75, 1.55, 2.35):
                self.put("conduit clip", (0.050, 0.046, 0.016), x, -0.023, z, "zinc", 0.003)
        return Vector((0.128, -0.090, 0.055))

    def splice(self, at, way):
        """Where a cloth cable was mended with tape, and not for ever: `way`, along
        which the cable goes."""
        self.at, way = Vector(at), Vector(way).normalized()
        turn = way.to_track_quat("Z", "Y").to_matrix()

        def there(x, y, z):
            return self.at + turn @ Vector((x, y, z))

        lump = [(0.0135, -0.060), (0.0190, -0.048), (0.0225, -0.020), (0.0215, 0.010), (0.0180, 0.040), (0.0135, 0.058)]  # fmt: skip
        lathe("splice", lump, self.mats["tape"], self.at, turn.to_euler(), 18)
        for k in range(7):
            a = k * 0.9
            z = -0.045 + k * 0.014
            ring = [there(0.0222 * math.cos(a + b), 0.0222 * math.sin(a + b), z + b * 0.0030) for b in np.linspace(0, 5.6, 12)]  # fmt: skip
            tube("splice turn", ring, 0.0016, self.mats["tape"], 3)
        for k in range(6):
            a = 0.4 + k * 0.22
            self.scrawl([there(0.016 * math.cos(a), 0.016 * math.sin(a), 0.006), there((0.030 + 0.006 * (k % 3)) * math.cos(a), (0.030 + 0.006 * (k % 3)) * math.sin(a), 0.016 + 0.006 * k)],
                        "copper", 0.0009, 1)  # fmt: skip


def around():
    from pieces.great_sketches import around as room

    room()


def build(at):
    x, y, z = at
    traces = Traces()
    traces.tickets((x - 1.4, y, z))
    traces.map((x - 1.4, y + 1.0, z + 1.75))
    traces.book((x + 0.1, y, z))
    traces.mop((x + 0.9, y, z))
    traces.wet_floor((x + 1.4, y - 0.4, z))
    traces.fuse_box((x + 1.9, y + 1.0, z + 1.45))
    traces.glove((x + 0.45, y - 0.7, z))
    traces.flask((x + 0.6, y - 0.5, z), 0.4, 0.5)
    traces.flask((x + 1.0, y - 0.8, z), 0.4, 0.0)
    traces.umbrella((x + 2.6, y, z + 0.9))
    traces.audio_guide((x + 2.9, y, z + 0.95))
    traces.splice((x + 2.6, y - 0.3, z + 0.2), (1, 0, 0))
