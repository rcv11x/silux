"""What waits under a sheet: on the balcony of the courtyard, for a room that isn't open yet,
and by the great machine. Each is made out by its shape, as anything under a sheet is: a
chair, a head on its column, two crates, a picture that leans on the wall, a globe, a table
with its lamp, a clock as tall as a man. What the sheet doesn't get to is there for real.

    python3 tools/museum/sheeted.py [NAME ...]      checks them

Only numbers, each round its own nought, with the wall behind it at y getting bigger.
"""

import math
import sys

import falls
import numpy as np
import plan
from heap import Heap

BAR, BOX, BALL = falls.bar, falls.box, falls.ball


def _legs(heap, half, high, wide=0.018):
    """Four turned legs, as far aside as `half` says."""
    for x in (-half[0], half[0]):
        for y in (-half[1], half[1]):
            leg = [(0.6, 0.0), (0.9, 0.03), (0.6, 0.08), (1.0, 0.30), (0.7, 0.36), (1.1, 0.80), (1.1, 1.0)]  # fmt: skip
            heap.turned("covered wood", (x, y, 0.0), [(r * wide, up * high) for r, up in leg])


def chair(heap):
    _legs(heap, (0.19, 0.19), 0.44)
    under = [BOX((-0.22, -0.22, 0.0), (0.22, 0.22, 0.47)), BOX((-0.215, 0.16, 0.0), (0.215, 0.215, 1.02), 0.018)]  # fmt: skip
    return under, (1.14, 1.10), (0.02, 0.06, 1.07), 0.16


def head(heap):
    """Somebody who did something, in plaster: nobody has said yet who."""
    heap.block("covered wood", (-0.19, -0.19, 0.0), (0.19, 0.19, 0.10), 0.006)
    heap.block("covered wood", (-0.15, -0.15, 0.10), (0.15, 0.15, 1.06), 0.004)
    under = [
        BOX((-0.17, -0.17, 0.0), (0.17, 0.17, 1.12)), BAR((-0.17, 0.0, 1.27), (0.17, 0.0, 1.27), 0.085),
        BOX((-0.17, -0.09, 0.9), (0.17, 0.09, 1.30), 0.04), BAR((0.0, 0.0, 1.3), (0.0, -0.01, 1.48), 0.065),
        BALL((0.0, -0.015, 1.585), 0.112), BALL((0.0, -0.115, 1.560), 0.030),
    ]  # fmt: skip
    return under, (1.30, 1.36), (-0.03, 0.02, 1.76), 0.62


def crates(heap):
    for (x, y, z), (w, d, h), turn in (((0.0, 0.0, 0.0), (0.92, 0.62, 0.50), 0.05), ((-0.10, 0.02, 0.50), (0.60, 0.50, 0.42), -0.22)):  # fmt: skip
        middle = (x, y)
        for k in range(4):
            foot = z + 0.012 + k * h / 4
            for side in (-1, 1):
                a = sorted((y + side * d / 2, y + side * (d / 2 - 0.018)))
                heap.block("covered wood", (x - w / 2, a[0], foot), (x + w / 2, a[1], foot + h / 4 - 0.010), 0.002, turn, middle)  # fmt: skip
                b = sorted((x + side * w / 2, x + side * (w / 2 - 0.018)))
                heap.block("covered wood", (b[0], y - d / 2 + 0.02, foot), (b[1], y + d / 2 - 0.02, foot + h / 4 - 0.010), 0.002, turn, middle)  # fmt: skip
    under = [
        BOX((-0.47, -0.32, 0.0), (0.47, 0.32, 0.51), 0.008, 0.05),
        BOX((-0.41, -0.24, 0.0), (0.21, 0.28, 0.94), 0.008, -0.22),
    ]
    return under, (1.62, 1.50), (-0.06, 0.02, 0.99), 0.30


