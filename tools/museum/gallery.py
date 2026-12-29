"""The balcony of the courtyard, for one to walk on it: where the spiral stairs get to it, the gate
in its railing, what there is at each of its ends, and all one can stand on.

    python3 tools/museum/gallery.py        checks it: that one gets from the ground to both
                                           ends, and nobody falls

Only numbers, in the metres of the plan. `gallery_room.py` makes it in Blender, `apart.py`
tells the engine, and `floors.rs` walks on it as `stood` does here.
"""

import math

import covered
import numpy as np
import plan
import sheeted
from heap import Heap, bent

LEFT, BOTTOM, RIGHT, TOP, UNDER = plan.BALCONY
# How high its floor is, and how high its rail, over that.
UP, RAIL = UNDER + 0.22, 0.955
X, Y, NEAR, FAR, BEGINS, GOES, RISES = plan.SPIRAL
# The gate in the railing, from where to where; and how much of the last turn has no railing
# of its own, for one to get off it.
GATE, OFF = (14.62, 15.47), 33.0
# A wall's face, and how much nearer than its floor one doesn't get to an edge.
FACE, EDGE = plan.THICK / 2, 0.24
# What there is under the sheets: where, and how it is turned.
THINGS = {
    # By the spiral stairs, for whoever comes down them to see it on their way.
    "plotter": ((12.66, 21.55), 90.0),
    "writer": ((27.34, 18.60), 180.0),
    "arcade": ((27.26, 16.55), 180.0),
}


def landing(x):
    """How far out the plate between the last step and the balcony gets, there: up to the
    steps, and then slanting to its rail."""
    ends = X + FAR * math.cos(math.radians(90 - OFF))
    if x <= ends:
        return Y + math.sqrt(max(FAR**2 - (x - X) ** 2, 0.0))
    corner = Y + FAR * math.sin(math.radians(90 - OFF))
    return corner + (x - ends) * 0.35


def made():
    heap = Heap(long=20.0, along=0)
    iron, wood, brass = "stair iron", "stair rail", "stair brass"
    # The plate, of iron with ribs across for nobody to slip.
    xs = np.linspace(X, GATE[1] + 0.03, 40)
    for up, turned in ((UP, False), (UP - 0.016, True)):
        heap.sheet(iron, [[(x, landing(x), up) for x in xs], [(x, TOP + 0.004, up) for x in xs]], turned=not turned)  # fmt: skip
    front = [[(x, landing(x), up) for x in xs] for up in (UP - 0.016, UP)]
    heap.sheet(iron, front)
    for x in np.arange(X + 0.03, GATE[1], 0.026):
        heap.block(iron, (x - 0.004, landing(x) + 0.012, UP), (x + 0.004, TOP - 0.004, UP + 0.0035), 0.0012)  # fmt: skip
    for x in (X + 0.05, GATE[1] - 0.02):
        heap.pipe(iron, [(x, landing(x) + 0.02, UP - 0.03), (x, TOP - 0.01, UP - 0.16)], 0.011, 8)
    # The posts of the gate, that take the ends of the railing that was cut.
    ball = [(0.030, 0.0), (0.036, 0.006), (0.020, 0.016), (0.034, 0.036), (0.034, 0.052), (0.018, 0.070), (0.0, 0.074)]  # fmt: skip
    for x in GATE:
        heap.block(iron, (x - 0.032, TOP - 0.032, UP), (x + 0.032, TOP + 0.032, UP + RAIL + 0.06), 0.005)  # fmt: skip
        heap.turned(brass, (x, TOP, UP + RAIL + 0.06), ball, 20)
    # From the last bar of the stairs to the right post; and across from the post they turn
    # round to the left one, over the end of the last step.
    r, a = FAR - 0.028, math.radians(90 - OFF)
    ends = (X + r * math.cos(a), Y + r * math.sin(a))
    corner = (GATE[1], landing(GATE[1]) + 0.02)
    handrail(heap, [ends, corner, (GATE[1], TOP - 0.03)], iron, wood)
    handrail(heap, [(X + 0.012, Y + 0.05), (X + 0.012, TOP - 0.03)], iron, wood)
    return heap


