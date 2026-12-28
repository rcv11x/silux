"""What there is under the sheets of the balcony, made for real, and none of them quite covered:
a clockwork writer whose hand has been left out, a drum plotter with its drawing half done,
and a machine to play with of which only the stick is seen.

    python3 tools/museum/covered.py     checks them

Only numbers, each round its own nought, looking towards y getting smaller.
"""

import math

import falls
import logo
import numpy as np
from heap import Heap, back_to_back, bent
from pieces.hand import Hand, written

TURN = 2 * math.pi
# What the automaton knows how to write and how, his spring ran out in the middle of the last
# word; and how the plotter does.
WROTE = ("Sé escribir,", "pero no leer.", "Cuarenta levas", "me mueven la mano.", "Por favor, dame cue")  # fmt: skip
HIS = Hand(0.0106, 0.32, 1.0, joined=True, shakes=0.012, pen=0.00062)
DRAWN = Hand(0.0070, 0.0, 0.95, 0.10, False, 0.0)


def _close(points, each=1.0):
    """The same line, with no two points further apart than that."""
    found = [points[0]]
    for one, other in zip(points, points[1:]):
        if math.dist(one, other) < 1e-6:
            continue
        many = max(math.ceil(math.dist(one, other) / each), 1)
        found += [tuple(p + (q - p) * k / many for p, q in zip(one, other)) for k in range(1, many + 1)]  # fmt: skip
    return found


def _inked(heap, mat, line, pen, steps):
    """A stroke on the paper; and where the pen only touches it, the drop that it leaves."""
    one, other = np.array(line[0]), np.array(line[-1])
    far = math.dist(one, other)
    if far > 2 * pen:
        heap.pipe(mat, line, pen, steps)
        return
    middle, way = (one + other) / 2, (other - one) / far * pen
    heap.pipe(mat, [middle - way, middle + way], 1.25 * pen, steps + 3, shut=True)


def gear(heap, mat, at, r, teeth, thick, axis="y", turn=0.0):
    """A wheel with its teeth, its rim and four arms."""
    x, y, z = at
    ring = []
    for k in range(teeth):
        for part, out in ((0.0, 0.0), (0.22, 1.0), (0.50, 1.0), (0.72, 0.0)):
            ring.append((TURN * (k + part) / teeth + turn, r + out * r * 0.075))

    def place(rad, a, w):
        c, s = rad * math.cos(a), rad * math.sin(a)
        return {"y": (x + c, y + w, z + s), "x": (x + w, y + c, z + s), "z": (x + c, y + s, z + w)}[axis]  # fmt: skip

    many = len(ring)
    flip = axis == "y"
    outer = [[place(rad, a, w) for a, rad in [*ring, ring[0]]] for w in (-thick / 2, thick / 2)]
    heap.sheet(mat, outer, turned=flip)
    for w, other in ((thick / 2, flip), (-thick / 2, not flip)):
        inner = [place(r * 0.80, a, w) for a, _r in [*ring, ring[0]]]
        rim = [place(rad, a, w) for a, rad in [*ring, ring[0]]]
        heap.sheet(mat, [rim, inner], turned=other)
        hub = [place(r * 0.20, TURN * k / 24, w) for k in range(25)]
        core = [place(0.0, 0, w)] * 25
        heap.sheet(mat, [hub, core], turned=other)
    heap.sheet(mat, [[place(r * 0.80, a, w) for a, _r in [*ring, ring[0]]] for w in (thick / 2, -thick / 2)], turned=flip)  # fmt: skip
    for k in range(4):
        a = TURN * k / 4 + turn
        heap.pipe(mat, [place(r * 0.16, a, 0), place(r * 0.82, a, 0)], thick * 0.45, 6)
    return many


