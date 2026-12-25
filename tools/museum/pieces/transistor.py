"""The transistor, twenty times as big as the first one was: a wedge of clear
plastic with gold leaf on two of its sides, slit at the tip, pressed by a spring
on a slab of grey crystal. Around 1948."""

import math

import surfaces
from mathutils import Vector
from shapes import _mesh, add, box, lathe, material, rod, smooth, text, tube

from pieces.parts import Facing, helix, name_plate, outline_plate, rounded, screw, turned

SHOT = dict(
    cam=((0.200, -0.575, 1.110), (0.004, 0.0, 0.982), 43),
    focus=(0.010, -0.030, 0.965),
    stop=12.0,
    torch=((-0.330, -0.700, 1.250), (0.000, 0.0, 0.975), 46, 24, 60),
    spill=0.12,
    moon=2.0,
    exposure=1.25,
    board=(0.030, 0.026, 0.042),
)

# The wedge: half its side at the top, how tall it is and how thick; its tip is
# cut flat, as wide as the slit and a little more on each side.
SIDE, TALL, THICK, TIP = 0.0600, 0.0980, 0.0210, 0.0032
CRYSTAL = (0.098, 0.074, 0.0230)


def _germanium():
    """A grey metal that isn't one: ground, etched, with big crystals in it
    that each send the light another way."""
    g = surfaces.Graph("germanium")
    grain = g.node("TexVoronoi")
    bent = g.node("VectorMath", operation="ADD")
    g.put(bent.inputs[0], g.at)
    wave = g.node("TexNoise")
    g.put(wave.inputs["Vector"], g.at)
    wave.inputs["Scale"].default_value = 60.0
    small = g.node("VectorMath", operation="SCALE")
    g.put(small.inputs[0], wave.outputs["Color"])
    small.inputs["Scale"].default_value = 0.012
    g.put(bent.inputs[1], small.outputs[0])
    g.put(grain.inputs["Vector"], bent.outputs[0])
    grain.inputs["Scale"].default_value = 42.0
    own = g.node("SeparateColor")
    g.put(own.inputs[0], grain.outputs["Color"])
    # Some of them always catch the light: that is what makes it sparkle.
    tone = g.blend(own.outputs[0], (0.24, 0.25, 0.28), (0.46, 0.47, 0.49))
    tone = g.blend(g.between(own.outputs[1], 0.80, 0.90), tone, (0.86, 0.88, 0.92))
    pits = g.between(g.noise(0.0011, 4.0, 0.7), 0.52, 0.72)
    marks = g.scan("Scratches003", "Opacity", wide=0.12)
    # Each crystal leans a little, so that they take turns to shine.
    lean = g.times(own.outputs[1], 1.0)
    slope = g.node("SeparateXYZ")
    g.put(slope.inputs[0], g.at)
    height = g.plus(g.times(slope.outputs["X"], g.less(lean, 0.5)),
                    g.times(slope.outputs["Y"], g.less(own.outputs[2], 0.5)))  # fmt: skip
    normal = g.bump(g.times(height, 160.0), 0.00050, g.bump(pits, 0.00006))
    shader = g.principled(
        base_color=g.blend(g.times(pits, 0.35), tone, (0.16, 0.16, 0.17)),
        metallic=1.0,
        roughness=g.plus(g.plus(0.17, g.times(own.outputs[0], 0.10)), g.times(marks, 0.20)),
        normal=normal,
    )
    return g.done(g.dusted(shader, 0.12))


def _gold():
    """Leaf glued by hand: its creases, and where it didn't quite stick."""
    g = surfaces.Graph("gold leaf")
    creases = g.between(g.noise(0.0060, 6.0, 0.72), 0.44, 0.60)
    broad = g.noise(0.020, 3.0, 0.6)
    fine = g.noise(0.0016, 4.0, 0.7)
    normal = g.bump(creases, 0.000075, g.bump(broad, 0.00055, g.bump(fine, 0.000018)))
    shader = g.principled(
        base_color=g.blend(creases, (0.86, 0.56, 0.17), (1.0, 0.72, 0.29)),
        metallic=1.0,
        roughness=g.plus(0.13, g.times(fine, 0.13)),
        normal=normal,
    )
    return g.done(shader)


