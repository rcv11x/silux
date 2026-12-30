"""All that goes on the guard's coat and round it: its front that laps over, lapels, collar,
pockets, shoulder straps and cuffs; his shirt and his tie; brass that has been polished for
years and leather that hasn't; his cap, his trousers and his shoes; and the torch. No Blender.

    python3 tools/museum/guard_dress.py      checks it

What is laid on the coat finds where the coat is, folds and all: see `Seen`. Each piece says what
it is made of, by its number in `MADE`, that `guard.glsl` has too.
"""

import numpy as np
from guard_coat import BELT, HEM, Coat, ramp
from guard_stance import HELD, LONG, THICK, unit

MADE = ("skin", "hand", "eye", "wool", "lining", "shirt", "tie", "leather", "patent", "brass", "steel", "glass", "sole", "horn", "bulb")  # fmt: skip
TURN = 2 * np.pi
# Where his coat shuts: how far past the middle the edge of his left side gets, and how high its
# lapel starts to turn. And where that meets the collar, at each side.
EDGE, BREAK, COLLAR = 0.080, 1.118, (0.068, 1.436)


def quads(rows, columns, shut=False):
    """The faces of a net of so many rows and columns of corners; `shut`, each row is a ring."""
    k, j = np.meshgrid(
        np.arange(rows - 1), np.arange(columns if shut else columns - 1), indexing="ij"
    )
    at = lambda a, b: (a * columns + b % columns).ravel()  # noqa: E731
    return np.stack([at(k, j), at(k, j + 1), at(k + 1, j + 1), at(k + 1, j)], 1)