def writer(heap):
    """The automaton: a child of wood and brass at his desk. The sheet is still over his
    head, and has slipped off the hand that writes and off his open back, where his cams are."""
    # The desk: four turned legs, a sloping top and a sheet of paper with a line begun.
    for x in (-0.33, 0.33):
        for y in (-0.52, -0.16):
            leg = [(0.018, 0.0), (0.026, 0.02), (0.018, 0.05), (0.024, 0.20), (0.016, 0.24), (0.022, 0.42), (0.030, 0.46), (0.030, 0.52)]  # fmt: skip
            heap.turned("cover walnut", (x, y, 0.0), leg, 18)
    # Boards, with their grain along them.
    heap.block("cover plank", (-0.38, -0.56, 0.52), (0.38, -0.12, 0.60), 0.006)
    slope = lambda y: 0.622 + (y + 0.56) * 0.16  # noqa: E731
    heap.add("cover plank", [(-0.40, -0.58, 0.600), (0.40, -0.58, 0.600), (0.40, -0.10, 0.600), (-0.40, -0.10, 0.600), (-0.40, -0.58, slope(-0.58)), (0.40, -0.58, slope(-0.58)), (0.40, -0.10, slope(-0.10)), (-0.40, -0.10, slope(-0.10))], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)])  # fmt: skip
    on = lambda x, y, up=0.0: (x, y, slope(y) + up)  # noqa: E731
    heap.add("cover leather", [on(-0.33, -0.53, 0.0008), on(0.33, -0.53, 0.0008), on(0.33, -0.16, 0.0008), on(-0.33, -0.16, 0.0008)], [(0, 1, 2, 3)])  # fmt: skip
    heap.add("cover paper", [on(-0.10, -0.50, 0.0016), on(0.15, -0.49, 0.0016), on(0.14, -0.20, 0.0016), on(-0.11, -0.21, 0.0016)], [(0, 1, 2, 3)])  # fmt: skip
    # What he had written, for whoever stands before his desk to read it, up to where his
    # spring ran out.
    for row, words in enumerate(WROTE):
        x, y = -0.088, -0.240 - row * 0.036
        for stroke in written(words, HIS):
            line = [on(x + p, y + q, 0.0021) for p, q in bent(stroke)]
            _inked(heap, "cover ink", line, HIS.pen, 5)
            tip = line[-1]
    # An inkwell and the stool he sits on.
    heap.turned("cover brass", (0.27, -0.24, slope(-0.24)), [(0.030, 0.0), (0.034, 0.004), (0.034, 0.020), (0.022, 0.036), (0.014, 0.040), (0.014, 0.046), (0.010, 0.046), (0.010, 0.020), (0.0, 0.020)], 24)  # fmt: skip
    heap.turned("cover walnut", (0.0, 0.16, 0.0), [(0.17, 0.0), (0.17, 0.02), (0.07, 0.05), (0.045, 0.12), (0.055, 0.26), (0.16, 0.345), (0.19, 0.36), (0.19, 0.385), (0.0, 0.390)], 32)  # fmt: skip
    # His legs in breeches, his jacket, and the head that is only a shape under the sheet.
    for side in (-1, 1):
        heap.pipe("cover velvet", [(side * 0.075, 0.12, 0.43), (side * 0.085, -0.06, 0.435), (side * 0.085, -0.13, 0.36), (side * 0.085, -0.14, 0.22)], [0.066, 0.060, 0.052, 0.040], 16)  # fmt: skip
        heap.pipe("cover linen", [(side * 0.085, -0.14, 0.23), (side * 0.085, -0.135, 0.07)], [0.033, 0.027], 14)  # fmt: skip
        heap.block("cover leather", (side * 0.085 - 0.030, -0.22, 0.0), (side * 0.085 + 0.030, -0.10, 0.058), 0.014)  # fmt: skip
        heap.block("cover brass", (side * 0.085 - 0.018, -0.215, 0.050), (side * 0.085 + 0.018, -0.190, 0.064), 0.003)  # fmt: skip
    # Open at his back, for whoever has to set him.
    many, grid = 40, []
    for z, wide, deep in ((0.40, 0.135, 0.105), (0.50, 0.130, 0.100), (0.62, 0.140, 0.103), (0.74, 0.158, 0.104), (0.82, 0.150, 0.092), (0.865, 0.090, 0.068), (0.885, 0.050, 0.050)):  # fmt: skip
        row = []
        for k in range(many + 1):
            a = -math.pi / 2 - 2.15 + 4.30 * k / many
            row.append((wide * math.cos(a), 0.14 + deep * math.sin(a), z))
        grid.append(row)
    heap.cloth("cover velvet", grid, "cover lining", 0.0012)
    for k in range(6):
        z = 0.47 + k * 0.062
        heap.turned("cover brass", (0.012, 0.14 - 0.106, z), [(0.0085, 0.0), (0.0070, 0.004), (0.0, 0.006)], 14, "-y")  # fmt: skip
    heap.turned("cover porcelain", (0.0, 0.13, 0.87), [(0.036, 0.0), (0.036, 0.05), (0.060, 0.075), (0.088, 0.125), (0.092, 0.175), (0.076, 0.225), (0.040, 0.252), (0.0, 0.260)], 28)  # fmt: skip
    self_arms(heap, on, np.array(tip))
    cams(heap)
    # The sheet: over his head and shoulders, and slipped to the side of the hand that rests.
    under = [
        falls.ball((0.0, 0.13, 1.032), 0.104), falls.ball((0.0, 0.085, 1.000), 0.075),
        falls.bar((-0.155, 0.135, 0.815), (0.155, 0.135, 0.815), 0.060), falls.bar((0.0, 0.13, 0.80), (0.0, 0.13, 0.96), 0.055),
        falls.box((-0.165, 0.03, 0.30), (0.165, 0.245, 0.82), 0.05), falls.box((-0.40, -0.58, 0.0), (0.40, -0.10, 0.695), 0.01),
        falls.bar((-0.19, 0.13, 0.80), (-0.235, -0.06, 0.715), 0.052), falls.bar((0.19, 0.13, 0.80), (0.235, -0.06, 0.715), 0.052),
    ]  # fmt: skip
    net = falls.fallen(under, (1.02, 0.90), (-0.050, 0.150, 1.17), 0.10, each=0.020, seed=3)
    falls.lay(heap, "cover sheet", net)


