"""The shape of the guard's hands: what MakeHuman's lack. Fingers as long as his palm and thinner
between their joints, webs that end where they should, knuckles, the tendons that go to them, the
veins of the back, the pads of the palm and of each finger, the lines they bend by, and nails set
into the flesh. Only shape: `guard_hands.py` has its skin. No Blender.

    python3 tools/museum/guard_palm.py      checks it
"""

import numpy as np

# How much longer each bone of a finger is than MakeHuman's, from its root to its tip, and how
# much thinner: the thumb first.
LONGER = ((1.04, 1.06, 1.04), (1.13, 1.18, 1.02), (1.10, 1.16, 1.02), (1.10, 1.17, 1.02), (1.13, 1.30, 1.12))  # fmt: skip
THINNER = ((0.97, 0.95, 0.96), (0.93, 0.92, 0.93), (0.93, 0.92, 0.93), (0.93, 0.92, 0.93), (0.94, 0.93, 0.94))  # fmt: skip


def bump(x, wide):
    return np.exp(-((x / wide) ** 2))


def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def longer(body):
    """His fingers, bone by bone: each corner goes with the bones it hangs from, and each bone
    starts where the one before it ends now."""
    points = body.points
    moved = np.zeros_like(points)
    share = np.zeros(len(points))
    for side in "LR":
        for k in range(1, 6):
            names = [f"finger{k}-{j}.{side}" for j in (1, 2, 3)]
            start, far = body.heads[names[0]].copy(), None
            for name, long, thin in zip(names, LONGER[k - 1], THINNER[k - 1]):
                head, tail = body.heads[name].copy(), body.tails[name].copy()
                way = tail - head
                way /= np.linalg.norm(way)
                which, much = body.weights[name]
                off = points[which] - head
                along = off @ way
                aside = off - np.outer(along, way)
                # As thick as it was at its root, where it is still part of the hand.
                slim = 1 - (1 - thin) * ramp(-0.004, 0.012, along) if name == names[0] else thin
                goes = start + np.outer(along * long, way) + aside * np.reshape(slim, (-1, 1))
                moved[which] += (goes - points[which]) * much[:, None]
                share[which] += much
                body.heads[name] = start
                start = start + (tail - head) * long
                body.tails[name] = start
                far = start
            assert far is not None
    body.points = points + moved / np.maximum(body.total, 1e-9)[:, None]


def to_segment(p, a, b):
    way = b - a
    t = np.clip((p - a) @ way / (way @ way), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * way, axis=1), t


