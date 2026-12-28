"""The service stairs, in Blender: what they are made of and the little light there is. What
they are like is in `stairs.py`; `room_to_engine.py` takes them to the engine and
`room_picture.py` draws them.
"""

import math

import plan
import stairs
from placed import Placed
from shapes import emission, lamp, material, text, thin_glass

MOONLIT = False
# One lamp that is about to go, what comes by the skylight, the pilots of the servers by the
# door below, and by the one above, what the S gives to the courtyard.
OLD_BULB, BULB = (1.0, 0.62, 0.30), 5.0
MOON, SKY = (0.42, 0.58, 1.0), 9.0
PILOTS, BELOW = (0.16, 0.50, 1.0), 2.2
ORANGE, ABOVE = (1.0, 0.46, 0.16), 4.0
UPRIGHT = math.pi / 2
FINE = {f"stairs {name}": 0.070 for name in ("plaster", "paint", "concrete", "door", "carton")}
VIEWS = {
    "foot": ((41.75, 16.55, 1.62), (37.6, 17.0, 2.6), 22),
    "landing": ((36.5, 16.95, 3.88), (31.6, 16.95, 5.3), 24),
    "down": ((32.6, 16.9, 6.10), (38.2, 16.95, 2.4), 24),
    "above": ((28.9, 17.6, 6.14), (28.4, 20.9, 5.55), 24),
}


def materials():
    plain = lambda name, colour, rough, metal=0.0: material(f"stairs {name}", colour, rough, metal)  # noqa: E731
    made = [
        plain("concrete", (0.190, 0.182, 0.168), 0.78),
        plain("nose", (0.070, 0.068, 0.064), 0.42, 0.8),
        plain("dark", (0.006, 0.006, 0.006), 0.90),
        plain("paint", (0.034, 0.070, 0.060), 0.36),
        plain("line", (0.010, 0.012, 0.012), 0.40),
        plain("plaster", (0.340, 0.320, 0.265), 0.88),
        plain("iron", (0.020, 0.021, 0.022), 0.42),
        plain("door", (0.105, 0.118, 0.112), 0.38),
        plain("plate", (0.420, 0.425, 0.430), 0.34, 1.0),
        plain("red", (0.330, 0.018, 0.013), 0.30),
        plain("hose", (0.420, 0.390, 0.310), 0.90),
        plain("brass", (0.560, 0.380, 0.150), 0.28, 1.0),
        plain("zinc", (0.270, 0.280, 0.285), 0.40, 1.0),
        plain("wood", (0.330, 0.210, 0.105), 0.55),
        plain("carton", (0.290, 0.205, 0.112), 0.86),
        plain("tape", (0.330, 0.215, 0.085), 0.30),
        plain("dead bulb", (0.300, 0.290, 0.250), 0.20),
        plain("ink", (0.460, 0.440, 0.360), 0.70),
        thin_glass("stairs pane"),
        emission("stairs bulb", OLD_BULB, 2.4),
    ]
    return {mat.name: mat for mat in made}


def build():
    heap, mats = stairs.made(), materials()
    here = Placed()
    here.put(heap, mats, 34)
    for what, x, y, z in heap.lights:
        if what == "bulb":
            lamp("POINT", "stairs lamp", BULB, OLD_BULB, here(x, y, z), shadow_soft_size=0.06)
            continue
        glow = lamp("AREA", "night sky", SKY, MOON, here(x, y, z), shape="RECTANGLE", size=1.1, size_y=0.75)  # fmt: skip
        glow.rotation_euler = (0, 0, 0)
    a, b = stairs.LOW_DOOR
    below = lamp("AREA", "pilots", BELOW, PILOTS, here((a + b) / 2, 15.96, 1.05), shape="RECTANGLE", size=b - a - 0.1, size_y=1.9)  # fmt: skip
    below.rotation_euler = (-UPRIGHT, 0, 0)
    c, d = stairs.DOOR
    above = lamp("AREA", "courtyard", ABOVE, ORANGE, here(27.84, (c + d) / 2, stairs.UP + 1.0), shape="RECTANGLE", size=1.9, size_y=d - c - 0.1)  # fmt: skip
    above.rotation_euler = (0, -UPRIGHT, 0)
    # Which floor each is, as a stencil says it.
    for words, size, spot, turn in (
        # With more than its number: a one by itself, in these letters, is a stick.
        ("PLANTA 0 · FLOOR 0", 0.120, (41.99, stairs.NORTH - 0.003, 1.78), (UPRIGHT, 0, 0)),
        ("PLANTA 1 · FLOOR 1", 0.120, (stairs.WEST + 0.003, 18.60, stairs.UP + 1.72), (UPRIGHT, 0, UPRIGHT)),
        ("SOLO PERSONAL · STAFF ONLY", 0.060, (39.4, stairs.NORTH - 0.003, stairs.over(39.4) + 1.72), (UPRIGHT, math.atan2(stairs.RISE, stairs.TREAD), 0)),
    ):  # fmt: skip
        text("stairs words", words, size, mats["stairs ink"], here(*spot), turn, size * 0.01)


def around():
    """Nothing else: it has walls all round."""


assert plan.SERVERS[0][0] == stairs.WEST, "they begin where the servers do"
