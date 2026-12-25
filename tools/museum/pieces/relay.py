"""The giant relay: one of a telephone exchange's, made thirty centimetres long
to see how it works. A coil pulls an iron plate, the plate pushes a card, and
the card closes the contacts. Around 1941."""

import math

import surfaces
from mathutils import Vector
from shapes import _mesh, add, box, lathe, material, rod, smooth, text, tube

from pieces.parts import MAKER, Facing, helix, outline_plate, rounded, screw, turned

SHOT = dict(
    cam=((0.285, -0.610, 1.140), (0.000, 0.0, 0.968), 46),
    focus=(0.040, -0.040, 0.985),
    stop=13.0,
    torch=((-0.420, -0.760, 1.420), (0.010, 0.0, 0.985), 62, 24, 60),
    spill=0.12,
    moon=2.0,
    exposure=1.25,
    board=(0.022, 0.040, 0.034),
)

# The coil: its middle, how thick it is wound and how long.
COIL_Z, WOUND, LONG = 0.078, 0.0345, 0.150


def _enamelled():
    """Copper wire in its varnish, turn beside turn: the light runs along it."""
    g = surfaces.Graph("enamelled wire")
    layers = g.noise(0.016, 3.0, 0.6, g.moved((1.0, 0.15, 0.15)))
    tone = g.blend(layers, (0.42, 0.135, 0.050), (0.62, 0.23, 0.085))
    tone = g.blend(
        g.times(g.between(g.noise(0.05, 3.0), 0.5, 0.8), 0.5), tone, (0.22, 0.070, 0.035)
    )
    shader = g.principled(
        base_color=tone,
        metallic=0.90,
        roughness=0.24,
        coat_weight=0.8,
        coat_roughness=0.08,
        coat_ior=1.55,
    )
    return g.done(g.dusted(shader, 0.30))


def _iron():
    """Soft iron, cadmium plated and gone yellow here and there."""
    g = surfaces.Graph("plated iron")
    stain = g.between(g.noise(0.030, 5.0, 0.65), 0.42, 0.75)
    tone = g.blend(g.times(stain, 0.6), (0.52, 0.51, 0.47), (0.34, 0.28, 0.17))
    tone = g.blend(g.times(g.corners(0.010), 0.7), tone, (0.055, 0.040, 0.028))
    marks = g.scan("Scratches005", "Opacity")
    handled = g.scan("Fingerprints002", "Opacity")
    rough = g.plus(
        g.plus(0.29, g.times(handled, 0.16)), g.plus(g.times(marks, 0.16), g.times(stain, 0.08))
    )
    normal = g.bump(g.noise(0.0008, 3.0, 0.6), 0.000022, g.bump(marks, 0.00003))
    shader = g.principled(base_color=tone, metallic=1.0, roughness=rough, normal=normal)
    return g.done(g.dusted(shader, 0.38))


def _pertinax():
    """Paper pressed in resin: brown, with its fibres."""
    g = surfaces.Graph("pertinax")
    fibre = g.noise(0.0030, 5.0, 0.7, g.moved((0.12, 1.0, 1.0)))
    tone = g.blend(fibre, (0.135, 0.050, 0.018), (0.270, 0.115, 0.042))
    shader = g.principled(base_color=tone, roughness=g.plus(0.26, g.times(fibre, 0.16)), ior=1.55)
    return g.done(g.dusted(shader, 0.30))


