"""The open disc: one plate of a drive as big as a wardrobe, 61 cm across, with
the arm that took its two heads from track to track. Around 1957."""

import math

import surfaces
from shapes import box, lathe, material, rod, text, tube

from pieces.parts import gear, helix, outline_plate, rack, screw, turned

PLATE, HOLE, THICK = 0.3048, 0.0880, 0.0026
# Where the plate's axis is and how high its upper face, over the board.
AXIS = (-0.112, 0.004)
HIGH = 0.150
# Where the heads stand now: how far from the axis.
HEADS = 0.196

SHOT = dict(
    cam=((0.300, -0.800, 1.365), (0.092, 0.0, 0.985), 38),
    focus=(0.17, -0.08, 1.02),
    stop=8.0,
    torch=((-0.46, -0.92, 1.62), (0.10, 0.0, 1.00), 92, 24, 62),
    spill=0.10,
    moon=2.2,
    exposure=1.45,
)


def _oxide():
    """Iron oxide in varnish, spun on while the plate turned: brown, with a
    sheen in rings, and one bright ring where a head came down one day."""
    g = surfaces.Graph("oxide")
    own = g.node("TexCoord").outputs["Object"]
    far = g.node("VectorMath", operation="LENGTH")
    flat = g.node("VectorMath", operation="MULTIPLY")
    g.put(flat.inputs[0], own)
    flat.inputs[1].default_value = (1, 1, 0)
    g.put(far.inputs[0], flat.outputs[0])
    away = far.outputs["Value"]
    rings = g.node("CombineXYZ")
    g.put(rings.inputs[0], away)
    fine = g.noise(0.0011, 4.0, 0.7, rings.outputs[0])
    broad = g.noise(0.030, 3.0, 0.6, rings.outputs[0])
    # What the varnish did when it ran outwards, and seventy years of standing.
    runs = g.noise(0.060, 4.0, 0.6)
    tone = g.blend(g.plus(g.times(broad, 0.6), g.times(runs, 0.4)), (0.080, 0.030, 0.012),
                   (0.165, 0.066, 0.026))  # fmt: skip
    tone = g.blend(g.times(g.between(fine, 0.55, 0.75), 0.20), tone, (0.24, 0.11, 0.05))
    # The crash: through the varnish to the aluminium, thicker on one side.
    axes = g.node("SeparateXYZ")
    g.put(axes.inputs[0], own)
    side = g.math("ARCTAN2", axes.outputs["Y"], axes.outputs["X"])
    # Stretched along the ring: what a head tears off, it drags.
    dragged = g.node("CombineXYZ")
    g.put(dragged.inputs[0], away)
    g.put(dragged.inputs[1], g.times(side, 0.030))
    off = g.math("ABSOLUTE", g.less(away, 0.2525))
    ragged = g.plus(
        off, g.times(g.less(g.noise(0.0022, 5.0, 0.7, dragged.outputs[0]), 0.5), 0.0052)
    )
    wide = g.between(g.math("COSINE", g.plus(side, 1.05)), -0.6, 0.95, (-0.0012, 0.0017))
    bare = g.math("LESS_THAN", ragged, wide)
    burnt = g.between(g.less(ragged, wide), 0.0, 0.0050, (0.80, 0.0))
    tone = g.blend(burnt, tone, (0.020, 0.010, 0.006))
    colour = g.blend(bare, tone, (0.62, 0.60, 0.57))
    handled = g.scan("Fingerprints002", "Opacity", offset=(0.2, 0.6, 0.0))
    rough = g.plus(g.plus(0.185, g.times(fine, 0.10)), g.times(handled, 0.14))
    rough = g.blend(bare, rough, 0.30)
    around = g.node("Tangent", direction_type="RADIAL", axis="Z")
    normal = g.bump(fine, 0.0000035, g.bump(runs, 0.00010))
    shader = g.principled(
        base_color=colour,
        metallic=g.plus(g.times(bare, 0.9), 0.10),
        roughness=rough,
        anisotropic=0.55,
        tangent=around.outputs[0],
        normal=normal,
        specular_ior_level=0.60,
        # The varnish, buffed as it turned.
        coat_weight=g.times(g.less(1.0, bare), 0.75),
        coat_roughness=g.plus(0.060, g.times(handled, 0.16)),
        coat_ior=1.50,
        coat_normal=g.bump(broad, 0.000030, g.bump(fine, 0.0000022)),
    )
    return g.done(g.dusted(shader, 0.24))


