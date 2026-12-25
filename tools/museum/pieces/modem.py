"""The modem: a box with two rubber cups where the telephone's handset lies, and
listens and talks for the computer. The telephone is beside it, with nobody on
the line but the machine. Around 1975."""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, extruded, lathe, material, rod, smooth, text, tube

from pieces.parts import MAKER, Facing, coiled, outline_plate, rounded, screw, turned

SHOT = dict(
    cam=((0.075, -0.800, 1.265), (0.012, 0.010, 0.925), 40),
    focus=(-0.060, -0.080, 0.945),
    stop=13.0,
    torch=((-0.420, -0.800, 1.500), (0.000, 0.0, 0.930), 78, 27, 60),
    spill=0.12,
    moon=2.0,
    exposure=1.25,
    board=(0.016, 0.030, 0.042),
)

# The box: how wide, how tall, and its sloping front, from where to where.
WIDE, TALL, DEEP = 0.284, 0.066, 0.158
LOW, HIGH = (-DEEP / 2, 0.024), (-0.030, TALL)
SLOPE = math.atan2(HIGH[1] - LOW[1], HIGH[0] - LOW[0])
# Between the middles of a handset's two ends.
APART = 0.086
CUPS_Y = 0.026
FEET = 0.006
RED = (0.200, 0.009, 0.006)


def _rubber():
    """Black rubber that has been handled for years: greyer where it bends."""
    g = surfaces.Graph("cup rubber")
    grain = g.noise(0.0016, 4.0, 0.6)
    tone = g.blend(grain, (0.020, 0.019, 0.018), (0.040, 0.038, 0.035))
    tone = g.blend(g.times(g.corners(0.006), 0.6), tone, (0.085, 0.080, 0.072))
    rough = g.plus(0.52, g.times(grain, 0.14))
    shader = g.principled(base_color=tone, roughness=rough, normal=g.bump(grain, 0.00002))
    return g.done(g.dusted(shader, 0.45))


def _plastic():
    """The telephone's: one colour all through, polished by hands and with fine
    hairlines that only show in the light."""
    g = surfaces.Graph("telephone red")
    handled, marks = g.scan("Fingerprints002", "Opacity"), g.scan("Scratches005", "Opacity")
    rough = g.plus(g.plus(0.16, g.times(handled, 0.14)), g.times(marks, 0.10))
    tone = g.blend(g.times(g.corners(0.005), 0.5), RED, (0.070, 0.004, 0.003))
    shader = g.principled(base_color=tone, roughness=rough, normal=g.bump(marks, 0.00002))
    return g.done(g.dusted(shader, 0.22))


def materials():
    return {
        "shell": surfaces.painted_metal(
            "modem paint", (0.500, 0.420, 0.280), wear=0.30, dust=0.30, reach=0.0030
        ),
        "panel": surfaces.bakelite("modem panel", (0.030, 0.016, 0.010), 0.28, 0.6),
        "wood": surfaces.varnished_wood("modem wood", dark=0.50, dust=0.22, along="Y"),
        "rubber": _rubber(),
        "red": _plastic(),
        "wheel": surfaces.valve_metal("dial steel", (0.62, 0.61, 0.59), 1.0, 0.20),
        "ring": surfaces.old_paper("dial ring", (0.74, 0.70, 0.60)),
        "ink": material("modem ink", (0.022, 0.020, 0.018), 0.55),
        "chalk": material("modem chalk", (0.70, 0.64, 0.50), 0.55),
        "accent": material("modem accent", (0.420, 0.060, 0.024), 0.55),
        "steel": surfaces.valve_metal("modem steel", (0.48, 0.48, 0.48), 1.0, 0.24),
        "gold": surfaces.valve_metal("pin gold", (0.86, 0.60, 0.24), 1.0, 0.18),
        "dark": material("modem dark", (0.010, 0.010, 0.010), 0.7),
        "grey": surfaces.bakelite("plug grey", (0.105, 0.105, 0.100), 0.3, 0.5),
        "lit": surfaces.pilot_lens("modem pilot", True),
        "unlit": surfaces.pilot_lens("modem pilot off", False),
        "brass": surfaces.brass("modem brass", 0.26),
    }


