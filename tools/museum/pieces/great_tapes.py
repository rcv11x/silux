"""The tape cabinets: sixteen in a row, cream and bottle green, as tall as a
person. Behind the glass of each, two reels that turn, what reads the tape, and
the two columns where it hangs in a loop that goes up and down, for the reels to
have time to start and stop.

A few are off, and one was left open. They face -Y; `at` is the middle of the
row, on the floor.
"""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, emission, lamp, lathe_mesh, material, rod, smooth, text

from pieces.great_machine import Stamp, enamel
from pieces.great_sketches import shot
from pieces.parts import MAKER, outline_plate, rounded

SHOT = shot((0.95, -4.40, 1.62), (0.20, 0.0, 1.05), 28)
UPRIGHT = (math.pi / 2, 0, 0)
COUNT, WIDE, TALL = 16, 0.95, 1.88
# Which are off, and the ones somebody left open, with how far, in degrees: one ajar, and
# another right back, that is the one its tape gets out of (`spill.rs`).
ASLEEP, OPEN = (0, 3, 9, 12, 14), {5: -104, 10: -164}
# Where the front is, from the middle of the row.
FRONT = -0.33
REEL, UP, ASIDE = 0.168, 1.545, 0.200
# The columns: where, how wide, from where to where, and how far their loop goes.
COLUMN, SLOT, LOW, HIGH = 0.268, 0.124, 0.515, 1.325
# What each key over the glass says, what there is on each tape, and what the first one has
# on its door: the words, how tall, how high and in which ink.
KEYS = ("LISTA READY", "CARGA LOAD", "EN LÍNEA ON LINE", "PROTEGIDA", "ERROR")
HOLDS = ("—", "NÓMINAS", "CENSO 1960", "—", "MAREAS", "INVENTARIO", "ÓRBITAS", "PRUEBAS",
         "ALMACÉN", "—", "METEOROLOGÍA", "SOCIOS", "—", "COPIA DEL 07", "—", "NADA AÚN")  # fmt: skip
NOTICE = (
    ("FUERA DE SERVICIO", 0.0220, 0.034, "ink"),
    ("OUT OF ORDER", 0.0220, 0.004, "ink"),
    ("Se comió la cinta del 14 de marzo.", 0.0100, -0.028, "red"),
    ("It ate the tape of 14 March.", 0.0100, -0.045, "red"),
)


def materials():
    return {
        "cream": enamel("tape cream", (0.420, 0.385, 0.295), 0.40, 0.25),
        "green": enamel("tape green", (0.020, 0.066, 0.049), 0.42, 0.15),
        "slot": material("tape slot", (0.520, 0.500, 0.430), 0.55),
        "edge": surfaces.brushed_aluminium("tape chrome", 0.10),
        "flange": surfaces.valve_metal("tape flange", (0.62, 0.62, 0.61), 1.0, 0.30),
        "tape": material("tape brown", (0.052, 0.026, 0.014), 0.26),
        "steel": surfaces.valve_metal("tape steel", (0.42, 0.42, 0.43), 1.0, 0.26),
        "dark": material("tape dark", (0.016, 0.016, 0.018), 0.45),
        "rubber": material("tape rubber", (0.012, 0.012, 0.013), 0.55),
        "ink": material("tape ink", (0.016, 0.014, 0.012), 0.5),
        "chalk": material("tape chalk", (0.62, 0.58, 0.48), 0.6),
        "red": material("tape red", (0.420, 0.030, 0.015), 0.35),
        "card": material("tape card", (0.560, 0.500, 0.370), 0.80),
        "gum": material("tape gum", (0.520, 0.360, 0.130), 0.35),
        "pane": surfaces.valve_glass("tape glass", None, 0.0),
        "strip": emission("tape strip", (1.0, 0.86, 0.64), 5.0),
        "amber": emission("tape amber", (1.0, 0.62, 0.22), 2.4),
        "lit green": emission("tape lit green", (0.16, 1.0, 0.36), 1.8),
        "lit red": emission("tape lit red", (1.0, 0.075, 0.030), 2.6),
    }


def around():
    from pieces.great_sketches import around as room

    room()


