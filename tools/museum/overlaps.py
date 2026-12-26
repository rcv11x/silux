"""Finds where two things of the museum are in the same place: two flat faces, one on the
other and both looking the same way. The card can't tell which goes first, and as one walks
they take turns to be seen.

    python3 tools/museum/overlaps.py              checks it
    python3 tools/museum/overlaps.py MUSEUM...    looks for them where the light was left

Places are looked at on each face, so many to a square metre, and asked whether they are also
in a face of something else that is at the same height.
"""

import json
import pathlib
import sys

import numpy as np
import plan

# How near two faces have to be to fight for the same points of the screen, in metres: what
# is printed on a card is a little further than that; how far apart the places that are
# looked at are; and the least that is worth saying, in square metres: two open hands.
SAME, EACH, ENOUGH = 0.00004, 0.02, 0.02
# What is seen through, what isn't drawn and what never stays where it is.
LEFT_OUT = ("grey pane", "water", "night sky", "tree", "houses", "lit window")


def _told(three):
    """Of each triangle: which way it looks, how far its plane is from nought and how big it
    is; two of them for those that have no size."""
    across = np.cross(three[:, 1] - three[:, 0], three[:, 2] - three[:, 0])
    twice = np.linalg.norm(across, axis=1)
    way = across / np.maximum(twice, 1e-12)[:, None]
    return way, (way * three[:, 0]).sum(axis=1), twice / 2


def _inside(places, three, way):
    """Whether each place, that is on the plane of its triangle, is well in it."""
    found = np.ones(len(places), dtype=bool)
    for k in range(3):
        a, b = three[:, k], three[:, (k + 1) % 3]
        edge = b - a
        side = np.einsum("ij,ij->i", np.cross(edge, places - a), way)
        # A millimetre in: what only touches doesn't overlap.
        found &= side > 0.001 * np.linalg.norm(edge, axis=1)
    return found


def overlapped(shapes, seen=None, seed=3):
    """`shapes`, a name and its triangles each. Of each two that share some of their place:
    their names, how much, and one of the places. With `seen`, that says whether anybody
    gets to see a place, only those that are seen."""
    three = np.concatenate([each for _, each in shapes])
    whose = np.repeat(np.arange(len(shapes)), [len(each) for _, each in shapes])
    way, _, size = _told(three.astype(np.float64))
    # By what they look at most, for it not to be all of the museum at once.
    looks = np.abs(way).argmax(axis=1)
    all_ = []
    for axis in range(3):
        these = np.flatnonzero((looks == axis) & (size > 1e-6))
        rng = np.random.default_rng(seed + axis)
        all_ += _found(three[these].astype(np.float64), whose[these], rng)
    if not all_:
        return []
    pairs, places, before = (np.concatenate(each) for each in zip(*all_, strict=True))
    # Counted by its place, for none to count twice.
    where = np.floor(places / EACH).astype(np.int64)
    _, first = np.unique(np.column_stack([pairs, where]), axis=0, return_index=True)
    if seen:
        # What is right before it is where whoever sees it would be looking from.
        first = first[[seen(*spot) for spot in before[first].tolist()]]
    pairs, places = pairs[first], places[first]
    told = []
    for pair in np.unique(pairs, axis=0):
        mine = (pairs == pair).all(axis=1)
        much = mine.sum() * EACH**2
        if much >= ENOUGH:
            one, other = (shapes[n][0] for n in pair)
            told.append((one, other, much, tuple(np.median(places[mine], axis=0))))
    return sorted(told, key=lambda each: -each[2])


def _found(three, whose, rng):
    """Of some triangles, each two shapes that have a place in both, and that place."""
    if not len(three):
        return
    way, plane, size = _told(three)
    many = rng.poisson(size / EACH**2) + 1
    of = np.repeat(np.arange(len(three)), many)
    share = rng.random((len(of), 2))
    share = np.where(share.sum(axis=1, keepdims=True) > 1, 1 - share, share)
    a, b, c = three[of].transpose(1, 0, 2)
    places = a + (b - a) * share[:, :1] + (c - a) * share[:, 1:]

    # Those of the same cell, that look the same way and are as far: the only ones that can
    # be one on the other. A plane that falls between two heights is looked for in both.
    cell = np.floor(places / (2 * EACH)).astype(np.int64)
    looks = np.round(way[of] * 50).astype(np.int64)
    weights = np.array([73856093, 19349663, 83492791, 1299709, 15485863, 32452843])
    same_cell = cell @ weights[:3] + looks @ weights[3:]
    del cell, looks
    for shift in (0.0, 0.5):
        high = np.floor(plane[of] / (2 * SAME) + shift).astype(np.int64)
        rank = same_cell + high * 49979687
        order = np.argsort(rank, kind="stable")
        rank, sorted_of = rank[order], of[order]
        # Each place against the triangle of those that come next in its cell.
        for step in range(1, 25):
            same = rank[step:] == rank[:-step]
            if not same.any():
                break
            one, other = sorted_of[:-step][same], sorted_of[step:][same]
            here, there = places[order[:-step][same]], places[order[step:][same]]
            for mine, hers, at in ((one, other, here), (other, one, there)):
                apart = whose[mine] != whose[hers]
                mine, hers, at = mine[apart], hers[apart], at[apart]
                near = np.abs((way[hers] * at).sum(axis=1) - plane[hers]) < SAME
                near &= (way[mine] * way[hers]).sum(axis=1) > 0.999
                mine, hers, at = mine[near], hers[near], at[near]
                good = _inside(at, three[hers], way[hers])
                pair = np.column_stack([whose[mine[good]], whose[hers[good]]])
                yield np.sort(pair, axis=1), at[good], at[good] + 0.003 * way[hers[good]]


