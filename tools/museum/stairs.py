"""The service stairs, that go from behind the servers up to the balcony of the courtyard: bare
concrete, two flights in the dark, paint up to one's shoulder, a rail of iron, and up there a
passage with a skylight that ends in a door that was left open.

    python3 tools/museum/stairs.py        checks it: that one gets up, and nobody falls

Only numbers, in the metres of the plan. `stairs_room.py` makes it in Blender, `apart.py`
tells the engine and `floors.rs` walks on it.
"""

import math

import gallery
import numpy as np
import plan
import servers
from heap import Heap, turned_away

UP = gallery.UP
# The well: from where to where, and how high its ceiling is.
WEST, EAST = 28.0 + plan.THICK, 28.0 + plan.THICK + servers.LONG
SOUTH, NORTH, HIGH = 16.20, 17.66, 7.05
# The flights, as they are gone up: from the first step of each to its last, along x. Each
# has as many steps, and between both there is a landing.
STEPS, FIRST, LANDING, LAST = 13, (41.10, 37.20), (37.20, 36.00), (36.00, 32.10)
RISE, TREAD = UP / (2 * STEPS), (FIRST[0] - FIRST[1]) / STEPS
# The passage up there: how wide it is, how far north it goes, and its door to the balcony.
PASSAGE, ENDS = 29.52, 21.12
DOOR, DOOR_HIGH = (20.02, 20.98), 2.06
# The one it is gone into by, from the servers: along their wall, as `servers.SERVICE` says.
LOW_DOOR = tuple(WEST + x for x in servers.SERVICE[:2])
# How high the paint gets, over one's feet.
PAINT = 1.36


def over(x):
    """How high the line of the steps is, there: over the ground, the flights and all."""
    if x >= FIRST[0]:
        return 0.0
    if x > FIRST[1]:
        return UP / 2 * (FIRST[0] - x) / (FIRST[0] - FIRST[1])
    if x >= LAST[0]:
        return UP / 2
    if x > LAST[1]:
        return UP / 2 * (1 + (LAST[0] - x) / (LAST[0] - LAST[1]))
    return UP


def made():
    heap = Heap(long=3.6, along=0)
    _well(heap)
    _flights(heap)
    _passage(heap)
    _rails(heap)
    _doors(heap)
    _things(heap)
    return heap


def _painted(heap, points, inwards):
    """A wall along x, from the steps to the ceiling: paint, the line where it ends and plaster
    over it. `inwards`, which way it looks, along y."""
    y, xs = points
    foot = [over(x) - 0.02 for x in xs]
    line = [over(x) + PAINT for x in xs]
    for mat, low, high in (("stairs paint", foot, line), ("stairs line", line, [z + 0.030 for z in line]), ("stairs plaster", [z + 0.030 for z in line], [HIGH] * len(xs))):  # fmt: skip
        grid = [[(x, y, z) for x, z in zip(xs, row)] for row in (low, high)]
        heap.sheet(mat, grid, turned=inwards > 0)


