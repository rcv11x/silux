"""The skin of the guard's hands, laid as MakeHuman lays it, each hand on its own: the folds over
each joint, the tendons and the veins of their backs, the lines of their palms and the nails.
No Blender.

    python3 tools/museum/guard_hands.py [FOLDER]     makes it; without a folder, only checks it
"""

import pathlib
import sys

import numpy as np
from guard_body import FOLDER, Body
from guard_cloth import finer, normals
from guard_face import ramp
from guard_skin import (
    PIECES,
    SKIN,
    cloud,
    dots,
    leaning,
    looks,
    lumps,
    mapped,
    read_mesh,
    to_line,
)
from guard_stance import Hand

SIDE = 2048
# Where each hand is on MakeHuman's map: from which place, and how wide and tall.
ISLANDS = {"L": (0.5665, 0.0075, 0.2000, 0.1920), "R": (0.3575, 0.0085, 0.2000, 0.1920)}


class Bones:
    """What his skin has to know of the hand under it, in the hand's own frame."""

    def __init__(self, body, side):
        self.hand = hand = Hand(body, side)
        there = lambda p: (p - hand.wrist) @ hand.frame  # noqa: E731
        self.fingers = []
        for k in (1, 2, 3, 4, 5):
            heads = [there(body.heads[f"finger{k}-{j}.{side}"]) for j in (1, 2, 3)]
            self.fingers.append([*heads, there(body.tails[f"finger{k}-3.{side}"])])

    def near(self, p):
        """Of which finger each place is, in which bone, how far along it, and how far."""
        best = np.full(len(p), 9.0)
        which, share = np.zeros((len(p), 2), int), np.zeros(len(p))
        for k, joints in enumerate(self.fingers):
            for j, (a, b) in enumerate(zip(joints, joints[1:])):
                way = b - a
                t = (p - a) @ way / (way @ way)
                far = np.linalg.norm(p - a - np.clip(t, 0, 1)[:, None] * way, axis=1)
                closer = far < best
                best = np.where(closer, far, best)
                which[closer] = (k, j)
                share = np.where(closer, t, share)
        return which, share, best


