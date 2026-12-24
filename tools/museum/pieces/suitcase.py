"""The computer that closed like a suitcase: its lid is the keyboard, and inside
there are two disk drives and a screen as big as a hand. It is on, and about to
start its round. Around 1982."""

import math

import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, emission, lathe, material, rod, smooth, text, tube

from pieces.parts import coiled, name_plate, outline_plate, rounded, screw

SHOT = dict(
    cam=((0.130, -0.980, 1.420), (0.004, -0.024, 0.950), 41),
    focus=(0.000, -0.060, 0.985),
    stop=13.0,
    torch=((-0.420, -0.860, 1.580), (0.000, -0.040, 0.950), 96, 30, 60),
    spill=0.12,
    moon=2.0,
    exposure=1.20,
    board=(0.105, 0.062, 0.010),
)

# The box, without the rim its lid closed on, and how much its feet lift it.
WIDE, DEEP, TALL, RIM = 0.500, 0.262, 0.214, 0.030
TILT = math.radians(10)
KEYS_TILT = math.radians(5)
PAINT = (0.400, 0.335, 0.220)

# Letters of five dots by seven, by columns, the lowest bit on top: what screens
# had then.
DOTS = {
    "-": "0808080808", ".": "0060600000", "/": "2010080402", ">": "4122140800", ":": "0036360000",
    "0": "3E5149453E", "1": "00427F4000", "2": "4261514946", "4": "1814127F10", "5": "2745454539",
    "6": "3C4A494930", "7": "0171090503", "8": "3649494936", "9": "064949291E", "A": "7E1111117E",
    "B": "7F49494936", "C": "3E41414122", "D": "7F4141221C", "E": "7F49494941", "F": "7F09090901",
    "G": "3E4149497A", "H": "7F0808087F", "I": "00417F4100", "K": "7F08142241", "L": "7F40404040",
    "M": "7F020C027F", "N": "7F0408107F", "O": "3E4141413E", "P": "7F09090906", "R": "7F09192946",
    "S": "4649494931", "T": "01017F0101", "U": "3F4040403F", "V": "1F2040201F", "X": "6314081463",
    "Y": "0708700807", "Á": "7815161578", "#": "7F7F7F7F7F",
}  # fmt: skip
SCREEN = (
    "SLX PORTÁTIL 64K     1982",
    "",
    "A>DIR",
    "RONDA    COM    7K",
    "SALAS    DAT   45K",
    "LINTERNA DAT    8K",
    "PINGUINO TXT    9K",
    "  74589 BYTES LIBRES",
    "",
    "A>RONDA#",
)


def _hide():
    """Cloth soaked in vinyl over wood: small grains that shine a little, and pale
    where it has knocked against trains."""
    g = surfaces.Graph("suitcase hide")
    grain = g.noise(0.0022, 2.0, 0.5)
    fine = g.noise(0.0007, 2.0, 0.5)
    tone = g.blend(grain, (0.018, 0.034, 0.036), (0.030, 0.052, 0.054))
    worn = g.times(g.edges(0.0040), g.between(g.noise(0.012, 4.0, 0.6), 0.35, 0.70))
    tone = g.blend(worn, tone, (0.200, 0.175, 0.130))
    shader = g.principled(
        base_color=tone,
        roughness=g.plus(0.40, g.times(fine, 0.12)),
        normal=g.bump(grain, 0.00016, g.bump(fine, 0.00004)),
    )
    return g.done(g.dusted(shader, 0.34))


