"""The courtyard of the great museum, in Blender: what its faces are made of and its lights. What it
is like is in `yard.py`; `room_to_engine.py` takes it to the engine and `room_picture.py` draws it.

The S with its fountain comes from the museum as it is now: `around` puts something as big in its
place, and the light it gives. And round the courtyard, what the rooms beside it let in.
"""

import math

import front_room
import great
import hall_room
import ordinary
import yard
import yard_things
from mathutils import Vector
from pieces.desk import WARM
from placed import Placed
from plan import at
from shapes import box, emission, lamp, material, text, thin_glass

MOONLIT = True
HERE = Placed()
# What each lantern gives, and the S; and the colour of that one.
LANTERN, HEART, ORANGE = 9.0, 38.0, (1.0, 0.40, 0.12)
# And the lamp over each picture of the gallery.
PICTURE = 8.0
# Where a shadow has an edge that the corners have to tell.
FINE = {
    "yard marble": 0.210,
    "yard grey marble": 0.210,
    "yard plaster": 0.240,
    "yard stone": 0.240,
    "yard black marble": 0.400,
    "yard mortar": 0.600,
    "yard bed": 4.0,
    "yard iron": 1.200,
    "yard brass": 0.600,
    "yard wood": 0.300,
}
VIEWS = {
    "door": ((20.0, 8.70, 1.62), (20.0, 18.0, 2.30), 17),
    "cloister": ((11.6, 9.6, 1.62), (11.8, 27.0, 1.70), 20),
    "stairs": ((21.6, 24.6, 1.62), (25.2, 12.6, 2.30), 20),
    "steps": ((24.0, 19.6, 1.62), (26.0, 14.6, 1.40), 28),
    "column": ((14.6, 9.7, 1.62), (13.04, 11.04, 2.60), 24),
    "capital": ((14.0, 10.0, 2.30), (13.04, 11.04, 2.95), 45),
    "tiles": ((12.2, 12.2, 1.30), (10.24, 11.9, 0.70), 32),
    "lantern": ((16.6, 12.4, 2.05), (15.82, 11.20, 2.42), 45),
    "spiral": ((18.4, 25.4, 1.62), (14.4, 23.4, 2.20), 20),
    "platform": ((20.4, 10.2, 6.14), (20.0, 18.0, 3.00), 20),
    "gallery": ((11.6, 26.4, 6.14), (12.4, 9.0, 5.90), 18),
    "above": ((11.4, 26.6, 7.40), (22.0, 14.0, 1.40), 16),
    "sky": ((20.0, 10.0, 1.62), (20.0, 17.0, 8.60), 16),
    "bench": ((12.6, 16.6, 1.50), (10.8, 15.0, 0.45), 30),
    "lift": ((27.4, 22.7, 1.62), (29.8, 23.4, 1.45), 26),
    "clock": ((27.4, 19.7, 1.62), (29.76, 18.6, 3.02), 38),
    "key": ((19.6, 21.6, 1.62), (23.2, 25.0, 3.60), 30),
    "pictures": ((12.2, 20.8, 6.14), (10.24, 15.2, 6.10), 24),
    "drawing": ((11.7, 22.2, 6.14), (10.24, 22.2, 6.16), 40),
    "punched": ((11.5, 19.6, 6.14), (10.24, 19.6, 6.22), 42),
    "over": ((21.0, 10.0, 6.14), (24.6, 11.8, 5.20), 24),
    "leak": ((23.7, 21.6, 1.50), (24.8, 23.2, 0.25), 32),
    "programme": ((11.5, 15.0, 1.25), (10.72, 15.05, 0.44), 32),
    "doors": ((13.6, 24.2, 6.14), (17.2, 27.9, 5.80), 20),
    "tapes": ((18.4, 24.4, 1.62), (16.4, 27.9, 1.70), 22),
    "strings": ((23.6, 18.8, 1.62), (25.3, 15.6, 1.50), 30),
    "under": ((22.6, 14.6, 1.62), (24.6, 11.8, 3.60), 22),
    "pot": ((27.2, 10.6, 1.45), (29.1, 8.9, 0.95), 28),
    "corner": ((27.6, 25.8, 1.62), (14.0, 11.0, 3.00), 17),
}


