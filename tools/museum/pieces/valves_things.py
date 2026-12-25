"""What else there is among the valves: the oscilloscope with a game on it, a plane
of core memory, sewn by hand, and the telephone on the wall, off its hook.

Made as in `tapes_things.py`: square on, facing -Y.
"""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import box, emission, lathe, lathe_mesh, material, rod, tube

from pieces.great_machine import Stamp, enamel
from pieces.great_sketches import shot
from pieces.parts import MAKER, coiled, name_plate, outline_plate, rounded
from pieces.tapes_things import UPRIGHT, Room

SHOT = shot((0.0, -1.9, 1.55), (0.0, 0.0, 1.05), 32)


def more_materials():
    return {
        "scope": enamel("office scope", (0.075, 0.088, 0.086), 0.40, 0.20),
        "trace": emission("office trace", (0.16, 1.0, 0.42), 7.0),
        "phosphor": emission("office phosphor", (0.05, 0.42, 0.16), 0.16),
        "copper": surfaces.valve_metal("office copper", (0.78, 0.36, 0.18), 1.0, 0.30),
        "enamelled": material("office enamelled", (0.300, 0.050, 0.020), 0.25),
        "ferrite": material("office ferrite", (0.030, 0.026, 0.026), 0.35, 0.2),
        "bakelite": material("office bakelite", (0.020, 0.0105, 0.0070), 0.20),
        "brass": surfaces.brass("office brass", 0.12),
    }