def build(at):
    mats = materials()
    x, y, z = at

    def from_middle(px, py):
        return lambda qx, qy, qz=0.0: Vector((x + px + qx, y + py + qy, z + qz))

    turn = math.radians(9)
    modem, phone = from_middle(-0.110, -0.052), from_middle(0.205, 0.070)
    with Facing(modem(0, 0), turn):
        _box(mats, modem)
        _handset(mats, modem)
    with Facing(phone(0, 0), math.radians(-24)):
        _telephone(mats, phone)
    # The cord: out of the mouthpiece, down to the cloth and round to the back
    # of the telephone.
    about = Matrix.Rotation(turn, 3, "Z")
    start = modem(0, 0) + about @ Vector((-APART - 0.030, CUPS_Y, FEET + TALL + 0.040))
    ways = [(-0.262, -0.040, 0.092), (-0.302, -0.030, 0.040), (-0.318, 0.030, 0.0074),
            (-0.270, 0.125, 0.0068), (-0.130, 0.165, 0.0068), (0.010, 0.150, 0.0068),
            (0.105, 0.172, 0.0068), (0.180, 0.182, 0.014)]  # fmt: skip
    path = [start] + [Vector((x + a, y + b, z + c)) for a, b, c in ways]
    coiled("cord", path, 0.0050, 0.00165, 0.0043, mats["red"])
    _data_cable(mats, lambda px, py, pz=0.0: Vector((x + px, y + py, z + pz)))


def _slope(here):
    """Places on the sloping front: across it, up it and out of it."""
    c, s = math.cos(SLOPE), math.sin(SLOPE)

    def on(px, up, out=0.0):
        return here(px, LOW[0] + up * c - out * s, FEET + LOW[1] + up * s + out * c)

    return on


def _box(mats, here):
    outline = [(-DEEP / 2, 0), (DEEP / 2, 0), (DEEP / 2, TALL), HIGH, LOW]
    extruded("shell", outline, WIDE, mats["shell"], here(0, 0, FEET), 0.0035)
    more = 0.0034
    cheek = [
        (-DEEP / 2 - more, -0.001),
        (DEEP / 2 + more, -0.001),
        (DEEP / 2 + more, TALL + more),
        (HIGH[0] - more * 0.4, TALL + more),
        (-DEEP / 2 - more, LOW[1] + more * 0.6),
    ]
    for s in (-1, 1):
        place = here(s * (WIDE / 2 + 0.0062), 0, FEET)
        extruded("cheek", cheek, 0.0124, mats["wood"], place, 0.0026)
        for py in (-0.055, 0.055):
            lathe("foot", [(0, 0), (0.0080, 0), (0.0088, 0.0012), (0.0088, FEET), (0, FEET)],
                  mats["rubber"], here(s * 0.118, py, 0), steps=32)  # fmt: skip
        for py, pz in ((0.045, 0.022), (-0.045, 0.018)):
            screw(mats["steel"], here(s * (WIDE / 2 + 0.0124), py, FEET + pz), 0.0036,
                  (s, 0, 0), spin=py * 50 + s)  # fmt: skip
    # Slots over what gets warm inside.
    for k in range(9):
        at = here((k - 4) * 0.0062, CUPS_Y, FEET + TALL - 0.0001)
        box("slot", (0.0026, 0.044, 0.0003), at, mats["dark"], 0.0001)
    _front(mats, _slope(here))
    for s in (-1, 1):
        _cup(mats, here(s * APART, CUPS_Y, FEET + TALL))


