"""The two places the machines were run from: the console among the tapes, with a hundred
lamps nobody could read but whoever sat there, and the slope on the desk before the great
machine. Both are sheet steel with its seams and its screws, and every lamp, switch, key
and knob is a thing with its own thickness (`controls.py`).

`room`, a `tapes_things.Room`, standing where its `at` says and facing -Y.
"""

import math

import numpy as np
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, lathe_mesh, material, tube

from pieces.controls import Front, loft
from pieces.great_machine import BLINKS, STEADY, tell
from pieces.parts import MAKER, outline_plate, rounded

# How the panel of the console leans, and the middle of its foot.
LEAN, LOW = -0.16, (0, 0.105, 0.750)
# The four fields of lamps: how many rows, how many to each, how far apart.
FIELDS, ROWS, LINE, ACROSS, UP = (-0.80, -0.27, 0.26, 0.79), 8, 16, 0.0268, 0.0262
NAMES = ("REGISTRO A · REGISTER A", "REGISTRO B · REGISTER B", "NÚCLEOS · CORE", "CINTAS · TAPES")


def materials(mats):
    """What a console needs besides what the room has."""
    return mats | {
        "dial": material("office dial", (0.620, 0.560, 0.420), 0.60),
        "china": material("office china", (0.640, 0.620, 0.560), 0.18),
        "coffee": material("coffee", (0.0085, 0.0040, 0.0022), 0.05),
        "stain": material("office stain", (0.090, 0.050, 0.022), 0.45),
    }


def of_the_machine(mats):
    """And the same, out of what the great machine is made of: see `slope`."""
    return {
        **{name: mats[name] for name in ("neon", "dial", "steel", "chrome", "ink", "red", "glass")},
        "grey": mats["deck"],
        "black": mats["black"],
        "off": mats["lens"],
        "lamp": mats["neon"],
        "key": mats["bakelite"],
        "pale": mats["card"],
    }


def _meter(front, x, up, wide, tall, words, share, told=None):
    """A meter: its case, its scale under the glass and the needle, `share` of the way."""
    rot, mats = front.face.to_euler(), front.mats
    outer, inner = rounded(wide, tall, 0.006), rounded(wide - 0.014, tall - 0.014, 0.004)
    outline_plate("meter case", outer, [inner], 0.0150, mats["key"], front.there(x, up), rot, 0.0022)  # fmt: skip
    dial = outline_plate("meter dial", inner, [], 0.0020, mats["dial"], front.there(x, up), rot, 0.0001)  # fmt: skip
    if told:
        tell(dial, told)
    foot, r = (x, up - tall * 0.30), tall * 0.52
    for k in range(21):
        a = math.radians(140 - 100 * k / 20)
        near = r * (0.90 if k % 5 == 0 else 0.95)
        spots = [front.there(foot[0] + s * math.cos(a), foot[1] + s * math.sin(a), 0.0022) for s in (near, r)]  # fmt: skip
        tube("meter mark", spots, 0.00035 if k % 5 else 0.00055, mats["ink"], 1)
    for k in range(5):
        a = math.radians(140 - 25 * k)
        front.words(str(k * 5), tall * 0.085, foot[0] + r * 1.10 * math.cos(a), foot[1] + r * 1.10 * math.sin(a), 0.0022)  # fmt: skip
    front.words(words, tall * 0.095, x, up - tall * 0.09, 0.0022)
    a = math.radians(140 - 100 * share)
    needle = [front.there(foot[0] + s * math.cos(a), foot[1] + s * math.sin(a), 0.0052) for s in (-0.004, r * 0.97)]  # fmt: skip
    tube("meter needle", needle, 0.00040, mats["red"], 1)
    hub = [(0.0048, 0.0), (0.0048, 0.0036), (0.0030, 0.0056), (0, 0.0058)]
    add("meter hub", lathe_mesh("meter hub", hub, mats["key"], 20), None, front.there(*foot, 0.0020), rot)  # fmt: skip
    outline_plate("meter glass", inner, [], 0.0010, mats["glass"], front.there(x, up, 0.0118), rot, 0.0001)  # fmt: skip