def self_arms(heap, on, tip):
    """One rests on the paper; the one that writes is out of its sleeve, all brass from the
    elbow down, with the `tip` of its quill where the line was left."""
    heap.pipe("cover velvet", [(-0.150, 0.10, 0.80), (-0.215, 0.00, 0.70), (-0.200, -0.14, 0.685)], [0.050, 0.046, 0.040], 16)  # fmt: skip
    heap.pipe("cover linen", [(-0.200, -0.14, 0.685), (-0.192, -0.185, 0.690)], [0.044, 0.047], 16)
    x, y, z = on(-0.165, -0.27, 0.016)
    heap.pipe("cover porcelain", [(-0.192, -0.18, 0.692), (-0.180, -0.225, z + 0.012), (x, y, z)], [0.021, 0.024, 0.016], 12)  # fmt: skip
    for k in range(4):
        out = -0.026 + k * 0.0135
        heap.pipe("cover porcelain", [(x + out * 0.8, y + 0.012, z), (x + out + 0.010, y - 0.026, z + 0.004), (x + out + 0.016, y - 0.052, z - 0.008)], [0.0070, 0.0062, 0.0045], 8, shut=True)  # fmt: skip
    # The right arm.
    elbow = np.array((0.235, 0.015, 0.700))
    heap.pipe("cover velvet", [(0.150, 0.10, 0.80), (0.205, 0.05, 0.735), tuple(elbow)], [0.050, 0.046, 0.043], 16)  # fmt: skip
    # As far from it as a hand is, up and towards its elbow.
    wrist = tip + np.array((0.092, 0.112, 0.082))
    way = (wrist - elbow) / np.linalg.norm(wrist - elbow)
    side = np.cross(way, (0, 0, 1))
    side /= np.linalg.norm(side)
    for off, up in ((-0.013, 0.0), (0.013, 0.0), (0.0, 0.016)):
        shift = side * off + np.array((0, 0, up))
        heap.pipe("cover brass", [elbow + shift, wrist + shift * 0.7], 0.0042, 8)
    for share, r in ((0.02, 0.030), (0.36, 0.022), (0.70, 0.020), (1.0, 0.021)):
        middle = elbow + (wrist - elbow) * share
        heap.pipe("cover brass", [middle - way * 0.005, middle + way * 0.005], r, 18, shut=True)
    heap.pipe("cover steel", [elbow + way * 0.02 + side * 0.02, elbow + (wrist - elbow) * 0.55 + side * 0.017], 0.0052, 8)  # fmt: skip
    # The hand that writes: palm, thumb and fingers of brass on their pins.
    palm = wrist + np.array((-0.038, -0.030, -0.012))
    heap.pipe("cover brass", [wrist, palm], [0.017, 0.020], 12, shut=True)
    grip = tip + (palm - tip) * 0.42 + np.array((0.0, 0.0, 0.010))
    for k in range(4):
        off = side * (k - 1.5) * 0.0105
        knee = palm + (grip - palm) * 0.45 + off + np.array((0, 0, 0.016 - k * 0.004))
        heap.pipe("cover brass", [palm + off, knee, grip + off * 0.35], [0.0062, 0.0056, 0.0046], 8, shut=True)  # fmt: skip
        heap.pipe("cover steel", [knee - side * 0.007, knee + side * 0.007], 0.0028, 8, shut=True)
    # The quill.
    end = tip + (grip - tip) * 3.3 + np.array((0.05, 0.02, 0.05))
    line = [tip, grip, tip + (end - tip) * 0.6 + np.array((0, 0, 0.012)), end]
    heap.pipe("cover quill", line, [0.0006, 0.0019, 0.0017, 0.0008], 8)
    vane = []
    spine = (end - grip) / np.linalg.norm(end - grip)
    flat = np.cross(spine, side)
    for t in np.linspace(0, 1, 15):
        wide = 0.021 * math.sin(math.pi * min(t * 1.05 + 0.04, 1.0)) ** 0.6
        here = grip + (end - grip) * (0.35 + 0.65 * t) + np.array((0, 0, 0.010 * math.sin(math.pi * t)))  # fmt: skip
        vane.append([here + flat * wide * w - spine * abs(w) * 0.016 for w in (-1, -0.5, 0, 0.5, 1)])  # fmt: skip
    heap.cloth("cover quill", vane)