def _turned():
    """Aluminium as the lathe left it, with its rings and seventy years on it."""
    g = surfaces.Graph("turned aluminium")
    own = g.node("TexCoord").outputs["Object"]
    flat = g.node("VectorMath", operation="MULTIPLY")
    g.put(flat.inputs[0], own)
    flat.inputs[1].default_value = (1, 1, 0)
    far = g.node("VectorMath", operation="LENGTH")
    g.put(far.inputs[0], flat.outputs[0])
    rings = g.node("CombineXYZ")
    g.put(rings.inputs[0], far.outputs["Value"])
    fine = g.noise(0.0007, 4.0, 0.7, rings.outputs[0])
    handled = g.scan("Fingerprints002", "Opacity")
    stained = g.between(g.noise(0.022, 5.0, 0.65), 0.48, 0.75)
    colour = g.blend(g.times(stained, 0.55), (0.70, 0.69, 0.67), (0.40, 0.37, 0.33))
    shader = g.principled(
        base_color=colour,
        metallic=0.86,
        roughness=g.plus(g.plus(0.23, g.times(fine, 0.12)), g.times(handled, 0.16)),
        anisotropic=0.75,
        tangent=g.node("Tangent", direction_type="RADIAL", axis="Z").outputs[0],
        normal=g.bump(fine, 0.000006),
    )
    return g.done(g.dusted(shader, 0.30))


def materials():
    return {
        "oxide": _oxide(),
        "plate": _turned(),
        "steel": surfaces.brushed_aluminium("steel", 0.25),
        "polished": surfaces.valve_metal("polished", (0.60, 0.60, 0.61), 1.0, 0.13),
        "dark steel": surfaces.valve_metal("dark steel", (0.10, 0.10, 0.105), 1.0, 0.34),
        "brass": surfaces.brass("disc brass", 0.25),
        "plate brass": surfaces.brass("scale brass", 0.05),
        "copper": surfaces.valve_metal("copper", (0.72, 0.30, 0.13), 1.0, 0.26),
        "enamel": surfaces.painted_metal(
            "disc enamel", (0.150, 0.185, 0.175), wear=0.52, dust=0.35
        ),
        "bakelite": surfaces.bakelite("disc bakelite", dust=0.3, touched=0.3),
        "ceramic": material("ceramic", (0.70, 0.66, 0.58), 0.35),
        "cloth": surfaces.braided_cloth("disc cloth"),
        "ink": material("disc ink", (0.015, 0.013, 0.012), 0.6),
        "red": material("disc red", (0.42, 0.020, 0.012), 0.4),
        "felt": material("felt", (0.020, 0.018, 0.016), 0.95),
    }


def build(at):
    """`at`, the middle of the board."""
    mats = materials()
    x, y, z = at

    def here(px, py, pz=0.0):
        return (x + px, y + py, z + pz)

    _spindle(mats, here)
    _plate(mats, here)
    _arm(mats, here)


def _plate(mats, here):
    top, edge = HIGH, 0.0009
    outline = [
        (HOLE, -THICK), (PLATE - edge, -THICK), (PLATE, -THICK + edge), (PLATE, -edge),
        (PLATE - edge, 0), (PLATE - 0.0035, 0),
    ]  # fmt: skip
    lathe("plate", outline, mats["plate"], here(*AXIS, top), steps=512)
    lathe("plate rim", [(HOLE + 0.012, 0), (HOLE, 0), (HOLE, -THICK)], mats["plate"],
          here(*AXIS, top), steps=256)  # fmt: skip
    # The varnish doesn't get to either edge.
    skin = [(PLATE - 0.0035, -0.00002), (PLATE - 0.0036, 0.00006), (HOLE + 0.012, 0.00006)]
    lathe("oxide", skin, mats["oxide"], here(*AXIS, top), steps=512)


