"""The great museum's floor plan, in metres, with the same nought as `plan.py`: the last case, the
great machine and the guard's desk are where they were. Only what is built of it so far has a
module of its own; the rest is here for the small museum on the counter and for the ways in.

    python3 tools/museum/great.py        checks it
"""

THICK = 0.24
# name: left, bottom, right, top, how high.
ROOMS = {
    "office": (0.0, 0.0, 5.60, 5.40, 3.0),
    "passage": (0.0, 5.64, 5.84, 8.0, 3.0),
    "hall": (5.84, 0.0, 22.24, 8.0, 4.2),
    "baths": (22.48, 0.30, 27.88, 4.50, 2.9),
    "valves": (0.0, 8.24, 10.0, 22.50, 4.6),
    "tapes": (0.0, 28.12, 19.0, 37.6, 4.2),
    "courtyard": (10.24, 8.24, 29.76, 27.76, 9.4),
    "servers": (30.12, 12.8, 44.12, 16.0, 3.0),
}
# The doors on the ground, by the middle of their wall: along which axis it runs, where it stands
# on the other one, from, to and how high.
STREET = ("x", -0.12, 15.0, 17.4, 2.95)
OFFICE = ("x", 5.52, 3.90, 4.90, 2.10)
BATHS = ("y", 22.36, 1.85, 2.75, 2.12)
COURTYARD = ("x", 8.12, 18.0, 22.0, 3.30)
VALVES = ("x", 8.12, 3.50, 5.60, 2.60)
# The hatch the guard sees who comes in by: from, to, sill and head, in the wall of the office.
HATCH = ("y", 5.72, 2.75, 4.05, 1.26, 2.10)
# The window of the office, on the street the moon comes from.
WINDOW = ("y", -0.12, 3.65, 4.75, 1.00, 2.40)
# Where the last case is, and the middle of the way from the street to it.
LAST_CASE = (20.0, 18.0)

# The walls, as those of `plan.WALLS`: axis, where it stands, from, to, how high, and its
# openings: from, to, sill, head.
WALLS = (
    ("x", -0.12, 0.0, 22.24, 4.2, ((15.0, 17.4, 0.0, 2.95),)),
    ("y", -0.12, 0.0, 37.6, 4.4, ((3.65, 4.75, 1.0, 2.4), (13.0, 14.6, 3.1, 4.2), (15.6, 17.2, 3.1, 4.2), (18.2, 19.8, 3.1, 4.2), (28.8, 30.2, 1.2, 3.6), (33.8, 35.2, 1.2, 3.6))),
    ("y", 5.72, 0.0, 5.52, 3.2, ((2.75, 4.05, 1.26, 2.10),)),
    ("x", 5.52, 0.0, 5.72, 3.2, ((3.90, 4.90, 0.0, 2.1),)),
    ("x", 8.12, 0.0, 30.0, 4.4, ((3.50, 5.60, 0.0, 2.6), (18.0, 22.0, 0.0, 3.3))),
    ("y", 22.36, 0.0, 8.0, 4.2, ((1.85, 2.75, 0.0, 2.1),)),
    ("x", 0.18, 22.4, 28.0, 3.0, ()),
    ("x", 4.62, 22.4, 28.0, 3.0, ()),
    ("y", 28.0, 0.3, 4.6, 3.0, ()),
    ("y", 10.12, 8.0, 28.0, 4.4, ((9.0, 11.0, 0.0, 2.6), (13.2, 22.2, 0.5, 3.6), (25.0, 27.0, 0.0, 2.6))),
    ("x", 22.62, 0.0, 10.0, 4.4, ((1.6, 2.5, 0.0, 2.1), (5.0, 7.4, 0.0, 2.6))),
    ("y", 4.36, 22.6, 28.0, 4.4, ()),
    ("x", 28.0, 0.0, 28.0, 4.4, ((4.7, 7.1, 0.0, 2.6), (15.2, 18.0, 0.0, 3.0))),
    ("x", 37.6, 0.0, 28.0, 4.2, ()),
    ("y", 28.1, 28.0, 37.6, 4.2, ()),
    ("y", 19.12, 28.0, 37.6, 4.2, ((32.4, 33.6, 0.0, 2.1),)),
    ("y", 29.88, 8.0, 28.0, 4.4, ((13.2, 15.6, 0.0, 2.4),)),
    ("x", 12.68, 30.0, 44.2, 3.1, ()),
    ("x", 16.10, 30.0, 44.2, 3.1, ()),
    ("y", 44.24, 12.7, 16.1, 3.1, ()),
)  # fmt: skip


def check():
    """No two rooms are in the same place, and every door is in a wall that has it."""
    rooms = list(ROOMS.items())
    for n, (one, a) in enumerate(rooms):
        for other, b in rooms[n + 1 :]:
            apart = min(a[2], b[2]) - max(a[0], b[0]) <= 0 or min(a[3], b[3]) - max(a[1], b[1]) <= 0
            assert apart, (one, other)
    for door in (STREET, OFFICE, BATHS, COURTYARD, VALVES):
        axis, across, start, end, _high = door
        walls = [w for w in WALLS if w[0] == axis and w[1] == across]
        holes = [hole[:2] for wall in walls for hole in wall[5]]
        assert (start, end) in holes, door
    print(f"{len(ROOMS)} rooms and {len(WALLS)} walls")


if __name__ == "__main__":
    check()
