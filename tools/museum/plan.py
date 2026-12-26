"""The museum's floor plan, in metres: rooms, walls, what is in each and how
big it is. Only numbers, no Blender: the walk is checked against them.

`x` goes to the right of the plan and `y` up it, from the bottom left corner
of the guard's room. The scene has its origin at the first display case,
whose materials count on it: `at` goes from one to the other.
"""

import math

FIRST_CASE = (7.4, 10.0)


def at(x, y, z=0.0):
    return (x - FIRST_CASE[0], y - FIRST_CASE[1], z)


# name: left, bottom, right, top, how high.
ROOMS = {
    "guard": (0.0, 0.0, 10.0, 8.0, 3.0),
    "valves": (0.0, 8.0, 10.0, 28.0, 4.6),
    "tapes": (0.0, 28.0, 28.0, 37.6, 4.2),
    "courtyard": (12.0, 10.0, 28.0, 26.0, 8.0),
}
WATER = (14.4, 12.4, 25.6, 23.6)
SKYLIGHT = (14.6, 12.6, 25.4, 23.4)
BALCONY = (13.2, 11.2, 26.8, 24.8, 4.3)

# Along which axis it runs, where it stands on the other one, from, to, how
# high, and its openings: from, to, sill, head.
WALLS = (
    ("x", 0.0, 0.0, 10.0, 3.0, ()),
    ("y", 0.0, 0.0, 8.0, 3.0, ((4.6, 5.8, 1.0, 2.4),)),
    ("y", 10.0, 0.0, 8.0, 3.0, ()),
    ("x", 8.0, 0.0, 10.0, 4.6, ((4.0, 6.4, 0.0, 2.6),)),
    (
        "y",
        0.0,
        8.0,
        28.0,
        4.6,
        (
            (8.9, 10.1, 0.8, 3.9),
            (10.8, 12.0, 0.8, 3.9),
            (12.9, 14.6, 3.1, 4.2),
            (15.5, 17.2, 3.1, 4.2),
            (18.1, 19.8, 3.1, 4.2),
            (21.2, 22.4, 0.8, 3.9),
            (25.2, 26.4, 0.8, 3.9),
        ),
    ),
    ("y", 10.0, 8.0, 28.0, 4.6, ((13.2, 22.8, 0.5, 3.6),)),
    (
        "x",
        28.0,
        0.0,
        28.0,
        4.6,
        ((4.0, 6.4, 0.0, 2.8), (13.2, 17.6, 0.6, 3.2), (18.8, 21.6, 0.0, 3.0)),
    ),
    ("y", 0.0, 28.0, 37.6, 4.2, ((28.8, 30.2, 1.2, 3.6), (33.8, 35.2, 1.2, 3.6))),
    ("x", 37.6, 0.0, 28.0, 4.2, tuple((x, x + 1.8, 2.7, 3.8) for x in range(1, 27, 3))),
    ("y", 28.0, 28.0, 37.6, 4.2, ((31.6, 34.0, 0.0, 2.4),)),
    ("x", 26.0, 12.0, 28.0, 8.0, ((13.2, 17.6, 0.6, 3.2), (18.8, 21.6, 0.0, 3.0))),
    ("y", 12.0, 10.0, 26.0, 8.0, ((13.2, 22.8, 0.5, 3.6),)),
    ("x", 10.0, 12.0, 28.0, 8.0, ()),
    ("y", 28.0, 10.0, 26.0, 8.0, ((13.2, 15.6, 0.0, 2.4),)),
    # The way from the tapes to the courtyard.
    ("y", 18.8, 26.0, 28.0, 3.2, ()),
    ("y", 21.6, 26.0, 28.0, 3.2, ()),
)
THICK = 0.24

