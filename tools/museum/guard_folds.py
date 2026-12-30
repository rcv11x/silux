"""The folds of the guard's coat, put where a tailor would look for them: at the bend of an arm,
tight inside and opening like a fan to where the elbow pulls; under the arms; where the belt
gathers it, over and under; and down its skirt. The cloth that `guard_coat.py` cuts and lets
settle is even but for its broad shape: thick wool folds in few places, and always the same.
No Blender.

    python3 tools/museum/guard_folds.py      checks it
"""

import numpy as np
from guard_cloth import finer, normals, triangles
from guard_coat import ALONG, BELT, HEM, ROUND, Coat, ramp
from guard_stance import unit


def ridge(far, wide):
    """Across a fold: its top is round and it lies down slowly at both sides."""
    return np.exp(-((far / wide) ** 2))


def of_a_sleeve(cloth, arm, side):
    """How far out each corner of the finer sleeve goes, in metres."""
    shoulder, elbow, wrist = arm
    out = -1 if side == "L" else 1
    ring = cloth.points.reshape(ALONG + 1, ROUND, 3)
    middle = ring.mean(1)
    off = ring - middle[:, None]
    off = (off / np.linalg.norm(off, axis=2, keepdims=True)).reshape(-1, 3)
    upper, fore = unit(elbow - shoulder), unit(wrist - elbow)
    bent = np.arccos(np.clip(upper @ fore, -1, 1))
    # Out of the point of the elbow, across that, and to his side.
    point = unit(upper - fore)
    across = unit(np.cross(upper, point))
    share = np.repeat(np.arange(ALONG + 1) / ALONG, ROUND)
    told = np.stack([share, off @ point, off @ across], 1)
    more = np.stack([off @ np.array([-out, 0.0, 0.0]), off[:, 2], share], 1)
    told, more = finer(told, cloth.faces)[0], finer(more, cloth.faces)[0]
    share, outer, aside = told.T
    to_him = more[:, 0]
    long = np.linalg.norm(np.diff(middle, axis=0), axis=1).sum()
    gone = np.linalg.norm(middle - elbow, axis=1).argmin() / ALONG
    d = (share - gone) * long
    # Round it from the inside of the bend: nought there, and half a turn at the elbow.
    turn = np.arctan2(aside, -outer)
    fan, tight = np.abs(np.sin(turn / 2)), np.clip(bent / np.radians(85), 0, 1)
    rng = np.random.default_rng(31 if out < 0 else 32)
    high = np.zeros(len(share))
    # The bend: each fold begins inside of it and climbs to one side or the other of the elbow.
    for k, (at, much) in enumerate(((-2.0, 0.55), (-1.0, 0.9), (0.0, 1.0), (1.0, 0.95), (2.0, 0.6))):  # fmt: skip
        line = (
            at * (0.0135 + 0.034 * fan) + (-1) ** k * 0.007 * np.sin(turn) + rng.normal(0, 0.0015)
        )
        fades = ramp(0.93, 0.35, fan) * (1 - 0.25 * ramp(0.30, 0.0, fan))
        high += 0.0078 * much * tight * fades * ridge(d - line, 0.0052 + 0.0070 * fan)
    # And the cloth that is left over there swells a little between them.
    high += 0.0040 * tight * ramp(0.75, 0.2, fan) * ridge(d, 0.050)
    # An arm that hangs only turns in the sleeve: long soft folds that wind down it.
    hangs = 1 - ramp(0.35, 0.95, tight)
    winds = turn + 2 * np.pi * share * 1.15 * out
    window = ramp(0.20, 0.34, share) * ramp(0.86, 0.70, share)
    high += hangs * window * (0.0072 * ridge(np.sin((winds + 0.4) / 2), 0.20) + 0.0056 * ridge(np.sin((winds + 2.7) / 2), 0.16))  # fmt: skip
    high += hangs * 0.0068 * ramp(0.9, 0.2, fan) * (ridge(d + 0.018, 0.010) + 0.8 * ridge(d - 0.020 - 0.012 * np.sin(turn), 0.011))  # fmt: skip
    # Under the arm it is pushed together, in lines that fall away from the seam.
    inside = ramp(0.05, 0.75, to_him)
    for at, much in ((0.105, 1.0), (0.165, 0.8), (0.225, 0.5)):
        line = at + 0.055 * (1 - to_him)
        high += 0.0062 * much * inside * ridge(share - line, 0.017)
    # And it stands on the cuff.
    for at, much, phase in ((0.745, 0.7, 0.3), (0.795, 1.0, 2.2)):
        line = at + 0.012 * np.sin(turn + phase)
        high += 0.0042 * much * (0.55 + 0.45 * np.sin(turn * 1.0 + phase * 2)) * ridge(share - line, 0.013)  # fmt: skip
    # What is sewn and what is in the cuff stays as it is; but at its head a sleeve is always a
    # little fuller than its hole, and covers the edge of it.
    return high * ramp(0.030, 0.085, share) * ramp(0.865, 0.825, share) + 0.0048 * ridge(share - 0.045, 0.040)  # fmt: skip


