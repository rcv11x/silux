"""The guard's heater, on the floor beside his desk: two bars of fireclay with their wire
red hot, before a trough of chrome, in a box of enamelled steel. It is what lights his chair
and his jacket.

Like the ones of the sixties, and of no maker: `parts.MAKER` is on it.
"""

import math

import numpy as np
from mathutils import Vector
from shapes import _mesh, add, box, emission, lathe, material, rod, text, tube

from pieces.parts import MAKER, screw

WIDE, DEEP, TALL = 0.44, 0.17, 0.335
# How high the middle of the trough is, how much of a circle it is and how big.
MIDDLE, OPEN, ROUND = 0.190, 1.20, 0.112
# How high each bar is, and where along the trough.
BARS = (0.148, 0.232)
# What its light is like, for whoever puts it in the room; and how much of it the trough
# sends back, from right behind a bar to where there is none.
RED = (1.0, 0.33, 0.085)
SENT = tuple(0.42 * 0.66**k for k in range(8))


def materials():
    hot = emission("fire wire", RED, 3.4)
    clay = emission("fire clay", (1.0, 0.22, 0.040), 0.75)
    trough = [emission(f"fire trough {k}", RED, much) for k, much in enumerate(SENT)]
    for mat in (hot, clay, *trough):
        # They are seen, and what lights is the lamp before them.
        mat.cycles.emission_sampling = "NONE"
    return {f"trough {k}": mat for k, mat in enumerate(trough)} | {
        "enamel": material("fire enamel", (0.300, 0.270, 0.200), 0.30),
        "dark": material("fire dark", (0.014, 0.013, 0.012), 0.60),
        "chrome": material("fire chrome", (0.66, 0.62, 0.56), 0.16, 1.0),
        "flex": material("fire flex", (0.105, 0.072, 0.036), 0.90),
        "ink": material("fire ink", (0.020, 0.018, 0.016), 0.70),
        "hot": hot,
        "clay": clay,
    }


def build(at, plug):
    """`at`, on the floor under its middle, looking to -Y. `plug`, where its flex ends."""
    mats, at = materials(), Vector(at)

    def on(x, y, z):
        return at + Vector((x, y, z))

    front = -DEEP / 2
    # The box: its two cheeks, its top with the slots its heat goes out by, and its foot.
    for side in (-1, 1):
        box("cheek", (0.026, DEEP, TALL - 0.030), on(side * (WIDE / 2 - 0.013), 0, 0.022), mats["enamel"], 0.006)  # fmt: skip
        box("foot", (0.050, DEEP + 0.060, 0.022), on(side * (WIDE / 2 - 0.040), 0, 0.0), mats["dark"], 0.005)  # fmt: skip
    box("top", (WIDE, DEEP, 0.020), on(0, 0, TALL - 0.020), mats["enamel"], 0.007)
    for k in range(9):
        box("slot", (0.030, 0.007, 0.0008), on((k - 4) * 0.040, 0.030, TALL - 0.0002), mats["dark"], 0.0)  # fmt: skip
        box("slot", (0.030, 0.007, 0.0008), on((k - 4) * 0.040, 0.048, TALL - 0.0002), mats["dark"], 0.0)  # fmt: skip
    box("sill", (WIDE - 0.05, 0.030, 0.026), on(0, front + 0.016, 0.030), mats["enamel"], 0.005)
    box("back", (WIDE - 0.05, 0.004, TALL - 0.06), on(0, DEEP / 2 - 0.004, 0.034), mats["dark"], 0.0)  # fmt: skip
    # The trough behind the bars.
    turns = np.linspace(-OPEN, OPEN, 25)
    line = [(front + 0.128 - ROUND * (1 - math.cos(a)), MIDDLE + ROUND * math.sin(a)) for a in turns]  # fmt: skip
    half = WIDE / 2 - 0.027
    for (y0, z0), (y1, z1) in zip(line, line[1:]):
        # Polished, it is one with what it sends back: the bars, and brightest behind them.
        near = min(abs((z0 + z1) / 2 - z) for z in BARS)
        lit = min(int(near / 0.007), len(SENT) - 1)
        corners = [on(-half, y0, z0), on(half, y0, z0), on(half, y1, z1), on(-half, y1, z1)]
        add("trough", _mesh("trough", [tuple(p) for p in corners], [(0, 1, 2, 3)]), mats[f"trough {lit}"])  # fmt: skip
    for z in BARS:
        _bar(mats, on(0, front + 0.060, z), 2 * half)
    # The guard before them, for nobody's trousers to touch: wires across, bent at their ends.
    for k in range(11):
        z = 0.072 + k * 0.0225
        bow = 0.010 * math.sin(math.pi * k / 10)
        wire = [on(-half, front + 0.012, z), on(-half + 0.012, front - 0.006 - bow, z), on(0, front - 0.010 - bow, z),
                on(half - 0.012, front - 0.006 - bow, z), on(half, front + 0.012, z)]  # fmt: skip
        tube("wire", wire, 0.0013, mats["chrome"], 4)
    for x in (-0.115, 0.0, 0.115):
        wire = [on(x, front + 0.004, 0.066)]
        wire += [on(x, front - 0.0125 - 0.010 * math.sin(math.pi * t), 0.072 + 0.225 * t) for t in np.linspace(0, 1, 7)]  # fmt: skip
        wire += [on(x, front + 0.004, 0.303)]
        tube("wire", wire, 0.0015, mats["chrome"], 4)
    # A handle on top, a switch for each bar, and whose it is.
    grip = [on(-0.075, 0.0, TALL - 0.004), on(-0.074, 0.0, TALL + 0.018), on(-0.060, 0.0, TALL + 0.034), on(0, 0.0, TALL + 0.038), on(0.060, 0.0, TALL + 0.034), on(0.074, 0.0, TALL + 0.018), on(0.075, 0.0, TALL - 0.004)]  # fmt: skip
    tube("handle", grip, 0.0058, mats["dark"], 8)
    for side in (-1, 1):
        rod("handle foot", 0.011, 0.005, on(side * 0.075, 0.0, TALL + 0.002), mats["chrome"], "Z", 0.001, 24)  # fmt: skip
    for k, z in enumerate((0.215, 0.255)):
        x = WIDE / 2 + 0.0005
        box("switch", (0.0030, 0.024, 0.030), on(x, -0.040, z), mats["dark"], 0.0010)
        box("switch", (0.0060, 0.012, 0.018), on(x + 0.0030, -0.040, z + 0.006), mats["dark"], 0.0015, (0, 0.16, 0))  # fmt: skip
        words = text("fire words", str(k + 1), 0.0085, mats["ink"], on(x + 0.0008, -0.064, z + 0.015), (math.pi / 2, 0, math.pi / 2))  # fmt: skip
        words.data.extrude = 0.0
    maker = text("fire words", MAKER, 0.0130, mats["ink"], on(0, front + 0.0006, 0.042), (math.pi / 2, 0, 0), 0.0002)  # fmt: skip
    maker.data.extrude = 0.0
    for side in (-1, 1):
        for y in (-0.055, 0.055):
            screw(mats["chrome"], on(side * (WIDE / 2), y, 0.060), 0.0036, (side, 0, 0), 0.5 + y * 9)  # fmt: skip
    flex(mats, at, plug)


