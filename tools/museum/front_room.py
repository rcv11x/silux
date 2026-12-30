"""The way in of the great museum, in Blender: what its faces are made of, its words, what of the
old museum goes in it as it is, and its lights. What it is like is in `front.py`;
`room_to_engine.py` takes it to the engine and `room_picture.py` draws it.

What lights it from the rooms beside it isn't there yet: `around` puts something as big in their
place, and in that of the desk, that comes from the museum as it is now.
"""

import math

import details
import front
import great
import hall_room
import ordinary
from mathutils import Matrix, Vector
from pieces import heater
from pieces.desk import SHADE, WARM, WATTS
from pieces.heater import MIDDLE, RED
from pieces.parts import Facing
from pieces.traces import Traces
from placed import Placed
from plan import at
from shapes import box, emission, lamp, material, text

MOONLIT = True
HERE = Placed()
UP = math.pi / 2
# As `grey_museum.py` has them: the desk, the heater and how it is turned, and what they give.
DESK, HEATER, HEATER_TURN, HEAT = (3.2, 3.2), (1.62, 2.60), 49, 6.0
# Where it is plugged in now, on the wall of the street: with a flex of its own, that the one of
# the old office ends before the wall.
HEATER_PLUG = (0.0, 3.30)
# What the last case gives, and each lantern of the courtyard.
HEART, ORANGE, LANTERN = 38.0, (1.0, 0.40, 0.12), 3.0
# The lamp over the poster of the passage, that nobody turns off; and the one of the counter,
# that somebody should have.
PICTURE, COUNTER = 13.0, 7.0
# The one over the list of the rooms, and each of the two bulbs that are left on over the settee.
LIST, NIGHT, CUP = 15.0, 8.0, 26.0
# The tubes of the lavatories, seen through their door.
TUBE, WHITE = 22.0, (0.86, 1.00, 0.90)
# Where a shadow has an edge that the corners have to tell: the moon on the boards, and the
# lamp of the desk on the paint.
FINE = {
    **{f"front board {n}": 0.060 for n in range(3)},
    "front paint": 0.085,
    "front lime": 0.110,
    "front leather": 0.050,
    # As the museum has its own walnut and its own plaster, and by what stands on them, less.
    "hall walnut": 0.120,
    "hall burr": 0.120,
    "hall plaster": 0.100,
    "front skirting": 0.120,
    "hall shutter": 0.150,
    # What is under the floors is only there for nobody to see through them.
    "front bed": 4.0,
    "front inside": 0.300,
}
VIEWS = {
    "street": ((17.0, 0.95, 1.62), (19.7, 12.0, 1.55), 20),
    "west": ((14.2, 2.7, 1.62), (6.6, 5.1, 1.15), 20),
    "east": ((9.2, 6.6, 1.62), (19.5, 1.9, 1.10), 20),
    "settee": ((12.7, 2.7, 1.45), (10.75, 4.05, 0.65), 32),
    "buttons": ((11.75, 3.35, 1.10), (10.95, 3.90, 0.78), 50),
    "lockers": ((7.95, 4.55, 1.50), (6.30, 4.95, 0.95), 30),
    "locker": ((7.25, 5.10, 1.30), (6.28, 4.90, 0.66), 40),
    "book": ((8.72, 6.95, 1.62), (8.72, 7.62, 1.00), 32),
    "enter": ((4.50, 5.60, 1.62), (3.2, 1.2, 1.20), 20),
    "notes": ((2.70, 4.55, 1.55), (2.66, 5.40, 1.50), 40),
    "coffee": ((1.55, 1.25, 1.58), (1.10, 0.15, 0.98), 32),
    "stand": ((3.75, 1.35, 1.55), (5.15, 1.02, 1.22), 28),
    "collar": ((4.35, 1.25, 1.62), (5.05, 1.02, 1.55), 42),
    "shop": ((20.0, 3.6, 1.62), (20.0, 0.4, 1.35), 22),
    "medal": ((18.6, 2.9, 1.62), (20.0, 4.9, 0.0), 24),
    "list": ((7.35, 6.30, 1.68), (7.02, 8.0, 1.84), 32),
    "coats": ((8.4, 4.9, 1.60), (7.6, 1.6, 1.25), 26),
    "counter": ((15.0, 4.1, 1.60), (15.4, 6.4, 1.00), 32),
    "hatch": ((8.1, 2.4, 1.60), (5.7, 3.4, 1.50), 30),
    "office": ((4.75, 4.15, 1.62), (1.0, 1.9, 0.95), 18),
    "desk": ((2.6, 0.95, 1.62), (3.1, 4.4, 1.15), 20),
    "cup": ((4.05, 2.55, 1.38), (3.44, 3.27, 0.92), 45),
    "window": ((2.05, 4.05, 1.62), (0.0, 4.20, 1.52), 28),
    "clock": ((15.2, 4.2, 1.75), (15.4, 8.0, 3.00), 45),
    "beam": ((13.4, 2.9, 1.62), (6.4, 3.3, 1.50), 26),
    "keys": ((1.75, 4.30, 1.62), (1.52, 5.40, 1.60), 38),
    "drawers": ((1.55, 4.15, 1.45), (0.62, 5.05, 0.70), 32),
    "passage": ((8.8, 5.9, 1.62), (3.6, 7.2, 1.45), 22),
    "poster": ((2.6, 6.80, 1.62), (0.0, 6.86, 1.66), 30),
    "plate": ((7.0, 5.10, 1.95), (5.9, 4.90, 2.08), 45),
    # And of the lavatories, that are seen from here and are of the same visit.
    "lavatories": ((19.6, 3.0, 1.62), (23.6, 2.2, 1.25), 28),
    "mirror": ((24.9, 1.75, 1.62), (25.0, 0.32, 1.55), 22),
    "stalls": ((22.9, 1.35, 1.62), (25.6, 3.9, 1.05), 20),
    "basin": ((25.23, 1.45, 1.40), (25.05, 0.46, 0.86), 38),
    "bowl": ((24.95, 2.45, 1.58), (25.10, 4.25, 0.80), 24),
    "end": ((23.2, 2.4, 1.62), (27.8, 1.4, 1.20), 20),
}


