"""The light of the museum there was before, for what hasn't changed: a new
extinguisher doesn't ask for an hour and a half of the rest of the building.

A corner keeps its light if there was one of the same thing, in the same place and
looking the same way, and nothing is new or gone within `NEAR` of it. What is worked
out again is whole faces, with all of the museum round them.

It goes by names: whoever gives a material another colour gives it another name too, or
it keeps the one it had.

    ../museo/blender/blender-5.2.6-linux-x64/5.2/python/bin/python3.13 \\
        tools/museum/before.py      checks which ones it keeps
"""

import pathlib
import zlib

import numpy as np

# In metres: how far from what changes the light is worked out again. What it takes
# from further is less than what is seen.
NEAR = 0.45
CELL = 0.15
LIGHT, LIKE = ("steady", "later"), ("diffuse", "shine", "rough")
# Of what is steady, how much is the moon's.
NIGHT = "night"
# What is printed on something else takes no light from what is round it: with a new
# letter on each card, all that is in the cases would be worked out again.
PRINTED = (" print", " ink", " words", " pale", " accent", " holes")


def _marks(name, points, normals):
    """A number to each corner: of what it is, where it is and which way it looks."""
    of = np.uint64(zlib.crc32(name.encode()) + 1)
    # To a tenth of a millimetre, and to a couple of degrees.
    where = np.round(points.astype(np.float64) * 1e4).astype(np.int64)
    way = np.round(normals.astype(np.float64) * 24).astype(np.int64)
    found = np.full(len(points), of, dtype=np.uint64)
    for column in (*where.T, *way.T):
        mixed = found ^ column.astype(np.uint64)
        mixed = (mixed ^ (mixed >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        mixed = (mixed ^ (mixed >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        found = mixed ^ (mixed >> np.uint64(31))
    return found


def _together(marks, light):
    """The order that puts together the corners that share a place and, in that order,
    which one speaks for each: some come out of Blender with no light at all, from a face
    as thin as a hair, so it is the middle one of the others."""
    order = np.lexsort((light, marks))
    sorted_ = marks[order]
    starts = np.flatnonzero(np.r_[True, sorted_[1:] != sorted_[:-1]])[: len(marks)]
    many = np.diff(np.r_[starts, len(marks)])
    dark = np.add.reduceat(light[order] <= 0, starts) if len(starts) else many
    speaks = starts + np.minimum(dark + (many - dark) // 2, many - 1)
    return order, np.repeat(speaks, many)


def healed(points, normals, lights):
    """`lights`, several of the same corners, with the black ones as those beside them."""
    light = sum(each.sum(axis=1) for each in lights)
    order, speaks = _together(_marks("", points, normals), light)
    beside = np.empty(len(order), dtype=np.int64)
    beside[order] = order[speaks]
    return [np.where((light <= 0)[:, None], each[beside], each) for each in lights]


def evened(points, normals, lights):
    """`lights`, as smooth as they go over each flat side of what a lamp is inside of:
    whether each of its corners sees the lamp or not is by chance there, and it would come
    out in triangles. A side is what looks one way, and the light on it, a gentle hill."""
    sides = np.unique(np.round(normals * 4).astype(np.int64), axis=0, return_inverse=True)[1]
    out = [each.astype(np.float64) for each in lights]
    for side in range(sides.max(initial=-1) + 1):
        mine = np.flatnonzero(sides.ravel() == side)
        at = points[mine].astype(np.float64)
        at = (at - at.mean(axis=0)) / max(np.ptp(at, axis=0).max(), 1e-6)
        # Turned to its own two ways across: along the third it has no size.
        x, y = (at @ np.linalg.svd(at, full_matrices=False)[2][:2].T).T
        hill = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], axis=1)
        for each in out:
            fitted = hill @ np.linalg.lstsq(hill, each[mine], rcond=None)[0]
            low, high = np.percentile(each[mine], (10, 90), axis=0)
            each[mine] = np.clip(fitted, low, high)
    return [each.astype(np.float32) for each in out]


def _cells(points):
    """Which cell of space each is in, as one number."""
    at = np.floor(points.astype(np.float64) / CELL).astype(np.int64) + (1 << 19)
    return at[:, 0] << 40 | at[:, 1] << 20 | at[:, 2]


def _round_about(cells):
    """Those cells and all within `NEAR`."""
    reach = int(np.ceil(NEAR / CELL))
    steps = np.arange(-reach, reach + 1)
    aside = np.array(np.meshgrid(steps, steps, steps)).reshape(3, -1)
    aside = aside[:, (aside**2).sum(axis=0) <= (reach + 0.5) ** 2]
    aside = aside[0] * (1 << 40) + aside[1] * (1 << 20) + aside[2]
    cells = np.unique(cells)
    found = np.empty(0, dtype=np.int64)
    # A few at a time: all at once would be gigabytes.
    for some in np.array_split(cells, max(len(cells) // 20_000, 1)):
        found = np.union1d(found, (some[:, None] + aside[None]).ravel())
    return found


class Before:
    """What there was in the `museum.npz` and `museum.json` of another folder."""

    def __init__(self, folder, shapes):
        """`shapes`: the names in its order, from its `museum.json`."""
        self.data = np.load(pathlib.Path(folder) / "museum.npz")
        self.shapes = shapes
        # Whether it says by itself what the moon gives: those of before didn't.
        self.has_night = f"0-{NIGHT}" in self.data
        marks, places = [], []
        for n, name in enumerate(shapes):
            points = self.data[f"{n}-point"]
            marks.append(_marks(name, points, self.data[f"{n}-normal"]))
            places.append(np.stack([np.full(len(points), n), np.arange(len(points))]))
        marks, places = np.concatenate(marks), np.concatenate(places, axis=1).astype(np.int32)
        light = [self._light(n) for n in range(len(shapes))]
        light = np.concatenate(light) if light else np.empty(0, dtype=np.float32)
        order, self.speaks = _together(marks, light)
        self.marks, self.places = marks[order], places[:, order]
        # What was of corners that are gone is told by the ones nobody asks for.
        self.asked = np.zeros(len(marks), dtype=bool)
        # Glass and what is outside have no light of their own worked out: nobody asks for
        # them, and that isn't that they have gone.
        self.lit = np.array([self._is_lit(self.data[f"{n}-steady"]) for n in range(len(shapes))])

    def _light(self, n):
        """How much falls on each corner of one of the shapes, all of it together."""
        both = [self.data[f"{n}-{name}"].astype(np.float32).sum(axis=1) for name in LIGHT]
        return both[0] + both[1]

    @staticmethod
    def _is_lit(light):
        return bool(len(light)) and bool((light != light[0]).any())

    def find(self, name, points, normals):
        """Which of the ones there were each corner is, or -1."""
        marks = _marks(name, points, normals)
        found = np.searchsorted(self.marks, marks)
        found[found == len(self.marks)] = 0
        found = np.where(self.marks[found] == marks, self.speaks[found], -1)
        self.asked[found[found >= 0]] = True
        return found.astype(np.int32)

    def gone(self):
        """Where there was something that there isn't: all the corners of a kind that
        nobody has asked for. Of several in one place, one is enough."""
        first = np.searchsorted(self.marks, self.marks)
        left = ~np.logical_or.reduceat(self.asked, np.unique(first))
        which = np.unique(first)[left]
        shape, corner = self.places[:, which]
        shape, corner = shape[self.lit[shape]], corner[self.lit[shape]]
        points = [
            self.data[f"{n}-point"][corner[shape == n]]
            for n in np.unique(shape).tolist()
            if not self.shapes[n].endswith(PRINTED)
        ]
        return np.concatenate(points) if points else np.empty((0, 3), dtype=np.float32)

    def forget(self):
        """What tells the corners apart, once it is known which is which: from then on it is
        only memory, and working the light out needs all there is."""
        self.marks = self.speaks = self.asked = None

    def values(self, found, names):
        """What the corners it was given had, of each of the `names`."""
        shape, corner = self.places[:, np.maximum(found, 0)]
        out = [np.zeros((len(found), 3), dtype=np.float32) for _ in names]
        for n in np.unique(shape[found >= 0]).tolist():
            mine = (shape == n) & (found >= 0)
            for name, into in zip(names, out, strict=True):
                if (key := f"{n}-{name}") in self.data:
                    into[mine] = self.data[key][corner[mine]]
        return out


def to_do(before, shapes, spheres=(), around=True):
    """Of each shape, a name, its corners' points and normals and which face each corner
    is of: which corners it had before, and which of its faces are to be worked out.
    `spheres`: where the light itself has changed, by its middle and how far. Without
    `around`, what is beside what changes stays as it is."""
    found = [before.find(name, points, normals) for name, points, normals, _face in shapes]
    changed = np.empty(0, dtype=np.int64)
    if around:
        news = [
            points[which < 0]
            for (name, points, _normals, _face), which in zip(shapes, found, strict=True)
            if not name.endswith(PRINTED)
        ]
        changed = _round_about(_cells(np.concatenate([*news, before.gone()])))
    faces = []
    for (_name, points, _normals, face), which in zip(shapes, found, strict=True):
        again = (which < 0) | np.isin(_cells(points), changed)
        for x, y, z, far in spheres:
            again |= ((points - (x, y, z)) ** 2).sum(axis=1) < far * far
        faces.append(np.bincount(face, again, minlength=int(face.max(initial=-1)) + 1) > 0)
    return found, faces


def check():
    import json
    import tempfile

    def square(x, y, z=0.0):
        points = np.array([(x, y, z), (x + 0.1, y, z), (x + 0.1, y + 0.1, z), (x, y + 0.1, z)])
        return points.astype(np.float32), np.tile(np.float32([0, 0, 1]), (4, 1))

    def of(name, *squares):
        points, normals = (np.concatenate(each) for each in zip(*squares, strict=True))
        return name, points, normals, np.repeat(np.arange(len(squares)), 4)

    floor = of("floor", *(square(x, 0.0) for x in range(8)))
    lamp = of("lamp", square(2.0, 0.3, 0.2))
    # Over the last square, and nobody asks for its light: it has none.
    glass = of("glass", square(7.0, 0.0, 0.2))
    with tempfile.TemporaryDirectory() as folder:
        data = {}
        for n, (_name, points, normals, _face) in enumerate((floor, lamp, glass)):
            data |= {f"{n}-point": points, f"{n}-normal": normals}
            data[f"{n}-steady"] = points + 5 if n < 2 else points * 0
            data[f"{n}-later"] = points * 0
        np.savez(pathlib.Path(folder) / "museum.npz", **data)
        names = json.loads('["floor", "lamp", "glass"]')
        # The lamp has gone from the third square to beside the sixth.
        moved = of("lamp", square(5.0, 0.3, 0.2))
        before = Before(folder, names)
        found, faces = to_do(before, (floor, moved))
        assert (found[0] >= 0).all() and (found[1] < 0).all()
        assert faces[0].tolist() == [False, False, True, False, False, True, False, False]
        assert faces[1].all()
        before.forget()
        steady, _later = before.values(found[0], LIGHT)
        assert np.allclose(steady, floor[1] + 5)
        # What the moon gives is kept too, if it was told.
        assert not before.has_night
        nights = {f"{n}-{NIGHT}": data[f"{n}-steady"] * 0.25 for n in range(3)}
        np.savez(pathlib.Path(folder) / "museum.npz", **data, **nights)
        moonlit = Before(folder, names)
        assert moonlit.has_night
        (night,) = moonlit.values(moonlit.find(*floor[:3]), (NIGHT,))
        assert np.allclose(night, (floor[1] + 5) * 0.25)
        # What doesn't move keeps all, but where one says the light is another.
        _found, faces = to_do(Before(folder, names), (floor, lamp), [(7.0, 0.0, 0.0, 0.5)])
        assert faces[0].tolist() == [False] * 7 + [True] and not faces[1].any()
        # A new letter is worked out, and nothing round it.
        words = of("card print", square(1.0, 0.0, 0.001))
        _found, faces = to_do(Before(folder, names), (floor, lamp, words))
        assert faces[2].all() and not faces[0].any() and not faces[1].any()
        # Of the corners that share a place, a black one doesn't speak for the others.
        twice = [np.concatenate([each, each]) for each in floor[1:]]
        light = np.concatenate([floor[1] * 0, floor[1] + 5])
        data |= {"0-point": twice[0], "0-normal": twice[1]}
        data |= {"0-steady": light, "0-later": light * 0}
        np.savez(pathlib.Path(folder) / "museum.npz", **data)
        before = Before(folder, names)
        found, _faces = to_do(before, (floor, lamp))
        assert np.allclose(before.values(found[0], LIGHT)[0], floor[1] + 5)
        steady, later = healed(*twice[:2], [light, light * 0])
        assert np.allclose(steady, twice[0] + 5) and not later.any()
        # Of a plate with a lamp in it, each side keeps how much falls on it and loses its
        # spots; and one doesn't take what is the other's.
        rng = np.random.default_rng(3)
        flat = np.stack([rng.uniform(-1, 1, 800), np.zeros(800), rng.uniform(-1, 1, 800)], 1)
        front = np.arange(800)[:, None] % 2 == 0
        looks = np.where(front, (0.0, 1.0, 0.0), (0.0, -1.0, 0.0))
        falls = np.where(front, 1.0 + 0.3 * flat[:, :1], 0.2)
        spotted = np.repeat(falls * rng.choice([0.2, 1.0, 1.8], (800, 1)), 3, axis=1)
        (even,) = evened(flat, looks, [spotted])
        assert abs(even - falls).max() < 0.25 < abs(spotted - falls).max()
        # And the same place, for something else, is another.
        found, _faces = to_do(Before(folder, names), (("wall", *floor[1:]), lamp))
        assert (found[0] < 0).all()
    print("it keeps the light of what hasn't changed, and only that")


if __name__ == "__main__":
    check()