def of_the_museum(folder):
    """All that is drawn there and stays where it is, with the places of the plan."""
    folder = pathlib.Path(folder)
    about = json.loads((folder / "museum.json").read_text(encoding="utf-8"))["shapes"]
    found = []
    with np.load(folder / "museum.npz") as shapes:
        for n, shape in enumerate(about):
            if shape["name"] in LEFT_OUT or shape["moves"]:
                continue
            points = shapes[f"{n}-point"][shapes[f"{n}-corner"]].reshape(-1, 3, 3)
            found.append((f"{shape['name']} [{n}]", points + (*plan.FIRST_CASE, 0.0)))
    return found


def check():
    """Two floors that share a hand's breadth under a door, and what only looks like it."""

    def flat(left, bottom, right, top, z, down=False):
        corners = np.array([(left, bottom, z), (right, bottom, z), (right, top, z), (left, top, z)])
        order = [(0, 2, 1), (0, 3, 2)] if down else [(0, 1, 2), (0, 2, 3)]
        return corners[np.array(order)]

    wood, stone = ("wood", flat(0, 0, 10, 8.12, 0)), ("stone", flat(0, 7.88, 10, 20, 0))
    ((one, other, much, place),) = overlapped([wood, stone])
    # Two metres and four tenths, and some places nobody happened to look at.
    assert (one, other) == ("wood", "stone") and 1.4 < much < 2.6, much
    assert 7.88 < place[1] < 8.12 and abs(place[2]) < 1e-9, place
    # Cut where they meet; one under the other; and back to back.
    for other in (flat(0, 8.12, 10, 20, 0), flat(0, 0, 10, 8, -0.004), flat(0, 0, 10, 8, 0, True)):
        assert not overlapped([wood, ("other", other)])
    # Whoever is over nothing but itself isn't told.
    assert not overlapped([("wood", np.concatenate([flat(0, 0, 4, 4, 0), flat(1, 1, 3, 3, 0)]))])
    # The museum's own floors and ceilings, as `building.py` lays them: each to its place,
    # and none of what is seen without one.
    every = [name for name in plan.ROOMS if name != "courtyard"] + [*range(len(plan.BETWEEN))]
    floors = [(str(name), flat(*plan.reach(name), 0)) for name in every]
    floors.append(("courtyard", flat(*plan.ROOMS["courtyard"][:4], 0)))
    assert not overlapped(floors)
    for x in np.arange(0.05, 28, 0.1):
        for y in np.arange(0.05, 37.6, 0.1):
            if plan.seen(x, y, 0.001):
                under = [n for n in every if _holds(plan.reach(n), x, y)]
                under += ["courtyard"] if _holds(plan.ROOMS["courtyard"], x, y) else []
                assert len(under) == 1, (x, y, under)
    # Under the door between the desk and the valves, and inside the wall beside it.
    assert plan.seen(5, 8, 0.001) and not plan.seen(2, 8, 0.001) and not plan.seen(5, 5, 3.05)
    print("two floors in the same place are found, and nothing that isn't")


def _holds(box, x, y):
    return box[0] <= x < box[2] and box[1] <= y < box[3]


def main():
    if len(sys.argv) == 1:
        check()
        return
    wrong = 0
    for folder in sys.argv[1:]:
        for one, other, much, place in overlapped(of_the_museum(folder), plan.seen):
            x, y, z = place
            print(f"{much:7.3f} m2  {one} and {other}, by {x:.2f}, {y:.2f}, {z:.2f}")
            wrong += 1
    print(f"{wrong} places where two things are one on the other")
    raise SystemExit(min(wrong, 1))


if __name__ == "__main__":
    main()
