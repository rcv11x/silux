"""The room in Helsinki, 1991, in Blender: what its faces are made of and its lights. What it is like
is in `helsinki_desk.py`; `room_picture.py` draws it. So far there is only the desk, with a wall
behind it and a floor to be seen against.
"""

import math

import helsinki_desk
from placed import Placed
from plan import at
from shapes import aim, box, emission, lamp, material, text

MOONLIT = False
# The gallery's floor, and where the desk's corner by the wall of the window is.
FLOOR, CORNER = 4.52, (0.05, 23.60)
HERE = Placed(CORNER, 0.0, FLOOR)
# The lamp, warm; and what a tube with grey letters gives, that is next to nothing.
WARM, COLD = (1.0, 0.70, 0.40), (0.62, 0.74, 1.0)


def place(x, y, z):
    return CORNER[0] + x, CORNER[1] + y, FLOOR + z


VIEWS = {
    "desk": (place(1.75, 0.45, 1.42), place(0.40, 0.80, 0.90), 34),
    "sat": (place(1.12, 0.72, 1.16), place(0.50, 0.86, 0.95), 26),
    "screen": (place(1.02, 1.02, 1.12), place(0.64, 1.02, 1.09), 40),
    "case": (place(1.02, 0.86, 0.98), place(0.66, 1.02, 0.83), 45),
    "keys": (place(0.98, 0.42, 1.02), place(0.70, 0.52, 0.76), 45),
    "letters": (place(0.86, 0.46, 0.90), place(0.72, 0.46, 0.77), 50),
    "modem": (place(0.62, 0.16, 0.94), place(0.26, 0.28, 0.76), 42),
    "disks": (place(0.78, 0.02, 0.92), place(0.45, 0.11, 0.76), 45),
    "lamp": (place(1.12, 0.16, 1.22), place(0.26, 0.58, 1.02), 34),
}


def materials():
    plain = lambda name, colour, rough, metal=0.0: material(f"hki {name}", colour, rough, metal)  # noqa: E731, E501
    made = [
        plain("birch", (0.420, 0.270, 0.135), 0.42),
        plain("dark", (0.010, 0.010, 0.011), 0.75),
        plain("steel", (0.480, 0.480, 0.470), 0.28, 1.0),
        plain("rubber", (0.016, 0.016, 0.016), 0.85),
        plain("sheet", (0.330, 0.320, 0.280), 0.50),
        plain("plastic", (0.400, 0.370, 0.285), 0.46),
        plain("drive", (0.300, 0.280, 0.225), 0.48),
        plain("key", (0.450, 0.425, 0.345), 0.44),
        plain("red", (0.330, 0.030, 0.018), 0.36),
        plain("led off", (0.050, 0.018, 0.014), 0.30),
        plain("print", (0.028, 0.027, 0.026), 0.60),
        plain("pale print", (0.420, 0.410, 0.380), 0.60),
        plain("glass", (0.010, 0.012, 0.012), 0.09),
        plain("wire", (0.035, 0.034, 0.032), 0.55),
        plain("enamel", (0.020, 0.022, 0.024), 0.22),
        plain("white", (0.620, 0.600, 0.550), 0.40),
        plain("disk", (0.018, 0.026, 0.060), 0.42),
        plain("paper", (0.560, 0.535, 0.460), 0.85),
        plain("pen", (0.020, 0.030, 0.120), 0.70),
        plain("china", (0.500, 0.480, 0.430), 0.14),
        plain("coffee", (0.014, 0.007, 0.003), 0.06),
        emission("hki phosphor", (0.72, 0.82, 1.0), 2.2),
        emission("hki seven", (0.10, 1.0, 0.16), 2.4),
        emission("hki green", (0.10, 1.0, 0.14), 2.4),
        emission("hki amber", (1.0, 0.46, 0.04), 2.0),
        emission("hki ruby", (1.0, 0.035, 0.015), 2.6),
        emission("hki bulb", WARM, 22.0),
    ]
    return {mat.name: mat for mat in made}


def build():
    desk, mats = helsinki_desk.Desk(), materials()
    HERE.put(desk.heap, mats, 34)
    for words, size, there, turn, mat in desk.words:
        text("hki words", words, size, mats[mat], HERE(*there), turn, size * 0.012)
    bulb = lamp("SPOT", "desk lamp", 11.0, WARM, HERE(*desk.bulb), spot_size=math.radians(118), spot_blend=0.35, shadow_soft_size=0.026)  # fmt: skip
    aim(bulb, HERE(*(desk.bulb + desk.shines)))
    glow = lamp("AREA", "tube", 0.55, COLD, HERE(desk.face + 0.004, helsinki_desk.CASE_Y, desk.middle), shape="RECTANGLE", size=0.24, size_y=0.18)  # fmt: skip
    aim(glow, HERE(desk.face + 1.0, helsinki_desk.CASE_Y, desk.middle))


def around():
    """Something to be seen against, until the room is there."""
    wall = material("around wall", (0.20, 0.19, 0.16), 0.9)
    floor = material("around floor", (0.10, 0.075, 0.05), 0.7)
    for mat, low, size in ((wall, (0.02, 24.4, FLOOR), (0.05, 4.0, 2.7)), (floor, (1.5, 24.4, FLOOR - 0.05), (3.0, 4.0, 0.05))):  # fmt: skip
        box("around", size, at(*low), mat, 0.0)["around"] = 1