def _lucite():
    """Clear plastic sawn and polished by hand: one sees into it, a little
    yellow, with the marks of the saw where nobody would look."""
    g = surfaces.Graph("lucite")
    marks = g.scan("Scratches005", "Opacity", wide=0.16)
    handled = g.scan("Fingerprints002", "Opacity", offset=(0.4, 0.1, 0.2), wide=0.20)
    rough = g.plus(g.plus(0.006, g.times(marks, 0.16)), g.times(handled, 0.12))
    shader = g.principled(
        base_color=(0.985, 0.970, 0.915), roughness=rough, ior=1.49, transmission_weight=1.0,
        normal=g.bump(g.noise(0.028, 2.0), 0.00020),
    )  # fmt: skip
    dust = g.node("BsdfDiffuse")
    g.put(dust.inputs["Color"], surfaces.DUST)
    up = g.between(g.upward(), 0.3, 0.9, (0.25, 1.0))
    shader = g.layer(g.times(g.times(g.specks(), up), 0.45), shader, dust.outputs[0])
    # Polished by hand: its faces keep a veil of fine marks that takes the
    # light, thicker along the edges, where the file went.
    back, on = g.node("BsdfDiffuse"), g.node("BsdfTranslucent")
    for part in (back, on):
        g.put(part.inputs["Color"], (0.80, 0.76, 0.66))
    veil = g.layer(0.5, back.outputs[0], on.outputs[0])
    lines = g.noise(0.0010, 4.0, 0.7, g.moved((0.05, 1.0, 1.0), turn=(0, 0.7, 0)))
    much = g.plus(0.022, g.times(g.between(lines, 0.50, 0.75), 0.050))
    much = g.plus(much, g.times(g.edges(0.0050), 0.30))
    return g.done(g.layer(g.plus(much, g.times(handled, 0.06)), shader, veil))


def materials():
    return {
        "lucite": _lucite(),
        "gold": _gold(),
        "crystal": _germanium(),
        "copper": surfaces.valve_metal("base copper", (0.70, 0.30, 0.14), 1.0, 0.30),
        "brass": surfaces.brass("transistor brass", 0.22),
        "steel": surfaces.valve_metal("transistor steel", (0.52, 0.52, 0.53), 1.0, 0.20),
        "solder": surfaces.valve_metal("transistor solder", (0.56, 0.57, 0.58), 1.0, 0.36),
        "bakelite": surfaces.bakelite("transistor bakelite", dust=0.28, touched=0.7),
        "wax": material("wax", (0.36, 0.055, 0.020), 0.35),
        "wood": surfaces.varnished_wood("transistor wood", dark=0.50, dust=0.20),
        "ink": material("transistor ink", (0.62, 0.56, 0.42), 0.6),
        "dark ink": material("transistor dark ink", (0.03, 0.022, 0.018), 0.6),
        "cloth": surfaces.braided_cloth("transistor cloth", (0.44, 0.40, 0.31), (0.11, 0.09, 0.07)),
    }


def build(at):
    mats = materials()
    x, y, z = at
    with Facing((x, y, z), math.radians(12)):
        _made(mats, lambda px, py, pz=0.0: Vector((x + px, y + py, z + pz)))


def _made(mats, here):
    # A slab of bakelite on a step of walnut, with the block of copper that is
    # the third leg of it all.
    box("step", (0.300, 0.190, 0.016), here(0, 0, 0.0004), mats["wood"], 0.0045)
    box("base", (0.272, 0.162, 0.014), here(0, 0, 0.0160), mats["bakelite"], 0.0028)
    top = 0.0300
    box("block", (0.128, 0.100, 0.0130), here(0, 0, top), mats["copper"], 0.0016)
    for px in (-0.056, 0.056):
        for py in (-0.042, 0.042):
            screw(mats["steel"], here(px, py, top + 0.0130), 0.0040, spin=px * 40 + py * 70)
    low = top + 0.0130
    # Tin between the crystal and the copper, that ran out a little.
    fillet = [(0.0010, 0.0), (0.0034, 0.0), (0.0024, 0.0007), (0.0012, 0.0024), (0.0010, 0.0036)]
    _skirt(mats["solder"], here(0, 0, low), CRYSTAL[0] - 0.0010, CRYSTAL[1] - 0.0010, fillet)
    box("crystal", CRYSTAL, here(0, 0, low + 0.0006), mats["crystal"], 0.0011)
    face = low + 0.0006 + CRYSTAL[2]
    _wedge(mats, here, face)
    _gallows(mats, here, top, face)
    _legs(mats, here, top, face)
    plate = here(0.0, -0.0690, top)
    # It leans to whoever reads it.
    lean = (math.radians(24), 0, 0)
    size, words = (0.150, 0.0190), "TRANSISTOR  ·  20 : 1  ·  Nº 0024"
    name_plate(size, words, 0.0088, plate + Vector((0, 0, 0.0042)), lean, mats["brass"])
    box(
        "plate foot", (0.146, 0.0060, 0.0052), plate + Vector((0, 0.0056, 0)), mats["brass"], 0.0006
    )


