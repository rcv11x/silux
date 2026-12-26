"""The floor of the courtyard, as they were laid a hundred years ago: bands of black marble
between two threads of brass, that come out of an octagon round the fountain and end in a
slab by each case. From the ground it is no more than that. What is only found out from the
balcony is that it is a chip: the fountain is its core, the bands its tracks, that turn as
tracks do, and each slab one of its legs. Its part number is by the wall.

    python3 tools/museum/chip_floor.py      checks it: no band touches another
"""

import math

import numpy as np
import plan
from heap import Heap

# From where to where the octagon goes, from the middle to its sides.
CORE = (4.02, 4.32)
# How wide the marble of a band is and the thread of brass on each side of it.
BAND, THREAD = 0.100, 0.016
# Off the middle of each straight side, where its bands leave it and where they end; off that
# of each slanted one, where its two leave it, and how far aside they end; and how far from
# the middle of the courtyard all of them do, before the cases.
STRAIGHT = ((-1.25, -2.15), (0.0, 0.0), (1.25, 2.15))
SLANTED, ASIDE, ENDS = 0.62, 3.75, 5.80
# The slab each ends in, wide and long, and the ring at the end of those that go to a corner:
# how far out its middle is, and how big.
LEG, CORNER, RING = (0.30, 0.50), 5.30, 0.36
# How much each stands out of the floor: nothing one trips on.
STONE, BRASS = 0.0010, 0.0016
NUMBER, NUMBER_AT, NUMBER_TALL = "SLX 74589", (22.95, 12.25), 0.19


def _turned(points, side):
    """Of the side that looks to the right, those of the so many-th after it."""
    x0, y0 = plan.LAST_CASE
    cos, sin = (1, 0, -1, 0)[side], (0, 1, 0, -1)[side]
    return [(x0 + u * cos - v * sin, y0 + u * sin + v * cos) for u, v in points]


def ways():
    """Every band as the corners of its way, from the octagon out, and whether it ends in a
    ring and not in a slab."""
    found, edge = [], CORE[1] - 0.01
    for side in range(4):
        for begins, ends in STRAIGHT:
            aside = abs(ends - begins)
            turns = edge + 0.30
            points = [(edge, begins), (turns, begins), (turns + aside, ends), (ENDS, ends)]
            found.append((_turned(points, side), False))
        middle, off = edge / math.sqrt(2), SLANTED / math.sqrt(2)
        goes = ASIDE - (middle - off)
        one = [(middle + off, middle - off), (middle + off + goes, ASIDE), (ENDS, ASIDE)]
        found.append((_turned(one, side), False))
        found.append((_turned([(v, u) for u, v in one], side), False))
        last = CORNER - RING / math.sqrt(2)
        found.append((_turned([(middle, middle), (last, last)], side), True))
    return found


def strip(heap, mat, points, low, high, up):
    """A way as a flat strip between two distances to its left, with its corners cut."""
    points = [np.array(p) for n, p in enumerate(points) if not n or math.dist(p, points[n - 1]) > 1e-6]  # fmt: skip
    left, right = [], []
    for n, here in enumerate(points):
        into = here - points[n - 1] if n else points[1] - here
        out = points[n + 1] - here if n + 1 < len(points) else into
        into, out = into / np.linalg.norm(into), out / np.linalg.norm(out)
        mid = into + out
        mid /= np.linalg.norm(mid)
        across = np.array((-mid[1], mid[0])) / max(float(mid @ into), 0.5)
        left.append(here + across * high)
        right.append(here + across * low)
    many = len(points)
    verts = [(*p, up) for p in left] + [(*p, up) for p in right]
    heap.add(mat, verts, [(many + n, many + n + 1, n + 1, n) for n in range(many - 1)])


def _band(heap, points):
    half = BAND / 2
    strip(heap, "floor band", points, -half, half, STONE)
    for low, high in ((half, half + THREAD), (-half - THREAD, -half)):
        strip(heap, "floor brass", points, low, high, BRASS)