def materials():
    plain = lambda name, colour, rough, metal=0.0: material(f"yard {name}", colour, rough, metal)  # noqa: E731
    made = [
        plain("marble", (0.430, 0.395, 0.325), 0.22),
        plain("grey marble", (0.300, 0.285, 0.255), 0.24),
        plain("black marble", (0.020, 0.019, 0.021), 0.18),
        plain("bed", (0.020, 0.018, 0.016), 0.95),
        plain("stone", (0.440, 0.400, 0.315), 0.62),
        plain("plaster", (0.440, 0.400, 0.310), 0.88),
        plain("mortar", (0.260, 0.245, 0.215), 0.92),
        plain("cream tile", (0.500, 0.465, 0.370), 0.12),
        plain("green tile", (0.022, 0.115, 0.072), 0.10),
        plain("blue tile", (0.016, 0.040, 0.140), 0.10),
        plain("iron", (0.014, 0.030, 0.025), 0.38),
        plain("brass", (0.560, 0.370, 0.135), 0.26, 1.0),
        thin_glass("yard pane"),
        # As those that come with the S.
        plain("cable", (0.016, 0.014, 0.013), 0.55),
        plain("flex", (0.130, 0.085, 0.040), 0.90),
        plain("wood", (0.105, 0.046, 0.018), 0.34),
        plain("zinc", (0.420, 0.435, 0.450), 0.42, 1.0),
        plain("water", (0.012, 0.015, 0.016), 0.03),
        # The slab under a sheet of water: darker, and as smooth as it.
        plain("wet marble", (0.270, 0.245, 0.198), 0.025),
        plain("yellow", (0.560, 0.360, 0.018), 0.38),
        plain("walnut", (0.095, 0.043, 0.018), 0.26),
        plain("cream paint", (0.400, 0.360, 0.275), 0.42),
        plain("dark", (0.010, 0.010, 0.011), 0.80),
        plain("earth", (0.034, 0.022, 0.014), 0.95),
        plain("cane", (0.090, 0.105, 0.040), 0.50),
        plain("leaf", (0.020, 0.062, 0.020), 0.40),
        plain("dry leaf", (0.200, 0.130, 0.050), 0.80),
        emission("yard glow", WARM, 9.0),
    ]
    # What a plate of enamel and a clock are made of, as by the way in.
    others = hall_room.materials() | front_room.materials()
    return others | {mat.name: mat for mat in made}


def build():
    made, things, mats = yard.Yard(), yard_things.Things(), materials()
    HERE.put(made.heap, mats, 34)
    HERE.put(things.heap, mats, 34)
    for side, x, y, z in things.heap.lights:
        glow = lamp("AREA", "picture lamp", PICTURE, WARM, HERE(x, y, z), shape="RECTANGLE", size=0.030, size_y=0.34)  # fmt: skip
        turn = {"west": 0.0, "north": -90.0, "east": 180.0, "south": 90.0}[side]
        glow.rotation_euler = (0, math.radians(24), math.radians(turn))
    for hand, middle, axis, speed in things.turning:
        for one in HERE.put(hand, mats, 34):
            one["spin"] = [*HERE(*middle), *(HERE.turn @ Vector(axis)), speed, -100.0]
    for words, size, place, turn, mat in things.words:
        text("yard words", words, size, mats[mat], HERE(*place), turn, size * 0.012)
    for x, y, turn in ((21.4, yard.HIGH, 0.0), (28.6, yard.LOW, math.pi)):
        ordinary.extinguisher(x, y, turn, ordinary.materials())
    for _what, x, y, z in made.heap.lights:
        # Upstairs there is no fire of the S to see by.
        much = LANTERN if z < yard.UP else LANTERN * 2.2
        lamp("POINT", "lantern", much, WARM, HERE(x, y, z), shadow_soft_size=0.030)