def _fields(front, rng):
    """The lamps, in their fields: each lamp in its ring, and figures to find one by."""
    for block, x in enumerate(FIELDS):
        rot = front.face.to_euler()
        outer, inner = rounded(0.492, 0.250, 0.010), rounded(0.470, 0.228, 0.006)
        outline_plate("field frame", outer, [inner], 0.0060, front.mats["black"], front.there(x, 0.347), rot, 0.0016)  # fmt: skip
        outline_plate("field", inner, [], 0.0014, front.mats["black"], front.there(x, 0.347), rot, 0.0001)  # fmt: skip
        for sx in (-1, 1):
            for sy in (-1, 1):
                front.screw(x + sx * 0.2395, 0.347 + sy * 0.1185, None, 0.0056, 0.66)
        left = x - ACROSS * (LINE - 1) / 2 + 0.0085
        for row in range(ROWS):
            up = 0.347 + (row - (ROWS - 1) / 2) * UP
            front.words(str(ROWS - 1 - row), 0.0085, left - 0.0235, up, 0.0016, "pale")
            for k in range(LINE):
                kind, told, chance = "off", None, rng.random()
                if chance < 0.50:
                    kind = "lamp" if block == 2 else "neon"
                    how = BLINKS if rng.random() < 0.40 else STEADY
                    told = (0.05 + rng.random() * 0.2, how, rng.random())
                front.pilot(left + k * ACROSS, up, kind, told, 0.92)
        # A white line between each four and the next, as bits are read.
        for k in range(1, 4):
            at = left + (k * 4 - 0.5) * ACROSS
            tube("field line", [front.there(at, 0.347 + s * 0.104, 0.0016) for s in (-1, 1)], 0.0005, front.mats["pale"], 1)  # fmt: skip
        front.words(NAMES[block], 0.0165, x, 0.484)