def cams(heap):
    """What he knows how to write: forty discs of brass on one shaft, each with its own edge,
    the fingers that read them, and the clockwork that turns them."""
    x, y = 0.0, 0.155
    rng = np.random.default_rng(1774)
    heap.pipe("cover steel", [(x, y, 0.42), (x, y, 0.83)], 0.0060, 12)
    for k in range(40):
        z, phase = 0.485 + k * 0.0072, rng.uniform(0, TURN, 4)
        much = rng.uniform(0.1, 1.0, 4)
        ring = []
        for n in range(73):
            a = TURN * n / 72
            r = 0.050 + 0.0035 * sum(m * math.sin((i + 2) * a + p) for i, (m, p) in enumerate(zip(much, phase)))  # fmt: skip
            ring.append((x + r * math.cos(a), y + r * math.sin(a)))
        low, high = z, z + 0.0046
        heap.sheet("cover brass", [[(*p, low) for p in ring], [(*p, high) for p in ring]])
        heap.sheet("cover brass", [[(*p, high) for p in ring], [(x, y, high)] * 73])
        heap.sheet("cover brass", [[(*p, low) for p in ring], [(x, y, low)] * 73], turned=True)
    for side in (-1, 1):
        heap.pipe("cover steel", [(side * 0.082, y + 0.02, 0.45), (side * 0.082, y + 0.02, 0.80)], 0.0042, 10)  # fmt: skip
        for k in range(3):
            z = 0.535 + k * 0.09 + (0.02 if side > 0 else 0.0)
            heap.pipe("cover steel", [(side * 0.082, y + 0.02, z), (side * 0.066, y + 0.012, z + 0.001), (side * 0.0545, y + 0.004, z)], [0.0046, 0.0034, 0.0022], 8, shut=True)  # fmt: skip
    gear(heap, "cover brass", (x, y, 0.462), 0.064, 48, 0.006, "z")
    gear(heap, "cover brass", (x - 0.071, y + 0.020, 0.462), 0.0135, 12, 0.008, "z", 0.2)
    gear(heap, "cover brass", (x - 0.071, y + 0.020, 0.446), 0.044, 36, 0.005, "z")
    heap.turned("cover brass", (x + 0.055, y + 0.028, 0.412), [(0.030, 0.0), (0.030, 0.036), (0.0, 0.036)], 32)  # fmt: skip


