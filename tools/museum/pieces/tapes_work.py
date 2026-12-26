"""What says that somebody works in the room of the tapes: the operator's table with the log
of the night, a trolley with the tapes that are still to go in, and two boxes that are open
on the floor. Few things, and each of them half used.

Made as in `tapes_things.py`: square on, facing -Y, with `at` the middle of the foot.
"""

import math

import numpy as np
from mathutils import Matrix, Vector
from shapes import box, emission, lathe, material, rod, tube

from pieces import hand
from pieces.parts import MAKER, Facing, outline_plate
from pieces.tapes_things import UPRIGHT, Room

# As the ones in the cabinets: ten inches and a half.
REEL, THICK = 0.1335, 0.0190
# The tapes of tonight, in the order they go in; the first ones have been in already.
TONIGHT = ("114", "087", "203", "031", "158", "090")
DONE = 4
# What the operator has written, with whose hand and with which pen.
MINE = hand.Hand(0.0042, 0.28, 0.98, shakes=0.022, climbs=0.01, pen=0.00036)
LOG = ("22:40 Cinta 114, a la 3.", "23:15 La 3 patina. Cambiada.", "00:05 Café.", "01:30 Tarjetas al suelo.",
       "01:55 Otra vez.", "02:50 Falta la 158.")  # fmt: skip
WARM = (1.0, 0.78, 0.50)


def more_materials():
    return {
        "tape": material("work tape", (0.052, 0.030, 0.019), 0.30),
        "flange": material("work flange", (0.52, 0.52, 0.50), 0.34),
        "clear": material("work ring", (0.330, 0.300, 0.230), 0.42),
        "china": material("work china", (0.55, 0.53, 0.47), 0.20),
        "coffee": material("work coffee", (0.012, 0.0055, 0.0025), 0.10),
        "stain": material("work stain ink", (0.330, 0.250, 0.150), 0.80),
        "pencil": material("work pencil", (0.480, 0.260, 0.030), 0.40),
        "shade": material("work shade", (0.018, 0.060, 0.040), 0.30),
        "inside": material("work shade inside", (0.62, 0.60, 0.54), 0.60),
        "bulb": emission("work bulb", WARM, 5.0),
        "stripe": material("work stripe ink", (0.300, 0.025, 0.018), 0.80),
    }


