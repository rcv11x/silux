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


class Dress:
    """Every piece: its corners, its faces, what it is made of and which bone it goes with, if
    it is hard; what is soft goes as the body under it does."""

    def __init__(self, coat):
        self.coat, self.stance, self.pieces = coat, coat.stance, []
        self.body = coat.body.fine(1)
        self.front = Seen(*self.body)
        self.even = self.front.smooth(3)
        self.behind = Seen(*self.body, sign=-1.0)
        self.top = Seen(*self.body, across=0, up=1)
        self.wool()
        self.neck()
        self.shut()
        self.belt()
        self.pockets()
        self.straps()
        self.cuffs()
        self.cap()
        self.trousers()
        self.shoes()
        self.torch()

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
        return np.interp(z, (1.150, 1.166, 1.420, 1.460), (0.0, 0.006, 0.060, 0.068))

    def wool(self):
        """The body of it without what the lapels leave open, and its sleeves."""
        points, faces = self.body
        middle = points[faces].mean(1)
        # A finger under each lapel, for the edge of what is cut not to be seen.
        open_ = (np.abs(middle[:, 0]) < self.rolls(middle[:, 2]) + 0.011) & (middle[:, 2] > 1.172)
        self.add(points, faces[~(open_ & (middle[:, 1] > 0.08))], "wool")
        for sleeve in self.coat.sleeves.values():
            # Down to its cuff.
            here = sleeve.share[sleeve.faces].max(1) < 0.90
            whole, sleeve.faces = sleeve.faces, sleeve.faces[here]
            self.add(*sleeve.fine(1), "wool")
            sleeve.faces = whole

    def shut(self):
        """Its front laps over to his right, with two rows of buttons; and the lapels."""
        z = np.concatenate([np.linspace(HEM + 0.012, BELT - 0.03, 60), np.linspace(BELT - 0.028, 1.165, 24)])  # fmt: skip
        x = np.linspace(0.012, 0.092, 15)
        net_x, net_z = np.meshgrid(x, z)
        out = 0.0050 * ramp(0.012, 0.060, net_x) - 0.0025 * ramp(0.040, 0.012, net_x)
        self.slab(*self.front.on(net_x, net_z, out), 0.0042, "wool")
        # Its stitches: a ridge a finger from the edge.
        line = np.stack([np.full(len(z), 0.0835), z], 1)
        self.seam(line, 0.0056)
        for side in (-1, 1):
            v = np.linspace(0, 1, 46)
            # Up the roll, and how far out it gets: to its point, in at the notch, and the collar.
            up = 1.160 + 0.262 * v + 0.026 * ramp(0.84, 1.0, v)
            inner = self.rolls(up)
            outer = np.interp(v, (0, 0.10, 0.78, 0.815, 0.835, 1.0), (0.012, 0.030, 0.134, 0.136, 0.098, 0.092))  # fmt: skip
            u = np.linspace(0, 1, 13)[None]
            across = inner[:, None] + (outer - inner)[:, None] * u
            # Its point turns up a little more than the rest.
            lift = np.interp(v, (0, 0.78, 0.82, 1), (0.0, 0.010, 0.012, 0.004))[:, None] * u
            # It turns over with some air in it, and lies flatter towards its edge.
            rise = 0.0085 + 0.0095 * np.sin(np.pi * np.clip(u * 0.8 + 0.2, 0, 1)) * (1 - u) ** 1.3
            # Where the collar goes over it, as flat as it can be.
            rise = rise * (1 - 0.25 * ramp(0.80, 0.88, v))[:, None]
            net, way = self.even.on(side * across, up[:, None] + lift, np.broadcast_to(rise, across.shape))  # fmt: skip
            self.slab(net, way, 0.0040, "wool")
            line = np.stack([side * (outer - 0.007), up + lift[:, -1]], 1)[2:34]
            self.seam(line, 0.0086, self.even)
        for z in (1.128, 1.083, 0.968, 0.893):
            for side in (-1, 1):
                at, way = self.front.on(np.array(0.058 * side + 0.004), np.array(z), 0.0052)
                self.button(at, way)
        # One for the lapel, that nobody uses.
        for side in (-1, 1):
            at, way = self.even.on(np.array(0.104 * side), np.array(1.352), 0.0086)
            self.slot(at, way, side)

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

    def slot(self, at, way, side):
        along = unit(np.cross(way, (0, 0, 1.0)) * side + np.array([0, 0, 0.35]))
        across = np.cross(way, along)
        u, v = np.meshgrid(np.linspace(-0.011, 0.011, 9), np.linspace(-0.0014, 0.0014, 3))
        net = at + u[..., None] * along + v[..., None] * across
        self.slab(net, np.broadcast_to(way, net.shape), 0.0008, "lining")

    def button(self, at, way, size=0.0108, bone=None):
        """Domed, with a rim, on its shank."""
        profile = [(0.02, 1.0), (0.35, 0.97), (0.62, 0.86), (0.80, 0.68), (0.86, 0.58), (0.90, 0.60), (0.98, 0.60), (1.0, 0.50), (0.98, 0.36), (0.80, 0.26), (0.30, 0.20), (0.28, -0.1)]  # fmt: skip
        self.lathe(at, way, [(r * size, z * size * 0.56) for r, z in profile], "brass", bone, 28)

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

        # The front of his shirt, down to where the coat shuts.
        z = np.linspace(1.135, 1.440, 44)
        x = np.linspace(-0.082, 0.082, 33)
        net_x, net_z = np.meshgrid(x, z)
        y = np.linspace(0.05, 0.32, 109)
        flat = np.stack(np.broadcast_arrays(net_x[..., None], y, net_z[..., None]), -1)
        far = under.at(flat.reshape(-1, 3)).reshape(flat.shape[:-1])
        found = y[np.argmax(far[..., ::-1] < 0.0045, -1) * -1 + 108]
        for _ in range(3):
            found[1:-1, 1:-1] = np.maximum(found[1:-1, 1:-1], (found[2:, 1:-1] + found[:-2, 1:-1] + found[1:-1, 2:] + found[1:-1, :-2]) / 4)  # fmt: skip
        shirt = np.stack([net_x, found, net_z], -1)
        way = -np.cross(np.gradient(shirt, axis=0), np.gradient(shirt, axis=1))
        way /= np.linalg.norm(way, axis=-1, keepdims=True)
        way *= np.sign(way[..., 1:2])
        self.slab(shirt, way, 0.001, "shirt")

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

        # As round as a neck, and not as each of its sinews nor as his shoulders: as it is
        # where it is the thinnest, that way.
        up = np.linspace(1.445, 1.525, 9)
        neck = np.array([[skin_at(a + np.pi, h) for h in up] for a in around])
        neck = np.where(neck > 0.04, neck, 1.0).min(axis=1)
        neck = evened(evened(neck, 10, True), 10) + 0.0030
        # How high the coat is by it, but in front, where it is open.
        beside = middle(1.45) + ways * (neck + 0.035)[:, None]
        coat = shoulders.on(beside[:, 0], beside[:, 1])[0][:, 2]
        coat = np.where(behind > 0.22, coat, coat[behind > 0.22].min())
        turns = evened(np.maximum(1.446 + 0.044 * behind, coat + 0.013), 70)
        top = evened(np.maximum(1.467 + 0.032 * behind, turns + 0.010 * ramp(0.05, 0.40, behind)), 30)  # fmt: skip

        def ring(out, high):
            # A little wider the lower it is, as a neck.
            c = np.stack([middle(h) for h in high])
            wide = neck + out + 0.16 * np.maximum(top - high, 0)
            return np.column_stack([c + ways * wide[:, None], high])[:-1]

        # The band of his shirt, that stands and shuts.
        low = 1.432 + 0.012 * behind
        band = [ring(-0.0008, low), ring(0, (low + top) / 2), ring(0.0002, top - 0.0012), ring(0.0009, top), ring(0.0018, top - 0.0010), ring(0.0020, low)]  # fmt: skip
        self.facing(np.array(band), "shirt", (0, 0, 1), 2)
        self.outwards(-1)

        def turned(many, opens, drop, out, lies, times):
            """What turns over a band: `opens`, how far from the middle its two ends are in
            front, above and below; `drop`, how far down it goes; `out`, how far out. It lies
            on what is under it, that `lies` says how far out is."""
            s, t = np.meshgrid(np.linspace(-1, 1, many), np.linspace(0, 1, 14), indexing="ij")
            a = s * (np.pi - (opens[0] + (opens[1] - opens[0]) * t))
            b = a + np.pi
            rear = (1 + np.cos(a)) / 2
            first, high = np.interp(a, around, neck), np.interp(a, around, out[0])
            z = high - drop(np.abs(s), rear) * t + 0.0016 * np.sin(np.pi * np.minimum(t / 0.15, 1))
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

        def on_him(b, z, _r, t):
            """It is one cloth with its band, that turns at its edge, and goes over it lower."""
            flat = zip(b.ravel(), z.ravel())
            skin = np.array([skin_at(one, h) for one, h in flat]).reshape(b.shape)
            return skin + 0.0030 + 0.0075 * ramp(0.0, 0.45, t)

        def points_(s, rear):
            """Two points in front, and hardly more than the band behind."""
            return 0.036 + 0.008 * (1 - rear) + 0.026 * np.exp(-(((1 - s) / 0.20) ** 2))

        self.slab(*turned(121, (0.10, 0.44), points_, (top, 0.0030, 0.0030, 0.0030), on_him, 6), 0.0014, "shirt")  # fmt: skip

        def on_the_coat(b, z, r, _t):
            """From its shoulders up, and out of its front."""
            for _ in range(5):
                c = 0.074 + 0.50 * (z - 1.45)
                x, y = np.sin(b) * r, c + np.cos(b) * r
                over = shoulders.on(x, y)[0][..., 2] + 0.0055
                front = self.even.on(x, z)[0][..., 1] + 0.0135
                # Under it, further out is where it is lower; before it, further ahead.
                r = np.where(y > 0.115, np.maximum(r, r + (front - y) * np.maximum(np.cos(b), 0)), r)  # fmt: skip
                low = (y <= 0.115) & (z < over)
                r = np.where(low, r + 0.35 * (over - z), r)
            return r

        def rests(_s, rear):
            return 0.050 + 0.004 * rear

        self.slab(*turned(121, (0.55, 0.70), rests, (turns, 0.0135, 0.0260, 0.0050), on_the_coat, 8), 0.0036, "wool")  # fmt: skip

        # The tie: its knot, that shuts the collar, and the blade over the shirt.
        def before(h):
            """How far ahead the front of his shirt is, at that height."""
            of_him = middle(1.45)[1] + 0.5 * (h - 1.45) + skin_at(0.0, h) + 0.0045
            return np.where(h < 1.425, np.interp(h, z, found[:, 16]), of_him)

        def hung(h, half, out, flat):
            """A strip down his front, as wide and as far out as that at each height."""
            u = np.linspace(-1, 1, 17)
            base = np.array([float(before(one)) for one in h])
            for _ in range(6):
                base[1:-1] = (base[:-2] + 2 * base[1:-1] + base[2:]) / 4
            round_ = np.sqrt(np.clip(1.04 - np.abs(u) ** flat, 0, 1))
            # A dimple, where the knot gathers it.
            dent = 0.0022 * np.exp(-((u / 0.35) ** 2)) * np.exp(-(((h - 1.392) / 0.022) ** 2))[:, None]  # fmt: skip
            net = np.stack(np.broadcast_arrays(half[:, None] * u, base[:, None] + out[:, None] * round_ - dent, h[:, None]), -1)  # fmt: skip
            way = np.cross(np.gradient(net, axis=1), np.gradient(net, axis=0))
            way /= np.maximum(np.linalg.norm(way, axis=-1, keepdims=True), 1e-9)
            return net, way * np.sign(way[..., 1:2] + 1e-9)

        h = np.linspace(1.418, 1.136, 40)
        half = np.interp(h, (1.136, 1.36, 1.400, 1.418), (0.0350, 0.0200, 0.0130, 0.0110))
        out = np.interp(h, (1.136, 1.36, 1.400, 1.418), (0.0050, 0.0070, 0.0090, 0.0080))
        self.slab(*hung(h, half, out, 2.4), 0.0020, "tie")
        h = np.linspace(1.462, 1.408, 16)
        half = np.interp(h, (1.408, 1.416, 1.440, 1.455, 1.462), (0.0125, 0.0142, 0.0198, 0.0210, 0.0180))  # fmt: skip
        out = np.interp(h, (1.408, 1.414, 1.435, 1.455, 1.462), (0.0085, 0.0135, 0.0165, 0.0120, 0.0060))  # fmt: skip
        self.slab(*hung(h, half, out, 2.0), 0.0030, "tie")

    def belt(self):
        """Of the same leather as his shoes, over all of it, with a buckle of brass."""
        a = np.linspace(-np.pi, np.pi, 181)[:-1]
        points, faces = self.body
        near = np.abs(points[:, 2] - BELT) < 0.030
        ring = points[near]
        turn = np.arctan2(ring[:, 0], ring[:, 1] - 0.045)
        far = np.hypot(ring[:, 0], ring[:, 1] - 0.045)
        r = np.array([far[np.abs((turn - t + np.pi) % TURN - np.pi) < 0.07].max() for t in a])
        for _ in range(10):
            r = np.maximum(r, (np.roll(r, 1) + np.roll(r, -1)) / 2)
            r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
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
            u, v = np.meshgrid(np.linspace(-0.062, 0.062, 17), np.linspace(-0.030, 0.026, 11))
            lower = 0.0060 * np.cos(u / 0.062 * np.pi / 2) * ramp(0.0, -0.030, v)
            x, z = side * (0.118 + u), 0.905 + v - lower + 0.12 * -u
            self.slab(*self.front.on(x, z, 0.0050), 0.0046, "wool")
            line = np.stack([side * (0.118 + np.linspace(-0.056, 0.056, 9)), 0.8815 - 0.12 * np.linspace(-0.056, 0.056, 9)], 1)  # fmt: skip
            self.seam(line, 0.0056)
        u, v = np.meshgrid(np.linspace(-0.045, 0.045, 13), np.linspace(-0.010, 0.010, 5))
        self.slab(*self.front.on(-0.128 + u * 0.8, 1.262 + v + 0.18 * -u, 0.0040), 0.0036, "wool")
        # The badge: an oval of brass, plain but for its rim.
        at, way = self.even.on(np.array(-0.128), np.array(1.312), 0.0046)
        profile = [(0.01, 0.0030), (0.55, 0.0028), (0.78, 0.0022), (0.82, 0.0032), (0.92, 0.0034), (1.0, 0.0022), (1.0, 0.0)]  # fmt: skip
        self.lathe(at, way, [(r * 0.0165, z) for r, z in profile], "brass", steps=40, squash=(1.0, 1.3))  # fmt: skip

    def straps(self):
        for side in (-1, 1):
            u = np.linspace(0, 1, 25)
            x = 0.098 + 0.098 * u
            half = np.interp(u, (0, 0.05, 0.12, 1), (0.003, 0.0125, 0.0180, 0.0230))
            v = np.linspace(-1, 1, 9)
            net_x = np.broadcast_to(x[:, None], (25, 9)) * side
            net_y = 0.046 + half[:, None] * v
            net, way = self.top.smooth(2).on(net_x, net_y, 0.0052)
            self.slab(net, way, 0.0042, "wool")
            at, way = self.top.smooth(2).on(np.array(0.112 * side), np.array(0.046), 0.0056)
            self.button(at, way, 0.0080)

    def cuffs(self):
        """A band at the end of each sleeve, with two buttons."""
        for side in "LR":
            _, elbow, wrist = self.coat.arms[side]
            arm, bone = unit(wrist - elbow), f"lowerarm02.{side}"
            # Turned back, of four layers of cloth: it hardly gives, but nobody ironed it.
            u = unit(np.cross(arm, (0.0, 0.0, 1.0)))
            v = np.cross(arm, u)
            a = np.arange(64) / 64 * TURN
            section = [(0.0440, -0.0800), (0.0482, -0.0806), (0.0506, -0.0792), (0.0514, -0.0740), (0.0512, -0.0560), (0.0508, -0.0380), (0.0504, -0.0200), (0.0500, -0.0070), (0.0488, -0.0040), (0.0464, -0.0036), (0.0446, -0.0052), (0.0440, -0.0160)]  # fmt: skip
            rows = []
            for r, z in section:
                gives = 0.0014 * np.sin(2 * a + 0.8 + 14 * z) + 0.0009 * np.sin(3 * a + 40 * z)
                ring = np.cos(a)[:, None] * u + 0.94 * np.sin(a)[:, None] * v
                rows.append(wrist + arm * (z + 0.0012 * np.sin(2 * a))[:, None] + ring * (r + gives)[:, None])  # fmt: skip
            net = np.array(rows)
            faces, flat = quads(len(net), 64, True), net.reshape(-1, 3)
            one = faces[4 * 64 : 5 * 64]
            look = np.cross(flat[one[:, 1]] - flat[one[:, 0]], flat[one[:, 3]] - flat[one[:, 0]])
            away = net[4] - net[4].mean(0)
            self.add(flat, faces if (look * away).sum() > 0 else faces[:, ::-1], "wool", bone)
            # Its buttons are on the side of the little finger, behind.
            aim = unit((0.6 if side == "R" else -0.6, -0.8, 0.0))
            j = ((net[5] - net[5].mean(0)) @ aim).argmax()
            for k in (4, 5):
                way = unit(net[k, j] - net[k].mean(0))
                self.button(net[k, j] + way * 0.0004, way, 0.0076, bone)
            # What there is in it: the lining, and the cuff of his shirt, that shows a finger.
            self.lathe(wrist - arm * 0.034, arm, [(0.0002, 0.0), (0.024, 0.0005), (0.050, -0.002)], "lining", bone, 36)  # fmt: skip
            self.turned_to(-1, arm)
            shirt = [(0.0362, -0.034), (0.0364, 0.0010), (0.0358, 0.0040), (0.0344, 0.0046), (0.0334, 0.0036), (0.0330, -0.034)]  # fmt: skip
            self.lathe(wrist + arm * 0.004, arm, shirt, "shirt", bone, 48)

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