def plotter(heap):
    """A drum as wide as one's arms, its pen on a rail and, on its paper, an S that only got
    to its middle. The sheet has been put aside to look at it."""
    half, up, r = 0.56, 0.86, 0.155
    for side in (-1, 1):
        x = side * (half + 0.055)
        heap.block("cover cream", (x - 0.055, -0.24, 0.62), (x + 0.055, 0.26, 1.10), 0.014)
        heap.block("cover grey", (x - 0.032, -0.20, 0.10), (x + 0.032, 0.20, 0.63), 0.008)
        heap.block("cover grey", (x - 0.040, -0.30, 0.0), (x + 0.040, 0.30, 0.10), 0.010)
    heap.block("cover grey", (-half, 0.06, 0.30), (half, 0.12, 0.42), 0.006)
    drum = [(r - 0.012, 0.0), (r, 0.004), (r, 2 * half - 0.004), (r - 0.012, 2 * half)]
    heap.turned("cover drum", (-half, 0.02, up), drum, 72, "x")
    # The paper goes over it and hangs down behind and before, with its holes at both edges.
    wide = half - 0.05

    def paper(x, t):
        """From the front roll, up and over the drum, and down behind; a metre and a bit."""
        over = math.pi * (r + 0.0012)
        if t < 0.30:
            return (x, 0.02 - r - 0.0012, up - 0.30 + t)
        if t < 0.30 + over:
            a = (t - 0.30) / (r + 0.0012)
            return (x, 0.02 - (r + 0.0012) * math.cos(a), up + (r + 0.0012) * math.sin(a))
        return (x, 0.02 + r + 0.0012, up - (t - 0.30 - over))

    ts = np.linspace(0.0, 1.05, 90)
    grid = [[paper(x, t) for x in np.linspace(-wide, wide, 9)] for t in ts]
    # Thinner than the ink is lifted over it.
    heap.cloth("cover paper", grid, thick=0.0004)
    lift = lambda x, t: tuple(
        np.array(paper(x, t)) + np.array((0, -0.0006 if t < 0.45 else 0.0, 0.0006))
    )  # noqa: E731, E501
    for side in (-1, 1):
        for t in np.arange(0.012, 1.04, 0.0254):
            a = lift(side * (wide - 0.012), t)
            heap.pipe("cover ink", [np.array(a) - np.array((0.002, 0, 0)), np.array(a) + np.array((0.002, 0, 0))], 0.0016, 4)  # fmt: skip
    # Its drawing: a frame, the grid of the logo and the S itself, up to where the pen is. It
    # goes up the drum, and what is left of its upper ring nobody drew.
    middle, pen, unit = 0.405, 0.520, 0.0052
    low = middle - 34 * unit
    frame = [(-0.36, low), (0.36, low), (0.36, pen), (-0.36, pen)]
    for a, b in ((1, 0), (1, 2), (0, 3)):
        line = [lift(frame[a][0] + (frame[b][0] - frame[a][0]) * s, frame[a][1] + (frame[b][1] - frame[a][1]) * s) for s in np.linspace(0, 1, 40)]  # fmt: skip
        heap.pipe("cover ink", line, 0.0006, 4)

    def drawn(mat, points, r):
        """In one go but where it gets to the pen."""
        run = []
        for x, up in [*points, (0.0, math.inf)]:
            if middle + up * unit < pen:
                # Never quite upright: `Heap.pipe` needs to know which way is aside.
                run.append(lift(x * unit + 1e-4 * up * unit, middle + up * unit))
                continue
            if len(run) > 1:
                heap.pipe(mat, run, r, 5)
            run = []

    sides, rims, holes = logo._loops(0.0)
    for edge in (*sides, *rims):
        drawn("cover ink", _close(edge), 0.0010)
    for hole in holes:
        drawn("cover ink", _close([*hole, hole[0]]), 0.0010)
    for way in logo.lines(1.0):
        drawn("cover red ink", way, 0.0006)
    for k in range(-7, 8):
        line = [lift(k * 8 * unit, t) for t in np.linspace(low, pen, 30)]
        heap.pipe("cover faint ink", line, 0.0003, 3)
    for k in range(-4, 3):
        if middle + k * 8 * unit < pen:
            line = [lift(x, middle + k * 8 * unit) for x in np.linspace(-0.36, 0.36, 12)]
            heap.pipe("cover faint ink", line, 0.0003, 3)
    # What it is, in the corner, as drawn by the machine.
    for row, words in enumerate(("silux", "esc. 1:1")):
        for stroke in written(words, DRAWN):
            line = [lift(0.200 + p, low + 0.030 - row * 0.018 + q) for p, q in bent(stroke)]
            _inked(heap, "cover ink", line, 0.0006, 4)
    # The rail over the drum and the carriage with its pen, that stopped there.
    top = np.array(paper(0.0, pen))
    y, z = float(top[1]) - 0.050, float(top[2]) + 0.030
    for dz in (0.0, 0.030):
        heap.pipe("cover steel", [(-half - 0.02, y, z + dz), (half + 0.02, y, z + dz)], 0.0060, 12)
    x = -0.030
    heap.block("cover grey", (x - 0.034, y - 0.022, z - 0.016), (x + 0.034, y + 0.022, z + 0.050), 0.004)  # fmt: skip
    heap.pipe("cover red ink", [(x, y + 0.030, z + 0.045), (x, float(top[1]) - 0.004, float(top[2]) + 0.002)], [0.0075, 0.0018], 12, shut=True)  # fmt: skip
    # What it is told with: a panel with its keys and three lamps, off.
    heap.block("cover dark", (half + 0.012, -0.248, 0.86), (half + 0.098, -0.236, 1.06), 0.003)
    for k in range(4):
        z = 0.885 + k * 0.036
        heap.block("cover cream", (half + 0.026, -0.256, z), (half + 0.052, -0.246, z + 0.020), 0.003)  # fmt: skip
        heap.turned("cover red glass", (half + 0.076, -0.248, z + 0.010), [(0.0065, 0.0), (0.0050, 0.0045), (0.0, 0.0060)], 14, "-y")  # fmt: skip
    # Under it, where it breathes; its four screws, and the joint of its lid.
    x = half + 0.055
    for k in range(6):
        z = 0.690 + k * 0.017
        heap.box("cover dark", (x - 0.034, -0.2408, z), (x + 0.034, -0.2390, z + 0.0070))
    for side in (-1, 1):
        for z in (0.645, 0.825):
            heap.turned("cover steel", (x + side * 0.041, -0.240, z), [(0.0046, 0.0), (0.0040, 0.0016), (0.0, 0.0020)], 16, "-y")  # fmt: skip
    heap.box("cover dark", (x - 0.0554, -0.2404, 1.0745), (x + 0.0554, 0.2604, 1.0758))
    # Its side, that is what one comes upon: the lid of its works, with its joint and its
    # screws, what it breathes by, its plate, and where its cord goes in.
    side, (y0, y1), (z0, z1) = half + 0.110, (-0.205, 0.222), (0.665, 1.045)
    for low, high in (((y0, z0), (y1, z0 + 0.0014)), ((y0, z1 - 0.0014), (y1, z1)), ((y0, z0), (y0 + 0.0014, z1)), ((y1 - 0.0014, z0), (y1, z1))):  # fmt: skip
        heap.box("cover dark", (side - 0.0008, *low), (side + 0.0005, *high))
    for y in (y0 + 0.016, y1 - 0.016):
        for z in (z0 + 0.016, z1 - 0.016):
            heap.turned("cover steel", (side, y, z), [(0.0052, 0.0), (0.0046, 0.0018), (0.0, 0.0023)], 16, "x")  # fmt: skip
    for k in range(10):
        z = 0.705 + k * 0.0145
        heap.box("cover dark", (side - 0.0008, -0.155, z), (side + 0.0006, 0.055, z + 0.0062))
    heap.block("cover steel", (side - 0.001, -0.155, 0.945), (side + 0.0014, -0.045, 0.995), 0.0008)
    heap.block("cover dark", (side - 0.001, 0.110, 0.700), (side + 0.014, 0.172, 0.742), 0.004)
    cord = [(side + 0.012, 0.141, 0.721), (side + 0.034, 0.142, 0.712), (side + 0.046, 0.150, 0.62), (side + 0.040, 0.165, 0.30), (side + 0.045, 0.190, 0.04), (side + 0.030, 0.270, 0.012), (side - 0.05, 0.40, 0.008)]  # fmt: skip
    heap.pipe("cover dark", bent(cord, 6), 0.0042, 10)
    # The sheet, thrown back over its left end.
    under = [
        falls.box((-half - 0.112, -0.245, 0.0), (-half - 0.002, 0.265, 1.105), 0.016),
        falls.bar((-half, 0.02, up), (half, 0.02, up), r + 0.004),
        falls.bar((-half, 0.02, up + 0.18), (half, 0.02, up + 0.18), 0.030),
    ]
    # The railing before it, and the wall behind.
    walls = [((0.0, -0.46, 0.0), (0.0, 1.0, 0.0)), ((0.0, 0.50, 0.0), (0.0, -1.0, 0.0))]
    net = falls.fallen(under, (0.94, 1.86), (-half - 0.10, 0.03, 1.16), 0.06, each=0.022, seed=8, walls=walls)  # fmt: skip
    falls.lay(heap, "cover sheet", net)


