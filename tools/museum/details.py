"""What an old museum has at night besides what it shows: ropes before the great
machine, lamps that are off, pipes, a clock, a board with papers, benches, the
keys the guard's clock is wound with in each room, something under a sheet, and
the leaves that come in by the skylight.

All of it out of the guard's way: `python3 tools/museum/details.py` checks it.
"""

import math
import sys

import plan
from plan import at

THICK = plan.THICK
# The posts of the rope, across the great machine, and where each other thing is.
ROPE = [(2.20, y) for y in (12.70, 14.55, 16.40, 18.25, 20.10)]
# Benches: their middle, and along which axis.
BENCHES = (((18.00, 10.66), "x"), ((22.10, 10.66), "x"), ((15.40, 28.46), "x"))
SHEET = (1.25, 27.05)
TOOLS = (16.75, 34.55)
# The keys for the watchman's clock: where, which way it faces and its number.
KEYS = (
    ((3.55, 8.0 - THICK / 2), "-y", 1),
    ((7.30, 28.0 - THICK / 2), "-y", 2),
    ((18.25, 28.0 + THICK / 2), "+y", 3),
    ((18.25, 26.0 - THICK / 2), "-y", 4),
)
WAYS = {"-y": 0.0, "+x": 90.0, "+y": 180.0, "-x": -90.0}


def materials():
    from shapes import emission, material

    return {
        "rope": material("museum rope", (0.150, 0.0120, 0.0150), 0.90),
        "post": material("rope post", (0.52, 0.355, 0.145), 0.26, 0.95),
        "shade": material("lamp enamel", (0.012, 0.042, 0.032), 0.26),
        "shade inside": material("lamp white", (0.52, 0.51, 0.47), 0.42),
        "dead bulb": material("dead bulb", (0.36, 0.36, 0.34), 0.10),
        "black bulb": material("black bulb", (0.022, 0.019, 0.017), 0.16),
        "tired bulb": emission("tired bulb", (1.0, 0.52, 0.16), 5.0),
        "weak bulb": emission("weak bulb", (1.0, 0.68, 0.36), 3.2),
        "swinging bulb": emission("swinging bulb", (1.0, 0.78, 0.50), 22.0),
        "tired tube": emission("tired tube", (1.0, 0.76, 0.60), 1.7),
        "failing tube": emission("failing tube", (0.84, 1.0, 0.93), 9.0),
        "conduit": material("conduit", (0.135, 0.130, 0.115), 0.44),
        "cable": material("old cable", (0.018, 0.016, 0.015), 0.60),
        "oak": material("bench oak", (0.150, 0.082, 0.040), 0.42),
        "iron": material("cast iron", (0.024, 0.024, 0.025), 0.46, 0.3),
        "sheet": material("dust sheet", (0.47, 0.455, 0.41), 0.95),
        "cork": material("board cork", (0.190, 0.105, 0.050), 0.92),
        "print": material("blueprint", (0.0140, 0.0420, 0.105), 0.70),
        "line": material("blueprint line", (0.50, 0.56, 0.62), 0.70),
        "mount": material("picture mount", (0.46, 0.43, 0.35), 0.85),
        "white": material("clock white", (0.56, 0.53, 0.44), 0.40),
        "black": material("clock black", (0.012, 0.012, 0.012), 0.35),
        "bakelite": material("old bakelite", (0.030, 0.014, 0.008), 0.22),
        "leaf": material("dry leaf", (0.115, 0.050, 0.016), 0.80),
        "other leaf": material("darker leaf", (0.058, 0.028, 0.012), 0.80),
        "red tin": material("red tin", (0.240, 0.018, 0.012), 0.36),
        "pin": material("drawing pin", (0.45, 0.03, 0.02), 0.25),
    }