def materials():
    plain = lambda name, colour, rough, metal=0.0: material(f"front {name}", colour, rough, metal)  # noqa: E731
    made = [
        plain("enamel", (0.012, 0.038, 0.150), 0.16),
        plain("steel", (0.118, 0.142, 0.124), 0.38),
        plain("green", (0.082, 0.124, 0.100), 0.34),
        plain("inside", (0.024, 0.026, 0.025), 0.70),
        plain("bed", (0.012, 0.011, 0.010), 0.95),
        plain("rubber", (0.360, 0.060, 0.022), 0.55),
        plain("leather", (0.112, 0.017, 0.012), 0.36),
        plain("earth", (0.034, 0.022, 0.014), 0.95),
        plain("leaf", (0.014, 0.050, 0.016), 0.36),
        plain("dry leaf", (0.200, 0.120, 0.045), 0.80),
        plain("felt", (0.011, 0.011, 0.012), 0.95),
        plain("dim", (0.480, 0.440, 0.340), 0.40),
        plain("lime", (0.420, 0.385, 0.300), 0.90),
        plain("paint", (0.034, 0.066, 0.053), 0.40),
        plain("skirting", (0.046, 0.026, 0.015), 0.34),
        plain("board 0", (0.170, 0.096, 0.046), 0.48),
        plain("board 1", (0.142, 0.077, 0.036), 0.50),
        plain("board 2", (0.194, 0.113, 0.056), 0.46),
        plain("blind", (0.420, 0.395, 0.320), 0.42),
        plain("manila", (0.430, 0.300, 0.150), 0.88),
        plain("raincoat", (0.052, 0.058, 0.044), 0.62),
        plain("green cloth", (0.010, 0.052, 0.040), 0.85),
        emission("front tube", WARM, 6.0),
        emission("front glow", WARM, 1.5),
    ]
    return {mat.name: mat for mat in made}