def materials():
    return {
        "hide": _hide(),
        "steel": surfaces.valve_metal("suitcase steel", (0.56, 0.56, 0.56), 1.0, 0.24),
        "panel": surfaces.painted_metal("suitcase panel", PAINT, 0.20, 0.26, 0.0030),
        # Thinner than what the other one looks for its edges in.
        "key panel": surfaces.painted_metal("suitcase key panel", PAINT, 0.14, 0.26, 0.0003),
        "black": surfaces.bakelite("drive black", (0.016, 0.015, 0.015), 0.26, 0.4),
        "dark": material("suitcase dark", (0.008, 0.008, 0.008), 0.7),
        "tube": material("phosphor", (0.020, 0.020, 0.017), 0.10),
        "glow": emission("amber letters", (1.0, 0.40, 0.055), 3.4),
        "lit": surfaces.pilot_lens("suitcase pilot", True),
        "unlit": surfaces.pilot_lens("suitcase pilot off", False),
        "ink": material("suitcase ink", (0.024, 0.020, 0.016), 0.55),
        "chalk": material("suitcase chalk", (0.66, 0.60, 0.46), 0.55),
        "key": surfaces.bakelite("suitcase key", (0.034, 0.023, 0.017), 0.22, 0.8),
        "pale key": surfaces.bakelite("suitcase pale key", (0.330, 0.275, 0.180), 0.22, 0.8),
        "accent": surfaces.bakelite("suitcase accent key", (0.420, 0.100, 0.014), 0.22, 0.8),
        "leather": surfaces.bakelite("suitcase leather", (0.125, 0.042, 0.014), 0.30, 0.9),
        "rubber": material("suitcase rubber", (0.018, 0.018, 0.018), 0.65),
        "vinyl": material("suitcase disk", (0.020, 0.020, 0.021), 0.48),
        "sleeve": surfaces.old_paper("suitcase sleeve", (0.70, 0.67, 0.58)),
        "blue": material("sticker blue", (0.020, 0.080, 0.190), 0.50),
        "red": material("sticker red", (0.330, 0.030, 0.020), 0.50),
        "yellow": material("sticker yellow", (0.520, 0.300, 0.040), 0.50),
        "brass": surfaces.brass("suitcase brass", 0.24),
    }


def build(at):
    mats = materials()
    x, y, z = at
    # It turns by its lower back edge.
    turn = Matrix.Rotation(-TILT, 3, "X")
    back = Vector((x, y + 0.262, z + 0.004))

    def by(px, py, pz=0.0):
        """In the box: across it, back from its middle and up from its floor."""
        return back + turn @ Vector((px, py - DEEP / 2, pz))

    face = turn @ Matrix.Rotation(math.pi / 2, 3, "X")

    def on(px, up, out=0.0):
        """On its front panel."""
        return by(px, -DEEP / 2 - out, up)

    _shell(mats, by, on, turn, face, z)
    _panel(mats, on, face)
    _screen(mats, on, face)
    for s in (-1, 1):
        _drive(mats, on, face, s)
        _pocket(mats, on, face, s)
    end = _keyboard(mats, Vector((x, y - 0.158, z)))
    port = on(0.0420, 0.0390, 0.0190)
    ways = [port, on(0.0450, 0.0370, 0.0420), Vector((x + 0.085, y - 0.034, z + 0.022)), Vector((x + 0.150, y - 0.036, z + 0.0085)),
            end + Vector((-0.010, 0.016, -0.006)), end]  # fmt: skip
    coiled("keyboard cord", ways, 0.0042, 0.00150, 0.0040, mats["black"])


