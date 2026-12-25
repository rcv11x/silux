"""The first microprocessor, twice: as it was, under a magnifying glass, and ten
times larger with its lid off, to see the chip and the threads of gold that
join it to its legs. Around 1972."""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, lathe, material, rod, smooth, text, tube

from pieces.parts import MAKER, Facing, name_plate, outline_plate, rounded

SHOT = dict(
    cam=((0.085, -0.740, 1.290), (0.022, -0.014, 0.912), 49),
    focus=(-0.050, -0.030, 0.940),
    stop=14.0,
    torch=((-0.400, -0.780, 1.520), (0.000, -0.010, 0.930), 74, 26, 60),
    spill=0.12,
    moon=2.0,
    exposure=1.20,
    board=(0.020, 0.016, 0.056),
)

# Ten times larger than it was: its body, and how far apart its legs are.
BODY, PITCH = (0.2020, 0.0740, 0.0210), 0.0254
HOLE, CHIP = (0.0660, 0.0500), (0.0460, 0.0340)
RING, LID = (0.0820, 0.0640), (0.0775, 0.0600)
TILT = math.radians(23)


def _ceramic():
    """White alumina: matt, a little warm, with the grey a tweezer leaves."""
    g = surfaces.Graph("ceramic")
    grain = g.noise(0.0012, 4.0, 0.6)
    tone = g.blend(grain, (0.66, 0.63, 0.57), (0.74, 0.72, 0.66))
    marks = g.scan("Scratches005", "Opacity")
    tone = g.blend(g.times(marks, 0.35), tone, (0.30, 0.29, 0.28))
    rough = g.plus(0.40, g.times(grain, 0.12))
    shader = g.principled(base_color=tone, roughness=rough, normal=g.bump(grain, 0.00003))
    return g.done(g.dusted(shader, 0.12))


def _gold(name, rough):
    """Plated and matt: a mirror, at night, would only show the dark."""
    g = surfaces.Graph(name)
    handled = g.scan("Fingerprints002", "Opacity")
    fine = g.noise(0.0009, 3.0, 0.6)
    shader = g.principled(
        base_color=(0.92, 0.62, 0.22),
        metallic=0.84,
        roughness=g.plus(rough, g.times(handled, 0.16)),
        normal=g.bump(fine, 0.000012),
    )
    return g.done(g.dusted(shader, 0.14))


def _lens():
    """The magnifying glass: it bends what is seen through it, and lets by the
    light that goes to what is under it."""
    g = surfaces.Graph("lens")
    bends = g.node("BsdfGlass")
    bends.inputs["IOR"].default_value = 1.50
    bends.inputs["Roughness"].default_value = 0.0
    clear = g.node("BsdfTransparent")
    way = g.node("LightPath")
    return g.done(g.layer(way.outputs["Is Shadow Ray"], bends.outputs[0], clear.outputs[0]))


def materials():
    return {
        "ceramic": _ceramic(),
        "trace": material("tungsten", (0.105, 0.105, 0.110), 0.42, 0.6),
        "gold": _gold("plated gold", 0.24),
        "lid": _gold("lid gold", 0.20),
        "wire": surfaces.valve_metal("gold thread", (0.95, 0.68, 0.28), 1.0, 0.14),
        "silicon": surfaces.valve_metal("bare silicon", (0.30, 0.30, 0.34), 0.9, 0.16),
        # What grows on it: each layer of glass, its own colour.
        "field": material("field oxide", (0.030, 0.110, 0.105), 0.16, 0.35),
        "diffusion": material("diffusion", (0.200, 0.050, 0.135), 0.16, 0.35),
        "gate": material("gate", (0.300, 0.170, 0.050), 0.18, 0.40),
        "metal": material("chip aluminium", (0.660, 0.665, 0.680), 0.20, 1.0),
        "wood": surfaces.varnished_wood("chip wood", dark=0.50, dust=0.20),
        "velvet": surfaces.lining("chip velvet", (0.014, 0.012, 0.022)),
        "ink": material("chip ink", (0.030, 0.028, 0.030), 0.5),
        "brass": surfaces.brass("chip brass", 0.24),
        "lens": _lens(),
    }