class Details:
    def __init__(self, museum):
        import numpy as np

        self.mats = museum.mats | {f"detail {name}": mat for name, mat in materials().items()}
        self.rng = np.random.default_rng(1225)
        self.ropes()
        self.lamps(museum)
        self.pipes()
        self.clock()
        self.board()
        self.locker()
        for where, facing, number in KEYS:
            self.key(where, facing, number)
        for where, axis in BENCHES:
            self.bench(where, axis)
        self.pictures()
        self.covered()
        self.tools()
        self.leaves()

    # -- helpers --------------------------------------------------------------

    def mat(self, name):
        return self.mats.get(f"detail {name}") or self.mats[name]

    def put(self, size, x, y, z, mat, bevel=0.004, rot=(0, 0, 0)):
        from shapes import box

        return box("detail", size, at(x, y, z), self.mat(mat), bevel, rot)

    def turned(self, profile, x, y, z, mat, rot=(0, 0, 0), steps=32):
        from shapes import lathe

        return lathe("detail", profile, self.mat(mat), at(x, y, z), rot, steps)

    def line(self, points, radius, mat, steps=6):
        from shapes import tube

        return tube("detail", [at(*point) for point in points], radius, self.mat(mat), steps)

    def words(self, body, size, x, y, z, rot, mat="black", bold=0.0):
        from shapes import text

        made = text("detail", body, size, self.mat(mat), at(x, y, z), rot, bold)
        made.data.resolution_u, made.data.extrude = 3, 0.0
        return made

    def frame(self, where, facing):
        """On a wall: what gives a place from there, across, out of it and up,
        and the rotation of what is flat on it."""
        a = math.radians(WAYS[facing])
        c, s = math.cos(a), math.sin(a)

        def on(across, out, up):
            return where[0] + across * c + out * s, where[1] + across * s - out * c, up

        return on, a

    # -- what there is --------------------------------------------------------

    def ropes(self):
        """Brass posts with a red rope that sags, and a notice on the middle
        one."""
        import numpy as np

        for x, y in ROPE:
            foot = [
                (0.150, 0.0),
                (0.152, 0.010),
                (0.140, 0.022),
                (0.070, 0.038),
                (0.030, 0.052),
                (0.020, 0.070),
            ]
            self.turned([*foot, (0.0165, 0.080), (0.0165, 0.880), (0.026, 0.890), (0.026, 0.915), (0.016, 0.925)],
                        x, y, 0.0, "post", steps=40)  # fmt: skip
            ball = [
                (0.0, -0.030),
                *((0.030 * math.cos(b), 0.030 * math.sin(b)) for b in np.linspace(-1.3, 1.5, 12)),
            ]
            self.turned([*ball, (0.0, 0.030)], x, y, 0.952, "post", steps=28)
        for (x, y), (_, y1) in zip(ROPE, ROPE[1:]):
            sag = 0.20 + self.rng.uniform(-0.02, 0.03)
            points = []
            for t in np.linspace(0, 1, 15):
                points.append((x, y + 0.03 + (y1 - y - 0.06) * t, 0.895 - sag * 4 * t * (1 - t)))
            self.line(points, 0.0150, "rope", 8)
        x, y = ROPE[2]
        self.put((0.006, 0.230, 0.130), x + 0.030, y, 0.965, "white", 0.001)
        for body, size, up in (("NO TOCAR", 0.036, 1.050), ("PLEASE DO NOT TOUCH", 0.0155, 1.010)):
            self.words(body, size, x + 0.0338, y, up, (math.pi / 2, 0, math.pi / 2))

    def lamps(self, museum):
        """Two rows of enamel shades over the valves, and tubes over the tapes:
        almost all of them off since eight."""
        out = [
            (0.200, 0.0),
            (0.204, 0.006),
            (0.180, 0.060),
            (0.090, 0.130),
            (0.050, 0.150),
            (0.042, 0.215),
            (0.0, 0.225),
        ]
        inside = [(0.0, 0.126), (0.086, 0.122), (0.174, 0.056), (0.197, 0.002)]
        bulb = [
            (0.0, -0.010),
            (0.022, -0.002),
            (0.031, 0.020),
            (0.024, 0.048),
            (0.013, 0.070),
            (0.013, 0.120),
        ]
        from mathutils import Matrix, Vector

        def shade(x, y, up, kind="dead bulb", lean=(0.0, 0.0)):
            """One of them, hung from the ceiling; `lean`, how crooked it is, as
            one whose flex gave way. It gives its parts."""
            top = Vector((x, y, up + 0.225))
            tilt = Matrix.Rotation(lean[0], 3, "X") @ Matrix.Rotation(lean[1], 3, "Y")
            rot, made = tilt.to_euler(), []
            for profile, off, mat, steps in (
                (out, 0.0, "shade", 48),
                (inside, 0.0, "shade inside", 48),
                (bulb, 0.030, kind, 20),
            ):
                spot = top + tilt @ Vector((0, 0, off - 0.225))
                made.append(self.turned(profile, *spot, mat, rot, steps))
            foot = top + tilt @ Vector((0, 0, -0.005))
            made.append(self.line([foot, (x, y, (up + 4.8) / 2), (x, y, 4.58)], 0.0045, "cable"))
            return made

        # Each has had its own life: most are off, one is black inside, another
        # hangs crooked, and two still give what little they have left.
        odd = {(7.25, 13.6): "black bulb", (2.95, 10.3): "tired bulb", (2.95, 26.2): "weak bulb"}
        for x in (2.95, 7.25):
            for y in (10.3, 13.6, 19.2, 22.6, 26.2):
                lean = (0.10, 0.26) if (x, y) == (7.25, 22.6) else self.rng.normal(0, 0.018, 2)
                shade(x, y, 3.18, odd.get((x, y), "dead bulb"), tuple(float(a) for a in lean))
        museum.light("SPOT", 5.5, (1.0, 0.60, 0.24), 2.95, 10.3, 3.20, (2.95, 10.3, 0), spot_size=2.4, spot_blend=0.8)  # fmt: skip
        museum.light("SPOT", 4.0, (1.0, 0.76, 0.48), 2.95, 26.2, 3.20, (2.95, 26.2, 0), spot_size=2.4, spot_blend=0.8)  # fmt: skip
        self.swinging(museum, shade)
        for x in (3.4, 8.2, 13.0, 17.8, 22.6):
            for y in (31.3, 34.2):
                self.tubes(museum, x, y)

    def swinging(self, museum, shade):
        """The one somebody left on, over the way through: the guard brushes
        against it, and what it lights goes from side to side."""
        import grey_museum
        import plan
        from moves import swinging
        from pieces.great_machine import tell

        x, y = plan.thing(7)[2]
        up, nail = 2.72, (x, y, 4.58)
        made = shade(x, y, up, "swinging bulb")
        taken = grey_museum.PASSES_THE_LAMP
        track = swinging(museum.tracks, at(*nail), nail[2] - up - 0.06, taken, 90.0)
        for part in made:
            part["track"] = track
        # Its light goes with the first of the lamps that change.
        tell(made[2], (0.0, 4.0, 0.0))
        watts = [grey_museum.BULB * c / (4 * math.pi) for c in grey_museum.WARM]
        museum.lamps.append(
            [0, track, *at(x, y, up + 0.045), *at(x, y, up - 1.0), *watts, 96.0, 0.62, 7.5]
        )

    def tubes(self, museum, x, y):
        """A tray with its two tubes. One of them, at the end of the room, can't
        make up its mind; another gives a little, and one hangs by a wire."""
        from mathutils import Matrix, Vector
        from pieces.great_machine import tell
        from shapes import rod

        fails, tired, falls = (x, y) == (22.6, 34.2), (x, y) == (3.4, 34.2), (x, y) == (13.0, 31.3)
        tilt = Matrix.Rotation(0.16 if falls else 0.0, 3, "Y")
        top = Vector((x + (0.45 if falls else 0.0), y, 4.075))

        def there(dx, dy, dz):
            return top + tilt @ Vector((dx - (0.45 if falls else 0.0), dy, dz))

        rot = tilt.to_euler()
        spot = there(0, 0, -0.055)
        self.put((1.30, 0.110, 0.055), *spot, "shade inside", 0.006, rot)
        for side in (-1, 1):
            if (x, y) == (17.8, 31.3) and side > 0:
                # Somebody took it away and never brought another.
                continue
            lit = (fails and side > 0) or (tired and side < 0)
            long = 1.02 if lit else 1.20
            kind = "failing tube" if fails and lit else "tired tube" if lit else "dead bulb"
            tube = rod("detail", 0.013, long, at(*there(0, side * 0.030, -0.073)), self.mat(kind), "X", steps=14)  # fmt: skip
            tube.rotation_euler = (tilt @ tube.rotation_euler.to_matrix()).to_euler()
            if fails and lit:
                tell(tube, (0.0, 5.0, 0.0))
            if lit or fails:
                # Old, its ends have gone black.
                for end in (-1, 1):
                    rod("detail", 0.0132, 0.09, at(*there(end * 0.555, side * 0.030, -0.073)), self.mat("black bulb"), "X", steps=14)  # fmt: skip
            if fails and lit:
                for end in (-1, 1):
                    warm = rod("detail", 0.0128, 0.012, at(*there(end * 0.506, side * 0.030, -0.073)), self.mat("failing tube"), "X", steps=14)  # fmt: skip
                    tell(warm, (0.0, 5.0, 0.05))
            if not falls or side > 0:
                foot = there(side * 0.45, 0, -0.005)
                self.line([foot, (x + side * 0.45, y, 4.20)], 0.004, "iron")
        if falls:
            foot = there(-0.45, 0, -0.005)
            self.line([foot, foot + Vector((0.02, 0.01, 0.10)), foot + Vector((-0.03, 0.0, 0.16))], 0.004, "iron")  # fmt: skip
        if fails:
            cold = [26.0 * c / (4 * math.pi) for c in (0.86, 1.0, 0.94)]
            spot = there(0, 0.03, -0.10)
            museum.lamps.append(
                [1, -1, *at(*spot), *at(spot.x, spot.y, spot.z - 1.0), *cold, 150.0, 0.9, 9.0]
            )
        if tired:
            museum.light("AREA", 3.4, (1.0, 0.78, 0.62), x, y, 3.98, (x, y, 0), shape="RECTANGLE", size=1.0, size_y=0.03)  # fmt: skip

    def pipes(self):
        """What was put in later, over the plaster: pipes along the valves' room,
        a switch by each door, and the tray of cables over the tapes."""
        from shapes import rod

        x = 10.0 - THICK / 2 - 0.055
        for off, r in ((0.0, 0.034), (-0.090, 0.022)):
            rod(
                "detail",
                r,
                19.7,
                at(x + off * 0.2, 18.0, 4.02 + off),
                self.mat("conduit"),
                "Y",
                steps=18,
            )
        for k in range(11):
            y = 8.9 + k * 1.82
            self.put((0.100, 0.030, 0.150), x, y, 3.905, "iron", 0.004)
        self.line([(x, 25.6, 3.93), (x, 25.6, 3.0), (x, 25.6, 1.62)], 0.011, "conduit")
        self.put((0.060, 0.120, 0.120), x + 0.02, 25.6, 1.50, "conduit", 0.008)
        for (px, py), facing in (((3.62, 8.0 + THICK / 2), "+y"), ((3.55, 28.0 - THICK / 2), "-y"),
                                 ((6.85, 28.0 + THICK / 2), "+y"), ((22.1, 28.0 + THICK / 2), "+y")):  # fmt: skip
            on, a = self.frame((px, py), facing)
            dome = [
                (0.040, 0.0),
                (0.040, 0.010),
                (0.030, 0.026),
                (0.012, 0.031),
                (0.012, 0.038),
                (0, 0.039),
            ]
            self.turned(dome, *on(0, 0, 1.36), "bakelite", (math.pi / 2, 0, a), 28)
            self.put((0.034, 0.012, 0.009), *on(0, 0.040, 1.3555), "bakelite", 0.002, (0, 0.5, a))
            self.line([on(0, 0.012, 1.40), on(0, 0.012, 2.2), on(0, 0.012, 2.9)], 0.0075, "conduit")
        # A ladder of steel, with everything the cabinets say to one another.
        tray = 3.02
        for side in (-1, 1):
            self.put((15.2, 0.020, 0.075), 14.2, 36.90 + side * 0.17, tray, "conduit", 0.003)
        for k in range(38):
            self.put((0.024, 0.33, 0.012), 6.8 + k * 0.40, 36.90, tray + 0.006, "conduit", 0.0)
        for n in range(9):
            y, up, points = 36.80 + (n % 5) * 0.050, tray + 0.034 + (n // 5) * 0.030, []
            for k in range(16):
                points.append(
                    (6.7 + k, y + self.rng.normal(0, 0.012), up + abs(self.rng.normal(0, 0.006)))
                )
            self.line(points, 0.0135, "cable", 6)
        for k in (0, 3, 6, 9, 12, 15):
            x = 14.2 - 7.6 + (k + 0.5) * 0.95
            for off in (-0.05, 0.02, 0.08):
                bow = self.rng.uniform(-0.05, 0.05)
                self.line([(x + off, 36.86, tray + 0.04), (x + off + bow, 36.80, 2.60), (x + off, 36.82, 2.20), (x + off, 36.80, 1.86)],
                          0.0125, "cable", 8)  # fmt: skip
        for k in range(9):
            for side in (-1, 1):
                self.line([(7.4 + k * 1.7, 36.90 + side * 0.17, tray + 0.07), (7.4 + k * 1.7, 36.90 + side * 0.17, 4.18)], 0.005, "iron", 1)  # fmt: skip

    def clock(self):
        """Over the way to the tapes, and right: it has just gone three."""
        on, a = self.frame((5.20, 28.0 - THICK / 2), "-y")
        flat, up, r = (math.pi / 2, 0, a), 3.36, 0.230
        rim = [
            (r * 1.12, 0.0),
            (r * 1.13, 0.040),
            (r * 1.06, 0.062),
            (r * 0.98, 0.058),
            (r * 0.97, 0.030),
        ]
        self.turned(rim, *on(0, 0, up), "black", flat, 72)
        self.turned([(r, 0.030), (0, 0.030)], *on(0, 0, up), "white", flat, 64)
        for k in range(60):
            b, big = math.radians(6 * k), k % 5 == 0
            far = r * (0.86 if big else 0.90)
            size = (0.011 if big else 0.004, 0.001, 0.040 if big else 0.018)
            x, y, z = on(far * math.sin(b), 0.0312, up + far * math.cos(b))
            mark = self.put(size, 0, 0, 0, "black", 0.0, (0, b, a))
            # By its middle, and not by its foot.
            for vert in mark.data.vertices:
                vert.co.z -= size[2] / 2
            mark.location = at(x, y, z)
        for turn, long, wide in ((92.5, 0.125, 0.016), (30.0, 0.185, 0.010)):
            b = math.radians(turn)
            hand = self.put((wide, 0.003, long + 0.035), 0, 0, 0, "black", 0.0008, (0, b, a))
            for vert in hand.data.vertices:
                vert.co.z -= 0.035
            hand.location = at(*on(0, 0.040, up))
        self.turned([(0.012, 0.030), (0.012, 0.046), (0, 0.048)], *on(0, 0, up), "post", flat, 20)

    def board(self):
        """What the guards tell one another, by their door."""
        on, a = self.frame((7.60, 8.0 - THICK / 2), "-y")
        wide, tall, low = 0.98, 0.72, 1.22
        self.put((wide, 0.012, tall), *on(0, 0.006, low), "cork", 0.0, (0, 0, a))
        for side in (-1, 1):
            self.put((0.034, 0.026, tall + 0.034), *on(side * wide / 2, 0.013, low - 0.017), "walnut", 0.004, (0, 0, a))  # fmt: skip
            up = low + (tall if side > 0 else 0) - 0.017
            self.put((wide - 0.034, 0.024, 0.034), *on(0, 0.012, up), "walnut", 0.004, (0, 0, a))
        papers = (
            (-0.330, 1.560, 0.190, 0.265, "RONDAS", 7), (-0.105, 1.600, 0.150, 0.210, "AVISO", 5),
            (0.115, 1.560, 0.210, 0.150, "TURNOS", 4), (0.350, 1.520, 0.160, 0.225, "DICIEMBRE", 0),
            (-0.300, 1.345, 0.130, 0.095, "", 2), (0.050, 1.360, 0.120, 0.170, "", 5), (0.250, 1.325, 0.200, 0.110, "", 2),
        )  # fmt: skip
        for px, mid, w, h, head, rows in papers:
            lean, low_ = float(self.rng.normal(0, 0.035)), mid - h / 2
            self.put((w, 0.0010, h), *on(px, 0.0150, low_), "mount", 0.0, (0, lean, a))
            self.put(
                (0.010, 0.006, 0.010), *on(px, 0.0180, mid + h / 2 - 0.018), "pin", 0.003, (0, 0, a)
            )
            if head:
                self.words(head, 0.020, *on(px, 0.0160, mid + h / 2 - 0.040), (math.pi / 2, 0, a))
            for k in range(rows):
                long = w * (0.78 if k < rows - 1 else 0.45)
                self.put((long, 0.0004, 0.0030), *on(px - (w * 0.78 - long) / 2, 0.0158, mid + h / 2 - 0.066 - k * 0.020),
                         "black", 0.0, (0, 0, a))  # fmt: skip
            if head == "DICIEMBRE":
                for k in range(31):
                    # The first of December of 2026 is a Tuesday.
                    column, row = (k + 1) % 7, (k + 1) // 7
                    self.words(str(k + 1), 0.0105, *on(px - 0.060 + column * 0.020, 0.0160, mid + 0.034 - row * 0.022),
                               (math.pi / 2, 0, a), "pin" if column == 6 or k == 24 else "black")  # fmt: skip

    def locker(self):
        """The grey thing by the door is where he hangs his coat, when he does."""
        x, y = 3.10, 7.70 - 0.15
        for side in (-1, 1):
            px = x + side * 0.120
            self.put((0.226, 0.010, 1.72), px, y - 0.005, 0.075, "thing", 0.003)
            for k in range(5):
                for up in (1.60, 0.20):
                    self.put((0.120, 0.004, 0.007), px, y - 0.0115, up + k * 0.021, "iron", 0.0)
            self.put((0.016, 0.018, 0.090), px - side * 0.080, y - 0.017, 0.98, "post", 0.003)
            self.put((0.060, 0.002, 0.026), px, y - 0.011, 1.500, "white", 0.0)
            self.words(str(46 + (side > 0)), 0.018, px, y - 0.0128, 1.513, (math.pi / 2, 0, 0))

    def key(self, where, facing, number):
        """An iron box with its number, and on a chain the key that proves he
        was there: see `pieces/watch_clock.py`."""
        on, a = self.frame(where, facing)
        up = 1.36
        self.put((0.105, 0.046, 0.150), *on(0, 0.023, up), "iron", 0.012, (0, 0, a))
        self.put((0.084, 0.006, 0.034), *on(0, 0.048, up + 0.098), "white", 0.001, (0, 0, a))
        self.words(str(number), 0.030, *on(0, 0.0516, up + 0.115), (math.pi / 2, 0, a))
        hook = on(0, 0.058, up + 0.070)
        self.turned([(0.0055, 0), (0.0055, 0.020), (0, 0.020)], *on(0, 0.046, up + 0.070), "post", (math.pi / 2, 0, a), 12)  # fmt: skip
        chain = [
            hook,
            on(0.014, 0.060, up + 0.040),
            on(0.026, 0.060, up - 0.030),
            on(0.020, 0.056, up - 0.085),
        ]
        self.line(chain, 0.0019, "iron", 6)
        x, y, z = on(0.020, 0.056, up - 0.110)
        ring = [
            (0.0135, -0.002),
            (0.0165, -0.002),
            (0.0165, 0.002),
            (0.0135, 0.002),
            (0.0135, -0.002),
        ]
        self.turned(ring, x, y, z + 0.010, "post", (math.pi / 2, 0, a), 24)
        self.put((0.0050, 0.0050, 0.052), x, y, z - 0.058, "post", 0.001, (0, 0, a))
        self.put((0.0150, 0.0030, 0.0130), *on(0.027, 0.056, up - 0.166), "post", 0.0005, (0, 0, a))

    def bench(self, where, axis):
        """Slats of oak on two feet of iron."""
        x, y = where
        a = 0.0 if axis == "x" else math.pi / 2
        c, s = math.cos(a), math.sin(a)

        def there(px, py):
            return x + px * c - py * s, y + px * s + py * c

        for k in range(5):
            self.put(
                (1.50, 0.066, 0.034), *there(0, -0.160 + k * 0.080), 0.415, "oak", 0.008, (0, 0, a)
            )
        for side in (-1, 1):
            for py in (-0.155, 0.155):
                self.put(
                    (0.045, 0.045, 0.40), *there(side * 0.60, py), 0.0, "iron", 0.008, (0, 0, a)
                )
            self.put((0.045, 0.40, 0.036), *there(side * 0.60, 0), 0.380, "iron", 0.006, (0, 0, a))
            self.put((0.030, 0.30, 0.030), *there(side * 0.60, 0), 0.120, "iron", 0.006, (0, 0, a))

    # -- what hangs -------------------------------------------------------------

    def pictures(self):
        """Drawings of what is in the cases, in white on blue, as they were
        copied then."""
        east = 10.0 - THICK / 2
        for where, facing, up, draw in (
            ((east, 9.55), "-x", 1.72, self._valve), ((2.90, 28.0 - THICK / 2), "-y", 1.90, self._reel),
            ((9.05, 28.0 + THICK / 2), "+y", 1.72, self._card), ((11.6, 28.0 + THICK / 2), "+y", 1.72, self._gate),
        ):  # fmt: skip
            on, a = self.frame(where, facing)
            wide, tall = 0.560, 0.760
            self.put((wide, 0.018, tall), *on(0, 0.009, up - tall / 2), "mount", 0.0, (0, 0, a))
            for side in (-1, 1):
                self.put((0.030, 0.036, tall + 0.030), *on(side * wide / 2, 0.018, up - tall / 2 - 0.015), "walnut", 0.005, (0, 0, a))  # fmt: skip
                self.put((wide + 0.030, 0.036, 0.030), *on(0, 0.018, up + side * tall / 2 - 0.015), "walnut", 0.005, (0, 0, a))  # fmt: skip
            self.put(
                (wide - 0.130, 0.004, tall - 0.170),
                *on(0, 0.019, up - tall / 2 + 0.100),
                "print",
                0.0,
                (0, 0, a),
            )

            def stroke(points, thick=0.0030, on=on, up=up, a=a):
                """A line of the drawing, in metres from its middle."""
                for (x0, z0), (x1, z1) in zip(points, points[1:]):
                    long, lean = math.hypot(x1 - x0, z1 - z0), math.atan2(z1 - z0, x1 - x0)
                    made = self.put(
                        (long + thick * 0.8, 0.0008, thick), 0, 0, 0, "line", 0.0, (0, -lean, a)
                    )
                    for vert in made.data.vertices:
                        vert.co.z -= thick / 2
                    made.location = at(*on((x0 + x1) / 2, 0.0215, up + 0.015 + (z0 + z1) / 2))

            draw(stroke)
            stroke(
                [
                    (-0.195, -0.275),
                    (0.195, -0.275),
                    (0.195, 0.275),
                    (-0.195, 0.275),
                    (-0.195, -0.275),
                ],
                0.0016,
            )
            stroke([(0.040, -0.275), (0.040, -0.225), (0.195, -0.225)], 0.0016)

    @staticmethod
    def _round(x, z, r, first=0, last=360, steps=28):
        return [
            (x + r * math.cos(math.radians(first + (last - first) * k / steps)),
             z + r * math.sin(math.radians(first + (last - first) * k / steps)))
            for k in range(steps + 1)
        ]  # fmt: skip

    def _valve(self, stroke):
        stroke([(-0.070, -0.120), (-0.075, 0.080), *self._round(0, 0.100, 0.075, 165, 15, 18), (0.075, 0.080), (0.070, -0.120), (-0.070, -0.120)])  # fmt: skip
        stroke([(-0.080, -0.120), (-0.080, -0.170), (0.080, -0.170), (0.080, -0.120)])
        stroke(
            [(-0.040, -0.060), (-0.040, 0.080), (0.040, 0.080), (0.040, -0.060), (-0.040, -0.060)]
        )
        for k in range(6):
            stroke([(-0.022, -0.045 + k * 0.022), (0.022, -0.036 + k * 0.022)], 0.0020)
        for k in range(5):
            stroke([(-0.056 + k * 0.028, -0.170), (-0.056 + k * 0.028, -0.200)])
        stroke([(-0.140, -0.170), (-0.140, 0.175)], 0.0016)
        for up in (-0.170, 0.175):
            stroke([(-0.152, up), (-0.095, up)], 0.0016)

    def _reel(self, stroke):
        for r in (0.150, 0.142, 0.048, 0.016):
            stroke(self._round(0, 0.040, r, steps=44))
        for k in range(3):
            stroke(self._round(0, 0.040, 0.125, 20 + 120 * k, 100 + 120 * k, 12))
            stroke(self._round(0, 0.040, 0.066, 30 + 120 * k, 90 + 120 * k, 8))
        stroke([(-0.150, -0.150), (0.150, -0.150)], 0.0016)
        stroke([(-0.150, 0.040), (-0.150, -0.165)], 0.0016)
        stroke([(0.150, 0.040), (0.150, -0.165)], 0.0016)

    def _card(self, stroke):
        stroke(
            [
                (-0.170, -0.050),
                (0.170, -0.050),
                (0.170, 0.110),
                (-0.150, 0.110),
                (-0.170, 0.090),
                (-0.170, -0.050),
            ]
        )
        for column in range(20):
            row = int(self.rng.integers(0, 9))
            x, z = -0.155 + column * 0.0162, 0.088 - row * 0.015
            stroke([(x, z), (x, z - 0.0095)], 0.0060)
        for k in range(3):
            stroke([(-0.170, -0.090 - k * 0.026), (0.170 - k * 0.07, -0.090 - k * 0.026)], 0.0016)

    def _gate(self, stroke):
        for side in (-1, 1):
            x = side * 0.080
            stroke(self._round(x, 0.010, 0.040))
            stroke([(x - 0.022, 0.024), (x + 0.022, 0.024)])
            stroke([(x, 0.024), (x, 0.150)])
            stroke([(x - 0.020, 0.004), (x + 0.020, 0.004)], 0.0020)
            stroke([(x - 0.020, -0.014), (x, -0.004), (x + 0.020, -0.014)])
            stroke([(x, -0.030), (x, -0.120)])
            zig = [
                (x + (0.010 if k % 2 else -0.010) * (0 < k < 7), 0.080 + k * 0.008)
                for k in range(8)
            ]
            stroke(zig)
            stroke(
                [(x, 0.052), (-x * 0.42, 0.052), (-x * 0.42, 0.004), (-x + side * 0.040, 0.004)],
                0.0020,
            )
        stroke([(-0.150, 0.150), (0.150, 0.150)])
        stroke([(-0.150, -0.120), (0.150, -0.120)])

    # -- what somebody left -----------------------------------------------------

    def covered(self):
        """Something waiting for its room, under a sheet to the floor."""
        import numpy as np
        from shapes import _mesh, add, smooth

        x, y = SHEET
        rows, around = 60, 150
        verts, faces = [], []
        for j in range(rows + 1):
            t = j / rows
            for k in range(around):
                a = 2 * math.pi * k / around
                c, s = math.cos(a), math.sin(a)
                # Square at the shoulders, with something tall on one side.
                box_ = (abs(c / 0.46) ** 5 + abs(s / 0.36) ** 5) ** (-1 / 5)
                over = min(t / 0.26, 1.0)
                horn = math.exp(-(((a - 2.4 + math.pi) % (2 * math.pi) - math.pi) ** 2) / 0.9)
                peak = 1.30 + 0.20 * over**1.5 * (horn - 0.4)
                down = max(t - 0.26, 0.0) / 0.74
                r = box_ * math.sin(over * math.pi / 2) ** 0.75
                fold = (
                    math.sin(a * 11 + 1.1)
                    + 0.6 * math.sin(a * 17 + 0.4)
                    + 0.5 * math.sin(a * 7 + 2.0)
                )
                r += 0.030 * down**0.8 * fold + 0.090 * down**1.6
                up = peak - 0.050 * over**3 - (peak - 0.050) * down
                up -= 0.045 * math.sin(math.pi * over) * (0.5 + 0.5 * math.sin(3 * a))
                verts.append(at(x + r * c, y + r * s, max(up, 0.004 + 0.004 * (fold > 0))))
        for j in range(rows):
            for k in range(around):
                n = (k + 1) % around
                faces.append(
                    (j * around + k, (j + 1) * around + k, (j + 1) * around + n, j * around + n)
                )
        mesh = smooth(_mesh("sheet", verts, faces), 80)
        add("sheet", mesh, self.mat("sheet"))
        # A rope round it, for the draught not to take it off.
        ring = []
        for a in np.linspace(0, 2 * math.pi, 49):
            c, s = math.cos(a), math.sin(a)
            box_ = (abs(c / 0.46) ** 5 + abs(s / 0.36) ** 5) ** (-1 / 5) + 0.040
            ring.append((x + box_ * c, y + box_ * s, 0.72 + 0.015 * math.sin(2 * a)))
        self.line(ring, 0.0060, "oak", 4)

    def tools(self):
        """By the lifted tile, what the electrician hasn't come back for."""
        x, y = TOOLS
        self.put((0.42, 0.20, 0.17), x, y, 0.0, "red tin", 0.010, (0, 0, 0.4))
        self.put((0.43, 0.21, 0.020), x, y, 0.170, "red tin", 0.006, (0, 0, 0.4))
        c, s = math.cos(0.4), math.sin(0.4)
        bow = [(-0.10, 0.19), (-0.10, 0.245), (0.0, 0.258), (0.10, 0.245), (0.10, 0.19)]
        self.line([(x + px * c, y + px * s, z) for px, z in bow], 0.0085, "iron", 6)
        # A coil of cable, and its end on its way to the hole.
        cx, cy, points = x - 0.52, y - 0.10, []
        for k in range(64):
            b = k * math.pi / 8
            r = 0.150 + 0.010 * math.sin(k * 1.7)
            points.append(
                (cx + r * math.cos(b), cy + r * math.sin(b), 0.012 + 0.0075 * (k // 16) * 1.4)
            )
        points += [(cx - 0.05, cy - 0.30, 0.012), (15.95, 34.05, 0.012), (15.72, 33.88, 0.010)]
        self.line(points, 0.0085, "cable", 4)

    def leaves(self):
        """The skylight doesn't shut well, and it is December."""
        from shapes import _mesh, add, smooth

        for name, count in (("leaf", 46), ("other leaf", 38)):
            verts, faces = [], []
            for _k in range(count):
                # Mostly under where they come in, and along the edge of the water.
                if self.rng.random() < 0.6:
                    x, y = 24.6 + self.rng.normal(0, 1.1), 11.75 + self.rng.normal(0, 0.45)
                else:
                    x, y = (
                        self.rng.uniform(14.6, 26.8),
                        self.rng.choice((11.9, 24.1)) + self.rng.normal(0, 0.22),
                    )
                if not 12.3 < x < 27.7 or 12.36 < y < 23.64 or not 10.3 < y < 25.7:
                    continue
                turn, long = self.rng.uniform(0, 2 * math.pi), self.rng.uniform(0.028, 0.055)
                c, s, curl = math.cos(turn), math.sin(turn), self.rng.uniform(0.2, 0.9)
                base = len(verts)
                for i in range(5):
                    t = i / 4 - 0.5
                    wide = long * 0.42 * math.cos(t * 2.9) ** 0.8 + 0.001
                    for side in (-1, 0, 1):
                        px, py = t * 2 * long, side * wide
                        up = 0.003 + long * curl * (t * t * 1.6 + 0.30 * abs(side))
                        verts.append(at(x + px * c - py * s, y + px * s + py * c, up))
                for i in range(4):
                    for j in range(2):
                        p = base + i * 3 + j
                        faces += [(p, p + 1, p + 4, p + 3), (p + 3, p + 4, p + 1, p)]
            add(name, smooth(_mesh(name, verts, faces), 70), self.mat(name))


def footprints():
    """What of all this one bumps into, as `plan.footprints` says it: each
    stretch of the rope by itself, or it would count as a wall."""
    found = [("rope", x - 0.10, y0, x + 0.10, y1) for (x, y0), (_, y1) in zip(ROPE, ROPE[1:])]
    for (x, y), axis in BENCHES:
        wide, deep = (0.76, 0.21) if axis == "x" else (0.21, 0.76)
        found.append(("bench", x - wide, y - deep, x + wide, y + deep))
    x, y = SHEET
    found.append(("sheet", x - 0.56, y - 0.46, x + 0.56, y + 0.46))
    x, y = TOOLS
    found.append(("tools", x - 0.24, y - 0.18, x + 0.24, y + 0.18))
    return found


def check():
    """How far each thing on the floor is from the guard's way and from the rest."""
    from walk import Way

    way = Way()
    spots = [way.spot(far * 0.05) for far in range(int(way.far[-1] / 0.05))]
    found = [("rope post", spot, 0.15) for spot in ROPE]
    found += [
        ("bench", (x + off, y), 0.22) for (x, y), _axis in BENCHES for off in (-0.75, 0, 0.75)
    ]
    found += [
        ("sheet", SHEET, 0.62),
        ("tools", TOOLS, 0.30),
        ("coil", (TOOLS[0] - 0.52, TOOLS[1] - 0.10), 0.18),
    ]
    wrong = 0
    for name, (x, y), reach in found:
        near = min(math.hypot(px - x, py - y) for px, py in spots) - reach
        other, whose = plan.clearance(x, y)
        bad = near < 0.60 or other < reach * 0.9
        wrong += bad
        print(
            f"  {name}: {near:.2f} m from the way, {other - reach:.2f} from the {whose}{'  <--' if bad else ''}"
        )
    return wrong


if __name__ == "__main__":
    sys.exit(check())