def carved(q, n, joints):
    """How far each place of a hand goes out along the way it looks. In the hand's own frame:
    along it, out of its palm and towards its little finger; `joints`, the four of each finger."""
    back, palm = ramp(-0.05, -0.50, n[:, 1]), ramp(0.05, 0.50, n[:, 1])
    out = np.zeros(len(q))
    near, which = np.full(len(q), 9.0), np.zeros((len(q), 2), int)
    for k, four in enumerate(joints):
        for j in range(3):
            far, _ = to_segment(q, four[j], four[j + 1])
            closer = far < near
            near = np.where(closer, far, near)
            which[closer] = (k, j)
    finger = ramp(0.017, 0.012, near)
    for k, four in enumerate(joints):
        root = four[0]
        flat = np.linalg.norm((q - root)[:, [0, 2]], axis=1)
        if k:
            # The knuckle, round, and the hollow at each side of it; the tendon that comes to it.
            out += 0.0026 * bump(flat, 0.0072) * back
            wrist = np.array([0.006, root[1], root[2] * 0.26])
            line, t = to_segment(q[:, [0, 2]], wrist[[0, 2]], root[[0, 2]])
            out += 0.0013 * bump(line, 0.0019) * back * ramp(0.10, 0.45, t) * (1 - finger)
            if k < 4:
                between = (root + joints[k + 1][0]) / 2 - (0.004, 0, 0)
                hollow = np.linalg.norm((q - between)[:, [0, 2]], axis=1)
                out -= 0.0017 * bump(hollow, 0.0058) * back
        mine = which[:, 0] == k
        if k:
            # Where each finger comes out of the palm it has two folds of its own.
            way = (four[1] - four[0]) / np.linalg.norm(four[1] - four[0])
            along = (q - four[0]) @ way
            for off, deep in ((0.0215, 0.0008), (0.0245, 0.0005)):
                out -= mine * deep * bump(along - off, 0.0009) * palm
        for j in (1, 2):
            way = four[j] - four[j - 1]
            way = way / np.linalg.norm(way)
            along = (q - four[j]) @ way
            big = 1.0 if j == 1 else 0.72
            # Each joint is wider than what is at its sides, with loose skin over it; and under it,
            # the line it bends by.
            out += mine * (0.0006 * big * bump(along, 0.0075) + 0.0010 * big * bump(along, 0.0058) * back)  # fmt: skip
            # Bent, the mesh loses flesh there, and a finger doesn't: it only gets thinner.
            out += mine * (0.0013 if j == 2 else 0.0009) * bump(along, 0.0065) * palm
            out -= mine * 0.00045 * bump(along - 0.0002, 0.0014) * palm
            for off in (-0.0036, 0.0, 0.0034):
                out -= mine * 0.00030 * big * bump(along - off, 0.0008) * back
        for j in (0, 1, 2):
            middle = (four[j] + four[j + 1]) / 2
            way = four[j + 1] - four[j]
            long = np.linalg.norm(way)
            along = (q - middle) @ way / long
            here = mine & (which[:, 1] == j)
            # A pad under each bone, and none over it.
            out += (
                here
                * bump(along, long * 0.34)
                * ((0.0011, 0.0009, 0.0002)[j] * palm - 0.0003 * back)
            )
    x, z = q[:, 0], q[:, 2]
    thumb = joints[0]
    # The ball of the thumb, the edge of the hand and the hollow there is between them.
    far, _ = to_segment(q, thumb[0], thumb[1])
    out += 0.0062 * bump(far, 0.0195) * palm * (1 - finger)
    far, _ = to_segment(q, np.array([0.014, 0.0, 0.026]), np.array([0.062, 0.0, 0.030]))
    out += 0.0042 * bump(far, 0.0150) * palm * (1 - finger)
    out -= 0.0044 * bump(np.hypot(x - 0.056, (z - 0.004) * 0.9), 0.0190) * palm
    # Before each finger a pad, and between two of them the skin goes in.
    for k in (1, 2, 3, 4):
        off = np.hypot((q - joints[k][0])[:, 0] + 0.004, (q - joints[k][0])[:, 2])
        out += 0.0020 * bump(off, 0.0085) * palm
    # The three lines of the palm, that are folds and not drawings.
    for path in (
        ((0.090, -0.030), (0.074, -0.012), (0.052, 0.012), (0.044, 0.034)),
        ((0.078, 0.036), (0.084, 0.014), (0.094, -0.006)),
        ((0.074, -0.030), (0.052, -0.014), (0.028, -0.008), (0.008, -0.010)),
    ):
        far = np.full(len(q), 9.0)
        for a, b in zip(path, path[1:]):
            far = np.minimum(far, to_segment(q[:, [0, 2]], np.array(a), np.array(b))[0])
        # With a side higher than the other: it is skin that folds over.
        # As wide as two corners of the mesh are apart: its line itself is in the map.
        out -= 0.0014 * bump(far, 0.0024) * palm * (1 - finger)
    # Veins, where `guard_hands.told` draws them.
    for path in (
        ((0.004, 0.014), (0.030, 0.010), (0.055, 0.016), (0.080, 0.012)),
        ((0.030, 0.010), (0.052, -0.002), (0.078, -0.010)),
        ((0.002, -0.006), (0.024, -0.012), (0.050, -0.018)),
    ):
        far = np.full(len(q), 9.0)
        for a, b in zip(path, path[1:]):
            far = np.minimum(far, to_segment(q[:, [0, 2]], np.array(a), np.array(b))[0])
        out += 0.0007 * bump(far, 0.0014) * back * (1 - finger) * ramp(0.095, 0.080, x)
    return out + nails(q, n, joints, which)


def nails(q, n, joints, which):
    """Each nail: flatter than the finger under it, sunk at its root and its sides, with the skin
    up all round it, and out at its end by a hair."""
    out = np.zeros(len(q))
    for k, four in enumerate(joints):
        mine = (which[:, 0] == k) & (which[:, 1] == 2)
        if not mine.any():
            continue
        way = four[3] - four[2]
        long = np.linalg.norm(way)
        way = way / long
        off = q[mine] - four[2]
        along = off @ way / long
        up = np.array([0.0, -1.0, 0.0]) if k else np.array([0.10, -0.62, -0.78])
        up = up - way * (up @ way)
        up /= np.linalg.norm(up)
        wide = (0.0072, 0.0058, 0.0060, 0.0057, 0.0047)[k]
        across = off @ np.cross(way, up)
        begins = 0.46 + 0.10 * (across / wide) ** 2
        faces = ramp(0.10, 0.35, n[mine] @ up)
        inside = ramp(wide * 1.02, wide * 0.94, np.abs(across)) * ramp(begins - 0.02, begins + 0.02, along) * faces  # fmt: skip
        side = bump(np.abs(across) - wide * 1.10, 0.0009) * ramp(begins, begins + 0.10, along) * ramp(1.0, 0.86, along)  # fmt: skip
        fold = bump((along - begins + 0.05) * long, 0.0011) * ramp(wide * 1.2, wide * 0.9, np.abs(across))  # fmt: skip
        out[mine] += -0.00055 * inside * ramp(1.0, 0.70, along) + (0.00065 * side + 0.00060 * fold) * faces  # fmt: skip
        out[mine] += 0.0004 * inside * ramp(0.90, 1.0, along)
    return out