def told(q, n, bones, colour):
    """The skin at those places of a hand, that look so: `n` is over nought out of the palm."""
    which, share, far = bones.near(q)
    back, palm = ramp(-0.10, -0.55, n[:, 1]), ramp(0.05, 0.50, n[:, 1])
    finger = ramp(0.016, 0.011, far)
    high, dark = np.zeros(len(q)), np.zeros(len(q))
    knuckle = np.zeros(len(q))
    for k, joints in enumerate(bones.fingers):
        mine = (which[:, 0] == k) & (far < 0.020)
        for j in (1, 2):
            if not mine.any():
                continue
            way = joints[j] - joints[j - 1]
            way = way / np.linalg.norm(way)
            along = (q[mine] - joints[j]) @ way
            wave = 0.0007 * (lumps(q[mine] / 0.0045 + 3 * k) - 0.5)
            folds = np.zeros(mine.sum())
            # Over the joint, loose skin in folds; under it, the lines it bends by.
            for off, much in (
                (-0.0042, 0.5),
                (-0.0020, 0.9),
                (0.0002, 1.0),
                (0.0023, 0.8),
                (0.0044, 0.45),
            ):
                folds += (
                    much
                    * np.exp(-(((along + wave - off * (1 if k else 0.8)) / 0.00042) ** 2))
                    * back[mine]
                )
            for off, much in ((-0.0008, 1.2), (0.0010, 0.9)):
                folds += much * np.exp(-(((along + wave - off) / 0.00050) ** 2)) * palm[mine]
            high[mine] -= 0.00030 * folds
            dark[mine] += 0.35 * folds
            knuckle[mine] = np.maximum(knuckle[mine], np.exp(-((along / 0.0065) ** 2)) * back[mine])
        # The tendon that goes to each finger, under the skin of the back, and its knuckle.
        if k:
            root, wrist = joints[0], np.array([0.004, joints[0][1], joints[0][2] * 0.22])
            line, along = to_line(q[:, [0, 2]], np.stack([wrist, root])[:, [0, 2]])
            high += (
                0.00085
                * np.exp(-((line / 0.0024) ** 2))
                * back
                * ramp(0.05, 0.30, along)
                * ramp(1.0, 0.88, along)
            )
            near = np.linalg.norm((q - root)[:, [0, 2]], axis=1)
            knuckle = np.maximum(knuckle, np.exp(-((near / 0.0085) ** 2)) * back)
    # Veins that join and part on his back of the hand.
    x, z = q[:, 0], q[:, 2]
    veins = np.zeros(len(q))
    for path in (
        ((0.004, 0.014), (0.030, 0.010), (0.055, 0.016), (0.080, 0.012)),
        ((0.030, 0.010), (0.052, -0.002), (0.078, -0.010)),
        ((0.002, -0.006), (0.024, -0.012), (0.050, -0.018)),
        ((0.055, 0.016), (0.074, 0.026)),
    ):
        line, _ = to_line(np.stack([x, z + 0.0022 * (lumps(q / 0.013) - 0.5)], 1), path)
        veins = np.maximum(veins, np.exp(-((line / 0.0017) ** 2)))
    veins *= back * (1 - finger) * ramp(0.095, 0.080, x)
    high += 0.00055 * veins
    # The three lines of the palm.
    lines = np.zeros(len(q))
    for path in (
        ((0.090, -0.030), (0.074, -0.012), (0.052, 0.012), (0.044, 0.034)),
        ((0.078, 0.036), (0.084, 0.014), (0.094, -0.006)),
        ((0.074, -0.030), (0.052, -0.014), (0.028, -0.008), (0.008, -0.010)),
    ):
        line, _ = to_line(np.stack([x, z + 0.0016 * (lumps(q / 0.008 + 5) - 0.5)], 1), path)
        lines = np.maximum(lines, np.exp(-((line / 0.00075) ** 2)))
    lines *= palm * (1 - finger)
    high -= 0.00026 * lines
    dark += 0.16 * lines

    # Fine skin: a net of tiny lines on the back, prints on the palm.
    pores, own = dots(q, 0.00115)
    net = np.abs(lumps(q / 0.0011) - 0.5) + np.abs(lumps(q / 0.0017 + 9) - 0.5)
    prints = np.sin(
        2 * np.pi * (np.linalg.norm(q - q.mean(0), axis=1) + 0.0010 * lumps(q / 0.004)) / 0.00050
    )
    high += (
        0.000045 * net * (1 - palm)
        + 0.000010 * prints * palm
        - 0.00003 * np.clip(1 - pores / 0.0003, 0, 1) * back
    )

    colour = colour * (0.90 + 0.20 * cloud(q / 0.010, 3))[:, None]
    colour = colour * (
        1
        + (np.array((1.05, 0.79, 0.74)) - 1)
        * (
            np.clip(0.75 * knuckle + 0.45 * palm + 0.35 * finger * ramp(0.4, 1.0, share), 0, 1)
            * (0.6 + 0.6 * cloud(q / 0.006, 2))
        )[:, None]
    )
    colour = colour * (1 - (0.34 * veins)[:, None] * np.array((0.72, 0.38, 0.20)))
    # His palm is paler, and red where it is pressed all day: the ball of the thumb, the edge of
    # the hand, the roots of the fingers and their tips.
    thumb, tips = bones.fingers[0], ramp(0.45, 0.95, share) * (which[:, 1] == 2)
    pads = np.exp(-((np.hypot(x - 0.040, z + 0.024) / 0.019) ** 2))
    pads = np.maximum(pads, np.exp(-((np.hypot((x - 0.040) * 0.6, z - 0.030) / 0.014) ** 2)))
    pads = np.maximum(pads, 0.8 * np.exp(-(((x - thumb[0][0] * 0 - 0.084) / 0.008) ** 2)))
    pads = np.maximum(pads * (1 - finger), tips * finger) * (0.55 + 0.75 * cloud(q / 0.007 + 31, 3))
    light = palm * (1 - 0.35 * finger)
    colour = colour * (1 + light[:, None] * (np.array((1.16, 1.20, 1.20)) - 1))
    colour = colour * (1 + (palm * np.clip(pads, 0, 1))[:, None] * (np.array((1.02, 0.74, 0.70)) - 1))  # fmt: skip
    colour = colour * (1 - np.clip(dark, 0, 1) * 0.45)[:, None]
    spots = np.clip((lumps(q / 0.0036 + 13) - 0.82) / 0.05, 0, 1) * back
    colour = colour * (1 - (spots * 0.5)[:, None] * np.array((0.28, 0.42, 0.52)))
    rough = 0.58 - 0.10 * palm + 0.08 * (net - 0.5) - 0.06 * knuckle

    # The nails: from past the middle of the last bone to its end, on its back.
    nail = np.zeros(len(q))
    for k, joints in enumerate(bones.fingers):
        mine = (which[:, 0] == k) & (which[:, 1] == 2)
        if not mine.any():
            continue
        way = joints[3] - joints[2]
        long = np.linalg.norm(way)
        way /= long
        along = (q[mine] - joints[2]) @ way / long
        side = q[mine] - joints[2] - np.outer((q[mine] - joints[2]) @ way, way)
        # The thumb's looks to the side: its own back is where its nail is.
        out = n[mine] - np.outer(n[mine] @ way, way)
        out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
        up = np.array([0.0, -1.0, 0.0]) if k else np.array([0.10, -0.62, -0.78])
        up = up - way * (up @ way)
        up /= np.linalg.norm(up)
        wide = (0.0072, 0.0058, 0.0060, 0.0057, 0.0047)[k]
        across = side @ np.cross(way, up)
        # As `guard_palm.nails` has them: round at the root, and cut short and round at the end.
        begins = 0.46 + 0.10 * (across / wide) ** 2
        ends = 0.975 - 0.075 * (across / wide) ** 2
        here = (
            ramp(wide, wide * 0.93, np.abs(across))
            * ramp(begins - 0.012, begins + 0.012, along)
            * ramp(ends + 0.010, ends - 0.006, along)
            * ramp(0.15, 0.35, out @ up)
        )
        nail[mine] = here
        # The half moon, that hardly shows but on the thumb; and what is past the flesh, no more
        # than a thread.
        moon = ramp(begins + 0.17, begins + 0.07, along + 0.05 * (across / wide) ** 2)
        moon = moon * here * (0.75 if k == 0 else 0.22)
        free = ramp(ends - 0.030, ends - 0.016, along) * here * 0.80
        # One sees the flesh through it: his own skin, pinker, and paler where it is pressed.
        flesh = np.array((0.560, 0.365, 0.305)) * (0.95 + 0.10 * ramp(0.95, 0.60, along))[:, None]
        tone = flesh * (1 - moon[:, None]) + np.array((0.625, 0.490, 0.430)) * moon[:, None]
        tone = tone * (1 - free[:, None]) + np.array((0.640, 0.575, 0.490)) * free[:, None]
        ridges = lumps(np.stack([across / 0.0006, along * 0, along * 0], 1))
        tone = tone * (0.97 + 0.05 * ridges)[:, None]
        colour[mine] = colour[mine] * (1 - 0.92 * here[:, None]) + tone * 0.92 * here[:, None]
        # Its edge sinks in the skin round it, a little dark.
        rim = (
            np.clip(1 - np.abs(np.abs(across) - wide) / 0.0006, 0, 1)
            * ramp(begins, begins + 0.04, along)
            * ramp(0.05, 0.25, out @ up)
        )
        rim = np.maximum(
            rim,
            np.clip(1 - np.abs(along - begins) / 0.035, 0, 1)
            * ramp(wide, wide * 0.8, np.abs(across))
            * ramp(0.15, 0.35, out @ up),
        )
        high[mine] = high[mine] * (1 - here) - 0.00035 * rim + 0.00020 * here
        colour[mine] *= 1 - (0.20 * rim)[:, None] * np.array((0.7, 1.0, 1.0))
    rough = rough * (1 - nail) + 0.36 * nail
    return colour, high, np.clip(rough, 0.2, 0.9), 0.35 * finger * (1 - nail), np.zeros(len(q))


