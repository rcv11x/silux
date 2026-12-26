"""Makes a hole in what the museum already is, with no other light than the one it has: the
triangles a door goes through are cut along its edges, and what is left of each keeps the
colours and the light it had there.

    python3 tools/museum/cut.py        checks it

The engine leaves out of the museum every triangle whose box touches the hole's (see
`apart.rs`), and the room's file brings these pieces instead. Both have to choose the same
ones, so both do it with numbers of four bytes.
"""

import numpy as np


def touched(three, holes):
    """Which triangles the engine leaves out: `three`, their corners, and `holes`, two
    corners each."""
    three = np.asarray(three, dtype="<f4")
    low, high = three.min(axis=1), three.max(axis=1)
    found = np.zeros(len(three), dtype=bool)
    for hole in np.asarray(holes, dtype="<f4").reshape(-1, 6):
        found |= (low < hole[3:]).all(axis=1) & (high > hole[:3]).all(axis=1)
    return found


def _split(piece, axis, at, side):
    """A flat piece, as its corners with whatever goes with each, on both sides of a plane:
    first what is past it, on the side that is said, and then what isn't."""
    away = (piece[:, axis] - at) * side
    out, rest = [], []
    for k, here in enumerate(piece):
        there, a, b = piece[(k + 1) % len(piece)], away[k], away[(k + 1) % len(piece)]
        if a >= 0:
            out.append(here)
        if a <= 0:
            rest.append(here)
        if a * b < 0:
            between = here + (there - here) * (a / (a - b))
            out.append(between)
            rest.append(between)
    return [np.array(part) if len(part) > 2 else None for part in (out, rest)]


def around(piece, hole):
    """What is left of a flat piece round a hole: so many pieces, and none in it."""
    found = []
    for axis in range(3):
        for at, side in ((hole[axis], -1), (hole[axis + 3], 1)):
            out, piece = _split(piece, axis, at, side)
            if out is not None and _big(out):
                found.append(out)
            if piece is None or not _big(piece):
                return found
    return found


def _big(piece):
    """Whether it has any surface: what only touches the hole has none in it."""
    across = np.cross(piece[1:-1, :3] - piece[0, :3], piece[2:, :3] - piece[0, :3])
    return np.linalg.norm(across, axis=1).sum() > 1e-9


def light_of(packed):
    """The three numbers `blocks.shared` keeps in one."""
    scale = np.exp2((packed >> 27).astype(np.float64) - 24)
    return np.stack([(packed >> shift & 511) * scale for shift in (0, 9, 18)], axis=1)


def remains(corners, order, holes, shared):
    """What is left of a shape, as the engine has it, round some holes: its corners and the
    order they go in, or nothing if none of them touches it. `shared` packs a light."""
    three = order.reshape(-1, 3)
    chosen = three[touched(corners["point"][three], holes)]
    if not len(chosen):
        return None
    fields = [name for name in corners.dtype.names if name not in ("point", "later")]
    wide = [corners[name].reshape(len(corners), -1).astype(np.float64) for name in fields]
    all_ = np.concatenate([corners["point"], light_of(corners["later"]), *wide], axis=1)
    pieces = [all_[each] for each in chosen]
    for hole in np.asarray(holes, dtype="<f4").reshape(-1, 6).astype(np.float64):
        pieces = [part for piece in pieces for part in around(piece, hole)]
    if not pieces:
        return corners[:0], order[:0]
    rows = np.concatenate(pieces)
    made = np.zeros(len(rows), dtype=corners.dtype)
    made["point"], made["later"] = rows[:, :3], shared(rows[:, 3:6].astype(np.float32))
    here = 6
    for name, values in zip(fields, wide, strict=True):
        some = rows[:, here : here + values.shape[1]]
        here += values.shape[1]
        kind = corners.dtype[name].base
        some = np.round(some) if kind.kind in "iu" else some
        made[name] = some.reshape(made[name].shape).astype(kind)
    faces, first = [], 0
    for piece in pieces:
        faces += [(first, first + k, first + k + 1) for k in range(1, len(piece) - 1)]
        first += len(piece)
    return made, np.array(faces, dtype="<u4").ravel()


def area(corners, order):
    three = corners["point"][order.reshape(-1, 3)].astype(np.float64)
    across = np.cross(three[:, 1] - three[:, 0], three[:, 2] - three[:, 0])
    return np.linalg.norm(across, axis=1).sum() / 2


def check():
    """A wall of two triangles with a door in it: it loses the door and nothing else, its
    light doesn't change where it still is, and nothing is left in the hole."""
    layout = np.dtype([("point", "<f4", 3), ("later", "<u4"), ("still", "<f2", 4), ("diffuse", "u1", 4)])  # fmt: skip
    pack = lambda light: np.zeros(len(light), "<u4")  # noqa: E731
    wall = np.zeros(4, dtype=layout)
    wall["point"] = [(0, 5, 0), (10, 5, 0), (10, 5, 4), (0, 5, 4)]
    # As bright as it is far along.
    wall["still"][:, 0], wall["diffuse"] = wall["point"][:, 0], 200
    order = np.array([0, 1, 2, 0, 2, 3], dtype="<u4")
    door = (3.0, 4.9, 0.0, 4.5, 5.1, 2.5)
    left, faces = remains(wall, order, [door], pack)
    assert abs(area(left, faces) - (40 - 1.5 * 2.5)) < 1e-4, area(left, faces)
    assert np.abs(left["still"][:, 0] - left["point"][:, 0]).max() < 0.01
    assert (left["diffuse"] == 200).all()
    middles = left["point"][faces.reshape(-1, 3)].mean(axis=1)
    inside = (middles[:, 0] > 3) & (middles[:, 0] < 4.5) & (middles[:, 2] < 2.5)
    assert not inside.any()
    # They look the way they looked.
    three = left["point"][faces.reshape(-1, 3)]
    across = np.cross(three[:, 1] - three[:, 0], three[:, 2] - three[:, 0])
    assert (across[:, 1] < 0).all()
    # Two doors, one that is all of it, and one that isn't there.
    left, faces = remains(wall, order, [door, (6.0, 4.9, 0.0, 7.0, 5.1, 2.0)], pack)
    assert abs(area(left, faces) - (40 - 3.75 - 2.0)) < 1e-4
    left, faces = remains(wall, order, [(-1.0, 4.0, -1.0, 11.0, 6.0, 5.0)], pack)
    assert not len(faces)
    assert remains(wall, order, [(3.0, 6.0, 0.0, 4.0, 7.0, 2.0)], pack) is None
    some = np.array([[0.5, 0.25, 3.0]], dtype=np.float32)
    from blocks import shared

    assert np.allclose(light_of(shared(some)), some, rtol=0.01)
    print("a door takes away the door, and nothing else")


if __name__ == "__main__":
    check()
