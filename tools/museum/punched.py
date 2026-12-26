"""A punched card as it was: of stock a fifth of a millimetre thick, with a corner cut and
holes that go through it, so that light does too. None is flat once it has been through a
machine, and some have been stepped on.

Only numbers, no Blender. All the cards have as many corners, in the same order, as what
flies in a flock has to (`museum_to_engine.FLOCK`).

    python3 tools/museum/punched.py     checks that they are whole
"""

import math

import numpy as np

# Half as long and half as wide as one is, how thick, how much of a corner is cut, and its
# holes: how many, how far apart they can be, and half of each.
LONG, WIDE, THICK, CUT = 0.09365, 0.0413, 0.00020, 0.0100
COLUMNS, PITCH, ROWS, LINE = 80, 0.00221, 12, 0.00635
HALF_HOLE = np.array([0.00070, 0.00160])
HOLES = 20


def punched(rng):
    """The columns that have a hole, from left to right, and which row it is in. None under
    the corner that is cut."""
    columns = np.sort(rng.choice(np.arange(3, COLUMNS), HOLES, replace=False))
    return columns, rng.integers(0, ROWS, HOLES)


def _places(columns, rows):
    """Across and up: the middle of each hole."""
    return (columns - (COLUMNS - 1) / 2) * PITCH, (rows - (ROWS - 1) / 2) * LINE


def flat(columns, rows):
    """Its corners before it is bent, (many, 3), the third over nought on its face and under
    it on its back; and its faces: a strip between one hole and the next, and each strip
    with a hole in two pieces."""
    u, v = _places(columns, rows)
    corners, faces = [], []

    def corner(x, y, side):
        corners.append((x, y, side * THICK / 2))
        return len(corners) - 1

    def quad(x0, x1, low, high):
        """`low` and `high`, at both ends."""
        for side in (1, -1):
            a, b = corner(x0, low[0], side), corner(x1, low[1], side)
            c, d = corner(x1, high[1], side), corner(x0, high[0], side)
            faces.append((a, b, c, d) if side > 0 else (d, c, b, a))

    def wall(one, other):
        """From its face to its back, along an edge that has it on its left."""
        a, b = corner(*one, 1), corner(*other, 1)
        c, d = corner(*other, -1), corner(*one, -1)
        faces.append((a, d, c, b))

    def top(x):
        return WIDE - CUT + min(max(x + LONG, 0.0), CUT)

    left = -LONG
    for k in range(HOLES + 1):
        right = u[k] - HALF_HOLE[0] if k < HOLES else LONG
        # The first is split where the cut of its corner ends.
        edges = (left, -LONG + CUT, right) if k == 0 else (left, right)
        for x0, x1 in zip(edges, edges[1:]):
            quad(x0, x1, (-WIDE, -WIDE), (top(x0), top(x1)))
            wall((x0, -WIDE), (x1, -WIDE))
            wall((x1, top(x1)), (x0, top(x0)))
        if k == HOLES:
            break
        left, low, high = u[k] + HALF_HOLE[0], v[k] - HALF_HOLE[1], v[k] + HALF_HOLE[1]
        quad(right, left, (-WIDE, -WIDE), (low, low))
        quad(right, left, (high, high), (top(right), top(left)))
        wall((right, -WIDE), (left, -WIDE))
        wall((left, top(left)), (right, top(right)))
        for one, other in (((right, low), (right, high)), ((right, high), (left, high)), ((left, high), (left, low)), ((left, low), (right, low))):  # fmt: skip
            wall(other, one)
    wall((-LONG, top(-LONG)), (-LONG, -WIDE))
    wall((LONG, -WIDE), (LONG, WIDE))
    return np.array(corners), faces