def _shell(mats, by, on, turn, face, floor):
    rot = turn.to_euler()
    box("suitcase", (WIDE, DEEP, TALL), by(0, 0, 0), mats["hide"], 0.0160, rot)
    middle = TALL / 2
    hole = rounded(WIDE - 0.036, TALL - 0.036, 0.0060, 5)
    outline_plate(
        "rim",
        rounded(WIDE, TALL, 0.0160, 8),
        [hole],
        RIM + 0.018,
        mats["hide"],
        on(0, middle, -0.018),
        face.to_euler(),
        0.0026,
    )
    # Metal where it hits the ground, as on any suitcase.
    for sx in (-1, 1):
        for front in (True, False):
            # In front they can't be any wider than the rim.
            size, more = (0.0205, 0.0026) if front else (0.0360, 0.0014)
            for up in (0, 1):
                py = -DEEP / 2 - RIM + size / 2 - more if front else DEEP / 2 - size / 2 + more
                place = by(
                    sx * (WIDE / 2 - size / 2 + more), py, TALL - size + more if up else -more
                )
                box("corner", (size, size, size), place, mats["steel"], size * 0.46, rot)
        # Two latches on top, open.
        plate = by(sx * 0.165, -DEEP / 2 - RIM + 0.0200, TALL)
        box("latch", (0.0300, 0.0240, 0.0016), plate, mats["steel"], 0.0006, rot)
        up = (turn @ Matrix.Rotation(math.radians(38), 3, "X")).to_euler()
        box(
            "latch tongue",
            (0.0220, 0.0300, 0.0016),
            by(sx * 0.165, -DEEP / 2 - RIM + 0.0280, TALL + 0.0100),
            mats["steel"],
            0.0007,
            up,
        )
        rod(
            "latch hinge",
            0.0022,
            0.0260,
            by(sx * 0.165, -DEEP / 2 - RIM + 0.0160, TALL + 0.0022),
            mats["steel"],
            "X",
            0.0004,
            24,
        )
        # The legs that lift its front.
        top = by(sx * 0.205, -DEEP / 2 + 0.0040, 0.0)
        rod(
            "leg",
            0.0036,
            top.z - floor + 0.004,
            (top.x, top.y, (top.z + floor) / 2 + 0.002),
            mats["steel"],
            "Z",
            0.0004,
            24,
        )
        lathe(
            "leg tip",
            [(0, 0), (0.0062, 0), (0.0068, 0.0010), (0.0056, 0.0090), (0, 0.0090)],
            mats["rubber"],
            (top.x, top.y, floor),
            steps=28,
        )
    # The handle: leather round a wire, held by two rings.
    path = [
        (-0.078, 0.0060),
        (-0.070, 0.0230),
        (-0.046, 0.0320),
        (0.0, 0.0345),
        (0.046, 0.0320),
        (0.070, 0.0230),
        (0.078, 0.0060),
    ]
    tube("handle", [by(px, 0.010, TALL + pz) for px, pz in path], 0.0072, mats["leather"], 12)
    for s in (-1, 1):
        box(
            "handle plate",
            (0.0300, 0.0220, 0.0020),
            by(s * 0.080, 0.010, TALL),
            mats["steel"],
            0.0008,
            rot,
        )
        lathe("handle ring", [(0.0086, -0.0030), (0.0100, -0.0030), (0.0100, 0.0030), (0.0086, 0.0030), (0.0086, -0.0030)],
              mats["steel"], by(s * 0.078, 0.010, TALL + 0.0100), rot, 40)  # fmt: skip
        for px in (-0.0110, 0.0110):
            screw(
                mats["steel"],
                by(s * 0.080 + px, 0.010, TALL + 0.0020),
                0.0020,
                turn @ Vector((0, 0, 1)),
                px * 90,
                0.0009,
            )
    _stickers(mats, by, turn)


def _stickers(mats, by, turn):
    """Where it has been: the places this museum's other pieces come from."""
    top = TALL + 0.00012

    def stuck(px, py, spin):
        whole = turn @ Matrix.Rotation(math.radians(spin), 3, "Z")
        centre = by(px, py, top)
        return whole.to_euler(), lambda ax, ay, out=0.0: centre + whole @ Vector((ax, ay, out))

    rot, at = stuck(-0.158, 0.030, 9)
    lathe(
        "sticker", [(0.0330, 0), (0.0330, 0.00020), (0, 0.00020)], mats["blue"], at(0, 0), rot, 72
    )
    lathe(
        "sticker line",
        [(0.0304, 0), (0.0304, 0.00026), (0.0290, 0.00026), (0.0290, 0)],
        mats["chalk"],
        at(0, 0),
        rot,
        72,
    )
    text("sticker word", "BLETCHLEY", 0.0084, mats["chalk"], at(0, 0.0015, 0.00024), rot, 0.0001)
    text("sticker word", "1944", 0.0070, mats["chalk"], at(0, -0.0125, 0.00024), rot)
    rot, at = stuck(0.160, 0.040, -12)
    outline_plate(
        "sticker",
        rounded(0.0780, 0.0420, 0.0040, 5),
        [],
        0.00020,
        mats["yellow"],
        at(0, 0),
        rot,
        0.00005,
    )
    text("sticker word", "BERLÍN", 0.0150, mats["ink"], at(0, 0.0040, 0.00022), rot, 0.0002)
    text("sticker word", "12 · V · 1941", 0.0066, mats["ink"], at(0, -0.0120, 0.00022), rot)
    rot, at = stuck(0.185, -0.062, 14)
    outline_plate(
        "sticker",
        rounded(0.0560, 0.0260, 0.0030, 5),
        [],
        0.00022,
        mats["red"],
        at(0, 0),
        rot,
        0.00005,
    )
    text("sticker word", "HELSINKI", 0.0092, mats["chalk"], at(0, 0.0008, 0.00024), rot, 0.0001)