def _skirt(mat, foot, wide, deep, outline):
    """A fillet round a rectangle: how far out and how high it is."""
    verts, faces, count = [], [], len(outline)
    corners = rounded(wide, deep, 0.0012, 6)
    long = len(corners)
    for px, py in corners:
        out = Vector((px, py, 0))
        way = Vector((math.copysign(1, px) if abs(px) > wide / 2 - 0.0013 else 0,
                      math.copysign(1, py) if abs(py) > deep / 2 - 0.0013 else 0, 0))  # fmt: skip
        way = way.normalized() if way.length else Vector((1, 0, 0))
        for off, up in outline:
            # Tin never ends in a straight line.
            uneven = 1 + 0.28 * math.sin(px * 210 + py * 160) + 0.16 * math.sin(px * 530 - py * 410)
            verts.append(out + way * off * uneven + Vector((0, 0, up)))
    for k in range(long):
        n = (k + 1) % long
        for j in range(count - 1):
            faces.append((k * count + j, n * count + j, n * count + j + 1, k * count + j + 1))
    add("fillet", smooth(_mesh("fillet", verts, faces), 60), mat, foot)


def _wedge(mats, here, face):
    """The triangle, tip down, and the gold down both sides, that a razor
    parted at the tip: a gap no wider than a hair, here of a millimetre."""
    tip = face + 0.0016
    outline = [(-TIP, tip), (TIP, tip), (SIDE, tip + TALL - 0.0040), (SIDE - 0.0020, tip + TALL),
               (-SIDE + 0.0020, tip + TALL), (-SIDE, tip + TALL - 0.0040)]  # fmt: skip
    count = len(outline)
    verts = [here(px, side * THICK / 2, pz) for side in (-1, 1) for px, pz in outline]
    faces = [tuple(range(count)), tuple(reversed(range(count, 2 * count)))]
    faces += [(k, k + count, (k + 1) % count + count, (k + 1) % count) for k in range(count)]
    add("wedge", smooth(_mesh("wedge", verts, faces)), mats["lucite"], bevel=0.0007)
    # The leaf: from the top edge, down the side and round to the gap.
    thick, gap = 0.00022, 0.00055
    for side in (-1, 1):
        down = Vector((TIP - SIDE, 0, 0.0040 - TALL)).normalized()
        out = Vector((-down.z, 0, down.x)) * thick
        path = []
        for k in range(41):
            share = k / 40
            px = SIDE - 0.0012 + (TIP - SIDE + 0.0012) * share
            pz = tip + (TALL - 0.0055) * (1 - share)
            lift = 0.00010 * math.sin(share * 37) + 0.00008 * math.sin(share * 91 + 1)
            path.append((px + out.x * 0.6 + lift, pz + out.z * 0.6))
        for k in range(1, 7):
            a = math.pi / 2 * k / 6
            path.append(
                (TIP + 0.0004 - 0.0010 * math.sin(a), tip - 0.0004 - 0.0009 * (1 - math.cos(a)))
            )
        path.append((gap, face + 0.0001))
        half = THICK / 2 - 0.0012
        verts, faces = [], []
        for k, (px, pz) in enumerate(path):
            for row in range(9):
                py = -half + 2 * half * row / 8
                # Its edge was cut by hand too.
                if row in (0, 8):
                    py += 0.00035 * math.sin(k * 1.7 + row) + 0.00020 * math.sin(k * 0.6)
                verts.append(here(side * px, py, pz))
        for k in range(len(path) - 1):
            for row in range(8):
                a, b = k * 9 + row, (k + 1) * 9 + row
                quad = (a, a + 1, b + 1, b)
                faces.append(quad if side > 0 else tuple(reversed(quad)))
        leaf = add("leaf", smooth(_mesh("leaf", verts, faces), 80), mats["gold"])
        solid = leaf.modifiers.new("Solidify", "SOLIDIFY")
        solid.thickness, solid.offset = 0.00012, 1.0
        # What was left over is folded on the front face, torn unevenly.
        verts, faces = [], []
        for k in range(121):
            share = k / 120
            px = SIDE - 0.0014 + (TIP - SIDE + 0.0014) * share
            pz = tip + (TALL - 0.0050) * (1 - share)
            deep = (
                0.0066
                + 0.0010 * math.sin(share * 23 + side)
                + 0.0005 * math.sin(share * 71 + side * 2)
            )
            deep = min(deep, max(px - 0.0009, 0.0002) * 0.95)
            for row in range(5):
                lift = 0.00012 + 0.00006 * math.sin(k * 0.8 + row * 1.3) + 0.00008 * row / 4
                verts.append(here(side * (px - deep * row / 4), -THICK / 2 - lift, pz))
        for k in range(120):
            for row in range(4):
                a, b = k * 5 + row, (k + 1) * 5 + row
                quad = (a, a + 1, b + 1, b)
                faces.append(tuple(reversed(quad)) if side > 0 else quad)
        add("fold", smooth(_mesh("fold", verts, faces), 80), mats["gold"])
    # Three drops of red wax that hold it all, as on the bench.
    for px, pz, r in ((-0.040, tip + TALL - 0.0010, 0.0052), (0.043, tip + TALL - 0.0012, 0.0045)):
        drop = [(0.0, -0.001), (r, -0.0008), (r * 0.94, 0.0006), (r * 0.62, 0.0020), (0.0, 0.0027)]
        made = lathe("wax", drop, mats["wax"], here(px, 0.0010, pz), steps=40)
        made.scale = (1.25, 0.85, 1.0)