def picture(heap):
    """Two of them, one before the other, on two blocks of wood."""
    for x in (-0.40, 0.40):
        heap.block("covered wood", (x - 0.05, -0.20, 0.0), (x + 0.05, 0.10, 0.06), 0.003)
    under = []
    for low, high, y, wide in ((0.06, 1.42, 0.02, 0.60), (0.06, 1.10, -0.07, 0.48)):
        # It leans: in slices, each a little further back.
        for z0, z1, x0, x1 in ((low, low + 0.09, -wide, wide), (high - 0.09, high - 0.01, -wide, wide), (low, high - 0.01, -wide, -wide + 0.08), (low, high - 0.01, wide - 0.08, wide), (low, high - 0.02, -wide + 0.07, wide - 0.07)):  # fmt: skip
            # The bars of its frame and, thinner and behind them, its canvas.
            thin = 0.012 if x1 - x0 < 2 * wide - 0.1 and z1 - z0 > 0.2 and x1 > 0 > x0 else 0.036
            lean = lambda z, off, y=y, low=low: y + 0.15 * (z - low) + off  # noqa: E731
            verts = [(x, lean(z, off), z) for z in (z0, z1) for x, off in ((x0, -thin), (x1, -thin), (x1, thin / 2), (x0, thin / 2))]  # fmt: skip
            faces = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 3, 2, 1), (4, 5, 6, 7)]  # fmt: skip
            heap.add("covered wood", verts, faces)
        for k in range(8):
            a, b = low + (high - low) * k / 8, low + (high - low) * (k + 1) / 8
            back = y + 0.15 * (b - low)
            under.append(BOX((-wide, back - 0.035, max(a - 0.3, 0.0)), (wide, back + 0.025, b), 0.014))  # fmt: skip
    return under, (2.05, 1.16), (0.05, 0.16, 1.47), 0.0


def globe(heap):
    heap.turned("covered wood", (0.0, 0.0, 0.0), [(0.21, 0.0), (0.22, 0.02), (0.18, 0.05), (0.05, 0.08), (0.035, 0.20), (0.06, 0.32), (0.035, 0.42), (0.05, 0.52), (0.0, 0.54)])  # fmt: skip
    under = [BALL((0.0, 0.0, 0.90), 0.33), BAR((0.0, 0.0, 0.0), (0.0, 0.0, 0.6), 0.05), BAR((-0.02, 0.0, 1.20), (-0.05, 0.0, 1.27), 0.028)]  # fmt: skip
    return under, (1.30, 1.26), (0.02, 0.01, 1.34), 0.9


def table(heap):
    """A table with a typewriter and the lamp whoever used it left bent over it."""
    _legs(heap, (0.42, 0.22), 0.72, 0.022)
    under = [
        BOX((-0.47, -0.27, 0.0), (0.47, 0.27, 0.755), 0.008), BOX((-0.30, -0.17, 0.5), (0.06, 0.16, 0.93), 0.03),
        BAR((-0.33, 0.06, 0.95), (0.09, 0.06, 0.95), 0.030), BAR((0.33, 0.14, 0.7), (0.30, 0.06, 1.20), 0.022),
        BAR((0.30, 0.06, 1.20), (0.14, -0.04, 1.26), 0.022), BAR((0.14, -0.04, 1.27), (0.10, -0.06, 1.19), 0.040, 0.085),
    ]  # fmt: skip
    return under, (1.66, 1.42), (0.02, 0.0, 1.34), -0.10


def clock(heap):
    """Taller than whoever winds it."""
    heap.block("covered wood", (-0.27, -0.17, 0.0), (0.27, 0.17, 0.09), 0.006)
    heap.block("covered wood", (-0.25, -0.155, 0.09), (0.25, 0.155, 0.46), 0.006)
    heap.block("covered wood", (-0.19, -0.125, 0.46), (0.19, 0.14, 1.36), 0.005)
    under = [
        BOX((-0.25, -0.155, 0.0), (0.25, 0.155, 0.47)), BOX((-0.19, -0.13, 0.0), (0.19, 0.14, 1.38)),
        BOX((-0.25, -0.17, 1.33), (0.25, 0.155, 1.80)), BOX((-0.12, -0.12, 1.5), (0.12, 0.12, 1.89), 0.05),
    ]  # fmt: skip
    return under, (1.78, 2.05), (0.04, 0.03, 1.95), 0.42