def materials():
    return {
        "wire": _enamelled(),
        "iron": _iron(),
        "pertinax": _pertinax(),
        "brass": surfaces.brass("relay brass", 0.28),
        "spring": surfaces.valve_metal("german silver", (0.60, 0.55, 0.44), 1.0, 0.20),
        "silver": surfaces.valve_metal("contact silver", (0.80, 0.79, 0.76), 1.0, 0.16),
        "steel": surfaces.valve_metal("relay steel", (0.40, 0.40, 0.41), 1.0, 0.26),
        "wood": surfaces.varnished_wood("relay wood", dark=0.55, dust=0.22),
        "cloth": surfaces.braided_cloth("relay cloth", (0.34, 0.040, 0.030), (0.075, 0.012, 0.010)),
        "cloth 2": surfaces.braided_cloth(
            "relay cloth 2", (0.060, 0.110, 0.070), (0.016, 0.028, 0.020)
        ),
        "tape": surfaces.lining("coil tape", (0.10, 0.075, 0.030), 0.2),
        "paper": surfaces.old_paper("relay label", (0.70, 0.62, 0.44)),
        "ink": material("relay ink", (0.03, 0.022, 0.018), 0.6),
        "bakelite": surfaces.bakelite("relay bakelite", dust=0.30, touched=0.6),
        "solder": surfaces.valve_metal("solder", (0.55, 0.56, 0.57), 1.0, 0.34),
    }


def build(at):
    mats = materials()
    x, y, z = at
    with Facing((x, y, z), math.radians(-9)):
        _made(mats, lambda px, py, pz=0.0: Vector((x + px, y + py, z + pz)))


def _made(mats, here):
    # Its board, and four feet of brass.
    box("base", (0.380, 0.190, 0.022), here(0, 0, 0.010), mats["wood"], 0.0050)
    box("base step", (0.392, 0.202, 0.008), here(0, 0, 0.004), mats["wood"], 0.0028)
    for px in (-0.170, 0.170):
        for py in (-0.075, 0.075):
            lathe("foot", [(0.0, 0), (0.0100, 0), (0.0110, 0.0010), (0.0110, 0.0036), (0, 0.0036)],
                  mats["brass"], here(px, py, 0.0002), steps=40)  # fmt: skip
    top = 0.032
    _yoke(mats, here, top)
    _coil(mats, here, top)
    _contacts(mats, here, top)
    _wires(mats, here, top)
    plate = here(0.0, -0.0790, top)
    outline_plate("plate", rounded(0.092, 0.017, 0.0030), [(-0.040, 0, 0.0016), (0.040, 0, 0.0016)], 0.0012,
                  mats["brass"], plate, bevel=0.0003)  # fmt: skip
    text(
        "name",
        "RELÉ · RELAY  Nº 0021",
        0.0062,
        mats["ink"],
        plate + Vector((0, 0, 0.00126)),
        (0, 0, 0),
    )
    for px in (-0.040, 0.040):
        screw(mats["brass"], plate + Vector((px, 0, 0.0012)), 0.0022, spin=px * 60)


