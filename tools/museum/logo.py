"""The S of Silux's logo, in numbers: a circuit track with a ring at each end, as
`silux/ui/assets/silux.svg` draws it. In the museum it is of solid amber glass on the
fountain, and drawn, woven or cut wherever else it is.

    python3 tools/museum/logo.py        checks it

Everything is in the units of that drawing, from the middle of the S: `x` to the right, `y`
up and `z` to whoever reads it. `amber.glsl` has the same numbers, to follow the light
inside the glass.
"""

import math
import pathlib
import re

import numpy as np

# The middle of the track, from the upper ring to the lower one; the middles of the rings;
# half as wide as the track is; and how far a ring gets and its hole does.
TRACK = ((10, 20), (-8, 20), (-16, 12), (-16, 8), (-8, 0), (8, 0), (16, -8), (16, -12), (8, -20), (-10, -20))  # fmt: skip
RINGS = ((16, 20), (-16, -20))
HALF, OUTER, HOLE = 4.0, 9.0, 3.9
# How far from the middle the track gets into its ring.
WITHIN = 8.0
# How thick the glass is, and how much of its edges is cut away, on both sides: the same
# as in the processor's test, that only has one.
THICK, CUT = 7.5, 2.2
# Half as wide and half as tall as all of it is.
WIDE, TALL = 25.0, 29.0
# Pieces of each corner of the track, of a ring and of where the track runs into it.
CORNER, ROUND, MOUTH = 8, 72, 8


def flat(p):
    """How far each place of the plane is from the edge of the S; under nought, inside."""
    p = np.asarray(p, dtype=np.float64)
    a, b = np.array(TRACK[:-1], float), np.array(TRACK[1:], float)
    # Each end of the track, that here is round, is all of it within its ring and none of it
    # in the hole.
    a[0, 0], b[-1, 0] = WITHIN, -WITHIN
    way, off = b - a, p[..., None, :] - a
    share = np.clip((off * way).sum(-1) / (way * way).sum(-1), 0, 1)
    found = np.linalg.norm(off - share[..., None] * way, axis=-1).min(-1) - HALF
    for x, y in RINGS:
        far = np.hypot(p[..., 0] - x, p[..., 1] - y)
        found = np.minimum(found, np.maximum(far - OUTER, HOLE - far))
    return found


def solid(p):
    """The same for each place of the space, with its edges cut."""
    p = np.asarray(p, dtype=np.float64)
    side, face = flat(p[..., :2]), np.abs(p[..., 2]) - THICK / 2
    return np.maximum(np.maximum(side, face), (side + face + CUT) * math.sqrt(0.5))


def _side(half, turned):
    """One side of the track, so many points to each of its corners, without its ends: they
    are the ring's. `turned`, 1 on the left of who follows it and -1 on the right."""
    points = np.array(TRACK, float)
    found = []
    for before, here, after in zip(points[:-2], points[1:-1], points[2:]):
        one, other = here - before, after - here
        one, other = one / np.linalg.norm(one), other / np.linalg.norm(other)
        angle = math.atan2(one[0] * other[1] - one[1] * other[0], one @ other)
        aside = np.array((-one[1], one[0])) * turned
        if angle * turned > 0:
            # Inside the corner, both sides meet in a point.
            middle = aside + np.array((-other[1], other[0])) * turned
            middle /= np.linalg.norm(middle)
            corner = here + middle * half / math.cos(angle / 2)
            found += [corner] * (CORNER + 1)
            continue
        for k in range(CORNER + 1):
            a = angle * k / CORNER
            c, s = math.cos(a), math.sin(a)
            found.append(here + half * np.array((c * aside[0] - s * aside[1], s * aside[0] + c * aside[1])))  # fmt: skip
    return np.array(found)


def _loops(inset):
    """The edges of the S, `inset` in from where they are: the two sides of the track, each
    with its two ends on the rings, how far round each ring goes from one side to the
    other, and its hole."""
    half, outer, hole = HALF - inset, OUTER - inset, HOLE + inset
    meets = math.sqrt(outer**2 - half**2)
    sides = []
    for turned in (1, -1):
        # The first stretch goes to the left and so does the last one, from ring to ring.
        first = (RINGS[0][0] - meets, RINGS[0][1] - half * turned)
        last = (RINGS[1][0] + meets, RINGS[1][1] - half * turned)
        sides.append(np.vstack([first, _side(half, turned), last]))
    a = math.asin(half / outer)
    rims, holes = [], []
    for (x, y), way in zip(RINGS, (math.pi, 0.0)):
        # From the end of one side all round to the other, away from the track.
        rim = np.linspace(way + a, way + 2 * math.pi - a, ROUND + 1)
        # The hole goes with it, and closes before the mouth.
        rims.append(np.stack([x + outer * np.cos(rim), y + outer * np.sin(rim)], 1))
        mouth = np.linspace(way - a, way + a, MOUTH + 1)[1:-1]
        both = np.concatenate([rim, mouth])
        holes.append(np.stack([x + hole * np.cos(both), y + hole * np.sin(both)], 1))
    return sides, rims, holes