def _well(heap):
    """Its walls, as they go up with the steps, its ceiling with a skylight as big as a table,
    and the ground."""
    marks = [EAST, FIRST[0], FIRST[1], LAST[0], LAST[1], WEST]
    xs = sorted({float(x) for a, b in zip(marks, marks[1:]) for x in np.linspace(a, b, 9)})
    # The south one has the door of the servers in it.
    a, b = LOW_DOOR
    for some in ([x for x in xs if x <= a] + [a], [b] + [x for x in xs if x >= b]):
        if some[-1] - some[0] > 1e-3:
            _painted(heap, (SOUTH, some), 1)
    top = servers.SERVICE[2]
    heap.sheet("stairs plaster", [[(a, SOUTH, z), (b, SOUTH, z)] for z in (top, HIGH)], turned=True)
    # The north one, but for where the passage goes off.
    _painted(heap, (NORTH, [PASSAGE] + [x for x in xs if x > PASSAGE]), -1)
    for mat, low, high in (("stairs paint", 0.0, PAINT), ("stairs line", PAINT, PAINT + 0.030), ("stairs plaster", PAINT + 0.030, HIGH)):  # fmt: skip
        heap.sheet(mat, [[(EAST, SOUTH, z), (EAST, NORTH, z)] for z in (low, high)], turned=True)
    low = UP - 0.02
    for mat, z0, z1 in (("stairs paint", low, UP + PAINT), ("stairs line", UP + PAINT, UP + PAINT + 0.030), ("stairs plaster", UP + PAINT + 0.030, HIGH)):  # fmt: skip
        # Of the passage: the end of the well, its two sides and where it ends.
        heap.sheet(mat, [[(WEST, y, z) for y in (SOUTH, DOOR[0])] for z in (z0, z1)])
        heap.sheet(mat, [[(WEST, y, z) for y in (DOOR[1], ENDS)] for z in (z0, z1)])
        heap.sheet(mat, [[(PASSAGE, y, z) for y in (NORTH, ENDS)] for z in (z0, z1)], turned=True)
        heap.sheet(mat, [[(x, ENDS, z) for x in (WEST, PASSAGE)] for z in (z0, z1)])
    over_it = UP + DOOR_HIGH
    heap.sheet("stairs plaster", [[(WEST, y, z) for y in DOOR] for z in (over_it, HIGH)])
    # The ceiling, with its hole.
    left, right, near, far = 30.10, 31.30, SOUTH + 0.32, NORTH - 0.32
    for a, b, c, d in ((WEST, SOUTH, left, NORTH), (right, SOUTH, EAST, NORTH), (left, SOUTH, right, near), (left, far, right, NORTH), (WEST, NORTH, PASSAGE, ENDS)):  # fmt: skip
        heap.sheet("stairs plaster", [[(a, b, HIGH), (c, b, HIGH)], [(a, d, HIGH), (c, d, HIGH)]], turned=True)  # fmt: skip
    for (a, b), (c, d) in (((left, near), (right, near)), ((right, near), (right, far)), ((right, far), (left, far)), ((left, far), (left, near))):  # fmt: skip
        heap.sheet("stairs plaster", [[(a, b, z), (c, d, z)] for z in (HIGH, HIGH + 0.42)], turned=True)  # fmt: skip
    for k in range(4):
        x = left + (right - left) * k / 3
        heap.block("stairs iron", (x - 0.016, near, HIGH + 0.36), (x + 0.016, far, HIGH + 0.41), 0.003)  # fmt: skip
    heap.block("stairs iron", (left, (near + far) / 2 - 0.014, HIGH + 0.36), (right, (near + far) / 2 + 0.014, HIGH + 0.40), 0.003)  # fmt: skip
    heap.box("stairs pane", (left, near, HIGH + 0.405), (right, far, HIGH + 0.411))
    heap.light("sky", (left + right) / 2, (near + far) / 2, HIGH + 0.39)
    heap.block("stairs concrete", (FIRST[0] - 0.1, SOUTH, -0.03), (EAST, NORTH, 0.0), 0.002)


def _flights(heap):
    """Steps of one piece, each with its nose of iron, worn in the middle."""
    for (first, _last), foot in ((FIRST, 0.0), (LAST, UP / 2)):
        for k in range(STEPS):
            x, up = first - k * TREAD, foot + (k + 1) * RISE
            heap.block("stairs concrete", (x - TREAD - 0.012, SOUTH, up - RISE - 0.05), (x, NORTH, up), 0.004)  # fmt: skip
            heap.block("stairs nose", (x - 0.052, SOUTH + 0.05, up - 0.0005), (x + 0.0025, NORTH - 0.05, up + 0.0022), 0.001)  # fmt: skip
            for n in range(3):
                off = x - 0.013 - n * 0.014
                heap.box("stairs dark", (off - 0.0026, SOUTH + 0.06, up + 0.0020), (off + 0.0026, NORTH - 0.06, up + 0.0026))  # fmt: skip
    heap.block("stairs concrete", (LANDING[1], SOUTH, UP / 2 - 0.18), (LANDING[0] + 0.01, NORTH, UP / 2), 0.004)  # fmt: skip


def _passage(heap):
    heap.block("stairs concrete", (WEST, SOUTH, UP - 0.20), (LAST[1] + 0.012, NORTH, UP), 0.003)
    heap.block("stairs concrete", (WEST, NORTH, UP - 0.20), (PASSAGE, ENDS, UP), 0.003)
    # What is under the door, in the thickness of the wall.
    heap.block("stairs concrete", (28.0 - plan.THICK / 2, DOOR[0], UP - 0.06), (WEST, DOOR[1], UP + 0.001), 0.002)  # fmt: skip


