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
SKYLIGHT = (14.6, 12.6, 25.4, 23.4)
BALCONY = (13.2, 11.2, 26.8, 24.8, 4.3)
# The spiral staircase up to it: its post, from how far to how far from it its steps go, where
# the first one is, how far round it goes to the left going up, in degrees, and how high. It
# ends looking north, where the balcony is.
SPIRAL = (14.55, 23.45, 0.075, 1.30, 0.0, 450.0, BALCONY[4] + 0.22)

# The rooms that go apart (`room_to_engine.py`): where the nought of each is, and how it is
# turned, in degrees. The servers, behind the door with the blue light; the hall, past the
# guard's room; and the lavatories, past the hall.
SERVERS = ((28.0 + 0.24, 14.4), 0.0)
HALL = ((10.0 + 0.24, 0.0), 0.0)
BATHS = ((10.24 + 12.0 + 0.24, 0.30), 0.0)

# The hole behind the way out, for its stairs to be seen through the panes of the door.
PEEP = (8.50, 9.20, 1.25, 1.95)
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
        ((4.0, 6.4, 0.0, 2.8), PEEP, (13.2, 17.6, 0.6, 3.2), (18.8, 21.6, 0.0, 3.0)),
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
# What there is between the rooms: behind the glass of the courtyard, and the way to it from
# the tapes. And how high its ceiling is.
BETWEEN = ((10.0, 8.0, 12.0, 28.0), (12.0, 26.0, 28.0, 28.0))
BETWEEN_HIGH = 4.6


def reach(which):
    """From where to where the floor and the ceiling of a room go, or those of what is
    between them, by its number. To the middle of a wall there is something else behind,
    under the strip of brass if it has a door: any further, and the two floors would be in
    the same place. And under all of a wall that has only the night on its other side."""
    rooms = {**ROOMS, **dict(enumerate(BETWEEN))}
    left, bottom, right, top = rooms.pop(which)[:4]
    if which not in ROOMS:
        return left, bottom, right, top
    more = THICK / 2 - 0.01
    beside = [each[:4] for each in rooms.values()]
    over_x = [each for each in beside if each[0] < right and each[2] > left]
    over_y = [each for each in beside if each[1] < top and each[3] > bottom]
    return (
        left - more * all(each[2] != left for each in over_y),
        bottom - more * all(each[3] != bottom for each in over_x),
        right + more * all(each[0] != right for each in over_y),
        top + more * all(each[1] != top for each in over_x),
    )