def _yoke(mats, here, top):
    """The iron the pull goes round: an L under the coil and up its back end,
    and the plate at the other that it moves."""
    axis = top + COIL_Z
    box("yoke", (0.206, 0.052, 0.0110), here(-0.006, 0, top + 0.0120), mats["iron"], 0.0016)
    box(
        "heel",
        (0.0110, 0.052, COIL_Z + 0.030),
        here(-0.1035, 0, top + 0.0120),
        mats["iron"],
        0.0016,
    )
    for px in (-0.080, 0.070):
        box("shoe", (0.026, 0.070, 0.0122), here(px, 0, top), mats["bakelite"], 0.0014)
        for py in (-0.030, 0.030):
            screw(mats["steel"], here(px, py, top + 0.0122), 0.0032, spin=px * 30 + py * 80)
    # The core comes out of the heel with its nut.
    rod("core", 0.0125, 0.206, here(-0.006, 0, axis), mats["iron"], "X", 0.0008)
    lathe("pole", [(0.0, 0.0), (0.0190, 0.0), (0.0200, 0.0010), (0.0200, 0.0062), (0.0190, 0.0072), (0, 0.0072)],
          mats["iron"], here(0.0880, 0, axis), turned((1, 0, 0)), 96)  # fmt: skip
    nut = [
        (0.0145 * math.cos(math.radians(60 * k)), 0.0145 * math.sin(math.radians(60 * k)))
        for k in range(6)
    ]
    outline_plate(
        "core nut",
        nut,
        [],
        0.0085,
        mats["steel"],
        here(-0.1090, 0, axis),
        turned((-1, 0, 0)),
        bevel=0.0010,
    )
    rod("core end", 0.0076, 0.008, here(-0.1190, 0, axis), mats["steel"], "X", 0.0010)
    # The plate hangs from the knife edge of the yoke, a hair away from the
    # pole: it has just let go.
    lean = math.radians(3.2)
    hinge = here(0.1005, 0, top + 0.0230)

    def on(out, py, up):
        """Of the plate: away from the coil, across, and up from its hinge."""
        return hinge + Vector(
            (
                out * math.cos(lean) + up * math.sin(lean),
                py,
                up * math.cos(lean) - out * math.sin(lean),
            )
        )

    turn = (0, lean, 0)
    box("armature", (0.0068, 0.056, 0.094), on(0.0034, 0, -0.002), mats["iron"], 0.0014, turn)
    box("arm", (0.060, 0.030, 0.0062), on(-0.0240, 0, 0.0925), mats["iron"], 0.0014, turn)
    lathe("stop", [(0, 0), (0.0052, 0), (0.0056, 0.0004), (0.0056, 0.0012), (0, 0.0014)], mats["brass"],
          on(-0.0001, 0, COIL_Z - 0.0230), turned((-1, 0, 0)), 40)  # fmt: skip
    for py in (-0.019, 0.019):
        screw(mats["steel"], on(0.0068, py, 0.012), 0.0040, (1, 0, 0), spin=py * 50)
        box(
            "bracket",
            (0.0020, 0.012, 0.030),
            here(0.1010, py * 1.42, top + 0.006),
            mats["brass"],
            0.0006,
        )
    # What brings it back.
    start, end = on(0.0110, 0, 0.0060), here(0.1220, 0, top + 0.0020)
    way = end - start
    helix("return spring", 0.0048, 13, way.length, 0.00055, mats["steel"], start, turned(way), 28)
    box("hook", (0.024, 0.010, 0.0020), here(0.1180, 0, top + 0.0002), mats["brass"], 0.0005)
    screw(mats["brass"], here(0.1250, 0, top + 0.0022), 0.0030, spin=0.9)


def _coil(mats, here, top):
    axis = top + COIL_Z
    for px, side in ((-0.0905, 1), (0.0790, 1)):
        cheek = [
            (0.0128, 0.0),
            (0.0400, 0.0),
            (0.0410, 0.0010),
            (0.0410, 0.0050),
            (0.0400, 0.0060),
            (0.0128, 0.0060),
        ]
        lathe(
            "cheek",
            [*cheek, cheek[0]],
            mats["pertinax"],
            here(px, 0, axis),
            turned((side, 0, 0)),
            128,
        )
    # Turn beside turn; the last layer doesn't get all the way.
    wire = 0.00062
    first, last = -0.0843, 0.0788
    count = int((last - first) / (2 * wire))
    helix(
        "winding",
        WOUND,
        count,
        last - first,
        wire,
        mats["wire"],
        here(first, 0, axis),
        turned((1, 0, 0)),
        64,
    )
    rod(
        "under",
        WOUND - 0.0002,
        last - first,
        here((first + last) / 2, 0, axis),
        mats["wire"],
        "X",
        0.0002,
        96,
    )
    half = int(count * 0.70)
    helix("last layer", WOUND + 2 * wire, half, half * 2 * wire, wire, mats["wire"],
          here(first, 0, axis), turned((1, 0, 0)), 64)  # fmt: skip
    end = first + half * 2 * wire
    band = [
        (WOUND + 0.0021, -0.0070),
        (WOUND + 0.0024, -0.0066),
        (WOUND + 0.0024, 0.0066),
        (WOUND + 0.0021, 0.0070),
    ]
    lathe("tape", band, mats["tape"], here(end - 0.010, 0, axis), turned((1, 0, 0)), 96)
    # Its label, bent round it.
    points, faces, steps = [], [], 28
    r = WOUND + 0.0026
    for k in range(steps + 1):
        a = math.radians(38 + 62 * k / steps)
        for px in (-0.062, -0.010):
            points.append(here(px, -r * math.sin(a), axis + r * math.cos(a)))
    for k in range(steps):
        faces.append((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2))
    label = add(
        "label", smooth(_mesh("label", points, [tuple(reversed(f)) for f in faces])), mats["paper"]
    )
    label.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.0002
    from shapes import printed_round

    for line, size, degrees in (
        ("5000 Ω", 0.0080, 54),
        ("0,1 mm · 32 000 v.", 0.0046, 71),
        (f"{MAKER} 74589", 0.0046, 85),
    ):
        printed_round("label line", line, size, mats["ink"], r + 0.00025, here(-0.036, 0, axis),
                      (math.radians(degrees), 0, 0))  # fmt: skip


