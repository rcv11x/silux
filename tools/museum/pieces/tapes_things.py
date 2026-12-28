"""What stands on the floor of the tapes' room: the card punch, the boxes of cards,
the console with its lamps, the teletype that goes on printing, the stacked discs,
the fan, and the home computer by the door that is still shut.

Each is made square on, facing -Y, with `at` the middle of its foot; whoever puts
it in the room turns it. What moves says how: `track` and `spin` are read by
`museum_to_engine.collect`.
"""

import math

import numpy as np
import punched
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, lathe, lathe_mesh, material, rod, smooth, text, tube

from pieces.great_machine import BLINKS, STEADY, Stamp, enamel, lit, tell
from pieces.great_sketches import shot
from pieces.parts import MAKER, outline_plate, rounded
from pieces.writing import written

SHOT = shot((0.9, -2.6, 1.55), (0.0, 0.0, 0.80), 32)
UPRIGHT = (math.pi / 2, 0, 0)
# The binder on the console, open where it says what to do.
MANUAL = (
    ("PARA ARRANCAR", "1. Mirar que no haya", "   nadie detrás.", "2. Pulsar CARGAR.", "3. Esperar a las cintas.",
     "4. Pulsar MARCHA.", "5. No tocar nada.", "", "Si no arranca: empezar", "por el 1, sin prisa."),
    ("TO START IT", "1. Make sure there is", "   nobody behind it.", "2. Press LOAD.", "3. Wait for the tapes.",
     "4. Press RUN.", "5. Touch nothing.", "", "If it won't start: back", "to 1, and no hurry."),
)  # fmt: skip


def materials():
    return {
        "grey": enamel("office grey", (0.200, 0.210, 0.200), 0.42, 0.25),
        "green": enamel("office green", (0.060, 0.092, 0.080), 0.42, 0.20),
        "ivory": enamel("office ivory", (0.430, 0.385, 0.285), 0.40, 0.20),
        "black": enamel("office black", (0.018, 0.018, 0.019), 0.42, 0.20),
        "rubber": material("office rubber", (0.013, 0.013, 0.014), 0.55),
        "chrome": surfaces.brushed_aluminium("office chrome", 0.10),
        "steel": surfaces.valve_metal("office steel", (0.50, 0.50, 0.50), 1.0, 0.28),
        "disc": surfaces.valve_metal("office disc", (0.46, 0.27, 0.15), 1.0, 0.16),
        "card": material("office card", (0.560, 0.470, 0.300), 0.78),
        "paper": material("office paper", (0.660, 0.640, 0.580), 0.80),
        "page": material("teletype page", (0.660, 0.640, 0.580), 0.80),
        "carton": material("office carton", (0.270, 0.190, 0.105), 0.85),
        "ink": material("office ink", (0.020, 0.018, 0.022), 0.7),
        "key": material("office key", (0.026, 0.026, 0.028), 0.30),
        "pale": material("office pale", (0.62, 0.58, 0.48), 0.55),
        "red": material("office red", (0.420, 0.030, 0.015), 0.32),
        "blue": material("office blue", (0.030, 0.075, 0.180), 0.35),
        "wood": surfaces.varnished_wood("office wood", 0.40, 0.25),
        "glass": surfaces.valve_glass("office glass", None, 0.0),
        "neon": lit("office neon", (1.0, 0.33, 0.070), 6.0),
        "lamp": lit("office lamp", (1.0, 0.72, 0.34), 3.2),
        "go": lit("office go", (0.18, 1.0, 0.40), 2.4),
        "off": material("office lens", (0.120, 0.034, 0.012), 0.15),
        "tube": material("office tube", (0.008, 0.012, 0.012), 0.10),
        # What there is under the floor of the tapes.
        "under slab": material("under slab concrete", (0.150, 0.140, 0.125), 0.92),
        "under skin": material("under skin", (0.200, 0.202, 0.188), 0.40),
        "under board": material("under board", (0.200, 0.130, 0.070), 0.90),
        "under grey": material("under grey cable", (0.120, 0.122, 0.118), 0.45),
        "under cord": material("under cord", (0.420, 0.360, 0.230), 0.70),
    }


# The letters of a home computer, five dots by seven, each row of dots as a number.
DOTS = {
    "A": (14, 17, 17, 31, 17, 17, 17), "B": (30, 17, 17, 30, 17, 17, 30), "D": (30, 17, 17, 17, 17, 17, 30),
    "E": (31, 16, 16, 30, 16, 16, 31), "G": (14, 17, 16, 23, 17, 17, 15), "H": (17, 17, 17, 31, 17, 17, 17),
    "I": (14, 4, 4, 4, 4, 4, 14), "K": (17, 18, 20, 24, 20, 18, 17), "L": (16, 16, 16, 16, 16, 16, 31),
    "N": (17, 25, 21, 19, 17, 17, 17), "O": (14, 17, 17, 17, 17, 17, 14), "P": (30, 17, 17, 30, 16, 16, 16),
    "R": (30, 17, 17, 30, 20, 18, 17), "T": (31, 4, 4, 4, 4, 4, 4), "U": (17, 17, 17, 17, 17, 17, 14),
    "V": (17, 17, 17, 17, 17, 10, 4), "Y": (17, 17, 10, 4, 4, 4, 4), "0": (14, 17, 19, 21, 25, 17, 14),
    "1": (4, 12, 4, 4, 4, 4, 14), "2": (14, 17, 1, 6, 8, 16, 31), "3": (14, 17, 1, 6, 1, 17, 14),
    "4": (2, 6, 10, 18, 31, 2, 2), "6": (6, 8, 16, 30, 17, 17, 14), "*": (0, 21, 14, 31, 14, 21, 0),
    ",": (0, 0, 0, 0, 12, 4, 8), ".": (0, 0, 0, 0, 0, 12, 12), '"': (10, 10, 10, 0, 0, 0, 0), " ": (0,) * 7,
}  # fmt: skip
# How big each dot is on the screen: as tall as wide, and a little more.
DOT = (0.00192, 0.00208)


def in_dots(row):
    """Every run of dots of a line of text: from which one, in which row and how many."""
    for n, letter in enumerate(row):
        for up, bits in enumerate(DOTS[letter]):
            line = f"{bits:05b}0"
            while "1" in line:
                left = line.index("1")
                long = line.index("0", left) - left
                yield 6 * n + left, up, long
                line = line[:left] + "0" * long + line[left + long :]