class Board(details.Details):
    """What the guards tell one another, on the wall of their office; and its sockets, that of the
    heater and the one that is free."""

    SOCKETS = ((HEATER_PLUG, "+x", "heater", 10), ((3.62, front.OFFICE[3]), "-y", False, 1))

    def __init__(self, where, facing):
        import numpy as np

        self.mats = {f"detail {name}": mat for name, mat in details.materials().items()}
        self.mats["walnut"] = material("office wood", (0.105, 0.046, 0.018), 0.26)
        self.mats["brass"] = material("hall brass", (0.620, 0.420, 0.160), 0.20, 1.0)
        self.rng = np.random.default_rng(1225)
        self.sockets()
        self.moved = where, facing
        self.board()

    def frame(self, where, facing):
        """The board has a place of its own in the old museum: here it is this one."""
        return super().frame(*getattr(self, "moved", (where, facing)))


def build():
    made, mats = front.Front(), hall_room.materials() | materials()
    heap = made.heap
    HERE.put(heap, mats, 34)
    for hand, middle, speed in made.turning:
        # Going since long before one came in.
        for one in HERE.put(hand, mats, 34):
            one["spin"] = [*HERE(*middle), *(HERE.turn @ Vector((0.0, 1.0, 0.0))), speed, -100.0]
    for words, size, place, turn, mat, *align in made.words:
        said = text("front words", words, size, mats[mat], HERE(*place), turn, size * 0.012)
        if align:
            said.data.align_x = align[0]
    for what, x, y, z in heap.lights:
        if what == "picture":
            # Under its shade: it looks down, and a little at what it is for.
            glow = lamp("AREA", "picture lamp", PICTURE, WARM, HERE(x, y, z), shape="RECTANGLE", size=0.030, size_y=0.54)  # fmt: skip
            glow.rotation_euler = (0, math.radians(24), 0)
            continue
        if what == "list":
            glow = lamp("AREA", "list lamp", LIST, WARM, HERE(x, y, z), shape="RECTANGLE", size=0.030, size_y=0.82)  # fmt: skip
            glow.rotation_euler = (0, math.radians(24), -UP)
            continue
        if what == "night":
            lamp("POINT", "night lamp", NIGHT, WARM, HERE(x, y, z), shadow_soft_size=0.035)
            continue
        if what == "cup":
            # Down, and a little to every side: it is what the office is seen by from its door.
            lamp("SPOT", "coffee lamp", CUP, WARM, HERE(x, y, z), spot_size=2.5, spot_blend=0.8, shadow_soft_size=0.028)  # fmt: skip
            continue
        if what == "desk":
            lamp("AREA", "counter lamp", COUNTER, WARM, HERE(x, y, z), shape="RECTANGLE", size=0.21, size_y=0.080)  # fmt: skip
            continue
        # The S gives what it gives from in front of it and from behind.
        lamp("POINT", "shop s", hall_room.SHOP, hall_room.NEON, HERE(x, y, z), shadow_soft_size=0.12)  # fmt: skip
    a, b = great.STREET[2:4]
    for name, much, colour, high, lean in (
        ("street lamp", hall_room.DOOR, hall_room.STREET, 2.6, 62),
        ("night sky", hall_room.SKY, hall_room.MOON, 1.9, 84),
    ):
        glow = lamp("AREA", name, much, colour, HERE((a + b) / 2, -0.55, high), shape="RECTANGLE", size=b - a, size_y=0.9)  # fmt: skip
        glow.rotation_euler = (math.radians(lean), 0, 0)
    # What the museum already had, and is as good here: the visitors' book by the list of the
    # rooms, what puts out a fire by the way to the courtyard, and what the guards live on.
    homely = ordinary.homely()
    book = at(8.72, 7.62)
    with Facing(book, math.radians(8)):
        Traces().book(book)
    ordinary.extinguisher(17.62, front.WIDE, 0.0, ordinary.materials())
    ordinary.coffee(1.10, 0.0, math.pi, homely)
    Board((2.86, front.OFFICE[3]), "-y")
    foot, turn = at(*HEATER), math.radians(HEATER_TURN)
    end = Vector(at(HEATER_PLUG[0] + 0.049, HEATER_PLUG[1], 0.285)) - Vector(foot)
    with Facing(foot, turn):
        heater.flex(heater.materials(), foot, Vector(foot) + Matrix.Rotation(-turn, 3, "Z") @ end)


