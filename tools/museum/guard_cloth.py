"""Cloth that is worn: how far any place is from a body, a skin of small faces round whatever is
told so, and how it settles over the body when there is a little more of it than there is room
for. That is where its folds come from: nobody draws them. No Blender.

    python3 tools/museum/guard_cloth.py      checks it
"""

import numpy as np


class Field:
    """Numbers in a box of places `cell` apart, read anywhere between them."""

    def __init__(self, low, high, cell, value=1.0):
        self.low, self.cell = np.asarray(low, float), cell
        self.shape = tuple(int(np.ceil((b - a) / cell)) + 1 for a, b in zip(low, high))
        self.values = np.full(self.shape, value, np.float32)

    def places(self):
        axes = [a + np.arange(n) * self.cell for a, n in zip(self.low, self.shape)]
        return np.stack(np.meshgrid(*axes, indexing="ij"), -1)

    def at(self, points, slopes=False):
        """What it says at those places and, if asked for, which way it grows."""
        on = np.clip((points - self.low) / self.cell, 0, np.array(self.shape) - 1.001)
        base = on.astype(np.int64)
        x, y, z = (on - base).astype(np.float32).T
        _, m, n = self.shape
        first = (base[:, 0] * m + base[:, 1]) * n + base[:, 2]
        flat = self.values.ravel()
        a, b, c, d = flat[first], flat[first + 1], flat[first + n], flat[first + n + 1]
        first = first + m * n
        e, f, g, h = flat[first], flat[first + 1], flat[first + n], flat[first + n + 1]
        ab, cd, ef, gh = a + (b - a) * z, c + (d - c) * z, e + (f - e) * z, g + (h - g) * z
        near, far = ab + (cd - ab) * y, ef + (gh - ef) * y
        found = near + (far - near) * x
        if not slopes:
            return found
        up = ((b - a) * (1 - y) + (d - c) * y) * (1 - x) + ((f - e) * (1 - y) + (h - g) * y) * x
        way = np.stack([far - near, (cd - ab) * (1 - x) + (gh - ef) * x, up], 1)
        return found, way / np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)


def triangles(faces):
    return np.array([(f[0], f[k], f[k + 1]) for f in faces for k in range(1, len(f) - 1)])


def normals(points, tris):
    a, b, c = (points[tris[:, k]] for k in range(3))
    across, found = np.cross(b - a, c - a), np.zeros_like(points)
    for k in range(3):
        for axis in range(3):
            found[:, axis] += np.bincount(tris[:, k], across[:, axis], len(points))
    return found / np.maximum(np.linalg.norm(found, axis=1, keepdims=True), 1e-12)


def distance(points, tris, cell=0.010, reach=0.07, room=0.02):
    """How far each place of a box round it is from a closed skin; under nought, inside. Past
    `reach` it only says that it is far."""
    used = points[np.unique(tris)]
    field = Field(used.min(0) - reach - room, used.max(0) + reach + room, cell, reach)
    for tri in tris:
        a, b, c = points[tri]
        low = np.maximum(
            ((np.minimum(np.minimum(a, b), c) - reach - field.low) / cell).astype(int), 0
        )
        high = np.minimum(
            ((np.maximum(np.maximum(a, b), c) + reach - field.low) / cell).astype(int) + 2,
            field.shape,
        )
        axes = [field.low[k] + np.arange(low[k], high[k]) * cell for k in range(3)]
        p = np.stack(np.meshgrid(*axes, indexing="ij"), -1)
        near, _ = nearest(p.reshape(-1, 3), a, b, c)
        off = p.reshape(-1, 3) - near
        far = np.sqrt((off * off).sum(1)).reshape(p.shape[:3])
        where = tuple(slice(i, j) for i, j in zip(low, high))
        field.values[where] = np.minimum(field.values[where], far)
    field.values[within(field, points, tris)] *= -1
    return field


