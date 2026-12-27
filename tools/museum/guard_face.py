"""What the guard's skin is like in each place, told by where that is on him as he was before any
pose: where he hasn't shaved since the morning, his brows, his lips, where skin shines and where
it is red, and where his hair is. `guard.glsl` draws from it the pores and each hair, from as
near as one gets. No Blender.

    python3 tools/museum/guard_face.py      checks it
"""

import numpy as np

# Heights and widths of his face, in metres, out of `guard_body.py` with the features it has.
MOUTH, NOSE, LIPS = 1.5405, 1.5640, 0.0265
# His brows, from beside the nose to their end: how far from the middle, how high, and half how
# wide each is there. The left one is a little higher.
BROW = np.array([(0.0110, 1.6330, 0.0040), (0.0220, 1.6358, 0.0050), (0.0360, 1.6382, 0.0044), (0.0490, 1.6362, 0.0032), (0.0590, 1.6318, 0.0018)])  # fmt: skip
# Up to where his beard gets on each cheek, from the corner of the mouth to before the ear.
CHEEK = np.array([(0.0, 1.5550), (0.0270, 1.5530), (0.0440, 1.5560), (0.0600, 1.5760), (0.0690, 1.6060), (0.0900, 1.6200)])  # fmt: skip


def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def beard(p):
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    top = np.interp(x, *CHEEK.T)
    low = ramp(1.448, 1.476, z) * ramp(0.060, 0.090, y)
    found = low * ramp(0.006, -0.007, z - top)
    # The upper lip, with its gap in the middle; and it thins out under the corners.
    above = (
        ramp(0.0330, 0.0170, x)
        * ramp(NOSE + 0.001, NOSE - 0.0060, z + 0.10 * x)
        * ramp(MOUTH + 0.0070, MOUTH + 0.0120, z)
    )
    # By the corners it runs down into the rest, thinner than either.
    down = (
        0.55 * ramp(0.020, 0.030, x) * ramp(0.046, 0.034, x) * ramp(MOUTH + 0.020, MOUTH + 0.008, z)
    )
    high = np.maximum(
        np.maximum(found * ramp(0.028, 0.046, x), above * ramp(0.0, 0.0040, x + 0.0022)), down
    )
    share = ramp(MOUTH - 0.016, MOUTH + 0.001, z)
    found = found * (1 - share) + high * share
    # Nor on his ears.
    found = found * ramp(0.0745, 0.0700, x + 0.35 * np.clip(0.112 - y, 0, 1) * (z > 1.555))
    # Not on the lips.
    lip = np.hypot(x / (LIPS + 0.002), (z - MOUTH) / 0.0135)
    return (
        found
        * ramp(0.92, 1.12, lip)
        * np.where(
            (z < MOUTH - 0.012) & (z > MOUTH - 0.022), ramp(0.004, 0.013, x) * 0.6 + 0.4, 1.0
        )
    )


def brows(p):
    """How much brow there is, and which way its hairs lie: up by the nose, and out past it."""
    x, z = np.abs(p[:, 0]), p[:, 2] - np.where(p[:, 0] < 0, 0.0011, 0.0)
    middle, half = np.interp(x, BROW[:, 0], BROW[:, 1]), np.interp(x, BROW[:, 0], BROW[:, 2])
    ends = ramp(BROW[0, 0] - 0.003, BROW[0, 0] + 0.004, x) * ramp(
        BROW[-1, 0] + 0.002, BROW[-1, 0] - 0.006, x
    )
    return ends * ramp(1.25, 0.55, np.abs(z - middle) / half) * (p[:, 1] > 0.12)


def lips(p):
    x, z = np.abs(p[:, 0]), p[:, 2]
    shape = np.hypot(x / LIPS, np.where(z > MOUTH, (z - MOUTH) / 0.0085, (z - MOUTH) / 0.0082))
    return ramp(1.06, 0.86, shape) * (p[:, 1] > 0.185)


def oily(p):
    """Where skin shines: his forehead, his nose, a little his chin and his cheekbones."""
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    nose = ramp(0.017, 0.006, x) * ramp(1.560, 1.570, z) * ramp(1.640, 1.625, z) * (y > 0.19)
    brow = ramp(0.050, 0.015, x) * ramp(1.640, 1.655, z) * ramp(1.715, 1.690, z) * (y > 0.13)
    chin = ramp(0.020, 0.006, x) * np.exp(-(((z - 1.508) / 0.010) ** 2)) * (y > 0.17)
    bone = np.exp(-(((x - 0.046) / 0.013) ** 2) - ((z - 1.598) / 0.009) ** 2) * (y > 0.15)
    return np.clip(nose + 0.75 * brow + 0.55 * chin + 0.45 * bone, 0, 1)


def red(p):
    """Where the blood is near: the tip of his nose and his cheeks. His ears, by their corners."""
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    nose = np.exp(-(((x) / 0.013) ** 2) - ((z - 1.574) / 0.011) ** 2) * (y > 0.20)
    cheek = np.exp(-(((x - 0.043) / 0.019) ** 2) - ((z - 1.580) / 0.015) ** 2) * (y > 0.13)
    return np.clip(0.9 * nose + 0.60 * cheek, 0, 1)


def hair(p):
    """Under his cap, before his ears and down to the nape, cut short."""
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    # Where it begins at the side of his face, by height: the sideboard, and the temple.
    front = np.interp(z, (1.580, 1.592, 1.640, 1.668, 1.700), (0.090, 0.112, 0.116, 0.142, 0.165))
    side = ramp(1.578, 1.590, z) * ramp(front + 0.004, front - 0.006, y) * (x > 0.045)
    # Behind the ear it goes lower.
    back = (
        ramp(1.522, 1.545, z + 0.20 * np.clip(0.055 - y, 0, 0.06))
        * ramp(0.070, 0.052, y)
        * ramp(1.508, 1.518, z)
    )
    top = ramp(1.690, 1.704, z + 0.35 * np.clip(0.08 - y, 0, 1))
    return np.clip(np.maximum(np.maximum(side, back), top), 0, 1)


def marks(p):
    """All of them, in the order `guard.glsl` has them."""
    return np.stack([beard(p), brows(p), lips(p), oily(p), red(p), hair(p)], 1)


def check():
    from guard_body import Body

    body = Body()
    skin = np.unique([c for f, part in zip(body.faces, body.parts) if part == 0 for c in f])
    face = body.points[skin]
    face = face[face[:, 2] > 1.44]
    found = marks(face)
    names = ("beard", "brows", "lips", "oily", "red", "hair")
    assert found.shape == (len(face), 6) and found.min() >= 0 and found.max() <= 1
    for name, one in zip(names, found.T):
        many = (one > 0.5).sum()
        assert many > 12, (name, many)
        print(
            f"{name}: {many} corners, from {face[one > 0.5].min(0).round(3)} to {face[one > 0.5].max(0).round(3)}"
        )
    # Nobody has a beard on the lips nor hair on the nose.
    assert (found[:, 0] * found[:, 2]).max() < 0.5 and found[face[:, 1] > 0.19, 5].max() < 0.2


if __name__ == "__main__":
    check()