def _contacts(mats, here, top):
    """Three pairs of springs in a pile, held between slips of pertinax; the
    long one of each pair is moved by the card, and shuts on the short one."""
    pile_x, first = -0.0720, top + COIL_Z + 0.0560
    deep, leaf = 0.0105, 0.0009
    box("pile foot", (0.044, 0.050, 0.0060), here(pile_x, 0, first - 0.0118), mats["iron"], 0.0010)
    for py in (-0.020, 0.020):
        box(
            "pillar",
            (0.010, 0.007, 0.0200),
            here(-0.0935, py, first - 0.0300),
            mats["iron"],
            0.0012,
        )
    level = first - 0.0058
    ends = []
    for pair in range(3):
        for moved in (True, False):
            box("slip", (0.044, 0.050, 0.0046), here(pile_x, 0, level), mats["pertinax"], 0.0005)
            level += 0.0046
            for side in (-1, 1):
                py = side * 0.0130
                long = 0.1740 if moved else 0.1500
                bent = 0.0014 if moved else 0.0
                path = [(-0.108, level), (-0.050, level), (-0.108 + long * 0.75, level + bent * 0.4),
                        (-0.108 + long, level + bent)]  # fmt: skip
                _leaf(mats["spring"], here, path, py, deep, leaf)
                box(
                    "tag",
                    (0.012, 0.0062, leaf * 1.2),
                    here(-0.1130, py, level - leaf * 0.6),
                    mats["brass"],
                    0.0002,
                )
                tip = -0.108 + 0.1500 - 0.0085
                height = level + bent * 0.85 if moved else level
                side_up = 1 if moved else -1
                dome = [
                    (0.0, 0.0),
                    (0.0031, 0.0),
                    (0.0031, 0.0009),
                    (0.0024, 0.0017),
                    (0.0010, 0.0021),
                    (0, 0.0021),
                ]
                lathe("contact", dome, mats["silver"], here(tip, py, height + side_up * leaf / 2),
                      turned((0, 0, side_up)), 32)  # fmt: skip
                lathe("rivet", [(0, 0), (0.0021, 0), (0.0017, 0.0007), (0, 0.0009)], mats["silver"],
                      here(tip, py, height - side_up * leaf / 2), turned((0, 0, -side_up)), 24)  # fmt: skip
                ends.append((here(-0.1185, py, level), pair, moved, side))
            level += leaf
    box("pile top", (0.044, 0.050, 0.0046), here(pile_x, 0, level), mats["pertinax"], 0.0005)
    box("clamp", (0.040, 0.046, 0.0028), here(pile_x, 0, level + 0.0046), mats["iron"], 0.0008)
    for px in (-0.0120, 0.0120):
        screw(mats["steel"], here(pile_x + px, 0, level + 0.0074), 0.0046, spin=px * 90 + 0.5)
    # The card: the plate's arm lifts it, and it lifts the long springs.
    outline = [(-0.0205, 0.0), (0.0205, 0.0), (0.0205, level - first + 0.0170), (0.0165, level - first + 0.0210),
               (-0.0165, level - first + 0.0210), (-0.0205, level - first + 0.0170)]  # fmt: skip
    base = here(0.0580, 0, first - 0.0125)
    outline_plate("card", outline, [(0, 0.0230 + 0.0145 * 0, 0.0034)], 0.0026, mats["pertinax"], base,
                  (math.pi / 2, 0, math.pi / 2), 0.0004)  # fmt: skip
    return ends