def build(at):
    mats = materials()
    x, y, z = at
    foot = Vector((x - 0.070, y + 0.010, z))
    upright = (math.pi / 2, 0, 0)
    with Facing(foot, math.radians(8)):
        on, turn, front = _wedge(mats, foot, (0.268, 0.164), 0.0240)
        _packed(mats, on, turn, 1.0, 0.0480, open_=True)
        _lid(mats, on, turn, 0.0480 + BODY[2])
        words = "DIEZ VECES MAYOR · TEN TIMES LARGER"
        name_plate((0.176, 0.0170), words, 0.0068, front(0, 0.0138), upright, mats["brass"])
    small = Vector((x + 0.168, y - 0.076, z))
    with Facing(small, math.radians(-10)):
        on, turn, front = _wedge(mats, small, (0.086, 0.062), 0.0160)
        box("velvet", (0.066, 0.044, 0.0010), on(0, 0, 0), mats["velvet"], 0.0004, turn.to_euler())
        _packed(mats, on, turn, 0.1, 0.0046, open_=False)
        words = "TAMAÑO REAL · ACTUAL SIZE"
        name_plate((0.078, 0.0110), words, 0.0042, front(0, 0.0086), upright, mats["brass"])
        _magnifier(mats, small)


def _wedge(mats, foot, size, low):
    """A block that slopes towards whoever looks. Gives how to place things on
    its slope, how it is turned and how to place them on its front."""
    wide, deep = size
    low += deep * 0.02
    high = low + deep * math.tan(TILT)
    verts = [(-wide / 2, -deep / 2, 0), (wide / 2, -deep / 2, 0), (wide / 2, deep / 2, 0), (-wide / 2, deep / 2, 0),
             (-wide / 2, -deep / 2, low), (wide / 2, -deep / 2, low), (wide / 2, deep / 2, high),
             (-wide / 2, deep / 2, high)]  # fmt: skip
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    bevel = min(size) * 0.022
    add("wedge", smooth(_mesh("wedge", verts, faces)), mats["wood"], foot, (0, 0, 0), bevel)
    turn = Matrix.Rotation(TILT, 3, "X")
    middle = foot + Vector((0, 0, (low + high) / 2))

    def on(px, py, pz):
        return middle + turn @ Vector((px, py, pz))

    def front(px, pz):
        return foot + Vector((px, -deep / 2, pz))

    return on, turn, front


def _tiles(name, tiles, low, high, mat, place, rot):
    """Flat tiles, each its middle and its size, as one shape."""
    verts, faces = [], []
    for px, py, w, h in tiles:
        n = len(verts)
        for z in (low, high):
            verts += [(px - w / 2, py - h / 2, z), (px + w / 2, py - h / 2, z),
                      (px + w / 2, py + h / 2, z), (px - w / 2, py + h / 2, z)]  # fmt: skip
        faces += [(n + 4, n + 5, n + 6, n + 7)]
        faces += [(n + k, n + (k + 1) % 4, n + 4 + (k + 1) % 4, n + 4 + k) for k in range(4)]
    return add(name, _mesh(name, verts, faces), mat, place, rot)


def _packed(mats, on, turn, scale, lift, open_):
    """The whole of it, `lift` over its board: two layers of ceramic, the legs
    brazed to its sides and, with it `open_`, what the lid hid."""
    long, deep, thick = (each * scale for each in BODY)
    rot = turn.to_euler()

    def by(px, py, pz=0.0):
        return on(px * scale, py * scale, lift + pz * scale)

    # A half round at the end of the first leg.
    notch = [(-long / 2 + 0.0062 * scale * math.sin(a), 0.0062 * scale * math.cos(a))
             for a in np.linspace(0, math.pi, 19)]  # fmt: skip
    square = rounded(long, deep, 0.0016 * scale, 4)
    split = next(k for k, (px, py) in enumerate(square) if px < 0 and py < 0)
    outline = square[:split] + notch + square[split:]
    half, bevel = thick / 2, 0.0005 * scale
    outline_plate(
        "body", outline, [], half - 0.0002 * scale, mats["ceramic"], by(0, 0, 0), rot, bevel
    )
    hole = [rounded(HOLE[0], HOLE[1], 0.0020, 5)] if open_ else []
    outline_plate("body", outline, hole, half, mats["ceramic"], by(0, 0, BODY[2] / 2), rot, bevel)
    top = BODY[2]
    # The ring the lid is soldered to.
    ring = [(px * scale, py * scale) for px, py in rounded(*RING, 0.0040, 6)]
    within = [
        [
            (px * scale, py * scale)
            for px, py in rounded(HOLE[0] + 0.0030, HOLE[1] + 0.0030, 0.0026, 5)
        ]
    ]
    outline_plate(
        "seal",
        ring,
        within if open_ else [],
        0.0006 * scale,
        mats["gold"],
        by(0, 0, top),
        rot,
        0.0001 * scale,
    )
    if not open_:
        cover = [(px * scale, py * scale) for px, py in rounded(*LID, 0.0030, 6)]
        outline_plate(
            "lid",
            cover,
            [],
            0.0024 * scale,
            mats["lid"],
            by(0, 0, top + 0.0006),
            rot,
            0.0006 * scale,
        )
    _traces(mats, by, rot, scale, top)
    _legs(mats, by, turn, scale, open_)
    if open_:
        _inside(mats, by, turn)
    for k, (word, size) in enumerate(((f"{MAKER} 0027", 0.0105), ("7234", 0.0080))):
        text(
            "mark",
            word,
            size * scale,
            mats["ink"],
            by(-0.0670, 0.0075 - k * 0.0140, top + 0.00004),
            rot,
            0.0002 * scale,
        )


