"""The memory stick: tiny, alone on its cushion, with its cap off; and beside it
the six floppy discs it took to carry as much. Around 2001."""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, emission, lathe, material, smooth, text, tube

from pieces import floppies
from pieces.parts import outline_plate, rounded, turned

SHOT = dict(
    cam=((0.018, -0.345, 1.095), (-0.006, -0.010, 0.880), 45),
    focus=(-0.040, -0.030, 0.902),
    stop=14.0,
    torch=((-0.360, -0.380, 1.240), (0.000, 0.0, 0.890), 21, 27, 60),
    spill=0.12,
    moon=2.0,
    exposure=1.10,
    board=(0.036, 0.034, 0.030),
)

CUSHION, HIGH = (0.165, 0.135), 0.0230


def _velvet():
    """Velvet: dark looked at straight, and light where it turns away."""
    g = surfaces.Graph("cushion velvet")
    pile = g.noise(0.00045, 3.0, 0.7)
    brushed = g.noise(0.022, 4.0, 0.6)
    tone = g.blend(brushed, (0.0040, 0.0060, 0.034), (0.0130, 0.0180, 0.080))
    tone = g.blend(g.times(pile, 0.35), tone, (0.0010, 0.0014, 0.010))
    aside = g.node("LayerWeight")
    aside.inputs["Blend"].default_value = 0.35
    edge = g.math("POWER", aside.outputs["Facing"], 2.2)
    tone = g.blend(g.times(edge, 0.70), tone, (0.050, 0.070, 0.240))
    shader = g.principled(
        base_color=tone, roughness=0.95, normal=g.bump(pile, 0.00012), sheen_weight=0.10,
        sheen_roughness=0.30, sheen_tint=(0.20, 0.28, 0.80), specular_ior_level=0.04,
    )  # fmt: skip
    return g.done(g.dusted(shader, 0.05))


def _plastic(name, tone, rough=0.20, clear=0.0):
    """Shiny plastic that has been in a pocket: fine scratches, no dust."""
    g = surfaces.Graph(name)
    marks = g.scan("Scratches003", "Opacity", wide=0.075)
    handled = g.scan("Fingerprints002", "Opacity", offset=(0.35, 0.2, 0.6), wide=0.16)
    shader = g.principled(
        base_color=tone,
        roughness=g.plus(g.plus(rough, g.times(marks, 0.30)), g.times(handled, 0.14)),
        ior=1.55,
        transmission_weight=clear,
        subsurface_weight=0.0 if clear else 0.15,
        subsurface_radius=(0.002, 0.002, 0.003),
        subsurface_scale=0.4,
        normal=g.bump(marks, 0.000012),
    )
    return g.done(shader)


def materials():
    return floppies.materials() | {
        "velvet": _velvet(),
        "cord": surfaces.braided_cloth("cushion cord", (0.62, 0.40, 0.12), (0.20, 0.11, 0.025), 10),
        "white shell": _plastic("stick white", (0.62, 0.63, 0.64)),
        "blue shell": _plastic("stick blue", (0.020, 0.110, 0.420), 0.12, 0.72),
        "silver": surfaces.valve_metal("stick silver", (0.62, 0.63, 0.65), 1.0, 0.20),
        "plug": surfaces.brushed_aluminium("stick plug", 0.0),
        "tongue": material("stick tongue", (0.70, 0.69, 0.66), 0.45),
        "gold": surfaces.valve_metal("stick gold", (0.95, 0.66, 0.24), 1.0, 0.18),
        "green": emission("stick led", (0.10, 1.0, 0.16), 5.0),
        "inside": material("stick inside", (0.012, 0.012, 0.013), 0.6),
        "badge": material("stick badge", (0.52, 0.53, 0.55), 0.34, 0.35),
        "letter": material("stick letter", (0.020, 0.060, 0.200), 0.5),
        "black cord": surfaces.braided_cloth(
            "lanyard", (0.050, 0.050, 0.054), (0.010, 0.010, 0.011), 12
        ),
        "red": floppies._shell("red shell", (0.300, 0.022, 0.018)),
        "black": floppies._shell("black shell", (0.018, 0.018, 0.020)),
        "green shell": floppies._shell("green shell", (0.030, 0.130, 0.060)),
    }


def build(at):
    mats = materials()
    rng = np.random.default_rng(2001)
    x, y, z = at
    middle = Vector((x - 0.062, y - 0.020, z))
    turn = Matrix.Rotation(math.radians(9), 3, "Z")
    _cushion(mats, middle, turn, rng)
    _stick(mats, middle, turn)
    _stack(mats, Vector((x + 0.098, y + 0.014, z)), rng)