def arcade(heap):
    """A machine to play with, off and covered nearly to its feet: only its stick and its two
    buttons are out, and the slot for the coins."""
    wide = 0.31
    side = [(-0.36, 0.0), (0.40, 0.0), (0.40, 1.72), (-0.10, 1.76), (-0.26, 1.62), (-0.20, 1.46), (-0.08, 1.38), (-0.16, 1.02), (-0.40, 0.94), (-0.42, 0.88), (-0.33, 0.82)]  # fmt: skip
    for out in (-1, 1):
        for x, ahead in ((out * (wide + 0.011), out > 0), (out * (wide - 0.007), out < 0)):
            verts = [(x, y, z) for y, z in side]
            face = tuple(range(len(side)))
            heap.add("cover blue", verts, [face if ahead else face[::-1]])
        for a, b in zip(side, [*side[1:], side[0]]):
            x0, x1 = sorted((out * (wide + 0.0125), out * (wide - 0.0085)))
            heap.add("cover yellow", [(x0, *a), (x1, *a), (x1, *b), (x0, *b)], [(3, 2, 1, 0)])
    # Between its two sides, what is before one: the foot, the panel, the screen and its name.
    front = (
        ("cover dark", (-0.33, 0.06), (-0.33, 0.82)), ("cover dark", (-0.40, 0.88), (-0.39, 0.935)),
        ("cover panel", (-0.385, 0.940), (-0.165, 1.012)), ("cover glass", (-0.150, 1.03), (-0.085, 1.37)),
        ("cover dark", (-0.085, 1.385), (-0.195, 1.455)), ("cover name", (-0.205, 1.475), (-0.250, 1.610)),
        ("cover blue", (-0.250, 1.620), (-0.095, 1.750)), ("cover blue", (-0.095, 1.750), (0.395, 1.710)),
    )  # fmt: skip
    for mat, (y0, z0), (y1, z1) in front:
        heap.add(mat, [(-wide, y0, z0), (wide, y0, z0), (wide, y1, z1), (-wide, y1, z1)], [(0, 1, 2, 3)])  # fmt: skip
    tilt = lambda y: 0.940 + (y + 0.385) * 0.327  # noqa: E731
    x, y = -0.135, -0.275
    heap.turned("cover steel", (x, y, tilt(y)), [(0.040, 0.0), (0.038, 0.0030), (0.012, 0.0045)], 28)  # fmt: skip
    heap.pipe("cover steel", [(x, y, tilt(y)), (x + 0.010, y - 0.004, tilt(y) + 0.062)], 0.0048, 12)
    ball = [(0.0175 * math.sin(a), 0.0175 * (1 - math.cos(a))) for a in np.linspace(0, math.pi, 17)]
    heap.turned("cover red", (x + 0.010, y - 0.004, tilt(y) + 0.056), ball, 28)
    for k, mat in enumerate(("cover yellow", "cover red")):
        bx, by = 0.075 + k * 0.075, -0.285 + k * 0.012
        heap.turned("cover dark", (bx, by, tilt(by) - 0.002), [(0.0205, 0.0), (0.0205, 0.006), (0.0165, 0.0085), (0.0150, 0.0060)], 28)  # fmt: skip
        heap.turned(mat, (bx, by, tilt(by)), [(0.0148, 0.0), (0.0146, 0.0115), (0.0110, 0.0135), (0.0, 0.0125)], 28)  # fmt: skip
    # The door for the coins, with its two slots lit by nobody.
    heap.block("cover steel", (-0.13, -0.342, 0.36), (0.13, -0.331, 0.66), 0.005)
    for bx in (-0.062, 0.062):
        heap.block("cover dark", (bx - 0.030, -0.350, 0.53), (bx + 0.030, -0.341, 0.61), 0.004)
        heap.block("cover red glass", (bx - 0.020, -0.355, 0.545), (bx + 0.020, -0.349, 0.590), 0.003)  # fmt: skip
        heap.box("cover steel", (bx - 0.0012, -0.3565, 0.555), (bx + 0.0012, -0.3548, 0.580))
    # The sheet: short in front, where somebody has lifted it to look, and to the floor behind.
    # Between the wall and the railing there is a hand's width to each side of it.
    under = [
        falls.box((-0.334, -0.115, 0.0), (0.334, 0.410, 1.772), 0.010),
        falls.box((-0.334, -0.275, 1.40), (0.334, 0.10, 1.715), 0.016),
        falls.box((-0.334, -0.405, 0.0), (0.334, 0.10, 0.960), 0.012),
    ]
    walls = [((side * 0.408, 0.0, 0.0), (-side, 0.0, 0.0)) for side in (-1, 1)]
    net = falls.fallen(under, (3.55, 2.62), (0.0, 0.50, 1.80), 0.0, each=0.034, seed=21, walls=walls)  # fmt: skip
    falls.lay(heap, "cover sheet", net)