def _front(mats, on):
    long = math.dist(LOW, HIGH)
    rot = (SLOPE, 0, 0)
    middle = long / 2 + 0.0004
    outline_plate("panel", rounded(WIDE - 0.022, long - 0.013, 0.0035), [], 0.0016, mats["panel"],
                  on(0, middle, 0.0), rot, 0.0004)  # fmt: skip
    top = 0.0017
    for px in (-0.125, 0.125):
        screw(mats["steel"], on(px, middle, top), 0.0024, on(0, 0, 1) - on(0, 0, 0), px * 9, 0.0012)
    # What it is doing: each pilot in its ring, over what it means.
    pilots = (
        (-0.098, "ENCENDIDO", "POWER", True),
        (-0.060, "PORTADORA", "CARRIER", True),
        (-0.022, "DATOS", "DATA", False),
    )
    for px, es, en, lit in pilots:
        at = on(px, middle + 0.0100, top)
        lathe("pilot ring", [(0.0062, 0), (0.0062, 0.0014), (0.0054, 0.0022), (0.0044, 0.0022), (0.0044, 0)],
              mats["steel"], at, rot, 48)  # fmt: skip
        dome = [
            (0.0043 * math.cos(a), 0.0008 + 0.0034 * math.sin(a))
            for a in np.linspace(0, math.pi / 2, 9)
        ]
        lathe("pilot", [(0.0043, 0), *dome], mats["lit" if lit else "unlit"], at, rot, 40)
        text("word", es, 0.0040, mats["chalk"], on(px, middle - 0.0052, top + 0.0001), rot, 0.00005)
        text("word", en, 0.0034, mats["chalk"], on(px, middle - 0.0112, top + 0.0001), rot)
    # Two switches: whether it answers or calls, and whether it hears itself.
    switches = (
        (0.028, "LLAMA\nCALL", "RESPONDE\nANSWER", 1),
        (0.066, "DÚPLEX\nFULL", "SEMI\nHALF", -1),
    )
    for px, over, under, way in switches:
        at = on(px, middle - 0.0005, top)
        nut = [(0.0056 * math.cos(math.radians(60 * k)), 0.0056 * math.sin(math.radians(60 * k)))
               for k in range(6)]  # fmt: skip
        outline_plate("nut", nut, [], 0.0018, mats["steel"], at, rot, 0.0003)
        lathe("bush", [(0.0036, 0), (0.0036, 0.0050), (0.0030, 0.0056), (0, 0.0056)], mats["steel"],
              at, rot, 32)  # fmt: skip
        lean = SLOPE - way * math.radians(17)
        bat = [
            (0.0012, 0.0),
            (0.0014, 0.004),
            (0.0026, 0.0135),
            (0.0025, 0.0155),
            (0.0014, 0.0170),
            (0, 0.0174),
        ]
        lathe("bat", bat, mats["steel"], on(px, middle - 0.0005, top + 0.0044), (lean, 0, 0), 32)
        text(
            "word", over, 0.0034, mats["chalk"], on(px, middle + 0.0190, top + 0.0001), rot, 0.00005
        )
        text(
            "word",
            under,
            0.0034,
            mats["chalk"],
            on(px, middle - 0.0150, top + 0.0001),
            rot,
            0.00005,
        )
    plate = on(0.1025, middle, top)
    outline_plate(
        "plate", rounded(0.032, 0.024, 0.0016), [], 0.0005, mats["brass"], plate, rot, 0.0002
    )
    outline_plate(
        "plate card", rounded(0.030, 0.022, 0.0010), [], 0.0008, mats["ring"], plate, rot, 0.0002
    )
    text(
        "name",
        f"{MAKER} 300",
        0.0060,
        mats["accent"],
        on(0.1025, middle + 0.0046, top + 0.00086),
        rot,
        0.0001,
    )
    text("name", "300 bits/s", 0.0038, mats["ink"], on(0.1025, middle - 0.0014, top + 0.00086), rot)
    text("name", "Nº 0031", 0.0034, mats["ink"], on(0.1025, middle - 0.0066, top + 0.00086), rot)


def _cup(mats, at):
    """Soft walls in folds, to close round any handset and keep the room out."""
    outside = [(0.0430, 0.0), (0.0430, 0.0026), (0.0418, 0.0040), (0.0385, 0.0046)]
    for k in range(3):
        z = 0.0050 + k * 0.0056
        outside += [
            (0.0362, z),
            (0.0358, z + 0.0010),
            (0.0384, z + 0.0026),
            (0.0386, z + 0.0036),
            (0.0364, z + 0.0052),
        ]
    lip = [(0.0376, 0.0232), (0.0396, 0.0252), (0.0400, 0.0268), (0.0392, 0.0282), (0.0374, 0.0286),
           (0.0350, 0.0274), (0.0336, 0.0240), (0.0332, 0.0100), (0.0310, 0.0076), (0.0, 0.0070)]  # fmt: skip
    lathe("cup", outside + lip, mats["rubber"], at, steps=96)


