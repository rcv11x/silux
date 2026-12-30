"""The guard's coat: of thick wool, to his knees, with a belt. It is cut as a tailor would, the
body of it round his and each sleeve on its own, set into the shoulder; with some more cloth
than there is room for over the belt, round its skirt and where an arm bends, and then all of it
settles by itself: see `guard_cloth.py`. No Blender.

    python3 tools/museum/guard_coat.py      checks it
"""

import numpy as np
from guard_cloth import Field, distance, finer, normals, settle, skin, triangles
from guard_stance import Stance, unit

# How high its belt and its hem are, and how wide the hole for the neck is.
BELT, HEM, NECK = 1.030, 0.565, 0.102
CELL = 0.0110
# How thick what is under it is: a shirt and a jacket.
UNDER = 0.015
ARM = ("upperarm", "lowerarm", "wrist", "finger", "metacarpal")
# Faces round a sleeve and along it.
ROUND, ALONG = 56, 78


def joined(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def bar(p, a, b, thick, other):
    along = b - a
    share = np.clip((p - a) @ along / (along @ along), 0, 1)
    return (
        np.linalg.norm(p - a - share[..., None] * along, axis=-1) - thick - (other - thick) * share
    )


def oval(p, middle, wide):
    q = (p - middle) / wide
    k = np.linalg.norm(q, axis=-1)
    return k * (k - 1) / np.maximum(np.linalg.norm(q / wide, axis=-1), 1e-6)


def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Cloth:
    """One piece of it: its corners and its faces, before and after it settles. `fallen`, where
    those of its finer self end once it has its folds: see `guard_folds.py`."""

    fallen = None

    def __init__(self, points, faces):
        self.start, self.points, self.faces = points, points, faces

    def fine(self, times=1):
        points, faces = self.points, self.faces
        for n in range(times):
            points, faces = finer(points, faces)
            if n == 0 and self.fallen is not None:
                points = self.fallen
        return points, faces


class Coat:
    def __init__(self, stance=None, steps=260):
        self.stance = stance = stance or Stance()
        body = stance.body
        # What of the body is arm, and the rest of it.
        arm = np.zeros(len(body.points))
        for name, (which, much) in body.weights.items():
            if name.startswith(ARM):
                arm[which] += much
        tris = triangles([f for f, part in zip(body.faces, body.parts) if part == 0])
        low = stance.points[tris][:, :, 2]
        self.under = distance(stance.points, tris[(low.max(1) > 0.30) & (low.min(1) < 1.56)])
        self.arms = {side: self.joints(side) for side in "LR"}
        # How far from his middle his shoulders are: it is what it is cut by.
        self.wide = float(np.mean([abs(self.arms[side][0][0]) for side in "LR"]))
        self.body = self.cut()
        self.wear_body(steps)
        self.sleeves = {side: self.sleeve(side, steps) for side in "LR"}

    def joints(self, side):
        found = []
        for name in ("upperarm01", "lowerarm01", "wrist"):
            name = f"{name}.{side}"
            found.append(
                (self.stance.placed[name] @ np.append(self.stance.body.heads[name], 1))[:3]
            )
        return found

    def shell(self, p):
        """How far each place is from the upper part of it, as if nothing were cut for the arms."""
        x, z = p[..., 0], p[..., 2]
        shape = np.maximum(self.under.at(p.reshape(-1, 3)).reshape(x.shape) - UNDER, 0.92 - z)
        # It hangs from the chest and over the belly, and doesn't follow each hollow.
        chest = oval(p, np.array([0.0, 0.055, 1.240]), np.array([self.wide - 0.006, 0.150, 0.235]))
        shape = joined(shape, chest, 0.05)
        for side, out in (("L", -1), ("R", 1)):
            shoulder = self.arms[side][0]
            top = np.array([0.070 * out, 0.030, 1.440])
            # Padded, but as a coat that is worn and not as a uniform on parade: it goes down a
            # little from the collar out, and ends where his shoulder does.
            tip = np.array([(self.wide - 0.022) * out, shoulder[1] - 0.010, shoulder[2] + 0.040])
            shape = joined(shape, bar(p, top, tip, 0.033, 0.030), 0.034)
        return shape

    def cut(self):
        """The body of it: from the collar to the hem, and shut where the sleeves go in."""
        field = Field((-0.34, -0.26, HEM - 0.05), (0.34, 0.40, 1.53), CELL)
        p = field.places()
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        # Not down his arms: up to a hand past his shoulder, and only in a sleeve.
        shape = np.maximum(self.shell(p), np.abs(x) - self.wide - 0.009 + 0.10 * np.abs(z - 1.33))
        # From the belt down it opens.
        down = np.clip((BELT + 0.02 - z) / (BELT - HEM), 0, 1.3)
        wide, deep = 0.172 + 0.058 * down**0.9, 0.142 + 0.048 * down**0.9
        turn = np.arctan2(y - 0.040, x)
        folds = 0.007 * down * np.sin(turn * 8 + 1.7 * np.sin(turn * 2 + 0.6) + 0.4)
        ring = (np.hypot(x / wide, (y - 0.040) / deep) - 1) * np.minimum(wide, deep) - folds
        skirt = np.maximum(ring * 0.9, np.maximum(z - BELT - 0.03, HEM - 0.03 - z))
        shape = joined(shape, skirt, 0.040)
        # The belt pulls all of it in.
        shape = shape + 0.011 * np.exp(-(((z - BELT) / 0.026) ** 2))
        field.values = shape.astype(np.float32)
        points, faces = skin(field)
        middle = points[faces].mean(1)
        # His neck leans ahead, and the hole goes with it, lower before than behind.
        neck = np.hypot(middle[:, 0], middle[:, 1] - 0.062 - 0.42 * (middle[:, 2] - 1.45)) < NECK
        over = 1.38 + 0.078 * ramp(0.095, 0.035, middle[:, 1])
        faces = faces[~((neck & (middle[:, 2] > over)) | (middle[:, 2] < HEM))]
        # Only what hangs together: no bits left behind.
        faces = biggest(faces, len(points))
        used, faces = np.unique(faces, return_inverse=True)
        return Cloth(points[used], faces.reshape(-1, 4))

    def wear_body(self, steps):
        cloth = self.body

        def roomy(points, ends):
            middle = points[ends].mean(1).astype(float)
            along = points[ends[:, 1]] - points[ends[:, 0]]
            up = along[:, 2] ** 2 / np.maximum((along**2).sum(1), 1e-12)
            over = ramp(BELT, BELT + 0.03, middle[:, 2]) * ramp(1.30, 1.12, middle[:, 2])
            below = ramp(BELT - 0.015, BELT - 0.12, middle[:, 2])
            # Behind, under the shoulder blades, there is more of it.
            back = (
                ramp(0.02, -0.06, middle[:, 1])
                * ramp(1.05, 1.15, middle[:, 2])
                * ramp(1.40, 1.30, middle[:, 2])
            )
            return (
                1.0
                + 0.055 * up * over
                + 0.045 * (1 - up) * below
                + 0.035 * (1 - up) * np.maximum(back, 0.6 * over)
            )

        x, _, z = cloth.start.T
        held = 0.97 * np.maximum(
            ramp(1.350, 1.420, z),
            ramp(self.wide - 0.033, self.wide - 0.008, np.abs(x)) * ramp(1.18, 1.24, z),
        )
        held = np.maximum(held, 0.98 * ramp(0.022, 0.014, np.abs(z - BELT)))
        rng = np.random.default_rng(1968)
        start = cloth.start + rng.normal(0, 0.0006, cloth.start.shape)
        cloth.points, _ = settle(
            start,
            cloth.faces,
            roomy,
            self.under,
            held,
            steps=steps,
            rounds=16,
            stiff=0.75,
            gap=UNDER * 0.75,
        )

    def sleeve(self, side, steps):
        """A tube from the shoulder to the wrist, that bends where the arm does."""
        out = -1 if side == "L" else 1
        shoulder, elbow, wrist = self.arms[side]
        hand = unit(wrist - elbow)
        first = shoulder + np.array([-0.020 * out, -0.006, 0.030])
        # To the bone of his wrist: what is seen past it is his shirt, and then his hand.
        end = wrist + hand * 0.010
        # Its middle line: two straight ones, rounded where they meet.
        t = np.linspace(0, 1, 400)[:, None]
        bend = elbow + unit(unit(elbow - shoulder) - hand) * 0.010
        near, far = bend + (first - bend) * 0.30, bend + (end - bend) * 0.30
        line = np.concatenate([
            first + (near - first) * t[:-1],
            (1 - t) ** 2 * near + 2 * t * (1 - t) * bend + t**2 * far,
            far + (end - far) * t[1:],
        ])  # fmt: skip
        gone = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
        at = np.linspace(0, gone[-1], ALONG + 1)
        line = np.stack([np.interp(at, gone, line[:, k]) for k in range(3)], 1)
        ways = np.gradient(line, axis=0)
        ways /= np.linalg.norm(ways, axis=1, keepdims=True)
        # A frame carried along it without turning.
        side_way = unit(np.cross(ways[0], (0, 1, 0)))
        frames = []
        for way in ways:
            side_way = unit(side_way - way * (side_way @ way))
            frames.append((side_way, np.cross(way, side_way)))
        share = at / at[-1]
        thick = np.interp(
            share,
            (0, 0.05, 0.12, 0.30, 0.45, 0.52, 0.62, 0.80, 0.92, 1.0),
            (0.0690, 0.0675, 0.0625, 0.0555, 0.0515, 0.0508, 0.0482, 0.0436, 0.0405, 0.0400),
        )
        turn = np.arange(ROUND) / ROUND * 2 * np.pi
        points = np.concatenate(
            [
                p + r * (np.cos(turn)[:, None] * a + np.sin(turn)[:, None] * b)
                for p, r, (a, b) in zip(line, thick, frames)
            ]
        )
        # Cut for an arm that is never straight: with room for the point of the elbow.
        elbows = unit(unit(elbow - shoulder) - hand)
        off = points - np.repeat(line, ROUND, 0)
        out_there = np.clip(off @ elbows / np.linalg.norm(off, axis=1), 0, 1) ** 2
        near = np.exp(-(((np.repeat(share, ROUND) - 0.49) / 0.055) ** 2))
        points = points + (0.0075 * near * out_there)[:, None] * elbows
        # At its top it is as the hole it is sewn to: the shoulder's own outline, a hair fuller,
        # that a sleeve is always eased into. A hand further down it is only an arm's.
        rows = np.repeat(np.arange(ALONG + 1), ROUND)
        middle = shoulder + np.array([-0.006 * out, -0.004, 0.022])
        leans = unit(np.array([1.0 * out, 0.0, 0.20]))
        ring = points[:ROUND] - line[0]
        ring = ring - np.outer(ring @ leans, leans)
        ring /= np.linalg.norm(ring, axis=1, keepdims=True)
        reach = np.linspace(0.030, 0.098, 69)
        far = self.shell(middle + ring[:, None] * reach[None, :, None])
        past = far > 0
        hole = np.where(past.any(1), reach[past.argmax(1)], reach[-1])
        for _ in range(4):
            hole = (np.roll(hole, 1) + 2 * hole + np.roll(hole, -1)) / 4
        sewn = middle + ring * (hole + 0.0026)[:, None]
        goes = ramp(0.0, 0.20, share[rows])[:, None]
        # Where it is sewn it doesn't narrow yet: it falls straight for a finger.
        falls = np.outer(np.minimum(share[rows], 0.20), (0.0, 0.0, -0.22)) + np.outer(np.minimum(share[rows], 0.06), (0.24 * out, 0.0, 0.0))  # fmt: skip
        points = (np.tile(sewn, (ALONG + 1, 1)) + falls) * (1 - goes) + points * goes
        k, j = np.meshgrid(np.arange(ALONG), np.arange(ROUND), indexing="ij")
        ring = lambda a, b: (a * ROUND + b % ROUND).ravel()  # noqa: E731
        faces = np.stack([ring(k, j), ring(k, j + 1), ring(k + 1, j + 1), ring(k + 1, j)], 1)
        tris = np.concatenate([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
        if ((points - line[rows]) * normals(points, tris)).sum() < 0:
            faces = faces[:, ::-1]
        number = np.linalg.norm(line - elbow, axis=1).argmin()

        def roomy(start, ends):
            middle = rows[ends].mean(1)
            goes = (rows[ends[:, 0]] != rows[ends[:, 1]]).astype(float)
            here = np.exp(-(((middle - number) / (0.17 * ALONG)) ** 2))
            low = ramp(0.80, 0.93, middle / ALONG)
            return 1.0 + goes * (0.030 + 0.130 * here + 0.055 * low) + (1 - goes) * 0.012

        # What goes into the cuff stays round his arm.
        held = np.maximum(ramp(0.115, 0.045, share[rows]), ramp(0.800, 0.870, share[rows])) * 0.98
        rng = np.random.default_rng(7 if out < 0 else 8)
        cloth = Cloth(points, faces)
        start = points + rng.normal(0, 0.0006, points.shape)
        cloth.points, _ = settle(
            start, faces, roomy, self.under, held, steps=steps, rounds=16, stiff=0.30, gap=0.0085
        )
        cloth.rows, cloth.share = rows, share[rows]
        return cloth


def biggest(faces, many):
    """The faces of the biggest piece of all that hang together."""
    of = np.arange(many)
    while True:
        low = of[faces].min(1)
        new = of.copy()
        np.minimum.at(new, faces.ravel(), np.repeat(low, 4))
        new = new[new]
        if (new == of).all():
            break
        of = new
    names, counts = np.unique(of[faces[:, 0]], return_counts=True)
    return faces[of[faces[:, 0]] == names[counts.argmax()]]


def check(steps=40):
    coat = Coat(steps=steps)
    for name, cloth in (("body", coat.body), *coat.sleeves.items()):
        points, faces = cloth.points, cloth.faces
        moved = np.linalg.norm(points - cloth.start, axis=1)
        assert np.isfinite(points).all() and moved.max() < 0.12, (name, moved.max())
        # Where a sleeve is set into the body, each goes into the other and none of it is seen.
        if name == "body":
            seen = (np.abs(points[:, 0]) < coat.wide - 0.031) | (points[:, 2] < 1.20)
        else:
            seen = cloth.share > 0.22
        far = coat.under.at(points[seen])
        assert far.min() > 0, (name, far.min())
        tris = np.concatenate([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
        assert np.isfinite(normals(points, tris)).all()
        print(
            f"{name}: {len(points)} corners, moved {moved.mean() * 1000:.0f} mm, and at most {moved.max() * 1000:.0f}"
        )
    assert coat.body.points[:, 2].min() < HEM + 0.03


if __name__ == "__main__":
    check()
