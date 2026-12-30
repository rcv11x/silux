"""What an old museum has at night besides what it shows: ropes before the great
machine, lamps that are off, pipes, a clock, a board with papers, benches, the
keys the guard's clock is wound with in each room, something under a sheet, and
the leaves that come in by the skylight.

All of it out of the guard's way: `python3 tools/museum/details.py` checks it.
"""

import math
import sys

import plan
from pieces.hand import Hand
from plan import at

THICK = plan.THICK
# Who left each note on the guards' board, by how it begins, as each of them writes.
NOTES = {
    "¿Quién tiene": Hand(0.0084, 0.26, 1.16, 0.06, shakes=0.022, climbs=0.03, pen=0.00042),
    "No dar de": Hand(0.0082, 0.02, 0.92, 0.10, False, 0.020, pen=0.00048),
    "Vendo bicicleta.": Hand(0.0088, 0.48, 1.02, shakes=0.024, climbs=0.02, pen=0.00044),
    "Comprar:": Hand(0.0080, 0.16, 1.00, shakes=0.045, pen=0.00050),
}
# The posts of the rope, across the great machine, and where each other thing is.
ROPE = [(2.20, y) for y in (12.70, 14.55, 16.40, 18.25, 20.10)]
# Benches: their middle, and along which axis.
BENCHES = (((18.00, 10.66), "x"), ((20.10, 10.66), "x"), ((15.40, 28.46), "x"))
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
        # Somebody polishes them every Monday: what they show has edges.
        "post": material("rope post", (0.56, 0.385, 0.160), 0.11, 1.0),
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
        # Gilt, and not bare: a metal by itself is black where there is only night to reflect.
        # And paler than the wall, or they aren't read from afar.
        "gilt": material("gilt letters", (0.860, 0.640, 0.300), 0.42, 0.0),
        "cable": material("old cable", (0.018, 0.016, 0.015), 0.60),
        "oak": material("bench wood", (0.150, 0.082, 0.040), 0.42),
        "iron": material("cast iron", (0.024, 0.024, 0.025), 0.46, 0.3),
        "sheet": material("dust sheet", (0.47, 0.455, 0.41), 0.95),
        "cork": material("board cork", (0.190, 0.105, 0.050), 0.92),
        "cork dark": material("cork dark", (0.098, 0.048, 0.022), 0.95),
        "cork pale": material("cork pale", (0.285, 0.172, 0.088), 0.92),
        "yellow note": material("yellow note", (0.560, 0.470, 0.150), 0.85),
        "sky": material("postcard sky", (0.150, 0.330, 0.560), 0.35),
        "sea": material("postcard sea", (0.020, 0.130, 0.270), 0.35),
        "sand": material("postcard sand", (0.520, 0.380, 0.200), 0.35),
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
        # On paper no ink shines, or the torch would wash out what it says.
        "pen": material("pen ink", (0.010, 0.018, 0.090), 0.95),
        "typed": material("board ink", (0.010, 0.010, 0.011), 0.95),
        "tin": material("bare tin", (0.46, 0.46, 0.45), 0.32, 0.9),
        "grip": material("tool grip", (0.330, 0.150, 0.012), 0.45),
        "tape": material("yellow tape", (0.46, 0.36, 0.06), 0.55),
    }


