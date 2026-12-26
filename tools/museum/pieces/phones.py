"""The telephones of black bakelite: the one on the wall among the valves, that somebody
left off its hook, and the one on the desk of whoever ran the great machine. Both invented,
as those of the fifties were: a moulded body with a step round its foot, a dial with its
figures under the wheel, a fork that goes up when nothing hangs from it.

`room`, a `tapes_things.Room`, with its materials; its middle is where `room.at` says.
"""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import add, box, lathe, lathe_mesh, material, tube

from pieces.controls import OUTWARDS, dial, handset, loft
from pieces.parts import coiled, outline_plate, rounded, screw

UPRIGHT = (math.pi / 2, 0, 0)


def materials(mats):
    """What they need besides: the plate under the wheel, of enamel, and the wheel."""
    return mats | {
        "china": material("office china", (0.640, 0.620, 0.560), 0.18),
        "wheel": surfaces.valve_metal("telephone wheel", (0.56, 0.55, 0.53), 1.0, 0.20),
    }


def _slots(name, on, rot, mats, wide, tall, many):
    """Where its bell is heard: a plate of the same bakelite with slots, over the dark."""
    step = tall / many
    holes = []
    for k in range(many):
        up = -tall / 2 + (k + 0.5) * step
        half = wide / 2 * (0.74 + 0.26 * math.sin(math.pi * (k + 0.5) / many))
        holes.append([(x, y + up) for x, y in rounded(2 * half, step * 0.46, step * 0.20, 5)])
    outline_plate(f"{name} dark", rounded(wide + 0.004, tall + 0.002, 0.004), [], 0.0004, mats["ink"], on(0.0008), rot, 0.0001)  # fmt: skip
    outline_plate(f"{name} bell", rounded(wide + 0.016, tall + 0.010, 0.006), holes, 0.0034, mats["bakelite"], on(0.0010), rot, 0.0009)  # fmt: skip