def _rails(heap):
    """On the north side, a rail on the wall as high as one's hand, bent where the steps begin
    and end; and its brackets."""
    y = NORTH - 0.075
    marks = (FIRST[0] + 0.30, FIRST[0], FIRST[1], LAST[0], LAST[1], LAST[1] - 0.45)
    way = [(x, y, over(x) + 0.92) for x in marks]
    ends = [(way[0][0], NORTH - 0.004, way[0][2])], [(way[-1][0], NORTH - 0.004, way[-1][2])]
    heap.pipe("stairs iron", [*ends[0], *way, *ends[1]], 0.0195, 14, shut=True)
    for (x, _y, z), (p, _q, r) in zip(way[1:], way[2:]):
        for share in (0.12, 0.5, 0.88):
            a, up = x + (p - x) * share, z + (r - z) * share
            heap.pipe("stairs iron", [(a, y, up - 0.018), (a, y + 0.012, up - 0.055), (a, NORTH - 0.003, up - 0.070)], 0.0065, 8)  # fmt: skip
            heap.turned("stairs iron", (a, NORTH, up - 0.070), [(0.026, 0.0), (0.026, 0.005), (0.0, 0.006)], 20, "-y")  # fmt: skip


def _leaf(heap, hinge, turn, wide, high, foot):
    """A door of sheet steel, with its bar, its closer and what it says; `turn`, how far it is
    from being shut along x."""
    x, y = hinge
    c, s = math.cos(turn), math.sin(turn)

    def part(mat, low, high_, soft=0.003):
        # Shut, it goes along x from its hinge, and is as thick as y.
        lows, highs = np.minimum(low, high_), np.maximum(low, high_)
        inner = Heap(long=99.0)
        inner.block(mat, lows, highs, soft)
        for (name, _), (verts, faces) in inner.parts.items():
            points = np.concatenate(verts)
            turned = np.stack([x + c * points[:, 0] - s * points[:, 1], y + s * points[:, 0] + c * points[:, 1], foot + points[:, 2]], 1)  # fmt: skip
            heap.add(name, turned, faces)

    part("stairs door", (0.0, -0.022, 0.008), (wide, 0.022, high), 0.004)
    for side in (-1, 1):
        part("stairs plate", (0.05, side * 0.022, 0.05), (wide - 0.05, side * 0.0245, 0.30), 0.001)
        part("stairs plate", (wide - 0.11, side * 0.022, 0.98), (wide - 0.035, side * 0.026, 1.16), 0.001)  # fmt: skip
    part("stairs red", (0.10, 0.052, 1.030), (wide - 0.13, 0.080, 1.062), 0.008)
    for u in (0.12, wide - 0.17):
        part("stairs iron", (u, 0.022, 1.018), (u + 0.045, 0.062, 1.074), 0.004)
    part("stairs iron", (0.05, 0.022, high - 0.12), (0.27, 0.070, high - 0.055), 0.006)


def _doors(heap):
    """Both are open: the one below, back against the wall, as it was left by whoever went up
    last; and the one above, a little further than one needs."""
    a, b = LOW_DOOR
    top = servers.SERVICE[2]
    # Their frames, of iron, in the thickness of each wall.
    for x in (a, b):
        side = 1 if x == a else -1
        heap.block("stairs iron", (min(x, x + side * 0.035), 16.0 - 0.012, 0.0), (max(x, x + side * 0.035), SOUTH + 0.014, top), 0.003)  # fmt: skip
    heap.block("stairs iron", (a, 16.0 - 0.012, top - 0.035), (b, SOUTH + 0.014, top), 0.003)
    _leaf(heap, (b - 0.035, SOUTH + 0.024), math.radians(86), b - a - 0.07, top - 0.04, 0.0)
    c, d = DOOR
    for y in (c, d):
        side = 1 if y == c else -1
        heap.block("stairs iron", (28.0 - plan.THICK / 2 - 0.014, min(y, y + side * 0.035), UP), (WEST + 0.012, max(y, y + side * 0.035), UP + DOOR_HIGH), 0.003)  # fmt: skip
    heap.block("stairs iron", (28.0 - plan.THICK / 2 - 0.014, c, UP + DOOR_HIGH - 0.035), (WEST + 0.012, d, UP + DOOR_HIGH), 0.003)  # fmt: skip
    _leaf(heap, (WEST + 0.024, d - 0.035), math.radians(-14), d - c - 0.07, DOOR_HIGH - 0.04, UP)


def _bulkhead(heap, x, y, z, mat, out):
    """A lamp for a cellar: its iron, its glass and the cage over it. `out`, which way along y."""
    way = "y" if out > 0 else "-y"
    heap.turned("stairs iron", (x, y, z), [(0.110, 0.0), (0.110, 0.016), (0.098, 0.030), (0.090, 0.030)], 32, way)  # fmt: skip
    dome = [(0.090 * math.cos(a), 0.028 + 0.058 * math.sin(a)) for a in np.linspace(0, math.pi / 2, 10)]  # fmt: skip
    heap.turned(mat, (x, y, z), dome, 28, way)
    for turn in (0.0, math.pi / 2):
        cage = []
        for a in np.linspace(0, math.pi, 15):
            far, up = 0.099 * math.cos(a), 0.026 + 0.072 * math.sin(a)
            cage.append((x + far * math.cos(turn), y + out * up, z + far * math.sin(turn)))
        heap.pipe("stairs iron", cage, 0.0034, 6)
    hoop = [(x + 0.074 * math.cos(a), y + out * 0.076, z + 0.074 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 25)]  # fmt: skip
    heap.pipe("stairs iron", hoop, 0.0030, 6)