def bent(points, bend, twist=0.0, crease=None):
    """Where `points` go once it is bent. `bend`, how high its ends get over its middle, in
    metres; `twist`, how much more on one side than on the other; `crease`, where along it
    and by what angle it was folded. It is as long as it was: it is bent, not pulled."""
    u, v, side = np.asarray(points, dtype=np.float64).T
    steps = np.linspace(-LONG, LONG, 561)
    angle = 2 * bend / LONG**2 * steps
    if crease:
        # As wide as a pencil, which is how stock that thick folds.
        angle = angle + crease[1] * 0.5 * (1 + np.tanh((steps - crease[0]) / 0.0012))
        angle = angle - angle[np.abs(steps).argmin()]
    apart = steps[1] - steps[0]

    def along(of):
        sums = np.concatenate([[0.0], np.cumsum((of[1:] + of[:-1]) / 2 * apart)])
        return np.interp(u, steps, sums - np.interp(0.0, steps, sums))

    lean = np.interp(u, steps, angle)
    x = along(np.cos(angle)) - side * np.sin(lean)
    z = along(np.sin(angle)) + twist * u * v + side * np.cos(lean)
    return np.stack([x, v, z], axis=1)


def spoiled(rng, creased=0.16):
    """How one is bent, for `bent`: `creased`, how many have been folded too, out of one."""
    crease = None
    if rng.random() < creased:
        crease = rng.uniform(-0.6, 0.6) * LONG, rng.choice((-1, 1)) * rng.uniform(0.35, 1.25)
    return rng.normal(0, 0.0055), rng.normal(0, 0.9), crease


def stripe(back, many=24):
    """The stripe along its upper edge, a hair over its face and before it is bent: `back`,
    how far from that edge it begins and ends."""
    along = np.linspace(-LONG + CUT, LONG, many)
    points = [np.stack([along, np.full(many, WIDE - b), np.full(many, THICK / 2 + 0.00006)], 1) for b in back]  # fmt: skip
    return np.concatenate(points), [(k, k + 1, k + many + 1, k + many) for k in range(many - 1)]


def check():
    rng = np.random.default_rng(80)
    sizes = set()
    for _ in range(40):
        points, faces = flat(*punched(rng))
        sizes.add((len(points), len(faces)))
        # As much stock as there was, less its holes and its corner.
        a, b, c, d = (points[[face[k] for face in faces]] for k in range(4))
        normal = np.cross(c - a, d - b) / 2
        # Up on its face and down on its back: nothing is inside out.
        lies = np.abs(normal[:, 2]) > 1e-12
        assert np.all(np.sign(normal[lies, 2]) == np.sign(a[lies, 2]))
        face = normal[normal[:, 2] > 0, 2].sum()
        whole = 4 * LONG * WIDE - CUT**2 / 2 - HOLES * 4 * HALF_HOLE.prod()
        assert abs(face / whole - 1) < 1e-6, (face, whole)
        # Shut all round: what looks one way is made up for by what looks the other.
        assert np.abs(normal.sum(axis=0)).max() < 1e-9, normal.sum(axis=0)
    assert len(sizes) == 1, "they have to have as many corners"
    # Bent, it is as long as it was.
    line = np.stack([np.linspace(-LONG, LONG, 200), np.zeros(200), np.zeros(200)], 1)
    for how in ((0.006, 0.0, None), (0.0, 0.0, (0.02, 1.2)), (-0.004, 0.0, (-0.03, -0.8))):
        made = bent(line, *how)
        long = np.linalg.norm(np.diff(made, axis=0), axis=1).sum()
        assert abs(long / (2 * LONG) - 1) < 2e-3, long
        assert np.abs(made[len(made) // 2]).max() < 1e-3
    made = bent(flat(*punched(rng))[0], *spoiled(rng, 1.0))
    assert np.isfinite(made).all() and math.isclose(np.ptp(made[:, 1]), 2 * WIDE, rel_tol=1e-6)
    points, faces = stripe((0.0052, 0.0010))
    assert len(faces) == len(points) / 2 - 1 and points[:, 2].min() > THICK / 2
    print(f"the cards are whole: {sizes.pop()} corners and faces to each")


if __name__ == "__main__":
    check()