def _gallows(mats, here, top, face):
    """The post and the arm the spring pushes from."""
    tip = face + 0.0016
    post_y = 0.0560
    arm = tip + TALL + 0.0560
    lathe("post foot", [(0.0, 0), (0.0145, 0), (0.0150, 0.0008), (0.0150, 0.0044), (0.0125, 0.0062), (0.0062, 0.0070)],
          mats["brass"], here(0, post_y, top), steps=80)  # fmt: skip
    rod(
        "post",
        0.0056,
        arm - top + 0.012,
        here(0, post_y, top + (arm - top + 0.012) / 2),
        mats["brass"],
        "Z",
        0.0008,
    )
    box(
        "arm",
        (0.0130, 0.0860, 0.0100),
        here(0, post_y - 0.0330, arm - 0.0050),
        mats["brass"],
        0.0016,
    )
    lathe("cap", [(0.0, 0.0), (0.0084, 0.0), (0.0088, 0.0006), (0.0088, 0.0050), (0.0076, 0.0064), (0, 0.0070)],
          mats["brass"], here(0, post_y, arm + 0.0050), steps=64)  # fmt: skip
    ribs = []
    for k in range(32 * 4):
        r = 0.0098 if k % 4 in (0, 1) else 0.0092
        ribs.append((r * math.cos(2 * math.pi * k / 128), r * math.sin(2 * math.pi * k / 128)))
    outline_plate("knob", ribs, [], 0.0085, mats["brass"], here(0, 0, arm + 0.0170), bevel=0.0009)
    # The thread, turn by turn, and the nut that keeps it where it was left.
    rod("screw", 0.0030, 0.0500, here(0, 0, arm + 0.0010), mats["steel"], "Z", 0.0005)
    helix("thread", 0.0030, 44, 0.0440, 0.00042, mats["steel"], here(0, 0, arm - 0.0235), steps=28)
    nut = [
        (0.0072 * math.cos(math.radians(60 * k + 9)), 0.0072 * math.sin(math.radians(60 * k + 9)))
        for k in range(6)
    ]
    outline_plate("nut", nut, [], 0.0046, mats["brass"], here(0, 0, arm + 0.0052), bevel=0.0006)
    pad = tip + TALL + 0.0004
    lathe("seat", [(0.0, 0.0), (0.0125, 0.0), (0.0130, 0.0006), (0.0130, 0.0024), (0.0080, 0.0030), (0.0078, 0.0070),
                   (0.0068, 0.0078), (0, 0.0078)], mats["brass"], here(0, 0, pad), steps=72)  # fmt: skip
    lathe("push", [(0.0, 0.0), (0.0110, 0.0), (0.0114, 0.0005), (0.0114, 0.0026), (0, 0.0030)], mats["brass"],
          here(0, 0, arm - 0.0268), steps=72)  # fmt: skip
    low = pad + 0.0030
    helix(
        "spring",
        0.0096,
        6.5,
        arm - 0.0268 - low,
        0.0010,
        mats["steel"],
        here(0, 0, low),
        steps=48,
        ends=0.9,
    )