class Room:
    """What several of them share: the materials, and shapes repeated by the
    hundred."""

    def __init__(self):
        self.mats, self.rng = materials(), np.random.default_rng(1964)
        self.at = Vector((0, 0, 0))

    def on(self, x, y, z):
        return self.at + Vector((x, y, z))

    def put(self, name, size, x, y, z, mat, bevel=0.004, rot=(0, 0, 0)):
        return box(name, size, self.on(x, y, z), self.mats[mat], bevel, rot)

    def turned(self, name, profile, x, y, z, mat, rot=(0, 0, 0), steps=32):
        return lathe(name, profile, self.mats[mat], self.on(x, y, z), rot, steps)

    def words(self, body, size, x, y, z, mat="pale", rot=UPRIGHT, bold=0.0002):
        made = text("words", body, size, self.mats[mat], self.on(x, y, z), rot, bold)
        made.data.resolution_u = 3
        return made

    def stamp(self, name, profile, mat, steps=14):
        return Stamp(name, lathe_mesh(name, profile, None, steps), self.mats[mat])

    def lens(self, r):
        return [(r, 0), (r * 0.94, r * 0.5), (r * 0.55, r * 0.9), (0, r)]

    # -- the card punch -------------------------------------------------------

    def punch(self, at):
        """A desk with a keyboard, and over it the bed where each card goes from
        right to left under the knives: the hopper, what one sees of it going by,
        and the stack of those that are done."""
        self.at = Vector(at)
        out = Matrix.Rotation(math.pi / 2, 3, "X")
        self.put("punch", (1.16, 0.70, 0.050), 0, 0.02, 0.690, "grey", 0.010)
        for x in (-0.36, 0.42):
            self.put("punch", (0.36, 0.56, 0.60), x, 0.06, 0.090, "green", 0.010)
            self.put("punch foot", (0.32, 0.50, 0.09), x, 0.06, 0, "rubber", 0.0)
            self.put("punch handle", (0.12, 0.014, 0.014), x, -0.227, 0.56, "chrome", 0.004)
            for k in range(7):
                self.put("punch louvre", (0.26, 0.012, 0.008), x, -0.224, 0.16 + k * 0.022, "black", 0.0)  # fmt: skip
        # The bed, with its glass, and the rail the cards run along.
        self.put("punch bed", (1.12, 0.34, 0.200), 0, 0.17, 0.740, "grey", 0.016)
        self.put("punch deck", (1.00, 0.16, 0.012), 0, -0.02, 0.815, "chrome", 0.003, (0.30, 0, 0))
        self.put("punch slit", (0.90, 0.006, 0.090), 0, -0.004, 0.835, "black", 0.0, (-0.18, 0, 0))
        for k in range(3):
            # Each with its holes through it: behind them, the dark of the slit.
            points, faces = punched.flat(*punched.punched(np.random.default_rng(29 + k)))
            points = punched.bent(points, 0.0006 * (k - 1), 0.05)
            spot, lean = self.on(-0.26 + k * 0.25, -0.0110, 0.8690), (math.pi / 2 - 0.18, 0, 0)
            add("card", _mesh("card", points.tolist(), faces), self.mats["card"], spot, lean)
        # Where they wait, a hand high, and where they end up.
        for x, high, lean in ((0.44, 0.105, 0.0), (-0.44, 0.060, 0.12)):
            self.put("hopper", (0.215, 0.115, 0.014), x, 0.17, 0.938, "chrome", 0.003)
            for side in (-1, 1):
                self.put("hopper", (0.010, 0.110, 0.150), x + side * 0.104, 0.17, 0.945, "chrome", 0.003)  # fmt: skip
            pile, slips = [], np.random.default_rng(int(high * 1000))
            for k in range(int(high / 0.0015)):
                slip = slips.normal(0, 0.0009, 2)
                spot = self.on(x + slip[0], 0.17 + slip[1], 0.952 + k * 0.0015)
                pile.append((spot, Matrix.Rotation(lean * slips.normal(0, 0.15), 3, "Z")))
            self._pile(pile)
        self._way_out()
        # Its keyboard, on a flex of its own.
        self.put("keyboard", (0.40, 0.21, 0.045), -0.05, -0.235, 0.740, "grey", 0.012, (0.10, 0, 0))
        self._punch_keys()
        self.words(f"{MAKER} · PERFORADORA · CARD PUNCH", 0.0200, 0, -0.0012, 0.9235, "ink")
        lens, rim = self.stamp("lens", self.lens(0.0075), "lamp"), self.stamp("rim", [(0.0078, 0), (0.0115, 0), (0.0105, 0.003), (0.0078, 0.0035)], "chrome")  # fmt: skip
        for k, how in enumerate((STEADY, BLINKS, STEADY)):
            spot = self.on(0.24 + k * 0.036, -0.0010, 0.900)
            rim.put(spot, out)
            lens.put(spot, out, 1.0, (0.05, how, 0.2 + k * 0.3))
        lens.done()
        rim.done()

    def _punch_keys(self):
        """Its keyboard's, with the row of switches over them, and what a jam asks for."""
        rows = (
            ("NUM", *"1234567890-&", "DUP"),
            ("ALF", *"QWERTYUIOP", "SALTA"),
            ("REG", *"ASDFGHJKL#", "ALIM"),
            ("ERR", *"ZXCVBNM,./", "SUELTA"),
        )
        high = 0.740 + 0.045 * math.cos(0.10)
        self._typing(rows, (-0.050, -0.196), (-0.235, high), 0.10)
        # Six switches at the back of it, each up or down, with what they do.
        lean = 0.10
        for k, (name, up) in enumerate((("AUTO", 1), ("PROG", 1), ("IMPR", 0), ("CEROS", 1), ("REPITE", 0), ("PARA", 0))):  # fmt: skip
            x, y = -0.175 + k * 0.050, -0.156
            spot = self.on(x, y, high + (y + 0.235) * math.tan(lean))
            box("punch switch", (0.0150, 0.0190, 0.0040), spot, self.mats["black"], 0.001, (lean, 0, 0))  # fmt: skip
            box("punch rocker", (0.0095, 0.0135, 0.0060), spot + Vector((0, 0, 0.0026)), self.mats["red" if k == 5 else "ivory"], 0.0012, (lean + (0.22 if up else -0.22), 0, 0))  # fmt: skip
            made = text("words", name, 0.0050, self.mats["ink"], self.on(x, y + 0.0155, high + (y + 0.2505) * math.tan(lean) + 0.0004), (lean, 0, 0))  # fmt: skip
            made.data.resolution_u = 2
        # Its flex, to the bed; screws on the lid, and the plate that says how not to.
        tube("keyboard flex", [self.on(0.140, -0.150, 0.765), self.on(0.200, -0.120, 0.752), self.on(0.260, -0.060, 0.750), self.on(0.300, 0.002, 0.765)], 0.0042, self.mats["rubber"], 8)  # fmt: skip
        screw = self.stamp("screw", [(0.0056, 0.0), (0.0054, 0.0012), (0.0038, 0.0021), (0, 0.0023)], "chrome", 18)  # fmt: skip
        for x in (-0.535, 0.535):
            for y in (0.030, 0.310):
                screw.put(self.on(x, y, 0.9398))
                self.put("screw slot", (0.0088, 0.0010, 0.0004), x, y, 0.9420, "ink", 0.0, (0, 0, x * y * 30))  # fmt: skip
        screw.done()
        self.put("punch notice", (0.190, 0.0010, 0.094), -0.360, -0.2206, 0.385, "pale", 0.0)
        for line, size, z in (("SI SE ATASCA, PARAR", 0.0122, 0.4600), ("Y LLAMAR AL TÉCNICO", 0.0122, 0.4425), ("If it jams, stop it", 0.0110, 0.4205), ("and call the engineer", 0.0110, 0.4050)):  # fmt: skip
            self.words(line, size, -0.360, -0.2216, z, "ink", bold=0.0001)

    # Where the cards come out, from the foot of the punch, and which way: see
    # `moves.Cards`, that jams it.
    OUT, WAY = (0.0, 0.012, 1.020), (0.0, -0.80, 0.60)

    def _way_out(self):
        """What throws out the ones that are wrong: a slot between two rollers, that
        somebody left pointing at whoever looks."""
        out, way = Vector(self.OUT), Vector(self.WAY).normalized()
        over = Vector((1, 0, 0)).cross(way)
        lean = math.atan2(way.z, -way.y)
        self.put("punch head", (0.300, 0.225, 0.010), 0, 0.142, 0.940, "chrome", 0.003)
        self.put("punch head", (0.270, 0.195, 0.108), 0, 0.140, 0.948, "grey", 0.014)
        for k in range(6):
            self.put("punch louvre", (0.150, 0.007, 0.0035), 0, 0.100 + k * 0.017, 1.0555, "black", 0.0)  # fmt: skip
        # The mouth: its cheeks, its two rollers and what is dark between them.
        for side in (-1, 1):
            self.put("punch cheek", (0.007, 0.052, 0.046), side * 0.0545, out.y + 0.012, out.z - 0.026, "chrome", 0.002)  # fmt: skip
            rubber = out + over * (side * 0.0088) + way * -0.004
            rod("punch roller", 0.0068, 0.101, self.on(*rubber), self.mats["rubber"], "X", steps=20)
            rod("punch pin", 0.0024, 0.120, self.on(*rubber), self.mats["steel"], "X", steps=12)
        dark = out + way * -0.020
        self.put("punch throat", (0.100, 0.0300, 0.0085), dark.x, dark.y, dark.z - 0.004, "black", 0.0, (-lean, 0, 0))  # fmt: skip
        self.words("RECHAZOS · REJECTS", 0.0105, 0, 0.0415, 0.966, "ink")
        self.words("ATASCO · JAM", 0.0085, 0.098, 0.0415, 1.0225, "ink")
        rim = self.stamp("rim", [(0.0068, 0), (0.0098, 0), (0.0090, 0.003), (0.0068, 0.0035)], "chrome")  # fmt: skip
        lens = self.stamp("lens", self.lens(0.0066), "neon")
        spot, face = self.on(0.098, 0.0420, 1.0060), Matrix.Rotation(math.pi / 2, 3, "X")
        rim.put(spot, face)
        lens.put(spot, face, 1.0, (0.05, BLINKS, 0.4))
        rim.done()
        lens.done()

    def _pile(self, places, mat="card", thick=0.0011, size=(0.0935, 0.0415)):
        """Many cards as one shape, each with its corner cut: `places`, the middle of each
        and the way it was left, as a matrix that takes its long side to X and its face to Z."""
        long, wide, cut = *size, 0.010
        flat = [(-long, -wide), (long, -wide), (long, wide), (cut - long, wide), (-long, wide - cut)]  # fmt: skip
        one = np.array([(x, y, z) for z in (0.0, thick) for x, y in flat])
        sides = [(k, (k + 1) % 5, 5 + (k + 1) % 5, 5 + k) for k in range(5)]
        verts, faces = [], []
        for k, (spot, turn) in enumerate(places):
            verts.append(one @ np.array(turn).T + np.array(spot))
            for face in ((4, 3, 2, 1, 0), (5, 6, 7, 8, 9), *sides):
                faces.append(tuple(10 * k + n for n in face))
        mesh = _mesh("card", np.concatenate(verts).tolist(), faces)
        return add("card", mesh, self.mats[mat])

    def _filed(self, there, turn):
        """What is in the box somebody left open: two rows on their long edge, each card with
        its own lean, with a gap where some were taken; and a divider here and there."""
        round_it, rng = Matrix.Rotation(turn, 3, "Z"), np.random.default_rng(1890)
        cards, taller = [], []
        for row in range(2):
            x, lean = -0.200, 0.06
            while x < 0.186:
                if row and 0.028 < x < 0.052:
                    # The ones next to the gap lean into it.
                    x, lean = 0.053, 0.24
                lean += (0.05 - lean) * 0.10 + rng.normal(0, 0.008)
                up = 0.0955 + rng.normal(0, 0.0009) + (0.010 if rng.random() < 0.02 else 0.0)
                # On edge: its long side goes up, its short one across the box, its face along it.
                stands = round_it @ Matrix.Rotation(lean, 3, "Y") @ Matrix(((0, 0, 1), (0, 1, 0), (-1, 0, 0)))  # fmt: skip
                divides = rng.random() < 0.035
                spot = self.on(*there(x, -0.052 + row * 0.104 + rng.normal(0, 0.0008), 0.026 + up + (0.007 if divides else 0.0)))  # fmt: skip
                (taller if divides else cards).append((spot, stands))
                x += rng.uniform(0.0016, 0.0027)
        self._pile(cards)
        self._pile(taller, "blue", 0.0014)

    def cards(self, at):
        """Boxes of them, two thousand to each, and one left open."""
        self.at = Vector(at)
        for n, (dx, dy, dz, turn, opened) in enumerate(
            ((-0.23, 0, 0, 0.03, False), (0.23, 0.02, 0, -0.05, False), (-0.21, 0.02, 0.232, -0.04, False),
             (0.20, -0.02, 0.232, 0.06, True), (-0.19, 0.0, 0.464, 0.10, False))
        ):  # fmt: skip
            c, s = math.cos(turn), math.sin(turn)

            def there(x, y, z, c=c, s=s, dx=dx, dy=dy, dz=dz):
                return dx + x * c - y * s, dy + x * s + y * c, dz + z

            rot = (0, 0, turn)
            if not opened:
                self.put("carton", (0.42, 0.24, 0.225), *there(0, 0, 0), "carton", 0.004, rot)
                self.put("carton lid", (0.430, 0.250, 0.060), *there(0, 0, 0.168), "carton", 0.003, rot)  # fmt: skip
            else:
                for size, x, y in (((0.42, 0.004, 0.225), 0, -0.118), ((0.42, 0.004, 0.225), 0, 0.118),
                                   ((0.004, 0.24, 0.225), -0.208, 0), ((0.004, 0.24, 0.225), 0.208, 0)):  # fmt: skip
                    self.put("carton", size, *there(x, y, 0), "carton", 0.0, rot)
                self._filed(there, turn)
            self.put("carton label", (0.15, 0.0012, 0.070), *there(0, -0.1212, 0.055), "paper", 0.0, rot)  # fmt: skip
            x, y, z = there(0, -0.1224, 0.102)
            self.words(("NÓMINAS", "CENSO", "INVENTARIO", "TARJETAS", "PRUEBAS")[n], 0.022, x, y, z, "ink", (math.pi / 2, 0, turn))  # fmt: skip
            x, y, z = there(0, -0.1224, 0.074)
            self.words("2000 TARJETAS · CARDS", 0.0085, x, y, z, "ink", (math.pi / 2, 0, turn))

    # -- the console ----------------------------------------------------------

    def console(self, at):
        """Where whoever ran the machine sat, with a hundred lamps nobody else could read."""
        from pieces import control_desk

        control_desk.console(self, at)

    # -- the teletype ---------------------------------------------------------

    def teletype(self, at):
        """It types by itself, a line and another, and the paper goes up."""
        self.at = Vector(at)
        out = Matrix.Rotation(math.pi / 2, 3, "X")
        self.put("teletype", (0.46, 0.40, 0.62), 0, 0.04, 0.03, "ivory", 0.014)
        self.put("teletype foot", (0.42, 0.36, 0.03), 0, 0.04, 0, "rubber", 0.0)
        self.put("teletype", (0.58, 0.34, 0.200), 0, 0.09, 0.650, "ivory", 0.030)
        self.put("teletype", (0.52, 0.28, 0.070), 0, -0.150, 0.650, "ivory", 0.020, (0.14, 0, 0))
        self.put("teletype", (0.13, 0.30, 0.150), -0.345, 0.05, 0.650, "ivory", 0.018)
        self.put("teletype black", (0.44, 0.200, 0.020), 0, 0.06, 0.842, "black", 0.004)
        self.words(f"{MAKER} · TELETIPO", 0.017, 0, -0.0830, 0.800, "ink")
        self._teletype_keys()
        self._teletype_trim()
        # The roll, its paper, which goes up from it, and the bar that holds it.
        rod("platen", 0.0240, 0.250, self.on(0, 0.075, 0.872), self.mats["rubber"], "X", 0.002, 28)
        for side in (-1, 1):
            rod("platen knob", 0.0180, 0.026, self.on(side * 0.142, 0.075, 0.872), self.mats["key"], "X", 0.003, 20)  # fmt: skip
        rod("paper roll", 0.0520, 0.216, self.on(0, 0.205, 0.905), self.mats["paper"], "X", 0.001, 36)  # fmt: skip
        self.put("paper", (0.216, 0.0008, 0.330), 0, 0.0500, 0.872, "paper", 0.0)
        path = [(0.0500, 1.200), (0.0530, 1.226), (0.0720, 1.238), (0.0980, 1.222), (0.1180, 1.150), (0.1420, 1.060), (0.1900, 0.990)]  # fmt: skip
        verts = [(x, y, z) for y, z in path for x in (-0.108, 0.108)]
        faces = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(path) - 1)]
        add("paper", smooth(_mesh("paper", verts, faces), 80), self.mats["paper"], self.at)
        self.put("paper bar", (0.250, 0.012, 0.046), 0, 0.0420, 1.172, "chrome", 0.004)
        for side in (-1, 1):
            tube("paper arm", [self.on(side * 0.122, 0.044, 1.190), self.on(side * 0.126, 0.075, 1.02), self.on(side * 0.126, 0.085, 0.872)],
                 0.0032, self.mats["chrome"], 6)  # fmt: skip
        # What it types is the engine's (`teletype.rs`): here, only the face it goes on.
        page = [(-0.108, 0.0492, 0.872), (0.108, 0.0492, 0.872), (0.108, 0.0492, 1.202), (-0.108, 0.0492, 1.202)]  # fmt: skip
        add("page", _mesh("page", page, [(0, 1, 2, 3)]), self.mats["page"], self.at)
        # And the tape it punches at its side, in a bin by now.
        rng, points = self.rng, []
        for k in range(46):
            a = k * 1.9 + rng.normal(0, 0.3)
            r = 0.050 + 0.030 * rng.random()
            points.append(self.on(-0.43 + r * math.cos(a), 0.00 + r * math.sin(a), 0.05 + k * 0.0052 + rng.normal(0, 0.006)))  # fmt: skip
        points += [self.on(-0.42, 0.0, 0.45), self.on(-0.400, -0.02, 0.66), self.on(-0.380, 0.0, 0.752)]  # fmt: skip
        tube("punched tape", points, 0.0052, self.mats["card"], 5)
        bin_ = [(0.080, 0.0), (0.105, 0.300), (0.110, 0.302), (0.107, 0.306), (0.101, 0.302), (0.077, 0.006), (0, 0.006)]  # fmt: skip
        self.turned("bin", bin_, -0.43, 0.0, 0.0, "steel", steps=36)
        lens = self.stamp("lens", self.lens(0.0070), "lamp")
        lens.put(self.on(0.20, -0.0795, 0.800), out, 1.0, (0.05, STEADY, 0.0))
        lens.done()

    def _teletype_keys(self):
        """Its four rows, on the front of it, which leans towards whoever types."""
        rows = (
            ("ESC", *"1234567890:-", "BRK"),
            ("CTRL", *"QWERTYUIOP", "LF", "CR"),
            ("SHF", *"ASDFGHJKL;", "ENT"),
            ("REP", *"ZXCVBNM,./", "SHF"),
        )
        high = 0.650 + 0.070 * math.cos(0.14)
        self._typing(rows, (0.004, -0.095), (-0.150, high), 0.14)

    def _typing(self, rows, first, over, lean):
        """Round keys in a black well, each with what it types, and their bar. `first`:
        the middle of the back row, across and deep; `over`: how high what they stand on
        is, and how deep that is, for it leans."""
        tilt, (middle, back) = Matrix.Rotation(lean, 3, "X"), first

        def top(x, y, up=0.0):
            return self.on(x, y, over[1] + (y - over[0]) * math.tan(lean) + up)

        box("key well", (0.330, 0.118, 0.0030), top(middle, back - 0.044, -0.0016), self.mats["black"], 0.001, (lean, 0, 0))  # fmt: skip
        cap = [(0.0020, 0.0), (0.0040, 0.0), (0.0040, 0.0060), (0.0084, 0.0068), (0.0080, 0.0128), (0.0070, 0.0140), (0.0052, 0.0131), (0, 0.0126)]  # fmt: skip
        keys = self.stamp("key", cap, "key", 20)
        ends = self.stamp("key", cap, "green", 20)
        for row, legends in enumerate(rows):
            long = (len(legends) - 1) * 0.0208
            for k, legend in enumerate(legends):
                x = middle - long / 2 + k * 0.0208 + (row - 1.5) * 0.0030
                spot = top(x, back - row * 0.0225)
                (ends if len(legend) > 1 else keys).put(spot, tilt)
                size, face = 0.0092 if len(legend) == 1 else 0.0040, Vector((0, 0, 0.0131))
                made = text("words", legend, size, self.mats["pale"], spot + tilt @ face, (lean, 0, 0), 0.0001)  # fmt: skip
                made.data.resolution_u = 2
        keys.done()
        ends.done()
        for side in (-1, 1):
            rod("space arm", 0.0022, 0.012, top(middle + side * 0.060, back - 0.095, 0.004), self.mats["chrome"], "Z", 0.0003, 10)  # fmt: skip
        box("space bar", (0.172, 0.0130, 0.0085), top(middle, back - 0.095, 0.0060), self.mats["key"], 0.0035, (lean, 0, 0))  # fmt: skip

    def _teletype_trim(self):
        """What is round the keys: how it is told whether to listen to the line, its
        ribbon, its slots, the screws of its lid and the cable."""
        out = Matrix.Rotation(math.pi / 2, 3, "X")
        # The switch, to the right: on the line, off, or only for whoever types.
        front = -0.0806
        self.put("teletype plate", (0.080, 0.0020, 0.072), 0.222, front, 0.704, "black", 0.001)
        dial = [(0.0, 0.0), (0.0165, 0.0), (0.0160, 0.0100), (0.0120, 0.0125), (0.0, 0.0125)]
        self.turned("teletype dial", dial, 0.222, front - 0.0010, 0.733, "chrome", (math.pi / 2, 0, 0), 40)  # fmt: skip
        self.put("teletype dial", (0.0045, 0.0070, 0.0300), 0.222, front - 0.0150, 0.7180, "key", 0.0015)  # fmt: skip
        self.put("teletype mark", (0.0012, 0.0006, 0.0090), 0.222, front - 0.0190, 0.7365, "pale", 0.0)  # fmt: skip
        for legend, x, z in (("LÍNEA", -0.026, 0.756), ("NO", 0.0, 0.7625), ("LOCAL", 0.026, 0.756), ("LINE", -0.026, 0.7505), ("LOCAL", 0.026, 0.7505), ("OFF", 0.0, 0.7565)):  # fmt: skip
            self.words(legend, 0.0052, 0.222 + x, front - 0.0013, z, "pale", bold=0.0)
        # The punch, to the left: its four buttons and the lid over its little holes.
        for k, legend in enumerate(("NO", "SÍ", "ATRÁS", "SOLTAR")):
            x = -0.386 + k * 0.0275
            self.turned("teletype button", [(0.0, 0.0), (0.0085, 0.0), (0.0080, 0.0070), (0.0, 0.0078)], x, -0.040, 0.8000, "red" if k == 0 else "key", steps=24)  # fmt: skip
            made = self.words(legend, 0.0052, x, -0.0590, 0.8004, "ink", (0, 0, 0), 0.0)
            made.data.resolution_u = 2
        self.put("punch lid", (0.062, 0.070, 0.020), -0.375, 0.030, 0.799, "chrome", 0.004)
        self.put("punch slot", (0.032, 0.0010, 0.0030), -0.375, -0.0056, 0.8050, "black", 0.0)
        # The ribbon, black and red, from one spool to the other before the platen.
        spool = [(0.0, 0.0), (0.0270, 0.0), (0.0270, 0.0012), (0.0110, 0.0020), (0.0110, 0.0110), (0.0270, 0.0118), (0.0270, 0.0130), (0.0060, 0.0132), (0.0050, 0.0200), (0, 0.0202)]  # fmt: skip
        for side in (-1, 1):
            self.turned("ribbon spool", spool, side * 0.150, 0.010, 0.8622, "chrome", steps=40)
            self.turned("ribbon", [(0.0215 + 0.002 * side, 0.0021), (0.0215 + 0.002 * side, 0.0109)], side * 0.150, 0.010, 0.8622, "ink", steps=40)  # fmt: skip
            rod("ribbon post", 0.0024, 0.020, self.on(side * 0.118, 0.0420, 0.8720), self.mats["chrome"], "Z", 0.0004, 12)  # fmt: skip
        way = [(-0.150, 0.0315), (-0.119, 0.0448), (0.0, 0.0462), (0.119, 0.0448), (0.150, 0.0335)]
        for name, low, high in (("ink", 0.8690, 0.8734), ("red", 0.8646, 0.8690)):
            verts = [self.on(x, y, z) for x, y in way for z in (low, high)]
            faces = [(2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1) for k in range(len(way) - 1)]
            made = add("ribbon", _mesh("ribbon", verts, faces), self.mats[name])
            made.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.0002
        # What strikes: a drum with all of its letters, on the rail it runs along.
        rod("type rail", 0.0030, 0.300, self.on(0, 0.0280, 0.8700), self.mats["chrome"], "X", 0.0005, 14)  # fmt: skip
        self.turned("type drum", [(0.0, 0.0), (0.0098, 0.0), (0.0102, 0.0015), (0.0102, 0.0200), (0.0098, 0.0215), (0, 0.0215)], 0.060, 0.0290, 0.8630, "steel", steps=24)  # fmt: skip
        for row in range(4):
            for k in range(16):
                a = 2 * math.pi * k / 16
                spot = (0.060 + 0.0103 * math.cos(a), 0.0290 + 0.0103 * math.sin(a), 0.8660 + row * 0.0046)  # fmt: skip
                self.put("type", (0.0010, 0.0014, 0.0022), *spot, "chrome", 0.0, (0, 0, a))
        # Where its lid closes, the slots it breathes through, and its screws.
        outline_plate("teletype seam", rounded(0.5808, 0.3408, 0.0302, 8), [], 0.0016, self.mats["ink"], self.on(0, 0.09, 0.6960), bevel=0.0)  # fmt: skip
        for side in (-1, 1):
            for k in range(9):
                self.put("teletype slot", (0.0012, 0.0050, 0.0520), side * 0.2902, 0.040 + k * 0.0135, 0.7300, "ink", 0.0)  # fmt: skip
        screw = self.stamp("screw", [(0.0052, 0.0), (0.0050, 0.0012), (0.0036, 0.0020), (0, 0.0022)], "chrome", 18)  # fmt: skip
        for x in (-0.262, 0.262):
            for y in (-0.052, 0.232):
                screw.put(self.on(x, y, 0.8498))
                self.put("screw slot", (0.0082, 0.0010, 0.0004), x, y, 0.8518, "ink", 0.0, (0, 0, x * y * 40))  # fmt: skip
        for x in (-0.200, 0.200):
            for z in (0.120, 0.560):
                screw.put(self.on(x, -0.1602, z), out)
        screw.done()
        self.put("teletype door", (0.360, 0.0024, 0.420), 0, -0.1608, 0.130, "ivory", 0.001)
        self.put("teletype lock", (0.0090, 0.0040, 0.0090), 0.160, -0.1630, 0.340, "chrome", 0.002)
        # The cable, down its back and along the floor.
        line = [(0.14, 0.236, 0.30), (0.15, 0.262, 0.22), (0.15, 0.272, 0.08), (0.17, 0.300, 0.010), (0.27, 0.340, 0.0060), (0.36, 0.320, 0.0060)]  # fmt: skip
        tube("teletype cable", [self.on(*p) for p in line], 0.0050, self.mats["rubber"], 10)

    # -- the stacked discs ----------------------------------------------------

    def discs(self, at):
        """Six platters as wide as a table, that held what a photograph takes up
        today, and the comb that ran in and out between them."""
        self.at = Vector(at)
        self.put("drive", (0.74, 0.74, 0.30), 0, 0, 0.05, "ivory", 0.020)
        self.put("drive foot", (0.66, 0.66, 0.05), 0, 0, 0, "rubber", 0.0)
        self.put("drive band", (0.745, 0.745, 0.030), 0, 0, 0.250, "blue", 0.012)
        self.words(f"{MAKER} · 5 MB", 0.040, 0, -0.3722, 0.165, "ink")
        speed = 6.3
        spins = []
        for k in range(8):
            z = 0.420 + k * 0.066
            plate = [(0.300, 0.0), (0.300, 0.0040), (0.070, 0.0040), (0.070, 0.0)]
            made = self.turned("platter", [*plate, plate[0]], 0, 0, z, "disc", steps=80)
            spins.append(made)
            spins.append(self.turned("spacer", [(0.066, 0.004), (0.066, 0.066), (0, 0.066)], 0, 0, z, "chrome", steps=36))  # fmt: skip
            # A label nobody took off, for one to see it turn.
            if k == 7:
                mark = self.put("platter mark", (0.092, 0.046, 0.0006), 0, 0, 0, "paper", 0.0)
                mark.location = self.on(0.190, 0.02, z + 0.0041)
                spins.append(mark)
                for line, size, up in (("NÓMINAS · PAYROLL", 0.0082, 0.0125), ("Cara 1 · Side 1", 0.0070, 0.0), ("NO BORRAR", 0.0090, -0.0130)):  # fmt: skip
                    ink = "red" if up < -0.01 else "ink"
                    spins.append(self.words(line, size, 0.190, 0.02 + up, z + 0.0049, ink, (0, 0, 0), 0.0))  # fmt: skip
                # An arrow, for whoever puts it on the wrong way.
                for px, py, turn in ((-0.168, 0.0, 0.0), (-0.1858, 0.0090, 0.7), (-0.1858, -0.0090, -0.7)):  # fmt: skip
                    dash = self.put("platter arrow", (0.060 if turn == 0 else 0.031, 0.0060, 0.0005), 0, 0, 0, "pale", 0.0, (0, 0, turn))  # fmt: skip
                    dash.location = self.on(px, py, z + 0.0041 + abs(turn) * 0.0002)
                    spins.append(dash)
        spins.append(self.turned("spindle", [(0.030, 0), (0.030, 0.050), (0.018, 0.064), (0, 0.066)], 0, 0, 0.948, "chrome"))  # fmt: skip
        for part in spins:
            part["spin"] = [*self.on(0, 0, 0.6), 0.0, 0.0, 1.0, speed, -1e4]
        rod(
            "comb post", 0.026, 0.62, self.on(0.330, 0.0, 0.650), self.mats["steel"], "Z", 0.003, 24
        )
        for k in range(9):
            z = 0.400 + k * 0.066
            self.put("comb", (0.220, 0.026, 0.0060), 0.230, 0.0, z, "steel", 0.002)
            self.put("head", (0.022, 0.020, 0.0100), 0.124, 0.0, z - 0.002, "red" if k == 4 else "key", 0.001)  # fmt: skip
        lid = [(0.350, 0.352), (0.350, 0.985), (0.335, 1.015), (0.300, 1.026), (0, 1.028)]
        self.turned("drive lid", lid, 0, 0, 0, "glass", steps=56)
        self.turned("drive ring", [(0.346, 0.350), (0.358, 0.350), (0.358, 0.364), (0.346, 0.366)], 0, 0, 0, "chrome", steps=56)  # fmt: skip
        self.turned("lid knob", [(0.040, 1.028), (0.046, 1.040), (0.040, 1.056), (0, 1.060)], 0, 0, 0, "key", steps=28)  # fmt: skip

    # -- the fan --------------------------------------------------------------

    def fan(self, at):
        """An old one, of brass and enamel, that keeps the machines cool."""
        self.at = Vector(at)
        self.turned("fan foot", [(0.190, 0.0), (0.195, 0.012), (0.160, 0.034), (0.050, 0.052), (0.026, 0.080), (0, 0.080)], 0, 0, 0, "black", steps=48)  # fmt: skip
        rod("fan pole", 0.0130, 1.00, self.on(0, 0, 0.560), self.mats["chrome"], "Z", 0.002, 20)
        high, r = 1.150, 0.215
        motor = [(0.0, -0.030), (0.052, -0.026), (0.062, 0.0), (0.062, 0.080), (0.044, 0.120), (0.0, 0.128)]  # fmt: skip
        self.turned("fan motor", motor, 0, 0.03, high, "black", (-math.pi / 2, 0, 0), 40)
        self.put("fan neck", (0.030, 0.036, 0.080), 0, 0.045, high - 0.110, "black", 0.004)
        pivot = self.on(0, -0.045, high)
        for k in range(4):
            a = math.pi / 2 * k
            verts, faces, n, m = [], [], 9, 6
            for i in range(n):
                share = i / (n - 1)
                far = 0.030 + share * (r - 0.050)
                wide = 0.030 + 0.115 * math.sin(math.pi * min(share * 0.72 + 0.12, 1.0))
                for j in range(m):
                    u = j / (m - 1) - 0.5
                    across = wide * u + 0.030 * share
                    deep = -0.052 * u * (1.0 - 0.35 * share)
                    px, pz = across, far
                    c, s = math.cos(a), math.sin(a)
                    verts.append((px * c - pz * s, deep, px * s + pz * c))
            for i in range(n - 1):
                for j in range(m - 1):
                    q = i * m + j
                    faces.append((q, q + 1, q + m + 1, q + m))
            blade = add("fan blade", smooth(_mesh("fan blade", verts, faces), 80), self.mats["disc"], pivot)  # fmt: skip
            solid = blade.modifiers.new("Solidify", "SOLIDIFY")
            solid.thickness = 0.0014
            blade["spin"] = [*pivot, 0.0, 1.0, 0.0, 7.4, -1e4]
        hub = self.turned("fan hub", [(0.0, -0.020), (0.020, -0.017), (0.034, -0.004), (0.034, 0.030), (0, 0.030)], 0, -0.052, high, "disc", (-math.pi / 2, 0, 0), 28)  # fmt: skip
        hub["spin"] = [*pivot, 0.0, 1.0, 0.0, 7.4, -1e4]
        for off, wide in ((-0.105, 0.110), (-0.085, 0.180), (-0.045, 0.232), (0.005, 0.226)):
            ring = [(wide - 0.0022, 0.0), (wide, 0.0022), (wide + 0.0022, 0.0), (wide, -0.0022), (wide - 0.0022, 0.0)]  # fmt: skip
            self.turned("fan cage", ring, 0, off, high, "chrome", (-math.pi / 2, 0, 0), 56)
        for k in range(20):
            a = 2 * math.pi * k / 20
            c, s = math.cos(a), math.sin(a)
            path = [(0.030, -0.112), (0.110, -0.105), (0.180, -0.085), (0.232, -0.045), (0.226, 0.005), (0.120, 0.030), (0.060, 0.034)]  # fmt: skip
            tube("fan cage", [self.on(c * w, y, high + s * w) for w, y in path], 0.0015, self.mats["chrome"], 4)  # fmt: skip
        # Before all of them, where the wires end, the maker's badge.
        badge = [(0.0, 0.106), (0.034, 0.106), (0.038, 0.110), (0.037, 0.115), (0.031, 0.1175), (0, 0.1185)]  # fmt: skip
        self.turned("fan badge", badge, 0, 0, high, "red", UPRIGHT, 40)
        self.words(MAKER, 0.0190, 0, -0.1190, high + 0.0005, "pale", bold=0.0004)
        # What it is raised by, a collar with its knob; what it is tilted by, and what sets it
        # swinging. On its foot, a key for each speed, and one of them down.
        collar = [(0.0132, 0), (0.0215, 0.001), (0.0225, 0.006), (0.0200, 0.040), (0.0160, 0.052), (0.0132, 0.053)]  # fmt: skip
        self.turned("fan collar", collar, 0, 0, 0.640, "black", steps=36)
        self.turned("fan pole", [(0.0175, 0), (0.0175, 0.570), (0, 0.570)], 0, 0, 0.075, "chrome", steps=32)  # fmt: skip
        knob = [(0, 0), (0.0045, 0), (0.0045, 0.012), (0.0150, 0.014), (0.0160, 0.018), (0.0160, 0.027), (0.0140, 0.031), (0, 0.032)]  # fmt: skip
        self.turned("fan knob", knob, 0.018, 0, 0.664, "black", (0, math.pi / 2, 0), 18)
        self.turned("fan knob", knob, 0.013, 0.045, high - 0.080, "black", (0, math.pi / 2, 0), 18)
        self.turned("fan knob", [(0.0060, 0), (0.0060, 0.020), (0.0085, 0.022), (0.0085, 0.030), (0, 0.032)], 0, 0.092, high + 0.056, "chrome", steps=24)  # fmt: skip
        for k in range(4):
            down = 0.006 if k == 1 else 0.0
            x, y = -0.048 + k * 0.032, -0.112
            self.put("fan key", (0.024, 0.020, 0.022), x, y, 0.036 - down, "ivory", 0.003, (0.30, 0, 0))  # fmt: skip
            self.words(str(k), 0.0105, x, y - 0.0065, 0.0583 - down, "ink", (0.30, 0, 0))
        # Its flex, that nobody has wound up.
        flex = [(0.0, 0.150, 0.022), (0.02, 0.215, 0.006), (0.12, 0.300, 0.004), (0.24, 0.270, 0.004), (0.25, 0.160, 0.004), (0.16, 0.135, 0.009), (0.13, 0.240, 0.010), (0.22, 0.380, 0.004), (0.30, 0.520, 0.004)]  # fmt: skip
        tube("fan flex", [self.on(*p) for p in flex], 0.0033, self.mats["key"], 8)
        self.put(
            "fan plug", (0.030, 0.042, 0.024), 0.307, 0.540, 0.0004, "key", 0.006, (0, 0, -0.45)
        )
        for side in (-1, 1):
            pin = rod("fan pin", 0.0022, 0.019, self.on(0.318 + side * 0.0084, 0.568 + side * 0.004, 0.0125), self.mats["chrome"], "Y", 0.0008, 14)  # fmt: skip
            pin.rotation_euler = (math.pi / 2, 0, -0.45)

    # -- the home computer ----------------------------------------------------

    def home_computer(self, at, screen):
        """The one that was in the living room: a keyboard with the whole computer
        in it, a television, tapes and a game half typed. `screen`, what its
        picture is made of; it gives it back, for whoever switches it on."""
        self.at = Vector(at)
        top = 0.700
        self.put("table", (1.20, 0.68, 0.030), 0, 0, top - 0.030, "wood", 0.004)
        for x in (-0.55, 0.55):
            for y in (-0.29, 0.29):
                rod("table leg", 0.015, top - 0.03, self.on(x, y, (top - 0.03) / 2), self.mats["black"], "Z", 0.001, 16)  # fmt: skip
        # The set: its box, narrower at the back, the tube and its dials.
        cx, cy, w, h = -0.08, 0.10, 0.560, 0.430
        self.put("television", (w, 0.300, h), cx, cy + 0.03, top + 0.030, "wood", 0.020)
        self.put("television", (w * 0.78, 0.16, h * 0.78), cx, cy + 0.24, top + 0.070, "black", 0.030)  # fmt: skip
        self.put("television face", (w - 0.030, 0.014, h - 0.030), cx, cy - 0.122, top + 0.045, "black", 0.006)  # fmt: skip
        for x in (-0.20, 0.20):
            self.put("television foot", (0.030, 0.22, 0.030), cx + x, cy + 0.02, top, "rubber", 0.004)  # fmt: skip
        sx, wide, tall, low = cx - 0.055, 0.390, 0.300, top + 0.095
        outline_plate("television rim", rounded(wide + 0.028, tall + 0.028, 0.040, 8), [rounded(wide, tall, 0.034, 8)], 0.010,
                      self.mats["chrome"], self.on(sx, cy - 0.129, low + tall / 2), UPRIGHT, 0.002)  # fmt: skip
        # The glass bulges: so does what is lit on it.
        n, m, verts, faces = 27, 21, [], []

        def bulge(u, v):
            return cy - 0.1297 - 0.018 * (1 - u * u) * (1 - v * v)

        for i in range(n):
            for j in range(m):
                u, v = 2 * i / (n - 1) - 1, 2 * j / (m - 1) - 1
                # Its corners are round, and the rim covers where it ends.
                x, z = u * (1 - 0.050 * v**6), v * (1 - 0.065 * u**6)
                verts.append((sx + x * wide / 2, bulge(u, v), low + (z + 1) * tall / 2))
        for i in range(n - 1):
            for j in range(m - 1):
                q = i * m + j
                faces.append((q, q + m, q + m + 1, q + 1))
        lit_ = add("screen", smooth(_mesh("screen", verts, faces), 80), screen["back"], self.at)
        made = [lit_]
        rows = ("**** 64 K ****", "", "10 PRINT \"HOLA, VIGILANTE\"", "20 PRINT \"HELLO, GUARD\"", "30 GOTO 10", "RUN",
                "HOLA, VIGILANTE", "HELLO, GUARD", "HOLA, VIGILANTE", "HELLO, GUARD", "BREAK IN 20", "READY.")  # fmt: skip
        for k, row in enumerate(rows):
            if not row:
                continue
            z = low + tall - 0.026 - k * 0.0212
            verts, faces = [], []
            for left, up, long in in_dots(row):
                # Each run of dots, on the glass, which isn't flat.
                x0 = -wide / 2 + 0.026 + left * DOT[0]
                x1, z0 = x0 + long * DOT[0] * 0.97, z - (up + 1) * DOT[1]
                for x, high in ((x0, z0), (x1, z0), (x1, z0 + DOT[1] * 0.90), (x0, z0 + DOT[1] * 0.90)):  # fmt: skip
                    v = 2 * (high - low) / tall - 1
                    verts.append((sx + x, bulge(2 * x / wide, v) - 0.0016, high))
                faces.append(tuple(range(len(verts) - 4, len(verts))))
            made.append(add("screen words", _mesh("screen words", verts, faces), screen["words"], self.at))  # fmt: skip
        for k in range(2):
            self.turned("dial", [(0.026, 0.0), (0.026, 0.010), (0.018, 0.022), (0, 0.023)], cx + 0.215, cy - 0.129, top + 0.350 - k * 0.080, "chrome",
                        UPRIGHT, 32)  # fmt: skip
        for k in range(9):
            self.put("grille", (0.070, 0.006, 0.004), cx + 0.215, cy - 0.130, top + 0.100 + k * 0.014, "chrome", 0.0)  # fmt: skip
        for side in (-1, 1):
            tube("aerial", [self.on(cx, cy + 0.06, top + 0.462), self.on(cx + side * 0.16, cy + 0.08, top + 0.80)], 0.0022, self.mats["chrome"], 1)  # fmt: skip
        self.put("aerial foot", (0.070, 0.050, 0.020), cx, cy + 0.06, top + 0.458, "key", 0.006)
        # The computer, which is its keyboard.
        kx, ky = -0.06, -0.185
        self.put("computer", (0.390, 0.200, 0.036), kx, ky, top + 0.004, "ivory", 0.012, (0.085, 0, 0))  # fmt: skip
        self.put("computer", (0.390, 0.070, 0.030), kx, ky + 0.078, top + 0.030, "ivory", 0.012, (0.085, 0, 0))  # fmt: skip
        tilt = Matrix.Rotation(0.085, 3, "X")
        for row in range(4):
            for k in range(14 - (row == 3) * 4):
                spot = Vector((kx - 0.166 + k * 0.0236 + row * 0.006 + (row == 3) * 0.04, ky + 0.030 - row * 0.0236, top + 0.0430 - row * 0.0020))  # fmt: skip
                mat = "key" if 0 < k < 12 else "ink"
                box("computer key", (0.0190, 0.0190, 0.0105), self.at + spot, self.mats[mat], 0.0035, tilt.to_euler())  # fmt: skip
                if 0 < k < 12:
                    letter = ("1234567890-", "QWERTYUIOP@", "ASDFGHJKL:;", "ZXCVBNM,./ ")[row][
                        k - 1
                    ]
                    if letter != " ":
                        self.words(letter, 0.0082, *(spot + tilt @ Vector((0, 0, 0.01065))), "pale", tilt.to_euler())  # fmt: skip
        self.put("space bar", (0.150, 0.0190, 0.0105), kx, ky - 0.0660, top + 0.0355, "key", 0.0035, (0.085, 0, 0))  # fmt: skip
        self.words(f"{MAKER} 64", 0.0200, kx - 0.130, ky + 0.0770, top + 0.0668, "ink", (0.085, 0, 0))  # fmt: skip
        for k, mat in enumerate(("red", "disc", "go", "blue")):
            stripe = self.put("stripe", (0.0070, 0.040, 0.0012), kx + 0.130 + k * 0.0080, ky + 0.077, top + 0.0634, mat, 0.0, (0.085, 0, 0))  # fmt: skip
            if mat == "go":
                tell(stripe, (0.05, STEADY, 0.0))
        # What it was loaded with, and what it was played with.
        rx, ry = 0.40, -0.10
        self.put("recorder", (0.170, 0.250, 0.050), rx, ry, top, "black", 0.010, (0, 0, -0.14))
        self.put("recorder door", (0.120, 0.078, 0.006), rx - 0.004, ry + 0.040, top + 0.049, "tube", 0.003, (0, 0, -0.14))  # fmt: skip
        for k in range(6):
            a, off = -0.14, -0.060 + k * 0.024
            self.put("recorder key", (0.0200, 0.034, 0.014), rx + off * math.cos(a) - 0.100 * math.sin(a) * -1 - 0.028, ry + off * math.sin(a) - 0.100, top + 0.046,
                     "red" if k == 0 else "chrome", 0.003, (0, 0, a))  # fmt: skip
        for k, (x, y, z, turn, tone) in enumerate(
            ((0.30, 0.16, 0.0, 0.3, "red"), (0.31, 0.17, 0.016, -0.2, "blue"), (0.44, 0.20, 0.0, 1.2, "pale"))
        ):  # fmt: skip
            self.put("cassette", (0.108, 0.069, 0.015), x, y, top + z, tone, 0.003, (0, 0, turn))
            self.words(("AVENTURA", "COMECOCOS", "COPIA 2")[k], 0.0110, x, y, top + z + 0.0152, "ink" if tone == "pale" else "pale", (0, 0, turn), 0.0)  # fmt: skip
        jx, jy = -0.42, -0.16
        self.put("joystick", (0.100, 0.100, 0.034), jx, jy, top, "black", 0.010, (0, 0, 0.3))
        rod("joystick", 0.0085, 0.095, self.on(jx + 0.006, jy, top + 0.082), self.mats["black"], "Z", 0.003, 18).rotation_euler = (0.10, 0.12, 0)  # fmt: skip
        self.turned("joystick", [(0.0, 0.0), (0.015, 0.004), (0.015, 0.030), (0.010, 0.040), (0, 0.042)], jx + 0.012, jy - 0.005, top + 0.115, "black", (0.10, 0.12, 0), 20)  # fmt: skip
        self.turned("fire button", [(0.0130, 0.0), (0.0120, 0.008), (0, 0.009)], jx - 0.026, jy + 0.030, top + 0.034, "red", steps=20)  # fmt: skip
        wire = [(jx + 0.03, jy + 0.05, 0.016), (jx + 0.08, jy + 0.13, 0.005), (-0.24, -0.04, 0.005), (-0.19, -0.075, 0.020)]  # fmt: skip
        tube("wire", [self.on(x, y, top + z) for x, y, z in wire], 0.0026, self.mats["key"], 8)
        wire = [(0.33, 0.02, 0.020), (0.24, -0.03, 0.005), (0.16, -0.06, 0.012), (0.12, -0.09, 0.024)]  # fmt: skip
        tube("wire", [self.on(x, y, top + z) for x, y, z in wire], 0.0026, self.mats["key"], 8)
        self._played_with(top)
        return made

    def _played_with(self, top):
        """What whoever played with it left: the case of the tape that is in, the program he
        copied out by hand over a magazine, a glass; and under the table, what feeds it all."""
        rng = np.random.default_rng(64)
        # The case, open, with its two pegs and the card where somebody wrote what is in it.
        cx, cy, turn = 0.235, -0.283, 0.16
        c, s = math.cos(turn), math.sin(turn)
        there = lambda x, y, z=0.0: (cx + x * c - y * s, cy + x * s + y * c, top + z)  # noqa: E731
        self.put("tape case", (0.110, 0.070, 0.0022), *there(0, 0), "tube", 0.0008, (0, 0, turn))
        for side in (-1, 1):
            self.put("tape case", (0.110, 0.0016, 0.0090), *there(0, side * 0.0342), "tube", 0.0004, (0, 0, turn))  # fmt: skip
            self.turned("tape peg", [(0.0052, 0), (0.0048, 0.0070), (0, 0.0072)], *there(side * 0.0215, 0.004, 0.0022), "tube", steps=20)  # fmt: skip
        self.put("tape card", (0.104, 0.064, 0.0005), *there(0.004, 0.078), "paper", 0.0, (0, 0, turn + 0.09))  # fmt: skip
        on_card = lambda x, y: self.on(*there(0.004 + x, 0.078 + y, 0.0007))  # noqa: E731
        for k, words in enumerate(("JUEGOS", "NO BORRAR")):
            written(words, 0.0095, self.mats["blue"], on_card, (-0.042, 0.012 - k * 0.019), rng, 0.00034)  # fmt: skip
        # The magazine, much read, and the listing over it.
        mx, my, lean = -0.486, 0.155, 0.10
        for k in range(5):
            self.put("magazine", (0.206, 0.272, 0.0011), mx + 0.0008 * k, my - 0.0006 * k, top + k * 0.0012, "paper", 0.0, (0, 0, lean))  # fmt: skip
        self.put("magazine", (0.208, 0.274, 0.0006), mx + 0.004, my - 0.002, top + 0.0060, "blue", 0.0, (0, 0, lean))  # fmt: skip
        self.words("MI PRIMER", 0.0290, mx - 0.010, my + 0.108, top + 0.0067, "pale", (0, 0, lean))
        self.words("ORDENADOR", 0.0290, mx - 0.007, my + 0.078, top + 0.0067, "pale", (0, 0, lean))
        self.put("listing", (0.148, 0.205, 0.0005), mx + 0.012, my - 0.050, top + 0.0070, "card", 0.0, (0, 0, -0.17))  # fmt: skip
        c, s = math.cos(-0.17), math.sin(-0.17)
        on_page = lambda x, y: self.on(
            mx + 0.012 + x * c - y * s, my - 0.050 + x * s + y * c, top + 0.0077
        )  # noqa: E731
        lines = ("10 PRINT HOLA", "20 GOTO 10", "30 REM NO SE", "PARA NUNCA", "40 END")
        for k, words in enumerate(lines):
            written(words, 0.0090, self.mats["ink"], on_page, (-0.062, 0.076 - k * 0.022), rng, 0.00030)  # fmt: skip
        way = Vector((0.93, 0.36, 0)).to_track_quat("Z", "Y").to_euler()
        self.turned("pen", [(0, 0), (0.0036, 0.001), (0.0036, 0.126), (0.0012, 0.138), (0, 0.139)], mx - 0.045, my - 0.142, top + 0.0112, "red", way, 14)  # fmt: skip
        # A glass, and the ring of the one before.
        self.turned("glass", [(0, 0), (0.026, 0.0), (0.029, 0.004), (0.034, 0.112), (0.0326, 0.112), (0.0278, 0.008), (0, 0.008)], 0.545, 0.265, top + 0.0002, "tube", steps=40)  # fmt: skip
        # The strip on the floor with its three plugs, the transformer, and the wires down.
        self.put(
            "power strip", (0.270, 0.055, 0.036), 0.18, 0.245, 0.0, "ivory", 0.006, (0, 0, 0.07)
        )
        for k, (x, y, z) in enumerate(((-0.10, 0.27, 0.72), (-0.26, 0.20, 0.090), (0.40, 0.03, top + 0.010))):  # fmt: skip
            px = 0.10 + k * 0.080
            self.put("power plug", (0.034, 0.034, 0.030), px, 0.240 + k * 0.005, 0.034, "key", 0.006, (0, 0, 0.07))  # fmt: skip
            path = [(px, 0.240, 0.064), (px, 0.262, 0.100), (px * 0.6 + x * 0.4, 0.330, 0.020), (x, 0.345, 0.050), (x, 0.350, z - 0.06), (x, y, z)]  # fmt: skip
            if k == 1:
                # To the transformer, that is on the floor too.
                path = [*path[:2], (0.02, 0.330, 0.010), (-0.15, 0.300, 0.004), (x, 0.262, 0.006), (x, 0.230, 0.028)]  # fmt: skip
            tube("power wire", [self.on(*p) for p in path], 0.0030, self.mats["key"], 8)
        self.put(
            "transformer", (0.105, 0.070, 0.056), -0.26, 0.200, 0.0, "key", 0.008, (0, 0, -0.25)
        )
        path = [(-0.26, 0.17, 0.030), (-0.24, 0.05, 0.004), (-0.10, 0.30, 0.005), (-0.02, 0.352, 0.200), (-0.02, 0.350, 0.640), (-0.05, -0.06, top + 0.012)]  # fmt: skip
        tube("power wire", [self.on(*p) for p in path], 0.0026, self.mats["key"], 8)
        path = [
            (0.315, 0.250, 0.018),
            (0.42, 0.30, 0.005),
            (0.50, 0.40, 0.004),
            (0.46, 0.52, 0.004),
        ]
        tube("power wire", [self.on(*p) for p in path], 0.0034, self.mats["key"], 8)

    # -- a tile that was lifted -----------------------------------------------

    def tile(self, at):
        """Under the floor it is all cables: a tile is up, and what one sees is a hole more than a
        hand deep, on legs, that goes on under the tiles round it. The floor has its own opening
        there: see `building.HOLE`."""
        self.at = Vector(at)
        # As many as the cables of before drew: what comes after is to fall where it did.
        self.rng.normal(0, 1, 68)
        # A hair nearer than the opening of the floor, for its own edge not to be seen.
        deep, half, dark = 0.285, 0.298, 0.62
        # The slab the legs stand on, and the dark there is all round.
        self.put("hollow", (2 * dark, 2 * dark, 0.012), 0, 0, -deep - 0.012, "under slab", 0.0)
        for side in (-1, 1):
            self.put("hollow", (2 * dark, 0.012, deep - 0.036), 0, side * dark, -deep, "tube", 0.0)
            self.put("hollow", (0.012, 2 * dark, deep - 0.036), side * dark, 0, -deep, "tube", 0.0)
            # The four tiles round it, seen by their edge: board between two skins.
            more = dark - half
            for low, thick, mat in ((-0.0045, 0.0040, "under skin"), (-0.0350, 0.0305, "under board"), (-0.0362, 0.0012, "steel")):  # fmt: skip
                self.put("hollow edge", (2 * dark, more, thick), 0, side * (half + more / 2), low, mat, 0.0)  # fmt: skip
                self.put("hollow edge", (more, 2 * half, thick), side * (half + more / 2), 0, low, mat, 0.0)  # fmt: skip
            self.put("hollow rail", (2 * half - 0.05, 0.022, 0.026), 0, side * half, -0.0640, "steel", 0.002)  # fmt: skip
            self.put("hollow rail", (0.022, 2 * half - 0.05, 0.026), side * half, 0, -0.0640, "steel", 0.002)  # fmt: skip
            # A leg under each corner, with its nut and its head.
            for y in (-half, half):
                x = side * half
                self.turned("hollow leg", [(0, 0), (0.052, 0), (0.052, 0.003), (0.013, 0.005), (0.011, 0.012), (0.011, deep - 0.075), (0, deep - 0.075)], x, y, -deep, "steel", steps=24)  # fmt: skip
                self.turned("hollow nut", [(0, 0), (0.017, 0.001), (0.018, 0.006), (0.017, 0.013), (0, 0.014)], x, y, -0.098, "steel", steps=6)  # fmt: skip
                self.turned("hollow head", [(0, 0), (0.007, 0), (0.007, 0.028), (0.044, 0.030), (0.044, 0.035), (0, 0.035)], x, y, -0.0735, "steel", steps=24)  # fmt: skip
        self._looms(np.random.default_rng(15), deep, dark)

    def _looms(self, rng, deep, dark):
        """What goes through there: looms of cables tied by hand every span, one over another,
        and two that somebody pulled through later and never tied."""
        turns = np.arange(6) * math.pi / 3
        seven = [(0.0, 0.0), *((math.cos(a), math.sin(a)) for a in turns)]
        way = np.linspace(-dark, dark, 9)
        # Along x or y; how far across at each end, how high over the slab, how thick each cable
        # is, and what most of them are of.
        looms = (
            ("x", -0.205, -0.150, 0.0245, 0.0078, "key"),
            ("x", -0.070, -0.095, 0.0215, 0.0068, "under grey"),
            ("x", 0.150, 0.205, 0.0275, 0.0088, "key"),
            ("y", -0.120, -0.030, 0.0760, 0.0070, "under grey"),
            ("y", 0.155, 0.110, 0.0800, 0.0074, "key"),
        )
        odd = {(0, 2): "blue", (2, 4): "carton", (3, 1): "red"}
        for n, (along, start, end, up, thick, most) in enumerate(looms):

            def put(w, v, z, along=along):
                return self.on(w, v, z) if along == "x" else self.on(v, w, z)

            across = np.linspace(start, end, 9) + rng.normal(0, 0.010, 9)
            high, twist = up - deep + rng.uniform(0, 0.005, 9), rng.uniform(0, math.pi)
            for one, (a, b) in enumerate(seven):
                line = []
                for k, w in enumerate(way):
                    c, s, far = math.cos(twist + 0.12 * k), math.sin(twist + 0.12 * k), 2.03 * thick
                    shaken = rng.normal(0, 0.0007, 2)
                    line.append(put(w, across[k] + far * (a * c - b * s) + shaken[0], high[k] + far * (a * s + b * c) + shaken[1]))  # fmt: skip
                tube("floor cable", line, thick, self.mats[odd.get((n, one), most)], 5)
            # Waxed cord round it, twice, and the ends of its knot.
            r = 3.10 * thick
            for w in np.arange(-2, 3) * 0.135 + rng.normal(0, 0.008, 5):
                v, z = np.interp(w, way, across), np.interp(w, way, high)
                for more in (0.0, 0.0030):
                    ring = [put(w + more, v + r * math.cos(q), z + r * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 13)]  # fmt: skip
                    tube("floor cord", ring, 0.0011, self.mats["under cord"], 3)
                ends = [put(w, v - 0.004, z + r), put(w + 0.004, v + 0.002, z + r + 0.004), put(w + 0.010, v + 0.012, z + r - 0.001)]  # fmt: skip
                tube("floor cord", ends, 0.0010, self.mats["under cord"], 3)
        # Over them, what came later: a white one, slack, and a red one that crosses it.
        white = ((-0.61, 0.05, -0.150), (-0.30, 0.02, -0.168), (-0.10, -0.06, -0.170), (0.12, 0.04, -0.166), (0.28, 0.02, -0.160), (0.61, -0.08, -0.150))  # fmt: skip
        tube("floor cable", [self.on(*p) for p in white], 0.0046, self.mats["pale"], 8)
        red = ((-0.61, -0.26, -0.200), (-0.24, -0.20, -0.190), (0.02, -0.16, -0.160), (0.17, 0.02, -0.152), (0.20, 0.30, -0.120), (0.24, 0.61, -0.120))  # fmt: skip
        tube("floor cable", [self.on(*p) for p in red], 0.0040, self.mats["red"], 8)
        # The label tied to it, a screw that nobody found, and the legs' dust.
        lean = (0.10, 0.06, 0.35)
        self.put("floor label", (0.062, 0.028, 0.0006), -0.06, -0.072, -0.1600, "carton", 0.0, lean)
        self.words("SLX 7-B", 0.0105, -0.060, -0.072, -0.1590, "ink", lean)
        self.turned("floor screw", [(0, 0), (0.0042, 0), (0.0046, 0.002), (0.0024, 0.003), (0.0022, 0.016), (0, 0.018)], 0.045, 0.080, -deep + 0.004, "steel", (0, 1.45, 0.7), 14)  # fmt: skip


def around():
    from pieces.great_sketches import around as room

    room()


def build(at):
    """All of them in a row, to be looked at."""
    x, y, z = at
    room = Room()
    screen = {
        "back": lit("screen", (0.10, 0.20, 0.55), 1.4),
        "words": lit("screen words", (0.55, 0.78, 1.0), 5.0),
    }
    room.punch((x - 3.9, y, z))
    room.cards((x - 2.6, y, z))
    room.teletype((x - 1.8, y, z))
    room.home_computer((x - 0.6, y, z), screen)
    room.fan((x + 0.4, y, z))
    room.discs((x + 1.2, y, z))
    room.console((x + 3.0, y, z))
    room.tile((x + 0.2, y - 1.2, z))
    import bpy

    for obj in bpy.data.objects:
        if obj.type != "LIGHT":
            obj.color = (1, 1, 1, 1)
