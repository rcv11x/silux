"""A valve radio of the fifties, made up: walnut with a cloth front, a dial of black
glass lit from behind and a magic eye, the green lamp that closed as a station
came in. Its needle is on 745.89 kHz."""

import math

import surfaces
from mathutils import Vector
from shapes import _mesh, add, box, emission, lathe, material, rod, smooth, text, thin_glass, tube

from pieces.parts import key_cap, outline_plate, rounded

WIDE, TALL, DEEP = 0.420, 0.262, 0.180
FEET = 0.007
UPRIGHT = (math.pi / 2, 0, 0)
BEHIND = (math.pi / 2, 0, math.pi)
# The medium wave's scale, in kHz, and where it lies on the glass.
LOW, HIGH, SPAN, START = 530, 1600, 0.262, -0.118
NEEDLE = 745.89


def materials():
    return {
        "wood": surfaces.varnished_wood("radio wood", 0.52, 0.14),
        "cloth": surfaces.lining("radio cloth", (0.200, 0.128, 0.056), 0.06),
        "brass": surfaces.brass("radio brass", 0.14),
        "knob": surfaces.bakelite("radio knob", (0.030, 0.014, 0.008), 0.20, 0.6),
        "ivory": surfaces.bakelite("radio ivory", (0.250, 0.190, 0.105), 0.16, 0.5),
        "glass": material("radio dial", (0.010, 0.009, 0.008), 0.07),
        "dark": material("radio dark", (0.012, 0.010, 0.009), 0.80),
        "fibre": material("radio fibre", (0.085, 0.050, 0.028), 0.85),
        "rubber": material("radio foot", (0.015, 0.015, 0.015), 0.70),
        "cable": surfaces.bakelite("radio cable", (0.034, 0.022, 0.015), 0.20, 0.3),
        "letters": emission("dial letters", (1.0, 0.52, 0.17), 0.95),
        "lines": emission("dial lines", (1.0, 0.46, 0.13), 0.55),
        "needle": emission("dial needle", (1.0, 0.050, 0.010), 1.7),
        "eye": emission("magic eye", (0.030, 1.0, 0.220), 1.5),
        "shut": emission("magic eye shade", (0.010, 0.300, 0.070), 0.22),
        "valve": emission("radio valve", (1.0, 0.170, 0.018), 1.3),
        "pane": thin_glass("eye glass"),
    }


def build(at):
    """Standing on `at`, the middle of its foot, and looking to -Y."""
    mats = materials()
    x, y, z = at

    def on(px, up, out=0.0):
        """A place of its front: across, up from its foot, and out of it."""
        return Vector((x + px, y - DEEP / 2 - out, z + FEET + up))

    _box(mats, on)
    _dial(mats, on)
    _eye(mats, on, (0.0, 0.1905))
    _back(mats, on)
    for px in (-0.165, 0.165):
        for back in (0.030, 0.150):
            foot = on(px, 0.0, -back) - Vector((0, 0, FEET / 2 - 0.0005))
            rod("radio foot", 0.011, FEET + 0.001, foot, mats["rubber"], "Z", 0.001, 24)


def _box(mats, on):
    outline = rounded(WIDE, TALL, 0.040, 12)
    hole = rounded(WIDE - 0.028, TALL - 0.028, 0.029, 12)
    middle = TALL / 2
    outline_plate(
        "radio", outline, [hole], DEEP, mats["wood"], on(0, middle, -DEEP), UPRIGHT, 0.0045
    )
    inside = rounded(WIDE - 0.027, TALL - 0.027, 0.0295, 12)
    outline_plate("baffle", inside, [], 0.006, mats["dark"], on(0, middle, -0.022), UPRIGHT, 0.0004)
    # The cloth, over what is left of the front, stretched on a board.
    cloth = [
        (px, max(py, 0.1255 - middle)) for px, py in rounded(WIDE - 0.032, TALL - 0.032, 0.026, 12)
    ]
    outline_plate(
        "cloth", cloth, [], 0.0030, mats["cloth"], on(0, middle, -0.0165), UPRIGHT, 0.0008
    )
    # And under it, a panel of the same wood as the box.
    panel = [
        (px, min(py, 0.1225 - middle)) for px, py in rounded(WIDE - 0.032, TALL - 0.032, 0.026, 12)
    ]
    outline_plate("panel", panel, [], 0.0070, mats["wood"], on(0, middle, -0.0170), UPRIGHT, 0.0014)
    rail = (WIDE - 0.034, 0.0034, 0.0030)
    box("rail", rail, on(0, 0.1225, -0.0110), mats["brass"], 0.0008)
    for up in (0.1495, 0.1700, 0.2110, 0.2315):
        half = WIDE / 2 - 0.0165 - (0.007 if up > 0.225 else 0.0)
        rod("bar", 0.0014, half * 2, on(0, up, -0.0105), mats["brass"], "X", 0.0003, 12)
    # The knobs, fluted for the fingers, and the keys that change the band.
    for side in (-1, 1):
        _knob(mats, on(side * 0.1500, 0.0345, -0.0100), side)
    for k in range(5):
        pressed = 0.0032 if k == 1 else 0.0
        key_cap(
            on((k - 2) * 0.0262, 0.0335, -0.0105 - pressed), 0.0225, 0.0150, mats["ivory"], UPRIGHT
        )