class Things(Room):
    def __init__(self):
        super().__init__()
        self.mats |= more_materials()

    def scope(self, at):
        """On its trolley. On the screen, a court seen from one side, a net and a
        ball half way: it is what its card tells."""
        self.at = Vector(at)
        out = Matrix.Rotation(math.pi / 2, 3, "X")
        for x in (-0.20, 0.20):
            for y in (-0.20, 0.20):
                rod("trolley", 0.0110, 0.86, self.on(x, y, 0.500), self.mats["chrome"], "Z", 0.002, 14)  # fmt: skip
                rod("castor", 0.032, 0.020, self.on(x, y, 0.032), self.mats["rubber"], "X", 0.004, 20)  # fmt: skip
        for z in (0.140, 0.540, 0.900):
            self.put("trolley", (0.44, 0.44, 0.016), 0, 0, z, "scope", 0.004)
        self.put("scope", (0.36, 0.50, 0.400), 0, 0.02, 0.930, "scope", 0.014)
        self.put("scope face", (0.340, 0.012, 0.380), 0, -0.236, 0.940, "grey", 0.004)
        for side in (-1, 1):
            rod("scope handle", 0.0075, 0.16, self.on(side * 0.150, -0.272, 1.130), self.mats["chrome"], "Z", 0.002, 14)  # fmt: skip
        cz, r = 1.205, 0.082
        rim = [(r, 0.0), (r * 1.14, 0.003), (r * 1.16, 0.022), (r * 1.02, 0.030), (r * 0.98, 0.010)]
        lathe("scope rim", rim, self.mats["key"], self.on(0, -0.242, cz), UPRIGHT, 56)
        lathe("scope screen", [(r, 0.008), (r * 0.7, 0.012), (0, 0.014)], self.mats["phosphor"], self.on(0, -0.242, cz), UPRIGHT, 48)  # fmt: skip
        y = -0.2580
        for k in range(-3, 4):
            wide = 2 * math.sqrt(max(r * r - (k * 0.022) ** 2, 0)) * 0.94
            self.put("graticule", (wide, 0.0004, 0.0007), 0, y + 0.0004, cz + k * 0.022, "ink", 0.0)
            self.put("graticule", (0.0007, 0.0004, wide), k * 0.022, y + 0.0004, cz - wide / 2, "ink", 0.0)  # fmt: skip
        tube("trace", [self.on(-0.066, y, cz - 0.034), self.on(0.066, y, cz - 0.034)], 0.0011, self.mats["trace"], 1)  # fmt: skip
        tube("trace", [self.on(0, y, cz - 0.034), self.on(0, y, cz - 0.016)], 0.0011, self.mats["trace"], 1)  # fmt: skip
        arc = [self.on(-0.050 + 0.082 * s, y, cz - 0.030 + 0.150 * s * (1 - s) * 1.5) for s in np.linspace(0, 0.72, 13)]  # fmt: skip
        # Its tail is a row of dots, and the ball is the last one.
        dots = Stamp("trace", lathe_mesh("dot", [(0.0011, -0.0004), (0.0011, 0.0004), (0, 0.0005)], None, 8), self.mats["trace"])  # fmt: skip
        for k, spot in enumerate(arc):
            dots.put(spot, out, 0.45 + 0.5 * k / 12 if k < 12 else 2.4)
        dots.done()
        knob = [(0.0165, 0.0), (0.0165, 0.004), (0.0125, 0.007), (0.0115, 0.019), (0, 0.020)]
        knobs = self.stamp("knob", knob, "key", 20)
        for row, z in enumerate((1.070, 1.010, 0.962)):
            for k in range(4):
                x = -0.120 + k * 0.080
                knobs.put(self.on(x, -0.242, z), out, 1.0 if row < 2 else 0.7)
                a = self.rng.uniform(-2, 2)
                self.put("knob mark", (0.0016, 0.0008, 0.011), x, -0.2624 if row < 2 else -0.2565, z, "pale", 0.0, (0, a, 0))  # fmt: skip
        knobs.done()
        self.words(f"{MAKER} · 10 MHz", 0.013, -0.090, -0.2426, 1.300, "ink")
        # What it was played with: a box with a wheel and a button, on its flex.
        self.put("control", (0.120, 0.080, 0.045), 0.05, -0.08, 0.557, "scope", 0.006, (0, 0, 0.3))
        self.turned("control", [(0.022, 0), (0.022, 0.012), (0.016, 0.016), (0, 0.016)], 0.040, -0.082, 0.602, "key", steps=24)  # fmt: skip
        self.turned("control", [(0.008, 0), (0.0075, 0.008), (0, 0.009)], 0.082, -0.068, 0.602, "red", steps=16)  # fmt: skip
        tube("control flex", [self.on(0.09, -0.05, 0.575), self.on(0.17, -0.12, 0.565), self.on(0.215, -0.235, 0.60), self.on(0.19, -0.262, 0.80), self.on(0.140, -0.246, 0.962)],
             0.0036, self.mats["rubber"], 8)  # fmt: skip

    def memory(self, at):
        """A plane of 64 by 64 rings the size of a grain of rice, each with its
        wires through it, leaning on a lectern under a sheet of glass."""
        self.at = Vector(at)
        self.put("lectern", (0.62, 0.46, 0.040), 0, 0, 0, "wood", 0.006)
        self.put("lectern", (0.50, 0.30, 0.745), 0, 0.04, 0.040, "wood", 0.006)
        self.put("lectern", (0.46, 0.10, 0.900), 0, 0.12, 0.0, "wood", 0.0)
        lean = math.radians(28)
        tilt = Matrix.Rotation(lean, 3, "X")
        top = Vector((0, 0.0, 0.905))

        def there(x, y, z=0.0):
            return self.at + top + tilt @ Vector((x, y, z))

        rot = tilt.to_euler()
        box("lectern", (0.620, 0.520, 0.032), there(0, 0, -0.034), self.mats["wood"], 0.006, rot)
        box(
            "memory cloth", (0.560, 0.460, 0.003), there(0, 0, -0.002), self.mats["green"], 0.0, rot
        )
        # Its frame, with a row of tags on each side for the wires to be soldered.
        side, many = 0.360, 64
        for a in range(4):
            c, s = math.cos(a * math.pi / 2), math.sin(a * math.pi / 2)
            size = (side + 0.040, 0.026, 0.012) if a % 2 == 0 else (0.026, side + 0.040, 0.012)
            box("memory frame", size, there(-s * (side / 2 + 0.013), c * (side / 2 + 0.013), 0.001), self.mats["bakelite"], 0.002, rot)  # fmt: skip
        pitch = side / many
        ring = [(0.0018, -0.0007), (0.0025, -0.0007), (0.0025, 0.0007), (0.0018, 0.0007), (0.0018, -0.0007)]  # fmt: skip
        cores = Stamp("core", lathe_mesh("core", ring, None, 7), self.mats["ferrite"])
        turns = [tilt @ Matrix.Rotation(sign * math.pi / 4, 3, "Z") @ Matrix.Rotation(math.pi / 2, 3, "X") for sign in (-1, 1)]  # fmt: skip
        for i in range(many):
            for j in range(many):
                x, y = (i + 0.5) * pitch - side / 2, (j + 0.5) * pitch - side / 2
                cores.put(there(x, y, 0.010), turns[(i + j) % 2])
        cores.done()
        for i in range(many):
            x = (i + 0.5) * pitch - side / 2
            mat = "copper" if i % 2 else "enamelled"
            for a, b in ((there(x, -side / 2 - 0.012, 0.0105), there(x, side / 2 + 0.012, 0.0105)),
                         (there(-side / 2 - 0.012, x, 0.0095), there(side / 2 + 0.012, x, 0.0095))):  # fmt: skip
                tube("memory wire", [a, b], 0.00042, self.mats[mat], 1)
            for end in (-1, 1):
                box("memory tag", (0.0036, 0.010, 0.0012), there(x, end * (side / 2 + 0.017), 0.013), self.mats["brass"], 0.0, rot)  # fmt: skip
        # The one that goes through all of them, aslant.
        for k in range(-many + 6, many - 5, 3):
            a, b = max(0, k), min(many, many + k)
            p, q = (a * pitch - side / 2, (a - k) * pitch - side / 2), (b * pitch - side / 2, (b - k) * pitch - side / 2)  # fmt: skip
            tube("memory wire", [there(*p, 0.0110), there(*q, 0.0110)], 0.00036, self.mats["enamelled"], 1)  # fmt: skip
        box("memory glass", (0.540, 0.440, 0.004), there(0, 0, 0.034), self.mats["glass"], 0.0, rot)
        for x in (-0.255, 0.255):
            for y in (-0.205, 0.205):
                lathe("memory post", [(0.009, 0.0), (0.009, 0.040), (0.007, 0.044), (0, 0.044)], self.mats["brass"], there(x, y, 0.0), rot, 20)  # fmt: skip
        name_plate((0.150, 0.026), "4096 BITS · 4096 ANILLOS", 0.0090, there(0, -0.236, 0.0), rot, self.mats["brass"])  # fmt: skip

    def telephone(self, at, hang):
        """Of bakelite, on the wall behind it, with its dial; what one speaks into
        hangs from its cord. `hang` gives the way it swings; `at`, the middle of
        its back."""
        self.at = Vector(at)
        self.put("telephone back", (0.200, 0.020, 0.290), 0, -0.010, -0.145, "wood", 0.004)
        self.put("telephone", (0.165, 0.085, 0.235), 0, -0.060, -0.120, "bakelite", 0.022)
        self.put("telephone", (0.120, 0.050, 0.060), 0, -0.085, 0.080, "bakelite", 0.014)
        dial = [(0.044, 0.0), (0.046, 0.004), (0.042, 0.008), (0.018, 0.008), (0.017, 0.005), (0, 0.005)]  # fmt: skip
        lathe("telephone dial", dial, self.mats["steel"], self.on(0, -0.1020, -0.010), UPRIGHT, 44)
        lathe("telephone face", [(0.0165, 0.0056), (0, 0.0056)], self.mats["paper"], self.on(0, -0.1020, -0.010), UPRIGHT, 28)  # fmt: skip
        holes = self.stamp("dial hole", [(0.0062, 0.0004), (0, 0.0004)], "ink", 14)
        out = Matrix.Rotation(math.pi / 2, 3, "X")
        for k in range(10):
            a = math.radians(60 + k * 27)
            holes.put(self.on(0.031 * math.cos(a), -0.1100, -0.010 + 0.031 * math.sin(a)), out)
        holes.done()
        # The empty hook, up.
        for side in (-1, 1):
            tube("telephone hook", [self.on(0, -0.085, 0.140), self.on(side * 0.035, -0.105, 0.158), self.on(side * 0.052, -0.135, 0.156), self.on(side * 0.050, -0.142, 0.176)],
                 0.0042, self.mats["chrome"], 8)  # fmt: skip
        nail = self.on(-0.050, -0.080, -0.118)
        long = 0.62
        foot = nail + Vector((0, -0.010, -long))
        track = hang(nail, long + 0.10)
        parts = [coiled("telephone cord", [nail + Vector((0, 0.004, 0.012)), nail + Vector((0, -0.002, -0.05)), nail + Vector((0.004, -0.004, -0.30)), foot + Vector((0, -0.008, -0.022))],
                        0.0058, 0.0019, 0.0062, self.mats["rubber"])]  # fmt: skip
        grip = [foot + Vector((0.002 * math.sin(s * 3), -0.014 * math.sin(math.pi * s), -0.022 - 0.150 * s)) for s in np.linspace(0, 1, 9)]  # fmt: skip
        parts.append(tube("handset", grip, 0.0130, self.mats["bakelite"], 10))
        for up, way in ((-0.018, -1), (-0.178, 1)):
            cup = [(0.012, -0.012), (0.026, -0.004), (0.030, 0.008), (0.024, 0.020), (0, 0.021)]
            turn = (math.pi / 2 + way * -0.35, 0, 0)
            parts.append(lathe("handset", cup, self.mats["bakelite"], foot + Vector((0, -0.010, up)), turn, 28))  # fmt: skip
        for part in parts:
            part["track"] = track
        outline_plate("telephone card", rounded(0.070, 0.030, 0.003), [], 0.0010, self.mats["paper"], self.on(0, -0.1030, -0.085), UPRIGHT, 0.0002)  # fmt: skip
        self.words("GUARDIA · 11", 0.0085, 0, -0.1042, -0.080, "ink")
        self.words("NIGHT DESK · 11", 0.0070, 0, -0.1042, -0.092, "ink")


def around():
    from pieces.great_sketches import around as room

    room()


def build(at):
    x, y, z = at
    things = Things()
    things.scope((x - 0.8, y, z))
    things.memory((x, y, z))
    things.telephone((x + 0.8, y, z + 1.45), lambda _nail, _long: 0)