def _spindle(mats, here):
    ax, ay = AXIS
    foot = [(0.0, 0.0), (0.118, 0.0), (0.122, 0.004), (0.122, 0.012), (0.114, 0.019)]
    foot += [(0.070, 0.030), (0.058, 0.042), (0.054, 0.070), (0.054, HIGH - 0.034)]
    foot += [(0.060, HIGH - 0.030), (0.060, HIGH - 0.024), (0.0, HIGH - 0.024)]
    lathe("stand", foot, mats["enamel"], here(ax, ay), steps=160)
    lathe("felt", [(0.0, -0.001), (0.120, -0.001), (0.120, 0.0005), (0, 0.0005)], mats["felt"],
          here(ax, ay), steps=96)  # fmt: skip
    for k in range(4):
        a = math.radians(45 + 90 * k)
        where = here(ax + 0.103 * math.cos(a), ay + 0.103 * math.sin(a), 0.0200)
        lathe(
            "washer", [(0.0098, 0), (0.0098, 0.0012), (0, 0.0012)], mats["steel"], where, steps=40
        )
        screw(mats["dark steel"], (*where[:2], where[2] + 0.0012), 0.0066, spin=0.7 * k + 0.3)
    # Under the plate, the flange it rests on; over it, the ring that holds it.
    lathe("flange", [(0.0, -0.022), (0.092, -0.022), (0.096, -0.018), (0.096, -THICK), (0, -THICK)],
          mats["steel"], here(ax, ay, HIGH), steps=160)  # fmt: skip
    ring = [(0.044, 0.0002), (0.0985, 0.0002), (0.1000, 0.0016), (0.1000, 0.0062)]
    ring += [(0.0985, 0.0078), (0.080, 0.0078), (0.076, 0.0100), (0.050, 0.0100), (0.044, 0.0085)]
    lathe("clamp", [*ring, ring[0]], mats["plate"], here(ax, ay, HIGH), steps=200)
    for k in range(8):
        a = 2 * math.pi * (k + 0.3) / 8
        where = here(ax + 0.0895 * math.cos(a), ay + 0.0895 * math.sin(a), HIGH + 0.0078)
        screw(mats["dark steel"], where, 0.0048, spin=1.1 * k + 0.5)
    lathe("hub", [(0.044, 0.0), (0.044, 0.0130), (0.041, 0.0160), (0.022, 0.0170), (0.0195, 0.0190),
                  (0.0195, 0.0300), (0.0180, 0.0320), (0, 0.0320)],
          mats["steel"], here(ax, ay, HIGH), steps=120)  # fmt: skip
    nut = [(0.0290 * math.cos(math.radians(60 * k + 12)), 0.0290 * math.sin(math.radians(60 * k + 12)))
           for k in range(6)]  # fmt: skip
    outline_plate("nut", nut, [], 0.0115, mats["brass"], here(ax, ay, HIGH + 0.0168), bevel=0.0010)
    rod("spindle", 0.0125, 0.050, here(ax, ay, HIGH + 0.031), mats["polished"], "Z", 0.0014)
    rod("centre", 0.0022, 0.0004, here(ax, ay, HIGH + 0.0561), mats["dark steel"], "Z")