def _knob(mats, at, side):
    steps, r = 192, 0.0190
    flutes = [
        (
            (r + 0.00045 * math.cos(2 * math.pi * k * 32 / steps))
            * math.cos(2 * math.pi * k / steps),
            (r + 0.00045 * math.cos(2 * math.pi * k * 32 / steps))
            * math.sin(2 * math.pi * k / steps),
        )
        for k in range(steps)
    ]
    outline_plate("knob", flutes, [], 0.0150, mats["knob"], at, UPRIGHT, 0.0016)
    skirt = [(0.0225, 0), (0.0225, 0.0010), (0.0212, 0.0024), (0.0188, 0.0028)]
    lathe("knob skirt", skirt, mats["knob"], at, UPRIGHT, 64)
    cap = [(0.0140, 0.0150), (0.0140, 0.0157), (0.0132, 0.0163), (0.0040, 0.0158), (0, 0.0157)]
    lathe("knob cap", cap, mats["brass"], at, UPRIGHT, 64)
    turn = -0.7 * side
    mark = at + Vector((0.0085 * math.sin(turn), -0.0162, 0.0085 * math.cos(turn)))
    box("knob mark", (0.0011, 0.0070, 0.0004), mark, mats["dark"], 0.0, (math.pi / 2, -turn, 0))


def _dial(mats, on):
    wide, tall, middle = 0.3480, 0.0560, 0.0900
    rim = rounded(wide + 0.0070, tall + 0.0070, 0.0065, 6)
    outline_plate(
        "dial rim", rim, [rounded(wide, tall, 0.0040, 6)], 0.0034, mats["brass"],
        on(0, middle, -0.0102), UPRIGHT, 0.0010,
    )  # fmt: skip
    outline_plate(
        "dial glass", rounded(wide + 0.0004, tall + 0.0004, 0.0040, 6), [], 0.0020, mats["glass"],
        on(0, middle, -0.0102), UPRIGHT, 0.0004,
    )  # fmt: skip
    out = -0.0102 + 0.00215

    def place(khz):
        return START + SPAN * (khz - LOW) / (HIGH - LOW)

    def word(words, size, px, up, mat="letters", bold=0.0):
        made = text("dial word", words, size, mats[mat], on(px, middle + up, out), UPRIGHT, bold)
        made.data.resolution_u, made.data.extrude = 3, 0.0

    def line(px, up, long, thick):
        box(
            "dial line",
            (long, thick, 0.00008),
            on(px, middle + up, out),
            mats["lines"],
            0.0,
            UPRIGHT,
        )

    # Medium wave, its towns over it, and short wave under it.
    for khz in range(550, 1601, 25):
        tall_one = khz % 100 == 0
        line(
            place(khz),
            0.0062 + (0.0010 if tall_one else 0.0),
            0.0005,
            0.0050 if tall_one else 0.0028,
        )
    for khz in (600, 700, 800, 900, 1000, 1200, 1400, 1600):
        word(str(khz), 0.0062, place(khz), 0.0135, bold=0.00006)
    for town, khz in (("MADRID", 585), ("OSLO", 700), ("HELSINKI", 835), ("BOSTON", 985),
                      ("MANCHESTER", 1155), ("BUDAPEST", 1340), ("VIGO", 1510)):  # fmt: skip
        word(town, 0.0045, place(khz), 0.0212)
    line(place(1065), 0.0020, SPAN + 0.004, 0.0004)
    for k in range(37):
        long = k % 6 == 0
        line(
            START + SPAN * k / 36,
            -0.0030 - (0.0008 if long else 0.0),
            0.0005,
            0.0046 if long else 0.0026,
        )
    for k, mhz in enumerate((6, 7, 9, 12, 15, 18, 22)):
        word(str(mhz), 0.0056, START + SPAN * k / 6, -0.0100, bold=0.00005)
    for words, up in (("OM · MW", 0.0098), ("kHz", 0.0036), ("OC · SW", -0.0058), ("MHz", -0.0118)):
        word(words, 0.0046, -0.1500, up, bold=0.00004)
    word("SUPERHETERODINO · SUPERHETERODYNE", 0.0042, 0.0130, -0.0195, "lines")
    x = place(NEEDLE)
    box(
        "needle",
        (0.0011, 0.0480, 0.0010),
        on(x, middle, out + 0.0001),
        mats["needle"],
        0.0,
        UPRIGHT,
    )


