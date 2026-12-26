"""The rooms the round doesn't go into, as the engine is told of them besides their shapes:
where each is, what one bumps into in it, how bright it is seen and which of the museum's doors
is taken away to get in. In the metres of the plan; `apart.rs` reads it.

    python3 tools/museum/apart.py        checks it
"""

import math

import baths
import gallery
import hall
import numpy as np
import plan
import servers
import stairs
from heap import walked

MAGIC = b"SILUX APART 1\0\0\0"
# How bright each is seen by whoever walks in it, as `museum.BRIGHT` is for the others: a
# guess, until its light is seen.
BRIGHT = {"hall": 2.3, "baths": 2.0, "servers": 2.9, "gallery": 1.8, "stairs": 2.7}
# The ones where something happens when one comes in, as `pilots.rs` numbers them.
WHICH = {"servers": 1}
# Those with stairs, and what was where they are: nothing of it is put back round the hole.
FLOORS = {"gallery": gallery.floors, "stairs": stairs.floors}
GONE = {"gallery": ("sheet", "dark")}
WALL = plan.THICK
# Of the museum, all that is between these two corners goes: a door with its panes, and not
# its frame, that stays. The one of the servers, and the one of the hall in the guard's room.
DOORS = {
    "servers": [(27.86, 13.20, 0.0, 28.0 + WALL, 15.60, 2.42)],
    "hall": [(10.0 - WALL / 2 - 0.02, 3.30, 0.0, 10.0 + WALL / 2 + 0.02, 4.50, 2.32)],
    "baths": [],
    "gallery": gallery.ways(),
    "stairs": stairs.ways(),
}
SIZES = {
    # It is inside of the courtyard, that already says how bright it is seen: only its stairs.
    "gallery": (gallery.X - 0.01, gallery.Y - 0.01, gallery.X + 0.01, gallery.Y + 0.01),
    "servers": (0.0, -servers.WIDE / 2, servers.LONG, servers.WIDE / 2),
    "hall": (0.0, 0.0, hall.LONG, hall.WIDE),
    "baths": (0.0, 0.0, baths.LONG, baths.WIDE),
    "stairs": (stairs.WEST, stairs.SOUTH, stairs.EAST, stairs.ENDS),
}
SOLID = {
    "servers": servers.solid, "hall": hall.solid, "baths": baths.solid, "gallery": gallery.solid,
    "stairs": stairs.solid,
}  # fmt: skip
HERE = (0.0, 0.0), 0.0
PLACES = {
    "servers": plan.SERVERS, "hall": plan.HALL, "baths": plan.BATHS, "gallery": HERE, "stairs": HERE
}  # fmt: skip
# Which room each is gone into from.
FROM = {"hall": "guard", "baths": "hall", "servers": "courtyard", "stairs": "servers"}


def placed(room, box):
    """A rectangle of the room, in the plan: they are all turned by whole quarters."""
    (x, y), turn = PLACES[room]
    c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
    corners = [(c * a - s * b + x, s * a + c * b + y) for a, b in (box[:2], box[2:])]
    return (*np.min(corners, axis=0).tolist(), *np.max(corners, axis=0).tolist())


def ground(room):
    """All of it, as the engine reads it: how many of each, and the numbers one after
    another in the metres of the scene."""
    dx, dy = plan.FIRST_CASE

    def moved(box):
        left, bottom, right, top = placed(room, box)
        return [left - dx, bottom - dy, right - dx, top - dy]

    solid = [moved(box) for box in SOLID[room]()]
    ways = [[a - dx, b - dy, low, c - dx, d - dy, top] for a, b, low, c, d, top in DOORS[room]]
    head = [*moved(SIZES[room]), BRIGHT[room], WHICH.get(room, 0), 0.0, 0.0]
    floors = []
    for kind, a, b, c, d, *rest in FLOORS.get(room, list)():
        # What a spiral has after its middle is how far from it, and not where.
        ends = (c, d) if kind == 3 else (c - dx, d - dy)
        floors.append([kind, a - dx, b - dy, *ends, *rest])
    numbers = [*head, *(v for part in (solid, floors, ways) for one in part for v in one)]
    return (len(solid), len(floors), len(ways)), numbers


def check():
    """One gets from the guard's chair to every room, and they don't get into each other."""
    boxes = {room: placed(room, SIZES[room]) for room in SIZES}
    boxes |= {name: box[:4] for name, box in plan.ROOMS.items()}
    for room in SIZES:
        a, b, c, d = boxes[room]
        for other, (e, f, g, h) in boxes.items():
            if other != room and room != "gallery":
                over = min(c, g) - max(a, e) > 0.02 and min(d, h) - max(b, f) > 0.02
                assert not over, f"the {room} is in the {other}"
        (many, floors, ways), numbers = ground(room)
        assert len(numbers) == 8 + 4 * many + 8 * floors + 6 * ways and np.isfinite(numbers).all()
        assert room != "baths" or not ways
    # As `Museum.joined` leaves it: the doors cut out of what there was before.
    solid = [entry[1:] for entry in plan.footprints()]
    for room, start, end in (
        ("hall", (8.6, 3.9), (11.4, 3.9)),
        ("baths", (21.0, 2.3), (24.0, 2.2)),
        ("servers", (26.6, 14.4), (36.0, 14.4)),
        ("stairs", (36.0, 14.4), (41.6, 16.9)),
    ):
        doors = [(a, b, c, d) for a, b, _low, c, d, _top in DOORS[room]]
        # These two have a door from the one before, that isn't the museum's to open.
        shut = room not in ("baths", "stairs")
        assert not shut or not walked(solid, start)(*end), f"the {room} was open already"
        solid = [piece for box in solid for piece in without(box, doors)]
        solid += [placed(room, box) for box in SOLID[room]()]
        assert walked(solid, start)(*end), f"nobody gets into the {room} from the {FROM[room]}"
    print("one gets to every room, by its door")


def without(box, doors):
    """What is left of something with those doors in it."""
    left = [box]
    for a, b, c, d in doors:
        cut = []
        for e, f, g, h in left:
            m, n, o, p = max(a, e), max(b, f), min(c, g), min(d, h)
            if m >= o or n >= p:
                cut.append((e, f, g, h))
                continue
            pieces = [(e, f, m, h), (o, f, g, h), (m, f, o, n), (m, p, o, h)]
            cut += [q for q in pieces if q[2] - q[0] > 1e-3 and q[3] - q[1] > 1e-3]
        left = cut
    return left


if __name__ == "__main__":
    check()