def railing():
    """The one all round the balcony, as it is with no gate in it: with a post at each corner
    and four more to a side, each with its ball. None is where the gate goes."""
    heap = Heap(long=7.0, along=0)
    iron, wood, brass = "balcony iron", "balcony rail", "balcony brass"
    corners = [(LEFT, BOTTOM), (RIGHT, BOTTOM), (RIGHT, TOP), (LEFT, TOP)]
    ball = [(0.024, 0.0), (0.029, 0.005), (0.016, 0.013), (0.027, 0.029), (0.027, 0.042), (0.014, 0.056), (0.0, 0.059)]  # fmt: skip
    for one, other in zip(corners, [*corners[1:], corners[0]]):
        handrail(heap, [one, other], iron, wood, brass)
        for k in range(5):
            x, y = (a + (b - a) * k / 5 for a, b in zip(one, other))
            heap.block(iron, (x - 0.026, y - 0.026, UP), (x + 0.026, y + 0.026, UP + RAIL + 0.045), 0.004)  # fmt: skip
            heap.block(iron, (x - 0.045, y - 0.045, UP), (x + 0.045, y + 0.045, UP + 0.014), 0.003)
            # The four bolts it is held to the stone by.
            for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                heap.turned(iron, (x + u * 0.0355, y + v * 0.0355, UP + 0.014), [(0.0068, 0.0), (0.0068, 0.0040), (0.0056, 0.0052), (0.0, 0.0052)], -6)  # fmt: skip
            heap.turned(brass, (x, y, UP + RAIL + 0.045), bent(ball, 4), 18)
    edging(heap, iron)
    return heap


def edging(heap, iron):
    """What the bars stand on, for none of them to end in the air: a flat of iron all along the
    edge, and before it a nosing of the same stone as the floor, that sticks out."""
    out, thick, half, high = 0.055, 0.060, 0.021, 0.008
    # The stairs' plate gets to the edge there, at the height of the floor.
    gone = (X - 0.03, GATE[1] + 0.06)
    for side, y in ((1, BOTTOM), (-1, TOP)):
        a, b = sorted((y, y + side * out))
        parts = ((LEFT, RIGHT),) if side > 0 else ((LEFT, gone[0]), (gone[1], RIGHT))
        for one, other in parts:
            heap.block("stone", (one, a, UP - thick), (other, b, UP - 0.0006), 0.010)
            heap.block(iron, (one, y - half, UP), (other, y + half, UP + high), 0.002)
    for side, x in ((1, LEFT), (-1, RIGHT)):
        a, b = sorted((x, x + side * out))
        heap.block("stone", (a, BOTTOM + out, UP - thick), (b, TOP - out, UP - 0.0006), 0.010)
        heap.block(iron, (x - half, BOTTOM + half, UP), (x + half, TOP - half, UP + high), 0.002)


# What a hand goes round, seen from its end: across and up from its middle, in metres. Round over
# the top, a groove at each side for the fingers, and flat under it, where the iron is.
GRIP = [
    *((0.0290 * math.copysign(abs(math.cos(a)) ** 0.8, math.cos(a)), 0.0200 * math.sin(a) ** 0.85) for a in np.linspace(0, math.pi, 15)),
    (-0.0278, -0.0055), (-0.0246, -0.0085), (-0.0246, -0.0115), (-0.0262, -0.0145), (-0.0240, -0.0180),
    (0.0240, -0.0180), (0.0262, -0.0145), (0.0246, -0.0115), (0.0246, -0.0085), (0.0278, -0.0055),
]  # fmt: skip
FLAT_BAR = [(0.0130, 0.0030), (0.0120, 0.0040), (-0.0120, 0.0040), (-0.0130, 0.0030), (-0.0130, -0.0030), (-0.0120, -0.0040), (0.0120, -0.0040), (0.0130, -0.0030)]  # fmt: skip
# Where a bar is welded, its bead; and the knop that is halfway up it.
BEAD = [(0.0126, 0.0), (0.0128, 0.0025), (0.0108, 0.0060), (0.0082, 0.0085), (0.0070, 0.0120)]
KNOP = [(0.0070, -0.0190), (0.0102, -0.0150), (0.0084, -0.0105), (0.0118, -0.0060), (0.0136, 0.0), (0.0118, 0.0060), (0.0084, 0.0105), (0.0102, 0.0150), (0.0070, 0.0190)]  # fmt: skip