def hairs_of(q, n, bones, colour, high, seed):
    """The hair of the back of his hand, one by one: fine and short, thicker towards his wrist and
    on the side of his little finger, a few on the first bone of each finger, and none on a
    knuckle nor in his palm. It lies towards the little finger and the tips, each its own way and
    as long as it likes, and as many are grey as on his head."""
    rng = np.random.default_rng(seed)
    cell = 0.00009
    back = n[:, 1] < -0.18
    where = np.nonzero(back)[0]
    low = q[where][:, [0, 2]].min(0)
    spot = ((q[where][:, [0, 2]] - low) / cell).astype(int)
    grid = np.full(spot.max(0) + 2, -1, np.int64)
    grid[spot[:, 0], spot[:, 1]] = where
    # Where the map is a hair coarser than this, whatever is beside.
    for step, axis in ((1, 0), (1, 1), (-1, 0), (-1, 1)):
        grid = np.where(grid < 0, np.roll(grid, step, axis), grid)
    roots = [np.stack([rng.uniform(-0.045, 0.074, 5200), rng.uniform(-0.044, 0.046, 5200)], 1)]
    x, z = roots[0].T
    likely = 0.10 + 0.62 * ramp(0.040, -0.012, x) + 0.30 * ramp(-0.012, 0.028, z)
    likely = likely * (0.35 + 1.1 * cloud(np.stack([x, x * 0, z], 1) / 0.012 + 3, 2))
    first = np.array([joints[0] for joints in bones.fingers[1:]])
    for root in first:
        likely = likely * (1 - np.exp(-((np.hypot(x - root[0], z - root[2]) / 0.0125) ** 2)))
    roots[0] = roots[0][rng.random(len(x)) < likely * 0.42]
    long = [rng.gamma(9.0, 0.00095, len(roots[0]))]
    for joints in bones.fingers[1:]:
        a, b = joints[0], joints[1]
        t, off = rng.uniform(0.40, 0.72, 17), rng.normal(0.0004, 0.0024, 17)
        way = (b - a)[[0, 2]] / np.linalg.norm((b - a)[[0, 2]])
        roots.append(a[[0, 2]] + np.outer(t, (b - a)[[0, 2]]) + np.outer(off, (-way[1], way[0])))
        long.append(rng.gamma(9.0, 0.00052, 17))
    drawn = 0
    for (x, z), much in zip(np.concatenate(roots), np.concatenate(long)):
        much = min(much, 0.0150)
        # Towards the little finger, and a little to the tips; further round as it goes on.
        turn = 0.95 + rng.normal(0, 0.26) + 0.35 * (cloud(np.array([[x, 0.0, z]]) / 0.02 + 8, 2)[0] - 0.5)  # fmt: skip
        bends = rng.normal(0.35, 0.30)
        s = np.arange(0, much, cell * 0.7) / much
        a = turn + bends * s
        px = x + np.cumsum(np.cos(a)) * cell * 0.7
        pz = z + np.cumsum(np.sin(a)) * cell * 0.7
        i, j = ((px - low[0]) / cell).astype(int), ((pz - low[1]) / cell).astype(int)
        there = (i >= 0) & (j >= 0) & (i < grid.shape[0]) & (j < grid.shape[1])
        which = grid[i[there], j[there]]
        s, which = s[there][which >= 0], which[which >= 0]
        if len(which) < 12:
            continue
        # Dark brown gone grey, some quite white; and thinner to its end.
        tone = np.array((0.42, 0.40, 0.37)) if rng.random() < 0.38 else np.array((0.050, 0.036, 0.027))  # fmt: skip
        cover = (0.62 if tone[0] < 0.2 else 0.50) * np.clip(1.15 - s, 0, 1) ** 0.6 * rng.uniform(0.6, 1.0)  # fmt: skip
        colour[which] = colour[which] * (1 - cover[:, None]) + tone * cover[:, None]
        high[which] += 0.00005 * cover
        drawn += 1
    return drawn


