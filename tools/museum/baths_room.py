"""The old lavatories, in Blender: what their faces are made of, and their lights. What they are
like is in `baths.py`; `room_to_engine.py` takes them to the engine and `room_picture.py`
draws them.
"""

import math

import baths
import plan
from placed import Placed
from shapes import emission, lamp, material, text

MOONLIT = False
HERE = Placed(*plan.BATHS)
# The tube that is still well and the one that isn't, in watts; and what comes in from the
# street by the little window.
WHITE, TUBE, FAILING = (0.86, 1.00, 0.90), 15.0, 13.0
STREET, WINDOW = (1.0, 0.58, 0.22), 3.0
# The number `pilots.rs` gives to what turns the bad one on and off, and what goes by it.
SWITCHED = 41, ("bath failing tube",)


def seen(eye, look, lens):
    """A place of the room, as `room_picture.py` wants it: in the plan's metres."""
    (x, y), _turn = plan.BATHS
    return ((eye[0] + x, eye[1] + y, eye[2]), (look[0] + x, look[1] + y, look[2]), lens)


VIEWS = {
    "door": seen((0.25, 2.10, 1.62), (3.60, 1.30, 0.95), 22),
    "mirrors": seen((4.10, 1.55, 1.60), (3.55, 0.0, 1.55), 26),
    "basin": seen((2.75, 1.15, 1.40), (2.57, 0.16, 0.86), 42),
    "stall": seen((2.42, 2.05, 1.58), (2.66, 3.90, 0.85), 24),
    "back": seen((5.00, 1.00, 1.62), (1.50, 3.10, 1.05), 22),
}


PORCELAIN, RUST = (0.700, 0.700, 0.670), (0.360, 0.205, 0.090)


def rusty(much):
    """The colour of porcelain with that much rust on it, and how rough it is."""
    much **= 1.25
    return tuple(p * (r / p) ** much for p, r in zip(PORCELAIN, RUST)), 0.07 + 0.15 * much


def materials():
    plain = lambda name, colour, rough, metal=0.0: material(f"bath {name}", colour, rough, metal)  # noqa: E731
    made = [
        plain("tile", (0.600, 0.595, 0.560), 0.10),
        plain("other tile", (0.640, 0.620, 0.500), 0.12),
        plain("green tile", (0.014, 0.080, 0.050), 0.09),
        plain("floor tile", (0.520, 0.510, 0.470), 0.24),
        plain("dark tile", (0.018, 0.018, 0.020), 0.20),
        plain("grout", (0.170, 0.155, 0.130), 0.90),
        plain("mortar", (0.250, 0.205, 0.150), 0.95),
        plain("plaster", (0.430, 0.415, 0.345), 0.88),
        # Its silver is no longer new: it gives back less, and a little green.
        plain("mirror", (0.800, 0.840, 0.815), 0.015, 1.0),
        plain("brown silver", (0.092, 0.066, 0.040), 0.34),
        plain("dead silver", (0.022, 0.020, 0.018), 0.55),
        plain("dark", (0.006, 0.006, 0.006), 0.80),
        plain("chrome", (0.640, 0.640, 0.650), 0.10, 1.0),
        plain("brass", (0.560, 0.370, 0.140), 0.26, 1.0),
        plain("stall", (0.028, 0.092, 0.062), 0.30),
        plain("porcelain", PORCELAIN, 0.07),
        *(plain(f"rust {n}", *rusty((n + 0.6) / baths.RUSTY)) for n in range(baths.RUSTY)),
        plain("soap", (0.600, 0.520, 0.250), 0.30),
        plain("red", (0.420, 0.014, 0.012), 0.25),
        plain("blue", (0.014, 0.050, 0.380), 0.25),
        plain("water", (0.020, 0.030, 0.028), 0.02),
        plain("wood", (0.150, 0.062, 0.022), 0.22),
        plain("cistern", (0.480, 0.470, 0.415), 0.34),
        plain("paper", (0.640, 0.625, 0.580), 0.95),
        plain("marble", (0.420, 0.415, 0.395), 0.22),
        plain("ribbed glass", (0.110, 0.080, 0.045), 0.18),
        plain("tray", (0.500, 0.495, 0.460), 0.30),
        plain("pipe", (0.430, 0.415, 0.345), 0.50),
        plain("towel", (0.520, 0.525, 0.550), 0.95),
        plain("enamel", (0.580, 0.570, 0.520), 0.14),
        plain("zinc", (0.260, 0.270, 0.275), 0.38, 1.0),
        plain("mop", (0.360, 0.330, 0.270), 0.95),
        plain("ink", (0.020, 0.020, 0.022), 0.60),
        emission("bath tube", WHITE, 13.0),
        emission("bath failing tube", WHITE, 11.0),
    ]
    return {mat.name: mat for mat in made}


def build():
    heap, mats = baths.Baths().heap, materials()
    HERE.put(heap, mats, 21)
    for what, x, y, z in heap.lights:
        if what == "drip":
            continue
        much = TUBE if what == "tube" else FAILING
        lamp("AREA", f"bath {what}", much, WHITE, HERE(x, y, z), shape="RECTANGLE", size=1.18, size_y=0.026)  # fmt: skip
    window = HERE(baths.LONG - 0.10, 1.55, 2.34)
    glow = lamp("AREA", "bath window", WINDOW, STREET, window, shape="RECTANGLE", size=0.60, size_y=0.95)  # fmt: skip
    glow.rotation_euler = (0, math.radians(72), 0)
    # What somebody wrote over the basins, in both languages, so many years ago.
    for z, words, size in ((2.250, "CIERRE BIEN EL GRIFO", 0.052), (2.175, "PLEASE TURN OFF THE TAP", 0.038)):  # fmt: skip
        text("bath words", words, size, mats["bath ink"], HERE(2.55, 0.0012, z), (math.pi / 2, 0, math.pi), 0.0006)  # fmt: skip
