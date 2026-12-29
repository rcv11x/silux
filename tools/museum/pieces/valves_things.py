"""What else there is among the valves: the oscilloscope with a game on it, a plane
of core memory, sewn by hand, and the telephone on the wall, off its hook.

Made as in `tapes_things.py`: square on, facing -Y.
"""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, emission, lathe, lathe_mesh, material, rod, smooth, tube

from pieces import phones
from pieces.great_machine import Stamp, enamel
from pieces.great_sketches import shot
from pieces.parts import MAKER, name_plate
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
        self._scope_face(out)
        self._scope_case(out)
        # What it was played with: a box with a wheel and a button, on its flex.
        self.put("control", (0.120, 0.080, 0.045), 0.05, -0.08, 0.557, "scope", 0.006, (0, 0, 0.3))
        self.turned("control", [(0.022, 0), (0.022, 0.012), (0.016, 0.016), (0, 0.016)], 0.040, -0.082, 0.602, "key", steps=24)  # fmt: skip
        self.turned("control", [(0.008, 0), (0.0075, 0.008), (0, 0.009)], 0.082, -0.068, 0.602, "red", steps=16)  # fmt: skip
        tube("control flex", [self.on(0.09, -0.05, 0.575), self.on(0.17, -0.12, 0.565), self.on(0.215, -0.235, 0.60), self.on(0.19, -0.262, 0.80), self.on(0.140, -0.246, 0.962)],
             0.0036, self.mats["rubber"], 8)  # fmt: skip

    def _scope_face(self, out):
        """What is printed and screwed on its front: what each knob does, with how far it
        goes, the sockets, its light and the switch."""
        front = -0.2424
        named = (
            (("BRILLO", "INTENSITY"), ("FOCO", "FOCUS"), ("ALTURA", "Y SHIFT"), ("LADO", "X SHIFT")),
            (("VOLTIOS/DIV", "VOLTS/DIV"), ("GANANCIA", "GAIN"), ("TIEMPO/DIV", "TIME/DIV"), ("NIVEL", "LEVEL")),
            (("ENTRADA Y", "Y INPUT"), ("ENTRADA X", "X INPUT"), ("DISPARO", "TRIGGER"), ("CALIBRAR", "CAL")),
        )  # fmt: skip
        ticks = self.stamp("dial tick", [(0.0004, 0.0), (0.0004, 0.0003), (0, 0.0003)], "ink", 6)
        for row, z in enumerate((1.070, 1.010, 0.962)):
            size, r = (1.0, 0.0200) if row < 2 else (0.7, 0.0145)
            for k, (name, other) in enumerate(named[row]):
                x = -0.120 + k * 0.080
                self.words(name, 0.0058, x, front, z + r + 0.0095, "ink", bold=0.00008)
                self.words(other, 0.0046, x, front, z + r + 0.0040, "ink", bold=0.0)
                for n in range(11):
                    a = math.radians(-140 + 28 * n)
                    spot = self.on(x + r * math.sin(a), front, z + r * math.cos(a))
                    ticks.put(spot, out, 1.6 if n % 5 == 0 else 1.0)
                # Ribs round it, for the fingers.
                for n in range(18):
                    a = 2 * math.pi * n / 18
                    self.put("knob rib", (0.0010 * size, 0.0110, 0.0012 * size), x + 0.0120 * size * math.cos(a), -0.242 - 0.0128 * size, z + 0.0120 * size * math.sin(a), "key", 0.0, (0, -a, 0))  # fmt: skip
        ticks.done()
        # Its light, the switch, and the maker's plate.
        self.turned("pilot ring", [(0.0062, 0.0), (0.0078, 0.0004), (0.0074, 0.0030), (0.0060, 0.0032)], 0.140, front, 1.290, "chrome", UPRIGHT, 28)  # fmt: skip
        self.turned("pilot", [(0.0060, 0.0), (0.0052, 0.0044), (0.0028, 0.0062), (0, 0.0066)], 0.140, front, 1.290, "neon", UPRIGHT, 24)  # fmt: skip
        nut = [(0.0085, 0.0), (0.0085, 0.0022), (0.0060, 0.0030), (0.0050, 0.0060), (0, 0.0060)]
        self.turned("switch nut", nut, 0.140, front, 1.240, "chrome", UPRIGHT, 6)
        bat = [(0.0, 0.0), (0.0018, 0.0), (0.0032, 0.0150), (0.0026, 0.0178), (0, 0.0184)]
        self.turned("switch bat", bat, 0.140, front - 0.004, 1.240, "chrome", (math.radians(62), 0, 0), 16)  # fmt: skip
        self.words("SÍ · ON", 0.0052, 0.140, front, 1.2575, "ink", bold=0.0)
        self.words("NO · OFF", 0.0052, 0.140, front, 1.2240, "ink", bold=0.0)
        screw = self.stamp("screw", [(0.0046, 0.0), (0.0044, 0.0012), (0.0030, 0.0019), (0, 0.0021)], "chrome", 18)  # fmt: skip
        for x in (-0.160, 0.160):
            for z in (0.952, 1.308):
                screw.put(self.on(x, front, z), out)
                self.put("screw slot", (0.0074, 0.0004, 0.0010), x, front - 0.0021, z - 0.0005, "ink", 0.0, (0, x * z * 9, 0))  # fmt: skip
        # Four of them hold what goes round the screen.
        for k in range(4):
            a = math.pi / 4 + math.pi / 2 * k
            spot = self.on(0.1005 * math.cos(a), front, 1.205 + 0.1005 * math.sin(a))
            screw.put(spot, out, 0.8)
        screw.done()

    def _scope_case(self, _out):
        """The rest of its case: where it breathes, its strap, its feet and its cable."""
        for side in (-1, 1):
            for column in range(2):
                for k in range(11):
                    y, z = -0.070 + column * 0.170, 1.030 + k * 0.0210
                    # A slat pressed out of the plate, open under it.
                    self.put("scope louvre", (0.0075, 0.130, 0.0100), side * 0.1812, y, z, "scope", 0.0032, (0, side * 0.42, 0))  # fmt: skip
                    self.put("scope slot", (0.0008, 0.124, 0.0040), side * 0.1804, y, z - 0.0032, "ink", 0.0)  # fmt: skip
        # Its strap, of leather that has taken the shape of a hand.
        path = [(-0.115, 1.3335), (-0.095, 1.3400), (-0.050, 1.3560), (0.0, 1.3600), (0.050, 1.3560), (0.095, 1.3400), (0.115, 1.3335)]  # fmt: skip
        verts = [self.on(0.013 * s, y, z) for y, z in path for s in (-1, 1)]
        faces = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(path) - 1)]
        made = add("scope strap", smooth(_mesh("scope strap", verts, faces), 80), self.mats["bakelite"])  # fmt: skip
        solid = made.modifiers.new("Solidify", "SOLIDIFY")
        solid.thickness, solid.offset = 0.0036, 0.0
        for side in (-1, 1):
            self.put("strap plate", (0.034, 0.026, 0.0050), 0, side * 0.112 + 0.0, 1.3320, "chrome", 0.0015)  # fmt: skip
            self.turned("strap stud", [(0.0050, 0.0), (0.0046, 0.0016), (0, 0.0026)], 0, side * 0.112, 1.3370, "chrome", steps=18)  # fmt: skip
        for x in (-0.150, 0.150):
            for y in (-0.190, 0.230):
                self.turned("scope foot", [(0.0, 0.0), (0.0130, 0.0), (0.0145, 0.0140), (0, 0.0140)], x, y, 0.9160, "rubber", steps=24)  # fmt: skip
        line = [(0.10, 0.268, 1.00), (0.11, 0.300, 0.96), (0.13, 0.315, 0.70), (0.12, 0.290, 0.30), (0.16, 0.300, 0.012), (0.30, 0.330, 0.0055), (0.52, 0.300, 0.0055)]  # fmt: skip
        tube("scope cable", [self.on(*p) for p in line], 0.0046, self.mats["rubber"], 10)

    def memory(self, at):
        """A plane of 64 by 64 rings the size of a grain of rice, each with its
        wires through it, leaning on a lectern under a sheet of glass."""
        self.at = Vector(at)
        self.put("lectern", (0.62, 0.46, 0.040), 0, 0, 0, "wood", 0.006)
        self.put("lectern", (0.54, 0.35, 0.022), 0, 0.03, 0.040, "wood", 0.007)
        lean = math.radians(28)
        tilt = Matrix.Rotation(lean, 3, "X")
        top = Vector((0, 0.0, 0.905))
        # Its box goes up to the board that leans on it, and is cut aslant as that is.
        (near, far), half = (-0.110, 0.190), 0.250
        under = lambda y: top.z - 0.0330 / math.cos(lean) + y * math.tan(lean)  # noqa: E731
        sides = [(-half, near), (half, near), (half, far), (-half, far)]
        verts = [(x, y, z) for z in (0.060, None) for x, y in sides for z in ((under(y) if z is None else z),)]  # fmt: skip
        faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        add("lectern", _mesh("lectern", verts, faces), self.mats["wood"], self.at, bevel=0.004)
        # Two panels let into its front and a strip of brass between it and the foot.
        for x in (-0.120, 0.120):
            self.put("lectern", (0.200, 0.008, 0.560), x, near - 0.003, 0.140, "wood", 0.004)
        self.put("lectern strip", (0.506, 0.306, 0.006), 0, 0.04, 0.064, "brass", 0.001)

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
        self._five_times(there, tilt)
        box("memory glass", (0.540, 0.440, 0.004), there(0, 0, 0.034), self.mats["glass"], 0.0, rot)
        for x in (-0.255, 0.255):
            for y in (-0.205, 0.205):
                lathe("memory post", [(0.009, 0.0), (0.009, 0.040), (0.007, 0.044), (0, 0.044)], self.mats["brass"], there(x, y, 0.0), rot, 20)  # fmt: skip
        name_plate((0.150, 0.026), "4096 BITS · 4096 ANILLOS", 0.0090, there(0, -0.236, 0.0), rot, self.mats["brass"])  # fmt: skip

    def _five_times(self, there, tilt):
        """Beside it, four of its rings five times as big, with the three wires that go through
        each: the two that choose it, and the one that asks it what it holds."""
        x, up, apart = 0.2435, 0.0165, 0.0560
        box("memory card", (0.0520, 0.2560, 0.0016), there(x, 0, 0.0006), self.mats["pale"], 0.0004, tilt.to_euler())  # fmt: skip
        ring = [(0.0090 + 0.0035 * (0.5 - 0.5 * math.cos(a)), 0.0035 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 17)]  # fmt: skip
        self.words("× 5", 0.0080, *(there(x - 0.0150, -0.1170, 0.0024) - self.at), "ink", tilt.to_euler())  # fmt: skip
        places = [(k - 1.5) * apart for k in range(4)]
        for k, y in enumerate(places):
            turn = tilt @ Matrix.Rotation(math.pi / 4 * (-1) ** k, 3, "Z") @ Matrix.Rotation(math.pi / 2, 3, "X")  # fmt: skip
            lathe("big core", ring[::-1], self.mats["ferrite"], there(x, y, up), turn.to_euler(), 48)
            wire = tube("memory wire", [there(x - 0.0235, y, up + 0.0012), there(x + 0.0235, y, up + 0.0012)], 0.0011, self.mats["copper"], 1)  # fmt: skip
            wire.data.use_fill_caps = True
            for end in (-1, 1):
                rod("memory pin", 0.0016, up + 0.0030, there(x + end * 0.0225, y, up / 2 + 0.0010), self.mats["brass"], "Z", 0.0004, 16).rotation_euler = tilt.to_euler()  # fmt: skip
        tube("memory wire", [there(x, -0.1220, up - 0.0012), there(x, 0.1220, up - 0.0012)], 0.0011, self.mats["enamelled"], 1)  # fmt: skip
        for end in (-1, 1):
            rod("memory pin", 0.0016, up + 0.0030, there(x, end * 0.1215, up / 2 + 0.0010), self.mats["brass"], "Z", 0.0004, 16).rotation_euler = tilt.to_euler()  # fmt: skip
        # The third goes in and out of them, aslant.
        asks = [there(x + 0.0190, -0.1160, 0.0040)]
        for k, y in enumerate(places):
            side = 1 if k % 2 else -1
            asks += [there(x - side * 0.0075, y - 0.0095, up + 0.0004), there(x, y, up + 0.0030), there(x + side * 0.0075, y + 0.0095, up + 0.0004)]  # fmt: skip
        tube("memory wire", [*asks, there(x + 0.0190, 0.1160, 0.0040)], 0.0008, self.mats["scope"], 6)

    def telephone(self, at, hang):
        """Of bakelite, on the wall behind it, with its dial; what one speaks into
        hangs from its cord. `hang` gives the way it swings; `at`, the middle of
        its back."""
        phones.on_the_wall(self, at, hang)


def around():
    from pieces.great_sketches import around as room

    room()


def build(at):
    x, y, z = at
    things = Things()
    things.scope((x - 0.8, y, z))
    things.memory((x, y, z))
    things.telephone((x + 0.8, y, z + 1.45), lambda _nail, _long: 0)