def _legs(mats, here, top, face):
    """A wire to each leaf and one to the copper: its three legs."""
    tip = face + 0.0016
    for side, name in ((-1, "E"), (1, "C")):
        post = here(side * 0.1140, 0.0, top)
        _post(mats, post)
        grip = here(side * (SIDE - 0.0030), 0.0, tip + TALL - 0.0110)
        # A lump of tin on the gold, where the wire ends.
        lump = [(0.0, 0.0), (0.0040, 0.0002), (0.0034, 0.0012), (0.0016, 0.0024), (0.0, 0.0027)]
        blob = lathe("solder", lump, mats["solder"], grip, steps=32)
        slope = Vector((side * (TALL - 0.004), 0, -(SIDE - TIP))).normalized()
        blob.rotation_euler = turned(slope)
        start = grip + slope * 0.0012
        points = [start, start + Vector((side * 0.0120, -0.0020, 0.0060)),
                  start + Vector((side * 0.0300, -0.0030, -0.0100)),
                  post + Vector((-side * 0.0060, 0, 0.0560)), post + Vector((-side * 0.0052, 0.0, 0.0215)),
                  post + Vector((0.0, -0.0052, 0.0170)), post + Vector((side * 0.0052, 0.0, 0.0166))]  # fmt: skip
        tube("whisker", points, 0.00062, mats["copper"], 24)
        text(
            "leg", name, 0.0110, mats["ink"], here(side * 0.1140, -0.0290, top + 0.00006), (0, 0, 0)
        )
        out = [post + Vector((0, 0.0040, 0.0166)), post + Vector((side * 0.006, 0.030, 0.0100)),
               here(side * 0.1250, 0.0700, top + 0.0040), here(side * 0.1330, 0.0900, 0.0120),
               here(side * 0.1500, 0.1250, 0.0030)]  # fmt: skip
        tube("lead", out, 0.0021, mats["cloth"], 16)
    post = here(0.0860, 0.0590, top)
    _post(mats, post)
    points = [post + Vector((-0.0040, -0.0020, 0.0166)), here(0.0720, 0.0500, top + 0.0190),
              here(0.0590, 0.0450, top + 0.0160)]  # fmt: skip
    tube("base wire", points, 0.0011, mats["copper"], 16)
    text("leg", "B", 0.0110, mats["ink"], here(0.0860, 0.0370, top + 0.00006), (0, 0, 0))


def _post(mats, foot):
    lathe("terminal", [(0.0, 0), (0.0086, 0), (0.0090, 0.0006), (0.0090, 0.0030), (0.0060, 0.0040), (0.0060, 0.0140),
                       (0.0082, 0.0146), (0.0082, 0.0158), (0, 0.0158)], mats["brass"], foot, steps=64)  # fmt: skip
    rod("stud", 0.0026, 0.0160, foot + Vector((0, 0, 0.0230)), mats["brass"], "Z", 0.0004)
    ribs = []
    for k in range(24 * 4):
        r = 0.0080 if k % 4 in (0, 1) else 0.0074
        ribs.append((r * math.cos(2 * math.pi * k / 96), r * math.sin(2 * math.pi * k / 96)))
    outline_plate(
        "thumb nut", ribs, [], 0.0070, mats["brass"], foot + Vector((0, 0, 0.0180)), bevel=0.0007
    )