class Details:
    # The sockets: where each is, which way it looks and whether something is plugged in.
    SOCKETS = (
        ((3.95, THICK / 2), "+y", True, 1), ((8.02, 8.0 - THICK / 2), "-y", True, 2),
        ((10.0 - THICK / 2, 18.75), "-x", True, 3), ((THICK / 2, 23.4), "+x", False, 4),
        ((3.4, 28.0 + THICK / 2), "+y", False, 5), ((24.35, 28.0 + THICK / 2), "+y", True, 6),
        ((28.0 - THICK / 2, 29.35), "-x", True, 7), ((12.0 + THICK / 2, 24.2), "+x", False, 8),
        ((25.0, 26.0 - THICK / 2), "-y", False, 9), (plan.HEATER_PLUG, "+x", "heater", 10),
    )  # fmt: skip

    def __init__(self, museum):
        import numpy as np

        self.mats = museum.mats | {f"detail {name}": mat for name, mat in materials().items()}
        self.rng = np.random.default_rng(1225)
        self.ropes()
        self.lamps(museum)
        self.pipes()
        self.sockets()
        self.years()
        self.clock()
        self.board()
        self.locker()
        for where, facing, number in KEYS:
            self.key(where, facing, number)
        for where, axis in BENCHES:
            self.bench(where, axis)
        self.pictures()
        self.dressed()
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
            (0.0, -0.0105), (0.009, -0.0095), (0.0170, -0.0060), (0.0235, -0.0005), (0.0282, 0.0070),
            (0.0306, 0.0160), (0.0302, 0.0260), (0.0270, 0.0370), (0.0215, 0.0485), (0.0165, 0.0590),
            (0.0138, 0.0700), (0.0130, 0.0820), (0.0130, 0.1200),
        ]  # fmt: skip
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
                (bulb, 0.030, kind, 40),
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
        self.over_the_way(museum, shade)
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

    def over_the_way(self, museum, shade):
        """The one over the way to the courtyard: it is on as the guard comes, burns more
        than it should and bursts, and its shade is left swinging with the cord. Its
        light is the engine's: see `mishaps.rs`, that has where it is and when."""
        from moves import swinging
        from pieces.great_machine import tell

        x, y, up = 20.20, 26.90, 2.42
        nail = (x, y, 4.58)
        made = shade(x, y, up, "swinging bulb")
        track = swinging(museum.tracks, at(*nail), nail[2] - up - 0.06, 66.9, None, (0, 1, 0), 0.6)
        for part in made:
            part["track"] = track
        tell(made[2], (0.0, 9.0, 0.0))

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

    def _in_relief(self, body, size, where, facing, up, thick=0.010):
        """Letters of brass on a wall, a finger away from it for them to have a shadow."""
        on, a = self.frame(where, facing)
        made = self.words(body, size, *on(0, 0.012, up), (math.pi / 2, 0, a), "gilt")
        made.data = made.data.copy()
        made.data.resolution_u, made.data.bevel_resolution = 14, 1
        made.data.extrude, made.data.bevel_depth = thick / 2, 0.0012
        made.data.space_character = 1.06
        return made

    def years(self):
        """A line of brass round the courtyard, from one case to the next, with the year of
        each over it; and by the way in, what the room of the tapes is called."""
        # Under the chips, that are right behind the S as it is seen from the door.
        side, line = THICK / 2, 1.950
        south, east = 10.0 + side, 28.0 - side
        self.put((east - 13.3, 0.006, 0.012), (east + 13.3) / 2, south + 0.0075, line, "gilt", 0.001)  # fmt: skip
        self.put((0.006, 25.0 - 16.0, 0.012), east - 0.0075, 20.5, line, "gilt", 0.001)
        self.put((0.006, 12.9 - 10.12, 0.012), east - 0.0075, (12.9 + 10.12) / 2, line, "gilt", 0.001)  # fmt: skip
        dot = [(0.0, 0.0), (0.026, 0.0), (0.024, 0.0065), (0.0, 0.0085)]
        for where, facing, year in (
            ((15.8, south), "+y", "1975"),
            ((22.45, south), "+y", "1991"),
            ((24.2, south), "+y", "1997"),
            ((east, 17.6), "-x", "2001"),
            ((east, 21.6), "-x", "2020"),
        ):
            on, a = self.frame(where, facing)
            self.turned(dot, *on(0, 0.006, line + 0.006), "gilt", (math.pi / 2, 0, a), 32)
            # To be read from the other side of the fountain.
            self._in_relief(year, 0.62, where, facing, line + 0.345, 0.016)
        north = (3.35, 37.6 - side)
        self._in_relief("LAS CINTAS", 0.36, north, "-y", 1.98)
        self._in_relief("THE TAPES", 0.185, north, "-y", 1.665, 0.008)

    def sockets(self):
        """Round, of bakelite, with their two holes; the ones that are in use, with their
        plug and as much flex as lies on the floor."""
        for where, facing, used, seed in self.SOCKETS:
            on, a = self.frame(where, facing)
            up, rot = 0.285, (math.pi / 2, 0, a)
            plate = [(0.0, 0.0), (0.0400, 0.0), (0.0405, 0.0050), (0.0370, 0.0125), (0.0235, 0.0140), (0.0225, 0.0062), (0.0, 0.0060)]  # fmt: skip
            self.turned(plate, *on(0, 0.0005, up), "bakelite", rot, 44)
            for off in (-0.0095, 0.0095):
                self.turned([(0.0, 0.0), (0.0027, 0.0), (0.0027, 0.0003), (0.0, 0.0003)], *on(off, 0.0066, up), "black", rot, 14)  # fmt: skip
                self.put((0.0026, 0.0030, 0.0080), *on(off * 0.1, 0.0090, up + off * 2.26 - 0.0040), "tin", 0.0006, (0, 0, a))  # fmt: skip
            self.turned([(0.0, 0.0), (0.0032, 0.0), (0.0026, 0.0012), (0.0, 0.0014)], *on(0, 0.0064, up), "brass", rot, 16)  # fmt: skip
            if not used:
                continue
            plug = [(0.0, 0.0), (0.0205, 0.0), (0.0210, 0.0100), (0.0175, 0.0230), (0.0085, 0.0300), (0.0070, 0.0420), (0.0, 0.0425)]  # fmt: skip
            self.turned(plug, *on(0, 0.0072, up), "bakelite", rot, 36)
            if used == "heater":
                # It comes with its own: see `pieces/heater.py`.
                continue
            bend = 0.05 if seed % 2 else -0.05
            flex = [(0.0, 0.048, up), (0.002, 0.075, up - 0.012), (bend * 0.3, 0.090, up - 0.080), (bend * 0.7, 0.085, 0.080), (bend * 1.2, 0.105, 0.014), (bend * 3.5, 0.150, 0.0055), (bend * 7.0, 0.140, 0.0055), (bend * 10.0, 0.185, 0.0055)]  # fmt: skip
            self.line([on(*point) for point in flex], 0.0040, "cable", 10)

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
        self._cork(on, a, wide, tall, low)
        papers = (
            (-0.330, 1.560, 0.190, 0.265, "RONDAS", ("23:00  La mesa", "00:00  Las válvulas", "01:00  Las cintas", "02:00  El patio", "03:00  Vuelta a", "           empezar", "Llave en cada reloj")),
            (-0.105, 1.600, 0.150, 0.210, "AVISO", ("La lámpara del", "pasillo parpadea.", "No es un", "fantasma. Es", "la lámpara.")),
            (0.115, 1.560, 0.210, 0.150, "TURNOS", ("Lunes a jueves · Nico", "Viernes · Marga", "Festivos · quien pierda", "a las cartas")),
            (0.350, 1.520, 0.160, 0.225, "DICIEMBRE", ()),
            (-0.300, 1.345, 0.130, 0.095, "", ("¿Quién tiene", "la llave 4?")),
            (0.050, 1.360, 0.120, 0.170, "", ("No dar de", "comer al", "ratón de", "la vitrina", "26")),
            (0.250, 1.325, 0.200, 0.110, "", ("Vendo bicicleta.", "Tel. 74589")),
        )  # fmt: skip
        for px, mid, w, h, head, lines in papers:
            lean, low_ = float(self.rng.normal(0, 0.035)), mid - h / 2
            self.put((w, 0.0010, h), *on(px, 0.0150, low_), "mount", 0.0, (0, lean, a))
            self.put(
                (0.010, 0.006, 0.010), *on(px, 0.0180, mid + h / 2 - 0.018), "pin", 0.003, (0, 0, a)
            )
            if head:
                self.words(head, 0.020, *on(px, 0.0160, mid + h / 2 - 0.040), (math.pi / 2, 0, a), "typed", 0.0002)  # fmt: skip
            size = 0.0135 if head else 0.0165
            for k, line in enumerate(lines):
                under = 0.070 if head else 0.044
                if not head:
                    # What has no title nobody typed: each note in the hand of whoever left it.
                    whose = NOTES[lines[0]]
                    self.by_hand(line, whose, on, px - w * 0.42, mid + h / 2 - under - k * size * 1.55, lean)  # fmt: skip
                    continue
                says = self.words(line, size, *on(px - w * 0.42, 0.0160, mid + h / 2 - under - k * size * 1.55),
                                  (math.pi / 2, lean, a), "typed" if head else "pen", 0.0001)  # fmt: skip
                says.data.align_x = "LEFT"
            if head == "DICIEMBRE":
                for k in range(31):
                    # The first of December of 2026 is a Tuesday.
                    column, row = (k + 1) % 7, (k + 1) // 7
                    self.words(str(k + 1), 0.0105, *on(px - 0.060 + column * 0.020, 0.0160, mid + 0.034 - row * 0.022),
                               (math.pi / 2, 0, a), "pin" if column == 6 or k == 24 else "typed")  # fmt: skip

    def _cork(self, on, a, wide, tall, low):
        """The grain of its cork, the holes of all the pins there have been, and what is
        only there because somebody liked it: a postcard and a list."""
        import numpy as np
        from shapes import _mesh, add

        rng = np.random.default_rng(311)
        for mat, many, big in (("cork dark", 900, 0.0042), ("cork pale", 700, 0.0036), ("black", 130, 0.0011)):  # fmt: skip
            verts, faces = [], []
            for _k in range(many):
                x = rng.uniform(-0.47, 0.47) * wide / 0.98
                z = low + rng.uniform(0.02, 0.98) * tall
                size, turn = big * rng.uniform(0.45, 1.25), rng.uniform(0, math.pi)
                first = len(verts)
                for n in range(5):
                    b, r = turn + 2 * math.pi * n / 5, size * rng.uniform(0.55, 1.1)
                    verts.append(at(*on(x + r * math.cos(b), 0.01235, z + r * 0.75 * math.sin(b))))
                faces.append(tuple(range(first, first + 5)))
            add("cork", _mesh("cork", verts, faces), self.mat(mat))
        # The postcard: a beach, that has never been seen from here.
        px, low_, w, h, lean = 0.035, 1.752, 0.158, 0.108, 0.05
        rot = (0, lean, a)
        self.put((w, 0.0010, h), *on(px, 0.0150, low_), "mount", 0.0, rot)
        for mat, share, high in (("sky", 0.42, 0.50), ("sea", 0.22, 0.24), ("sand", 0.06, 0.18)):
            self.put((w - 0.012, 0.0004, h * high), *on(px, 0.0158, low_ + h * share), mat, 0.0, rot)  # fmt: skip
        self.turned([(0.0, 0.0), (0.0115, 0.0), (0.0115, 0.0002), (0.0, 0.0002)], *on(px + 0.040, 0.0161, low_ + 0.080), "tape", (math.pi / 2, 0, a), 28)  # fmt: skip
        self.words("RECUERDO DE LA COSTA", 0.0085, *on(px - 0.002, 0.0163, low_ + 0.0155), (math.pi / 2, lean, a), "pen")  # fmt: skip
        self.put((0.010, 0.006, 0.010), *on(px, 0.0180, low_ + h - 0.010), "pin", 0.003, (0, 0, a))
        # The list, of somebody who needs coffee.
        px, low_, w, h = 0.330, 1.672, 0.124, 0.206
        self.put((w, 0.0010, h), *on(px, 0.0150, low_), "yellow note", 0.0, (0, -0.045, a))
        self.put((0.010, 0.006, 0.010), *on(px, 0.0180, low_ + h - 0.016), "pin", 0.003, (0, 0, a))
        for k, line in enumerate(("Comprar:", "– café", "– pilas", "– café", "– bombillas", "– más café")):  # fmt: skip
            self.by_hand(line, NOTES["Comprar:"], on, px - 0.046 + 0.002 * k, low_ + h - 0.046 - k * 0.0255, -0.045)  # fmt: skip

    def by_hand(self, line, whose, on, x, z, lean):
        """A line that somebody wrote, on what hangs on the board: from where it begins, and as
        crooked as its paper."""
        from pieces import hand
        from shapes import tube

        for stroke in hand.written(line, whose):
            way = [at(*on(x + u, 0.0161, z + v - u * math.sin(lean))) for u, v in stroke]
            tube("note ink", way, whose.pen, self.mat("pen"), 4)

    def locker(self):
        """The grey thing by the door is where he hangs his coat, when he does."""
        x, y = 3.10, 7.70 - 0.15
        for side in (-1, 1):
            px = x + side * 0.120
            self.put((0.226, 0.010, 1.72), px, y - 0.005, 0.075, "thing", 0.003)
            for k in range(5):
                for up in (1.60, 0.20):
                    self.put((0.120, 0.004, 0.007), px, y - 0.0115, up + k * 0.021, "iron", 0.0)
            # A border pressed in, its hinges, and the handle with its keyhole.
            for off in (-1, 1):
                self.put(
                    (0.004, 0.0035, 1.24), px + off * 0.082, y - 0.0112, 0.315, "thing", 0.0012
                )
            for up in (0.315, 1.553):
                self.put((0.168, 0.0035, 0.004), px, y - 0.0112, up, "thing", 0.0012)
            for up in (0.20, 0.90, 1.60):
                rod = [(0.0, 0.0), (0.0055, 0.0), (0.0055, 0.060), (0, 0.060)]
                self.turned(rod, px + side * 0.111, y - 0.010, up, "iron", steps=14)
            self.put((0.030, 0.0030, 0.130), px - side * 0.080, y - 0.0105, 0.960, "post", 0.001)
            self.turned([(0, 0), (0.0078, 0), (0.0070, 0.004), (0, 0.004)], px - side * 0.080, y - 0.0115, 0.978, "iron", (math.pi / 2, 0, 0), 20)  # fmt: skip
            self.put((0.0016, 0.0010, 0.007), px - side * 0.080, y - 0.0160, 0.9745, "black", 0.0)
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
            # A bolt through each slat, sunk in it, and a pad under each foot.
            for k in range(5):
                px, py = there(side * 0.60, -0.160 + k * 0.080)
                head = [(0.0, 0.0), (0.0085, 0.0), (0.0075, 0.0016), (0.0, 0.0024)]
                self.turned(head, px, py, 0.4488, "brass", steps=20)
                self.put((0.0125, 0.0016, 0.0005), px, py, 0.4508, "black", 0.0, (0, 0, k * 1.3 + side))  # fmt: skip
            for py in (-0.155, 0.155):
                self.turned([(0.0, 0.0), (0.030, 0.0), (0.028, 0.007), (0.0, 0.007)], *there(side * 0.60, py), 0.0, "black", steps=24)  # fmt: skip
        # The rail that keeps its feet apart, and who gave it.
        self.put((1.20, 0.026, 0.026), *there(0, 0), 0.124, "iron", 0.005, (0, 0, a))
        plate = there(0.0, -0.1945)
        self.put((0.120, 0.0030, 0.020), *plate, 0.4225, "brass", 0.0008, (0, 0, a))
        self.words("PARA MIRAR SIN PRISA", 0.0072, *there(0.0, -0.1964), 0.4325, (math.pi / 2, 0, a))  # fmt: skip

    # -- what hangs -------------------------------------------------------------

    def pictures(self):
        """Drawings of what is in the cases, in white on blue, as they were
        copied then."""
        east = 10.0 - THICK / 2
        for where, facing, up, draw, says in (
            ((east, 9.55), "-x", 1.72, self._valve,
             ("LA VÁLVULA", "THE VALVE", "DENTRO NO HAY AIRE", "THERE IS NO AIR INSIDE", 1)),
            ((2.90, 28.0 - THICK / 2), "-y", 1.90, self._reel,
             ("LA CINTA MAGNÉTICA", "MAGNETIC TAPE", "SE ESCRIBE, SE LEE Y SE BORRA", "WRITTEN, READ AND ERASED", 4)),
            # By what makes them.
            ((2.62, 28.0 + THICK / 2), "+y", 1.72, self._card,
             ("LA TARJETA PERFORADA", "THE PUNCHED CARD", "CADA COLUMNA, UNA LETRA", "ONE LETTER PER COLUMN", 3)),
            ((11.6, 28.0 + THICK / 2), "+y", 1.72, self._gate,
             ("EL BIESTABLE", "THE FLIP-FLOP", "RECUERDA UN SÍ O UN NO", "IT REMEMBERS A YES OR A NO", 7)),
        ):  # fmt: skip
            on, a = self.frame(where, facing)
            # What it is, what to know of it, and which sheet it is of how many.
            title, other, note, told, sheet = says
            for body, size, across, high, bold in (
                (title, 0.0205, 0.0, 0.243, 0.0004),
                (other, 0.0125, 0.0, 0.222, 0.0001),
                (note, 0.0098, -0.078, -0.243, 0.0001),
                (told, 0.0092, -0.078, -0.259, 0.0),
                (f"SLX · HOJA {sheet} DE 12", 0.0098, 0.1175, -0.243, 0.0001),
                (f"SHEET {sheet} OF 12", 0.0092, 0.1175, -0.259, 0.0),
            ):
                spot = on(across, 0.0216, up + 0.015 + high)
                self.words(body, size, *spot, (math.pi / 2, 0, a), "line", bold)
            wide, tall = 0.560, 0.760
            self.put((wide, 0.018, tall), *on(0, 0.009, up - tall / 2), "mount", 0.0, (0, 0, a))
            for side in (-1, 1):
                self.put((0.030, 0.036, tall + 0.030), *on(side * wide / 2, 0.018, up - tall / 2 - 0.015), "walnut", 0.005, (0, 0, a))  # fmt: skip
                self.put((wide - 0.0304, 0.036, 0.030), *on(0, 0.018, up + side * tall / 2 - 0.015), "walnut", 0.005, (0, 0, a))  # fmt: skip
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
        # How long it is, and which corner is missing.
        for x in (-0.170, 0.170):
            stroke([(x, -0.066), (x, -0.104)], 0.0016)
        stroke([(-0.170, -0.094), (0.170, -0.094)], 0.0016)
        for side in (-1, 1):
            stroke([(side * 0.170, -0.094), (side * 0.156, -0.089)], 0.0016)
            stroke([(side * 0.170, -0.094), (side * 0.156, -0.099)], 0.0016)
        stroke(self._round(-0.160, 0.100, 0.026, steps=24), 0.0016)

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

    def dressed(self):
        """What `dressed.py` hangs from the walls of the balcony and of the guards' room."""
        import dressed
        from placed import Placed
        from shapes import material, text

        how = {
            "oak": ((0.120, 0.062, 0.028), 0.34),
            "navy paper": ((0.014, 0.030, 0.085), 0.80),
            "chalk": ((0.560, 0.600, 0.640), 0.85),
            "paper": ((0.560, 0.505, 0.380), 0.85),
            "ink": ((0.022, 0.020, 0.018), 0.70),
            "brass": ((0.600, 0.400, 0.155), 0.26, 1.0),
            "steel": ((0.420, 0.430, 0.440), 0.34, 1.0),
            "dark": ((0.010, 0.010, 0.011), 0.60),
            "iron": ((0.022, 0.023, 0.024), 0.46, 0.3),
            "bakelite": ((0.030, 0.014, 0.008), 0.22),
            "slate": ((0.030, 0.033, 0.037), 0.42),
            "china": ((0.560, 0.540, 0.480), 0.14),
            "pipe": ((0.300, 0.282, 0.235), 0.40),
            "white enamel": ((0.560, 0.550, 0.510), 0.24),
            "green": ((0.012, 0.150, 0.058), 0.36),
            "red": ((0.330, 0.020, 0.014), 0.50),
            "red cloth": ((0.150, 0.016, 0.014), 0.80),
            "green cloth": ((0.018, 0.060, 0.034), 0.80),
            "black cloth": ((0.014, 0.014, 0.016), 0.80),
        }
        mats = {f"dressed {name}": material(f"dressed {name}", *each) for name, each in how.items()}
        for heap, words in (dressed.balcony(), dressed.guard()):
            Placed().put(heap, mats, 40)
            for says, size, place, turn, mat in words:
                text("dressed words", says, size, mats[mat], at(*place), turn, size * 0.012)

    def covered(self):
        """Something waiting for its room, under a sheet with a rope round it, for the draught
        not to take it off."""
        import numpy as np
        import sheeted
        from heap import Heap
        from placed import Placed

        x, y = SHEET
        tied, half = 0.72, (0.440, 0.340)
        heap = Heap()
        net = sheeted.put(heap, "machine", seed=5, each=0.024, times=3, tied=(tied, *half))
        mats = {"sheet": self.mat("sheet"), "covered wood": self.mat("oak")}
        Placed(SHEET).put(heap, mats, 60)
        # The rope, in two strands: over the folds and not into them, with its knot and what
        # was left over.
        points = net.reshape(-1, 3)
        points = points[np.abs(points[:, 2] - tied) < 0.030]
        round_it, out = np.arctan2(points[:, 1], points[:, 0]), np.hypot(points[:, 0], points[:, 1])
        angles, far, ring = np.linspace(0, 2 * math.pi, 121), [], []
        for a in angles[:-1]:
            near = np.abs((round_it - a + math.pi) % (2 * math.pi) - math.pi) < 0.075
            far.append(out[near].max() if near.any() else half[0])
        far = np.maximum(np.array(far), np.convolve(np.tile(far, 3), np.ones(9) / 9, "same")[120:240])  # fmt: skip
        for a, r in zip(angles, [*far, far[0]], strict=True):
            ring.append((x + (r + 0.0045) * math.cos(a), y + (r + 0.0045) * math.sin(a), tied + 0.012 * math.sin(2 * a)))  # fmt: skip
        for turn in (0.0, math.pi):
            strand = [
                (px, py, pz + 0.0026 * math.sin(k * 1.9 + turn))
                for k, (px, py, pz) in enumerate(ring)
            ]
            self.line(strand, 0.0040, "oak", 2)
        a = -1.05
        px, py = x + (far[100] + 0.012) * math.cos(a), y + (far[100] + 0.012) * math.sin(a)
        pz = tied + 0.012 * math.sin(2 * a)
        for k in range(3):
            b = k * 2.1
            loop = [(px + 0.013 * math.cos(q) * math.cos(b), py + 0.013 * math.cos(q) * math.sin(b), pz + 0.012 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 13)]  # fmt: skip
            self.line(loop, 0.0042, "oak", 3)
        for side, long in ((-1, 0.150), (1, 0.105)):
            end = [(px, py, pz), (px + side * 0.018, py - 0.020, pz - 0.030), (px + side * 0.026, py - 0.022, pz - long)]  # fmt: skip
            self.line(end, 0.0042, "oak", 5)

    def tools(self):
        """By the lifted tile, what the electrician hasn't come back for."""
        x, y = TOOLS
        self._toolbox(x, y, 0.4)
        # A coil of cable, and its end on its way to the hole.
        cx, cy, points = x - 0.52, y - 0.10, []
        for k in range(64):
            b = k * math.pi / 8
            r = 0.150 + 0.010 * math.sin(k * 1.7)
            points.append(
                (cx + r * math.cos(b), cy + r * math.sin(b), 0.012 + 0.0075 * (k // 16) * 1.4)
            )
        # Over the edge of the hole, and down among the rest.
        points += [(cx - 0.05, cy - 0.30, 0.012), (15.86, 33.90, 0.010), (15.80, 33.84, 0.008), (15.755, 33.80, -0.030), (15.71, 33.74, -0.130), (15.60, 33.62, -0.150), (15.42, 33.58, -0.156)]  # fmt: skip
        self.line(points, 0.0085, "cable", 4)

    def _toolbox(self, x, y, turn):
        """Of sheet metal, open: its two trays gone up and aside with their lid, and what
        an electrician carries in them."""
        c, s = math.cos(turn), math.sin(turn)

        def there(px, py, z=0.0):
            return x + px * c - py * s, y + px * s + py * c, z

        def put(size, px, py, z, mat, bevel=0.001, rx=0.0, ry=0.0, rz=0.0):
            return self.put(size, *there(px, py, z), mat, bevel, (rx, ry, turn + rz))

        import numpy as np

        # Of its own: the leaves that come after are to fall where they did.
        rng = np.random.default_rng(34)
        long, deep, thin = 0.42, 0.20, 0.0022
        # The box: four sides folded out of a sheet, with a rib pressed along each.
        put((long, deep, thin), 0, 0, 0.004, "red tin", 0.0)
        for side in (-1, 1):
            put((long, thin, 0.120), 0, side * deep / 2, 0.004, "red tin", 0.0008)
            put((thin, deep, 0.120), side * long / 2, 0, 0.004, "red tin", 0.0008)
            put((long + 0.004, 0.0055, 0.0055), 0, side * deep / 2, 0.121, "red tin", 0.0020)
            put((0.0055, deep, 0.0055), side * long / 2, 0, 0.121, "red tin", 0.0020)
            put((long * 0.86, 0.0045, 0.010), 0, side * (deep / 2 + 0.001), 0.058, "red tin", 0.0020)  # fmt: skip
            for end in (-1, 1):
                put((0.022, 0.022, 0.006), side * (long / 2 - 0.02), end * (deep / 2 - 0.02), -0.0015, "iron", 0.002)  # fmt: skip
        # A plate with whose it is, and the hasps that hang.
        put((0.110, 0.0012, 0.030), 0, -deep / 2 - 0.0030, 0.082, "tin", 0.0004)
        self.words("ELECTRICIDAD", 0.0125, *there(0, -deep / 2 - 0.0040, 0.0972), (math.pi / 2, 0, turn))  # fmt: skip
        for px in (-0.135, 0.135):
            put((0.024, 0.003, 0.040), px, -deep / 2 - 0.0035, 0.074, "tin", 0.0010)
            put((0.012, 0.005, 0.012), px, -deep / 2 - 0.0050, 0.066, "tin", 0.0016)
        # Two trays on their arms, gone up and to the sides.
        for side in (-1, 1):
            mid, up = side * (deep / 2 + 0.052), 0.176
            put((long - 0.01, 0.092, thin), 0, mid, up, "red tin", 0.0)
            for edge in (-1, 1):
                put((long - 0.01, thin, 0.040), 0, mid + edge * 0.046, up, "red tin", 0.0006)
                put((thin, 0.092, 0.040), edge * (long / 2 - 0.006), mid, up, "red tin", 0.0006)
                for reach in (0.0, 0.050):
                    # A flat arm from the box to the tray, with a rivet at each end.
                    foot, top = (side * (0.034 + reach), 0.092), (side * (0.114 + reach), 0.194)
                    out = edge * (long / 2 + 0.0034)
                    rise = math.atan2(top[1] - foot[1], top[0] - foot[0])
                    reaches = math.dist(foot, top) + 0.014
                    mid_y, mid_z = (foot[0] + top[0]) / 2, (foot[1] + top[1]) / 2
                    put((0.0022, reaches, 0.0110), out, mid_y + 0.0055 * math.sin(rise), mid_z - 0.0055 * math.cos(rise), "tin", 0.0008, rise)  # fmt: skip
                    head = [(0.0, 0.0), (0.0048, 0.0), (0.0040, 0.0018), (0.0, 0.0024)]
                    for ry, rz in (foot, top):
                        self.turned(head, *there(out + edge * 0.0010, ry, rz), "iron", (0, edge * math.pi / 2, turn), 16)  # fmt: skip
            for k in (-0.10, 0.02, 0.12):
                put((thin, 0.090, 0.036), k, mid, up, "red tin", 0.0)
        # Its handle, laid down on one side.
        self.line([there(-0.12, 0.0, 0.126), there(-0.12, 0.045, 0.150), there(0.0, 0.052, 0.156), there(0.12, 0.045, 0.150), there(0.12, 0.0, 0.126)], 0.0062, "iron", 6)  # fmt: skip
        # In the box: a hammer, pliers and a roll of tape. In the trays, screwdrivers, fuses
        # and what is always loose.
        self._screwdriver(there, (-0.05, -deep / 2 - 0.066, 0.190), 0.10, 0.165, turn)
        self._screwdriver(there, (-0.04, -deep / 2 - 0.038, 0.190), -0.06, 0.140, turn)
        self._screwdriver(there, (0.02, 0.015, 0.060), 0.35, 0.190, turn)
        put((0.022, 0.026, 0.058), -0.13, 0.02, 0.052, "iron", 0.004, 0.0, 0.0, -0.22)
        # Of its head, the face that strikes, and the claw at the other side.
        self.turned([(0.0, 0.0), (0.0125, 0.0), (0.0145, 0.0030), (0.0145, 0.0150), (0.0100, 0.0200), (0.0, 0.0200)], *there(-0.13, 0.02, 0.034), "iron", (0, 0, 0), 24)  # fmt: skip
        for claw in (-0.0065, 0.0065):
            self.line([there(-0.13, 0.02 + claw, 0.106), there(-0.128, 0.02 + claw * 1.3, 0.122), there(-0.118, 0.02 + claw * 1.7, 0.136)], 0.0038, "iron", 5)  # fmt: skip
        grip = [(-0.143, 0.0232, 0.081), (-0.05, 0.0022, 0.073), (0.03, -0.0158, 0.064), (0.10, -0.0310, 0.058)]  # fmt: skip
        self.line([there(*p) for p in grip], 0.0088, "oak", 8)
        self.line([there(*p) for p in grip[2:]], 0.0112, "grip", 4)
        for side in (-1, 1):
            bow = [there(0.07 + 0.012 * side, 0.060, 0.075), there(0.02 + 0.020 * side, 0.052, 0.082), there(-0.05 + 0.012 * side, 0.048, 0.078)]  # fmt: skip
            self.line(bow, 0.0060, "pin", 8)
        ring = [(0.020, 0.0), (0.034, 0.0), (0.034, 0.018), (0.020, 0.018), (0.020, 0.0)]
        self.turned(ring, *there(0.150, 0.030, 0.045), "black", (0.5, 0.2, 0), 32)
        self.turned(ring, *there(0.150, deep / 2 + 0.052, 0.180), "tape", (0, 0, 0), 32)
        for k in range(5):
            spot = there(0.045 + (k % 3) * 0.022, deep / 2 + 0.036 + (k // 3) * 0.026, 0.186)
            fuse = [(0.0, -0.017), (0.0052, -0.017), (0.0052, -0.011), (0.0044, -0.011), (0.0044, 0.011), (0.0052, 0.011), (0.0052, 0.017), (0, 0.017)]  # fmt: skip
            self.turned(fuse, *spot, "white", (math.pi / 2, 0, turn + 0.4 * k), 16)
        for k in range(22):
            px, py = rng.uniform(-0.19, -0.11), deep / 2 + rng.uniform(0.02, 0.085)
            self.turned([(0.0, 0.0), (0.0036, 0.0), (0.0030, 0.0022), (0.0014, 0.0026), (0.0011, 0.013), (0, 0.014)],
                        *there(px, py, 0.1815), "tin", (rng.uniform(1.2, 1.9), 0, rng.uniform(0, 6.3)), 8)  # fmt: skip

    def _screwdriver(self, there, spot, lean, long, turn):
        px, py, z = spot
        a, b = (px, py), (px + long * math.cos(lean), py + long * math.sin(lean))
        # Its blade begins inside the handle, and ends flat.
        near = tuple(p + (q - p) * 0.058 / long for p, q in zip(a, b, strict=True))
        self.line([there(*near, z), there(*b, z)], 0.0028, "tin", 2)
        tip = there(b[0] + 0.003 * math.cos(lean), b[1] + 0.003 * math.sin(lean), z - 0.0006)
        self.put((0.012, 0.0070, 0.0012), *tip, "tin", 0.0003, (0, 0, turn + lean))
        handle = [(0.0, 0.0), (0.0070, 0.001), (0.0098, 0.010), (0.0084, 0.030), (0.0100, 0.052), (0.0062, 0.066), (0, 0.067)]  # fmt: skip
        self.turned(handle, *there(*a, z), "grip", (0, math.pi / 2, turn + lean), 8)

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
    # What sticks out of the locker, and the tape whose door was left open.
    found.append(("locker", 2.86, 7.50, 3.60, 7.90))
    found.append(("open tape", 10.05, 35.57, 12.03, 36.47))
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