class Seen:
    """A piece of cloth seen from one side, as how near it is at each place: `across` and `up`
    are the axes of the picture, and `sign` says from which side one looks."""

    # How far apart its points are, and how far past its edge it goes on, in points.
    STEP, PAST = 0.0025, 60

    def __init__(self, points, faces, across=0, up=2, sign=1.0):
        self.axes, self.sign = (across, up, 3 - across - up), sign
        flat = points[:, [across, up]]
        self.low = flat.min(0) - 0.02
        size = np.ceil((flat.max(0) + 0.02 - self.low) / self.STEP).astype(int) + 1
        self.far = np.full(size, -9.0)
        on = (flat - self.low) / self.STEP
        deep = points[:, self.axes[2]] * sign
        tris = np.concatenate([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
        for tri in tris:
            (a, b, c), z = on[tri], deep[tri]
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
            hit = (s > -1e-6) & (t > -1e-6) & (s + t < 1 + 1e-6)
            value = z[0] + s * (z[1] - z[0]) + t * (z[2] - z[0])
            here = self.far[i0:i1, j0:j1]
            here[hit] = np.maximum(here[hit], value[hit])
        # Where there is none of it, what is nearest: a pocket may stand out past a fold.
        for _ in range(self.PAST):
            empty = self.far < -8
            if not empty.any():
                break
            total, many = np.zeros(self.far.shape), np.zeros(self.far.shape)
            for axis in (0, 1):
                for step in (1, -1):
                    beside = np.roll(self.far, step, axis)
                    good = beside > -8
                    total += np.where(good, beside, 0)
                    many += good
            self.far = np.where(empty & (many > 0), total / np.maximum(many, 1), self.far)

    def smooth(self, times):
        """The same without its smallest folds: what is stiff bridges them."""
        other = object.__new__(Seen)
        other.axes, other.sign, other.low = self.axes, self.sign, self.low
        far = self.far
        for _ in range(times):
            for axis in (0, 1):
                far = np.maximum(
                    far, (np.roll(far, 1, axis) + 2 * far + np.roll(far, -1, axis)) / 4
                )
                far = (np.roll(far, 1, axis) + 2 * far + np.roll(far, -1, axis)) / 4
        other.far = far
        return other

    def on(self, a, b, out=0.0):
        """The places there, that far out of the cloth."""
        u, v = (
            (np.asarray(a, float) - self.low[0]) / self.STEP,
            (np.asarray(b, float) - self.low[1]) / self.STEP,
        )
        i = np.clip(u.astype(int), 0, self.far.shape[0] - 2)
        j = np.clip(v.astype(int), 0, self.far.shape[1] - 2)
        s, t = u - i, v - j
        q = [self.far[i, j], self.far[i + 1, j], self.far[i, j + 1], self.far[i + 1, j + 1]]
        deep = (q[0] * (1 - s) + q[1] * s) * (1 - t) + (q[2] * (1 - s) + q[3] * s) * t
        slope_a = ((q[1] - q[0]) * (1 - t) + (q[3] - q[2]) * t) / self.STEP
        slope_b = ((q[2] - q[0]) * (1 - s) + (q[3] - q[1]) * s) / self.STEP
        slope_a, slope_b = np.clip(slope_a, -1.5, 1.5), np.clip(slope_b, -1.5, 1.5)
        way = np.zeros((*np.shape(deep), 3))
        way[..., self.axes[0]], way[..., self.axes[1]] = -slope_a, -slope_b
        way[..., self.axes[2]] = self.sign
        way /= np.linalg.norm(way, axis=-1, keepdims=True)
        found = np.zeros_like(way)
        found[..., self.axes[0]], found[..., self.axes[1]] = a, b
        found[..., self.axes[2]] = deep * self.sign
        return found + way * np.asarray(out)[..., None], way


class Front:
    """How far ahead something is that is seen from before: at some heights, and across."""

    def __init__(self, z, x, y):
        self.z, self.x, self.y = z, x, y

    def at(self, x, z):
        i = np.interp(z, self.z, np.arange(len(self.z)))
        j = np.interp(x, self.x, np.arange(len(self.x)))
        a, b = (
            np.minimum(i.astype(int), len(self.z) - 2),
            np.minimum(j.astype(int), len(self.x) - 2),
        )
        s, t, y = i - a, j - b, self.y
        return (y[a, b] * (1 - s) + y[a + 1, b] * s) * (1 - t) + (y[a, b + 1] * (1 - s) + y[a + 1, b + 1] * s) * t  # fmt: skip

    def finer(self, times):
        """The same with so many times its places, and as smooth between them."""
        z = np.linspace(self.z[0], self.z[-1], (len(self.z) - 1) * times + 1)
        x = np.linspace(self.x[0], self.x[-1], (len(self.x) - 1) * times + 1)
        y = self.at(*np.meshgrid(x, z))
        for _ in range(times * times):
            y[1:-1] = (y[:-2] + 2 * y[1:-1] + y[2:]) / 4
            y[:, 1:-1] = (y[:, :-2] + 2 * y[:, 1:-1] + y[:, 2:]) / 4
        return Front(z, x, y)


class Strip:
    """Something that hangs before him: at each height, where its middle is, half as wide as it
    is and how far ahead."""

    def __init__(self, h, aside, half, y):
        # From the lowest up.
        self.h, self.aside, self.half, self.y = h[::-1], aside[::-1], half[::-1], y[::-1]

    def front(self, x, z):
        """How far ahead it is there, and nowhere where it isn't."""
        aside, half = np.interp(z, self.h, self.aside), np.interp(z, self.h, self.half)
        u = (x - aside) / half
        across = np.linspace(-1, 1, self.y.shape[1])
        found = Front(self.h, across, self.y).at(np.clip(u, -1, 1), z)
        there = (np.abs(u) < 1.06) & (z > self.h[0] - 0.002) & (z < self.h[-1] + 0.002)
        return np.where(there, found, -1.0)


class Dress:
    """Every piece: its corners, its faces, what it is made of and which bone it goes with, if
    it is hard; what is soft goes as the body under it does."""

    def __init__(self, coat):
        self.coat, self.stance, self.pieces = coat, coat.stance, []
        self.body = self.girded(*coat.body.fine(1))
        self.front = Seen(*self.body)
        self.even = self.front.smooth(3)
        self.behind = Seen(*self.body, sign=-1.0)
        self.top = Seen(*self.body, across=0, up=1)
        self.wool()
        self.neck()
        self.shut()
        self.welts()
        self.shoulder_seams()
        self.belt()
        self.pockets()
        self.straps()
        self.cuffs()
        self.cap()
        self.trousers()
        self.shoes()
        self.torch()

    def girded(self, points, faces):
        """His coat with the belt on: it goes in to it all round, with a fold wherever there is
        cloth to spare, over it and under it."""
        c = np.array([0.0, 0.045])
        turn = np.arctan2(points[:, 0], points[:, 1] - c[1])
        far = np.hypot(points[:, 0], points[:, 1] - c[1])
        near = np.abs(points[:, 2] - BELT) < 0.012
        # An oval, as a belt is: a few waves round and no more, and a hole tighter than the coat.
        waves = lambda t: np.stack(
            [
                t * 0 + 1,
                np.cos(t),
                np.sin(t),
                np.cos(2 * t),
                np.sin(2 * t),
                np.cos(3 * t),
                np.cos(4 * t),
            ],
            1,
        )  # noqa: E731
        self.waist = np.linalg.lstsq(waves(turn[near]), far[near], rcond=None)[0]
        belt = waves(turn) @ self.waist - 0.0045
        off = points[:, 2] - BELT
        inside = ramp(0.044, 0.020, np.abs(off))
        beyond = lambda at, wide: np.exp(-(((np.abs(off) - at) / wide) ** 2))  # noqa: E731
        folds = np.sin(turn * 15 + 1.6 * np.sin(turn * 3 + 0.4) + np.where(off > 0, 1.1, 0.0)) * (0.65 + 0.35 * np.sin(turn * 2 + 2.0))  # fmt: skip
        spare = np.where(off > 0, 0.0085 * beyond(0.066, 0.034), 0.0030 * beyond(0.060, 0.030))
        spare = spare + folds * (0.0042 * beyond(0.046, 0.020) + 0.0022 * beyond(0.080, 0.026))
        # Before him two cloths lie one over the other, and they hardly fold.
        spare = spare * (1 - 0.6 * ramp(0.75, 0.35, np.abs(turn)))
        new = far * (1 - inside) + belt * inside + spare
        body = np.hypot(points[:, 0], points[:, 1] - c[1]) > 0.05
        share = np.where(body, new / np.maximum(far, 1e-6), 1.0)[:, None]
        points = points.copy()
        points[:, :2] = c + (points[:, :2] - c) * share
        return points, faces

    def add(self, points, faces, made, bone=None):
        points, faces = np.asarray(points, float).reshape(-1, 3), np.asarray(faces)
        self.pieces.append((points, faces, MADE.index(made), bone))

    def slab(self, net, way, thick, made, bone=None, round_=0.35):
        """Something flat with its edge: a net of places, which way each looks and how thick
        it is; its border goes round and down to what is under it."""
        net, way = np.asarray(net, float), np.asarray(way, float)
        rows, columns = net.shape[:2]
        ring = [(0, j) for j in range(columns)] + [(i, columns - 1) for i in range(1, rows)]
        ring += [(rows - 1, j) for j in range(columns - 2, -1, -1)]
        ring += [(i, 0) for i in range(rows - 2, 0, -1)]
        i, j = np.array(ring).T
        edge, up = net[i, j], way[i, j]
        along = np.roll(edge, -1, 0) - np.roll(edge, 1, 0)
        out = np.cross(along, up)
        out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
        if ((edge - net.reshape(-1, 3).mean(0)) * out).sum() < 0:
            out = -out
        r = thick * round_
        skirts = [
            edge + out * r * np.sin(a) - up * r * (1 - np.cos(a)) for a in np.radians((30, 60, 90))
        ]
        skirts.append(edge + out * r - up * (thick + 0.0015))
        many = len(ring)
        first = rows * columns
        points = np.concatenate([net.reshape(-1, 3), *skirts])
        faces = [quads(rows, columns)]
        number = i * columns + j
        layers = [number] + [first + k * many + np.arange(many) for k in range(len(skirts))]
        for a, b in zip(layers, layers[1:]):
            faces.append(np.stack([a, np.roll(a, -1), np.roll(b, -1), b], 1))
        faces = np.concatenate(faces)
        # All of it looking out.
        tris = np.concatenate([faces[: len(faces[0:]), :][:, [0, 1, 2]], faces[:, [0, 2, 3]]])
        flat = quads(rows, columns)
        look = np.cross(
            points[flat[:, 1]] - points[flat[:, 0]], points[flat[:, 3]] - points[flat[:, 0]]
        )
        if (look * way.reshape(-1, 3)[flat[:, 0]]).sum() < 0:
            faces[: len(flat)] = faces[: len(flat), ::-1]
        side = faces[len(flat) :]
        look = np.cross(
            points[side[:, 1]] - points[side[:, 0]], points[side[:, 3]] - points[side[:, 0]]
        )
        middle = np.tile(out, (len(skirts), 1))
        if (look * middle).sum() < 0:
            faces[len(flat) :] = side[:, ::-1]
        del tris
        self.add(points, faces, made, bone)

    def lathe(self, at, way, profile, made, bone=None, steps=24, squash=(1.0, 1.0), up=None):
        """Something turned: how far from its axis and how far along it, from its end to its
        root."""
        way = unit(way)
        u = unit(np.cross(way, (0.0, 0.0, 1.0) if up is None else up) + 1e-9)
        v = np.cross(way, u)
        a = np.arange(steps) / steps * TURN
        ring = np.cos(a)[:, None] * u * squash[0] + np.sin(a)[:, None] * v * squash[1]
        points = np.concatenate([np.asarray(at) + way * z + ring * r for r, z in profile])
        faces = quads(len(profile), steps, True)
        look = np.cross(
            points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 3]] - points[faces[:, 0]]
        )
        middle = points[faces].mean(1)
        out = middle - np.asarray(at) - np.outer((middle - at) @ way, way)
        # By its outside: of a ring with an inside too, the wider half.
        far = np.linalg.norm(out, axis=1)
        wide = far > np.median(far)
        if (look * out)[wide].sum() < 0:
            faces = faces[:, ::-1]
        self.add(points, faces, made, bone)

    # -- the coat ----------------------------------------------------------------------------

    @staticmethod
    def rolls(z):
        """How far from the middle the lapels turn over, by height: where one sees his shirt."""
        crosses = BREAK + (COLLAR[1] - BREAK) * EDGE / (EDGE + COLLAR[0])
        return np.interp(z, (crosses, COLLAR[1], COLLAR[1] + 0.04), (0.0, COLLAR[0], COLLAR[0] + 0.012))  # fmt: skip

    @classmethod
    def shows(cls, z):
        """How far from the middle his shirt is seen, by height: as far as the lapels turn, but by
        the notch, where the coat's own cloth goes on under its collar. Up to the line itself, the
        shirt came out there in two white points."""
        return cls.rolls(z) - 0.0150 * ramp(1.400, 1.430, z)

    def wool(self):
        """The body of it without what the lapels leave open, and its sleeves."""
        points, faces = self.body[0].copy(), self.body[1]
        x, y, z = points.T
        # A finger under each lapel, for the edge of what is cut not to be seen; and along its line
        # and not from face to face, that would leave it in teeth by the collar.
        edge = self.rolls(z) + 0.011
        open_ = (np.abs(x) < edge) & (z > 1.295) & (y > 0.08)
        faces = faces[~open_[faces].all(1)]
        near = open_ & (edge - np.abs(x) < 0.014)
        points[near, 0] = np.where(x < 0, -edge, edge)[near]
        self.add(points, faces, "wool")
        for sleeve in self.coat.sleeves.values():
            # Down to its cuff.
            here = sleeve.share[sleeve.faces].max(1) < 0.90
            # Once finer, and not before: with fewer faces its corners would be others, and how it
            # fell is told by which of them each is. Each face is made four, and all of the first
            # come before all of the second.
            points, faces = sleeve.fine(1)
            self.add(points, faces[np.tile(here, 4)], "wool")
            # The cord the seam of his shoulder is made round: it goes all round the hole, and
            # what there is between both cloths is under it.
            many = int((sleeve.rows == 0).sum())
            ring = sleeve.points.reshape(-1, many, 3)[1:4].mean(0)
            for _ in range(6):
                ring = (np.roll(ring, 1, 0) + 2 * ring + np.roll(ring, -1, 0)) / 4
            goes = np.roll(ring, -1, 0) - np.roll(ring, 1, 0)
            goes /= np.linalg.norm(goes, axis=1, keepdims=True)
            out = ring - ring.mean(0)
            out -= goes * (out * goes).sum(1, keepdims=True)
            out /= np.linalg.norm(out, axis=1, keepdims=True)
            aside, turn = np.cross(goes, out), np.arange(10) / 10 * TURN
            tube = ring[None] + 0.0062 * (np.cos(turn)[:, None, None] * out + np.sin(turn)[:, None, None] * aside)  # fmt: skip
            tube = np.concatenate([tube, tube[:1]])
            faces, flat = quads(len(tube), many, True), tube.reshape(-1, 3)
            look = np.cross(flat[faces[:, 1]] - flat[faces[:, 0]], flat[faces[:, 3]] - flat[faces[:, 0]])  # fmt: skip
            if (look * (flat - np.tile(ring, (len(tube), 1)))[faces[:, 0]]).sum() < 0:
                faces = faces[:, ::-1]
            self.add(flat, faces, "wool")

    def shut(self):
        """His left side goes over his right, down to the hem: its edge is a hand past the
        middle, thick, and it throws its shade on what is under it. Where it starts to turn,
        that same edge is the lapel's. Two rows of buttons, and only one of them shuts it."""
        z = np.concatenate([np.linspace(HEM + 0.012, BELT - 0.03, 60), np.linspace(BELT - 0.028, BREAK, 26)])  # fmt: skip
        x = np.linspace(-0.045, EDGE, 26)
        net_x, net_z = np.meshgrid(x, z)
        under_belt = 1 - 0.72 * np.exp(-(((net_z - BELT) / 0.022) ** 2))
        waves = 0.0016 * np.sin(net_z * 31 + 1.2) * ramp(0.03, EDGE, net_x) * ramp(BELT, BELT - 0.10, net_z)  # fmt: skip
        out = (0.0112 * ramp(-0.040, 0.050, net_x) + waves) * under_belt
        self.slab(*self.front.on(net_x, net_z, out), 0.0060, "wool", round_=0.5)
        line = np.stack([np.full(len(z), EDGE - 0.0075), z], 1)
        for part in (z > BELT + 0.026, z < BELT - 0.026):
            self.seam(line[part], 0.0116)
        for side in (1, -1):
            self.gorge(side)
            self.lapel(side)
        for z in (1.106, 0.966, 0.888, 0.810):
            for x in (0.052, -0.060):
                at, way = self.front.on(np.array(x), np.array(z), 0.0114 if x > 0 else 0.0012)
                self.button(at, way)
            # Its hole, that goes on a little past it, with its edges sewn over.
            at, way = self.front.on(np.array(0.0605), np.array(z), 0.0116)
            self.slot(at, way, 1, 0.0)

    def gorge(self, side):
        """What there is under the notch, where the lapel ends and the collar begins: the coat goes
        on to the line it turns by. The hole for his neck is round, and gets past it there: his
        shirt came out by the notch in two white points."""
        z = np.linspace(1.360, 1.462, 26)[:, None]
        t = np.linspace(0, 1, 15)[None]
        net_x = side * (self.shows(z) + 0.0015 + t * (0.142 - self.shows(z)))
        net_z = np.broadcast_to(z, net_x.shape)
        # Under both of them, and over his shirt.
        rise = 0.0082 + 0.0022 * ramp(1.395, 1.420, z) - 0.0052 * np.minimum(t * 3, 1)
        self.slab(*self.even.on(net_x, net_z, rise), 0.0040, "wool", round_=0.5)

    def lapel(self, side):
        """One of them: from where the coat shuts to the collar, turned over a line that goes
        across his chest. `side`, on which one it lies: his left one is over the other."""
        over = side < 0
        low, high = np.array([-EDGE * side, BREAK]), np.array([COLLAR[0] * side, COLLAR[1]])
        way = (high - low) / np.linalg.norm(high - low)
        away = np.array([way[1] * side, -way[0] * side])
        v = np.concatenate([np.linspace(0.0 if over else 0.16, 0.80, 48), np.linspace(0.815, 0.965, 26)])  # fmt: skip
        # How far out it gets: to its point, in along its upper edge to the notch, and from there
        # on, sewn to the collar.
        wide = np.interp(v, (0, 0.05, 0.16, 0.50, 0.795, 0.835, 0.862, 0.965), (0.002, 0.016, 0.036, 0.081, 0.114, 0.119, 0.066, 0.060))  # fmt: skip
        up = np.interp(v, (0, 0.55, 0.82, 0.862, 0.965), (0.0, 0.004, 0.024, 0.010, 0.004))
        # Its first columns are the turn itself, that goes on inside, down to his shirt.
        u = np.concatenate([[-0.200, -0.165, -0.115, -0.055], np.linspace(0, 1, 19)])[None]
        line = low + (high - low) * v[:, None]
        inwards = np.where(u < 0, u * 0.055, u * wide[:, None])
        net_x = line[:, :1] + away[0] * inwards
        net_z = line[:, 1:] + away[1] * inwards + up[:, None] * np.maximum(u, 0) ** 2
        # Round where it turns, as thick as a finger; then it comes down, and its edge stays off
        # his chest.
        rise = (
            0.0105
            + 0.0140
            * np.sin(np.pi * np.clip(u * 0.78 + 0.22, 0, 1))
            * (1 - np.maximum(u, 0)) ** 1.2
        )
        rise = rise + 0.0014 * np.sin(v[:, None] * 9 + side + u * 2.2) * u
        rise = rise * (1 - 0.45 * ramp(0.855, 0.90, v))[:, None]
        rise = np.where(u < 0, rise * np.sqrt(np.clip(1 - (u / 0.205) ** 2, 0, 1)) - 0.012 * (u / 0.2) ** 2, rise)  # fmt: skip
        # The one over the other goes over it, and at its foot it is the coat's own edge.
        rise = rise + (0.0062 if over else -0.0012) * ramp(0.72, 0.46, v)[:, None]
        rise = np.maximum(np.where(v[:, None] < 0.05, np.minimum(rise, 0.0125), rise), 0.0030)
        if not over:
            # Past where the other one turns, it is under it.
            turns = EDGE - (EDGE + COLLAR[0]) * (net_z - BREAK) / (COLLAR[1] - BREAK)
            hidden = ramp(0.010, -0.004, net_x - turns)
            rise = rise * (1 - hidden) - 0.0090 * hidden
        net, looks = self.even.on(net_x, net_z, rise)
        self.slab(net, looks, 0.0050, "wool", round_=0.5)
        rows = (v > (0.03 if over else 0.56)) & (v < 0.80)
        inner = 1 - 0.0075 / np.maximum(wide, 0.012)
        x = line[:, 0] + away[0] * wide * inner
        z = line[:, 1] + away[1] * wide * inner + up * inner**2
        flat = np.interp(inner, u[0], np.arange(len(u[0])))
        high_there = np.array([np.interp(f, np.arange(len(u[0])), row) for f, row in zip(flat, rise)])  # fmt: skip
        self.seam(np.stack([x, z], 1)[rows][::2], float(np.median(high_there[rows])) + 0.0014, self.even)  # fmt: skip
        if over:
            at, looks = self.even.on(np.array(-0.112), np.array(1.352), 0.0135)
            self.slot(at, looks, side)

    def welts(self):
        """Where its pieces are sewn to one another: one edge laid over the other, with its row
        of stitches. In front, from under his arms to the hem; behind, down the middle."""
        for side in (-1, 1):
            z = np.concatenate([np.linspace(1.275, BELT + 0.028, 34), np.linspace(BELT - 0.028, HEM + 0.010, 60)])  # fmt: skip
            x = side * np.interp(z, (HEM, BELT, 1.16, 1.275), (0.150, 0.118, 0.124, 0.146))
            for part in (z > BELT, z < BELT):
                self.welt(np.stack([x[part], z[part]], 1), side, self.front)
        z = np.linspace(1.405, BELT + 0.028, 46)
        self.welt(np.stack([z * 0, z], 1), 1, self.behind)
        z = np.linspace(BELT - 0.028, HEM + 0.010, 60)
        self.welt(np.stack([z * 0, z], 1), 1, self.behind)

    def shoulder_seams(self):
        """From his collar to the head of each sleeve."""
        for side in (-1, 1):
            x = np.linspace(0.112, self.coat.wide - 0.010, 22)
            across = np.linspace(-0.0045, 0.0050, 7)
            net_x = np.repeat(x[:, None], 7, 1) * side
            net_y = 0.012 + 0.10 * (x[:, None] - 0.112) + across
            out = np.array([0.0002, 0.0012, 0.0019, 0.0021, 0.0021, 0.0020, 0.0016]) + 0 * net_x
            net, way = self.top.on(net_x, net_y, out)
            self.slab(net, way, 0.0022, "wool")
            self.stitched(net[:, 4], way[:, 4])

    def welt(self, line, side, seen):
        across = np.linspace(-0.0045, 0.0050, 7) * side
        net_x, net_z = line[:, :1] + across, np.repeat(line[:, 1:], 7, 1)
        out = np.array([0.0002, 0.0012, 0.0019, 0.0021, 0.0021, 0.0020, 0.0016]) + 0 * net_x
        self.slab(*seen.on(net_x, net_z, out), 0.0022, "wool")
        self.seam(line + (0.0014 * side, 0.0), 0.0023, seen)

    def seam(self, line, out, seen=None):
        """A row of stitches, a hair higher than the cloth."""
        seen = seen or self.front
        line = np.asarray(line, float)
        gone = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
        starts = np.arange(0.002, gone[-1] - 0.004, 0.0046)
        points, faces = [], []
        for start in starts:
            ends = [np.array([np.interp(start + d, gone, line[:, k]) for k in (0, 1)]) for d in (0, 0.0029)]  # fmt: skip
            (a, up), (b, _) = (seen.on(e[0], e[1], out) for e in ends)
            side = np.cross(up, unit(b - a)) * 0.00042
            first = 6 * len(points) // 6
            points += [a - side, a + side, (a + b) / 2 - side + up * 0.0005, (a + b) / 2 + side + up * 0.0005, b - side, b + side]  # fmt: skip
            faces += [(first, first + 1, first + 3, first + 2), (first + 2, first + 3, first + 5, first + 4)]  # fmt: skip
        points, faces = np.array(points), np.array(faces)
        look = np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 3]] - points[faces[:, 0]])  # fmt: skip
        # Towards whoever sees that side.
        if (look[:, seen.axes[2]] * seen.sign).sum() < 0:
            faces = faces[:, ::-1]
        self.add(points, faces, "lining")

    def stitched(self, places, ways):
        """A row of stitches along those places of something that is no plain cloth."""
        gone = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(places, axis=0), axis=1))])
        at = lambda d, what: np.array([np.interp(d, gone, what[:, k]) for k in range(3)])  # noqa: E731
        points, faces = [], []
        for start in np.arange(0.002, gone[-1] - 0.004, 0.0046):
            up = unit(at(start, ways))
            a, b = at(start, places) + up * 0.0004, at(start + 0.0029, places) + up * 0.0004
            side = np.cross(up, unit(b - a)) * 0.00042
            first = len(points)
            points += [a - side, a + side, (a + b) / 2 - side + up * 0.0005, (a + b) / 2 + side + up * 0.0005, b - side, b + side]  # fmt: skip
            one, other = (first, first + 1, first + 3, first + 2), (first + 2, first + 3, first + 5, first + 4)  # fmt: skip
            look = np.cross(points[first + 1] - points[first], points[first + 2] - points[first])
            faces += [one, other] if look @ up > 0 else [one[::-1], other[::-1]]
        self.add(np.array(points), np.array(faces), "lining")

    def slot(self, at, way, side, aslant=0.35):
        along = unit(np.cross(way, (0, 0, 1.0)) * side + np.array([0, 0, aslant]))
        across = np.cross(way, along)
        u, v = np.meshgrid(np.linspace(-0.011, 0.011, 9), np.linspace(-0.0014, 0.0014, 3))
        net = at + u[..., None] * along + v[..., None] * across
        self.slab(net, np.broadcast_to(way, net.shape), 0.0008, "lining")

    def button(self, at, way, size=0.0108, bone=None):
        """Domed, with a rim, on its shank."""
        profile = [(0.02, 1.0), (0.35, 0.97), (0.62, 0.86), (0.80, 0.68), (0.86, 0.58), (0.90, 0.60), (0.98, 0.60), (1.0, 0.50), (0.98, 0.36), (0.80, 0.26), (0.30, 0.20), (0.28, -0.1)]  # fmt: skip
        self.lathe(at, way, [(r * size, z * size * 0.56) for r, z in profile], "brass", bone, 28)

    def shirt_front(self, under):
        """The front of his shirt, down to where the coat shuts: how far ahead it is, with the
        folds that pull from its collar and the ones it makes over his belly."""
        z, x = np.linspace(1.135, 1.440, 44), np.linspace(-0.082, 0.082, 33)
        net_x, net_z = np.meshgrid(x, z)
        y = np.linspace(0.05, 0.32, 109)
        flat = np.stack(np.broadcast_arrays(net_x[..., None], y, net_z[..., None]), -1)
        far = under.at(flat.reshape(-1, 3)).reshape(flat.shape[:-1])
        found = y[np.argmax(far[..., ::-1] < 0.0045, -1) * -1 + 108]
        for _ in range(3):
            found[1:-1, 1:-1] = np.maximum(found[1:-1, 1:-1], (found[2:, 1:-1] + found[:-2, 1:-1] + found[1:-1, 2:] + found[1:-1, :-2]) / 4)  # fmt: skip
        return Front(z, x, found).finer(4)

    def placket(self, chest):
        """That front, as cloth: where it laps over itself there are three of them, with a row
        of stitches at each side, and its buttons."""
        z, x = chest.z, chest.x
        net_x, net_z = np.meshgrid(x, z)
        beside, down = np.abs(net_x), 1.432 - net_z
        # It pulls from the two sides of the collar's button, out and down.
        turn = np.arctan2(beside + 0.004, down + 0.012)
        pulls = np.sin(turn * 19 + np.sign(net_x) * 0.8 + 9 * down) * np.exp(-np.hypot(beside, down) / 0.060) * ramp(0.004, 0.030, beside)  # fmt: skip
        # Over his belly it has to spare, and breaks across.
        spare = np.sin(net_z * 150 + 26 * beside + 1.5 * np.sin(net_x * 60 + 1)) * ramp(0.07, 0.20, down) * ramp(0.010, 0.030, beside)  # fmt: skip
        long = np.sin(net_x * 95 + 2.0 * np.sin(net_z * 21)) * ramp(0.018, 0.040, beside)
        folds = 0.0016 * pulls + 0.0008 * spare + 0.0007 * long
        lap = 0.0013 * (1 - ramp(0.0158, 0.0170, beside)) - 0.0004 * np.exp(-(((beside - 0.0128) / 0.0007) ** 2))  # fmt: skip
        # Under where the coat shuts it goes in: it doesn't bend as the coat does when he breathes
        # or lifts an arm, and it would come out through it.
        chest.y = chest.y + np.maximum(folds, -0.0012) + lap - 0.016 * ramp(1.196, 1.158, net_z)
        # And past the line the lapels turn by, or it is seen in the notch, in white teeth.
        chest.y = chest.y - 0.016 * ramp(-0.004, 0.003, beside - self.shows(net_z)) * ramp(1.34, 1.38, net_z)  # fmt: skip
        shirt = np.stack([net_x, chest.y, net_z], -1)
        way = -np.cross(np.gradient(shirt, axis=0), np.gradient(shirt, axis=1))
        way /= np.linalg.norm(way, axis=-1, keepdims=True)
        way *= np.sign(way[..., 1:2])
        self.slab(shirt, way, 0.001, "shirt")
        for h in (1.291, 1.206):
            self.shirt_button((0.0, float(chest.at(0.0, h)), h), (0, 1, 0.05))

    def shirt_button(self, at, way, bone=None):
        """With its rim, its dip and the thread that crosses it."""
        size = 0.0055
        profile = [(0.0, 0.16), (0.10, 0.17), (0.58, 0.16), (0.68, 0.30), (0.86, 0.34), (0.97, 0.26), (1.0, 0.12), (0.96, 0.0), (0.90, -0.1)]  # fmt: skip
        self.lathe(at, way, [(r * size, z * size) for r, z in profile], "horn", bone, 24)

    def tie(self, ahead):
        """What he knots every night: `ahead`, how far ahead what is under it is. It gives its
        knot and its blade, for the collar to go over them."""
        u = np.linspace(-1, 1, 41)

        def eased(h, heights, values):
            """From one to the next with no corner at any of them."""
            found = np.interp(h, heights, values)
            for _ in range(14):
                found[1:-1] = (found[:-2] + 2 * found[1:-1] + found[2:]) / 4
            return found

        def looks(net):
            way = np.cross(np.gradient(net, axis=1), np.gradient(net, axis=0))
            way /= np.maximum(np.linalg.norm(way, axis=-1, keepdims=True), 1e-9)
            return way * np.sign(way[..., 1:2] + 1e-9)

        # The blade: gathered where it comes out of the knot, with a dimple that opens as it
        # goes down between its two lips; and it hangs as he left it, never quite straight. It
        # lies on his chest from one edge to the other: stiff enough to go over what is
        # hollow, and it touches wherever that sticks out.
        h = np.linspace(1.424, 1.136, 84)
        gone = (1.424 - h)[:, None]
        heights = (1.136, 1.250, 1.345, 1.386, 1.408, 1.424)
        half = eased(h, heights, (0.0415, 0.0345, 0.0245, 0.0182, 0.0148, 0.0132))
        aside = 0.0016 + 0.0046 * np.sin(gone[:, 0] / 0.294 * 3.6)
        x = aside[:, None] + half[:, None] * u
        lies = ahead(x, np.repeat(h[:, None], len(u), 1))
        for _ in range(24):
            soft = lies.copy()
            soft[:, 1:-1] = (lies[:, :-2] + 2 * lies[:, 1:-1] + lies[:, 2:]) / 4
            soft[1:-1] = (soft[:-2] + 2 * soft[1:-1] + soft[2:]) / 4
            lies = np.maximum(lies, soft)
        dimple = -0.0036 * np.exp(-((u / (0.16 + 2.6 * gone)) ** 2)) * np.exp(-((gone / 0.075) ** 2))  # fmt: skip
        lips = 0.0030 * np.exp(-(((np.abs(u) - 0.42 - 1.2 * gone) / 0.22) ** 2)) * np.exp(-((gone / 0.085) ** 2)) * ramp(0.010, 0.030, gone)  # fmt: skip
        rolls = 0.0007 * np.sin(gone * 52 + u * 1.3) * ramp(0.05, 0.12, gone)
        # As thick as the wool inside it, that ends before its edge does.
        thick = 0.0046 + 0.0010 * (1 - np.abs(u) ** 4) + 0.0042 * np.exp(-((gone / 0.022) ** 2))
        net = np.stack([x, lies + thick + dimple + lips + rolls, np.repeat(h[:, None], len(u), 1)], -1)  # fmt: skip
        self.slab(net, looks(net), 0.0046, "tie", round_=0.5)
        blade = Strip(h, aside, half, net[..., 1])
        # Its knot, wider above and pulled down to one side, with the turn that goes over it.
        h = np.linspace(1.4660, 1.4120, 34)
        t = ((1.4660 - h) / 0.054)[:, None]
        heights = (1.4120, 1.4165, 1.4325, 1.4495, 1.4605, 1.4660)
        half = eased(h, heights, (0.0140, 0.0170, 0.0212, 0.0246, 0.0240, 0.0196))
        out = eased(h, heights, (0.0138, 0.0196, 0.0222, 0.0192, 0.0120, 0.0040))
        turn = -0.0021 * np.exp(-(((u - 0.95 + 1.55 * t) / 0.085) ** 2))
        pleats = -0.0009 * np.exp(-(((u + 0.52 - 0.35 * t) / 0.075) ** 2)) * ramp(0.95, 0.35, t)
        aside = 0.0012 + 0.0022 * t[:, 0]
        x = aside[:, None] + half[:, None] * u
        base = ahead(np.zeros_like(h), h)
        for _ in range(6):
            base[1:-1] = (base[:-2] + 2 * base[1:-1] + base[2:]) / 4
        deep = base[:, None] + out[:, None] * np.sqrt(np.clip(1.04 - np.abs(u) ** 2.6, 0, 1))
        net = np.stack([x, deep + turn + pleats, h[:, None] + 0.0024 * u], -1)
        self.slab(net, looks(net), 0.0036, "tie")
        knot = Strip(h, aside, half, net[..., 1])
        # And the bar that holds it to his shirt: of brass, shorter than the tie is wide, with
        # its edges round and a line along it.
        middle, level = float(np.interp(1.338, blade.h, blade.aside)) + 0.0006, 1.338
        across, down = np.meshgrid(np.linspace(-0.0175, 0.0175, 29), np.linspace(-0.0034, 0.0034, 13))  # fmt: skip
        net_x, net_z = middle + across, level + down + 0.035 * across
        under = blade.front(net_x, net_z)
        under = under.max(0)[None] * 0.5 + under.max() * 0.5
        round_ = np.clip(1 - np.abs(down / 0.0036) ** 3.5, 0, 1) ** 0.5 * np.clip(1 - np.abs(across / 0.0179) ** 16, 0, 1) ** 0.5  # fmt: skip
        groove = 0.0005 * np.exp(-((down / 0.0006) ** 2)) * (np.abs(across) < 0.0155)
        net = np.stack([net_x, under + 0.0004 + 0.0030 * round_ - groove, net_z], -1)
        self.slab(net, looks(net[::-1])[::-1], 0.0030, "brass", round_=0.2)
        return knot, blade

    def neck(self):
        """His shirt, his tie and the two collars, one in the other."""
        under = self.coat.under

        def middle(z):
            return np.array([0.0, 0.074 + 0.50 * (z - 1.45)])

        def skin_at(a, z):
            """How far from the middle of his neck its skin is, that way."""
            r = np.linspace(0.030, 0.16, 131)
            way = np.stack([np.sin(a), np.cos(a)])
            c = middle(z)
            p = np.stack([c[0] + r * way[0], c[1] + r * way[1], np.full(131, z)], 1)
            far = under.at(p)
            out = np.nonzero(far > 0)[0]
            return r[out[0]] if len(out) else 0.09

        chest = self.shirt_front(under)
        self.placket(chest)

        shoulders = self.top.smooth(4)

        # All round his neck, as an angle: nought is behind him.
        around = np.linspace(-np.pi, np.pi, 145)
        behind = (1 + np.cos(around)) / 2
        ways = np.stack([np.sin(around + np.pi), np.cos(around + np.pi)], 1)

        def evened(values, times, up=False):
            """Along the first axis, that is shut; `up`, never under what it was."""
            for _ in range(times):
                soft = (np.roll(values, 1, 0) + 2 * values + np.roll(values, -1, 0)) / 4
                values = np.maximum(values, soft) if up else soft
            return values

        # Its edge is higher behind, and soon: at his sides it is over where his shoulders begin.
        # And as near him as a finger would fit.
        top = 1.4655 + 0.0320 * behind**0.55
        neck = np.array([skin_at(a + np.pi, h) for a, h in zip(around, top)])
        least = neck + 0.0010
        for _ in range(24):
            neck = np.maximum(evened(neck, 2), least)
        neck = evened(neck, 6) + 0.0012
        # And of the coat, where its collar turns: a finger of his shirt is seen over it.
        turns = top - 0.0045 - 0.0050 * (1 - behind)

        def ring(out, high):
            # A little wider the lower it is, as a neck.
            c = np.stack([middle(h) for h in high])
            wide = neck + out + 0.10 * np.maximum(top - high, 0)
            wide = np.maximum(wide, np.array([skin_at(a + np.pi, h) for a, h in zip(around, high)]) + out + 0.0016)  # fmt: skip
            return np.column_stack([c + ways * wide[:, None], high])[:-1]

        # The band of his shirt, that stands and shuts.
        low = 1.432 + 0.012 * behind
        band = [ring(-0.0008, low), ring(0, (low + top) / 2), ring(0.0002, top - 0.0012), ring(0.0009, top), ring(0.0018, top - 0.0010), ring(0.0020, low)]  # fmt: skip
        self.facing(np.array(band), "shirt", (0, 0, 1), 2)
        self.outwards(-1)

        def turned(many, opens, drop, out, lies, times, rows=np.linspace(0, 1, 14), rolls=0.0016):
            """What turns over a band: `opens`, how far from the middle its two ends are in
            front, above and below; `drop`, how far down it goes; `out`, how far out. It lies
            on what is under it, that `lies` says how far out is."""
            s, t = np.meshgrid(np.linspace(-1, 1, many), rows, indexing="ij")
            a = s * (np.pi - (opens[0] + (opens[1] - opens[0]) * t))
            b = a + np.pi
            rear = (1 + np.cos(a)) / 2
            first, high = np.interp(a, around, neck), np.interp(a, around, out[0])
            z = high - drop(np.abs(s), rear) * t + rolls * np.sin(np.pi * np.minimum(t / 0.15, 1))
            r = first + out[1] + out[2] * t + out[3] * np.sin(np.pi * t)
            under = lies(b, z, r, t)
            r = np.maximum(r, under)
            for _ in range(times):
                r[1:-1] = (r[:-2] + 2 * r[1:-1] + r[2:]) / 4
                r[:, 1:-1] = (r[:, :-2] + 2 * r[:, 1:-1] + r[:, 2:]) / 4
                r = np.maximum(r, under - 0.0015)
            c = 0.074 + 0.50 * (z - 1.45)
            net = np.stack([np.sin(b) * r, c + np.cos(b) * r, z], -1)
            way = np.cross(np.gradient(net, axis=0), np.gradient(net, axis=1))
            way /= np.maximum(np.linalg.norm(way, axis=-1, keepdims=True), 1e-9)
            away = np.stack([np.sin(b), np.cos(b), b * 0 + 0.3], -1)
            return net, way * np.sign((way * away).sum(-1, keepdims=True) + 1e-9)

        # Of his neck, and further down of his shirt, how far ahead it is.
        neck_front = middle(1.45)[1] + skin_at(0.0, 1.450) + 0.0045

        def ahead(x, h):
            of_him = neck_front + 0.5 * (h - 1.45) - x**2 / 0.150
            share = ramp(1.412, 1.436, h)
            return chest.at(x, np.minimum(h, 1.434)) * (1 - share) + of_him * share

        knot, blade = self.tie(ahead)

        # Round his neck it goes under the collar, and is lost behind.
        s, t = np.meshgrid(np.linspace(-1.75, 1.75, 90), np.linspace(0, 1, 7), indexing="ij")
        r, high = np.interp(s + np.pi, around + np.pi, np.roll(neck[:-1], 72).tolist() + [neck[72]]), np.interp(s + np.pi, around + np.pi, np.roll(top[:-1], 72).tolist() + [top[72]])  # fmt: skip
        r, h = r + 0.0030 + 0.0008 * np.sin(np.pi * t), high - 0.0045 - 0.030 * t
        c = 0.074 + 0.50 * (h - 1.45)
        loop = np.stack([np.sin(s) * r, c + np.cos(s) * r, h], -1)
        way = np.stack([np.sin(s), np.cos(s), s * 0], -1)
        self.slab(loop, way, 0.0016, "tie")

        def on_him(b, z, _r, t):
            """It is one cloth with its band, that turns at its edge, and goes over it lower;
            and over the tie, that it hides the sides of."""
            flat = zip(b.ravel(), z.ravel())
            skin = np.array([skin_at(one, h) for one, h in flat]).reshape(b.shape)
            r = skin + 0.0044 + 0.0046 * ramp(0.02, 0.45, t)
            c = 0.074 + 0.50 * (z - 1.45)
            front = np.cos(b) > 0.55
            for piece in (knot, blade):
                for _ in range(4):
                    over = piece.front(np.sin(b) * r, z) + 0.0024
                    r = np.where(front, np.maximum(r, (over - c) / np.maximum(np.cos(b), 0.5)), r)
            return r

        def points_(s, rear):
            """As wide all round, and at both ends a little more, that goes down slowly and is
            round: as two long points, they came out over the lapels like the ears of a dog."""
            return 0.041 + 0.006 * (1 - rear) + 0.013 * np.exp(-(((1 - s) / 0.34) ** 2)) - 0.012 * ramp(0.955, 1.0, s) ** 2  # fmt: skip

        # It turns over itself at the top, as thick as three cloths, and not along a line.
        rows = np.array([0, 0.012, 0.028, 0.048, 0.075, 0.11, 0.155, 0.21, 0.28, 0.36, 0.45, 0.55, 0.65, 0.75, 0.84, 0.92, 0.97, 1.0])  # fmt: skip
        leaf, way = turned(181, (0.065, 0.42), points_, (top, 0.0014, 0.0036, 0.0020), on_him, 16, rows, 0.0028)  # fmt: skip
        # Past the line the coat turns by it is under it, and not through it: see `gorge`.
        aside, high = np.abs(leaf[..., 0]), leaf[..., 2]
        turns_by = self.shows(high)
        # Only once it is under it: any sooner, and it went into the front of the shirt in teeth.
        hidden = ramp(-0.0005, 0.0040, aside - turns_by) * ramp(0.0, 0.03, leaf[..., 1] - 0.074) * ramp(1.476, 1.462, high)  # fmt: skip
        cloth = self.even.on(leaf[..., 0], high)[0][..., 1] + 0.0006
        leaf[..., 1] += hidden * np.minimum(cloth - leaf[..., 1], 0.0)
        # And from there on, well under it: two cloths that all but touch cross in teeth.
        leaf[..., 1] -= 0.012 * hidden * ramp(0.0005, 0.0060, aside - turns_by)
        self.slab(leaf, way, 0.0021, "shirt", round_=0.45)

        # The coat's stands up round his nape, over the shirt's, turns over as thick as it is and
        # comes down to lie on his shoulders; and in front it ends over the lapel it is sewn to.
        s, t = np.meshgrid(np.linspace(-1, 1, 161), rows, indexing="ij")
        a = s * (np.pi - (0.64 + 0.26 * t))
        rear = (1 + np.cos(a)) / 2
        way = np.stack([np.sin(a + np.pi), np.cos(a + np.pi)], -1)
        first, fold = np.interp(a, around, neck) + 0.0125, np.interp(a, around, turns)
        c = 0.074 + 0.50 * (fold - 1.45)
        # Along each way out from his neck: what there is under it, and how high it goes.
        r = np.linspace(0, 0.150, 101)
        x, y = way[..., 0, None] * (first[..., None] + r), c[..., None] + way[..., 1, None] * (first[..., None] + r)  # fmt: skip
        ground = shoulders.on(x, y)[0][..., 2] + 0.0075
        lapels = 0.0085 * ramp(0.10, 0.13, y) * ramp(0.140, 0.100, np.abs(x))
        roll = fold[..., None] + 0.0040 * np.sin(np.pi * np.minimum(r / 0.012, 1.0)) - 0.55 * r - 16.0 * np.maximum(r - 0.004, 0) ** 2  # fmt: skip
        k = 0.006
        high = np.maximum(ground + lapels, roll)
        h = np.maximum(k - np.abs(ground + lapels - roll), 0) / k
        high = np.minimum(high + h * h * k * 0.25, fold[..., None] + 0.0045)
        # So far along the cloth, and not across.
        gone = np.concatenate([np.zeros((*high.shape[:2], 1)), np.cumsum(np.hypot(np.diff(r), np.diff(high, axis=-1)), -1)], -1)  # fmt: skip
        long = (0.060 + 0.005 * rear + 0.008 * np.exp(-(((1 - np.abs(s)) / 0.10) ** 2))) * t
        net = np.empty((*s.shape, 3))
        for i in range(s.shape[0]):
            for j in range(s.shape[1]):
                net[i, j] = [np.interp(long[i, j], gone[i, j], one[i, j]) for one in (x, y, high)]
        for _ in range(3):
            net[1:-1] = (net[:-2] + 2 * net[1:-1] + net[2:]) / 4
        way = np.cross(np.gradient(net, axis=0), np.gradient(net, axis=1))
        way /= np.maximum(np.linalg.norm(way, axis=-1, keepdims=True), 1e-9)
        away = np.stack([np.sin(a + np.pi), np.cos(a + np.pi), a * 0 + 0.6], -1)
        way = way * np.sign((way * away).sum(-1, keepdims=True) + 1e-9)
        # Its edge doesn't quite lie on the coat.
        lifts = 0.0030 * ramp(0.60, 1.0, rows)[None, :, None] + 0.0045 * np.exp(-(((1 - np.abs(np.linspace(-1, 1, 161))) / 0.16) ** 2))[:, None, None]  # fmt: skip
        net = net + way * lifts
        self.slab(net, way, 0.0052, "wool", round_=0.5)
        self.stitched(net[4:-4, 14] * 0.35 + net[4:-4, 15] * 0.65, way[4:-4, 15])
        for end in (3, -4):
            self.stitched(net[end, 3:16], way[end, 3:16])

    def belt(self):
        """Of the same leather as his shoes, over all of it, with a buckle of brass."""
        a = np.linspace(-np.pi, np.pi, 181)[:-1]
        waves = np.stack([a * 0 + 1, np.cos(a), np.sin(a), np.cos(2 * a), np.sin(2 * a), np.cos(3 * a), np.cos(4 * a)], 1)  # fmt: skip
        # Before him it goes over two cloths and not one.
        r = waves @ self.waist - 0.0040 + 0.0045 * ramp(0.75, 0.45, np.abs(a))
        out = np.stack([np.sin(a), np.cos(a), a * 0], 1)
        c = np.array([0.0, 0.045, BELT])
        section = [(0.0, -0.0225), (0.0032, -0.0215), (0.0040, -0.0185), (0.0040, -0.006), (0.0043, 0.0), (0.0040, 0.006), (0.0040, 0.0185), (0.0032, 0.0215), (0.0, 0.0225)]  # fmt: skip
        net = np.stack([c + out * (r[:, None] + d) + (0, 0, h) for d, h in section], 0)
        faces = quads(len(section), len(a), True)
        flat = net.reshape(-1, 3)
        look = np.cross(flat[faces[:, 1]] - flat[faces[:, 0]], flat[faces[:, 3]] - flat[faces[:, 0]])  # fmt: skip
        if (look * out[faces[:, 0] % len(a)]).sum() < 0:
            faces = faces[:, ::-1]
        self.add(flat, faces, "leather")

        def on_it(x, h, d):
            t = np.arctan2(x, np.interp(0, a, r))
            return c + np.array([np.sin(t), np.cos(t), 0]) * (np.interp(t, a, r) + d) + (0, 0, h)

        # Its end, that goes on past the buckle and through a loop.
        u, h = np.meshgrid(np.linspace(0.010, 0.135, 26), np.linspace(-0.0195, 0.0195, 9))
        point = np.where(u > 0.118, np.sqrt(np.clip(1 - ((u - 0.118) / 0.0175) ** 2, 0, 1)), 1)
        net = np.array([[on_it(-x, y * s, 0.0082 - 0.002 * (x < 0.02)) for x, y, s in zip(*row)] for row in zip(u, h, point)])  # fmt: skip
        way = np.array([[unit(p - c - (0, 0, p[2] - BELT)) for p in row] for row in net])
        self.slab(net, way, 0.0032, "leather")
        for x, wide in ((-0.072, 0.0065),):
            u, h = np.meshgrid(np.linspace(x - wide, x + wide, 5), np.linspace(-0.0245, 0.0245, 11))
            net = np.array([[on_it(p, q, 0.0118) for p, q in zip(*row)] for row in zip(u, h)])
            way = np.array([[unit(p - c - (0, 0, p[2] - BELT)) for p in row] for row in net])
            self.slab(net, way, 0.0060, "leather")
        # The buckle: a frame, with its corners round, and its tongue.
        t = np.linspace(0, TURN, 65)[:-1]
        wide, tall, soft = 0.0265, 0.0310, 6.0
        shape = (np.abs(np.cos(t)) ** soft + np.abs(np.sin(t)) ** soft) ** (-1 / soft)
        ring = np.stack([np.cos(t) * shape * wide, np.sin(t) * shape * tall], 1)
        rows = []
        for d, inwards in ((0.0045, 0.0), (0.0105, 0.0004), (0.0122, 0.0022), (0.0122, 0.0050), (0.0105, 0.0070), (0.0045, 0.0074)):  # fmt: skip
            rows.append([on_it(x * (1 - inwards / wide), y * (1 - inwards / tall), d) for x, y in ring])  # fmt: skip
        self.facing(np.array(rows), "brass", (0, 1, 0), at_row=2)
        v, w = np.meshgrid(np.linspace(-0.024, 0.021, 10), np.linspace(-0.0021, 0.0021, 4))
        net = np.array([[on_it(-p, q, 0.0135) for p, q in zip(*row)] for row in zip(v, w)])
        self.slab(net, np.broadcast_to((0.0, 1.0, 0.0), net.shape), 0.0026, "brass")

    def facing(self, net, made, way, at_row, bone=None):
        """A net of shut rings, turned for that row to look that way."""
        rows, columns = net.shape[:2]
        faces, flat = quads(rows, columns, True), net.reshape(-1, 3)
        one = faces[at_row * columns : (at_row + 1) * columns]
        look = np.cross(flat[one[:, 1]] - flat[one[:, 0]], flat[one[:, 3]] - flat[one[:, 0]])
        self.add(flat, faces if (look @ np.asarray(way)).sum() > 0 else faces[:, ::-1], made, bone)

    def pockets(self):
        """One at each hip, aslant, under its flap; and one on his chest, with his badge."""
        for side in (-1, 1):
            u, v = np.meshgrid(np.linspace(-0.052, 0.052, 17), np.linspace(-0.030, 0.026, 11))
            lower = 0.0060 * np.cos(u / 0.052 * np.pi / 2) * ramp(0.0, -0.030, v)
            x, z = side * (0.137 + u), 0.905 + v - lower + 0.12 * -u
            self.slab(*self.front.on(x, z, 0.0050), 0.0046, "wool")
            line = np.stack([side * (0.137 + np.linspace(-0.046, 0.046, 9)), 0.8815 - 0.12 * np.linspace(-0.046, 0.046, 9)], 1)  # fmt: skip
            self.seam(line, 0.0056)
        u, v = np.meshgrid(np.linspace(-0.045, 0.045, 13), np.linspace(-0.010, 0.010, 5))
        self.slab(*self.front.on(-0.122 + u * 0.8, 1.214 + v + 0.18 * -u, 0.0040), 0.0036, "wool")
        # The badge: an oval of brass, plain but for its rim.
        at, way = self.even.on(np.array(-0.136), np.array(1.272), 0.0046)
        profile = [(0.01, 0.0030), (0.55, 0.0028), (0.78, 0.0022), (0.82, 0.0032), (0.92, 0.0034), (1.0, 0.0022), (1.0, 0.0)]  # fmt: skip
        self.lathe(at, way, [(r * 0.0165, z) for r, z in profile], "brass", steps=40, squash=(1.0, 1.3))  # fmt: skip

    def straps(self):
        for side in (-1, 1):
            u = np.linspace(0, 1, 25)
            # As far as his shoulder gets: past it, their ends hung down his arm.
            x = 0.098 + (self.coat.wide - 0.098) * u
            half = np.interp(u, (0, 0.05, 0.12, 1), (0.003, 0.0125, 0.0180, 0.0230))
            v = np.linspace(-1, 1, 9)
            net_x = np.broadcast_to(x[:, None], (25, 9)) * side
            net_y = 0.046 + half[:, None] * v
            net, way = self.top.smooth(2).on(net_x, net_y, 0.0052)
            self.slab(net, way, 0.0042, "wool")
            at, way = self.top.smooth(2).on(np.array(0.112 * side), np.array(0.046), 0.0056)
            self.button(at, way, 0.0080)

    def cuffs(self):
        """The end of each sleeve is the sleeve itself, that comes out, turns back over itself
        and is held by two buttons; the long seam behind, from his shoulder to there; and what
        is seen of his shirt, a finger of it, shut round his wrist."""
        for side in "LR":
            sleeve, (_, elbow, wrist) = self.coat.sleeves[side], self.coat.arms[side]
            arm, bone = unit(wrist - elbow), f"lowerarm02.{side}"
            many = int((sleeve.rows == 0).sum())
            rings = sleeve.points.reshape(-1, many, 3)
            shares = sleeve.share.reshape(-1, many)[:, 0]
            spine = rings.mean(1)
            for _ in range(3):
                spine[1:-1] = (spine[:-2] + 2 * spine[1:-1] + spine[2:]) / 4
            along = np.gradient(spine, axis=0)
            along /= np.linalg.norm(along, axis=1, keepdims=True)
            turn = np.arange(2 * many) / 2

            def at(share, out, turn=turn):
                """A place of the sleeve, so far down it and so far out of it, all round."""
                k = np.interp(share, shares, np.arange(len(shares)))
                k0 = min(int(k), len(shares) - 2)
                ring = rings[k0] * (1 - k + k0) + rings[k0 + 1] * (k - k0)
                j = np.floor(turn).astype(int)
                f = (turn - j)[:, None]
                ring = ring[j % many] * (1 - f) + ring[(j + 1) % many] * f
                c = spine[k0] * (1 - k + k0) + spine[k0 + 1] * (k - k0)
                way = ring - c
                way -= np.outer(way @ along[k0], along[k0])
                way /= np.linalg.norm(way, axis=1, keepdims=True)
                return ring + along[k0] * max(share - 1, 0) * 0.55 + way * np.reshape(out, (-1, 1)), way  # fmt: skip

            # From inside it, round its edge, up over itself and in at its own.
            section = [(0.900, -0.0040), (0.965, -0.0036), (0.995, -0.0026), (1.0030, -0.0002), (1.0034, 0.0026), (1.0000, 0.0048), (0.985, 0.0060), (0.950, 0.0067), (0.910, 0.0068), (0.875, 0.0066), (0.848, 0.0066), (0.8405, 0.0060), (0.8370, 0.0042), (0.8375, 0.0004)]  # fmt: skip
            net = []
            for share, out in section:
                gives = 0.0011 * np.sin(turn * TURN / many * 2 + 0.8 + 30 * share) + 0.0007 * np.sin(turn * TURN / many * 5 + 60 * share)  # fmt: skip
                net.append(at(share, out + gives * (out > 0.003))[0])
            net = np.array(net)
            faces, flat = quads(len(net), net.shape[1], True), net.reshape(-1, 3)
            one = faces[8 * net.shape[1] : 9 * net.shape[1]]
            look = np.cross(flat[one[:, 1]] - flat[one[:, 0]], flat[one[:, 3]] - flat[one[:, 0]])
            if (look * (net[8] - net[8].mean(0))).sum() < 0:
                faces = faces[:, ::-1]
            self.add(flat, faces, "wool")
            # Behind, on the side of his little finger.
            behind = unit(np.array([0.55 if side == "R" else -0.55, -0.85, 0.0]))
            back = ((rings[len(shares) // 2] - spine[len(shares) // 2]) @ behind).argmax()
            for upper, lower, out in ((0.055, 0.835, 0.0004), (0.845, 0.996, 0.0070)):
                down = np.linspace(upper, lower, 90 if out < 0.001 else 24)
                net, ways = [], []
                for off, up in ((-0.45, 0.0002), (-0.30, 0.0013), (-0.10, 0.0021), (0.15, 0.0022), (0.45, 0.0020)):  # fmt: skip
                    column = [at(share, out + up, np.array([back + off * 1.4])) for share in down]
                    net.append(np.array([place[0] for place, _ in column]))
                    ways.append(np.array([way[0] for _, way in column]))
                net, ways = np.swapaxes(net, 0, 1), np.swapaxes(ways, 0, 1)
                self.slab(net, ways, 0.0021, "wool")
                self.stitched(net[:, 3], ways[:, 3])
            for share in (0.880, 0.950):
                place, way = at(share, 0.0082, np.array([back + 3.2]))
                self.button(place[0], way[0], 0.0080, bone)
            # Dark inside, for nobody to see up his sleeve.
            end = wrist - arm * 0.036
            self.lathe(end, arm, [(0.0002, 0.0), (0.024, 0.0005), (0.042, -0.002)], "lining", bone, 36)  # fmt: skip
            self.turned_to(-1, arm)
            u = unit(np.cross(arm, (0.0, 0.0, 1.0)))
            v = np.cross(arm, u)
            a = np.arange(72) / 72 * TURN
            out = np.cos(a)[:, None] * u + np.sin(a)[:, None] * v
            reach = np.linspace(0.012, 0.050, 77)
            hem = spine[-1] + arm * (arm @ (wrist - spine[-1])) * 0.0
            middle = wrist + arm * ((hem - wrist) @ arm)
            far = self.coat.under.at((middle + out[:, None] * reach[None, :, None]).reshape(-1, 3)).reshape(72, -1)  # fmt: skip
            skin = np.where((far > 0).any(1), reach[(far > 0).argmax(1)], 0.028)
            for _ in range(12):
                skin = np.maximum((np.roll(skin, 1) + 2 * skin + np.roll(skin, -1)) / 4, skin * 0.985)  # fmt: skip
            rows = [middle + arm * h + out * (skin + d)[:, None] for h, d in ((-0.040, 0.0044), (0.0030, 0.0040), (0.0088, 0.0038), (0.0102, 0.0030), (0.0104, 0.0020), (0.0094, 0.0014), (-0.040, 0.0012))]  # fmt: skip
            net = np.array(rows)
            faces, flat = quads(len(net), 72, True), net.reshape(-1, 3)
            look = np.cross(flat[faces[:72, 1]] - flat[faces[:72, 0]], flat[faces[:72, 3]] - flat[faces[:72, 0]])  # fmt: skip
            if (look * out).sum() < 0:
                faces = faces[:, ::-1]
            self.add(flat, faces, "shirt", bone)

    # -- the rest ----------------------------------------------------------------------------

    def cap(self):
        """Its band, its crown, that is higher before, its peak and its strap."""
        bone, a = "head", np.linspace(-np.pi, np.pi, 145)[:-1]
        # Round his head, that is longer than wide, aslant: low behind and clear of his brows.
        c = np.array([0.0, 0.1060, 1.6690])
        half_x, half_y = 0.0765, 0.1045
        lean = 0.155
        way = np.stack([np.sin(a), np.cos(a), a * 0], 1)

        def ring(grow, up):
            p = c + way * (np.array([half_x, half_y, 0]) + (grow, grow, 0))
            p[:, 2] += up + lean * (p[:, 1] - c[1])
            return p

        band = [ring(-0.004, 0.0), ring(0.0005, -0.0012), ring(0.0018, 0.0010), ring(0.0022, 0.012), ring(0.0024, 0.030), ring(0.0030, 0.0385)]  # fmt: skip
        self.facing(np.array(band), "lining", (0, 0, 1), 3, bone)
        self.outwards(-1)
        before = ramp(-0.4, 1.0, way[:, 1])
        crown = []
        for grow, up, high in ((0.0030, 0.0380, 0.0), (0.0110, 0.0430, 0.002), (0.0230, 0.0530, 0.006), (0.0325, 0.0640, 0.010), (0.0350, 0.0690, 0.013), (0.0340, 0.0725, 0.0145), (0.0290, 0.0745, 0.016)):  # fmt: skip
            p = ring(grow, up)
            p[:, 2] += high * before
            # Cloth that has been taken off by its crown every night: not quite round.
            p[:, 2] += 0.0016 * np.sin(a * 3 + 0.7) * (grow / 0.035)
            crown.append(p)
        rim = crown[-1]
        top = rim.mean(0)
        for share in (0.84, 0.66, 0.48, 0.30, 0.14, 0.02):
            p = top + (rim - top) * share
            p[:, 2] = rim[:, 2] * share + (top[2] + 0.004) * (1 - share)
            p[:, 2] -= 0.0055 * np.sin(np.pi * share) + 0.0012 * np.sin(a * 2 + 5 * share) * share
            crown.append(p)
        self.facing(np.array(crown), "wool", (0, 0, 1), 8, bone)
        # A cord where the crown turns, and another where it leaves the band.
        for path, thick in ((crown[4], 0.0016), (ring(0.0036, 0.0385), 0.0012)):
            self.cord(path, thick, "lining", bone)
        # The peak: it comes out of the band, down over his eyes, and shines.
        t = np.linspace(-1.12, 1.12, 49)
        rows = []
        for k, share in enumerate(np.linspace(0, 1, 11)):
            root = c + np.stack([np.sin(t) * (half_x + 0.0015), np.cos(t) * (half_y + 0.0015), t * 0], 1)  # fmt: skip
            root[:, 2] += 0.0060 + lean * (root[:, 1] - c[1])
            reach = 0.0560 * np.clip(np.cos(t * 1.36), 0, 1) ** 0.72
            out = np.stack([np.sin(t) * 0.55, np.cos(t) * 1.0, t * 0], 1)
            p = root + out * (reach * share)[:, None]
            p[:, 2] -= reach * share * (0.48 + 0.20 * share) + 0.0035 * share * np.abs(t) ** 2
            rows.append(p)
        net = np.array(rows)
        up = np.cross(np.gradient(net, axis=1), np.gradient(net, axis=0))
        up /= np.maximum(np.linalg.norm(up, axis=-1, keepdims=True), 1e-9)
        up *= np.sign(up[..., 2:3] + 1e-9)
        self.slab(net + up * 0.0016, up, 0.0030, "patent", bone)
        # Under it, what one sees from below.
        flat = (net - up * 0.0016).reshape(-1, 3)
        faces = quads(*net.shape[:2])
        look = np.cross(flat[faces[:, 1]] - flat[faces[:, 0]], flat[faces[:, 3]] - flat[faces[:, 0]])  # fmt: skip
        self.add(flat, faces if look[:, 2].sum() < 0 else faces[:, ::-1], "lining", bone)
        # The strap over it, with a button at each end; and the badge.
        u, v = np.meshgrid(np.linspace(-1.02, 1.02, 41), np.linspace(-0.0055, 0.0055, 5))
        net = c + np.stack([np.sin(u) * (half_x + 0.0052), np.cos(u) * (half_y + 0.0052), v + 0.0125], -1)  # fmt: skip
        net[..., 2] += lean * (net[..., 1] - c[1])
        away = np.stack([np.sin(u), np.cos(u), u * 0], -1)
        self.slab(net, away, 0.0022, "patent", bone)
        for side in (-1, 1):
            at = c + np.array([np.sin(1.05 * side) * (half_x + 0.0040), np.cos(1.05) * (half_y + 0.0040), 0.0125])  # fmt: skip
            at[2] += lean * (at[1] - c[1])
            self.button(at, (np.sin(1.05 * side), np.cos(1.05), 0), 0.0062, bone)
        # Between the strap and the crown, that goes out over it: it leans as much, or its top
        # would be in the cloth.
        at = c + np.array([0, half_y + 0.0080, 0.0340 + lean * half_y])
        profile = [(0.01, 0.0042), (0.40, 0.0040), (0.62, 0.0030), (0.66, 0.0040), (0.80, 0.0042), (0.94, 0.0032), (1.0, 0.0018), (1.0, -0.001)]  # fmt: skip
        self.lathe(at, (0, 1, -0.50), [(r * 0.0145, z) for r, z in profile], "brass", bone, 40, (0.86, 1.12))  # fmt: skip

    def cord(self, path, thick, made, bone=None):
        """A round cord along a shut path."""
        along = np.roll(path, -1, 0) - np.roll(path, 1, 0)
        along /= np.linalg.norm(along, axis=1, keepdims=True)
        out = np.cross(along, (0, 0, 1.0))
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        up = np.cross(out, along)
        a = np.arange(8) / 8 * TURN
        net = np.stack([path + (np.cos(b) * out + np.sin(b) * up) * thick for b in a])
        faces = quads(8, len(path), True)
        last = np.stack([np.arange(len(path)) + 7 * len(path), (np.arange(len(path)) + 1) % len(path) + 7 * len(path), (np.arange(len(path)) + 1) % len(path), np.arange(len(path))], 1)  # fmt: skip
        faces = np.concatenate([faces, last])
        flat = net.reshape(-1, 3)
        look = np.cross(flat[faces[:, 1]] - flat[faces[:, 0]], flat[faces[:, 3]] - flat[faces[:, 0]])  # fmt: skip
        if (look * (flat[faces[:, 0]] - path[faces[:, 0] % len(path)])).sum() < 0:
            faces = faces[:, ::-1]
        self.add(flat, faces, made, bone)

    def trousers(self):
        """From under the coat to his shoes, with a crease before and behind, that breaks over
        the shoe."""
        heads, placed = self.stance.body.heads, self.stance.placed
        for side, out in (("L", -1), ("R", 1)):
            joint = {}
            for name in ("upperleg01", "lowerleg01", "foot"):
                at = f"{name}.{side}"
                joint[name] = (placed[at] @ np.append(heads[at], 1))[:3]
            z = np.concatenate([np.linspace(0.70, 0.24, 28), np.linspace(0.23, 0.072, 26)])
            hip, knee, foot = joint["upperleg01"], joint["lowerleg01"], joint["foot"]
            a = np.arange(48) / 48 * TURN
            rows = []
            for h in z:
                if h > knee[2]:
                    c = knee + (hip - knee) * (h - knee[2]) / (hip[2] - knee[2])
                else:
                    c = foot + (knee - foot) * (h - foot[2]) / (knee[2] - foot[2])
                wide = np.interp(h, (0.07, 0.20, 0.45, 0.66), (0.074, 0.070, 0.074, 0.082))
                deep = np.interp(h, (0.07, 0.20, 0.45, 0.66), (0.104, 0.084, 0.082, 0.092))
                crease = 0.011 * np.exp(-((np.abs(np.sin(a / 1.0 + 0)) / 0.22) ** 2))
                r = 1 / np.sqrt((np.sin(a) / wide) ** 2 + (np.cos(a) / deep) ** 2) + crease
                # It is longer than his leg: it piles up over the shoe, in folds that lean.
                low = ramp(0.30, 0.10, np.array(h))
                lean = h + 0.034 * np.sin(a + 0.6 * out) + 0.016 * np.sin(2 * a + 1.1 * out)
                fold = np.sin(lean * 82) * (0.55 + 0.45 * np.sin(lean * 31 + a)) + 0.35 * np.sin(lean * 151 + 2 * a)  # fmt: skip
                r = r + low * 0.0068 * fold + 0.0025 * np.sin(h * 34 + 3 * a) + 0.0020 * np.sin(h * 17 - 2 * a)  # fmt: skip
                centre = c + np.array([0, 0.012 + 0.018 * low, 0])
                rows.append(np.stack([centre[0] + np.sin(a) * r, centre[1] + np.cos(a) * r, np.full(48, h) - 0.012 * low * np.cos(a)], 1))  # fmt: skip
            inside = rows[-1].copy()
            inside[:, :2] = rows[-1][:, :2].mean(0) + (inside[:, :2] - rows[-1][:, :2].mean(0)) * 0.95  # fmt: skip
            inside[:, 2] += 0.010
            self.facing(np.array([*rows, inside]), "wool", (0, 0, 0), 1, None)
            # `facing` can't tell by one way what looks all round: by where its middle is.
            self.outwards(-1)

    def outwards(self, which):
        points, faces, made, bone = self.pieces[which]
        look = np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 3]] - points[faces[:, 0]])  # fmt: skip
        middle = points[faces].mean(1)
        away = middle - points.mean(0)
        away[:, 2] = 0
        if (look * away).sum() < 0:
            self.pieces[which] = (points, faces[:, ::-1], made, bone)

    def shoes(self):
        """Black, laced, resoled more than once."""
        heads, placed = self.stance.body.heads, self.stance.placed
        for side, out in (("L", -1), ("R", 1)):
            foot = (placed[f"foot.{side}"] @ np.append(heads[f"foot.{side}"], 1))[:3]
            toe = (placed[f"toe1-1.{side}"] @ np.append(heads[f"toe1-1.{side}"], 1))[:3]
            way = unit((toe - foot) * (1, 1, 0) + (0.030 * out, 0, 0))
            across = np.array([way[1], -way[0], 0])
            heel = foot * (1, 1, 0) - way * 0.072
            t = np.linspace(0, 1, 29)
            long = 0.292
            half = np.interp(t, (0, 0.03, 0.12, 0.35, 0.62, 0.80, 0.93, 0.985, 1), (0.010, 0.024, 0.034, 0.033, 0.047, 0.045, 0.032, 0.016, 0.006))  # fmt: skip
            tall = np.interp(t, (0, 0.03, 0.10, 0.34, 0.50, 0.66, 0.82, 0.95, 1), (0.062, 0.088, 0.098, 0.100, 0.074, 0.055, 0.047, 0.037, 0.024))  # fmt: skip
            shift = 0.006 * np.interp(t, (0, 0.5, 1), (0, 0.4, -1.0)) * -out
            a = np.linspace(0, np.pi, 21)
            net = []
            for k in range(len(t)):
                c = heel + way * long * t[k] + across * shift[k]
                shape = np.stack([np.cos(a) * half[k] * (1 + 0.10 * np.sin(a) ** 2), np.sin(a) ** 0.72 * (tall[k] - 0.026) + 0.026], 1)  # fmt: skip
                # Where his toes bend it, it has given way.
                shape[:, 1] -= 0.0022 * np.exp(-(((t[k] - 0.66) / 0.018) ** 2)) * np.sin(a) ** 2
                shape[:, 1] -= 0.0016 * np.exp(-(((t[k] - 0.705) / 0.014) ** 2)) * np.sin(a) ** 2
                net.append(c + np.outer(shape[:, 0], across) + np.outer(shape[:, 1], (0, 0, 1)))
            net = np.array(net)
            faces, flat = quads(*net.shape[:2]), net.reshape(-1, 3)
            look = np.cross(flat[faces[:, 1]] - flat[faces[:, 0]], flat[faces[:, 3]] - flat[faces[:, 0]])  # fmt: skip
            self.add(flat, faces if look[:, 2].sum() > 0 else faces[:, ::-1], "patent", f"foot.{side}")  # fmt: skip
            # The sole, with its welt, and a heel.
            rim = np.concatenate([net[:, 0], net[-2:0:-1, -1]])
            centre = rim.mean(0)
            rows = []
            for grow, h in ((0.0, 0.0275), (0.0045, 0.0270), (0.0050, 0.0245), (0.0050, 0.0200), (0.0035, 0.0185), (0.0030, 0.0095)):  # fmt: skip
                p = rim + (rim - centre) / np.linalg.norm((rim - centre) * (1, 1, 0), axis=1, keepdims=True) * grow  # fmt: skip
                along = (p - heel) @ way / long
                # It lifts under the toes, and is as low as the floor under the heel.
                p[:, 2] = h - np.where(along < 0.30, 0.0095 * ramp(0.0245, 0.0095, np.array(h)), 0) + 0.006 * ramp(0.72, 1.0, along)  # fmt: skip
                rows.append(p)
            self.add(np.concatenate(rows), quads(len(rows), len(rim), True), "sole", f"foot.{side}")
            self.outwards(-1)
            # Laces: four, across.
            for k, s in enumerate((0.375, 0.42, 0.465, 0.51)):
                c = heel + way * long * s + across * np.interp(s, t, shift)
                h = np.interp(s, t, tall)
                u = np.linspace(-1, 1, 11)
                line = c + np.outer(u * 0.016, across) + np.outer(h + 0.0012 - 0.010 * u**2, (0, 0, 1)) + np.outer((0.003 * (-1) ** k) * u, way)  # fmt: skip
                ring = np.stack([line + np.array([0, 0, 1]) * 0.0014 * np.cos(b) + way * 0.0014 * np.sin(b) for b in np.arange(6) / 6 * TURN])  # fmt: skip
                faces = quads(6, 11)
                last = np.stack([np.arange(10) + 55, np.arange(10) + 56, np.arange(10) + 1, np.arange(10)], 1)  # fmt: skip
                self.add(ring.reshape(-1, 3), np.concatenate([faces, last]), "lining", f"foot.{side}")  # fmt: skip

    def torch(self):
        """Of the kind that was in every guard's drawer: a tube of steel, ribbed where it is
        held, a head that screws on, a mirror behind the glass and a switch for the thumb."""
        bone = "wrist.L"
        lens = self.stance.lens
        back = np.array([0.0, -1.0, 0.0])
        ribs = [(THICK + (0.0004 if k % 2 else -0.0003), 0.064 + 0.0021 * k) for k in range(50)]
        head = [(0.0212, 0.0030), (0.0218, 0.0), (0.0236, -0.0004), (0.0246, 0.0010), (0.0248, 0.0040), (0.0248, 0.0105), (0.0240, 0.0120), (0.0240, 0.0135), (0.0247, 0.0150), (0.0247, 0.0170), (0.0240, 0.0185), (0.0236, 0.0280), (0.0222, 0.0370), (0.0190, 0.0470), (0.0171, 0.0510), (0.0171, 0.0530), (0.0164, 0.0540), (0.0171, 0.0550), (0.0171, 0.0570), (0.0164, 0.0580), (THICK, 0.0600)]  # fmt: skip
        tail = [(THICK, 0.1700), (0.0163, 0.1712), (0.0168, 0.1730), (0.0168, 0.2010), (0.0163, 0.2050), (0.0145, 0.2085), (0.0110, 0.2105), (0.0040, LONG - 0.004), (0.0002, LONG - 0.004)]  # fmt: skip
        self.lathe(lens, back, head + ribs + tail, "steel", bone, 72)
        # The glass, a little domed; behind it, the mirror and the bulb.
        glass = [(0.0002, 0.0002), (0.0080, 0.0006), (0.0150, 0.0016), (0.0214, 0.0030)]
        self.lathe(lens, back, glass, "glass", bone, 48)
        self.turned_to(-1, (0, 1, 0))
        mirror = [(0.0212, 0.0034), (0.0195, 0.0090), (0.0160, 0.0150), (0.0110, 0.0195), (0.0050, 0.0215)]  # fmt: skip
        self.lathe(lens, back, mirror, "brass", bone, 48)
        self.turned_to(-1, (0, 1, 0))
        bulb = [(0.0002, 0.0100), (0.0022, 0.0108), (0.0036, 0.0130), (0.0036, 0.0165), (0.0024, 0.0215)]  # fmt: skip
        self.lathe(lens, back, bulb, "bulb", bone, 20)
        self.turned_to(-1, (0, 1, 0))
        # The switch, under his thumb: a plate with a slide on it.
        thumb = self.stance.points[self.stance.body.weights["finger1-3.L"][0]].mean(0)
        off = thumb - lens
        off[1] = 0
        up = unit(off)
        side = np.cross(back, up)
        at = lens + back * (HELD - 0.052)
        u, v = np.meshgrid(np.linspace(-0.019, 0.019, 15), np.linspace(-0.0058, 0.0058, 5))
        plate = at + u[..., None] * back + v[..., None] * side + (np.sqrt(0.0172**2 - v**2))[..., None] * up  # fmt: skip
        self.slab(plate, np.broadcast_to(up, plate.shape), 0.0016, "steel", bone)
        u, v = np.meshgrid(np.linspace(-0.0065, 0.0065, 9), np.linspace(-0.0042, 0.0042, 5))
        slide = at + (u + 0.006)[..., None] * -back + v[..., None] * side + (0.0190 + 0.0005 * np.cos(u * 3000))[..., None] * up  # fmt: skip
        self.slab(slide, np.broadcast_to(up, slide.shape), 0.0022, "horn", bone)

    def turned_to(self, which, way):
        points, faces, made, bone = self.pieces[which]
        look = np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 3]] - points[faces[:, 0]])  # fmt: skip
        if (look @ np.asarray(way, float)).sum() < 0:
            self.pieces[which] = (points, faces[:, ::-1], made, bone)


def check():
    dress = Dress(Coat(steps=30))
    many = 0
    for points, faces, made, bone in dress.pieces:
        assert np.isfinite(points).all() and faces.max() < len(points), MADE[made]
        assert bone is None or bone in dress.stance.body.heads, bone
        many += len(faces) * 2
    names = {MADE[piece[2]] for piece in dress.pieces}
    assert names >= {"wool", "shirt", "tie", "leather", "patent", "brass", "steel", "glass", "sole"}
    # The glass of the torch is where the light comes from.
    glass = next(p for p, _f, made, _b in dress.pieces if MADE[made] == "glass")
    assert np.linalg.norm(glass.mean(0) - dress.stance.lens) < 0.004
    print(f"{len(dress.pieces)} pieces, {many} triangles")


if __name__ == "__main__":
    check()