def make(folder, side=SIDE):
    from PIL import Image

    body = Body()
    spots, all_faces, on = read_mesh(FOLDER)
    source = np.asarray(Image.open(PIECES / SKIN).convert("RGB"), np.float32) / 255
    source = source**2.2
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for which, (left, low, wide, tall) in ISLANDS.items():
        bones = Bones(body, which)
        place = (spots[on] - (left, low)) / (wide, tall)
        keep = ((place > 0) & (place < 1)).all((1, 2)) & (np.linalg.norm(body.points[all_faces].mean(1) - bones.hand.wrist, axis=1) < 0.26)  # fmt: skip
        faces, uv = all_faces[keep], place[keep]
        used, faces = np.unique(faces, return_inverse=True)
        points, faces = body.points[used], faces.reshape(-1, 4)
        for _ in range(2):
            points, faces = finer(points, faces)
            middle = uv.mean(1)
            halves = [(uv[:, k] + uv[:, (k + 1) % 4]) / 2 for k in range(4)]
            uv = np.concatenate(
                [np.stack([uv[:, k], halves[k], middle, halves[k - 1]], 1) for k in range(4)]
            )
        out = normals(points, np.concatenate([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]]))
        flat = faces.reshape(-1)
        both = np.concatenate([points[flat], out[flat]], 1).astype(np.float32)
        first = np.arange(len(faces)) * 4
        tris = np.concatenate(
            [np.stack([first, first + 1, first + 2], 1), np.stack([first, first + 2, first + 3], 1)]
        )
        spot = uv.reshape(-1, 2).copy()
        spot[:, 1] = 1 - spot[:, 1]
        found, seen = mapped(both, spot, tris, np.ones(len(flat)), side, side)
        valid = seen > 0
        at = found[valid].astype(float)
        row, col = np.nonzero(valid)
        u = left + (col + 0.5) / side * wide
        v = 1 - (low + (1 - (row + 0.5) / side) * tall)
        x, y = u * source.shape[1] - 0.5, v * source.shape[0] - 0.5
        i, j = x.astype(int), y.astype(int)
        fx, fy = (x - i)[:, None], (y - j)[:, None]
        colour = (source[j, i] * (1 - fx) + source[j, i + 1] * fx) * (1 - fy) + (
            source[j + 1, i] * (1 - fx) + source[j + 1, i + 1] * fx
        ) * fy
        q = (at[:, :3] - bones.hand.wrist) @ bones.hand.frame
        n = at[:, 3:] @ bones.hand.frame
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        parts = [
            told(
                q[k : k + 400_000], n[k : k + 400_000], bones, colour[k : k + 400_000].astype(float)
            )
            for k in range(0, len(q), 400_000)
        ]
        colour, high, rough, through, hair = (np.concatenate(one) for one in zip(*parts))
        drawn = hairs_of(q, n, bones, colour, high, 27 if which == "L" else 28)

        def back(values, like=0.0):
            whole = np.full((side, side, *values.shape[1:]), like, np.float32)
            whole[valid] = values
            return whole

        way = ways(found[..., :3], found[..., 3:], back(high), valid)
        shown = back(colour)
        shown[~valid] = colour.mean(0)
        hollow = np.clip(1 + back(np.minimum(high, 0)) / 0.0010, 0, 1)
        name = f"hand-{which.lower()}"
        Image.fromarray((np.clip(shown, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)).save(
            folder / f"{name}-colour.png"
        )
        leans = leaning(found[..., :3], found[..., 3:], way)
        Image.fromarray(((leans * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)).save(
            folder / f"{name}-leans.png"
        )
        four = np.stack([back(rough, 0.55), back(through), back(hair), hollow], 2)
        Image.fromarray((np.clip(four, 0, 1) * 255 + 0.5).astype(np.uint8)).save(
            folder / f"{name}-told.png"
        )
        print(f"{which}: {valid.mean():.0%} of its map has skin, and {drawn} hairs")


def ways(places, out, high, valid):
    """Which way each point looks once raised: as `looks`, but a hand has no middle to look
    away from, and its own normals say where out is."""
    out = out / np.maximum(np.linalg.norm(out, axis=2, keepdims=True), 1e-9)
    raised = places + out * high[..., None]
    across = np.roll(raised, -1, 1) - np.roll(raised, 1, 1)
    down = np.roll(raised, -1, 0) - np.roll(raised, 1, 0)
    flat_across = np.roll(places, -1, 1) - np.roll(places, 1, 1)
    flat_down = np.roll(places, -1, 0) - np.roll(places, 1, 0)

    def unit(one):
        return one / np.maximum(np.linalg.norm(one, axis=2, keepdims=True), 1e-12)

    found, flat = unit(np.cross(across, down)), unit(np.cross(flat_across, flat_down))
    turn = np.where((flat * out).sum(2, keepdims=True) < 0, -1.0, 1.0)
    # Only what raising it changes goes on top of the smooth one.
    whole = unit(out + (found - flat) * turn)
    beside = (
        np.roll(valid, 1, 0) & np.roll(valid, -1, 0) & np.roll(valid, 1, 1) & np.roll(valid, -1, 1)
    )
    return np.where((valid & beside)[..., None], whole, out)


def check():
    body = Body()
    for side in "LR":
        bones = Bones(body, side)
        hand = bones.hand
        q = (hand.rest - hand.wrist) @ hand.frame
        rng = np.random.default_rng(4)
        n = rng.normal(0, 1, q.shape)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        colour, high, rough, through, _ = told(q, n, bones, np.full((len(q), 3), 0.4))
        assert np.isfinite(colour).all() and colour.min() >= 0 and np.abs(high).max() < 0.004
        assert 0.2 <= rough.min() and rough.max() <= 0.9
        # The little finger is where it was said, and the thumb at the other side.
        assert bones.fingers[4][0][2] > 0.02 > 0 > bones.fingers[0][3][2]
    assert looks is not None
    print("both hands have their skin")


if __name__ == "__main__":
    make(sys.argv[1]) if len(sys.argv) > 1 else check()
