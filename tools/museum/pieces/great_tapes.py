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
# Which are off, and the one somebody left open.
ASLEEP, OPEN = (0, 3, 9, 12, 14), 5
# Where the front is, from the middle of the row.
FRONT = -0.33
REEL, UP, ASIDE = 0.168, 1.545, 0.200
# The columns: where, how wide, from where to where, and how far their loop goes.
COLUMN, SLOT, LOW, HIGH = 0.268, 0.124, 0.515, 1.325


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
        self._shapes()
        for n in range(COUNT):
            self.cabinet(n)
        self.holes.done()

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

    def cabinet(self, n):
        mats, awake = self.mats, n not in ASLEEP
        here = lambda x, y, z: self.here(n, x, y, z)  # noqa: E731
        box("tape foot", (WIDE - 0.05, 0.56, 0.09), here(0, 0.34, 0), mats["rubber"], 0.0)
        box("tape cabinet", (WIDE - 0.006, 0.61, 1.79), here(0, 0.350, 0.09), mats["cream"], 0.010)
        swung = n == OPEN
        hinge, turn = here(-0.465, 0.030, 0), Matrix.Rotation(math.radians(-104 if swung else 0), 3, "Z")  # fmt: skip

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
        # Where it is read, between both.
        box("tape head", (0.150, 0.052, 0.120), here(0, 0.018, 1.235), mats["steel"], 0.008)
        box("tape cover", (0.092, 0.060, 0.060), here(0, 0.010, 1.300), mats["edge"], 0.010)
        for side in (-1, 1):
            for up, r in ((1.372, 0.017), (1.288, 0.012)):
                rod("tape roller", r, 0.034, here(side * 0.118, 0.022, up), mats["steel"], "Y", 0.002, 20)  # fmt: skip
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