def _switches(front, rng):
    """A row of 48, in eights: over each its number, and round each eight a line."""
    for k in range(48):
        x = -0.965 + k * 0.0382 + (k // 8) * 0.0220
        front.switch(x, 0.170, rng.random() < 0.5, 1.12)
        front.words(str(47 - k), 0.0062, x, 0.1925)
        if k % 8 == 0:
            wide = 7 * 0.0382 + 0.030
            middle = x + 7 * 0.0382 / 2
            for up in (0.146, 0.2015):
                tube("switch line", [front.there(middle + s * wide / 2, up, 0.0002) for s in (-1, 1)], 0.0004, front.mats["ink"], 1)  # fmt: skip


def console(room, at):
    room.at, room.mats = Vector(at), materials(room.mats)
    room.put("console", (2.20, 0.62, 0.050), 0, -0.10, 0.700, "ivory", 0.012)
    # The edge of its top, of rubber, where so many arms have been.
    room.put("console edge", (2.206, 0.008, 0.034), 0, -0.412, 0.708, "rubber", 0.003)
    for x in (-0.86, 0.86):
        room.put("console", (0.44, 0.52, 0.62), x, -0.06, 0.08, "green", 0.008)
        room.put("console foot", (0.40, 0.46, 0.08), x, -0.06, 0, "rubber", 0.0)
        for k in range(3):
            _drawer(room, x, 0.10 + k * 0.195)
    room.put("console back", (2.20, 0.34, 0.700), 0, 0.27, 0.0, "green", 0.010)
    room.put("console panel", (2.16, 0.040, 0.500), 0, 0.125, 0.750, "ivory", 0.010, (LEAN, 0, 0))
    room.put("console top", (2.20, 0.20, 0.030), 0, 0.300, 1.228, "ivory", 0.010)
    room.put("console body", (2.14, 0.17, 0.470), 0, 0.330, 0.760, "green", 0.0)
    for side in (-1, 1):
        # A strip of chrome down each end of the panel.
        room.put("console trim", (0.012, 0.046, 0.498), side * 1.086, 0.123, 0.751, "chrome", 0.003, (LEAN, 0, 0))  # fmt: skip
    # What lets its heat out, along its top.
    for k in range(34):
        room.put("console vent", (0.040, 0.0060, 0.0040), -0.907 + k * 0.055, 0.330, 1.2572, "ink", 0.0015)  # fmt: skip
        room.put("console lip", (0.044, 0.0030, 0.0050), -0.907 + k * 0.055, 0.3355, 1.2570, "ivory", 0.0012)  # fmt: skip

    front = Front(room.at + Vector(LOW), Matrix.Rotation(LEAN, 3, "X"), room.mats)
    _fields(front, room.rng)
    _switches(front, room.rng)
    # Three plates make the front: where they meet, and what holds them.
    for x in (-0.535, 0.525):
        front.groove(x, 0.347, 0.0016, 0.268)
    front.groove(0, 0.2145, 2.14, 0.0016)
    for x in (-1.060, -0.548, -0.522, 0.512, 0.538, 1.060):
        for up in (0.022, 0.227, 0.486):
            if up > 0.2 or abs(x) > 1.0:
                front.screw(x, up, None, 0.0, 1.05)
    front.plate(-0.905, 0.072, 0.240, 0.030, f"{MAKER} · 7090-S", 0.0165)
    _meter(front, -0.690, 0.074, 0.112, 0.092, "V", 0.62, (0.05, STEADY, 0.0))
    _meter(front, -0.560, 0.074, 0.112, 0.092, "A", 0.38, (0.05, STEADY, 0.0))
    for k, (word, where) in enumerate((("BRILLO · DIM", 7), ("PASO · STEP", 2), ("CINTA · TAPE", 5))):  # fmt: skip
        x = -0.385 + k * 0.128
        front.knob(x, 0.080, 0.0185, 11, where)
        front.words(word, 0.0080, x, 0.0295)
    # The lock, with nobody's key in it.
    spot = front.there(0.075, 0.080)
    lock = [(0.0150, 0.0), (0.0150, 0.0030), (0.0130, 0.0050), (0.0105, 0.0052), (0.0100, 0.0040), (0, 0.0040)]  # fmt: skip
    add("console lock", lathe_mesh("console lock", lock, room.mats["chrome"], 36), None, spot, front.face.to_euler())  # fmt: skip
    outline_plate("console keyhole", rounded(0.0022, 0.0110, 0.0008), [], 0.0004, room.mats["ink"], front.there(0.075, 0.080, 0.0040), front.face.to_euler(), 0.0001)  # fmt: skip
    front.words("LLAVE · KEY", 0.0080, 0.075, 0.0295)
    keys = (("go", "MARCHA", "RUN"), ("pale", "PASO", "STEP"), ("pale", "CARGAR", "LOAD"), ("red", "PARO", "STOP"))  # fmt: skip
    for k, (mat, word, other) in enumerate(keys):
        x = 0.515 + k * 0.142
        front.key(x, 0.082, 0.096, 0.052, mat, word, (0.05, STEADY, 0.0) if mat == "go" else None)
        front.words(other, 0.0080, x, 0.0375)
    front.done()
    _left_on_it(room)


def _drawer(room, x, z):
    """Its front, a hand from the next; its pull, bent out of one strip; its label."""
    room.put("drawer gap", (0.408, 0.004, 0.188), x, -0.3185, z - 0.004, "ink", 0.0)
    room.put("drawer", (0.400, 0.014, 0.180), x, -0.324, z, "green", 0.004)
    room.put("drawer pull", (0.118, 0.004, 0.030), x, -0.3325, z + 0.112, "chrome", 0.0012)
    room.put("drawer pull", (0.118, 0.020, 0.004), x, -0.3420, z + 0.112, "chrome", 0.0012)
    room.put("drawer pull", (0.118, 0.004, 0.013), x, -0.3510, z + 0.112, "chrome", 0.0012)
    outer, inner = rounded(0.062, 0.024, 0.002), rounded(0.054, 0.016, 0.001)
    outline_plate("drawer frame", outer, [inner], 0.0016, room.mats["chrome"], room.on(x - 0.125, -0.3312, z + 0.125), (math.pi / 2, 0, 0), 0.0004)  # fmt: skip
    outline_plate("drawer card", inner, [], 0.0005, room.mats["paper"], room.on(x - 0.125, -0.3312, z + 0.125), (math.pi / 2, 0, 0), 0.0001)  # fmt: skip


def _left_on_it(room):
    """A binder, open where it says what to do, and a cup with what was left in it."""
    from pieces.tapes_things import MANUAL

    x0, y0, top = -0.32, -0.17, 0.750
    room.put("binder cover", (0.478, 0.306, 0.0035), x0, y0, top, "blue", 0.0010)
    for side in (-1, 1):
        # Its leaves: each a little shorter than the one under it, and all bent to the rings.
        for k in range(7):
            verts, faces, cols, out = [], [], 18, 0.0125 + 0.2170 * (1 - 0.006 * k)
            for i in range(cols + 1):
                u = i / cols
                px = side * (0.0125 + (out - 0.0125) * u)
                lift = 0.0042 + 0.0021 * k + 0.0060 * math.exp(-((u / 0.09) ** 2)) - 0.0016 * u
                curl = 0.0040 * max(u - 0.80, 0) ** 2 / 0.04 * (k == 6)
                for py in (-0.1440 + 0.0009 * (k % 3), 0.1440 - 0.0007 * (k % 2)):
                    verts.append((px, py, lift + curl))
            for i in range(cols):
                a = 2 * i
                faces.append((a, a + 2, a + 3, a + 1) if side > 0 else (a, a + 1, a + 3, a + 2))
            leaf = add("binder leaf", _mesh("binder leaf", verts, faces), room.mats["paper"], room.on(x0, y0, top))  # fmt: skip
            made = leaf.modifiers.new("Solidify", "SOLIDIFY")
            made.thickness, made.offset = 0.0011, -1.0
        for k, line in enumerate(MANUAL[side > 0]):
            left = x0 + (0.050 if side > 0 else -0.182)
            says = room.words(line, 0.0130 if k else 0.0160, left, y0 + 0.119 - k * 0.0195, top + (0.0168 if side > 0 else 0.0158), "ink", (0, side * 0.0075, 0))  # fmt: skip
            says.data.align_x = "LEFT"
    for y in (-0.090, 0.0, 0.090):
        ring = [(0.0145 * math.cos(a), 0.0145 * math.sin(a)) for a in np.linspace(0.05, math.pi - 0.05, 12)]  # fmt: skip
        tube("binder ring", [room.on(x0 + px, y0 + y, top + 0.0085 + pz) for px, pz in ring], 0.0013, room.mats["chrome"], 4)  # fmt: skip
    _cup(room, 0.24, -0.22, top)


def _cup(room, x, y, z):
    """China, with its foot, a lip as thin as china has, and dregs that have dried in rings."""
    cup = [(0.0, 0.0030), (0.0230, 0.0030), (0.0240, 0.0), (0.0275, 0.0), (0.0290, 0.0025), (0.0345, 0.0120), (0.0385, 0.0300), (0.0398, 0.0560), (0.0404, 0.0830),
           (0.0400, 0.0846), (0.0388, 0.0846), (0.0382, 0.0830), (0.0374, 0.0560), (0.0360, 0.0310), (0.0318, 0.0140), (0.0260, 0.0085), (0.0, 0.0078)]  # fmt: skip
    room.turned("cup", cup, x, y, z, "china", steps=56)
    room.turned("cup coffee", [(0.0326, 0.0170), (0.0320, 0.0167), (0, 0.0166)], x, y, z, "coffee", steps=40)  # fmt: skip
    for high, wide in ((0.0215, 0.0342), (0.0290, 0.0357)):
        room.turned("cup ring", [(wide, high), (wide - 0.0003, high + 0.0009)], x, y, z, "coffee", steps=40)  # fmt: skip
    ear = [(0.0385, 0.0700), (0.0520, 0.0735), (0.0640, 0.0640), (0.0650, 0.0480), (0.0560, 0.0330), (0.0375, 0.0270)]  # fmt: skip
    tube("cup ear", [room.on(x + r, y, z + h) for r, h in ear], 0.0040, room.mats["china"], 10)
    # And the ring another one left.
    room.turned("cup stain", [(0.0262, 0.0002), (0.0278, 0.0003), (0.0290, 0.0002)], x + 0.115, y - 0.055, z, "stain", steps=40)  # fmt: skip


def slope(room, foot, wide=1.112):
    """The front of the desk before the great machine. `foot`, the middle of its foot, in
    the scene; it leans as its sides do."""
    long, tilt = math.hypot(0.170, 0.228), math.atan2(0.170, 0.228)
    turn, rng = Matrix.Rotation(-tilt, 3, "X"), room.rng
    low = Vector(foot) + Vector((0, -0.020, 0.040))
    box("slope face", (wide, 0.010, long), low + turn @ Vector((0, 0.005, 0)), room.mats["grey"], 0.0, turn.to_euler())  # fmt: skip
    front = Front(low, turn, room.mats)
    for k in range(18):
        x, told = -0.500 + k * 0.0425 + (k // 6) * 0.020, None
        if rng.random() < 0.5:
            told = (0.1 + k * 0.05, BLINKS if rng.random() < 0.5 else STEADY, rng.random())
        front.pilot(x, 0.246, "neon" if told else "off", told, 1.10)
        front.words(str(k + 1), 0.0070, x, 0.2275)
    for row in range(2):
        for k in range(20):
            x, up = -0.500 + k * 0.0385 + (k // 5) * 0.014, 0.182 - row * 0.066
            front.switch(x, up, rng.random() < 0.5, 1.30)
            front.words(str(row * 20 + k + 1), 0.0062, x, up + 0.0245)
    for row in range(2):
        for k in range(4):
            x = -0.500 + (5 * k + 2) * 0.0385 + k * 0.014
            up = 0.156 - row * 0.066
            tube("switch line", [front.there(x + s * 0.092, up, 0.0002) for s in (-1, 1)], 0.0005, room.mats["ink"], 1)  # fmt: skip
            front.words("ABCDEFGH"[row * 4 + k], 0.0085, x, up - 0.0080)
    for k in range(3):
        front.knob(0.395 + k * 0.060, 0.050, 0.0150, 11, (2, 6, 9)[k])
    _meter(front, 0.445, 0.168, 0.150, 0.112, "V", 0.55, (0.1, STEADY, 0.0))
    front.plate(-0.120, 0.0290, 0.560, 0.030, f"{MAKER} · PUPITRE DE MANDO · CONTROL DESK", 0.0135)
    for x in (-0.540, 0.540):
        for up in (0.014, 0.142, 0.270):
            front.screw(x, up, None, 0.0, 1.15)
    front.done()


def binding(room, x, y, z, wide, deep):
    """The strip of metal round the edge of a desk's top."""
    rings = [(rounded(wide + 0.004, deep + 0.004, 0.010), 0.0), (rounded(wide + 0.004, deep + 0.004, 0.010), 0.024), (rounded(wide, deep, 0.009), 0.026)]  # fmt: skip
    return loft("desk edge", rings, room.mats["chrome"], room.on(x, y, z))
