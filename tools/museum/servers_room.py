"""The room of the servers, in Blender: what its faces are made of, and its lights. What it is
like is in `servers.py`; `room_to_engine.py` takes it to the engine and `room_picture.py`
draws it.
"""

import math

import plan
import servers
from mathutils import Matrix, Vector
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
    # The line over each door, that isn't as small.
    "status": ((0.16, 0.62, 1.00), 5.0),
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
    # Into the one that is open, as whoever bends over it does.
    "open": seen((6.98, -0.12, 1.36), (6.97, -0.56, 0.98), 26),
    "board": seen((6.92, -0.46, 1.24), (6.90, -0.70, 0.97), 40),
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
        plain("silver", (0.300, 0.306, 0.314), 0.38),
        plain("slate", (0.050, 0.062, 0.080), 0.40),
        plain("label", (0.640, 0.640, 0.620), 0.62),
        plain("ink", (0.010, 0.010, 0.011), 0.70),
        plain("blue tab", (0.012, 0.130, 0.420), 0.34),
        plain("orange tab", (0.560, 0.140, 0.010), 0.34),
        plain("yellow tab", (0.600, 0.430, 0.030), 0.50),
        plain("caddy", (0.042, 0.044, 0.047), 0.36),
        plain("lever", (0.115, 0.120, 0.128), 0.32),
        plain("badge", (0.44, 0.45, 0.46), 0.28, 1.0),
        plain("strap", (0.006, 0.006, 0.006), 0.95),
        plain("steel", (0.42, 0.43, 0.45), 0.34, 1.0),
        plain("board", (0.008, 0.052, 0.024), 0.40),
        plain("blade", (0.115, 0.120, 0.130), 0.34),
        plain("copper", (0.78, 0.34, 0.17), 0.24, 1.0),
        # What there is in the one that is open.
        plain("zinc", (0.46, 0.47, 0.48), 0.42, 1.0),
        plain("aluminium", (0.74, 0.75, 0.77), 0.27, 1.0),
        plain("gold", (0.92, 0.64, 0.22), 0.22, 1.0),
        plain("black board", (0.010, 0.011, 0.014), 0.34),
        plain("memory", (0.006, 0.066, 0.030), 0.36),
        plain("trace", (0.022, 0.125, 0.052), 0.30),
        plain("via", (0.40, 0.34, 0.16), 0.36),
        plain("chip", (0.013, 0.013, 0.014), 0.48),
        plain("chip tan", (0.260, 0.165, 0.090), 0.50),
        plain("grey block", (0.090, 0.092, 0.096), 0.55),
        plain("shroud", (0.017, 0.018, 0.021), 0.32),
        plain("black resin", (0.014, 0.014, 0.015), 0.40),
        plain("white resin", (0.560, 0.550, 0.500), 0.42),
        plain("blue touch", (0.010, 0.095, 0.400), 0.34),
        plain("ribbon", (0.026, 0.028, 0.032), 0.42),
        plain("sleeve", (0.016, 0.016, 0.017), 0.70),
        plain("grip", (0.300, 0.014, 0.012), 0.36),
        plain("bag", (0.520, 0.250, 0.330), 0.24),
        plain("blade label", (0.560, 0.560, 0.540), 0.55),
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
        # As bright as what it lights says it is, or it would be a sheet of paper stuck up there.
        emission("server tube", COLD, 3.4),
        emission("server screen", (0.10, 0.62, 0.34), 1.6),
        # The cart's is never quite black, as they weren't, and its letters are what gives light.
        emission("server console", (0.0010, 0.0050, 0.0030), 1.0),
        emission("server letters", (0.20, 1.00, 0.55), 1.4),
    ]
    made += [emission(f"server {name} pilot", *how) for name, how in PILOTS.items()]
    return {mat.name: mat for mat in made}


def _lying(how):
    """The turn of what is written on the open server, for whoever reads it from the aisle:
    `up`, on what is flat; `front`; turned as far as that on what is flat; or, on what leans,
    which way up is."""
    half = math.pi / 2
    if how == "up":
        return (0.0, 0.0, math.pi)
    if how == "front":
        return (half, 0.0, math.pi)
    if how[0] == "turned":
        return (0.0, 0.0, how[1])
    up, right = Vector(how), Vector((-1.0, 0.0, 0.0))
    return Matrix((right, up, right.cross(up))).transposed().to_euler()


def build():
    heap, names, star = servers.made()
    mats = materials()
    HERE.put(heap, mats, 34)
    for rotor, middle, way, speed in star.rotors:
        # They were going when one came in: since long before the round begins.
        for made in HERE.put(rotor, mats, 34):
            made["spin"] = [*HERE(*middle), *(HERE.turn @ Vector(way)), speed, -100.0]
    for words, tall, place, lies, mat in star.words:
        said = text(
            "server words", words, tall, mats[mat], HERE(*place), _lying(lies), tall * 0.010
        )
        said.data.extrude = 0.00002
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