def _arm(mats, here):
    """The carriage on its two rails, and the fork with a head over the plate
    and another under it."""
    ax, ay = AXIS
    base_x, mid = 0.316, HIGH - THICK / 2
    box("bed", (0.204, 0.250, 0.030), here(base_x - 0.004, ay, 0.004), mats["enamel"], 0.0060)
    box("bed felt", (0.196, 0.240, 0.004), here(base_x - 0.004, ay, 0.0004), mats["felt"], 0.0)
    for px in (-0.092, 0.084):
        for py in (-0.108, 0.108):
            screw(
                mats["dark steel"],
                here(base_x + px, ay + py, 0.034),
                0.0062,
                spin=px * 90 + py * 40,
            )
    # Two cheeks hold the rails and the shaft of the pinion.
    # The front one is cut low, to see how far the arm has gone.
    back = [(-0.070, 0.0), (0.070, 0.0), (0.070, 0.055), (0.052, 0.150), (0.030, 0.172),
            (-0.034, 0.172), (-0.056, 0.150), (-0.070, 0.070)]  # fmt: skip
    front = [(-0.070, 0.0), (0.070, 0.0), (0.066, 0.016), (0.036, 0.030), (0.022, 0.066),
             (0.010, 0.076), (-0.010, 0.076), (-0.022, 0.066), (-0.036, 0.030), (-0.066, 0.016)]  # fmt: skip
    for side, cheek in ((-1, front), (1, back)):
        turn = (math.pi / 2, 0, 0)
        where = here(base_x, ay + side * 0.082 + 0.005, 0.032)
        holes = [(0.0, 0.052, 0.0095)]
        if side > 0:
            holes += [(-0.030, 0.118, 0.010), (0.030, 0.118, 0.010), (0.0, 0.140, 0.012)]
        outline_plate("cheek", cheek, holes, 0.010, mats["enamel"], where, turn, 0.0012)
        r = 0.0125
        lathe("bush", [(0.0048, 0), (r, 0), (r + 0.001, 0.001), (r + 0.001, 0.003), (0.0048, 0.003)],
              mats["brass"], here(base_x, ay + side * 0.087, 0.084), turned((0, side, 0)), 48)  # fmt: skip
        for px, pz in ((-0.050, 0.010), (0.050, 0.010)):
            place = here(base_x + px, ay + side * 0.087, 0.032 + pz)
            screw(mats["steel"], place, 0.0036, (0, side, 0), spin=px * 60 + side)
    # The rails go across the plate's radius: towards its axis.
    rail_z = mid
    for py in (-0.052, 0.052):
        rod(
            "rail",
            0.0058,
            0.176,
            here(base_x - 0.006, ay + py, rail_z),
            mats["polished"],
            "X",
            0.001,
        )
        for px in (-0.090, 0.078):
            size = (0.012, 0.024, rail_z - 0.034 + 0.012)
            box("post", size, here(base_x + px + (0.004 if px < 0 else 0), ay + py, 0.034),
                mats["enamel"], 0.0025)  # fmt: skip
            screw(mats["steel"], here(base_x + px, ay + py, rail_z + 0.012), 0.0034, spin=px * 70)
    reach = base_x - 0.030 - (ax + HEADS)
    car = base_x - 0.030
    box(
        "carriage",
        (0.070, 0.128, 0.020),
        here(car + 0.008, ay, rail_z - 0.010),
        mats["steel"],
        0.0022,
    )
    for py in (-0.052, 0.052):
        for px in (-0.030, 0.046):
            lathe("bearing", [(0.0060, 0), (0.0108, 0), (0.0114, 0.0008), (0.0114, 0.0042), (0.0060, 0.0046)],
                  mats["brass"], here(car + px, ay + py, rail_z),
                  turned((-1 if px < 0 else 1, 0, 0)), 48)  # fmt: skip
    for px, py in ((-0.016, -0.028), (0.032, -0.028), (-0.016, 0.028), (0.032, 0.028)):
        screw(
            mats["dark steel"],
            here(car + px, ay + py, rail_z + 0.010),
            0.0036,
            spin=px * 120 + py * 50,
        )
    # The fork: two arms of dural, lightened with holes, one to each side.
    for side in (-1, 1):
        z0 = rail_z + side * 0.0135 - 0.0016
        outline = [(0.020, -0.030), (0.020, 0.030), (-0.030, 0.026), (-reach - 0.004, 0.0085),
                   (-reach - 0.010, 0.0060), (-reach - 0.010, -0.0060), (-reach - 0.004, -0.0085),
                   (-0.030, -0.026)]  # fmt: skip
        holes = [(-0.034, 0, 0.0145), (-0.066, 0, 0.0105), (-0.090, 0, 0.0075)]
        holes = [h for h in holes if h[0] - h[2] > -reach + 0.004]
        outline_plate(
            "fork", outline, holes, 0.0032, mats["plate"], here(car, ay, z0), bevel=0.0005
        )
        _head(mats, here(ax + HEADS, ay, mid), side)
    for px, py in ((0.010, -0.020), (0.010, 0.020)):
        screw(mats["steel"], here(car + px, ay + py, rail_z + 0.0151), 0.0030, spin=py * 90)
    # Rack and pinion, and the knob whoever mended it turned by hand.
    rack("rack", 0.150, 0.0042, 0.012, 0.007, mats["brass"], here(car + 0.012, ay + 0.014, rail_z - 0.020),
         (math.pi, 0, 0))  # fmt: skip
    pinion = here(base_x, ay + 0.020, 0.032 + 0.052)
    gear("wheel", 0.0310, 46, 0.006, mats["brass"], pinion, (math.pi / 2, 0, 0), 0.004, 5)
    rod("shaft", 0.0046, 0.235, here(base_x, ay - 0.012, 0.084), mats["polished"], "Y", 0.0006)
    ribs = 30
    outline = []
    for k in range(ribs * 4):
        r = 0.0215 if k % 4 in (0, 1) else 0.0204
        a = 2 * math.pi * k / (ribs * 4)
        outline.append((r * math.cos(a), r * math.sin(a)))
    outline_plate("knob", outline, [], 0.017, mats["bakelite"], here(base_x, ay - 0.108, 0.084),
                  (math.pi / 2, 0, 0), 0.0012)  # fmt: skip
    rod("knob cap", 0.0110, 0.0016, here(base_x, ay - 0.1256, 0.084), mats["brass"], "Y", 0.0004)
    # Which track it is on: a hundred of them, as it is.
    lean = math.radians(52)
    middle = here(base_x - 0.004, ay - 0.0800, rail_z + 0.0010)

    def on_scale(px, up, out=0.0):
        """`up` its face, that leans back for whoever reads it."""
        return (
            middle[0] + px,
            middle[1] + up * math.cos(lean) - out * math.sin(lean),
            middle[2] + up * math.sin(lean) + out * math.cos(lean),
        )

    box("scale", (0.160, 0.0180, 0.0018), on_scale(0, 0), mats["plate brass"], 0.0004, (lean, 0, 0))
    for px in (-0.074, 0.074):
        box("scale foot", (0.007, 0.022, 0.003), here(base_x - 0.004 + px, ay - 0.070, rail_z - 0.0036),
            mats["steel"], 0.0006)  # fmt: skip
        screw(mats["steel"], on_scale(px, 0.0, 0.0018), 0.0019, on_scale(0, 0, 1.0), spin=px * 40)
    for k in range(51):
        px = -0.0640 + 0.128 * k / 50
        tall = 0.0062 if k % 5 == 0 else 0.0036
        box("mark", (0.00042, tall, 0.00006), on_scale(px, 0.0080 - tall / 2, 0.0018), mats["ink"], 0.0,
            (lean, 0, 0))  # fmt: skip
        if k % 10 == 0:
            text(
                "track",
                str(k * 2),
                0.0062,
                mats["ink"],
                on_scale(px, -0.0036, 0.00186),
                (lean, 0, 0),
            )
    where = on_scale(car + 0.012 - base_x, 0.0100, 0.0030)
    box("pointer", (0.0012, 0.0180, 0.0008), where, mats["red"], 0.0002, (lean, 0, 0))
    # Its magnet, which holds it on the track, and the cables of the heads.
    coil = here(base_x + 0.050, ay + 0.052, 0.034)
    rod("core", 0.0065, 0.060, (coil[0], coil[1], coil[2] + 0.030), mats["dark steel"], "Z", 0.0006)
    for up in (0.004, 0.050):
        rod(
            "cheek", 0.0165, 0.0026, (coil[0], coil[1], coil[2] + up), mats["bakelite"], "Z", 0.0004
        )
    for layer in range(2):
        helix("winding", 0.0128 + 0.0006 * layer, 60, 0.0425, 0.00036, mats["copper"],
              (coil[0], coil[1], coil[2] + 0.0060), steps=36)  # fmt: skip
    for side in (-1, 1):
        start = here(ax + HEADS + 0.010, ay + side * 0.004, mid + 0.0190)
        points = [start, here(car - 0.052, ay + side * 0.005, rail_z + 0.0205),
                  here(car - 0.004, ay + side * 0.007, rail_z + 0.0200),
                  here(car + 0.045, ay + side * 0.012, rail_z + 0.040),
                  here(base_x + 0.066, ay + side * 0.020, rail_z + 0.018),
                  here(base_x + 0.070, ay + side * 0.026, 0.060)]  # fmt: skip
        tube("head cable", points, 0.0022, mats["cloth"], 16)
    box(
        "strip",
        (0.018, 0.090, 0.014),
        here(base_x + 0.066, ay - 0.006, 0.034),
        mats["bakelite"],
        0.0015,
    )
    for k in range(6):
        where = here(base_x + 0.066, ay - 0.043 + k * 0.0148, 0.048)
        screw(mats["brass"], where, 0.0034, spin=k * 1.7)
    for px in (-0.030, 0.018):
        box(
            "clip",
            (0.005, 0.026, 0.0012),
            here(car + px, ay, rail_z + 0.0226),
            mats["brass"],
            0.0004,
        )


