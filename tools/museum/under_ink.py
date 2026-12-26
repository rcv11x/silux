"""The light of a sheet of paper, without the shade of what is printed on it: the ink
is a leaf of its own a hair above, and the corners of the paper under it are black.
Between a black corner and a lit one, the page had a stain round each headline.

    ../museo/blender/blender-5.2.6-linux-x64/5.2/python/bin/python3.13 \\
        tools/museum/under_ink.py      checks it
"""

import numpy as np

# How far it looks for how light the page is there, and how far each corner takes
# its light from, in metres.
AROUND = 0.04
BESIDE = 0.010
# Darker than this, a corner has something on top.
DARK = 0.2


def _apart(some, all_of_them):
    """How far each of some is from every other, seen from above and squared."""
    return ((some[:, None] - all_of_them[None]) ** 2).sum(axis=2)


def lit(points, light):
    """Which corners have nothing on top: nearly as light as the lightest round them."""
    much = light.sum(axis=1)
    level = np.zeros(len(points))
    for first in range(0, len(points), 500):
        near = _apart(points[first : first + 500], points) < AROUND**2
        for corner, beside in enumerate(near, first):
            others = much[beside & (much > DARK)]
            level[corner] = np.percentile(others, 80) if len(others) else np.inf
    return (much > 0.7 * level) & (much < 1.5 * level)


def cleared(points, normals, steady, later):
    """Both lights of a page, each corner that looks up with that of the lit ones
    beside it. A page with hardly any stays as it is."""
    up = np.flatnonzero(normals[:, 2] > 0.8)
    flat = points[up, :2].astype(np.float64)
    good = lit(flat, steady[up].astype(np.float64))
    if good.sum() < 24:
        return steady, later
    made = [steady.copy(), later.copy()]
    for first in range(0, len(up), 500):
        some = up[first : first + 500]
        far = _apart(points[some, :2].astype(np.float64), flat[good])
        # Wider where there is none near, as in the middle of a photograph.
        wide = np.maximum(np.partition(far, 12, axis=1)[:, 12], BESIDE**2)[:, None]
        weight = np.exp(-far / (2 * wide))
        weight /= weight.sum(axis=1, keepdims=True)
        for new, old in zip(made, (steady, later), strict=True):
            new[some] = weight @ old[up][good]
    return made


def _check():
    """A page under a lamp, with a band of ink and a photograph on it."""
    across, along = np.meshgrid(np.linspace(0, 0.30, 31), np.linspace(0, 0.20, 21))
    points = np.stack([across.ravel(), along.ravel(), np.zeros(across.size)], axis=1)
    lamp = 3.0 / (1 + (points[:, 0] / 0.3) ** 2 + (points[:, 1] / 0.3) ** 2)
    page = np.stack([lamp * 0.5, lamp * 0.3, lamp * 0.2], axis=1)
    band = (points[:, 1] > 0.15) & (points[:, 1] < 0.18)
    photograph = (points[:, 0] < 0.10) & (points[:, 1] > 0.04) & (points[:, 1] < 0.11)
    printed = np.where((band | photograph)[:, None], page * 0.01, page).astype(np.float32)
    # The back of the page looks down, and is as dark as it was.
    points, normals = np.tile(points, (2, 1)), np.zeros((2 * len(page), 3))
    normals[: len(page), 2], normals[len(page) :, 2] = 1, -1
    steady = np.concatenate([printed, printed * 0])
    made, later = cleared(points, normals, steady, steady * 0.1)

    def off(light):
        return np.abs(light[: len(page)].sum(axis=1) / page.sum(axis=1) - 1).max()

    assert off(steady) > 0.9, "the page it is tried on has no stain"
    # The middle of the photograph is a guess, from three centimetres away.
    assert off(made) < 0.2, f"a stain is left: {off(made):.2f} off"
    assert not made[len(page) :].any(), "its back is lit"
    assert np.allclose(later, made * 0.1, atol=1e-4), "what is lit later went another way"
    dark = steady * 0
    assert cleared(points, normals, dark, dark)[0] is dark, "a page in the dark was touched"
    print("no shade is left on a page under its ink")


if __name__ == "__main__":
    _check()