# What is in the rooms: number, name, middle, its size (x, y, z) and how high
# it stands or hangs. The numbers are those of the plan the author chose.
THINGS = (
    (1, "guard's desk", (3.2, 3.2), (1.6, 0.8, 0.75), 0.0),
    (2, "desk computer", (7.4, 10.0), (0.92, 0.66, 1.36), 0.0),
    (3, "great machine", (0.80, 16.4), (1.10, 7.60, 2.70), 0.0),
    (4, "oscilloscope", (8.8, 18.0), (0.50, 0.50, 1.45), 0.0),
    (5, "core memory", (1.2, 23.8), (0.60, 0.50, 1.15), 0.0),
    (6, "wall telephone", (9.80, 24.8), (0.16, 0.22, 0.30), 1.35),
    (7, "swinging lamp", (5.0, 16.4), (0.42, 0.42, 0.22), 2.80),
    (8, "tape cabinets", (14.2, 36.75), (15.2, 0.66, 1.88), 0.0),
    (9, "card punch", (1.6, 32.0), (0.80, 1.20, 1.05), 0.0),
    (10, "boxes of cards", (2.4, 36.0), (0.90, 0.60, 0.80), 0.0),
    (11, "console", (12.4, 29.2), (2.20, 0.90, 1.25), 0.0),
    (12, "teletype", (23.6, 29.6), (0.60, 0.65, 0.95), 0.0),
    (13, "stacked discs", (26.0, 36.0), (0.75, 0.75, 1.10), 0.0),
    # Between four joints of the floor, that repeats from the first case every 60 cm.
    (14, "lifted floor tile", (15.5, 33.7), (0.60, 0.60, 0.04), 0.0),
    (15, "standing fan", (10.6, 30.4), (0.45, 0.45, 1.35), 0.0),
    (16, "home computer", (26.5, 30.3), (0.90, 1.20, 1.20), 0.0),
    (17, "wall of chips", (26.8, 25.6), (1.80, 0.20, 1.60), 0.9),
    (18, "mop bucket", (13.2, 25.2), (0.40, 0.30, 0.45), 0.0),
    (19, "leak", (24.6, 12.9), (0.10, 0.10, 0.02), 0.0),
    # The stairs behind the way out, on the tapes' side of the wall.
    (0, "stairs", (8.85, 28.72), (1.70, 1.20, 4.2), 0.0),
    # Where the guard left it as he got up: out of the way of the round.
    (0, "guard's chair", (2.54, 1.80), (0.58, 0.58, 0.90), 0.0),
    # Behind the rope, before the great machine: see `pieces/great_machine.py`.
    (0, "operator's desk", (1.43, 14.34), (0.58, 1.52, 1.02), 0.0),
    (0, "operator's chair", (1.79, 14.54), (0.50, 0.50, 0.82), 0.0),
    (0, "ladder", (1.56, 18.56), (0.16, 0.46, 0.20), 0.0),
    (0, "spare valves", (1.36, 19.52), (0.44, 0.66, 0.27), 0.0),
    # What people use and what they leave: see `pieces/traces.py`.
    (0, "ticket desk", (9.55, 26.50), (0.56, 1.50, 0.94), 0.0),
    (0, "visitors' book", (2.90, 27.30), (0.52, 0.46, 1.05), 0.0),
    (0, "wet floor", (14.35, 24.85), (0.36, 0.36, 0.62), 0.0),
    (0, "bucket", (25.95, 20.20), (0.32, 0.32, 0.27), 0.0),
    # The ones who work there: see `ordinary.py`.
    (0, "coffee", (9.05, 7.63), (1.14, 0.50, 0.90), 0.0),
    (0, "plant", (0.62, 24.72), (0.50, 0.50, 1.10), 0.0),
    (0, "plant", (22.40, 25.40), (0.50, 0.50, 1.10), 0.0),
    (0, "litter bin", (9.42, 25.36), (0.31, 0.31, 0.36), 0.0),
    (0, "crate", (23.70, 36.86), (1.30, 0.90, 0.92), 0.0),
)
# Which way it was left looking, in degrees: to where he went.
CHAIR_TURN = 131
# The display cases, in the order of their history: number, what is in it, its
# middle, and whether it stands along the plan's x or y.
CASE = (0.92, 0.66, 1.34)
CASES = (
    (20, "crank calculator", (3.0, 10.3), "x"),
    (21, "giant relay", (9.2, 12.3), "y"),
    # Both by the way to the tapes and running: the guard walks between them.
    (22, "paper tape", (7.3, 24.3), "y"),
    (23, "magnetic drum", (5.2, 21.6), "y"),
    (24, "transistor", (8.4, 35.1), "x"),
    (25, "open disc", (11.8, 35.1), "x"),
    (26, "wooden mouse", (15.6, 30.0), "x"),
    (27, "first microprocessor", (18.4, 35.1), "x"),
    (28, "floppy discs", (22.0, 34.6), "x"),
    (29, "suitcase computer", (13.0, 21.4), "y"),
    (30, "compact disc", (13.0, 16.4), "y"),
    (31, "modem", (15.8, 11.1), "x"),
    # In line with the door and the last case: the one everybody looks for.
    (34, "the first message of Linux", (20.0, 11.1), "x"),
    (32, "old graphics card", (24.2, 11.1), "x"),
    (33, "memory stick", (27.0, 17.6), "y"),
    (35, "wafer", (27.0, 21.6), "y"),
)
LAST_CASE = (20.0, 18.0)
LAST_CASE_SIZE = (1.30, 1.30, 2.10)
# A face of it, and not an edge, to where one stands at the end.
LAST_CASE_TURN = math.radians(45)
# The round stone it stands on, wide enough for whoever walks round it: its radius. See
# `ending.rs`, that has it too.
ISLAND = 3.35


def thing(number):
    return next(entry for entry in THINGS if entry[0] == number)


def footprints():
    """What a person bumps into: (name, left, bottom, right, top)."""
    half, found = THICK / 2, []
    for axis, across, start, end, _high, holes in WALLS:
        solid, here = [], start
        for low, high, sill, _head in sorted(holes):
            if sill <= 0.01:
                solid.append((here, low))
                here = high
        for a, b in [*solid, (here, end)]:
            if axis == "x":
                found.append(("wall", a, across - half, b, across + half))
            else:
                found.append(("wall", across - half, a, across + half, b))
    for _number, name, (x, y), (wide, deep, _tall), up in THINGS:
        # What hangs over the head or lies flat on the floor is no obstacle.
        if up < 1.9 and name not in ("leak", "lifted floor tile"):
            found.append((name, x - wide / 2, y - deep / 2, x + wide / 2, y + deep / 2))
    for _number, name, (x, y), along in CASES:
        wide, deep = CASE[:2] if along == "x" else CASE[1::-1]
        found.append((name, x - wide / 2, y - deep / 2, x + wide / 2, y + deep / 2))
    x, y = LAST_CASE
    wide, deep, _tall = LAST_CASE_SIZE
    found.append(("last case", x - wide / 2, y - deep / 2, x + wide / 2, y + deep / 2))
    # The two doors that stay shut.
    found.append(("shut door", 27.9, 31.6, 28.1, 34.0))
    found.append(("shut door", 27.9, 13.2, 28.1, 15.6))
    return found


def clearance(x, y):
    """How far the nearest thing is, and which one it is."""
    best = (math.inf, "")
    for name, left, bottom, right, top in footprints():
        away = math.hypot(max(left - x, 0, x - right), max(bottom - y, 0, y - top))
        best = min(best, (away, name))
    return best