def _shape(u, v):
    """How high the top of the cushion is at a place from -1 to 1 each way: it
    swells, its corners stay thin, and what is on it sinks in."""
    swell = ((1 - abs(u) ** 2.6) * (1 - abs(v) ** 2.6)) ** 0.42
    px, py = u * CUSHION[0] / 2, v * CUSHION[1] / 2
    # Along the stick, which lies aslant on it.
    c, s = math.cos(_SPIN), math.sin(_SPIN)
    along, across = px * c + py * s, -px * s + py * c
    near = math.exp(-((max(abs(along) - 0.024, 0) / 0.016) ** 2) - (across / 0.017) ** 2)
    folds = 0.0
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        dx, dy = u - sx, v - sy
        far = math.hypot(dx, dy)
        angle = math.atan2(dy * sy, dx * sx)
        folds += 0.055 * math.exp(-((far - 0.42) ** 2) / 0.045) * math.sin(angle * 11 + sx * 2 + sy)
    return HIGH * max(swell * (1 + folds) - 0.27 * near, 0.0)


_SPIN = math.radians(24)


def _cushion(mats, middle, turn, rng):
    wide, deep = CUSHION
    count = 120
    verts, faces = [], []

    def edge(u, v):
        """Its sides curve in, for its corners to stick out like ears."""
        pinch = 0.055
        return (
            u * (1 - pinch * (1 - v * v)) * wide / 2,
            v * (1 - pinch * (1 - u * u)) * deep / 2,
        )

    for part in (1, -1):
        base = len(verts)
        for i in range(count + 1):
            for j in range(count + 1):
                u, v = -1 + 2 * i / count, -1 + 2 * j / count
                px, py = edge(u, v)
                up = _shape(u, v) if part > 0 else -0.45 * HIGH * ((1 - u**4) * (1 - v**4)) ** 0.5
                verts.append(middle + turn @ Vector((px, py, 0.0110 + up)))
        for i in range(count):
            for j in range(count):
                a, b = base + i * (count + 1) + j, base + (i + 1) * (count + 1) + j
                quad = (a, b, b + 1, a + 1)
                faces.append(quad if part > 0 else tuple(reversed(quad)))
    add("cushion", smooth(_mesh("cushion", verts, faces), 85), mats["velvet"])
    around = []
    for k in range(160):
        t = k / 160 * 4
        side, share = int(t), (t - int(t)) * 2 - 1
        u, v = ((share, -1), (1, share), (-share, 1), (-1, -share))[side]
        px, py = edge(u, v)
        around.append(
            middle + turn @ Vector((px * 1.004, py * 1.004, 0.0110 + rng.normal(0, 0.00012)))
        )
    around.append(around[0])
    tube("piping", around, 0.0019, mats["cord"], 3)
    # A tassel at each corner.
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        px, py = edge(sx, sy)
        out = (turn @ Vector((sx, sy * 0.85, 0))).normalized()
        start = middle + turn @ Vector((px, py, 0)) + Vector((0, 0, 0.0110)) + out * 0.0020
        down = (out + Vector((0, 0, -0.55))).normalized()
        knot = [
            (0.0, -0.0036),
            (0.0030, -0.0024),
            (0.0038, 0.0),
            (0.0030, 0.0026),
            (0.0022, 0.0034),
        ]
        lathe("knot", knot, mats["cord"], start + down * 0.0030, turned(down), 32)
        for k in range(46):
            a, r = rng.uniform(0, 2 * math.pi), 0.0030 * math.sqrt(rng.random())
            basis = turned(down).to_matrix()
            off = basis @ Vector((r * math.cos(a), r * math.sin(a), 0))
            root = start + down * 0.0056 + off * 0.7
            end = root + down * 0.0060 + off * 1.1
            tip = end + (out * 0.55 + Vector((0, 0, -0.35))) * rng.uniform(0.008, 0.012) + off * 1.6
            tip.z = max(tip.z, middle.z + 0.0006 + rng.uniform(0, 0.0012))
            end.z = max(end.z, middle.z + 0.0010)
            tube("thread", [root, end, tip], 0.00034, mats["cord"], 5)