def pressed(points, out, axis, thick):
    """What is pressed against something round: `axis`, a place of its middle, and that goes ahead.
    The flesh doesn't go into it: it gives, and what it gives comes out beside."""
    off = points - axis
    off[:, 1] = 0
    far = np.linalg.norm(off, axis=1)
    way = off / np.maximum(far, 1e-9)[:, None]
    into = np.maximum(thick + 0.0002 - far, 0)
    # Only what looks at it: what is over it, at the other side of a finger, is nobody's business.
    faces = (out * way).sum(1) < 0.2
    into = np.where(faces & (into < 0.008), into, 0.0)
    beside = bump(far - thick - 0.0032, 0.0022) * faces * ramp(0.2, -0.3, (out * way).sum(1))
    return points + way * into[:, None] + out * (0.0006 * beside)[:, None]


def made(hand, body, posed, faces, uv, times=2, holds=None):
    """A hand as it is seen: `faces` of the body with where each of their corners is on its map,
    and `posed`, where the body's corners are. It gives its corners, its faces, that map, which
    way each corner looks, and what it takes for anything else of theirs to go as fine."""
    from guard_cloth import finer, normals

    used, back = np.unique(faces, return_inverse=True)
    faces = back.reshape(-1, 4)
    rest, points, steps = body.points[used], posed[used], []
    for _ in range(times):
        steps.append(faces)
        middle = uv.mean(1)
        halves = [(uv[:, k] + uv[:, (k + 1) % 4]) / 2 for k in range(4)]
        uv = np.concatenate([np.stack([uv[:, k], halves[k], middle, halves[k - 1]], 1) for k in range(4)])  # fmt: skip
        rest, _ = finer(rest, faces)
        points, faces = finer(points, faces)
    tris = np.concatenate([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
    there = lambda p: (p - hand.wrist) @ hand.frame  # noqa: E731
    joints = []
    for k in range(1, 6):
        names = [f"finger{k}-{j}.{hand.side}" for j in (1, 2, 3)]
        joints.append([*(there(body.heads[name]) for name in names), there(body.tails[names[-1]])])
    goes = carved(there(rest), normals(rest, tris) @ hand.frame, joints)
    # Nothing at its border: there it goes on into the arm.
    points = points + normals(points, tris) * (goes * ramp(-0.012, 0.010, there(rest)[:, 0]))[:, None]  # fmt: skip

    if holds:
        points = pressed(points, normals(points, tris), *holds)

    def as_fine(values):
        values = np.asarray(values, float)[used]
        for step in steps:
            parts = []
            for k in range(0, values.shape[1], 3):
                three = values[:, k : k + 3]
                three = np.pad(three, ((0, 0), (0, 3 - three.shape[1])))
                parts.append(finer(three, step)[0])
            values = np.concatenate(parts, 1)[:, : values.shape[1]]
        return values

    return points, faces, uv, normals(points, tris), as_fine


def check():
    from guard_body import Body
    from guard_stance import Hand

    body = Body()
    for side in "LR":
        hand = Hand(body, side)
        chain = [body.heads[f"finger3-{j}.{side}"] for j in (1, 2, 3)] + [body.tails[f"finger3-3.{side}"]]  # fmt: skip
        long = sum(np.linalg.norm(b - a) for a, b in zip(chain, chain[1:]))
        palm = np.linalg.norm(chain[0] - hand.wrist)
        # From its knuckle a finger is a third longer than the palm behind it: half a web of
        # it is inside the hand.
        assert 1.15 < long / palm < 1.45, long / palm
        print(f"{side}: palm {palm * 1000:.0f} mm, middle finger {long * 1000:.0f}")


if __name__ == "__main__":
    check()