def within(field, points, tris):
    """Which places of a field are inside a skin: those that have to go through it an odd number
    of times to get out, by at least two of the three ways. By which way the nearest face
    looks, under an arm it would be wrong."""
    votes = np.zeros(field.shape, np.int8)
    # A hair aside, for no line to go right through a corner.
    on = (points - field.low) / field.cell + np.array([1.3e-4, 2.7e-4, 1.9e-4])
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        crossed = np.zeros(field.shape, np.int8)
        there = np.moveaxis(crossed, (axis, u, v), (0, 1, 2))
        for tri in tris:
            (a, b, c), high = on[tri][:, [u, v]], on[tri][:, axis]
            size = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(size) < 1e-12:
                continue
            i0, j0 = np.ceil(np.minimum(np.minimum(a, b), c)).astype(int)
            i1, j1 = np.floor(np.maximum(np.maximum(a, b), c)).astype(int) + 1
            if i0 >= i1 or j0 >= j1:
                continue
            i, j = np.meshgrid(np.arange(i0, i1), np.arange(j0, j1), indexing="ij")
            s = ((i - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (j - a[1])) / size
            t = ((b[0] - a[0]) * (j - a[1]) - (i - a[0]) * (b[1] - a[1])) / size
            hit = (s >= 0) & (t >= 0) & (s + t < 1)
            for p, q, k in zip(
                i[hit], j[hit], (high[0] + s * (high[1] - high[0]) + t * (high[2] - high[0]))[hit]
            ):
                there[: int(np.ceil(k)), p, q] ^= 1
        votes += crossed
    return votes >= 2


def nearest(p, a, b, c):
    """The nearest place of a triangle to each of those, and its share of each corner
    (Ericson, 2005)."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = ap @ ab, ap @ ac
    bp, cp = p - b, p - c
    d3, d4, d5, d6 = bp @ ab, bp @ ac, cp @ ab, cp @ ac
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    whole = np.maximum(va + vb + vc, 1e-20)
    v, w = vb / whole, vc / whole

    def put(where, one, other):
        v[where], w[where] = one[where], other[where]

    zero, full = np.zeros(len(p)), np.ones(len(p))
    t = np.clip(
        (d4 - d3) / np.where(np.abs((d4 - d3) + (d5 - d6)) < 1e-20, 1, (d4 - d3) + (d5 - d6)), 0, 1
    )
    put((va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0), 1 - t, t)
    put((vb <= 0) & (d2 >= 0) & (d6 <= 0), zero, d2 / np.where(np.abs(d2 - d6) < 1e-20, 1, d2 - d6))
    put((vc <= 0) & (d1 >= 0) & (d3 <= 0), d1 / np.where(np.abs(d1 - d3) < 1e-20, 1, d1 - d3), zero)
    put((d6 >= 0) & (d5 <= d6), zero, full)
    put((d3 >= 0) & (d4 <= d3), full, zero)
    put((d1 <= 0) & (d2 <= 0), zero, zero)
    share = np.stack([1 - v - w, v, w], 1)
    return share @ np.stack([a, b, c]), share


def skin(field):
    """The faces where a field crosses nought, about as big as its cells (surface nets: Gibson,
    1998). Four corners each, looking to where it grows."""
    inside = field.values < 0
    cells = [n - 1 for n in field.shape]
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]

    def part(values, i, j, k):
        return values[i : i + cells[0], j : j + cells[1], k : k + cells[2]]

    some = sum(part(inside, *c).astype(np.int8) for c in corners)
    crossed = (some > 0) & (some < 8)
    number = np.full(cells, -1)
    number[crossed] = np.arange(crossed.sum())
    total, many = np.zeros((crossed.sum(), 3)), np.zeros(crossed.sum())
    for one in corners:
        for axis in range(3):
            if one[axis]:
                continue
            other = tuple(1 if k == axis else c for k, c in enumerate(one))
            a, b = part(field.values, *one)[crossed], part(field.values, *other)[crossed]
            cut = (a < 0) != (b < 0)
            share = a[cut] / (a[cut] - b[cut])
            place = np.tile(np.array(one, float), (cut.sum(), 1))
            place[:, axis] = share
            total[cut] += place
            many[cut] += 1
    points = (np.stack(np.nonzero(crossed), 1) + total / many[:, None]) * field.cell + field.low
    faces = []
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        here = [slice(1, n) for n in cells]
        here[axis] = slice(0, cells[axis])
        ahead = [slice(1, n) for n in cells]
        ahead[axis] = slice(1, cells[axis] + 1)
        a, b = inside[tuple(here)], inside[tuple(ahead)]
        for goes, order in ((a & ~b, (0, 1, 2, 3)), (~a & b, (3, 2, 1, 0))):
            at = np.stack(np.nonzero(goes), 1) + 1
            at[:, axis] -= 1
            four = []
            for du, dv in ((1, 1), (0, 1), (0, 0), (1, 0)):
                place = at.copy()
                place[:, u] -= du
                place[:, v] -= dv
                four.append(number[tuple(place.T)])
            faces.append(np.stack([four[k] for k in order], 1))
    faces = np.concatenate(faces)
    return points, faces[(faces >= 0).all(1)]


def threads(faces):
    """The sides of the faces, and what bends: the two corners across each side."""
    tris = np.concatenate([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
    sides = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), 1)
    across = np.concatenate([tris[:, 2], tris[:, 0], tris[:, 1]])
    order = np.lexsort((sides[:, 1], sides[:, 0]))
    sides, across = sides[order], across[order]
    same = (sides[1:] == sides[:-1]).all(1)
    bends = np.stack([across[:-1][same], across[1:][same]], 1)
    first = np.concatenate([[True], ~same])
    return tris, sides[first], bends


def settle(
    points, faces, roomy, body, held, steps=420, rounds=12, stiff=0.20, gap=0.004, extra=None
):
    """The cloth let go over the body. `roomy` says how much longer each thread is than what
    is drawn, by its two ends; `held`, from nought to one, how much each corner stays where it
    was put; `extra`, whatever else has to hold, after each round."""
    tris, sides, bends = threads(faces)
    many = len(points)
    start = points.astype(np.float32)
    long = np.linalg.norm(start[sides[:, 0]] - start[sides[:, 1]], axis=1) * roomy(start, sides)
    flat = np.linalg.norm(start[bends[:, 0]] - start[bends[:, 1]], axis=1) * roomy(start, bends)
    links = np.concatenate([sides, bends])
    rest = np.concatenate([long, flat]).astype(np.float32)
    much = np.concatenate([np.full(len(sides), 1.0), np.full(len(bends), stiff)]).astype(np.float32)
    one, other = links.T
    count = np.maximum(np.bincount(one, much, many) + np.bincount(other, much, many), 1e-6)
    now, before = start.copy(), start.copy()
    free = (1 - np.clip(held, 0, 1)).astype(np.float32)[:, None]
    for step in range(steps):
        # Heavy at first, for it to find its place; and then it dies out.
        keeps = 0.985 if step < steps * 0.7 else 0.90
        ahead = now + (now - before) * keeps
        # Just enough for it to know where down is: thick wool hardly gives.
        ahead[:, 2] -= 9.8 * (1 / 90) ** 2 * 0.10
        before, now = now, start + (ahead - start) * free
        for _ in range(rounds):
            way = now[other] - now[one]
            far = np.sqrt(np.einsum("ij,ij->i", way, way)) + 1e-9
            pull = (way.T * (0.5 * much * (1 - rest / far))).T
            moved = np.stack(
                [
                    np.bincount(one, pull[:, k], many) - np.bincount(other, pull[:, k], many)
                    for k in range(3)
                ],
                1,
            )
            now = now + (moved / count[:, None] * 1.7 * free).astype(np.float32)
        far, way = body.at(now, True)
        # Little by little: whatever is deep in it comes out in some steps, and not in a leap.
        inside = np.clip(gap - far, 0, 0.012)[:, None]
        now = now + inside * way
        # It drags on what is under it.
        touching = (inside > 0).astype(np.float32) * 0.6
        before = before + (now - before) * touching
        if extra is not None:
            now = extra(now)
    return now.astype(float), tris


def finer(points, faces):
    """Each face in four, and all of it rounder (Catmull and Clark, 1978), its borders too."""
    many, middles = len(points), points[faces].mean(1)
    sides = np.concatenate([faces[:, [k, (k + 1) % 4]] for k in range(4)])
    whose = np.tile(np.arange(len(faces)), 4)
    low = np.sort(sides, 1)
    key = low[:, 0].astype(np.int64) * many + low[:, 1]
    only, back = np.unique(key, return_inverse=True)
    ends = np.stack([only // many, only % many], 1)
    beside = np.bincount(back, minlength=len(only))
    around = np.stack([np.bincount(back, middles[whose, k], len(only)) for k in range(3)], 1)
    halves = points[ends].mean(1)
    border = beside == 1
    spots = np.where(border[:, None], halves, (points[ends].sum(1) + around) / 4)
    faced = np.bincount(faces.ravel(), minlength=many)
    of_faces = np.stack(
        [np.bincount(faces.ravel(), np.repeat(middles[:, k], 4), many) for k in range(3)], 1
    )
    of_sides = np.stack(
        [np.bincount(ends.ravel(), np.repeat(halves[:, k], 2), many) for k in range(3)], 1
    )
    met = np.bincount(ends.ravel(), minlength=many)
    n = np.maximum(faced, 1)[:, None]
    round_ = (of_faces / n + 2 * of_sides / np.maximum(met, 1)[:, None] + (n - 3) * points) / n
    edge = np.zeros(many, bool)
    edge[ends[border].ravel()] = True
    along = np.stack(
        [
            np.bincount(ends[border].ravel(), np.repeat(halves[border, k], 2), many)
            for k in range(3)
        ],
        1,
    )
    bordered = np.bincount(ends[border].ravel(), minlength=many)
    round_ = np.where(
        edge[:, None], (along / np.maximum(bordered, 1)[:, None] + points) / 2, round_
    )
    round_ = np.where((faced > 0)[:, None], round_, points)
    whole = np.concatenate([round_, spots, middles])
    of = back.reshape(4, -1).T + many
    made = [
        np.stack([faces[:, k], of[:, k], many + len(only) + np.arange(len(faces)), of[:, k - 1]], 1)
        for k in range(4)
    ]
    return whole, np.concatenate(made)


def check():
    ball = Field((-0.2, -0.2, -0.2), (0.2, 0.2, 0.2), 0.01)
    ball.values = (np.linalg.norm(ball.places(), axis=-1) - 0.12).astype(np.float32)
    points, faces = skin(ball)
    far = np.linalg.norm(points, axis=1)
    assert np.abs(far - 0.12).max() < 0.004, np.abs(far - 0.12).max()
    tris = np.concatenate([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
    out = normals(points, tris)
    assert (np.einsum("ij,ij->i", out, points) > 0).all()
    # Closed: each side is of two faces.
    _, sides, bends = threads(faces)
    assert len(sides) == len(bends) == len(tris) * 3 // 2
    # The distance to it, from its own faces, is what it was.
    again = distance(points, tris, 0.012, 0.05)
    spots = np.random.default_rng(1).uniform(-0.14, 0.14, (400, 3))
    true = np.linalg.norm(spots, axis=1) - 0.12
    near = np.abs(true) < 0.03
    assert np.abs(again.at(spots) - true)[near].max() < 0.006
    assert (again.at(spots)[true < -0.02] < 0).all()
    whole, fours = finer(points, faces)
    assert (
        len(fours) == 4 * len(faces) and np.abs(np.linalg.norm(whole, axis=1) - 0.12).max() < 0.005
    )
    # A sleeve a tenth too long for the arm in it folds, and stays round it.
    tube = Field((-0.12, -0.12, 0.0), (0.12, 0.12, 0.5), 0.012)
    place = tube.places()
    tube.values = (np.hypot(place[..., 0], place[..., 1]) - 0.066).astype(np.float32)
    points, faces = skin(tube)
    arm = Field((-0.2, -0.2, -0.2), (0.2, 0.2, 0.7), 0.012)
    place = arm.places()
    arm.values = (np.hypot(place[..., 0], place[..., 1]) - 0.052).astype(np.float32)
    held = ((points[:, 2] > 0.47) | (points[:, 2] < 0.03)).astype(float)
    points = points + np.random.default_rng(2).normal(0, 0.0004, points.shape)
    down, _ = settle(points, faces, lambda p, ends: 1.10, arm, held, steps=60)
    far = np.hypot(down[:, 0], down[:, 1])
    assert far.min() > 0.050 and 0.004 < np.ptp(far[held < 0.5]) < 0.05, (far.min(), np.ptp(far))
    print(f"a sleeve too long folds {np.ptp(far[held < 0.5]) * 1000:.0f} mm in and out")


if __name__ == "__main__":
    check()
