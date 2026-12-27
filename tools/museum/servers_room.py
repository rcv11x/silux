"""The room of the servers, in Blender: what its faces are made of, and its lights. What it is
like is in `servers.py`; `room_to_engine.py` takes it to the engine and `room_picture.py`
draws it.
"""

import plan
import servers
from placed import Placed
from shapes import emission, lamp, material, text, thin_glass

MOONLIT = False
HERE = Placed(*plan.SERVERS)
# The colours of the pilots, that are as bright as they are small; and of the lamps, that are
# only on until one gets in.
PILOTS = {
    "green": ((0.10, 1.00, 0.28), 26.0),
    "blue": ((0.10, 0.36, 1.00), 34.0),
    "amber": ((1.00, 0.42, 0.04), 24.0),
    "white": ((0.80, 0.90, 1.00), 22.0),
}
COLD, TUBE = (0.80, 0.90, 1.00), 26.0
# The number `pilots.rs` gives to their switch, and what goes by it.
SWITCHED = 40, ("server tube", "server lamp")


def seen(eye, look, lens):
    """A place of the room, as `room_picture.py` wants it: in the plan's metres."""
    (x, y), _turn = plan.SERVERS
    return ((eye[0] + x, eye[1] + y, eye[2]), (look[0] + x, look[1] + y, look[2]), lens)


VIEWS = {
    "door": seen((0.35, 0.05, 1.62), (8.0, -0.05, 1.10), 24),
    "pulled": seen((6.05, 0.50, 1.62), (7.05, -0.85, 0.85), 28),
    "near": seen((8.90, -0.20, 1.45), (9.45, -1.10, 1.20), 45),
    "cart": seen((11.4, -0.35, 1.55), (12.9, 0.40, 1.10), 32),
    "up": seen((4.80, 0.0, 1.62), (7.60, 0.1, 2.45), 24),
}


def materials():
    plain = lambda name, colour, rough, metal=0.0: material(f"server {name}", colour, rough, metal)  # noqa: E731
    made = [
        plain("frame", (0.012, 0.012, 0.013), 0.34),
        plain("panel", (0.014, 0.014, 0.015), 0.42),
        plain("back", (0.004, 0.004, 0.004), 0.90),
        plain("foot", (0.030, 0.030, 0.031), 0.50),
        plain("rail", (0.30, 0.31, 0.32), 0.38, 1.0),
        plain("door", (0.013, 0.013, 0.014), 0.26),
        plain("handle", (0.42, 0.43, 0.44), 0.30, 1.0),
        plain("chrome", (0.60, 0.60, 0.61), 0.18, 1.0),
        plain("plate", (0.024, 0.025, 0.027), 0.44),
        plain("dark", (0.002, 0.002, 0.002), 0.95),
        plain("caddy", (0.042, 0.044, 0.047), 0.36),
        plain("lever", (0.115, 0.120, 0.128), 0.32),
        plain("badge", (0.44, 0.45, 0.46), 0.28, 1.0),
        plain("strap", (0.006, 0.006, 0.006), 0.95),
        plain("steel", (0.42, 0.43, 0.45), 0.34, 1.0),
        plain("board", (0.008, 0.052, 0.024), 0.40),
        plain("blade", (0.010, 0.010, 0.010), 0.38),
        plain("copper", (0.60, 0.26, 0.12), 0.26, 1.0),
        plain("fin", (0.58, 0.59, 0.61), 0.30, 1.0),
        plain("memory", (0.007, 0.060, 0.026), 0.42),
        plain("socket", (0.010, 0.010, 0.011), 0.60),
        plain("floor", (0.150, 0.154, 0.158), 0.30),
        plain("under", (0.003, 0.003, 0.003), 0.95),
        plain("wall", (0.030, 0.031, 0.033), 0.80),
        plain("ceiling", (0.010, 0.010, 0.011), 0.90),
        plain("tray", (0.28, 0.29, 0.30), 0.42, 1.0),
        plain("key", (0.052, 0.054, 0.057), 0.45),
        plain("blue cord", (0.010, 0.050, 0.270), 0.42),
        plain("grey cord", (0.170, 0.172, 0.176), 0.45),
        plain("yellow cord", (0.480, 0.300, 0.012), 0.42),
        plain("red cord", (0.310, 0.012, 0.010), 0.42),
        plain("blue pipe", (0.012, 0.060, 0.260), 0.28),
        plain("red pipe", (0.280, 0.014, 0.012), 0.28),
        plain("print", (0.62, 0.63, 0.64), 0.60),
        # As dark as a pair of sunglasses, for each side to be seen in the other.
        thin_glass("server glass", (0.46, 0.48, 0.51)),
        emission("server tube", COLD, 9.0),
        emission("server screen", (0.10, 0.62, 0.34), 1.6),
        # The cart's is never quite black, as they weren't, and its letters are what gives light.
        emission("server console", (0.0010, 0.0050, 0.0030), 1.0),
        emission("server letters", (0.20, 1.00, 0.55), 1.4),
    ]
    made += [emission(f"server {name} pilot", *how) for name, how in PILOTS.items()]
    return {mat.name: mat for mat in made}


def build():
    heap, names = servers.made()
    mats = materials()
    HERE.put(heap, mats, 34)
    for name, x, y, z, out in names:
        # Its number, over each door.
        turn = (3.14159265 / 2, 0, 0 if out < 0 else 3.14159265)
        text("server number", name, 0.026, mats["server print"], HERE(x, y, z), turn, 0.0002)
    for line, x, y, z in servers.written():
        # It looks back at whoever comes in.
        turn = (3.14159265 / 2, 0, -3.14159265 / 2)
        said = text("server letters", line, 0.021, mats["server letters"], HERE(x, y, z), turn)
        said.data.align_x = "LEFT"
    for _what, x, y, z in heap.lights:
        lamp("AREA", "server lamp", TUBE, COLD, HERE(x, y, z), shape="RECTANGLE", size=1.14, size_y=0.11)  # fmt: skip