def between(p, a, b):
    """How far each place is from the way from one to the other, and how far along it."""
    a, b = np.array(a, float), np.array(b, float)
    along = b - a
    share = np.clip((p - a) @ along / (along @ along), 0, 1)
    return np.linalg.norm(p - a - share[:, None] * along, axis=1), share


def of_the_body(points):
    """The same, of the body of it."""
    x, y, z = points.T
    turn, over = np.arctan2(y - 0.040, x), z - BELT
    high = np.zeros(len(points))
    # The belt gathers it: it swells over it and goes in as short folds, none like the next.
    wave = np.cos(turn * 11 + 1.7 * np.sin(turn * 3 + 0.5) + 0.8 * np.sin(turn * 5))
    folds = 0.5 + 0.5 * wave
    lots = 0.62 + 0.38 * np.sin(turn * 2 + 1.1)
    leaves = ramp(0.010, 0.024, np.abs(over))
    high += leaves * np.where(over > 0, 0.0052 * ridge(over - 0.040, 0.030) + 0.0068 * lots * folds**1.6 * np.exp(-np.maximum(over, 0) / 0.055), 0)  # fmt: skip
    wave = np.cos(turn * 11 + 1.7 * np.sin(turn * 3 + 0.5) + 0.8 * np.sin(turn * 5) + 0.5)
    down = np.clip(-over / (BELT - HEM), 0, 1.2)
    high += leaves * np.where(over < 0, 0.0052 * lots * (0.5 + 0.5 * wave) ** 1.6 * np.exp(np.minimum(over, 0) / 0.075), 0)  # fmt: skip
    # And the skirt falls in few, deeper the lower.
    falls = np.sin(turn * 8 + 1.7 * np.sin(turn * 2 + 0.6) + 0.4)
    high += 0.0095 * np.clip(falls, -0.4, 1) * down**0.8
    before = ramp(-0.02, 0.06, y - 0.03)
    for out in (-1, 1):
        # From where it shuts to under each arm it pulls; and beside the arm it folds upright.
        for a, b, much, wide in (
            ((0.045, 1.085), (0.150, 1.235), 0.0040, 0.0095),
            ((0.060, 1.130), (0.158, 1.262), 0.0034, 0.0090),
            ((0.156, 1.105), (0.150, 1.285), 0.0062, 0.0110),
        ):
            far, share = between(np.stack([x * out, z], 1), a, b)
            high += before * much * ridge(far, wide) * np.sin(np.pi * np.clip(0.10 + 0.90 * share, 0, 1)) ** 0.7  # fmt: skip
        # Behind, two that fall from his shoulder blades to the belt.
        for a, b, much, wide in (
            ((0.115, 1.330), (0.085, 1.075), 0.0060, 0.0130),
            ((0.150, 1.260), (0.135, 1.080), 0.0052, 0.0110),
        ):
            far, share = between(np.stack([x * out, z], 1), a, b)
            high += (1 - before) * much * ridge(far, wide) * np.sin(np.pi * np.clip(0.06 + 0.94 * share, 0, 1)) ** 0.6  # fmt: skip
    # The collar, the shoulders and its hem keep their shape.
    return high * ramp(1.395, 1.340, z) * ramp(HEM - 0.002, HEM + 0.020, z)


def fold(coat):
    """Puts them on: what each piece is once finer, with its folds."""
    for name, cloth in (("body", coat.body), *coat.sleeves.items()):
        cloth.fallen = None
        points, faces = cloth.fine(1)
        high = of_the_body(points) if name == "body" else of_a_sleeve(cloth, coat.arms[name], name)
        out = normals(points, triangles(faces))
        # Along which way is out is told by what is broad, or folds would lean on each other.
        cloth.fallen = points + out * high[:, None]
    return coat


def check():
    coat = fold(Coat(steps=20))
    for name, cloth in (("body", coat.body), *coat.sleeves.items()):
        flat = finer(cloth.points, cloth.faces)[0]
        high = np.linalg.norm(cloth.fallen - flat, axis=1)
        assert np.isfinite(cloth.fallen).all() and 0.004 < high.max() < 0.022, (name, high.max())
        print(
            f"{name}: folds of up to {high.max() * 1000:.0f} mm, {high.mean() * 1000:.1f} on average"
        )


if __name__ == "__main__":
    check()