def _panel(mats, on, face):
    rot = face.to_euler()
    outline_plate(
        "panel",
        rounded(WIDE - 0.038, TALL - 0.038, 0.0050, 5),
        [],
        0.0024,
        mats["panel"],
        on(0, TALL / 2, 0),
        rot,
        0.0005,
    )
    way = on(0, 0, 1) - on(0, 0, 0)
    for px in (-0.222, 0.222):
        for up in (0.028, TALL - 0.028):
            screw(mats["steel"], on(px, up, 0.0024), 0.0024, way, px * 20 + up * 90, 0.0011)
    name_plate((0.0840, 0.0120), "SLX PORTÁTIL", 0.0066, on(0, 0.0620, 0.0024), rot, mats["brass"])
    # Two knobs, and two round sockets: what goes in and out of it.
    knob = [
        (0.0074, 0),
        (0.0074, 0.0014),
        (0.0062, 0.0020),
        (0.0058, 0.0090),
        (0.0050, 0.0098),
        (0, 0.0098),
    ]
    for px, es, en, spin in (
        (-0.0520, "BRILLO", "BRIGHT", 0.6),
        (-0.0200, "CONTRASTE", "CONTRAST", -0.5),
    ):
        lathe("knob", knob, mats["black"], on(px, 0.0400, 0.0024), rot, 40)
        mark = Vector((px + 0.0036 * math.sin(spin), 0.0400 + 0.0036 * math.cos(spin)))
        turned = (face @ Matrix.Rotation(-spin, 3, "Z")).to_euler()
        box(
            "knob mark",
            (0.0009, 0.0046, 0.0002),
            on(mark.x, mark.y, 0.0122),
            mats["chalk"],
            0.0,
            turned,
        )
        text("panel word", es, 0.0036, mats["ink"], on(px, 0.0281, 0.00245), rot)
        text("panel word", en, 0.0030, mats["ink"], on(px, 0.0238, 0.00245), rot)
    for px, es, en in ((0.0110, "MÓDEM", "MODEM"), (0.0420, "TECLADO", "KEYBOARD")):
        ring = [
            (0.0088, 0),
            (0.0088, 0.0018),
            (0.0080, 0.0026),
            (0.0068, 0.0026),
            (0.0068, 0.0004),
            (0, 0.0004),
        ]
        lathe("socket", ring, mats["steel"], on(px, 0.0390, 0.0024), rot, 48)
        lathe(
            "socket face",
            [(0.0068, 0), (0.0068, 0.0010), (0, 0.0010)],
            mats["dark"],
            on(px, 0.0390, 0.0024),
            rot,
            40,
        )
        for k in range(5):
            a = math.pi * k / 4
            spot = on(px + 0.0040 * math.cos(a), 0.0390 + 0.0040 * math.sin(a), 0.0034)
            lathe(
                "socket pin",
                [(0.0006, 0), (0.0006, 0.0002), (0, 0.0002)],
                mats["brass"],
                spot,
                rot,
                10,
            )
        text("panel word", es, 0.0036, mats["ink"], on(px, 0.0261, 0.00245), rot)
        if en != "MODEM":
            text("panel word", en, 0.0030, mats["ink"], on(px, 0.0218, 0.00245), rot)
    plug = [
        (0.0064, 0),
        (0.0064, 0.0100),
        (0.0056, 0.0110),
        (0.0042, 0.0120),
        (0.0036, 0.0170),
        (0, 0.0170),
    ]
    lathe("cord plug", plug, mats["black"], on(0.0420, 0.0390, 0.0030), rot, 40)