def _eye(mats, on, where):
    """Nearly shut: it has found its station."""
    px, up = where
    at = on(px, up, -0.0136)
    bezel = [(0.0150, 0.0), (0.0205, 0.0), (0.0212, 0.0012), (0.0212, 0.0046), (0.0190, 0.0066),
             (0.0162, 0.0062), (0.0146, 0.0040), (0.0146, 0.0004)]  # fmt: skip
    lathe("eye rim", bezel, mats["brass"], at, UPRIGHT, 64)
    lathe("eye bottom", [(0.0150, 0.0005), (0, 0.0005)], mats["dark"], at, UPRIGHT, 48)
    open_by = math.radians(17)
    down = -math.pi / 2
    _fan(mats["eye"], at, 0.0046, 0.0132, down + open_by, down + 2 * math.pi - open_by, 0.0012)
    _fan(mats["shut"], at, 0.0046, 0.0132, down - open_by, down + open_by, 0.0011)
    cap = [(0.0050, 0.0012), (0.0050, 0.0022), (0.0038, 0.0032), (0, 0.0036)]
    lathe("eye cap", cap, mats["dark"], at, UPRIGHT, 32)
    dome = [(0.0146 * math.cos(a), 0.0040 + 0.0034 * math.sin(a)) for a in
            (math.pi / 2 * k / 8 for k in range(8))]  # fmt: skip
    lathe("eye glass", [*dome, (0, 0.0074)], mats["pane"], at, UPRIGHT, 48)


def _fan(mat, at, inner, outer, start, end, out):
    steps = max(int((end - start) / 0.10), 2)
    verts, faces = [], []
    for k in range(steps + 1):
        a = start + (end - start) * k / steps
        for r in (inner, outer):
            verts.append((r * math.cos(a), r * math.sin(a), out))
    for k in range(steps):
        faces.append((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2))
    add("eye fan", smooth(_mesh("eye fan", verts, faces)), mat, at, UPRIGHT)


def _back(mats, on):
    """Pressed board with slots, for the heat to leave, and what makes it."""
    wide, tall = WIDE - 0.029, TALL - 0.029
    slots = []
    for row in range(4):
        for column in range(5):
            px, py = (column - 2) * 0.064, 0.074 - row * 0.021
            slots.append([(px + a, py + b) for a, b in rounded(0.050, 0.0075, 0.0036, 4)])
    middle = on(0, TALL / 2, -DEEP + 0.0085)
    outline_plate(
        "radio back",
        rounded(wide, tall, 0.028, 12),
        slots,
        0.0026,
        mats["fibre"],
        middle,
        BEHIND,
        0.0004,
    )
    for px, tall in ((-0.105, 0.060), (-0.030, 0.072), (0.055, 0.052), (0.118, 0.066)):
        at = on(px, 0.110, -DEEP + 0.050)
        lathe(
            "radio valve",
            [(0, 0), (0.0055, 0.002), (0.0055, tall), (0, tall + 0.003)],
            mats["valve"],
            at,
            steps=12,
        )
        rod(
            "radio valve foot",
            0.014,
            0.020,
            at - Vector((0, 0, 0.012)),
            mats["dark"],
            "Z",
            steps=20,
        )
    # Its lead, down behind the desk.
    start = on(0.130, 0.035, -DEEP + 0.004)
    away = Vector((0, 1, 0))
    tube(
        "radio cable",
        [start, start + away * 0.030 + Vector((0.004, 0, -0.022)), start + away * 0.070 + Vector((0.012, 0, -0.0385)),
         start + Vector((0.020, 0.115, -0.0385))],
        0.0029,
        mats["cable"],
    )  # fmt: skip
