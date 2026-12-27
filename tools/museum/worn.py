"""Paint that has come off: what is left of a line on a floor, as pieces with ragged edges and
not as squares. No Blender.

    python3 tools/museum/worn.py      checks it
"""

import numpy as np

# What is whole is laid in pieces as long as so many cells.
RUN = 8


def lumps(rng, shape, cell, wide):
    """Soft noise from nought to one over a grid, whose lumps are as big as `wide`."""
    rows, columns = shape
    v, u = np.arange(rows) * cell / wide[0], np.arange(columns) * cell / wide[1]
    knots = rng.random((int(v[-1]) + 2, int(u[-1]) + 2))
    (i, y), (j, x) = ((w.astype(int), w % 1.0) for w in (v, u))
    y, x = (w * w * (3 - 2 * w) for w in (y[:, None], x[None, :]))
    a, b = knots[np.ix_(i, j)], knots[np.ix_(i, j + 1)]
    c, d = knots[np.ix_(i + 1, j)], knots[np.ix_(i + 1, j + 1)]
    return (a * (1 - x) + b * x) * (1 - y) + (c * (1 - x) + d * x) * y


def pieces(left, cell):
    """The corners and the faces of where `left` is over nought: a grid of numbers, by across
    and along. Between a corner that is in and one that is out, the edge goes where nought
    would be."""
    spots, faces, known = [], [], {}

    def spot(key, place):
        if key not in known:
            known[key] = len(spots)
            spots.append(place)
        return known[key]

    def corner(i, j):
        return spot((i, j), (j * cell, i * cell))

    def between(one, other):
        (i, j), (k, m) = sorted((one, other))
        share = left[i, j] / (left[i, j] - left[k, m])
        return spot((i, j, k, m), ((j + (m - j) * share) * cell, (i + (k - i) * share) * cell))

    inside = left > 0
    whole = inside[:-1, :-1] & inside[1:, :-1] & inside[:-1, 1:] & inside[1:, 1:]
    some = inside[:-1, :-1] | inside[1:, :-1] | inside[:-1, 1:] | inside[1:, 1:]
    for i in range(whole.shape[0]):
        j = 0
        while j < whole.shape[1]:
            if whole[i, j]:
                end = j + 1
                while end < whole.shape[1] and end - j < RUN and whole[i, end]:
                    end += 1
                faces.append((corner(i, j), corner(i, end), corner(i + 1, end), corner(i + 1, j)))
                j = end
                continue
            if some[i, j]:
                ring = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                face = []
                for one, other in zip(ring, ring[1:] + ring[:1]):
                    if inside[one]:
                        face.append(corner(*one))
                    if inside[one] != inside[other]:
                        face.append(between(one, other))
                # Two corners across from each other: what joins them is still one piece.
                faces.append(tuple(face))
            j += 1
    return np.array(spots).reshape(-1, 2), faces


def line(rng, long, wide, cell=0.004):
    """What is left of a line of paint that long: hardly any where one turns, at its ends; worn
    from its edges in, chipped, and scratched by what has been dragged along it."""
    shape = (round(wide / cell) + 1, round(long / cell) + 1)
    along, across = np.arange(shape[1]) * cell, np.arange(shape[0]) * cell
    left = 0.60 + 0.26 * np.sin(along * 1.7 + rng.uniform(0, 7)) + 0.14 * np.sin(along * 6.3)
    left -= 0.35 * np.clip((0.5 - np.minimum(along, along[-1] - along)) / 0.35, 0, 1)
    edge = np.minimum(across, wide - across)[:, None]
    worn = 0.50 * lumps(rng, shape, cell, (0.030, 0.060)) + 0.30 * lumps(
        rng, shape, cell, (0.011, 0.014)
    )
    worn += 0.20 * lumps(rng, shape, cell, (0.005, 0.090))
    worn += 0.16 * np.clip(1 - edge / 0.010, 0, 1)
    found = np.clip(left, 0.06, 0.93) * 0.62 + 0.18 - worn
    # Its two edges were laid straight, and there it ends.
    return np.where(np.abs(found) < 1e-4, 1e-4, found)


def area(spots, faces):
    total = 0.0
    for face in faces:
        x, y = spots[list(face)].T
        total += (x * np.roll(y, -1) - y * np.roll(x, -1)).sum() / 2
    return total


def check():
    rng = np.random.default_rng(7)
    left = line(rng, 4.0, 0.050)
    spots, faces = pieces(left, 0.004)
    # All of them face up, none is out of the line, and some of it is left and some isn't.
    for face in faces:
        assert len(face) >= 3 and area(spots, [face]) > -1e-12, face
    assert spots.min() >= 0 and spots[:, 0].max() < 4.001 and spots[:, 1].max() < 0.0521
    share = area(spots, faces) / (4.0 * 0.050)
    assert 0.35 < share < 0.85, share
    # With all of it left it is the whole line, in few pieces.
    spots, faces = pieces(np.ones((3, 17)), 0.004)
    assert len(faces) == 4 and abs(area(spots, faces) - 0.008 * 0.064) < 1e-9
    print(f"{share:.0%} of the line is left")


if __name__ == "__main__":
    check()