def around():
    """What is beside it, as it is to the light: the courtyard with its case, its moon and its
    lanterns, the lavatories, the valves in the dark; and in the office, what is on its floor."""
    wall = material("around wall", (0.30, 0.27, 0.22), 0.9)
    floor = material("around floor", (0.20, 0.19, 0.17), 0.5)
    wood = material("around wood", (0.10, 0.05, 0.02), 0.4)
    thick = 0.3

    def put(mat, low, up):
        size = [q - p for p, q in zip(low, up)]
        made = box("around", size, at((low[0] + up[0]) / 2, (low[1] + up[1]) / 2, low[2]), mat, 0.0)
        made["around"] = 1

    def shell(room, sky=None, but=()):
        """The outside of a room: its floor, its walls but those that this one already has, and
        its roof, with the hole of a skylight."""
        x0, y0, x1, y1, high = great.ROOMS[room]
        put(floor, (x0 - 0.3, y0 - 0.2, -thick), (x1 + 0.3, y1, -0.020))
        sides = {
            "west": ((x0 - thick, y0, 0.0), (x0, y1, high)), "east": ((x1, y0, 0.0), (x1 + thick, y1, high)),
            "south": ((x0, y0 - thick, 0.0), (x1, y0, high)), "north": ((x0, y1, 0.0), (x1, y1 + thick, high)),
        }  # fmt: skip
        for side, (low, up) in sides.items():
            if side not in but:
                put(wall, low, up)
        if not sky:
            put(wall, (x0 - thick, y0 - thick, high), (x1 + thick, y1 + thick, high + thick))
            return
        a, b, c, d = sky
        for low, up in (((x0, y0), (x1, b)), ((x0, d), (x1, y1)), ((x0, b), (a, d)), ((c, b), (x1, d))):  # fmt: skip
            put(wall, (*low, high), (*up, high + thick))

    # What there is inside of its own walls, over its ceilings and under its floors: each is a
    # sheet and nothing more, and by the corners where two of them meet the moon came in.
    for axis, across, start, end, high, holes in great.WALLS:
        pieces, here = [], start
        for a, b, sill, head in sorted(holes):
            pieces += [
                (here, a, -0.3, high),
                (a, b, -0.3, sill - 0.045),
                (a, b, head + 0.045, high),
            ]
            here = b
        half = great.THICK / 2 - 0.015
        for a, b, low, top in [*pieces, (here, end, -0.3, high)]:
            x0, y0, x1, y1 = (a, across - half, b, across + half) if axis == "x" else (across - half, a, across + half, b)  # fmt: skip
            if x0 < front.RIGHT + 0.2 and y0 < front.WIDE + 0.1 and b - a > 0.02 and top - low > 0.02:  # fmt: skip
                put(wall, (x0, y0, low), (min(x1, 22.48), min(y1, 8.24), top))
    put(wall, (front.LEFT - 0.12, -0.24, front.HIGH + 0.015), (22.48, 8.24, front.HIGH + 0.30))
    put(wall, (-0.24, -0.24, front.PASS_HIGH + 0.015), (front.LEFT - 0.12, 8.24, front.PASS_HIGH + 0.30))  # fmt: skip
    put(floor, (-0.24, -0.24, -0.50), (22.48, 8.24, -0.035))

    # Its south wall is what is over the ways out of here: over the roof of the hall there is one.
    shell("courtyard", (13.04, 11.04, 26.96, 24.96), ("south",))
    x0, y0, x1, _y1, high = great.ROOMS["courtyard"]
    a, b, top = great.COURTYARD[2:]
    for low, up in (((x0, y0 - 0.10, 0.0), (a, y0, high)), ((b, y0 - 0.10, 0.0), (x1, y0, high)), ((a, y0 - 0.10, top), (b, y0, high))):  # fmt: skip
        put(wall, low, up)
    # The gallery that goes round it, up to where its columns are.
    for low, up in (((x0, y0), (x1, 11.04)), ((x0, 24.96), (x1, 27.76)), ((x0, 11.04), (13.04, 24.96)), ((26.96, 11.04), (x1, 24.96))):  # fmt: skip
        put(wall, (*low, 4.30), (*up, 4.52))
    x, y = great.LAST_CASE
    put(floor, (x - 3.62, y - 3.62, 0.0), (x + 3.62, y + 3.62, 0.40))
    put(floor, (x - 0.9, y - 0.9, 0.40), (x + 0.9, y + 0.9, 1.535))
    lamp("POINT", "heart", HEART, ORANGE, at(x, y, 2.6), shadow_soft_size=0.30)
    for px in (12.6, 17.4, 22.6, 27.4):
        for py in (8.45, 27.55):
            lamp("POINT", "lantern", LANTERN, WARM, at(px, py, 2.60), shadow_soft_size=0.065)
    shell("valves", None, ("south",))
    c, d, top = great.VALVES[2:]
    x0, y0, x1, _y1, high = great.ROOMS["valves"]
    for low, up in (((x0, y0 - 0.10, 0.0), (c, y0, high)), ((d, y0 - 0.10, 0.0), (x1, y0, high)), ((c, y0 - 0.10, top), (d, y0, high))):  # fmt: skip
        put(wall, low, up)
    shell("baths", None, ("west",))
    lamp("AREA", "around tube", TUBE, WHITE, at(25.0, 1.6, 2.6), shape="RECTANGLE", size=1.18, size_y=0.05)  # fmt: skip
    # The desk with its lamp, the chair and the heater, for their shades to be on the boards.
    x, y = DESK
    put(wood, (x - 0.80, y - 0.40, 0.72), (x + 0.80, y + 0.40, 0.75))
    for side in (-1, 1):
        put(wood, (x + side * 0.56 - 0.20, y - 0.36, 0.0), (x + side * 0.56 + 0.20, y + 0.36, 0.72))
    put(wood, (x - 0.32, y + 0.06, 0.75), (x + 0.24, y + 0.32, 1.08))
    bulb = at(x + SHADE[0], y + SHADE[1], 0.75 + SHADE[2])
    lamp("POINT", "around lamp", WATTS * 0.35, WARM, bulb, shadow_soft_size=0.10)
    shine = lamp("SPOT", "around lamp", WATTS * 2.2, WARM, bulb, spot_size=1.9, spot_blend=0.7, shadow_soft_size=0.03)  # fmt: skip
    shine.rotation_euler = (0.30, 0.25, 0)
    put(wood, (2.29, 1.55, 0.42), (2.79, 2.05, 0.48))
    put(wood, (2.36, 1.55, 0.48), (2.72, 1.60, 0.92))
    x, y = HEATER
    put(floor, (x - 0.17, y - 0.06, 0.02), (x + 0.17, y + 0.10, 0.34))
    turn = math.radians(HEATER_TURN)
    way = math.sin(turn), -math.cos(turn)
    glow = lamp("AREA", "around heater", HEAT, RED, at(x + way[0] * 0.20, y + way[1] * 0.20, MIDDLE), shape="DISK", size=0.26)  # fmt: skip
    glow.rotation_euler = (UP * 0.86, 0, turn)