def _head(mats, at, side):
    """A shoe of ceramic with its coil, hung from a leaf of steel, a hair away
    from the plate: `side`, 1 over it and -1 under."""
    x, y, z = at
    face = z + side * (THICK / 2 + 0.0009)

    def block(name, size, px, py, away, mat, bevel=0.0005):
        """`away` from the plate, to whichever side this one is."""
        low = face + side * away if side > 0 else face - away - size[2]
        return box(name, size, (x + px, y + py, low), mats[mat], bevel)

    block("shoe", (0.0190, 0.0125, 0.0040), 0, 0, 0.0, "ceramic", 0.0009)
    block("gap", (0.0009, 0.0128, 0.0030), -0.0030, 0, 0.0004, "dark steel", 0.0001)
    block("yoke", (0.0100, 0.0060, 0.0044), 0.0010, 0, 0.0040, "dark steel", 0.0005)
    for px in (-0.0034, 0.0054):
        turn = (0, 0, 0)
        low = face + side * 0.0040 if side > 0 else face - 0.0040 - 0.0040
        helix("head coil", 0.0021, 14, 0.0040, 0.00014, mats["copper"], (x + px, y, low), turn, 24)
    block("leaf", (0.0300, 0.0085, 0.0004), 0.0070, 0, 0.0086, "polished", 0.0001)
    block("gimbal", (0.0225, 0.0170, 0.0012), 0, 0, 0.0076, "brass", 0.0004)
    if side > 0:
        for py in (-0.0056, 0.0056):
            screw(mats["steel"], (x + 0.0160, y + py * 0.5, face + 0.0128), 0.0017, spin=py * 300)
        rod("adjuster", 0.0013, 0.0130, (x, y, face + 0.0170), mats["steel"], "Z", 0.0002)
        gear("adjuster nut", 0.0042, 24, 0.0030, mats["brass"], (x, y, face + 0.0178))
        helix(
            "head spring",
            0.0030,
            5,
            0.0062,
            0.00032,
            mats["polished"],
            (x, y, face + 0.0088),
            ends=0.8,
        )