def _handset(mats, here):
    seat = FEET + TALL + 0.0078
    cap = [(0, 0), (0.0268, 0), (0.0300, 0.0014), (0.0315, 0.0050), (0.0316, 0.0205), (0.0310, 0.0222),
           (0.0296, 0.0228), (0.0294, 0.0238), (0.0304, 0.0244), (0.0306, 0.0275), (0.0296, 0.0300)]  # fmt: skip
    for s in (-1, 1):
        lathe("earpiece", cap, mats["red"], here(s * APART, CUPS_Y, seat), steps=96)
    # The handle: round over each end, flat and slim where the hand goes.
    bend, base, sides = 0.0360, seat + 0.0290, 40
    spine = []
    for a in np.linspace(0, math.pi / 2, 22):
        spine.append(
            (-APART + bend * (1 - math.cos(a)), base + bend * math.sin(a), math.pi / 2 - a, a)
        )
    flat = APART - bend
    for px in np.linspace(-flat, flat, 25)[1:-1]:
        up = 0.0050 * math.cos(math.pi * px / (2 * flat))
        lean = -0.0050 * math.pi / (2 * flat) * math.sin(math.pi * px / (2 * flat))
        spine.append((px, base + bend + up, math.atan(lean), math.pi / 2))
    spine += [(-px, pz, -way, a) for px, pz, way, a in reversed(spine[:22])]
    verts, faces = [], []
    for px, pz, way, a in spine:
        share = min(a / math.radians(78), 1.0)
        slim = share * share * (3 - 2 * share)
        across = 0.0296 + (0.0168 - 0.0296) * slim
        thick = 0.0296 + (0.0106 - 0.0296) * slim
        power = 2.0 + 1.0 * slim
        ahead = Vector((math.cos(way), 0, math.sin(way)))
        up = Vector((-ahead.z, 0, ahead.x))
        for k in range(sides):
            t = 2 * math.pi * k / sides
            c, s = math.cos(t), math.sin(t)
            one = math.copysign(abs(c) ** (2 / power), c) * across
            two = math.copysign(abs(s) ** (2 / power), s) * thick
            verts.append(Vector((px, 0, pz)) + Vector((0, 1, 0)) * one + up * two)
    for ring in range(len(spine) - 1):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(
                (ring * sides + k, ring * sides + j, (ring + 1) * sides + j, (ring + 1) * sides + k)
            )
    add("handle", smooth(_mesh("handle", verts, faces), 60), mats["red"], here(0, CUPS_Y, 0))
    lathe("strain relief", [(0.0046, 0), (0.0044, 0.006), (0.0036, 0.013), (0.0030, 0.015), (0, 0.015)],
          mats["rubber"], here(-APART - 0.0240, CUPS_Y, base + 0.0060), turned((-1, 0, 0.12)), 32)  # fmt: skip


# The telephone, from its foot up: how high, half its width, its front and its back.
SHELL = np.array(
    [
        (0.0040, 0.0960, -0.1060, 0.0960),
        (0.0070, 0.0990, -0.1090, 0.0990),
        (0.0130, 0.1000, -0.1100, 0.1000),
        (0.0230, 0.0990, -0.1070, 0.0990),
        (0.0600, 0.0880, -0.0650, 0.0910),
        (0.0880, 0.0790, -0.0330, 0.0850),
        (0.1000, 0.0750, -0.0195, 0.0820),
        (0.1050, 0.0715, -0.0145, 0.0790),
        (0.1078, 0.0665, -0.0095, 0.0745),
        (0.1088, 0.0600, -0.0030, 0.0690),
    ]
)