def flex(mats, at, plug):
    """Of plaited cloth: across the floor as it fell, and to the wall."""
    at, plug = Vector(at), Vector(plug)
    start = at + Vector((-0.16, DEEP / 2, 0.050))
    way = plug - start
    aside = Vector((-way.y, way.x, 0)).normalized()
    floor = at.z + 0.0042
    line = [start, start + Vector((0, 0.030, -0.020))]
    for share, off in ((0.18, 0.05), (0.38, -0.09), (0.60, 0.07), (0.84, -0.03)):
        spot = start + way * share + aside * off
        line.append(Vector((spot.x, spot.y, floor)))
    back = Vector((way.x, way.y, 0)).normalized()
    line += [Vector((plug.x, plug.y, plug.z - 0.09)) - back * 0.040, plug - back * 0.022 - Vector((0, 0, 0.012)), plug]  # fmt: skip
    tube("flex", line, 0.0036, mats["flex"], 12)


def _bar(mats, middle, long):
    """A rod of fireclay with a groove round and round it, and in the groove its wire."""
    r, pitch = 0.0088, 0.0062
    held = long - 0.050
    lathe("bar", [(0, -held / 2), (r, -held / 2), (r, held / 2), (0, held / 2)], mats["clay"], middle, (0, math.pi / 2, 0), 24)  # fmt: skip
    turns = int((held - 0.020) / pitch)
    line, steps = [], 8
    for k in range(turns * steps + 1):
        a = 2 * math.pi * k / steps
        x = -held / 2 + 0.010 + pitch * k / steps
        line.append(middle + Vector((x, (r + 0.0006) * math.cos(a), (r + 0.0006) * math.sin(a))))
    tube("wire hot", line, 0.0013, mats["hot"], 1).data.bevel_resolution = 1
    for side in (-1, 1):
        # Its ends, cold, in what holds them.
        rod("bar end", 0.0125, 0.026, middle + Vector((side * (long / 2 - 0.013), 0, 0)), mats["chrome"], "X", 0.0015, 24)  # fmt: skip