def _screen(mats, on, face):
    rot = face.to_euler()
    middle, wide, high = 0.1230, 0.1080, 0.0820
    bezel = rounded(wide + 0.0220, high + 0.0200, 0.0080, 8)
    outline_plate(
        "bezel",
        bezel,
        [rounded(wide - 0.0020, high - 0.0020, 0.0120, 10)],
        0.0110,
        mats["black"],
        on(0, middle, 0.0020),
        rot,
        0.0016,
    )

    def bulge(px, py):
        return 0.0074 - 0.0052 * ((px / (wide / 2)) ** 2 + (py / (high / 2)) ** 2) / 2

    across, up = 40, 30
    verts, faces = [], []
    for j in range(up + 1):
        for i in range(across + 1):
            px, py = (i / across - 0.5) * wide, (j / up - 0.5) * high
            verts.append((px, py, bulge(px, py)))
    for j in range(up):
        for i in range(across):
            a = j * (across + 1) + i
            faces.append((a, a + 1, a + across + 2, a + across + 1))
    place = on(0, middle, 0.0020)
    add("tube face", smooth(_mesh("tube face", verts, faces), 60), mats["tube"], place, rot)
    # What it says, dot by dot.
    cell_w, cell_h, dot = 0.00365, 0.00660, (0.00054, 0.00068)
    verts, faces = [], []
    left, top = -cell_w * 25 / 2, cell_h * len(SCREEN) / 2 - 0.0010
    for row, line in enumerate(SCREEN):
        for column, letter in enumerate(line):
            if letter == " ":
                continue
            code = DOTS[letter]
            for i in range(5):
                bits = int(code[2 * i : 2 * i + 2], 16)
                for j in range(7):
                    if not bits >> j & 1:
                        continue
                    px = left + column * cell_w + (i + 0.5) * 0.00062
                    py = top - row * cell_h - (j + 0.5) * 0.00076
                    out = bulge(px, py) + 0.00010
                    n = len(verts)
                    w, h = dot[0] / 2, dot[1] / 2
                    verts += [
                        (px - w, py - h, out),
                        (px + w, py - h, out),
                        (px + w, py + h, out),
                        (px - w, py + h, out),
                    ]
                    faces.append((n, n + 1, n + 2, n + 3))
    add("screen letters", _mesh("screen letters", verts, faces), mats["glow"], place, rot)