def along(heap, mat, way, shape, up, size=1.0):
    """Something of the same section through those places, all as high: shut at its ends, and
    where it turns both parts are cut to half of what it does."""
    way = np.array(way, float)
    goes = np.diff(way, axis=0)
    goes /= np.linalg.norm(goes, axis=1, keepdims=True)
    rings, many = [], len(shape)
    for k, place in enumerate(way):
        before, after = goes[max(k - 1, 0)], goes[min(k, len(goes) - 1)]
        one, other = (np.array([w[1], -w[0]]) for w in (before, after))
        aside = (one + other) / (1 + one @ other)
        rings += [(*(place + aside * u * size), up + v * size) for u, v in shape]
    faces = [(r * many + k, r * many + (k + 1) % many, (r + 1) * many + (k + 1) % many, (r + 1) * many + k) for r in range(len(way) - 1) for k in range(many)]  # fmt: skip
    ends = [tuple(range(many))[::-1], tuple(range((len(way) - 1) * many, len(way) * many))]
    # As it is told it goes round as a clock does from one end: from the other it is outwards.
    heap.add(mat, rings, [face[::-1] for face in (*faces, *ends)])


def handrail(heap, way, iron, wood, brass=None):
    """A handrail along that way, as high as the one of the balcony, with its bars. With `brass`,
    a ring at each end of every length of it, where it goes into a post."""
    top = UP + RAIL
    along(heap, wood, way, GRIP, top + 0.0015)
    along(heap, iron, way, FLAT_BAR, top - 0.0205)
    along(heap, iron, way, FLAT_BAR, UP + 0.09)
    for one, other in zip(way, way[1:]):
        (a, b), (c, d) = one, other
        if brass:
            goes = np.array([c - a, d - b]) / math.hypot(c - a, d - b)
            for k in range(6):
                middle = np.array([a, b]) + (np.array([c, d]) - (a, b)) * k / 5
                for side in ((1,) if k == 0 else (-1,) if k == 5 else (-1, 1)):
                    near, far = middle + goes * side * 0.024, middle + goes * side * 0.046
                    along(heap, brass, sorted((near, far), key=lambda p: p @ goes), GRIP, top + 0.0015, 1.07)  # fmt: skip
        many = max(round(math.hypot(c - a, d - b) / 0.105), 1)
        for k in range(many + 1):
            x, y = a + (c - a) * k / many, b + (d - b) * k / many
            heap.pipe(iron, [(x, y, UP + 0.005), (x, y, top - 0.02)], 0.0070, 8)
            heap.turned(iron, (x, y, UP + 0.0080), BEAD, -10)
            heap.turned(iron, (x, y, top - 0.0245), BEAD, -10, "-z")
            for high in (0.50,) if k % 2 else (0.36, 0.64):
                heap.turned(iron, (x, y, UP + high), KNOP, -10)


def solid():
    """Nothing on the ground is in the way: under the steps there is no room for a head, and
    that is enough to go round them."""
    return []


def floors():
    """What one stands on, as `floors.rs` reads it, in the plan's metres."""
    west, east, north = 12 + FACE + 0.03, 28 - FACE - 0.03, 26 - FACE - 0.03
    # Up to what there is at each end, and as far from it as from a wall.
    ends = THINGS["plotter"][0][1] + 0.83 + 0.03, THINGS["writer"][0][1] + 0.47 + 0.03
    return [
        [0, west, TOP, east, north, UP, 0, 0],
        [0, west, ends[0], LEFT, north, UP, 0, 0],
        [0, RIGHT, ends[1], east, north, UP, 0, 0],
        [0, X, TOP - 0.50, GATE[1] + 0.03, TOP + 0.05, UP, 0, 0],
        [3, X, Y, NEAR, FAR, math.radians(BEGINS), math.radians(GOES), UP],
    ]


def ways():
    """What is taken away of the museum: the railing where the gate is."""
    return [(GATE[0], TOP - 0.10, UP + 0.02, GATE[1], TOP + 0.10, UP + 1.10)]


def heights(there):
    """Every floor there is there: a spiral can go over itself."""
    x, y = there
    found = [0.0]
    for kind, *v in floors():
        if kind == 0 and v[0] <= x <= v[2] and v[1] <= y <= v[3]:
            found.append(v[4])
        elif kind == 3 and v[2] <= math.hypot(x - v[0], y - v[1]) <= v[3]:
            gone = (math.atan2(y - v[1], x - v[0]) - v[4]) % (2 * math.pi)
            while gone <= v[5]:
                found.append(v[6] * gone / v[5])
                gone += 2 * math.pi
    return found


def stands(there, foot, step=0.36, tall=1.80):
    """How high one's feet are there, coming from that high; or nothing, if they can't be."""
    all_ = heights(there)
    up = max((each for each in all_ if each <= foot + step), default=None)
    if up is None or up < foot - step or any(up + step < each < up + tall for each in all_):
        return None
    return up