def _with_elbows(way, cut, steps=8):
    """That way, that goes round each of its corners from `cut` before it to `cut` after."""
    found = [way[0]]
    for before, here, after in zip(way, way[1:], way[2:]):
        a = np.add(here, np.subtract(before, here) * cut / math.dist(before, here))
        b = np.add(here, np.subtract(after, here) * cut / math.dist(after, here))
        for t in np.linspace(0, 1, steps + 1):
            found.append(tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * np.array(here) + t * t * b))
    return [*found, way[-1]]


def _things(heap):
    """The pipe that goes up with one, the hose in its box, two lamps of which one is alive,
    a bucket with a broom, and boxes nobody took any further."""
    y = SOUTH + 0.060
    marks = (EAST - 0.05, FIRST[0], FIRST[1], LAST[0], LAST[1], WEST + 0.06)
    for off, r, mat in ((0.0, 0.028, "stairs red"), (0.085, 0.014, "stairs iron")):
        way = [(x, y - 0.012 * (r < 0.02), over(x) + 2.32 + off) for x in marks]
        heap.pipe(mat, _with_elbows(way, 4.2 * r), r, 14)
        # At each end of an elbow, the sleeve that joins it to the length that comes.
        for before, here, after in zip(way, way[1:], way[2:]):
            for there in (before, after):
                out = np.subtract(there, here) / math.dist(there, here)
                sleeve = [np.add(here, out * far) for far in (4.0 * r, 4.0 * r + 0.8 * r + 0.012)]
                heap.pipe(mat, sleeve, 1.16 * r, 16, shut=True)
        for (x, _y, z), (p, _q, w) in zip(way, way[1:]):
            for share in (0.25, 0.75):
                a, up = x + (p - x) * share, z + (w - z) * share
                heap.block("stairs iron", (a - 0.012, SOUTH, up - r - 0.006), (a + 0.012, y + r + 0.004, up + r + 0.006), 0.002)  # fmt: skip
    _bulkhead(heap, 40.2, NORTH, over(40.2) + 2.25, "stairs dead bulb", -1)
    _bulkhead(heap, 36.6, NORTH, UP / 2 + 2.20, "stairs bulb", -1)
    heap.light("bulb", 36.6, NORTH - 0.16, UP / 2 + 2.20)
    _bulkhead(heap, 33.6, NORTH, over(33.6) + 2.25, "stairs dead bulb", -1)
    # The hose.
    x, z = 36.6, UP / 2 + 0.95
    heap.block("stairs red", (x - 0.29, SOUTH, z), (x + 0.29, SOUTH + 0.17, z + 0.62), 0.006)
    heap.box("stairs pane", (x - 0.25, SOUTH + 0.1705, z + 0.04), (x + 0.25, SOUTH + 0.1735, z + 0.58))  # fmt: skip
    for k in range(5):
        r = 0.215 - 0.034 * k
        ring = [(x + r * math.cos(a), SOUTH + 0.158, z + 0.31 + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 41)]  # fmt: skip
        heap.pipe("stairs hose", ring, 0.0165, 8)
    heap.turned("stairs brass", (x, SOUTH + 0.150, z + 0.31), [(0.042, 0.0), (0.042, 0.012), (0.020, 0.020), (0.0, 0.020)], 24)  # fmt: skip
    # At the foot: a bucket and its broom; and up there, what somebody left for tomorrow.
    x, y = EAST - 0.24, NORTH - 0.30
    pail = [(0.0, 0.004), (0.102, 0.004), (0.106, 0.0), (0.110, 0.010), (0.138, 0.262), (0.146, 0.266), (0.146, 0.274), (0.134, 0.270), (0.107, 0.020), (0.0, 0.016)]  # fmt: skip
    heap.turned("stairs zinc", (x, y, 0.0), pail, 32)
    stick, tip = (x - 0.10, y + 0.02, 0.05), (EAST - 0.03, NORTH - 0.16, 1.46)
    heap.pipe("stairs wood", [stick, tip], 0.0125, 10)
    for low, high, turn in (
        ((WEST + 0.62, ENDS - 0.50, UP), (WEST + 1.12, ENDS - 0.10, UP + 0.34), 0.10),
        ((WEST + 0.67, ENDS - 0.46, UP + 0.34), (WEST + 1.04, ENDS - 0.14, UP + 0.58), -0.16),
    ):  # fmt: skip
        heap.block("stairs carton", low, high, 0.004, turn)
        middle = (low[0] + high[0]) / 2, (low[1] + high[1]) / 2
        heap.block("stairs tape", (low[0] - 0.0004, middle[1] - 0.025, high[2] - 0.05), (high[0] + 0.0004, middle[1] + 0.025, high[2] + 0.0006), 0.0002, turn, middle)  # fmt: skip