def on_the_wall(room, at, hang):
    """`at`, the middle of its back; `hang` gives the way what hangs from its cord swings."""
    room.at, mats = Vector(at), materials(room.mats)

    def on(x, up, off):
        """Across, up and out of the wall."""
        return room.on(x, -off, up)

    # Its board, screwed to the wall by its corners.
    board = [(rounded(0.212, 0.330, 0.010), 0.0), (rounded(0.212, 0.330, 0.010), 0.0130), (rounded(0.204, 0.322, 0.008), 0.0180)]  # fmt: skip
    loft("telephone board", board, mats["wood"], on(0, 0.012, 0), UPRIGHT)
    for x in (-0.092, 0.092):
        for up in (-0.140, 0.164):
            screw(mats["brass"], on(x, up, 0.0178), 0.0042, (0, -1, 0), x * 31 + up * 17)

    # The body: a skirt, its step, and a front that comes out rounded to all its sides.
    body = [((0.176, 0.250), 0.026, 0.0170), ((0.177, 0.251), 0.026, 0.0260), ((0.174, 0.248), 0.026, 0.0300), ((0.1655, 0.2395), 0.026, 0.0312),
            ((0.1640, 0.2380), 0.028, 0.0340), ((0.1620, 0.2350), 0.030, 0.0700), ((0.1580, 0.2300), 0.032, 0.0830), ((0.1500, 0.2210), 0.034, 0.0920),
            ((0.1380, 0.2080), 0.036, 0.0970), ((0.1180, 0.1880), 0.036, 0.0992), ((0.0800, 0.1500), 0.030, 0.1000)]  # fmt: skip
    rings = [(rounded(*size, corner, 10), off) for size, corner, off in body]
    loft("telephone", rings, mats["bakelite"], on(0, -0.002, 0), UPRIGHT, 50)
    front = 0.1000
    dial(on(0, 0.012, front + 0.0002), OUTWARDS, mats, 0.0430, "11")
    _slots("telephone", lambda off: on(0, -0.0975, front - 0.0020 + off), UPRIGHT, mats, 0.060, 0.017, 4)  # fmt: skip

    # Whose it is, on a card behind its window, in a frame with two pins.
    outer, inner = rounded(0.080, 0.032, 0.004), rounded(0.070, 0.022, 0.002)
    outline_plate("telephone card", rounded(0.074, 0.026, 0.002), [], 0.0006, mats["paper"], on(0, -0.063, front), UPRIGHT, 0.0001)  # fmt: skip
    outline_plate("telephone frame", outer, [inner], 0.0020, mats["chrome"], on(0, -0.063, front), UPRIGHT, 0.0006)  # fmt: skip
    room.words("GUARDIA · 11", 0.0076, 0, -(front + 0.0007), -0.0588, "ink")
    room.words("NIGHT DESK · 11", 0.0058, 0, -(front + 0.0007), -0.0686, "ink")

    # The fork, up: it comes out of a slot in its own plate of chrome.
    outline_plate("telephone slot", rounded(0.046, 0.017, 0.005), [rounded(0.030, 0.006, 0.003)], 0.0022, mats["chrome"], room.on(0, -0.0560, 0.1165), (0, 0, 0), 0.0006)  # fmt: skip
    box("telephone neck", (0.022, 0.0036, 0.034), room.on(0, -0.0560, 0.112), mats["chrome"], 0.0010)  # fmt: skip
    for side in (-1, 1):
        prong = [(0.006, 0.143, 0.056), (0.020, 0.149, 0.064), (0.034, 0.150, 0.082), (0.041, 0.150, 0.104), (0.042, 0.156, 0.120), (0.041, 0.167, 0.127)]  # fmt: skip
        tube("telephone fork", [on(side * x, up, off) for x, up, off in prong], 0.0033, mats["chrome"], 10)  # fmt: skip
        lathe("telephone tip", [(0, -0.0044), (0.0038, -0.0024), (0.0044, 0.0), (0.0038, 0.0024), (0, 0.0044)], mats["bakelite"], on(side * 0.041, 0.168, 0.1275), steps=18)  # fmt: skip

    # The line, out of its foot and down the wall to its box, held by staples.
    line = [on(0.052, -0.120, 0.030), on(0.056, -0.150, 0.012), on(0.060, -0.190, 0.0045), on(0.061, -0.330, 0.0045)]  # fmt: skip
    tube("telephone line", line, 0.0028, mats["rubber"], 10)
    for up in (-0.215, -0.295):
        box("telephone staple", (0.0125, 0.0070, 0.0030), on(0.061, up, 0.0035), mats["steel"], 0.0010)  # fmt: skip
    plug = [(rounded(0.046, 0.058, 0.007), 0.0), (rounded(0.046, 0.058, 0.007), 0.014), (rounded(0.040, 0.052, 0.007), 0.019)]  # fmt: skip
    loft("telephone plug", plug, mats["bakelite"], on(0.061, -0.356, 0), UPRIGHT)
    screw(mats["brass"], on(0.061, -0.356, 0.0190), 0.0032, (0, -1, 0), 0.7)

    _hanging(room, on, mats, hang)


def _hanging(room, on, mats, hang):
    """The cord, that somebody has pulled more than once, and what hangs from it."""
    nail = on(-0.050, -0.118, 0.074)
    long = 0.62
    foot = nail + Vector((0, -0.010, -long))
    track = hang(nail, long + 0.10)
    lathe("telephone gland", [(0.0088, 0.0), (0.0088, 0.004), (0.0070, 0.0095), (0.0046, 0.0125), (0.0040, 0.0125)], mats["rubber"], nail + Vector((0, 0, 0.008)), (math.pi, 0, 0), 20)  # fmt: skip
    path = [nail + Vector((0, 0.004, 0.012)), nail + Vector((0, -0.002, -0.05)), nail + Vector((0.004, -0.004, -0.30)), foot + Vector((0, -0.008, -0.010))]  # fmt: skip
    parts = [coiled("telephone cord", path, 0.0062, 0.0021, 0.0058, mats["rubber"])]
    # It hangs by its mouth, that is where the cord goes in, and has turned a little.
    turn, half = Matrix.Rotation(0.5, 3, "Z"), 0.075

    def place(x, y, z):
        return foot + turn @ Vector((y, z - 0.020, -0.034 - half + -x))

    parts += handset(place, mats, 2 * half)
    lathe_gland = [(0.0062, 0.0), (0.0062, 0.010), (0.0044, 0.020), (0.0036, 0.021)]
    parts.append(add("telephone gland", lathe_mesh("telephone gland", lathe_gland, mats["rubber"], 18), None, foot + Vector((0, -0.010, -0.030))))  # fmt: skip
    for part in parts:
        part["track"] = track