def stood(there, foot):
    """The same for somebody, who takes some room."""
    up, (x, y) = stands(there, foot), there
    sides = ((x + EDGE, y), (x - EDGE, y), (x, y + EDGE), (x, y - EDGE))
    return up if up is not None and all(stands(one, up) is not None for one in sides) else None


def walked(start, step=0.04):
    """Everywhere one gets to from the ground there, going round what stands on it, and how
    high."""
    import details

    solid = np.array([box[1:] for box in [*plan.footprints(), *details.footprints()]])

    def is_free(x, y, up):
        if up > 2.6:
            return True
        across = np.maximum(np.maximum(solid[:, 0] - x, x - solid[:, 2]), 0)
        along = np.maximum(np.maximum(solid[:, 1] - y, y - solid[:, 3]), 0)
        return (np.hypot(across, along) >= 0.27).all()

    begins = (round(start[0] / step), round(start[1] / step))
    found, left = {(*begins, 0): 0.0}, [(*begins, 0.0)]
    while left:
        i, k, foot = left.pop()
        for a, b in ((i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)):
            x, y = a * step, b * step
            if not (12.0 < x < 28.0 and 10.0 < y < 26.0):
                continue
            up = stood((x, y), foot)
            # By the turn of the stairs one is in, too.
            if up is None or (a, b, round(up)) in found or not is_free(x, y, up):
                continue
            found[a, b, round(up)] = up
            left.append((a, b, up))
    return [(a * step, b * step, up) for (a, b, _turn), up in found.items()]


def check():
    """One gets up to both ends and into nothing, and comes back; nobody is ever where there
    is no floor; and how much there is."""
    heap = made()
    places = np.array(walked((17.0, 21.0)))
    upstairs = places[places[:, 2] > UP - 0.01]
    assert len(upstairs), "nobody gets up"
    for name, x, y in (("plotter", 12.66, 22.75), ("writer", 27.34, 19.45), ("north", 20.0, 25.3)):
        near = np.hypot(upstairs[:, 0] - x, upstairs[:, 1] - y).min()
        assert near < 0.10, f"nobody gets to the {name}: {near:.2f} m away"
    inside = (upstairs[:, 0] > LEFT + 0.02) & (upstairs[:, 0] < RIGHT - 0.02) & (upstairs[:, 1] < TOP - 0.02)  # fmt: skip
    on_the_way = np.hypot(upstairs[:, 0] - X, upstairs[:, 1] - Y) < 1.9
    assert not (inside & ~on_the_way).any(), "somebody walks on the air"
    # What is under the sheets, with them on, is between the wall and the railing's posts.
    covered.falls.COARSER = 2.2
    for name, ((x, y), turn) in THINGS.items():
        heap_of_it = Heap()
        covered.EVERY[name](heap_of_it)
        points = np.concatenate([p for verts, _f in heap_of_it.parts.values() for p in verts])
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        across = x + c * points[:, 0] - s * points[:, 1]
        low, high = (12 + FACE, LEFT - 0.045) if x < 20 else (RIGHT + 0.045, 28 - FACE)
        assert low < across.min() and across.max() < high, (name, across.min(), across.max())
    # Nothing of what waits there already is in the way of whoever walks, nor in these.
    for name, (x, y), _turn in sheeted.WAITING:
        near = np.hypot(upstairs[:, 0] - x, upstairs[:, 1] - y).min()
        assert near > 0.75, f"one bumps into the {name} at {x}, {y}: {near:.2f} m away"
        for other, ((a, b), _way) in THINGS.items():
            assert math.hypot(x - a, y - b) > 1.6, f"the {name} is in the {other}"
    for number, name, (x, y), (wide, deep, tall), _up in plan.THINGS:
        for a in np.linspace(x - wide / 2, x + wide / 2, 9):
            for b in np.linspace(y - deep / 2, y + deep / 2, 9):
                # Under a step there is room for what is low.
                over = min(heights((a, b))[1:], default=9.0) - 0.25
                assert over > tall, f"the stairs are on the {name} ({number})"
    middle = places[(places[:, 2] > 1.0) & (places[:, 2] < UP - 1.0)]
    print(f"{heap.triangles()} triangles; {len(middle)} places on the stairs, {len(upstairs)} up")


if __name__ == "__main__":
    check()