class Tapes:
    def __init__(self, at):
        self.at, self.mats = Vector(at), materials()
        self.rng = np.random.default_rng(1960)
        # What turns: its two reels, by cabinet and side; and what goes up and
        # down, by cabinet and side, with how far.
        self.reels, self.loops, self.lamps = [], [], []
        hole = [(0.0062, 0.0004), (0.0, 0.0004)]
        self.holes = Stamp(
            "column hole", lathe_mesh("column hole", hole, None, 12), self.mats["ink"]
        )
        head = [(0.0044, 0.0), (0.0044, 0.0014), (0.0034, 0.0024), (0.0012, 0.0024), (0.0010, 0.0012), (0, 0.0012)]  # fmt: skip
        self.screws = Stamp("tape screw", lathe_mesh("tape screw", head, None, 14), self.mats["steel"])  # fmt: skip
        mark = _mesh("tape mark", [(-0.007, 0, -0.0006), (0.007, 0, -0.0006), (0.007, 0, 0.0006), (-0.007, 0, 0.0006)], [(0, 1, 2, 3)])  # fmt: skip
        self.marks = Stamp("tape mark", mark, self.mats["chalk"])
        self._shapes()
        for n in range(COUNT):
            self.cabinet(n)
        for stamp in (self.holes, self.screws, self.marks):
            stamp.done()

    def here(self, n, x, y, z):
        return self.at + Vector(((n - (COUNT - 1) / 2) * WIDE + x, FRONT + y, z))

    def _shapes(self):
        """What all of them have, once: a front with its hole, a flange."""
        mats = self.mats
        hole = rounded(0.806, 1.330, 0.030, 5)
        front = outline_plate("tape front", rounded(0.940, 1.460, 0.030, 5), [hole], 0.030, mats["cream"], (0, 0, -9),
                              UPRIGHT, 0.007)  # fmt: skip
        rim = outline_plate("tape rim", [(a * 1.018, b * 1.011) for a, b in hole], [hole], 0.012, mats["edge"], (0, 0, -9),
                            UPRIGHT, 0.003)  # fmt: skip
        self.front, self.rim = front.data, rim.data
        r, holes = REEL, [(0, 0, 0.012)]
        for k in range(3):
            a, points = 2 * math.pi * k / 3, []
            for s in np.linspace(-0.74, 0.74, 12):
                points.append((r * 0.88 * math.cos(a + s), r * 0.88 * math.sin(a + s)))
            for s in np.linspace(0.46, -0.46, 8):
                points.append((r * 0.40 * math.cos(a + s), r * 0.40 * math.sin(a + s)))
            holes.append(points)
        circle = [
            (r * math.cos(2 * math.pi * k / 64), r * math.sin(2 * math.pi * k / 64))
            for k in range(64)
        ]
        flange = outline_plate(
            "tape reel", circle, holes, 0.0024, mats["flange"], (0, 0, -9), UPRIGHT, 0.0006
        )
        back = outline_plate(
            "tape reel", circle, [], 0.0020, mats["flange"], (0, 0, -9), UPRIGHT, 0.0006
        )
        self.flange, self.back = flange.data, back.data
        import bpy

        for obj in (front, rim, flange, back):
            bpy.data.objects.remove(obj)

    def reel(self, n, side, full):
        """One of them, `full` from nothing to one: its parts turn together."""
        mats, where = self.mats, self.here(n, side * ASIDE, 0.016, UP)
        r, made = REEL, []
        wound = r * (0.42 + 0.50 * full)
        pack = [(r * 0.30, 0.0024), (wound, 0.0024), (wound, 0.0150), (r * 0.30, 0.0150)]
        made.append(add("tape pack", lathe_mesh("tape pack", pack, None, 56), mats["tape"], where, UPRIGHT))  # fmt: skip
        made.append(add("tape reel", self.back, None, where, UPRIGHT))
        made.append(add("tape reel", self.flange, None, where + Vector((0, -0.0152, 0)), UPRIGHT))
        hub = [(r * 0.33, 0.0150), (r * 0.33, 0.0205), (r * 0.25, 0.0245), (r * 0.11, 0.0250), (r * 0.11, 0.0330), (0, 0.0345)]  # fmt: skip
        made.append(add("reel hub", lathe_mesh("reel hub", hub, None, 32), mats["dark"], where, UPRIGHT))  # fmt: skip
        # One red dot, for one to see it turn.
        dot = add("reel dot", lathe_mesh("reel dot", [(0.0085, 0.0), (0.0085, 0.0012), (0, 0.0012)], None, 14), mats["red"], where, UPRIGHT)  # fmt: skip
        dot.data.transform(Matrix.Translation((r * 0.19, 0.0, 0.0240)))
        made.append(dot)
        self.reels.append((made, n, side))

    def trim(self, n, here, door, way, face):
        """What says somebody made it and somebody looks after it: its hinges, its lock, the
        screws of its panel, the card with what is on its tape, and its number."""
        mats, out = self.mats, Matrix.Rotation(math.pi / 2, 3, "X")
        for x in (-0.386, 0.386):
            for z in (0.492, 0.905, 1.700):
                self.screws.put(here(x, 0.0420, z), out)
        # Beside each column, a mark where each of its holes is, for a tape to be judged by.
        for side in (-1, 1):
            for k in range(8):
                x = side * (COLUMN - SLOT / 2 - 0.022)
                self.marks.put(here(x, 0.0412, LOW + 0.09 + k * 0.092), None, 1.5 if k % 4 == 3 else 1.0)  # fmt: skip
        swung = way.to_matrix()
        for z in (0.560, 1.140, 1.720):
            pin = rod("tape hinge", 0.0085, 0.090, door(-0.468, 0.012, z), mats["edge"], "Z", 0.002, 18)  # fmt: skip
            pin.rotation_euler = face
            for up in (-0.022, 0.022):
                box("tape hinge gap", (0.0180, 0.0180, 0.0012), door(-0.468, 0.012, z + up), mats["ink"], 0.0, face)  # fmt: skip
        lock = [(0.0130, 0.0), (0.0130, 0.0030), (0.0112, 0.0048), (0.0080, 0.0050), (0.0076, 0.0038), (0, 0.0038)]  # fmt: skip
        add("tape lock", lathe_mesh("tape lock", lock, mats["edge"], 28), None, door(0.436, 0.0038, 1.010), way)  # fmt: skip
        outline_plate("tape keyhole", rounded(0.0018, 0.0090, 0.0007), [], 0.0003, mats["ink"], door(0.436, -0.0001, 1.010), way, 0.00005)  # fmt: skip
        for x in (-0.452, 0.452):
            for z in (0.428, 1.852):
                self.screws.put(door(x, 0.0040, z), swung)
        # On the rail of its door, the card with what there is in it.
        spot = door(-0.300, 0.0038, 0.442)
        outer, inner = rounded(0.150, 0.034, 0.004), rounded(0.140, 0.024, 0.002)
        outline_plate("tape card frame", outer, [inner], 0.0024, mats["edge"], spot, way, 0.0006)
        outline_plate("tape card", inner, [], 0.0006, mats["card"], spot, way, 0.0001)
        words = f"{700 + 7 * n:04d} · {HOLDS[n]}"
        text("tape card ink", words, 0.0100, mats["ink"], door(-0.300, 0.0031, 0.442), way, 0.0001)  # fmt: skip
        # Under the louvres, what it is called, and a strip its foot goes behind.
        plate = here(0.330, 0.0448, 0.118)
        outline_plate("tape plate", rounded(0.180, 0.026, 0.003), [], 0.0012, mats["dark"], plate, UPRIGHT, 0.0003)  # fmt: skip
        text("tape words", f"{MAKER} 729 · N.º {2417 + 13 * n}", 0.0098, mats["chalk"], here(0.330, 0.0434, 0.118), UPRIGHT)  # fmt: skip
        box("tape kick", (WIDE - 0.05, 0.004, 0.014), here(0, 0.058, 0.074), mats["edge"], 0.001)
        if n == 0:
            self.out_of_order(door, way)

    def out_of_order(self, door, way):
        """The first one hasn't worked for years. It says so, on a card stuck to its glass."""
        turn = way.to_matrix() @ Matrix.Rotation(0.05, 3, "Z")
        rot, spot = turn.to_euler(), door(0.0, -0.0044, 1.085)
        outline_plate("tape notice", rounded(0.250, 0.150, 0.003), [], 0.0008, self.mats["card"], spot, rot, 0.0001)  # fmt: skip
        for k, (words, size, up, mat) in enumerate(NOTICE):
            made = text("tape card ink", words, size, self.mats[mat], spot + turn @ Vector((0, up, 0.0009)), rot, size * 0.02)  # fmt: skip
            made.data.resolution_u = 4 if k < 2 else 3
        for side in (-1, 1):
            # Two bits of tape, that have gone yellow.
            stuck = turn @ Matrix.Rotation(side * -0.7, 3, "Z")
            outline_plate("tape stuck", rounded(0.060, 0.018, 0.001), [], 0.0003, self.mats["gum"], spot + turn @ Vector((side * 0.122, 0.072, 0.0009)), stuck.to_euler(), 0.00005)  # fmt: skip

    def cabinet(self, n):
        mats, awake = self.mats, n not in ASLEEP
        turned_out = Matrix.Rotation(math.pi / 2, 3, "X")
        here = lambda x, y, z: self.here(n, x, y, z)  # noqa: E731
        box("tape foot", (WIDE - 0.05, 0.56, 0.09), here(0, 0.34, 0), mats["rubber"], 0.0)
        box("tape cabinet", (WIDE - 0.006, 0.61, 1.79), here(0, 0.350, 0.09), mats["cream"], 0.010)
        hinge, turn = here(-0.465, 0.030, 0), Matrix.Rotation(math.radians(OPEN.get(n, 0)), 3, "Z")  # fmt: skip

        def door(x, y, z):
            """What goes with the door, open or shut."""
            return hinge + turn @ Vector((x + 0.465, y - 0.030, z))

        way = (turn @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
        face = turn.to_euler()
        add("tape front", self.front, None, door(0, 0.034, 1.140), way)
        add("tape rim", self.rim, None, door(0, 0.006, 1.140), way)
        box("tape glass", (0.806, 0.004, 1.33), door(0, -0.002, 0.475), mats["pane"], 0.0, face)
        rod("door handle", 0.0080, 0.200, door(0.434, -0.030, 1.150), mats["edge"], "Z", 0.002, 16)
        for z in (1.06, 1.24):
            rod("door handle", 0.0055, 0.030, door(0.434, -0.014, z), mats["edge"], "Y", 0.001, 10).rotation_euler = way  # fmt: skip
        # Behind it, sunk: its floor, its walls and its back.
        box("tape panel", (0.80, 0.008, 1.33), here(0, 0.046, 0.475), mats["green"], 0.0)
        full = float(self.rng.uniform(0.25, 0.95))
        for side, wound in ((-1, full), (1, 1.12 - full)):
            self.reel(n, side, min(max(wound, 0.05), 0.95))
            self.column(n, side, awake)
        # Where it is read, between both: the head under its cover, the three gaps in it, and on
        # each side what pulls the tape and the rubber that holds it there.
        box("tape head", (0.150, 0.038, 0.120), here(0, 0.024, 1.235), mats["steel"], 0.006)
        box("tape cover", (0.092, 0.038, 0.060), here(0, 0.022, 1.300), mats["edge"], 0.009)
        for k in range(3):
            box("tape gap", (0.0022, 0.0010, 0.030), here(-0.018 + k * 0.018, 0.0046, 1.246), mats["ink"], 0.0)  # fmt: skip
        for x in (-0.062, 0.062):
            self.screws.put(here(x, 0.0050, 1.340), turned_out)
        for side in (-1, 1):
            rod("tape capstan", 0.0062, 0.030, here(side * 0.094, 0.024, 1.262), mats["edge"], "Y", 0.001, 18)  # fmt: skip
            rod("tape rubber", 0.0135, 0.022, here(side * 0.094, 0.026, 1.240), mats["rubber"], "Y", 0.002, 24)  # fmt: skip
            rod("tape axle", 0.0040, 0.028, here(side * 0.094, 0.023, 1.240), mats["edge"], "Y", 0.001, 12)  # fmt: skip
            for up, r in ((1.372, 0.017), (1.288, 0.012)):
                rod("tape roller", r, 0.034, here(side * 0.118, 0.022, up), mats["steel"], "Y", 0.002, 28)  # fmt: skip
                # Each with its rims and the screw it turns on.
                for y in (0.0385, 0.0060):
                    rod("tape rim", r + 0.0030, 0.0020, here(side * 0.118, y, up), mats["edge"], "Y", 0.0005, 28)  # fmt: skip
                self.screws.put(here(side * 0.118, 0.0050, up), turned_out)
            path = [here(side * dx, 0.022, dz) for dx, dz in ((0.218, 1.345), (0.134, 1.390), (0.100, 1.340), (0.074, 1.286), (0.0, 1.283))]  # fmt: skip
            strip(path, 0.0125, mats["tape"])
        words = f"{MAKER} · UNIDAD DE CINTA · TAPE UNIT"
        text("tape words", words, 0.0180, mats["chalk"], here(0, 0.0410, 0.940), UPRIGHT, 0.0002)
        for k in range(3):
            text("tape words", ("ESCRIBIR  WRITE", "LEER  READ", "REBOBINAR  REWIND")[k], 0.0115, mats["chalk"],
                 here(0, 0.0410, 0.900 - k * 0.024), UPRIGHT)  # fmt: skip
        # Over it, its number and its keys, that say what it is at.
        box("key strip", (0.798, 0.010, 0.060), here(0, 0.034, 1.742), mats["dark"], 0.002)
        keys = ("amber", "chalk", "lit green", "chalk", "chalk") if awake else ("chalk",) * 5
        for k, tone in enumerate(keys):
            if awake and k == 4 and n % 4 == 2:
                tone = "lit red"
            box("tape key", (0.074, 0.012, 0.028), here(-0.130 + k * 0.088, 0.025, 1.758), mats[tone], 0.003)  # fmt: skip
            text("tape words", KEYS[k], 0.0060, mats["chalk"], here(-0.130 + k * 0.088, 0.0286, 1.7495), UPRIGHT)  # fmt: skip
        self.trim(n, here, door, way, face)
        text("tape number", f"{n + 1:02d}", 0.050, mats["chalk"], here(-0.320, 0.0286, 1.773), UPRIGHT, 0.0006)  # fmt: skip
        for k in range(10):
            box("tape louvre", (0.70, 0.016, 0.0095), here(0, 0.040, 0.150 + k * 0.026), mats["cream"], 0.0,
                (0.62, 0, 0))  # fmt: skip
        if awake:
            box("tape strip", (0.62, 0.010, 0.010), here(0, 0.034, 1.728), mats["strip"], 0.002)
            light = lamp("AREA", "tape light", 1.7, (1.0, 0.84, 0.62), here(0, 0.020, 1.724), size=0.62, size_y=0.02,
                         shape="RECTANGLE")  # fmt: skip
            light.rotation_euler = (0.10, 0, 0)

    def column(self, n, side, awake):
        """A slot, pale for the tape to be seen in it, its two edges, its little
        holes, and the loop: it goes on behind the reel, for there to be tape
        when it comes down."""
        mats, x = self.mats, side * COLUMN
        here = lambda dx, y, z: self.here(n, x + dx, y, z)  # noqa: E731
        box("tape slot", (SLOT, 0.004, HIGH - LOW), here(0, 0.0390, LOW), mats["slot"], 0.0)
        for edge in (-1, 1):
            box("column edge", (0.009, 0.026, HIGH - LOW + 0.02), here(edge * (SLOT / 2 + 0.003), 0.026, LOW - 0.01), mats["edge"], 0.002)  # fmt: skip
        box(
            "column edge",
            (SLOT + 0.015, 0.026, 0.009),
            here(0, 0.026, LOW - 0.012),
            mats["edge"],
            0.002,
        )
        turn = Matrix.Rotation(math.pi / 2, 3, "X")
        for k in range(8):
            self.holes.put(here(0, 0.0360, LOW + 0.09 + k * 0.092), turn)
        half, low = SLOT / 2 - 0.0080, LOW + float(self.rng.uniform(0.20, 0.34))
        top = UP + 0.02
        path = [here(-half, 0.0270, top), here(-half, 0.0270, low + half)]
        path += [
            here(-half * math.cos(a), 0.0270, low + half - half * math.sin(a))
            for a in np.linspace(0, math.pi, 15)[1:]
        ]
        path.append(here(half, 0.0270, top))
        # Thicker than tape is: a line of it, from across the room, comes and goes.
        self.loops.append((strip(path, 0.0125, mats["tape"], 0.0034), n, side))


def strip(path, wide, mat, thick=0.0012):
    """Tape seen from its edge: a ribbon along a path, `wide` from front to back."""
    verts, faces = [], []
    points = [np.array(p) for p in path]
    for k, spot in enumerate(points):
        ahead = points[min(k + 1, len(points) - 1)] - points[max(k - 1, 0)]
        side = np.array([ahead[2], 0.0, -ahead[0]])
        side = side / max(np.linalg.norm(side), 1e-9) * thick / 2
        for y, s in ((-1, -1), (-1, 1), (1, 1), (1, -1)):
            verts.append(tuple(spot + np.array([0, y * wide / 2, 0]) + s * side))
    for k in range(len(points) - 1):
        a, b = 4 * k, 4 * k + 4
        faces += [(a + i, a + (i + 1) % 4, b + (i + 1) % 4, b + i) for i in range(4)]
    return add("tape", smooth(_mesh("tape", verts, faces), 60), mat)


def build(at):
    return Tapes(at)