class Work(Room):
    def __init__(self):
        super().__init__()
        self.mats |= more_materials()

    def reel(self, spot, full, label=None, flat=False):
        """One of them, facing -Y and standing on its rim, or lying with its label up;
        `full`, how much tape there is on it, from nought to one."""
        spot, r = Vector(spot), REEL
        rot = (0, 0, 0) if flat else UPRIGHT
        turn = Matrix.Identity(3) if flat else Matrix.Rotation(math.pi / 2, 3, "X")

        def out(high):
            return spot + turn @ Vector((0, 0, high))

        holes = [(0, 0, 0.0185)]
        for k in range(3):
            a = 2 * math.pi * k / 3 + 0.4
            wide = [(r * 0.84 * math.cos(a + s), r * 0.84 * math.sin(a + s)) for s in np.linspace(-0.60, 0.60, 12)]  # fmt: skip
            near = [(r * 0.48 * math.cos(a + s), r * 0.48 * math.sin(a + s)) for s in np.linspace(0.42, -0.42, 8)]  # fmt: skip
            holes.append(wide + near)
        round_it = [
            (r * math.cos(b), r * math.sin(b)) for b in np.linspace(0, 2 * math.pi, 73)[:-1]
        ]
        # Its windows are in both: on the trolley it is seen from behind, too. And a pressed ring
        # near the rim, that keeps it stiff.
        for high, face in ((0.0, -0.0004), (THICK - 0.0016, 0.0016)):
            outline_plate("work reel", round_it, holes, 0.0016, self.mats["flange"], out(high), rot, 0.0004)  # fmt: skip
            ring = [(r * 0.930, face), (r * 0.930, face + 0.0004), (r * 0.955, face + 0.0004), (r * 0.955, face)]  # fmt: skip
            lathe("work reel", [(a, high + b) for a, b in ring], self.mats["flange"], spot, rot, 72)
        wound = r * (0.44 + 0.48 * full)
        pack = [(r * 0.40, 0.0020), (wound, 0.0020), (wound, THICK - 0.0022), (r * 0.40, THICK - 0.0022)]  # fmt: skip
        lathe("work pack", pack, self.mats["tape"], spot, rot, 72)
        hub = [(r * 0.40, 0.0020), (r * 0.40, THICK - 0.0030), (0.0185, THICK - 0.0030), (0.0185, 0.0020)]  # fmt: skip
        lathe("work hub", hub, self.mats["clear"], spot, rot, 48)
        if label:
            made = self.words(label, 0.024, 0, 0, 0, "ink", rot, 0.0006)
            made.location = out(THICK + 0.0003) + turn @ Vector((0, -r * 0.33, 0))

    def handwritten(self, words, whose, place, mat, seed=0):
        """In that hand, with `place` from across and up on the paper to the room."""
        for line in hand.written(words, whose, seed):
            tube("work ink", [place(x, y) for x, y in line], whose.pen, self.mats[mat], 3)

    # -- the table --------------------------------------------------------------

    def table(self, at):
        """Steel and lino, with its lamp still on. Gives where the lamp's light comes from,
        and where it goes."""
        self.at = Vector(at)
        wide, deep, top = 1.46, 0.66, 0.745
        self.put("work table", (wide, deep, 0.030), 0, 0, top - 0.030, "grey", 0.006)
        self.put("work lino", (wide - 0.04, deep - 0.04, 0.002), 0, 0, top - 0.0005, "green", 0.0005)  # fmt: skip
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.put("work leg", (0.032, 0.032, top - 0.030), sx * (wide / 2 - 0.04), sy * (deep / 2 - 0.04), 0, "grey", 0.004)  # fmt: skip
        self.put("work drawer", (0.42, 0.50, 0.110), 0.44, 0.02, top - 0.142, "grey", 0.005)
        self.put("work pull", (0.110, 0.014, 0.012), 0.44, -0.238, top - 0.095, "chrome", 0.003)
        self.put(
            "work brace", (wide - 0.10, 0.020, 0.030), 0, deep / 2 - 0.045, 0.22, "grey", 0.003
        )
        up = top + 0.0018
        self.log(-0.10, -0.115, up)
        self.mug(0.235, -0.130, up)
        self.deck(0.44, 0.080, up)
        # The tape that is waiting for its turn, and the ring that closes it.
        self.reel(self.on(-0.50, 0.090, up), 0.82, "158", flat=True)
        ring = [(REEL + 0.004, 0.0), (REEL + 0.007, 0.0), (REEL + 0.007, 0.022), (REEL + 0.004, 0.022)]  # fmt: skip
        lathe("work ring", ring, self.mats["clear"], self.on(-0.43, 0.075, up), (0.0, -0.10, 0.0), 72)  # fmt: skip
        self.stool(0.10, -0.62)
        return self.lamp(0.10, 0.215, up)

    def log(self, x, y, up):
        """Open where the night is, on its left the one before."""
        turn = 0.10
        around = Matrix.Rotation(turn, 3, "Z")
        for side in (-1, 1):
            lean = around @ Matrix.Rotation(side * -0.045, 3, "Y")
            foot = self.on(x, y, up + 0.0040) + around @ Vector((side * 0.112, 0, 0))
            box("work page", (0.220, 0.290, 0.010), foot, self.mats["paper"], 0.002, lean.to_euler())  # fmt: skip

            def on(px, py, lean=lean, foot=foot, off=0.0104):
                return foot + lean @ Vector((px, py, off))

            flat = lean.to_euler()
            title = ("PARTE DE NOCHE", "NIGHT LOG")[side > 0]
            words = self.words(title, 0.0100, 0, 0, 0, "ink", flat)
            words.location = on(0, 0.126)
            for k in range(11):
                box("work rule", (0.200, 0.0003, 0.0002), on(0, 0.100 - k * 0.021), self.mats["stain"], 0.0, flat)  # fmt: skip
            if side < 0:
                # What is already past: only that it is full.
                past = (
                    "21:05 Arranque.",
                    "21:12 Rezago en la 5.",
                    "21:40 Cinta 203.",
                    "22:10 Todo en orden.",
                )
                for k, line in enumerate(past):
                    self.handwritten(line, MINE, lambda a, b, k=k: on(a - 0.096, 0.102 - k * 0.021 + b), "blue", 9)  # fmt: skip
            else:
                for k, line in enumerate(LOG):
                    self.handwritten(line, MINE, lambda a, b, k=k: on(a - 0.096, 0.102 - k * 0.021 + b), "blue")  # fmt: skip
        cover = (around @ Matrix.Identity(3)).to_euler()
        box("work cover", (0.456, 0.302, 0.0035), self.on(x, y, up), self.mats["red"], 0.001, cover)
        pencil = rod("work pencil", 0.0036, 0.150, self.on(x + 0.150, y - 0.050, up + 0.0215), self.mats["pencil"], "X", 0.001, 6)  # fmt: skip
        pencil.rotation_euler = (0, math.pi / 2, 1.10)

    def mug(self, x, y, up):
        """Of thick china, a third full by now, and the ring it left somewhere else."""
        side = [(0.030, 0.0), (0.036, 0.003), (0.040, 0.010), (0.041, 0.088), (0.0395, 0.092), (0.0375, 0.090),
                (0.0365, 0.012), (0.0, 0.009)]  # fmt: skip
        self.turned("work mug", side, x, y, up, "china", steps=48)
        self.turned("work coffee", [(0.0366, 0.034), (0.0, 0.034)], x, y, up, "coffee", steps=40)
        loop = [(0.040, 0.072), (0.058, 0.076), (0.070, 0.058), (0.064, 0.034), (0.040, 0.026)]
        c, s = math.cos(-0.7), math.sin(-0.7)
        tube("work handle", [self.on(x + r * c, y + r * s, up + z) for r, z in loop], 0.0052, self.mats["china"], 8)  # fmt: skip
        ring = [(0.0375, 0.0), (0.0375, 0.0003), (0.0350, 0.0003), (0.0350, 0.0)]
        self.turned("work stain", ring, x + 0.075, y + 0.095, up, "stain", steps=48)

    def deck(self, x, y, up):
        """A deck of cards, with a stripe across its edge: dropped, it says how they went.
        Some stick out, that have been looked for."""
        turn, high = -0.22, 0.062
        c, s = math.cos(turn), math.sin(turn)
        many = 62
        for k in range(many):
            out = 0.006 if k in (17, 18, 41) else float(self.rng.normal(0, 0.0004))
            z = up + k * high / many
            self.put("work card", (0.187, 0.083, high / many * 0.92), x + out * s, y - out * c, z, "card", 0.0, (0, 0, turn))  # fmt: skip
            # The stripe goes on from card to card, and those that stick out bring theirs.
            px = -0.070 + 0.140 * k / many
            py = -0.0416 - out
            self.put("work stripe", (0.0050, 0.0004, high / many * 0.94), x + px * c - py * s, y + px * s + py * c, z, "stripe", 0.0, (0, 0, turn))  # fmt: skip
        band = [(-0.096, 0.012), (-0.096, -0.012), (0.096, -0.012), (0.096, 0.012)]
        line = [self.on(x + 0.03 * c + a * 0 - b * s, y + 0.03 * s + b * c, up + high + 0.0008) for a, b in band]  # fmt: skip
        tube("work band", line, 0.0008, self.mats["stripe"], 2)

    def lamp(self, x, y, up):
        """Its arm and its shade of green enamel, looking down at the log."""
        foot = [(0.078, 0.0), (0.080, 0.004), (0.070, 0.016), (0.020, 0.022), (0.010, 0.030), (0.0, 0.030)]  # fmt: skip
        self.turned("work lamp foot", foot, x, y, up, "shade", steps=56)
        bend = [(x, y, up + 0.024), (x, y, up + 0.20), (x - 0.010, y - 0.012, up + 0.31), (x - 0.050, y - 0.060, up + 0.375), (x - 0.095, y - 0.115, up + 0.372)]  # fmt: skip
        tube("work lamp arm", [self.on(*p) for p in bend], 0.0058, self.mats["chrome"], 10)
        # The shade hangs from the end of it, aslant.
        way = Vector((-0.18, -0.30, -1.0)).normalized()
        rot = (-way).to_track_quat("Z", "Y").to_euler()
        top = self.on(x - 0.105, y - 0.128, up + 0.372)
        shell = [(0.088, -0.075), (0.090, -0.072), (0.080, -0.040), (0.050, -0.008), (0.024, 0.004), (0.018, 0.022), (0.0, 0.024)]  # fmt: skip
        lathe("work shade", shell, self.mats["shade"], top, rot, 64)
        lining = [(0.0, 0.0), (0.021, 0.0), (0.047, -0.012), (0.077, -0.043), (0.0875, -0.075)]
        lathe("work shade inside", lining, self.mats["inside"], top, rot, 64)
        ball = [(0.024 * math.sin(a), -0.034 - 0.024 * math.cos(a)) for a in np.linspace(0, math.pi, 13)]  # fmt: skip
        lathe("work bulb", ball, self.mats["bulb"], top, rot, 32)
        return top + way * 0.070, way

    def stool(self, x, y):
        """Pushed aside, and lower on one side: nobody has screwed it down."""
        seat = [(0.0, 0.0), (0.150, 0.0), (0.158, 0.008), (0.158, 0.022), (0.150, 0.032), (0.0, 0.034)]  # fmt: skip
        self.turned("work stool", seat, x, y, 0.452, "wood", (0.0, 0.03, 0.4), 56)
        ring = [(0.146 * math.cos(a), 0.146 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 25)]
        tube("work stool ring", [self.on(x + a, y + b, 0.190) for a, b in ring], 0.0075, self.mats["chrome"], 3)  # fmt: skip
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            c, s = math.cos(a), math.sin(a)
            legs = [self.on(x + 0.100 * c, y + 0.100 * s, 0.455), self.on(x + 0.180 * c, y + 0.180 * s, 0.0)]  # fmt: skip
            tube("work stool leg", legs, 0.0105, self.mats["chrome"], 1)

    # -- the trolley ------------------------------------------------------------

    def trolley(self, at):
        """Of bent tube, with two shelves: on top the reels stand between wires, with the
        hole of the one that isn't there, and below lie the ones that came out."""
        self.at = Vector(at)
        wide, deep, low, high = 0.78, 0.44, 0.20, 0.66
        for sx in (-1, 1):
            hoop = [(sx * wide / 2, -deep / 2, 0.095), (sx * wide / 2, -deep / 2, high + 0.10), (sx * wide / 2, -deep / 2 + 0.05, high + 0.20),
                    (sx * wide / 2, deep / 2 - 0.05, high + 0.20), (sx * wide / 2, deep / 2, high + 0.10), (sx * wide / 2, deep / 2, 0.095)]  # fmt: skip
            tube("work trolley", [self.on(*p) for p in hoop], 0.0115, self.mats["chrome"], 8)
            for sy in (-1, 1):
                self.caster(sx * wide / 2, sy * deep / 2, 0.4 + sx * 0.5 + sy)
        for z in (low, high):
            self.put("work shelf", (wide - 0.02, deep - 0.01, 0.010), 0, 0, z, "grey", 0.003)
            for sy in (-1, 1):
                self.put("work lip", (wide - 0.02, 0.006, 0.036), 0, sy * (deep / 2 - 0.006), z, "grey", 0.002)  # fmt: skip
        # The rack: a comb of wire, and in it five of the six.
        for sy in (-0.075, 0.075):
            rod("work rail", 0.0032, 0.36, self.on(-0.16, sy, high + 0.060), self.mats["chrome"], "X", steps=12)  # fmt: skip
        for k in range(7):
            x = -0.34 + k * 0.060
            wire = [(x, -0.080, high + 0.010), (x, -0.080, high + 0.115), (x, 0.0, high + 0.150), (x, 0.080, high + 0.115), (x, 0.080, high + 0.010)]  # fmt: skip
            tube("work comb", [self.on(*p) for p in wire], 0.0022, self.mats["chrome"], 6)
        for k, name in enumerate(TONIGHT):
            if name == "158":
                # It is on the table: see `table`.
                continue
            spot = self.on(-0.31 + k * 0.060 - THICK / 2, 0.0, high + 0.011 + REEL)
            with Facing(spot, math.radians(-90)):
                self.reel(spot, 0.35 + 0.11 * k, name)
        self.clipboard(0.235, -0.02, high + 0.012)
        self.reel(self.on(-0.20, 0.0, low + 0.011), 0.70, "017", flat=True)
        self.reel(self.on(-0.185, 0.012, low + 0.011 + THICK + 0.001), 0.55, "044", flat=True)
        self.reel(self.on(0.14, -0.01, low + 0.011), 0.90, "121", flat=True)

    def caster(self, x, y, turn):
        c, s = math.cos(turn), math.sin(turn)
        self.put("work fork", (0.026, 0.040, 0.050), x + 0.012 * c, y + 0.012 * s, 0.052, "steel", 0.003, (0, 0, turn))  # fmt: skip
        wheel = [(0.0, -0.011), (0.034, -0.011), (0.0375, -0.007), (0.0375, 0.007), (0.034, 0.011), (0.0, 0.011)]  # fmt: skip
        spot = self.on(x + 0.026 * c, y + 0.026 * s, 0.0378)
        rot = (Matrix.Rotation(turn, 3, "Z") @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
        lathe("work wheel", wheel, self.mats["rubber"], spot, rot, 36)

    def clipboard(self, x, y, up):
        """The list of the night: four are crossed out."""
        lean = Matrix.Rotation(-0.16, 3, "Z")
        foot = self.on(x, y, up)

        def on(px, py, off=0.0):
            return foot + lean @ Vector((px, py, off))

        flat = lean.to_euler()
        box("work board", (0.225, 0.315, 0.004), on(0, 0), self.mats["wood"], 0.002, flat)
        box("work sheet", (0.205, 0.285, 0.0006), on(0, -0.008, 0.0042), self.mats["paper"], 0.0, flat)  # fmt: skip
        box("work clip", (0.090, 0.022, 0.010), on(0, 0.142, 0.0045), self.mats["chrome"], 0.003, flat)  # fmt: skip
        for words, size, py in (("CINTAS DE ESTA NOCHE", 0.0115, 0.108), ("TONIGHT'S TAPES", 0.0085, 0.094), (MAKER, 0.0075, -0.142)):  # fmt: skip
            made = self.words(words, size, 0, 0, 0, "ink", flat)
            made.location = on(0, py, 0.0050)
        for k, name in enumerate(TONIGHT):
            py = 0.066 - k * 0.030
            made = self.words(name, 0.0190, 0, 0, 0, "ink", flat)
            made.location = on(-0.045, py, 0.0050)
            if k < DONE:
                wobble = [(-0.078, 0.004), (-0.050, 0.008), (-0.012, 0.003)]
                tube("work ink", [on(a, py + b, 0.0054) for a, b in wobble], 0.0006, self.mats["red"], 4)  # fmt: skip
        note = hand.Hand(0.0052, 0.20, 1.0, shakes=0.030, climbs=0.05, pen=0.00045)
        self.handwritten("falta", note, lambda a, b: on(0.014 + a, 0.066 - 4 * 0.030 + b, 0.0054), "red")  # fmt: skip

    # -- what is on the floor -----------------------------------------------------

    def open_box(self, x, y, turn, name):
        """A carton with its four flaps open. Gives from its own places to the room's."""
        around = Matrix.Rotation(turn, 3, "Z")
        wide, deep, tall, thin = 0.44, 0.33, 0.27, 0.004

        def there(px, py, pz=0.0):
            return self.on(x, y, 0) + around @ Vector((px, py, pz))

        flat = around.to_euler()
        for size, px, py in (((wide, thin, tall), 0, -deep / 2), ((wide, thin, tall), 0, deep / 2),
                             ((thin, deep, tall), -wide / 2, 0), ((thin, deep, tall), wide / 2, 0)):  # fmt: skip
            box("work carton", size, there(px, py), self.mats["carton"], 0.0, flat)
        box("work carton", (wide, deep, thin), there(0, 0), self.mats["carton"], 0.0, flat)
        for side, lean in ((-1, 2.25), (1, 2.05)):
            turned = around @ Matrix.Rotation(-side * lean, 3, "X")
            box("work flap", (wide - 0.01, thin, 0.16), there(0, side * deep / 2, tall), self.mats["carton"], 0.0, turned.to_euler())  # fmt: skip
            turned = around @ Matrix.Rotation(side * (lean + 0.12), 3, "Y")
            box("work flap", (thin, deep - 0.01, 0.16), there(side * wide / 2, 0, tall), self.mats["carton"], 0.0, turned.to_euler())  # fmt: skip
        front = (around @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
        box("work label", (0.17, 0.0012, 0.080), there(0, -deep / 2 - 0.0028, 0.095), self.mats["paper"], 0.0, flat)  # fmt: skip
        for words, size, up in zip(name, (0.026, 0.0150), (0.140, 0.112), strict=True):
            made = self.words(words, size, 0, 0, 0, "ink", front)
            made.location = there(0, -deep / 2 - 0.0042, up)
        return there, around

    def boxes(self, at):
        """One with reels on edge, that somebody has been taking out; and one with the
        manuals of all of this, thick as bricks."""
        self.at = Vector(at)
        there, around = self.open_box(0.0, 0.30, 0.10, ("BOBINAS", "REELS"))
        for k in range(8):
            if k in (3, 4):
                # Two are out.
                continue
            spot = there(-0.175 + k * 0.046, 0.0, REEL + 0.006)
            with Facing(spot, 0.10 + math.radians(-90)):
                self.reel(spot, 0.50 + 0.06 * k)
        there, around = self.open_box(0.05, -0.32, -0.16, ("MANUALES", "MANUALS"))
        names = ("MONTAJE", "CINTAS 1", "CINTAS 2", "AVERÍAS", "TARJETAS", "CONSOLA")
        mats = ("blue", "red", "red", "green", "black", "ivory")
        x = -0.195
        for name, mat, thick in zip(
            names, mats, (0.055, 0.062, 0.048, 0.070, 0.050, 0.058), strict=True
        ):
            tall = 0.265 + float(self.rng.uniform(-0.004, 0.010))
            lean = 0.0 if name != "CONSOLA" else 0.10
            turned = around @ Matrix.Rotation(lean, 3, "Y")
            foot = there(x + thick / 2, 0.02, 0.006)
            box("work manual", (thick - 0.003, 0.225, tall), foot, self.mats[mat], 0.004, turned.to_euler())  # fmt: skip
            page = foot + turned @ Vector((0, 0.004, 0.0015))
            box("work pages", (thick - 0.011, 0.222, tall), page, self.mats["paper"], 0.0, turned.to_euler())  # fmt: skip
            # What it is, on top of its back: it is seen from above.
            up = (turned @ Matrix.Rotation(-math.pi / 2, 3, "Z")).to_euler()
            made = self.words(name, 0.0150, 0, 0, 0, "ink", up, 0.0003)
            made.location = foot + turned @ Vector((0, 0.004, tall + 0.0020))
            x += thick + 0.003