def _drive(mats, on, face, s):
    rot = face.to_euler()
    px, up, wide, high = s * 0.1500, 0.1420, 0.1460, 0.0800
    slot = [
        (-0.0665, 0.0050),
        (0.0665, 0.0050),
        (0.0665, 0.0098),
        (0.0140, 0.0098),
        (0.0100, 0.0190),
        (-0.0100, 0.0190),
        (-0.0140, 0.0098),
        (-0.0665, 0.0098),
    ]
    outline_plate(
        "drive",
        rounded(wide, high, 0.0030, 5),
        [slot],
        0.0100,
        mats["black"],
        on(px, up, 0.0022),
        rot,
        0.0008,
    )
    box("drive slot", (0.1360, 0.0180, 0.0030), on(px, up + 0.0115, 0.0026), mats["dark"], 0.0, rot)
    # The lever: down in the one that has a disk in.
    shut = s < 0
    lean = face @ Matrix.Rotation(math.radians(0 if shut else -58), 3, "X")
    hinge = on(px, up + 0.0205, 0.0128)
    box(
        "lever",
        (0.0300, 0.0250, 0.0050),
        hinge + lean @ Vector((0, -0.0125, -0.0010)),
        mats["black"],
        0.0014,
        lean.to_euler(),
    )
    rod("lever pin", 0.0028, 0.0340, hinge, mats["steel"], "X", 0.0004, 24)
    lens = [(0.0026, 0), (0.0026, 0.0010), (0.0018, 0.0022), (0, 0.0026)]
    lathe(
        "drive light",
        lens,
        mats["lit" if shut else "unlit"],
        on(px - 0.0600, up - 0.0290, 0.0120),
        rot,
        32,
    )
    text(
        "drive word",
        "A" if shut else "B",
        0.0110,
        mats["chalk"],
        on(px + 0.0600, up - 0.0280, 0.01226),
        rot,
        0.0002,
    )
    text("drive word", "SLX 5¼", 0.0042, mats["chalk"], on(px - 0.0440, up - 0.0290, 0.01226), rot)


def _pocket(mats, on, face, s):
    """Under each drive, a place for its disks."""
    rot = face.to_euler()
    px, up, wide, high = s * 0.1500, 0.0580, 0.1460, 0.0660
    outline_plate("pocket", rounded(wide, high, 0.0030, 5), [rounded(wide - 0.0120, high - 0.0120, 0.0020, 4)], 0.0080, mats["black"],
                  on(px, up, 0.0022), rot, 0.0008)  # fmt: skip
    box(
        "pocket floor",
        (wide - 0.0110, high - 0.0110, 0.0004),
        on(px, up, 0.0026),
        mats["dark"],
        0.0,
        rot,
    )
    disks = (
        (("sleeve", -3, 0.0), ("vinyl", 2, 0.0016))
        if s < 0
        else (("vinyl", 3, 0.0), ("sleeve", -2, 0.0014), ("vinyl", 1, 0.0030))
    )
    for k, (kind, spin, out) in enumerate(disks):
        lean = (face @ Matrix.Rotation(math.radians(spin), 3, "Z")).to_euler()
        off = -0.0060 - 0.0040 * k
        outline_plate(
            "pocket disk",
            rounded(0.1260, 0.0400, 0.0016, 4),
            [],
            0.0013,
            mats[kind],
            on(px + 0.0015 * spin, up + off, 0.0032 + out),
            lean,
            0.0002,
        )
    label, words = ("yellow", "VIAJE") if s < 0 else ("blue", "COPIA 2")
    lean = (face @ Matrix.Rotation(math.radians(disks[-1][1]), 3, "Z")).to_euler()
    out = 0.0032 + disks[-1][2] + 0.0013
    outline_plate(
        "pocket label",
        rounded(0.0520, 0.0180, 0.0010, 4),
        [],
        0.00015,
        mats["sleeve"],
        on(px - 0.0260, up - 0.0040, out),
        lean,
        0.00004,
    )
    outline_plate(
        "pocket band",
        rounded(0.0520, 0.0036, 0.0006, 3),
        [],
        0.0002,
        mats[label],
        on(px - 0.0260, up + 0.0032, out),
        lean,
        0.00004,
    )
    text(
        "pocket word",
        words,
        0.0070,
        mats["ink"],
        on(px - 0.0260, up - 0.0062, out + 0.00020),
        lean,
        0.0001,
    )


