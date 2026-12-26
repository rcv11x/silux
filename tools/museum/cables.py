"""The cables that come down from the balcony to the last valve: where each goes. Only sums,
no Blender.

    ../museo/blender/blender-5.2.6-linux-x64/5.2/python/bin/python3.13 \\
        tools/museum/cables.py     checks that none crosses what is to be seen, that one can
                                   walk under them, and that the engine has the same one
"""

import math
import pathlib
import re

import numpy as np
import plan

# Where each leaves the balcony, in degrees from the middle of the fountain, and how much it
# hangs, in metres. The sparks run along the second, that `ending.rs` has too.
CABLES = ((28, 0.95), (13, 1.05), (240, 0.80), (194, 1.08), (358, 1.12))
# How far from the middle its end is, and how far under the slab the valve stands on.
END, UNDER = 0.90, 0.15
# What has to be seen on the wall in front of the door: from where to where along it, and
# how high (`details.years`).
YEARS = {"1975": (15.15, 16.45), "1991": (21.80, 23.10), "1997": (23.55, 24.85)}
YEARS_HIGH, YEARS_WALL = (2.00, 2.65), 10.15
# From where: on coming in, and going round the fountain at the end.
FROM_THE_DOOR = ((20.35, 25.62, 1.62), (20.20, 26.30, 1.62), (19.90, 25.40, 1.62))
AT_THE_END = (
    (21.50, 13.97, 1.62),
    (22.92, 14.90, 1.62),
    (23.80, 16.06, 1.60),
    (24.17, 16.94, 1.60),
)
# Nobody touches one with the head.
OVER_ONE = 2.12


def cable(degrees, hangs, parts=16):
    """Its places, from the rail of the balcony to its terminal, in the plan's metres."""
    x, y = plan.LAST_CASE
    left, bottom, right, top, up = plan.BALCONY
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    far = min(((right if c > 0 else left) - x) / c, ((top if s > 0 else bottom) - y) / s)
    rail = np.array((x + far * c, y + far * s, up + 1.12))
    end = np.array((x + END * c, y + END * s, plan.LAST_CASE_FOOT - UNDER))
    share = np.linspace(0, 1, parts)[:, None]
    return rail * (1 - share) + end * share - np.array((0, 0, hangs)) * 4 * share * (1 - share)


def _seen(eye, places):
    """Where each is in a picture taken from there towards the valve."""
    eye = np.array(eye)
    ahead = np.array((*plan.LAST_CASE, 2.1)) - eye
    ahead /= np.linalg.norm(ahead)
    aside = np.cross(ahead, (0, 0, 1))
    aside /= np.linalg.norm(aside)
    way = np.asarray(places) - eye
    deep = way @ ahead
    before = deep > 0.15
    return np.column_stack([way @ aside, way @ np.cross(aside, ahead)])[before] / deep[before, None]


def _crosses(eye, line, thing, spare):
    """Whether it goes before the box that thing takes up in the picture."""
    line, thing = _seen(eye, line), _seen(eye, thing)
    low, high = thing.min(axis=0) - spare, thing.max(axis=0) + spare
    return bool(((line > low) & (line < high)).all(axis=1).any())


def wrong(degrees, hangs):
    """What is wrong with that one, if anything."""
    line, found = cable(degrees, hangs, 240), []
    x, y = plan.LAST_CASE
    low, high = plan.LAST_CASE_FOOT + 0.09, plan.LAST_CASE_FOOT + plan.LAST_CASE_TALL
    turns = np.linspace(0, 2 * math.pi, 13)
    glass = [
        (x + 0.72 * math.cos(a), y + 0.72 * math.sin(a), z) for a in turns for z in (low, high)
    ]
    for eye in FROM_THE_DOOR:
        for year, (first, last) in YEARS.items():
            sign = [(px, YEARS_WALL, z) for px in (first, last) for z in YEARS_HIGH]
            if _crosses(eye, line, sign, 0.010):
                found.append(f"crosses {year}")
    if any(_crosses(eye, line, glass, 0.0) for eye in (*FROM_THE_DOOR, *AT_THE_END)):
        found.append("crosses the valve")
    away = np.hypot(line[:, 0] - x, line[:, 1] - y)
    if line[away > plan.RIM + 0.10, 2].min() < OVER_ONE:
        found.append("one bumps into it")
    return found


def check():
    for degrees, hangs in CABLES:
        assert not wrong(degrees, hangs), (degrees, wrong(degrees, hangs))
    # The ones there were at first, that crossed two of the years.
    assert "crosses 1997" in wrong(15, 0.68) and "crosses 1975" in wrong(205, 0.74)
    # And the one of the engine is the one that is made.
    engine = pathlib.Path(__file__).parents[2] / "native/silux_gpu/src/ending.rs"
    text = engine.read_text(encoding="utf-8")
    ends = re.search(r"const CABLE: \[Vec3; 2\] = \[(.*?)\];", text, re.DOTALL).group(1)
    told = np.array([float(n) for n in re.findall(r"-?\d+\.\d+", ends)]).reshape(2, 3)
    hangs = float(re.search(r"const HANGS: f32 = ([\d.]+);", text).group(1))
    ours = cable(*CABLES[1], parts=2) - np.array((*plan.FIRST_CASE, 0.0))
    assert np.abs(told - ours).max() < 0.002 and hangs == CABLES[1][1], (told, ours, hangs)
    print(f"{len(CABLES)} cables, and nothing behind them that is to be seen")


if __name__ == "__main__":
    check()