def mesh():
    """Its corners and its faces, that look out: the two faces of the S, the cuts round them
    and what is left of its sides."""
    verts, faces, rows = [], [], []

    def put(points, z):
        first = len(verts)
        verts.extend((float(x), float(y), z) for x, y in points)
        return np.arange(first, first + len(points))

    # From the back to the front, each row of edges.
    for z, inset in ((-THICK / 2, CUT), (-THICK / 2 + CUT, 0.0), (THICK / 2 - CUT, 0.0), (THICK / 2, CUT)):  # fmt: skip
        sides, rims, holes = _loops(inset)
        rows.append([[put(each, z) for each in some] for some in (sides, rims, holes)])

    def join(low, high, closed, out):
        many = len(low) - (0 if closed else 1)
        for k in range(many):
            n = (k + 1) % len(low)
            four = [low[k], low[n], high[n], high[k]]
            faces.append(four if out else four[::-1])

    for low, high in zip(rows, rows[1:]):
        (left, right), rims, holes = low
        (left_, right_), rims_, holes_ = high
        # Going down the track, what is on its left looks to the left.
        join(left, left_, False, False)
        join(right, right_, False, True)
        for rim, rim_ in zip(rims, rims_):
            join(rim, rim_, False, True)
        for hole, hole_ in zip(holes, holes_):
            join(hole, hole_, True, False)
    for row, front in ((rows[0], False), (rows[-1], True)):
        (left, right), rims, holes = row
        flat_faces = [[left[k], right[k], right[k + 1], left[k + 1]] for k in range(len(left) - 1)]
        for rim, hole in zip(rims, holes):
            flat_faces += [[hole[k], rim[k], rim[k + 1], hole[k + 1]] for k in range(ROUND)]
            # Before the mouth, from the end of the track to the hole.
            ends = [hole[ROUND], rim[ROUND], rim[0], hole[0]]
            flat_faces.append([*ends, *hole[ROUND + 1 :][::-1]])
        faces += [four if front else four[::-1] for four in flat_faces]
    return _joined(np.array(verts), faces)


def _joined(verts, faces):
    """Without the corners that are twice, nor the faces that have no size."""
    _, first, which = np.unique(verts.round(6), axis=0, return_index=True, return_inverse=True)
    which = which.ravel()
    kept = []
    for face in faces:
        ring = [int(which[n]) for n in face]
        ring = [n for k, n in enumerate(ring) if n != ring[k - 1]]
        if len(ring) > 2:
            kept.append(tuple(ring))
    return verts[first], kept


def lines(each=1.0):
    """To draw it with a line as wide as the track: the middle of the track, with its corners
    a little round, and round each ring, half way from its hole to its edge, where what is
    left is as wide as a line of 5.1. Points of the plane."""
    points = np.array(TRACK, float)
    points[0, 0], points[-1, 0] = WITHIN, -WITHIN
    track = [points[0]]
    for one, other in zip(points, points[1:]):
        many = max(int(np.linalg.norm(other - one) / each), 1)
        track += [one + (other - one) * k / many for k in range(1, many + 1)]
    far = (OUTER + HOLE) / 2
    turns = np.linspace(0, 2 * math.pi, 49)
    rings = [np.stack([x + far * np.cos(turns), y + far * np.sin(turns)], 1) for x, y in RINGS]
    return [np.array(track), *rings]


def volume(verts, faces):
    """Of what its faces close, by the pyramids from nought to each: only if all of them
    look out and none is missing it is what it takes up."""
    total = 0.0
    for face in faces:
        a = verts[face[0]]
        for one, other in zip(face[1:], face[2:]):
            total += np.dot(a, np.cross(verts[one], verts[other])) / 6
    return total


def check():
    drawn = pathlib.Path(__file__).resolve().parents[2] / "silux" / "ui" / "assets" / "silux.svg"
    told = drawn.read_text(encoding="utf-8")
    # What the drawing says, with its `y` down and from its corner.
    path = re.search(r'<path d="(M58 28[^"]*)" fill="none" stroke="#FFFFFF" stroke-width="8"', told)
    here, points = [0.0, 0.0], []
    for what, numbers in re.findall(r"([MHVL])([^MHVL]*)", path[1]):
        values = [float(v) for v in numbers.split()]
        if what == "H":
            here = [values[0], here[1]]
        elif what == "V":
            here = [here[0], values[0]]
        else:
            here = values
        points.append((here[0] - 48, 48 - here[1]))
    assert np.allclose(points, TRACK), points
    for x, y in RINGS:
        ring = f"M{x + 48 - OUTER:.1f} {48 - y} a9.0 9.0"
        assert ring in told and f"M{x + 48 - HOLE:.1f} {48 - y} a3.9 3.9" in told, ring

    verts, faces = mesh()
    # Every corner is on the edge of what `amber.glsl` counts as glass.
    assert np.abs(solid(verts)).max() < 0.02, np.abs(solid(verts)).max()
    # Closed: each edge is of two faces, that go along it one each way.
    edges = {}
    for face in faces:
        for one, other in zip(face, (*face[1:], face[0])):
            edges[one, other] = edges.get((one, other), 0) + 1
    assert all(many == 1 and (b, a) in edges for (a, b), many in edges.items())
    # And it takes up what all the places inside do.
    rng = np.random.default_rng(1)
    box = np.array((WIDE, TALL, THICK / 2))
    inside = (solid(rng.uniform(-box, box, (400_000, 3))) < 0).mean() * 8 * box.prod()
    much = volume(verts, faces)
    assert abs(much / inside - 1) < 0.02, (much, inside)
    assert np.allclose(np.abs(verts).max(axis=0), box, atol=1e-6)
    track, *rings = lines()
    # The line that draws it goes within it, and gets into both rings.
    assert flat(track).max() < -3.9 and all(flat(ring).max() < -2.5 for ring in rings)
    print(f"the S is the one of the logo, and is closed: {len(faces)} faces")


if __name__ == "__main__":
    check()