def around():
    """The fountain and the S, as they are to the light; what is outside of the walls; and the lamps
    of the way in, that are seen on the floor by its door."""
    wall = material("around wall", (0.30, 0.27, 0.22), 0.9)
    stone = material("around stone", (0.40, 0.37, 0.30), 0.6)

    def put(mat, low, up):
        size = [q - p for p, q in zip(low, up)]
        made = box("around", size, at((low[0] + up[0]) / 2, (low[1] + up[1]) / 2, low[2]), mat, 0.0)
        made["around"] = 1

    x, y = yard.FOUNTAIN
    for half, low, up in ((2.60, 0.0, 0.40), (0.66, 0.40, 1.20), (0.70, 1.20, 1.535)):
        put(stone, (x - half, y - half, low), (x + half, y + half, up))
    lamp("POINT", "heart", HEART, ORANGE, at(x, y, 2.6), shadow_soft_size=0.30)
    # The walls are a sheet: behind each, something as thick, with its holes.
    left, low, right, high = yard.LEFT, yard.LOW, yard.RIGHT, yard.HIGH
    thick = great.THICK - 0.015
    for side, holes in yard.WALLS.items():
        along = side in ("south", "north")
        a, b = (left, right) if along else (low, high)
        near = {"south": low, "north": high, "west": left, "east": right}[side]
        out = -1 if side in ("south", "west") else 1
        one, other = sorted((near + out * 0.015, near + out * thick))
        for foot, top in ((-0.3, yard.UP - 0.11), (yard.UP - 0.11, yard.TOP + 0.1)):
            here = a - 0.25
            for c, d, sill, head, _own in sorted(hole for hole in holes if foot < hole[2] + 0.2 < top):  # fmt: skip
                for p, q, r, s in ((here, c, foot, top), (c, d, foot, sill - 0.06), (c, d, head + 0.05, top)):  # fmt: skip
                    if q - p > 0.01 and s - r > 0.01:
                        put(wall, (p, one, r) if along else (one, p, r), (q, other, s) if along else (other, q, s))  # fmt: skip
                if (side, holes.index((c, d, sill, head, _own))) in yard_things.SHUT:
                    # Behind a door that is shut there is a room, and not the moon.
                    p, q = sorted((near + out * 0.170, near + out * 0.300))
                    put(wall, (c - 0.1, p, sill) if along else (p, c - 0.1, sill), (d + 0.1, q, head + 0.1) if along else (q, d + 0.1, head + 0.1))  # fmt: skip
                here = d
            put(wall, (here, one, foot) if along else (one, here, foot), (b + 0.25, other, top) if along else (other, b + 0.25, top))  # fmt: skip
    # The roof of the gallery, and under the floor.
    a, b, c, d, top = yard.A, yard.B, yard.C, yard.D, yard.TOP
    for one, other in (((left - 0.3, low - 0.3), (right + 0.3, b - 0.14)), ((left - 0.3, d + 0.14), (right + 0.3, high + 0.3)), ((left - 0.3, b - 0.14), (a - 0.14, d + 0.14)), ((c + 0.14, b - 0.14), (right + 0.3, d + 0.14))):  # fmt: skip
        put(wall, (*one, top - 0.18), (*other, top + 0.15))
    put(stone, (left - 0.3, low - 0.3, -0.40), (right + 0.3, high + 0.3, -0.045))
    # What comes from beside: the way in, and the valves through their great window.
    for name, much, place, size, turn in (
        ("way in", 5.0, (20.0, 7.6, 2.2), (3.8, 1.6), (math.radians(90), 0, 0)),
        ("valves", 16.0, (9.7, 17.7, 2.1), (8.6, 2.8), (math.radians(90), 0, math.radians(-90))),
    ):
        glow = lamp("AREA", f"around {name}", much, (1.0, 0.62, 0.32), at(*place), shape="RECTANGLE", size=size[0], size_y=size[1])  # fmt: skip
        glow.rotation_euler = turn