def on_a_desk(room, place, turn):
    """`place`, the middle of its foot; `turn`, the way it was left. Its handset is on."""
    mats = materials(room.mats)
    foot = Vector(place)

    def on(x, y, z):
        return foot + turn @ Vector((x, y, z))

    # Its body goes up and back in a curve, and gets narrow before it opens for the fork.
    def ring(wide, front, back, corner):
        middle = (front + back) / 2
        return [(x, y + middle) for x, y in rounded(wide, back - front, corner, 10)]

    body = [(0.186, -0.104, 0.086, 0.026, 0.0030), (0.190, -0.106, 0.088, 0.028, 0.0070), (0.190, -0.106, 0.088, 0.028, 0.0130), (0.183, -0.101, 0.084, 0.028, 0.0165),
            (0.180, -0.097, 0.081, 0.030, 0.0200), (0.170, -0.078, 0.072, 0.030, 0.0400), (0.156, -0.054, 0.062, 0.030, 0.0620), (0.140, -0.036, 0.054, 0.028, 0.0820),
            (0.128, -0.030, 0.048, 0.026, 0.0980), (0.124, -0.029, 0.046, 0.025, 0.1060), (0.112, -0.024, 0.041, 0.022, 0.1100)]  # fmt: skip
    rot = turn.to_euler()
    loft("telephone", [(ring(*each[:4]), each[4]) for each in body], mats["bakelite"], foot, rot, 50)  # fmt: skip
    for x in (-0.074, 0.074):
        for y in (-0.082, 0.066):
            lathe("telephone foot", [(0.0085, 0.0), (0.0090, 0.0020), (0.0080, 0.0045)], mats["rubber"], on(x, y, 0.0), steps=16)  # fmt: skip
    # The dial, on the slope of its front.
    slope = Matrix.Rotation(math.radians(47), 3, "X")
    dial(on(0, -0.0790, 0.0520), turn @ slope, mats, 0.0385, "03")
    # The fork: two horns on each side, and the plunger between them that the handset holds.
    for side in (-1, 1):
        horns = [(side * 0.046, y, z) for y, z in ((-0.026, 0.139), (-0.020, 0.122), (0.008, 0.113), (0.036, 0.122), (0.042, 0.139))]  # fmt: skip
        tube("telephone fork", [on(*p) for p in horns], 0.0042, mats["bakelite"], 10)
        add("telephone pin", lathe_mesh("telephone pin", [(0.0040, 0.0), (0.0040, 0.012), (0.0030, 0.014), (0, 0.014)], mats["chrome"], 14), None, on(side * 0.046, 0.008, 0.108), rot)  # fmt: skip
    # On it, a little askew.
    askew = Matrix.Rotation(0.05, 3, "Z")

    def lying(x, y, z):
        spot = askew @ Vector((x, y + 0.008, 0.0))
        return on(spot.x, spot.y, 0.1235 + z)

    handset(lying, mats, 0.156)
    coil, start = [], on(-0.088, 0.008, 0.118)
    for share in np.linspace(0, 1, 7):
        way = start.lerp(on(-0.052, 0.092, 0.012), float(share))
        sinks = 0.100 * math.sin(math.pi * min(float(share) * 1.2, 1.0)) * (1 - float(share))
        spot = way + turn @ Vector((-0.046 * math.sin(math.pi * float(share)), 0, -sinks))
        spot.z = max(spot.z, foot.z + 0.0085)
        coil.append(spot)
    coiled("telephone cord", coil, 0.0060, 0.0020, 0.0056, mats["rubber"])