def _leaf(mat, here, path, py, deep, thick):
    """A spring: a strip bent along (x, z), parted at its end."""
    verts, faces = [], []
    for px, pz in path:
        for off in (-deep / 2, deep / 2):
            for up in (-thick / 2, thick / 2):
                verts.append(here(px, py + off, pz + up))
    for k in range(len(path) - 1):
        a, b = 4 * k, 4 * k + 4
        faces += [
            (a + 1, b + 1, b + 3, a + 3),
            (a + 2, b + 2, b, a),
            (a, b, b + 1, a + 1),
            (a + 3, b + 3, b + 2, a + 2),
        ]
    faces += [
        (0, 1, 3, 2),
        (4 * len(path) - 4, 4 * len(path) - 2, 4 * len(path) - 1, 4 * len(path) - 3),
    ]
    add("spring", smooth(_mesh("spring", verts, faces), 30), mat, bevel=0.00015, segments=2)


def _wires(mats, here, top):
    """Two posts for the coil, and what goes to them in cotton."""
    for py, cloth in ((-0.0520, "cloth"), (0.0520, "cloth 2")):
        post = here(-0.1500, py, top)
        lathe("post foot", [(0.0, 0), (0.0120, 0), (0.0126, 0.0008), (0.0126, 0.0040), (0.0110, 0.0056), (0, 0.0056)],
              mats["bakelite"], post, steps=64)  # fmt: skip
        rod("stud", 0.0030, 0.034, post + Vector((0, 0, 0.0200)), mats["brass"], "Z", 0.0005)
        ribs = []
        for k in range(28 * 4):
            r = 0.0086 if k % 4 in (0, 1) else 0.0080
            ribs.append((r * math.cos(2 * math.pi * k / 112), r * math.sin(2 * math.pi * k / 112)))
        outline_plate(
            "thumb nut",
            ribs,
            [],
            0.0078,
            mats["brass"],
            post + Vector((0, 0, 0.0160)),
            bevel=0.0008,
        )
        rod("washer", 0.0074, 0.0014, post + Vector((0, 0, 0.0128)), mats["brass"], "Z", 0.0003)
        rod("washer", 0.0070, 0.0014, post + Vector((0, 0, 0.0070)), mats["brass"], "Z", 0.0003)
        side = 1 if py > 0 else -1
        axis = top + COIL_Z
        eye = post + Vector((0, 0, 0.0100))
        points = [here(-0.0880, side * 0.0360, axis - 0.0100), here(-0.0960, side * 0.0480, axis - 0.0200),
                  here(-0.1180, side * 0.0570, axis - 0.0480), here(-0.1330, side * 0.0530, top + 0.0180),
                  eye + Vector((0.0070, 0.0, 0.0))]  # fmt: skip
        tube("coil lead", points, 0.0021, mats[cloth], 16)
        ring = [eye + Vector((0.0058 * math.cos(a), 0.0058 * math.sin(a), 0.0))
                for a in (2 * math.pi * k / 16 + 0.3 for k in range(15))]  # fmt: skip
        tube("eye", ring, 0.0010, mats["solder"], 4)
        out = [eye + Vector((-0.0070, 0, 0)), here(-0.1720, py * 1.05, top + 0.0100),
               here(-0.1960, py * 1.15, top - 0.0060), here(-0.2160, py * 1.35, 0.0040),
               here(-0.2620, py * 1.75, 0.0026)]  # fmt: skip
        tube("lead", out, 0.0024, mats[cloth], 16)