def _keyboard(mats, middle):
    """What was its lid."""
    turn = Matrix.Rotation(KEYS_TILT, 3, "X")
    rot = turn.to_euler()
    deep, tall = 0.1960, 0.0260

    def on(px, py, pz=0.0):
        return middle + Vector((0, 0, 0.0100)) + turn @ Vector((px, py, pz))

    box("lid", (WIDE, deep, tall), on(0, 0, 0), mats["hide"], 0.0120, rot)
    for sx in (-1, 1):
        for sy in (-1, 1):
            size = 0.0270
            place = on(
                sx * (WIDE / 2 - size / 2 + 0.0014), sy * (deep / 2 - size / 2 + 0.0014), -0.0010
            )
            box("lid corner", (size, size, tall + 0.0020), place, mats["steel"], 0.0126, rot)
    outline_plate(
        "key panel",
        rounded(0.4440, 0.1460, 0.0050, 5),
        [],
        0.0016,
        mats["key panel"],
        on(0, -0.0060, tall),
        rot,
        0.0004,
    )
    unit, left, top = 0.0212, -0.2060, tall + 0.0016
    # What comes before the letters, the letters and what comes after, with how
    # many keys wide each is.
    rows = (
        (None, "1 2 3 4 5 6 7 8 9 0 ' ¡", ("BORRA", 2.6, "pale key")),
        (("TAB", 1.5), "Q W E R T Y U I O P `", ("", 2.1, "accent")),
        (("CTRL", 1.8), "A S D F G H J K L Ñ ´", ("INTRO", 1.8, "accent")),
        (("MAYÚS", 2.3), "Z X C V B N M , . -", ("MAYÚS", 2.3, "pale key")),
    )

    def key(px, row, units, word, kind, small=False):
        wide = units * unit - 0.0018
        py = 0.0500 - row * unit
        _key(mats, on(px, py, top), wide, unit - 0.0018, mats[kind], rot)
        ink = mats["chalk" if kind == "key" else "ink"]
        if word:
            text(
                "key word",
                word,
                0.0040 if small else 0.0078,
                ink,
                on(px, py - 0.0002, top + 0.01055),
                rot,
                0.0001,
            )

    for k, (before, letters, (word, units, kind)) in enumerate(rows):
        px = left
        if before:
            key(px + before[1] * unit / 2, k, before[1], before[0], "pale key", True)
            px += before[1] * unit
        for letter in letters.split():
            key(px + unit / 2, k, 1, letter, "key")
            px += unit
        key(px + units * unit / 2, k, units, word, kind, True)
    key(left + 6.6 * unit, 4, 8.4, "", "pale key")
    key(left + 1.4 * unit, 4, 1.8, "ALT", "pale key", True)
    key(left + 11.8 * unit, 4, 1.8, "ESC", "pale key", True)
    for row, line in enumerate(("789-", "456+", "123=", "00.*")):
        for column, letter in enumerate(line):
            if row == 3 and column == 1:
                continue
            both = row == 3 and column == 0
            px = 0.1275 + column * unit + (unit / 2 if both else 0)
            kind = "pale key" if column == 3 else "key"
            key(px, row, 2 if both else 1, letter, kind)
    name_plate(
        (0.0800, 0.0110),
        "SLX · Nº 0029",
        0.0062,
        on(0.1590, -0.0370, tall + 0.0016),
        rot,
        mats["brass"],
    )
    return on(0.1960, deep / 2, tall * 0.5)


def _key(mats, place, wide, deep, mat, rot):
    """Wider at its foot, and its top a little hollow where the finger goes."""
    high, less = 0.0106, 0.0021
    verts, faces = [], []
    for low in (
        (wide / 2, deep / 2, 0.0),
        (wide / 2 - less * 0.7, deep / 2 - less * 0.7, high * 0.86),
        (wide / 2 - less, deep / 2 - less, high),
    ):
        w, d, z = low
        verts += [
            (px, py, z) for px, py in rounded(2 * w, 2 * d, 0.0016 if z < high * 0.5 else 0.0028, 4)
        ]
    count = len(verts) // 3
    for ring in range(2):
        for k in range(count):
            j = (k + 1) % count
            faces.append(
                (ring * count + k, ring * count + j, (ring + 1) * count + j, (ring + 1) * count + k)
            )
    n = len(verts)
    verts.append((0, 0, high - 0.0004))
    faces += [(2 * count + k, 2 * count + (k + 1) % count, n) for k in range(count)]
    add("key", smooth(_mesh("key", verts, faces), 50), mat, place, rot)