def _moulded():
    """The same, as round as a mould leaves it: no line where the front begins."""
    along = np.linalg.norm(np.diff(SHELL[:, [0, 2]], axis=0), axis=1)
    along = np.concatenate([[0], np.cumsum(along)])
    fine = np.linspace(0, along[-1], 240)
    around = np.hanning(35) / np.hanning(35).sum()
    found = []
    for column in SHELL.T:
        values = np.pad(np.interp(fine, along, column), 17, mode="edge")
        found.append(np.convolve(values, around, "valid"))
    return np.stack(found, axis=1)[::3]


def _telephone(mats, here):
    sides, verts, faces = 112, [], []
    levels = _moulded()
    for z, half, front, back in levels:
        for k in range(sides):
            a = 2 * math.pi * k / sides
            c, s = math.cos(a), math.sin(a)
            px = math.copysign(abs(c) ** (2 / 4.4), c) * half
            py = (front + back) / 2 + math.copysign(abs(s) ** (2 / 4.4), s) * (back - front) / 2
            verts.append((px, py, z))
    rings = len(levels)
    for ring in range(rings - 1):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(
                (ring * sides + k, ring * sides + j, (ring + 1) * sides + j, (ring + 1) * sides + k)
            )
    faces.append(tuple((rings - 1) * sides + k for k in range(sides)))
    add("telephone", smooth(_mesh("telephone", verts, faces), 35), mats["red"], here(0, 0, 0))
    box("telephone base", (0.186, 0.190, 0.0045), here(0, -0.004, 0.0020), mats["dark"], 0.0010)
    for px in (-0.075, 0.075):
        for py in (-0.080, 0.075):
            lathe(
                "foot",
                [(0, 0), (0.0080, 0), (0.0080, 0.0030), (0, 0.0030)],
                mats["rubber"],
                here(px, py, 0),
                steps=24,
            )
    # Where the handset would lie, and the two plungers that hang up.
    prong = [(-0.0330, 0), (0.0350, 0), (0.0356, 0.0220), (0.0325, 0.0262), (0.0285, 0.0252), (0.0225, 0.0130),
             (0.0150, 0.0092), (-0.0130, 0.0092), (-0.0205, 0.0130), (-0.0265, 0.0252), (-0.0305, 0.0262), (-0.0336, 0.0220)]  # fmt: skip
    for s in (-1, 1):
        extruded("prong", prong, 0.0220, mats["red"], here(s * 0.0520, 0.0350, 0.1055), 0.0036)
        rod(
            "plunger",
            0.0042,
            0.0160,
            here(s * 0.0520, 0.0360, 0.1220),
            mats["wheel"],
            "Z",
            0.0014,
            32,
        )
    _dial(mats, here)


def _dial(mats, here):
    z = 0.0585
    front = float(np.interp(z, SHELL[:, 0], SHELL[:, 2]))
    slope = math.atan2(0.0880 - 0.0230, -0.0330 + 0.1070)
    rot = (slope, 0, 0)
    c, s = math.cos(slope), math.sin(slope)

    def on(px, up, out=0.0):
        return here(px, front + up * c - out * s, z + up * s + out * c)

    lathe("dial seat", [(0.0470, -0.0140), (0.0470, 0.0016), (0.0462, 0.0030), (0.0440, 0.0036), (0, 0.0036)],
          mats["red"], on(0, 0), rot, 128)  # fmt: skip
    lathe(
        "dial ring",
        [(0.0425, 0.0), (0.0425, 0.0010), (0, 0.0010)],
        mats["ring"],
        on(0, 0, 0.0036),
        rot,
        96,
    )
    holes, reach = [], 0.0305
    for k in range(10):
        a = math.radians(62 + 29.0 * k)
        px, py = reach * math.cos(a), reach * math.sin(a)
        holes.append((px, py, 0.0066))
        digit = str((k + 1) % 10)
        text("digit", digit, 0.0092, mats["ink"], on(px, py, 0.00475), rot, 0.0002)
    steps = 120
    disc = [
        (0.0405 * math.cos(2 * math.pi * k / steps), 0.0405 * math.sin(2 * math.pi * k / steps))
        for k in range(steps)
    ]
    outline_plate("finger wheel", disc, holes, 0.0016, mats["wheel"], on(0, 0, 0.0075), rot, 0.0005)
    lathe(
        "dial post",
        [(0.012, 0), (0.012, 0.0032), (0, 0.0032)],
        mats["dark"],
        on(0, 0, 0.0045),
        rot,
        48,
    )
    lathe("card rim", [(0.0178, 0), (0.0178, 0.0012), (0.0166, 0.0020), (0.0154, 0.0016), (0.0154, 0)],
          mats["wheel"], on(0, 0, 0.0090), rot, 96)  # fmt: skip
    lathe(
        "card",
        [(0.0156, 0), (0.0156, 0.0007), (0, 0.0007)],
        mats["ring"],
        on(0, 0, 0.0091),
        rot,
        64,
    )
    # Whoever dials it by its letters gets a name.
    text("number", "745 89", 0.0072, mats["accent"], on(0, 0.0020, 0.0099), rot, 0.0002)
    text("number", "EXT. 0031", 0.0034, mats["ink"], on(0, -0.0052, 0.0099), rot)
    # The finger stop.
    a = math.radians(3)
    path = [
        (0.0455, 0.0030),
        (0.0440, 0.0088),
        (0.0400, 0.0116),
        (0.0340, 0.0112),
        (0.0290, 0.0102),
    ]
    tube(
        "finger stop",
        [on(r * math.cos(a), r * math.sin(a), out) for r, out in path],
        0.0014,
        mats["wheel"],
    )


