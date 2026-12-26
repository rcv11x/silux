"""What stands on the floor of the tapes' room: the card punch, the boxes of cards,
the console with its lamps, the teletype that goes on printing, the stacked discs,
the fan, and the home computer by the door that is still shut.

Each is made square on, facing -Y, with `at` the middle of its foot; whoever puts
it in the room turns it. What moves says how: `track` and `spin` are read by
`museum_to_engine.collect`.
"""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, lathe, lathe_mesh, material, rod, smooth, text, tube

from pieces.great_machine import BLINKS, STEADY, Stamp, enamel, lit, tell
from pieces.great_sketches import shot
from pieces.parts import MAKER, outline_plate, rounded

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
            x = -0.26 + k * 0.25
            self.put("card", (0.187, 0.0014, 0.083), x, -0.011, 0.840, "card", 0.0, (-0.18, 0, 0))
            for n in range(26):
                hole = (-0.085 + self.rng.integers(0, 38) * 0.0045, self.rng.integers(0, 10) * 0.0070)  # fmt: skip
                self.put("hole", (0.0022, 0.0008, 0.0046), x + hole[0], -0.0125 + 0.18 * hole[1], 0.846 + hole[1], "ink",
                         0.0, (-0.18, 0, 0))  # fmt: skip
        # Where they wait, a hand high, and where they end up.
        for x, high, lean in ((0.44, 0.105, 0.0), (-0.44, 0.060, 0.12)):
            self.put("hopper", (0.215, 0.115, 0.014), x, 0.17, 0.938, "chrome", 0.003)
            for side in (-1, 1):
                self.put("hopper", (0.010, 0.110, 0.150), x + side * 0.104, 0.17, 0.945, "chrome", 0.003)  # fmt: skip
            count = int(high / 0.0042)
            for k in range(count):
                slip = self.rng.normal(0, 0.0012, 2)
                self.put("card", (0.187, 0.083, 0.0036), x + slip[0], 0.17 + slip[1], 0.952 + k * 0.0042, "card", 0.0,
                         (0, 0, lean * self.rng.normal(0, 0.15)))  # fmt: skip
        self._way_out()
        # Its keyboard, on a flex of its own.
        self.put("keyboard", (0.40, 0.21, 0.045), -0.05, -0.235, 0.740, "grey", 0.012, (0.10, 0, 0))
        self._punch_keys()
        self.words(f"{MAKER} · PERFORADORA · CARD PUNCH", 0.026, 0, -0.0012, 0.915, "ink")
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
                for row in range(2):
                    for k in range(60):
                        if 34 < k < 38 and row:
                            continue
                        lean = self.rng.normal(0.05, 0.02)
                        self.put("card", (0.0036, 0.083, 0.187), *there(-0.198 + k * 0.0066, -0.052 + row * 0.104, 0.024), "card",
                                 0.0, (0, lean, turn))  # fmt: skip
            self.put("carton label", (0.15, 0.0012, 0.070), *there(0, -0.1212, 0.055), "paper", 0.0, rot)  # fmt: skip
            x, y, z = there(0, -0.1224, 0.102)
            self.words(("NÓMINAS", "CENSO", "INVENTARIO", "TARJETAS", "PRUEBAS")[n], 0.022, x, y, z, "ink", (math.pi / 2, 0, turn))  # fmt: skip
            x, y, z = there(0, -0.1224, 0.074)
            self.words("2000 TARJETAS · CARDS", 0.0085, x, y, z, "ink", (math.pi / 2, 0, turn))

    # -- the console ----------------------------------------------------------

    def console(self, at):
        """Where whoever ran the machine sat: a hundred lamps nobody could read
        but him."""
        self.at = Vector(at)
        out = Matrix.Rotation(math.pi / 2, 3, "X")
        self.put("console", (2.20, 0.62, 0.050), 0, -0.10, 0.700, "ivory", 0.012)
        for x in (-0.86, 0.86):
            self.put("console", (0.44, 0.52, 0.62), x, -0.06, 0.08, "green", 0.008)
            self.put("console foot", (0.40, 0.46, 0.08), x, -0.06, 0, "rubber", 0.0)
            for k in range(3):
                self.put("drawer", (0.40, 0.012, 0.18), x, -0.322, 0.10 + k * 0.195, "green", 0.004)
                self.put("drawer pull", (0.11, 0.014, 0.014), x, -0.332, 0.230 + k * 0.195, "chrome", 0.003)  # fmt: skip
        self.put("console back", (2.20, 0.34, 0.700), 0, 0.27, 0.0, "green", 0.010)
        lean = -0.16
        tilt = Matrix.Rotation(lean, 3, "X")
        low = Vector((0, 0.105, 0.750))
        self.put(
            "console panel", (2.16, 0.040, 0.500), 0, 0.125, 0.750, "ivory", 0.010, (lean, 0, 0)
        )
        self.put("console top", (2.20, 0.20, 0.030), 0, 0.300, 1.228, "ivory", 0.010)
        self.put("console body", (2.14, 0.17, 0.470), 0, 0.330, 0.760, "green", 0.0)

        def there(px, up, off=0.0):
            return low + tilt @ Vector((px, -off, up))

        face = tilt @ out
        stamps = {
            name: self.stamp(name, self.lens(0.0066), name, 10) for name in ("neon", "lamp", "off")
        }
        rim = self.stamp("rim", [(0.0068, 0), (0.0100, 0), (0.0092, 0.0026), (0.0068, 0.0030)], "chrome", 12)  # fmt: skip
        for block, x in enumerate((-0.80, -0.27, 0.26, 0.79)):
            spot = there(x, 0.235, 0.0008)
            box("console field", (0.480, 0.0030, 0.230), self.at + spot, self.mats["black"], 0.001, (lean, 0, 0))  # fmt: skip
            for row in range(8):
                for k in range(17):
                    chance = self.rng.random()
                    told, name = None, "off"
                    if chance < 0.50:
                        name = "lamp" if block == 2 else "neon"
                        how = BLINKS if self.rng.random() < 0.40 else STEADY
                        told = (0.05 + self.rng.random() * 0.2, how, self.rng.random())
                    place = self.at + there(x - 0.216 + k * 0.027, 0.256 + row * 0.0262, 0.0042)
                    stamps[name].put(place, face, 1.0, told or (0.0, 0.0, 0.0))
                    rim.put(place, face)
            words = ("REGISTRO A · REGISTER A", "REGISTRO B · REGISTER B", "NÚCLEOS · CORE", "CINTAS · TAPES")[block]  # fmt: skip
            self.words(words, 0.019, *there(x, 0.478, 0.0012), "ink", face.to_euler())
        for stamp in (*stamps.values(), rim):
            stamp.done()
        levers = self.stamp("lever", [(0.0062, 0), (0.0062, 0.004), (0.0030, 0.005), (0.0044, 0.026), (0, 0.028)], "chrome", 10)  # fmt: skip
        for k in range(48):
            up = self.rng.random() < 0.5
            place = self.at + there(-0.94 + k * 0.040, 0.165, 0.001)
            levers.put(place, face @ Matrix.Rotation(0.42 if up else -0.42, 3, "X"))
        levers.done()
        for k, (mat, word) in enumerate(
            (("go", "MARCHA"), ("pale", "PASO"), ("pale", "CARGAR"), ("red", "PARO"))
        ):
            x = 0.56 + k * 0.125
            key = box("console key", (0.090, 0.016, 0.050), self.at + there(x, 0.060, 0.0), self.mats[mat], 0.004, (lean, 0, 0))  # fmt: skip
            if mat == "go":
                tell(key, (0.05, STEADY, 0.0))
            self.words(word, 0.013, *there(x, 0.045, 0.0008), "ink", face.to_euler())
        # What is left on it: a binder, open, and a cup.
        for side in (-1, 1):
            self.put("binder", (0.225, 0.290, 0.018), -0.32 + side * 0.114, -0.17, 0.750, "paper", 0.003, (0, side * -0.05, 0.0))  # fmt: skip
        self.put("binder cover", (0.470, 0.300, 0.004), -0.32, -0.17, 0.750, "blue", 0.001)
        for side, page in ((-1, MANUAL[0]), (1, MANUAL[1])):
            lean = Matrix.Rotation(side * -0.05, 3, "Y")
            for k, line in enumerate(page):
                off = lean @ Vector((-0.094, 0.0, 0.0184))
                says = self.words(line, 0.0135 if k else 0.0165, -0.32 + side * 0.114 + off.x, -0.045 - k * 0.0195, 0.750 + off.z, "ink",
                                  lean.to_euler())  # fmt: skip
                says.data.align_x = "LEFT"
        cup = [(0.030, 0.0), (0.036, 0.004), (0.040, 0.085), (0.0375, 0.085), (0.034, 0.010), (0, 0.010)]  # fmt: skip
        self.turned("cup", cup, 0.24, -0.22, 0.750, "pale", steps=32)
        ring = [self.on(0.24 + 0.038 + 0.026 * math.sin(a), -0.22, 0.792 + 0.026 * math.cos(a)) for a in np.linspace(0.2, 2.9, 9)]  # fmt: skip
        tube("cup", ring, 0.0042, self.mats["pale"], 5)

    # -- the teletype ---------------------------------------------------------

    def teletype(self, at, tracks, paper):
        """It types by itself, a line and another, and the paper goes up. `paper`
        gives the way of what is written on it."""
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
        # Three lines that come again and again.
        step, lines = 0.0118, 3
        track = paper(tracks, step, lines, 1.7, 0.0)
        rows = ("SALA 3 .... SIN NOVEDAD", "ROOM 3 .... ALL QUIET", "03:14 ... 5 OK  1 ERROR")
        for k in range(29):
            z = 0.842 + k * step
            made = self.words(rows[(-k) % lines], 0.0098, 0, 0.0494, z, "ink", bold=0.00018)
            made.data.resolution_u = 2
            made["track"] = track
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
        return made

    # -- a tile that was lifted -----------------------------------------------

    def tile(self, at):
        """Under the floor it is all cables: a tile is up, with what lifts it."""
        self.at = Vector(at)
        self.put("hollow", (0.600, 0.600, 0.0020), 0, 0, 0.0004, "tube", 0.0)
        for side in (-1, 1):
            self.put("hollow edge", (0.600, 0.022, 0.0060), 0, side * 0.300, 0, "steel", 0.001)
            self.put("hollow edge", (0.022, 0.600, 0.0060), side * 0.300, 0, 0, "steel", 0.001)
        tones = ("key", "key", "blue", "red", "carton", "key", "pale")
        for k in range(17):
            y = -0.26 + k * 0.033 + self.rng.normal(0, 0.006)
            bend = self.rng.normal(0, 0.035, 3)
            line = [(-0.292, y, 0.006), (-0.12, y + bend[0], 0.012 + 0.010 * (k % 3)), (0.10, y + bend[1], 0.010 + 0.012 * (k % 2)), (0.292, y + bend[2], 0.006)]  # fmt: skip
            tube("floor cable", [self.on(*p) for p in line], 0.0075 + 0.003 * (k % 3 == 0), self.mats[tones[k % 7]], 8)  # fmt: skip


def around():
    from pieces.great_sketches import around as room

    room()


def build(at):
    """All of them in a row, to be looked at."""
    import moves

    x, y, z = at
    room, tracks = Room(), moves.Tracks()
    screen = {
        "back": lit("screen", (0.10, 0.20, 0.55), 1.4),
        "words": lit("screen words", (0.55, 0.78, 1.0), 5.0),
    }
    room.punch((x - 3.9, y, z))
    room.cards((x - 2.6, y, z))
    room.teletype((x - 1.8, y, z), tracks, moves.paper)
    room.home_computer((x - 0.6, y, z), screen)
    room.fan((x + 0.4, y, z))
    room.discs((x + 1.2, y, z))
    room.console((x + 3.0, y, z))
    room.tile((x + 0.2, y - 1.2, z))
    import bpy

    for obj in bpy.data.objects:
        if obj.type != "LIGHT":
            obj.color = (1, 1, 1, 1)
