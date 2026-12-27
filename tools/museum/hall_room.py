"""The way in, in Blender: what its faces are made of, its words and its lights. What it is like
is in `hall.py`; `room_to_engine.py` takes it to the engine and `room_picture.py` draws it.
"""

import math

import hall
import plan
from placed import Placed
from shapes import emission, lamp, material, text, thin_glass

MOONLIT = False
HERE = Placed(*plan.HALL)
# What is on: the S of the shop, that is as orange as the big one, and what comes in from the
# street by the glass of the door.
NEON, SHOP = (1.0, 0.46, 0.16), 16.0
STREET, DOOR = (1.0, 0.60, 0.26), 26.0
MOON, SKY = (0.40, 0.55, 1.0), 7.0
UPRIGHT = math.pi / 2


def seen(eye, look, lens):
    """A place of the room, as `room_picture.py` wants it: in the plan's metres."""
    (x, y), _turn = plan.HALL
    return ((eye[0] + x, eye[1] + y, eye[2]), (look[0] + x, look[1] + y, look[2]), lens)


VIEWS = {
    "guard": seen((0.50, 4.00, 1.62), (6.40, 4.10, 1.15), 22),
    "shop": seen((7.60, 4.60, 1.62), (9.10, 0.60, 1.30), 28),
    "things": seen((9.00, 2.35, 1.50), (8.90, 0.30, 1.45), 32),
    "tickets": seen((3.10, 4.60, 1.60), (1.45, 6.60, 1.30), 34),
    "till": seen((1.62, 6.02, 1.52), (1.02, 6.60, 1.28), 35),
    "keys": seen((1.42, 6.28, 1.50), (1.06, 6.58, 1.32), 50),
    "model": seen((5.62, 4.70, 1.66), (5.58, 5.85, 1.06), 36),
    "cloakroom": seen((7.50, 4.10, 1.60), (10.20, 6.50, 1.15), 28),
}
# The words there are: on what, how big, where, which way they look and what of.
OUT, SOUTH = 0.0, (UPRIGHT, 0, 0)
NORTH = (UPRIGHT, 0, math.pi)
WORDS = (
    ("TAQUILLA · TICKETS", 0.105, (1.50, 6.35 - 0.0415, 2.46), SOUTH, "hall gilt"),
    ("GUARDARROPA · CLOAKROOM", 0.090, (10.17, 5.30 - 0.0175, 2.55), SOUTH, "hall gilt"),
    ("RECUERDOS · GIFT SHOP", 0.120, (9.00, 1.55 + 0.0315, 2.71), NORTH, "hall gilt"),
    ("ABRIMOS A LAS DIEZ", 0.034, (1.50, 6.35 + 0.0405, 1.92), SOUTH, "hall ivory"),
    ("WE OPEN AT TEN", 0.028, (1.50, 6.35 + 0.0405, 1.87), SOUTH, "hall ivory"),
)


def materials():
    plain = lambda name, colour, rough, metal=0.0: material(f"hall {name}", colour, rough, metal)  # noqa: E731
    made = [
        plain("black marble", (0.016, 0.015, 0.015), 0.10),
        plain("cream marble", (0.480, 0.440, 0.350), 0.12),
        plain("brass", (0.620, 0.420, 0.160), 0.20, 1.0),
        plain("gilt", (0.560, 0.370, 0.130), 0.34, 1.0),
        plain("steel", (0.460, 0.465, 0.475), 0.28, 1.0),
        plain("ink", (0.020, 0.018, 0.016), 0.60),
        plain("walnut", (0.105, 0.046, 0.018), 0.22),
        plain("burr", (0.190, 0.088, 0.034), 0.18),
        plain("pale wood", (0.440, 0.300, 0.155), 0.45),
        plain("plaster", (0.440, 0.400, 0.310), 0.90),
        plain("opal", (0.560, 0.545, 0.490), 0.22),
        plain("green glass", (0.010, 0.120, 0.052), 0.08),
        plain("dark", (0.012, 0.012, 0.013), 0.30),
        plain("ivory", (0.620, 0.580, 0.460), 0.32),
        plain("felt", (0.014, 0.070, 0.036), 0.95),
        plain("mat", (0.048, 0.038, 0.026), 0.95),
        plain("shutter", (0.300, 0.310, 0.315), 0.36, 1.0),
        plain("shop back", (0.072, 0.034, 0.018), 0.60),
        plain("umbrella", (0.010, 0.011, 0.018), 0.80),
        plain("coat", (0.100, 0.100, 0.106), 0.95),
        plain("rope", (0.230, 0.010, 0.014), 0.85),
        plain("ball", (0.340, 0.400, 0.440), 0.04),
        plain("snow", (0.780, 0.790, 0.810), 0.85),
        thin_glass("hall pane"),
        # Of the same glass as the big one: see `pack_museum.OF_GLASS`.
        emission("hall amber s", (1.0, 0.36, 0.08), 5.5),
        emission("hall lit valve", NEON, 1.6),
    ]
    tones = {
        "rose": (0.420, 0.070, 0.080),
        "blue": (0.030, 0.070, 0.260),
        "cream": (0.600, 0.550, 0.420),
        "green": (0.020, 0.130, 0.068),
        "dark": (0.020, 0.020, 0.022),
    }
    for name, colour in tones.items():
        made.append(plain(f"{name} paper", colour, 0.85))
        made.append(plain(f"{name} cloth", colour, 0.95))
        made.append(plain(f"{name} glaze", colour, 0.10))
    cards = ((0.40, 0.20, 0.09), (0.09, 0.19, 0.42), (0.50, 0.38, 0.12), (0.18, 0.33, 0.18), (0.42, 0.13, 0.20), (0.48, 0.47, 0.41))  # fmt: skip
    made += [plain(f"card {n}", colour, 0.40) for n, colour in enumerate(cards)]
    return {mat.name: mat for mat in made}


def build():
    made, mats = hall.Hall(), materials()
    heap = made.heap
    HERE.put(heap, mats, 34)
    for words, size, place, turn, mat in (*WORDS, *made.words):
        text("hall words", words, size, mats[mat], HERE(*place), turn, size * 0.012)
    # The S gives what it gives from in front of it and from behind.
    for _what, x, y, z in heap.lights:
        lamp("POINT", "shop s", SHOP, NEON, HERE(x, y, z), shadow_soft_size=0.12)
    a, b, _top = hall.STREET
    for name, much, colour, high, lean in (
        ("street lamp", DOOR, STREET, 2.6, 62),
        ("night sky", SKY, MOON, 1.9, 84),
    ):
        glow = lamp("AREA", name, much, colour, HERE((a + b) / 2, -0.55, high), shape="RECTANGLE", size=b - a, size_y=0.9)  # fmt: skip
        glow.rotation_euler = (math.radians(lean), 0, 0)