def _data_cable(mats, here):
    """The other end of the talk: twenty-five pins that went to the computer."""
    outline = [(-0.0205, -0.0040), (0.0205, -0.0040), (0.0225, 0.0040), (-0.0225, 0.0040)]
    centre = here(-0.030, -0.206, 0.0010)
    with Facing(centre, math.radians(66)):

        def by(px, py, pz=0.0):
            return centre + Vector((px, py, pz))

        box("hood", (0.0500, 0.0330, 0.0150), by(0, 0.0170, 0), mats["grey"], 0.0030)
        box("hood neck", (0.0150, 0.0140, 0.0120), by(0, 0.0385, 0.0015), mats["grey"], 0.0030)
        flat = (math.pi / 2, 0, 0)
        outline_plate(
            "flange",
            rounded(0.0530, 0.0125, 0.0016),
            [],
            0.0012,
            mats["steel"],
            by(0, 0.0004, 0.0075),
            flat,
            0.0002,
        )
        outline_plate(
            "plug shell", outline, [], 0.0056, mats["steel"], by(0, -0.0006, 0.0075), flat, 0.0004
        )
        outline_plate("plug face", [(px * 0.94, pz * 0.84) for px, pz in outline], [], 0.0003, mats["dark"],
                      by(0, -0.0061, 0.0075), flat, 0.00005)  # fmt: skip
        for row, many in ((0.0015, 13), (-0.0015, 12)):
            for k in range(many):
                rod(
                    "pin",
                    0.00052,
                    0.0052,
                    by((k - (many - 1) / 2) * 0.00277, -0.0086, 0.0075 + row),
                    mats["gold"],
                    "Y",
                    0.0003,
                    12,
                )
        for s in (-1, 1):
            rod(
                "thumb screw",
                0.0030,
                0.0120,
                by(s * 0.0236, 0.0070, 0.0075),
                mats["steel"],
                "Y",
                0.0005,
                32,
            )
            rod(
                "thread",
                0.0013,
                0.0080,
                by(s * 0.0236, -0.0035, 0.0075),
                mats["steel"],
                "Y",
                0.0003,
                20,
            )
    tube(
        "data cable",
        [here(-0.069, -0.1886, 0.0085), here(-0.090, -0.1800, 0.0060), here(-0.170, -0.1880, 0.0046),
         here(-0.290, -0.1700, 0.0046), here(-0.352, -0.060, 0.0046), here(-0.350, 0.080, 0.0046), here(-0.285, 0.190, 0.0046), here(-0.150, 0.205, 0.0060), here(-0.105, 0.100, 0.0200),
         here(-0.112, 0.030, 0.0260)],
        0.0040,
        mats["grey"],
    )  # fmt: skip