def solid():
    """What one bumps into down there; higher than one's waist only the floors count."""
    a, b = LOW_DOOR
    return [
        (WEST, 16.0, a, SOUTH), (b, 16.0, EAST + 0.2, SOUTH), (WEST, NORTH, EAST + 0.2, NORTH + 0.2),
        (EAST, 16.0, EAST + 0.2, NORTH + 0.2), (EAST - 0.40, NORTH - 0.45, EAST, NORTH),
    ]  # fmt: skip


def floors():
    """What one stands on, as `floors.rs` reads it."""
    return [
        [1, FIRST[1], SOUTH, FIRST[0], NORTH, UP / 2, 0.0, 0],
        [0, LANDING[1], SOUTH, LANDING[0], NORTH, UP / 2, 0, 0],
        [1, LAST[1], SOUTH, LAST[0], NORTH, UP, UP / 2, 0],
        [0, WEST, SOUTH, LAST[1], NORTH, UP, 0, 0],
        [0, WEST, NORTH - 0.6, PASSAGE, ENDS - 0.52, UP, 0, 0],
        # Through the wall, and as far as the balcony's own.
        [0, 27.60, DOOR[0], WEST + 0.6, DOOR[1], UP, 0, 0],
    ]


def ways():
    """What is taken away of the museum: the wall of the balcony, where the door is."""
    half = plan.THICK / 2
    return [(28.0 - half - 0.03, DOOR[0], UP + 0.0015, 28.0 + half + 0.03, DOOR[1], UP + DOOR_HIGH)]


def heights(x, y):
    found = [0.0]
    for kind, a, b, c, d, one, other, _ in floors():
        if a <= x <= c and b <= y <= d:
            found.append(one + (other - one) * (x - a) / (c - a) if kind == 1 else one)
    return found


def check():
    """One gets from the door of the servers to the balcony a step at a time, with room for
    one's head, and nothing goes out of the well but the way in."""
    way = [(41.7, 15.8), (41.7, 16.9), (41.2, 16.9), (32.0, 16.9), (28.9, 16.9), (28.9, 20.5), (27.62, 20.5)]  # fmt: skip
    foot, most = 0.0, 0.0
    for (x, y), (p, q) in zip(way, way[1:]):
        for share in np.linspace(0, 1, 60):
            here = x + (p - x) * share, y + (q - y) * share
            up = max(z for z in heights(*here) if z <= foot + 0.36)
            assert up > foot - 0.05, f"one falls at {here}"
            assert not any(up + 0.36 < z < up + 1.8 for z in heights(*here)), here
            most, foot = max(most, up - foot), up
    assert abs(foot - UP) < 1e-6 and most < 0.2, (foot, most)
    heap = made()
    for (mat, _stretch), (verts, _faces) in heap.parts.items():
        points = np.concatenate(verts)
        assert np.isfinite(points).all(), mat
        assert points[:, 0].min() > 27.8 and points[:, 0].max() < EAST + 0.01, mat
        assert points[:, 1].min() > 15.9 and points[:, 1].max() < ENDS + 0.01, mat

    def room(x, y, z):
        # The well, the passage and the hole of the skylight.
        on_plan = WEST < x < EAST and SOUTH < y < NORTH or WEST < x < PASSAGE and SOUTH < y < ENDS
        return on_plan and -0.1 < z < HIGH + 0.42

    away = turned_away(heap, ("stairs paint", "stairs line", "stairs plaster"), room)
    assert not away, f"{len(away)} faces look out of the well: {away[:4]}"
    # The steps are as people make them: twice how high and once how long, about sixty-three.
    assert 0.60 < 2 * RISE + TREAD < 0.66, 2 * RISE + TREAD
    print(f"{2 * STEPS} steps of {100 * RISE:.1f} by {100 * TREAD:.0f} cm, {heap.triangles()} triangles")  # fmt: skip


if __name__ == "__main__":
    check()