def _stick(mats, middle, turn):
    """Its body in two shells with a seam between them, its plug, its little
    lamp, its switch and the ring for a cord."""
    spin = turn @ Matrix.Rotation(_SPIN, 3, "Z") @ Matrix.Rotation(math.radians(1.5), 3, "Y")
    rot = spin.to_euler()
    lift = 0.0110 + _shape(0, 0) + 0.0002
    origin = middle + Vector((0, 0, lift))

    def on(px, py, pz=0.0):
        return origin + spin @ Vector((px, py, pz))

    long, wide = 0.0520, 0.0195
    outline = []
    # A nose that narrows towards the plug and a round tail.
    for k in range(25):
        a = math.pi / 2 + math.pi * k / 24
        outline.append((-long / 2 + 0.0085 + 0.0085 * math.cos(a) * 1.0, wide / 2 * math.sin(a)))
    outline += [(long / 2 - 0.0080, -wide / 2), (long / 2 - 0.0020, -wide / 2 + 0.0015),
                (long / 2, -wide / 2 + 0.0034), (long / 2, wide / 2 - 0.0034),
                (long / 2 - 0.0020, wide / 2 - 0.0015), (long / 2 - 0.0080, wide / 2)]  # fmt: skip
    loop = [(-long / 2 + 0.0052, 0.0, 0.0021)]
    outline_plate(
        "shell under", outline, loop, 0.0042, mats["blue shell"], on(0, 0, 0), rot, 0.0016
    )
    inner = [(px * 0.975, py * 0.94) for px, py in outline]
    outline_plate("seam", inner, loop, 0.0006, mats["inside"], on(0, 0, 0.0040), rot, 0.0001)
    outline_plate(
        "shell over", outline, loop, 0.0044, mats["white shell"], on(0, 0, 0.0044), rot, 0.0017
    )
    top = 0.0088
    plate = rounded(0.0270, 0.0115, 0.0050, 10)
    outline_plate(
        "inlay", plate, [], 0.0005, mats["badge"], on(0.0015, 0, top - 0.0002), rot, 0.0002
    )
    text("size", "8 MB", 0.0062, mats["letter"], on(0.0010, 0.0014, top + 0.00034), rot, 0.0002)
    text("maker", "SLX  mini", 0.0025, mats["letter"], on(0.0010, -0.0034, top + 0.00034), rot)
    lens = [(0.0014, 0.0), (0.0013, 0.0004), (0.0008, 0.0008), (0.0, 0.0009)]
    lathe("led", lens, mats["green"], on(0.0205, 0, top - 0.0001), rot, 32)
    lathe("led ring", [(0.0014, 0), (0.0021, 0), (0.0021, 0.0003), (0.0014, 0.0004)], mats["silver"],
          on(0.0205, 0, top - 0.0001), rot, 32)  # fmt: skip
    # The lock, on its side.
    box(
        "lock slot",
        (0.0070, 0.0003, 0.0018),
        on(0.0060, -wide / 2 - 0.00005, 0.0052),
        mats["inside"],
        0.0,
        rot,
    )
    box(
        "lock",
        (0.0028, 0.0010, 0.0014),
        on(0.0045, -wide / 2 - 0.0003, 0.0054),
        mats["silver"],
        0.0003,
        rot,
    )
    # The plug: a sleeve of steel, 12 by 4,5 mm, with its two square holes, and
    # the tongue with its four contacts.
    px, tall, w = long / 2 + 0.0060, 0.0045, 0.0120
    low = 0.0021
    holes = []
    for side in (-1, 1):
        cx, cy, half = 0.0006, side * 0.0029, 0.00125
        holes.append(
            [
                (cx - half, cy - half),
                (cx + half, cy - half),
                (cx + half, cy + half),
                (cx - half, cy + half),
            ]
        )
    flat = [(-0.0060, -w / 2), (0.0060, -w / 2), (0.0060, w / 2), (-0.0060, w / 2)]
    outline_plate(
        "sleeve over",
        flat,
        holes,
        0.0003,
        mats["plug"],
        on(px, 0, low + tall - 0.0003),
        rot,
        0.00008,
    )
    outline_plate("sleeve under", flat, holes, 0.0003, mats["plug"], on(px, 0, low), rot, 0.00008)
    for side in (-1, 1):
        box(
            "sleeve side",
            (0.0120, 0.0003, tall),
            on(px, side * (w / 2 - 0.00015), low),
            mats["plug"],
            0.0001,
            rot,
        )
    box(
        "tongue",
        (0.0112, 0.0110, 0.0019),
        on(px - 0.0002, 0, low + 0.0021),
        mats["tongue"],
        0.0002,
        rot,
    )
    for k, reach in enumerate((0.0094, 0.0084, 0.0084, 0.0094)):
        place = on(px - 0.0060 + reach / 2 + 0.0008, -0.0035 + k * 0.00233, low + 0.0020)
        box("contact", (reach, 0.0011, 0.0002), place, mats["gold"], 0.00005, rot)
    box(
        "collar",
        (0.0010, 0.0128, 0.0053),
        on(long / 2 + 0.0001, 0, low - 0.0004),
        mats["inside"],
        0.0002,
        rot,
    )
    # A cord through its tail, that falls over the cushion.
    ring = [on(-long / 2 + 0.0052 + 0.0046 * math.cos(a) - 0.0040, 0.0006 * math.sin(2 * a), 0.0044 + 0.0056 * math.sin(a))
            for a in (2 * math.pi * k / 24 for k in range(25))]  # fmt: skip
    tube("ring", ring, 0.00045, mats["silver"], 4)
    points = [on(-0.0290, 0.0004, 0.0044), on(-0.0360, 0.0050, 0.0030)]
    for u, v in ((-0.66, -0.10), (-0.86, -0.42), (-1.0, -0.78)):
        points.append(
            middle + turn @ Vector((u * CUSHION[0] / 2, v * CUSHION[1] / 2, 0.0126 + _shape(u, v)))
        )
    points += [middle + turn @ Vector(p) for p in
               ((-0.0960, -0.0720, 0.0030), (-0.1180, -0.0950, 0.0016), (-0.1600, -0.1080, 0.0016),
                (-0.2100, -0.0950, 0.0016))]  # fmt: skip
    tube("cord", points, 0.0012, mats["black cord"], 16)
    _cap(mats, middle, turn)