def machine(heap):
    """The one by the great machine, that waits for its room: a cabinet with something taller
    on one side of it, and a rope round all of it."""
    heap.block("covered wood", (-0.40, -0.30, 0.0), (0.40, 0.30, 0.07), 0.004)
    heap.block("covered wood", (-0.385, -0.285, 0.07), (0.385, 0.285, 1.19), 0.006)
    under = [
        BOX((-0.42, -0.32, 0.0), (0.42, 0.32, 1.22), 0.016), BOX((-0.40, -0.10, 0.9), (-0.06, 0.24, 1.50), 0.020),
        BAR((0.24, -0.14, 1.2), (0.24, -0.14, 1.32), 0.055),
    ]  # fmt: skip
    return under, (2.62, 2.44), (-0.04, 0.0, 1.56), 0.12


# What waits on the balcony: where, in the plan's metres, and how it is turned, with the wall
# behind it. None of it is where whoever goes up there walks: see `gallery.floors`.
WAITING = (
    ("clock", (15.1, 10.62), 180.0),
    ("table", (17.6, 10.66), 174.0),
    ("picture", (22.4, 10.60), 180.0),
    ("chair", (25.1, 10.70), 205.0),
    ("head", (12.56, 14.0), 90.0),
    ("head", (27.44, 13.6), -90.0),
    ("chair", (12.60, 16.1), 78.0),
    ("crates", (12.67, 18.3), 90.0),
    ("globe", (27.40, 11.9), -90.0),
    ("chair", (20.0, 10.68), 172.0),
)
EVERY = {
    "chair": chair, "head": head, "crates": crates, "picture": picture, "globe": globe,
    "table": table, "clock": clock, "machine": machine,
}  # fmt: skip


def put(heap, name, seed=1, mat="sheet", each=0.026, times=2, tied=None):
    """One of them, with its sheet. `each`, how far apart its threads are as it falls."""
    under, size, middle, turn = EVERY[name](heap)
    net = falls.fallen(under, size, middle, turn, each, seed, tied=tied)
    falls.lay(heap, mat, net, times=times)
    return net


def check(names):
    """The sheet is on what there is under it and doesn't go through; what isn't covered
    stands on the floor."""
    for name in names:
        heap = Heap()
        net = put(heap, name, each=0.040)
        under, *_ = EVERY[name](Heap())
        inside = min(float(np.quantile(out(net)[0], 0.002)) for out in under)
        assert inside > -0.03, f"{name}: the sheet is {-inside:.3f} m inside"
        tall = net[..., 2].max()
        wide = np.ptp(net[..., 0]), np.ptp(net[..., 1])
        assert 0.85 < tall < 2.0 and max(wide) < 3.2, (name, tall, wide)
        for which, (x, y), turn in WAITING:
            if which != name:
                continue
            # Each on the balcony, between its wall and its railing, and not in either.
            c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
            px, py = x + net[..., 0] * c - net[..., 1] * s, y + net[..., 0] * s + net[..., 1] * c
            half, (a, b, d, e, _up) = plan.THICK / 2, plan.BALCONY
            left, bottom, right, top, _high = plan.ROOMS["courtyard"]
            out = max(left + half - px.min(), bottom + half - py.min(), px.max() - right + half, py.max() - top + half)  # fmt: skip
            over = min(px.max() - a, py.max() - b, d - px.min(), e - py.min())
            print(f"  at {x}, {y}: {-out:.2f} m from the wall and {-over:.2f} from the railing")
            assert out < 0.0 and over < 0.0, (name, x, y)
        print(
            f"{name}: {heap.triangles()} triangles, {wide[0]:.2f} by {wide[1]:.2f} by {tall:.2f} m"
        )


if __name__ == "__main__":
    check(sys.argv[1:] or EVERY)