EVERY = {"writer": writer, "plotter": plotter, "arcade": arcade}


def check():
    """Each stands on the floor, isn't bigger than what there is for it, and how much it has."""
    falls.COARSER = 2.2
    # A full stop is a drop as wide as the pen, however short its stroke.
    heap = Heap()
    _inked(heap, "ink", [(0, 0, 0), (0.0002, 0, 0)], 0.0006, 5)
    dot = np.concatenate(heap.parts["ink", 0][0])
    assert (np.ptp(dot, axis=0) > 0.0011).all(), np.ptp(dot, axis=0)
    for name, make in EVERY.items():
        heap = Heap()
        make(heap)
        points = np.concatenate([p for verts, _f in heap.parts.values() for p in verts])
        low, high = points.min(axis=0), points.max(axis=0)
        assert np.isfinite(points).all(), name
        assert not back_to_back(heap), (name, back_to_back(heap))
        assert -0.002 < low[2] < 0.01, f"the {name} starts {low[2]:.3f} m high"
        wide, deep, tall = high - low
        assert wide < 1.9 and deep < 1.45 and tall < 2.05, f"{name}: {wide:.2f} {deep:.2f} {tall:.2f}"  # fmt: skip
        print(f"{name}: {heap.triangles()} triangles, {wide:.2f} by {deep:.2f} by {tall:.2f} m")


if __name__ == "__main__":
    check()