def _cap(mats, middle, turn):
    """What kept the dust off its plug, beside it."""
    u, v = 0.60, -0.46
    place = middle + turn @ Vector((u * CUSHION[0] / 2, v * CUSHION[1] / 2, 0.0111 + _shape(u, v)))
    basis = (
        turn @ Matrix.Rotation(math.radians(-38), 3, "Z") @ Matrix.Rotation(math.radians(9), 3, "Y")
    )
    rot = basis.to_euler()
    wide, tall, long = 0.0190, 0.0084, 0.0170
    verts, faces = [], []
    # A cup lying on its side: its outside, its mouth and its inside.
    loops = []
    for inset, reach in (
        (0.0032, -1.0),
        (0.0010, -0.94),
        (0.0, -0.80),
        (0.0, 1.0),
        (0.0004, 1.02),
        (0.0016, 1.0),
        (0.0018, -0.70),
    ):
        ring = rounded(wide - 2 * inset, tall - 2 * inset, max(0.0030 - inset, 0.0006), 6)
        loops.append([Vector((reach * long / 2, a, b + tall / 2)) for a, b in ring])
    count = len(loops[0])
    for loop in loops:
        verts += [tuple(p) for p in loop]
    for k in range(len(loops) - 1):
        for j in range(count):
            n = (j + 1) % count
            faces.append((k * count + j, k * count + n, (k + 1) * count + n, (k + 1) * count + j))
    faces.append(tuple(reversed(range(count))))
    faces.append(tuple((len(loops) - 1) * count + j for j in range(count)))
    add("cap", smooth(_mesh("cap", verts, faces), 50), mats["blue shell"], place, rot)


def _stack(mats, foot, rng):
    """Six discs of 1,44 MB, one on another as somebody left them."""
    tones = ("black", "grey", "red", "black", "green shell", "blue")
    flat = Matrix.Identity(3)
    for k, tone in enumerate(tones):
        spin = -11 + rng.normal(0, 4.0)
        off = rng.normal(0, 0.0014, 2)
        place = floppies.Sheet(foot + Vector((*off, 0.0002 + k * 0.00362)), flat, (0, 0), spin)
        says = ("COPIA", f"DISCO {k + 1}/6", "2001")
        if k == len(tones) - 1:
            floppies.three(mats, place, rng, tone, says)
        else:
            _plain(mats, place, tone)


def _plain(mats, place, tone):
    """One of those under it: only its rim is seen."""
    outline_plate(
        "shell",
        rounded(0.0900, 0.0940, 0.0022, 5),
        [],
        0.0033,
        mats[tone],
        place.on(0, 0),
        place.rot,
        0.0005,
    )
    door = [(-0.0240, -0.0465), (0.0130, -0.0465), (0.0130, -0.0170), (-0.0240, -0.0170)]
    outline_plate(
        "door", door, [], 0.0036, mats["shutter"], place.on(0, 0, -0.00015), place.rot, 0.00008
    )
    box(
        "label edge",
        (0.0700, 0.0003, 0.0030),
        place.on(0, 0.04705, 0.00015),
        mats["label"],
        0.0,
        place.rot,
    )