def _traces(mats, by, rot, scale, top):
    """Grey tungsten under the glaze: from each leg to the ring."""
    lines, wide = [], 0.0020
    edge, across, up = BODY[1] / 2 - 0.0004, RING[0] / 2, RING[1] / 2
    for s in (-1, 1):
        for k in range(8):
            px = (k - 3.5) * PITCH
            if abs(px) < across:
                lines.append((px, s * (edge + up) / 2, wide, edge - up))
                continue
            # Past the ring's side: along the body and into it from there.
            level = up - 0.0040 - (3.5 - abs(k - 3.5)) * 0.0050
            start = math.copysign(across, px)
            lines.append((px, s * (edge + level) / 2, wide, edge - level + wide))
            lines.append(((px + start) / 2, s * level, abs(px - start), wide))
    lines = [tuple(each * scale for each in line) for line in lines]
    _tiles("trace", lines, 0.0, 0.00010 * scale, mats["trace"], by(0, 0, top), rot)


def _legs(mats, by, turn, scale, open_):
    outline = [(-0.0072, 0.0150), (-0.0072, -0.0060), (-0.0024, -0.0130), (-0.0024, -0.0440), (-0.0012, -0.0475),
               (0.0012, -0.0475), (0.0024, -0.0440), (0.0024, -0.0130), (0.0072, -0.0060), (0.0072, 0.0150)]  # fmt: skip
    outline = [(px * scale, pz * scale) for px, pz in outline]
    stand = (turn @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
    for s in (-1, 1):
        for k in range(8):
            px, py = (k - 3.5) * PITCH, s * (BODY[1] / 2 + 0.0013) + 0.0013
            outline_plate(
                "leg", outline, [], 0.0026 * scale, mats["gold"], by(px, py), stand, 0.0003 * scale
            )
            if open_:
                ring = [
                    (0.0066, 0),
                    (0.0066, 0.0008),
                    (0.0058, 0.0014),
                    (0.0038, 0.0014),
                    (0.0034, 0.0),
                ]
                lathe(
                    "eyelet", ring, mats["brass"], by(px, py - 0.0013, -0.0480), turn.to_euler(), 32
                )


def _inside(mats, by, turn):
    """The chip on its bed of gold, and its sixteen threads."""
    rot = turn.to_euler()
    floor = BODY[2] / 2
    box(
        "bed",
        (HOLE[0] + 0.001, HOLE[1] + 0.001, 0.0008),
        by(0, 0, floor - 0.0004),
        mats["gold"],
        0.0001,
        rot,
    )
    # What each thread lands on: fingers round the edge.
    fingers, landings = [], []
    for s in (-1, 1):
        for k in range(8):
            across = (k - 3.5) * 0.0076
            landings.append((across, s * 0.0212))
            fingers.append((across, s * 0.0220, 0.0046, 0.0050))
    shelf = rounded(HOLE[0], HOLE[1], 0.0020, 5)
    room = rounded(CHIP[0] + 0.0060, CHIP[1] + 0.0040, 0.0010, 4)
    outline_plate("shelf", shelf, [room], 0.0044, mats["ceramic"], by(0, 0, floor), rot, 0.0002)
    _tiles("finger", fingers, 0.0, 0.0003, mats["gold"], by(0, 0, floor + 0.0044), rot)
    high = 0.0042
    box("chip", (*CHIP, high), by(0, 0, floor + 0.0004), mats["silicon"], 0.0002, rot)
    face = floor + 0.0004 + high
    pads = _circuit(mats, by(0, 0, face), rot)
    for (ax, ay), (bx, by_) in zip(pads, landings, strict=True):
        start, end = Vector((ax, ay, face + 0.0003)), Vector((bx, by_, floor + 0.0048))
        points = []
        for t in np.linspace(0, 1, 7):
            here = start.lerp(end, t)
            here.z += 0.0062 * math.sin(math.pi * t**0.72)
            points.append(by(*here))
        tube("thread", points, 0.00036, mats["wire"], 6)
        for spot, r in ((start, 0.00086), (end, 0.00070)):
            lathe("ball", [(r * 0.7, 0), (r, r * 0.4), (r * 0.8, r * 0.9), (0, r * 1.1)], mats["wire"],
                  by(spot.x, spot.y, spot.z - 0.0003), rot, 16)  # fmt: skip


def _circuit(mats, place, rot):
    """What is drawn on it, by layers. Gives where its sixteen pads are."""
    rng = np.random.default_rng(1971)
    # Drawn at this size, and made as large as it is.
    drawn = (0.0360, 0.0280)
    grow = (CHIP[0] / drawn[0], CHIP[1] / drawn[1])
    w, h = drawn[0] - 0.0010, drawn[1] - 0.0010
    field, diffusion, gate, metal = [(0, 0, w, h)], [], [], []
    pads = [((k - 3.5) * 0.0043, s * (h / 2 - 0.0014)) for s in (-1, 1) for k in range(8)]
    metal += [(px, py, 0.0020, 0.0020) for px, py in pads]
    # The two rails that feed it all, one inside the other.
    for inset, wide in ((0.0031, 0.00050), (0.0040, 0.00036)):
        rw, rh = w - 2 * inset + 0.0044, h - 2 * inset
        for s in (-1, 1):
            metal.append((0, s * rh / 2, rw, wide))
            metal.append((s * rw / 2, 0, wide, rh))
    for k, (px, py) in enumerate(pads):
        if k % 3 != 1:
            s = math.copysign(1, py)
            metal.append((px, py - s * 0.0014, 0.0004, 0.0016))
    # Sixteen registers of four bits, twice: what it remembers.
    for i in range(16):
        for j in range(12):
            px, py = -0.0148 + i * 0.00074, 0.0010 + j * 0.00062
            diffusion.append((px, py, 0.00050, 0.00034))
            gate.append((px + 0.00010, py, 0.00012, 0.00050))
    for j in range(13):
        metal.append((-0.00925, 0.00069 + j * 0.00062, 0.0120, 0.00011))
    # What it knows how to do: a net of lines with a knot here and there.
    for i in range(22):
        gate.append((0.0000 + i * 0.00046, 0.0045, 0.00013, 0.0076))
    for j in range(15):
        diffusion.append((0.0048, 0.0011 + j * 0.00050, 0.0104, 0.00016))
        for i in range(22):
            if rng.random() < 0.34:
                metal.append((i * 0.00046, 0.0011 + j * 0.00050, 0.00024, 0.00024))
    # Four slices that add, each the same as the one before.
    for k in range(4):
        left = -0.0148 + k * 0.0042
        base = np.random.default_rng(4)
        for _j in range(34):
            px, py = left + base.uniform(0.0002, 0.0036), base.uniform(-0.0088, -0.0010)
            long = base.uniform(0.0004, 0.0014)
            which = (diffusion, gate, metal)[base.integers(3)]
            which.append(
                (px, py, long, 0.00020) if base.random() < 0.5 else (px, py, 0.00020, long)
            )
        metal.append((left + 0.0039, -0.0049, 0.00022, 0.0080))
    # What counts and what decides, with nothing that repeats.
    for _k in range(150):
        px, py = rng.uniform(0.0030, 0.0142), rng.uniform(-0.0088, -0.0008)
        long = rng.uniform(0.0004, 0.0022)
        which = (diffusion, gate, metal)[rng.integers(3)]
        which.append((px, py, long, 0.00018) if rng.random() < 0.5 else (px, py, 0.00018, long))
    for j in range(5):
        metal.append((-0.0002, -0.0003 - j * 0.00030, 0.0290, 0.00014))
    # Who drew it signed on it, in the corner.
    for j, row in enumerate(("01111", "10000", "10000", "01110", "00001", "00001", "11110")):
        for i, on in enumerate(row):
            if on == "1":
                metal.append(
                    (0.0119 + i * 0.00030, 0.0004 - 0.0083 + (6 - j) * 0.00030, 0.00026, 0.00026)
                )
    level = 0.0
    for name, tiles, tall in (("field", field, 0.00006), ("diffusion", diffusion, 0.00006),
                              ("gate", gate, 0.00008), ("metal", metal, 0.00012)):  # fmt: skip
        tiles = [(px * grow[0], py * grow[1], a * grow[0], b * grow[1]) for px, py, a, b in tiles]
        _tiles(name, tiles, level, level + tall, mats[name], place, rot)
        level += tall if name == "field" else tall * 0.5
    return [(px * grow[0], py * grow[1]) for px, py in pads]


def _lid(mats, on, turn, level):
    """Off, and leaning on the right half of the body."""
    lean = (
        turn
        @ Matrix.Rotation(math.radians(-14), 3, "Z")
        @ Matrix.Rotation(math.radians(-21), 3, "Y")
    )
    outline_plate("lid", rounded(*LID, 0.0030, 6), [], 0.0024, mats["lid"],
                  on(0.0850, -0.0040, level + 0.0165), lean.to_euler(), 0.0006)  # fmt: skip


def _magnifier(mats, foot):
    """A lens on a jointed arm, over the real one."""
    base = foot + Vector((0.082, 0.020, 0))
    lathe("stand", [(0, 0), (0.0300, 0), (0.0310, 0.0010), (0.0310, 0.0050), (0.0290, 0.0066), (0.0120, 0.0084),
                    (0.0085, 0.0110), (0.0060, 0.0150), (0, 0.0150)], mats["brass"], base, steps=96)  # fmt: skip
    top = base + Vector((0, 0, 0.128))
    rod("pole", 0.0036, 0.118, base + Vector((0, 0, 0.0690)), mats["brass"], "Z", 0.0006)
    ball = [
        (0.0062 * math.cos(a), 0.0062 * math.sin(a))
        for a in np.linspace(-math.pi / 2, math.pi / 2, 21)
    ]
    lathe("joint", ball, mats["brass"], top, steps=48)
    # Where whoever reads the card looks through it, and as far as it needs to
    # be to show all of the chip, twice as large.
    middle = foot + Vector((0.0008, -0.0425, 0.0610))
    tilt = Matrix.Rotation(math.radians(60), 3, "X")
    r = 0.0310
    away = (top - middle) - tilt @ Vector((0, 0, 1)) * (top - middle).dot(tilt @ Vector((0, 0, 1)))
    grip = middle + away.normalized() * (r + 0.0050)
    tube("arm", [top, top.lerp(grip, 0.5) + Vector((0, 0, 0.004)), grip], 0.0026, mats["brass"], 12)
    lathe("joint", [(px * 0.75, pz * 0.75) for px, pz in ball], mats["brass"], grip, steps=40)
    ring = [(r - 0.0008, -0.0040), (r + 0.0026, -0.0040), (r + 0.0036, -0.0028), (r + 0.0036, 0.0028),
            (r + 0.0026, 0.0040), (r - 0.0008, 0.0040), (r - 0.0008, -0.0040)]  # fmt: skip
    lathe("lens ring", ring, mats["brass"], middle, tilt.to_euler(), 96)
    # Two caps of a big ball, back to back.
    curve = 0.0950
    bulge = curve - math.sqrt(curve**2 - r**2)
    arc = [
        (r * t, bulge - (curve - math.sqrt(curve**2 - (r * t) ** 2))) for t in np.linspace(0, 1, 24)
    ]
    profile = [(px, -pz) for px, pz in arc] + [(px, pz) for px, pz in reversed(arc[:-1])]
    lathe("lens", profile, mats["lens"], middle, tilt.to_euler(), 96)