def seen(x, y, z):
    """Whether somebody can get to see that place: in a room or between two, or in the hole
    of a door or a window; not inside a wall, nor under a floor or over a ceiling."""
    if z < 0:
        return False
    half = THICK / 2
    for axis, across, start, end, high, holes in WALLS:
        along, off = (x, abs(y - across)) if axis == "x" else (y, abs(x - across))
        if off < half and start - half <= along <= end + half and z <= high:
            # A door has its frame, and what is behind it isn't seen.
            return any(
                a + 0.022 <= along <= b - 0.022 and low <= z <= top for a, b, low, top in holes
            )
    spaces = [*ROOMS.values(), *((*each, BETWEEN_HIGH) for each in BETWEEN)]
    return any(a <= x <= c and b <= y <= d and z < high for a, b, c, d, high in spaces)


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
    # Where the guard goes by, near enough to read what it types.
    (12, "teletype", (21.50, 30.05), (0.65, 0.60, 0.95), 0.0),
    (13, "stacked discs", (26.0, 36.0), (0.75, 0.75, 1.10), 0.0),
    # Between four joints of the floor, that repeats from the first case every 60 cm.
    (14, "lifted floor tile", (15.5, 33.7), (0.60, 0.60, 0.04), 0.0),
    (15, "standing fan", (10.6, 30.4), (0.45, 0.45, 1.35), 0.0),
    (16, "home computer", (26.5, 30.3), (0.90, 1.20, 1.20), 0.0),
    (17, "wall of chips", (26.8, 25.6), (1.80, 0.20, 1.60), 0.9),
    (18, "mop bucket", (13.2, 25.2), (0.40, 0.30, 0.45), 0.0),
    # Over the pool of the fountain, for its rings to be seen.
    (19, "leak", (21.75, 20.05), (0.10, 0.10, 0.02), 0.0),
    # The stairs behind the way out, on the tapes' side of the wall.
    (0, "stairs", (8.85, 28.72), (1.70, 1.20, 4.2), 0.0),
    # Where the guard left it as he got up: out of the way of the round.
    (0, "guard's chair", (2.54, 1.80), (0.58, 0.58, 0.90), 0.0),
    (0, "guard's heater", (1.62, 2.60), (0.44, 0.44, 0.36), 0.0),
    # Behind the rope, before the great machine: see `pieces/great_machine.py`.
    (0, "operator's desk", (1.43, 14.34), (0.58, 1.52, 1.02), 0.0),
    (0, "operator's chair", (1.88, 14.43), (0.50, 0.50, 0.82), 0.0),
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
    (0, "plant", (27.35, 10.75), (0.50, 0.50, 1.10), 0.0),
    (0, "litter bin", (9.42, 25.36), (0.31, 0.31, 0.36), 0.0),
    (0, "crate", (23.70, 36.86), (1.30, 0.90, 0.92), 0.0),
    # Whoever changes the tapes: see `pieces/tapes_work.py`.
    (0, "operator's table", (4.75, 37.12), (1.46, 0.66, 1.15), 0.0),
    (0, "trolley", (5.85, 35.50), (0.86, 0.62, 0.95), 0.0),
    (0, "open boxes", (3.42, 36.35), (0.62, 1.10, 0.55), 0.0),
    # What is being got ready behind the shut door: see `corners.py`.
    (0, "ladder and paint", (27.35, 36.35), (0.60, 1.20, 1.10), 0.0),
)
# How far the trolley was left from being straight, in degrees.
TROLLEY_TURN = 20
# Which way it was left looking, in degrees: to where he went.
CHAIR_TURN = 131
# The heater looks at the chair, and this is where it is plugged in, on the wall behind it.
HEATER_TURN, HEATER_PLUG = 49, (THICK / 2, 3.30)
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
    # Beside the last case as it is seen from the door, and not behind it: its year is read
    # on coming in.
    (34, "the first message of Linux", (22.45, 11.1), "x"),
    (32, "old graphics card", (24.2, 11.1), "x"),
    (33, "memory stick", (27.0, 17.6), "y"),
    (35, "wafer", (27.0, 21.6), "y"),
)
# The last one stands on a fountain, in the middle of the courtyard: its middle, how high
# the stone under it is, half as wide as its glass is, and how tall. `ending.rs` has them
# too, and the water's.
LAST_CASE = (20.0, 18.0)
LAST_CASE_FOOT = 1.535
LAST_CASE_HALF, LAST_CASE_TALL = 0.700, 1.800
# A face of it, and not an edge, to where one stands at the end.
LAST_CASE_TURN = math.radians(45)
# The pool round it: how far its water gets, how far its parapet, how high this one is and
# how high the water. One walks round it, and never over it.
POOL, RIM, RIM_HIGH, WATER_LEVEL = 3.25, 3.62, 0.40, 0.24
# From how far of the middle there is water: up to there, it is the steps.
STEPS = 1.86
# The threads of water, first those of the drum into the bowl and then those of the bowl
# into the pool: how many, how far round the first is (as a share of what there is between
# two), how far from the middle and how high they leave, how fast outwards and up, how high
# what they fall on is, and how thick they are.
THREADS = (
    (10, 0.0, 0.680, 1.160, 1.00, 0.30, 0.756, 0.0085),
    (16, 0.5, 1.645, 0.810, 1.05, 0.05, WATER_LEVEL, 0.0105),
)


# The lanterns on the walls of the courtyard: where, how high their glass begins and how
# big it is. Those of the wall of the chips, at both sides of each year.
LANTERNS = (
    *((12.3, y) for y in (12.2, 24.2)),
    *((27.7, y) for y in (12.0, 19.6, 24.0)),
    *((x, 10.3) for x in (14.70, 16.68, 23.32, 25.30)),
    *((x, 25.7) for x in (18.2, 23.0)),
)
LANTERN_LOW, LANTERN_SIZE = 2.45, (0.16, 0.16, 0.30)
# The banners that hang from the balcony: where and which way each looks; and how wide, how long
# and from how high they are. They end lower than one's eyes: none, before a door. Nor in the
# corner by the first message: from the foot of the spiral it was right behind the last case,
# dark and with an S of its own, and it was taken for the shade of the other.
BANNERS = (
    (13.32, 16.0, 90),
    (13.32, 20.6, 90),
    (26.68, 16.4, -90),
    (26.68, 20.2, -90),
    (13.78, 11.32, 180),
)
BANNER = (1.05, 3.25, 4.62)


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
    # The fountain is round, and these are straight: a slice of it each.
    x, y = LAST_CASE
    slices = 12
    for k in range(slices):
        low, high = (RIM * math.sin(math.pi * (n / slices - 0.5)) for n in (k, k + 1))
        half_way = (low + high) / 2
        wide = math.sqrt(RIM**2 - half_way**2)
        found.append(("fountain", x - wide, y + low, x + wide, y + high))
    # They end lower than one's eyes: nobody goes through one with their face.
    for x, y, turn in BANNERS:
        wide, deep = (BANNER[0] / 2, 0.03) if turn % 180 == 0 else (0.03, BANNER[0] / 2)
        found.append(("banner", x - wide, y - deep, x + wide, y + deep))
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
