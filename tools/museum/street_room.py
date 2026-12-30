"""The street, in Blender: what its faces are made of, and its lights. What it is like is in
`street.py`; `room_to_engine.py` takes it to the engine and `room_picture.py` draws it.
"""

import parked_car
import street
from placed import Placed
from plan import at
from shapes import emission, lamp, material

# From where it is looked at, in the plan's metres: the eye, what it looks at and the lens.
# As it is seen from the museum's windows, and from the pavement.
VIEWS = {
    "window": ((1.10, 10.45, 1.62), (-10.0, 12.9, 0.7), 26),
    "far": ((1.30, 25.6, 1.62), (-10.0, 19.0, 0.9), 26),
    "tapes": ((1.20, 29.6, 1.62), (-10.0, 33.0, 0.8), 28),
    "guard": ((1.40, 5.10, 1.62), (-10.0, 3.0, 1.2), 28),
    "pavement": ((-2.30, 5.20, 0.75), (-9.5, 14.0, 1.4), 26),
    "car": ((-4.90, 9.60, 0.55), (-8.3, 12.4, -0.35), 40),
}
# Whether the moon gets there.
MOONLIT = True
# A sodium lamp of the old ones, and those of the homes. In watts.
SODIUM, HOME, SCREEN = (1.0, 0.58, 0.22), (1.0, 0.70, 0.40), (0.42, 0.62, 1.0)
LAMP, ROOM_LIGHT, TELEVISION = 46.0, 42.0, 16.0


def materials():
    """Wet, all that the rain gets to: dark, and with a shine that isn't its own."""
    wet = lambda name, colour, rough: material(f"street {name}", colour, rough)  # noqa: E731
    made = [
        wet("sett", (0.050, 0.050, 0.054), 0.20),
        wet("pale sett", (0.086, 0.082, 0.078), 0.24),
        wet("joint", (0.012, 0.011, 0.010), 0.55),
        wet("puddle", (0.006, 0.007, 0.009), 0.03),
        wet("kerb", (0.150, 0.146, 0.138), 0.32),
        wet("flag", (0.104, 0.100, 0.092), 0.30),
        wet("new flag", (0.150, 0.145, 0.132), 0.34),
        wet("earth", (0.026, 0.018, 0.012), 0.80),
        wet("iron", (0.014, 0.017, 0.017), 0.34),
        wet("stone", (0.300, 0.270, 0.215), 0.82),
        wet("ochre", (0.400, 0.235, 0.085), 0.92),
        wet("white", (0.520, 0.490, 0.420), 0.92),
        wet("rose", (0.360, 0.150, 0.105), 0.92),
        wet("grey", (0.270, 0.275, 0.260), 0.92),
        wet("white wood", (0.460, 0.440, 0.385), 0.45),
        wet("green", (0.028, 0.092, 0.058), 0.42),
        wet("brown", (0.095, 0.042, 0.018), 0.40),
        wet("roof tile", (0.255, 0.090, 0.042), 0.62),
        wet("old tile", (0.165, 0.074, 0.044), 0.68),
        wet("clay", (0.330, 0.120, 0.055), 0.70),
        wet("leaf", (0.030, 0.082, 0.020), 0.45),
        wet("zinc", (0.190, 0.200, 0.205), 0.40),
        wet("blind", (0.170, 0.178, 0.180), 0.36),
        wet("tile", (0.420, 0.420, 0.400), 0.18),
        wet("wire", (0.010, 0.010, 0.010), 0.55),
        wet("bark", (0.036, 0.030, 0.025), 0.75),
        wet("pane", (0.010, 0.012, 0.014), 0.04),
        wet("steamed pane", (0.105, 0.116, 0.124), 0.28),
        wet("car paint", (0.120, 0.008, 0.012), 0.10),
        wet("car roof", (0.480, 0.415, 0.290), 0.12),
        wet("car seat", (0.052, 0.018, 0.012), 0.42),
        wet("tyre", (0.010, 0.010, 0.010), 0.62),
        wet("white wall", (0.440, 0.420, 0.370), 0.50),
        wet("plate", (0.480, 0.470, 0.420), 0.35),
        wet("lamp glass", (0.340, 0.335, 0.300), 0.08),
        wet("amber glass", (0.380, 0.150, 0.012), 0.12),
        wet("red glass", (0.260, 0.008, 0.006), 0.12),
        material("street chrome", (0.62, 0.62, 0.63), 0.10, 1.0),
        material("street brass", (0.52, 0.36, 0.14), 0.30, 1.0),
        emission("street bulb", SODIUM, 42.0),
        emission("street buzzing bulb", SODIUM, 26.0),
        emission("street lantern pane", SODIUM, 1.9),
    ]
    for home, tone in (("lit", 1.0), ("goes out", 0.92), ("comes on", 0.96), ("television", 0.7)):
        made += [
            wet(f"{home} wall", (0.52 * tone, 0.42 * tone, 0.28), 0.90),
            wet(f"{home} ceiling", (0.62 * tone, 0.58 * tone, 0.48), 0.90),
            wet(f"{home} curtain", (0.56, 0.50 * tone, 0.38 * tone), 0.95),
        ]
        colour, much = (SCREEN, 4.0) if home == "television" else (HOME, 7.0)
        what = "set" if home == "television" else "lamp"
        made.append(emission(f"street {home} {what}", colour, much))
    return {mat.name: mat for mat in made}


def build():
    """All of it where it goes, in the scene's own metres."""
    heap, posts = street.made()
    y, x = street.CAR
    parked_car.Car(heap, x, y, street.camber(x) + 0.004)
    for made in Placed().put(heap, materials()):
        # The light of a lamp is inside of its bulb and its panes: with their shade, the lamps
        # shone and nothing under them did.
        if made.name.startswith(("street bulb", "street buzzing bulb", "street lantern pane")):
            made.visible_shadow = False
    for k, (x, y, z) in enumerate(posts):
        much = LAMP * (0.62 if k == street.BUZZES else 1.0)
        # Under its own cap, that shades the houses' top floors as in any street.
        lamp("POINT", "street lamp", much, SODIUM, at(x, y, z), shadow_soft_size=0.05)
    for what, x, y, z in heap.lights:
        shown = what == "television"
        colour, much = (SCREEN, TELEVISION) if shown else (HOME, ROOM_LIGHT)
        lamp("POINT", "home", much, colour, at(x, y, z), shadow_soft_size=0.10)