def _round(heap, mat, middle, low, high, up, sides=48, first=0.0):
    """What there is between two rounds, or two of any number of sides."""
    turns = first + 2 * math.pi * np.arange(sides) / sides
    verts = [(middle[0] + r * math.cos(a), middle[1] + r * math.sin(a), up) for r in (high, low) for a in turns]  # fmt: skip
    if low <= 0:
        heap.add(mat, verts[:sides], [tuple(range(sides))])
        return
    faces = [(k, (k + 1) % sides, sides + (k + 1) % sides, sides + k) for k in range(sides)]
    heap.add(mat, verts, faces)


def made():
    heap = Heap(long=4.0, along=0, start=plan.ROOMS["courtyard"][0])
    # The octagon: its corners are further than its sides.
    out = 1 / math.cos(math.pi / 8)
    low, high = CORE
    for mat, a, b, up in (
        ("floor band", low, high, STONE),
        ("floor brass", low - 0.022, low, BRASS),
        ("floor brass", high, high + 0.022, BRASS),
        ("floor brass", low + 0.135, low + 0.165, BRASS),
    ):
        _round(heap, mat, plan.LAST_CASE, a * out, b * out, up, 8, math.pi / 8)
    for points, corner in ways():
        _band(heap, points)
        before, end = (np.array(p) for p in points[-2:])
        way = (end - before) / np.linalg.norm(end - before)
        if corner:
            middle = end + way * RING
            _round(heap, "floor band", middle, 0.0, RING, STONE)
            _round(heap, "floor brass", middle, RING, RING + 0.020, BRASS)
            _round(heap, "floor brass", middle, 0.0, RING * 0.46, BRASS)
            continue
        wide, long = LEG
        far = end + way * long
        strip(heap, "floor band", [end, far], -wide / 2, wide / 2, STONE * 1.2)
        side = np.array((-way[1], way[0]))
        frame = [end + side * wide / 2, end - side * wide / 2, far - side * wide / 2, far + side * wide / 2]  # fmt: skip
        for a, b in zip(frame, [*frame[1:], frame[0]]):
            # Each as long as to cover its corner.
            along = (b - a) / np.linalg.norm(b - a) * THREAD
            strip(heap, "floor brass", [a - along, b + along], -THREAD, 0.0, BRASS)
    return heap


def check():
    """No two bands touch but where they leave, all of it is inside the courtyard, clear of
    the water and of what stands on it."""
    walked = []
    for points, _corner in ways():
        line = []
        for a, b in zip(points, points[1:]):
            many = max(int(math.dist(a, b) / 0.02), 1)
            line += [np.array(a) + (np.array(b) - np.array(a)) * k / many for k in range(many + 1)]
        walked.append(np.array(line))
    nearest = math.inf
    for n, one in enumerate(walked):
        for m in range(n):
            nearest = min(nearest, np.linalg.norm(one[:, None] - walked[m][None], axis=2).min())
    assert nearest > 3 * (BAND + 2 * THREAD), nearest
    heap = made()
    every = np.concatenate([np.concatenate(verts) for verts, _ in heap.parts.values()])
    left, bottom, right, top, _high = plan.ROOMS["courtyard"]
    assert every[:, 0].min() > left + 0.5 and every[:, 0].max() < right - 0.5
    assert every[:, 1].min() > bottom + 0.5 and every[:, 1].max() < top - 0.5
    assert np.linalg.norm(every[:, :2] - plan.LAST_CASE, axis=1).min() > plan.RIM + 0.2
    # All of it looks up.
    for verts, faces in heap.parts.values():
        points = np.concatenate(verts)
        for face in faces:
            a, b, c = (points[k] for k in face[:3])
            assert np.cross(b - a, c - a)[2] > 0, face
    for _n, name, (x, y), along in plan.CASES:
        wide, deep = plan.CASE[:2] if along == "x" else plan.CASE[1::-1]
        under = (np.abs(every[:, 0] - x) < wide / 2) & (np.abs(every[:, 1] - y) < deep / 2)
        assert not under.any(), f"the {name} is on it"
    print(
        f"{len(walked)} bands, {nearest * 100:.0f} cm apart at least, {heap.triangles()} triangles"
    )


if __name__ == "__main__":
    check()
