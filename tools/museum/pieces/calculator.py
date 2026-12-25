"""The crank calculator: a cylinder of brass between two cheeks of walnut. One
sets a number with its levers, gives the crank a turn, and it is added. It has
just done the same sum as the desk computer: 36500, 21750, 9025 and, still on
its levers, 7314. Around 1890."""

import math

import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, lathe, material, printed_round, rod, smooth, text

from pieces.parts import MAKER, Facing, gear, helix, outline_plate, rounded, screw, turned

SHOT = dict(
    cam=((0.200, -0.560, 1.255), (0.020, -0.006, 0.940), 44),
    focus=(0.010, -0.070, 0.945),
    stop=14.0,
    torch=((-0.380, -0.680, 1.340), (0.010, -0.020, 0.945), 46, 24, 60),
    spill=0.13,
    moon=2.0,
    exposure=1.30,
    board=(0.075, 0.012, 0.014),
)

# The cylinder: how thick, how long and how high its axis is over the base.
R, HALF, AXIS = 0.0500, 0.1130, 0.0760
BASE = 0.0340
COLUMNS, SET, SUM, TURNS = 9, "000007314", "0000074589", "0004"
# Where the levers' slots start and end, in degrees up from the front.
FIRST, STEP = 116.0, 9.6


def _polished():
    """Brass that somebody still rubs now and then: bright where a cloth gets,
    brown round every slot, with the fine rings of the lathe."""
    g = surfaces.Graph("polished brass")
    handled = g.scan("Fingerprints002", "Opacity", offset=(0.13, 0.42, 0.27))
    marks = g.scan("Scratches005", "Opacity", wide=0.24)
    rings = g.noise(0.0006, 3.0, 0.7, g.moved((1.0, 0.02, 0.02)))
    dull = g.between(g.plus(g.noise(0.024, 5.0, 0.62), g.times(g.corners(0.007), 0.75)), 0.58, 1.10)
    dull = g.most(g.less(dull, g.times(g.edges(0.0030), 0.5)), 0.0)
    colour = g.blend(dull, (0.83, 0.57, 0.24), (0.33, 0.18, 0.068))
    rough = g.plus(
        g.plus(0.13, g.times(dull, 0.26)), g.plus(g.times(handled, 0.17), g.times(marks, 0.18))
    )
    normal = g.bump(rings, 0.0000060, g.bump(marks, 0.000020, g.bump(g.noise(0.030, 2.0), 0.00012)))
    shader = g.principled(
        base_color=colour,
        metallic=1.0,
        roughness=g.plus(rough, g.times(rings, 0.05)),
        normal=normal,
    )
    return g.done(g.dusted(shader, 0.20))


def _worn_grip():
    """The crank's handle: the varnish is gone where a hand has turned it."""
    g = surfaces.Graph("worn grip")
    grain = g.noise(0.0011, 4.0, 0.65, g.moved((0.10, 1.0, 1.0)))
    own = g.node("SeparateXYZ")
    g.put(own.inputs[0], g.node("TexCoord").outputs["Object"])
    middle = g.math("ABSOLUTE", g.less(own.outputs["Z"], 0.0260))
    gone = g.between(
        g.plus(middle, g.times(g.less(g.noise(0.009, 5.0), 0.5), 0.016)), 0.0110, 0.0210, (1.0, 0.0)
    )
    dark = g.blend(grain, (0.070, 0.030, 0.014), (0.135, 0.062, 0.028))
    light = g.blend(grain, (0.270, 0.150, 0.072), (0.400, 0.245, 0.125))
    shader = g.principled(
        base_color=g.blend(gone, dark, light),
        roughness=g.blend(gone, 0.50, 0.30),
        coat_weight=g.times(g.less(1.0, gone), 0.8),
        coat_roughness=0.12,
        normal=g.bump(grain, 0.000025),
    )
    return g.done(shader)


def materials():
    return {
        "cover": _polished(),
        "brass": surfaces.brass("calculator brass", 0.25),
        "wood": surfaces.varnished_wood("calculator wood", dark=0.50, dust=0.22),
        "dark wood": surfaces.varnished_wood("calculator dark wood", dark=0.26, dust=0.20),
        "grip": _worn_grip(),
        "steel": surfaces.valve_metal("calculator steel", (0.50, 0.49, 0.47), 1.0, 0.22),
        "blued": surfaces.valve_metal("blued steel", (0.055, 0.070, 0.130), 1.0, 0.24),
        "dark": surfaces.valve_metal("calculator dark", (0.075, 0.070, 0.062), 0.9, 0.45),
        "ivory": surfaces.old_paper("celluloid", (0.76, 0.70, 0.55)),
        "ink": material("calculator ink", (0.016, 0.013, 0.011), 0.5),
        "niello": material("engraved", (0.020, 0.013, 0.008), 0.7),
        "bell": surfaces.valve_metal("bell", (0.70, 0.68, 0.62), 1.0, 0.12),
        "felt": material("calculator felt", (0.020, 0.045, 0.026), 0.95),
    }


def build(at):
    mats = materials()
    x, y, z = at
    with Facing((x, y, z), math.radians(7)):

        def here(px, py, pz=0.0):
            return Vector((x + px, y + py, z + pz))

        _base(mats, here)
        _cylinder(mats, here)
        _levers(mats, here)
        _carriage(mats, here)
        _crank(mats, here)
        _bell(mats, here)


def _base(mats, here):
    box("foot", (0.372, 0.206, 0.012), here(0, -0.012, 0.0050), mats["dark wood"], 0.0040)
    box("base", (0.352, 0.186, 0.018), here(0, -0.012, 0.0165), mats["wood"], 0.0055)
    for px in (-0.160, 0.160):
        for py in (-0.092, 0.068):
            lathe("pad", [(0.0, 0), (0.0110, 0), (0.0115, 0.0008), (0.0115, 0.0056), (0, 0.0056)], mats["brass"],
                  here(px, py, 0.0002), steps=40)  # fmt: skip
    # A line of brass let into the wood.
    for py in (-0.0980, 0.0740):
        box("inlay", (0.3360, 0.0013, 0.0006), here(0, py, BASE + 0.00015), mats["cover"], 0.0001)
    for px in (-0.1680, 0.1680):
        box(
            "inlay",
            (0.0013, 0.1720, 0.0006),
            here(px, -0.0120, BASE + 0.00015),
            mats["cover"],
            0.0001,
        )
    # The two cheeks, turned, and what bolts them down.
    for side in (-1, 1):
        px = side * (HALF + 0.0110)
        axis = here(px, 0, BASE + AXIS)
        disc = [(0.0, -0.0110), (0.0560, -0.0110), (0.0590, -0.0090), (0.0600, -0.0060), (0.0585, -0.0030),
                (0.0600, 0.0), (0.0585, 0.0030), (0.0600, 0.0060), (0.0590, 0.0090), (0.0560, 0.0110), (0, 0.0110)]  # fmt: skip
        lathe("cheek", disc, mats["wood"], axis, turned((1, 0, 0)), 160)
        block = [
            (-0.0440, 0.0),
            (0.0440, 0.0),
            (0.0400, 0.0080),
            (0.0320, 0.0400),
            (-0.0320, 0.0400),
            (-0.0400, 0.0080),
        ]
        outline_plate("cheek foot", block, [], 0.0210, mats["wood"], here(px + 0.0105, 0, BASE - 0.0004),
                      (math.pi / 2, 0, math.pi / 2), 0.0022)  # fmt: skip
        out = turned((side, 0, 0))
        cap = [(0.0, 0.0), (0.0330, 0.0), (0.0340, 0.0010), (0.0340, 0.0024), (0.0300, 0.0036), (0.0140, 0.0040),
               (0.0130, 0.0080), (0.0118, 0.0092), (0, 0.0092)]  # fmt: skip
        lathe("cap", cap, mats["cover"], here(side * (HALF + 0.0220), 0, BASE + AXIS), out, 128)
        for k in range(4):
            a = math.radians(45 + 90 * k)
            where = here(
                side * (HALF + 0.0251), 0.0240 * math.cos(a), BASE + AXIS + 0.0240 * math.sin(a)
            )
            screw(mats["blued"], where, 0.0032, (side, 0, 0), spin=k * 1.2 + side)


def _column(k):
    """The middle of the slot of the `k`th figure, from the left."""
    return -0.0850 + k * 0.0205


def _angle(figure):
    return math.radians(FIRST - STEP * figure)


def _cylinder(mats, here):
    """The cover, one sheet bent round with a slot for each lever; under it,
    what the crank turns."""
    axis = here(0, 0, BASE + AXIS)
    slot, top, low = 0.0019, _angle(0) + math.radians(3.4), _angle(9) - math.radians(3.4)
    stops = [-HALF]
    for k in range(COLUMNS):
        stops += [_column(k) - slot, _column(k) + slot]
    stops.append(HALF)
    # Enough steps for the slots to end where they should.
    turns = sorted({low, top, *(low + (top - low) * j / 44 for j in range(45)),
                    *(top + (2 * math.pi + low - top) * j / 110 for j in range(1, 110))})  # fmt: skip
    verts, faces = [], []
    for px in stops:
        verts += [axis + Vector((px, -R * math.cos(a), R * math.sin(a))) for a in turns]
    count = len(turns)
    for i in range(len(stops) - 1):
        for j in range(count):
            n = (j + 1) % count
            if i % 2 and low - 1e-6 <= turns[j] < top - 1e-6:
                continue
            faces.append((i * count + j, i * count + n, (i + 1) * count + n, (i + 1) * count + j))
    cover = add("cover", smooth(_mesh("cover", verts, faces), 40), mats["cover"])
    solid = cover.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness, solid.offset = 0.0016, 1.0
    solid.use_even_offset = True
    bevel = cover.modifiers.new("Bevel", "BEVEL")
    bevel.width, bevel.segments, bevel.limit_method = 0.00025, 2, "ANGLE"
    bevel.angle_limit = math.radians(50)
    for side in (-1, 1):
        ring = [(R - 0.001, -0.0030), (R + 0.0022, -0.0030), (R + 0.0030, -0.0018), (R + 0.0030, 0.0018),
                (R + 0.0022, 0.0030), (R - 0.001, 0.0030)]  # fmt: skip
        lathe(
            "band",
            ring,
            mats["cover"],
            axis + Vector((side * (HALF - 0.0040), 0, 0)),
            turned((1, 0, 0)),
            200,
        )
    profile = [(0.0, -HALF + 0.004)]
    for k in range(COLUMNS):
        px = _column(k)
        profile += [
            (0.0400, px - 0.0072),
            (0.0452, px - 0.0068),
            (0.0452, px + 0.0068),
            (0.0400, px + 0.0072),
        ]
    profile.append((0.0, HALF - 0.004))
    lathe("rotor", profile, mats["dark"], axis, turned((1, 0, 0)), 128)
    # The figures beside each slot, and a line for each.
    for k in range(COLUMNS):
        for figure in range(10):
            a = _angle(figure)
            centre = axis + Vector((_column(k) - 0.0066, 0, 0))
            printed_round(
                "figure",
                str(figure),
                0.0078,
                mats["niello"],
                R + 0.00006,
                centre,
                (math.pi / 2 - a, 0, 0),
            )
    name = axis + Vector((0.0, 0, 0))
    printed_round(
        "maker",
        f"{MAKER}  ·  Nº 0020",
        0.0074,
        mats["niello"],
        R + 0.00006,
        name,
        (math.radians(-46), 0, 0),
    )


def _levers(mats, here):
    axis = here(0, 0, BASE + AXIS)
    for k, figure in enumerate(SET):
        a = _angle(int(figure))
        out = Vector((0, -math.cos(a), math.sin(a)))
        root = axis + Vector((_column(k), 0, 0)) + out * (R - 0.0040)
        stem = [(0.0, 0.0), (0.0014, 0.0), (0.0014, 0.0088), (0.0024, 0.0100), (0.0029, 0.0118), (0.0027, 0.0136),
                (0.0016, 0.0148), (0, 0.0150)]  # fmt: skip
        lathe("lever", stem, mats["steel"], root, turned(out), 32)


def _carriage(mats, here):
    """What moves along in front, with the sum in its windows and how many
    turns it took."""
    lean = math.radians(38)
    long, tall = 0.2560, 0.0440
    middle = here(0.0, -0.0830, BASE + 0.0185)
    turn = Matrix.Rotation(lean, 3, "X")
    rot = turn.to_euler()

    def on(px, py, pz=0.0):
        return middle + turn @ Vector((px, py, pz))

    holes, half = [], 0.0040
    places = [0.0020 + k * 0.0122 for k in range(len(SUM))]
    others = [-0.1030 + k * 0.0122 for k in range(len(TURNS))]
    for px in (*places, *others):
        holes.append(
            [(px - half, -0.0045), (px + half, -0.0045), (px + half, 0.0045), (px - half, 0.0045)]
        )
    outline_plate(
        "face", rounded(long, tall, 0.0030, 5), holes, 0.0024, mats["cover"], on(0, 0), rot, 0.0004
    )
    box(
        "inside",
        (long - 0.006, 0.0300, 0.0008),
        on(0, 0, -0.0120),
        mats["dark"],
        0.0,
        rot,
    )
    box(
        "carriage foot",
        (long + 0.004, 0.0520, 0.0040),
        here(0, -0.0800, BASE + 0.0002),
        mats["brass"],
        0.0010,
    )
    for side in (-1, 1):
        outline = [
            (-0.0250, 0.0),
            (0.0230, 0.0),
            (0.0230, 0.0340),
            (0.0150, 0.0340),
            (-0.0250, 0.0062),
        ]
        outline_plate("end", outline, [], 0.0036, mats["cover"], here(side * (long / 2 - 0.0018) - 0.0018, -0.0800, BASE + 0.0004),
                      (math.pi / 2, 0, math.pi / 2), 0.0006)  # fmt: skip
        # A wing nut that puts it all back to nought.
        stub = here(side * (long / 2 + 0.0030), -0.0760, BASE + 0.0140)
        rod("stub", 0.0034, 0.0100, stub, mats["steel"], "X", 0.0004, 32)
        hub = stub + Vector((side * 0.0070, 0, 0))
        lathe("wing hub", [(0.0, -0.0035), (0.0050, -0.0035), (0.0054, -0.0028), (0.0044, 0.0030), (0.0030, 0.0044), (0, 0.0046)],
              mats["cover"], hub, turned((side, 0, 0)), 48)  # fmt: skip
        for wing in (-1, 1):
            shape = [(0.0030, -0.0022), (0.0090, -0.0044), (0.0136, -0.0030), (0.0148, 0.0010), (0.0120, 0.0042),
                     (0.0076, 0.0040), (0.0030, 0.0024)]  # fmt: skip
            shape = [(px, py) if wing > 0 else (-px, -py) for px, py in shape]
            outline_plate("wing", shape, [], 0.0020, mats["cover"], hub - Vector((0.0010, 0, 0)),
                          (math.pi / 2, math.radians(24 * side), math.pi / 2), 0.0007)  # fmt: skip
    # The wheels: each figure looks out, and a little of the ones beside it.
    r = 0.0105
    for places_, figures in ((places, SUM), (others, TURNS)):
        for px, figure in zip(places_, figures):
            centre = on(px, 0.0, 0.0010 - r)
            drum = [(0.0, -0.0043), (r, -0.0043), (r, 0.0043), (0.0, 0.0043)]
            lathe("wheel", drum, mats["ivory"], centre, turned((1, 0, 0)), 64)
            for off in (-1, 0, 1):
                body = str((int(figure) + off) % 10)
                printed_round(
                    "sum",
                    body,
                    0.0074,
                    mats["ink"],
                    r + 0.00005,
                    centre,
                    (lean + off * math.radians(36), 0, 0),
                )
    for px, body in ((0.0569, "RESULTADO · RESULT"), (-0.0847, "VUELTAS · TURNS")):
        text("says", body, 0.0044, mats["ivory"], on(px, -0.0118, 0.00246), rot)
    for px in (*places[1::3],):
        text("comma", "▾", 0.0040, mats["niello"], on(px + 0.0061, 0.0078, 0.00246), rot)
    for px in (-0.1220, 0.1220):
        for py in (-0.0170, 0.0170):
            screw(
                mats["blued"],
                on(px, py, 0.0024),
                0.0019,
                turn @ Vector((0, 0, 1)),
                spin=px * 40 + py * 90,
            )


def _crank(mats, here):
    """At its right: an arm of steel, a pin that keeps it at rest and the
    handle."""
    axis = here(HALF + 0.0310, 0, BASE + AXIS)
    way, aim = (1, 0, 0), math.radians(112)
    lathe("ratchet cap", [(0.0, 0.0), (0.0110, 0.0), (0.0114, 0.0008), (0.0114, 0.0060), (0.0100, 0.0074), (0, 0.0078)],
          mats["cover"], axis + Vector((0.0058, 0, 0)), turned(way), 72)  # fmt: skip
    gear(
        "ratchet",
        0.0205,
        40,
        0.0030,
        mats["steel"],
        axis + Vector((-0.0004, 0, 0)),
        (math.pi / 2, 0, math.pi / 2),
        0.004,
    )
    long = 0.0660
    shape = []
    for k in range(17):
        a = math.pi / 2 + math.pi * k / 16
        shape.append((0.0105 * math.cos(a), 0.0105 * math.sin(a)))
    for k in range(17):
        a = -math.pi / 2 + math.pi * k / 16
        shape.append((long + 0.0070 * math.cos(a), 0.0070 * math.sin(a)))
    basis = Matrix.Rotation(aim, 3, "X") @ Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0)))
    start = axis + Vector((0.0032, 0, 0))
    outline_plate("arm", shape, [], 0.0046, mats["steel"], start, basis.to_euler(), 0.0010)
    end = start + basis @ Vector((long, 0, 0.0046))
    collar = [
        (0.0, 0.0),
        (0.0064, 0.0),
        (0.0068, 0.0006),
        (0.0068, 0.0030),
        (0.0048, 0.0040),
        (0, 0.0040),
    ]
    lathe("grip collar", collar, mats["cover"], end, turned(way), 56)
    grip = [(0.0, 0.0002), (0.0060, 0.0002), (0.0074, 0.0020), (0.0078, 0.0060), (0.0092, 0.0140), (0.0108, 0.0240),
            (0.0112, 0.0320), (0.0104, 0.0410), (0.0084, 0.0480), (0.0050, 0.0518), (0.0, 0.0526)]  # fmt: skip
    lathe("grip", grip, mats["grip"], end + Vector((0.0040, 0, 0)), turned(way), 96)
    rod("grip pin", 0.0026, 0.0022, end + Vector((0.0570, 0, 0)), mats["steel"], "X", 0.0008, 32)
    helix(
        "grip spring",
        0.0050,
        3,
        0.0036,
        0.0005,
        mats["steel"],
        end + Vector((0.0002, 0, 0)),
        turned(way),
    )


def _bell(mats, here):
    """At its left, for when the sum doesn't fit."""
    foot = here(-HALF - 0.0110, 0.0, BASE + AXIS + 0.0590)
    rod("bell post", 0.0030, 0.0200, foot + Vector((0, 0, 0.0070)), mats["brass"], "Z", 0.0004, 32)
    r = 0.0215
    dome = []
    for k in range(17):
        a = math.pi / 2 * k / 16
        dome.append((r * math.cos(a) + 0.0012 * (1 - k / 16) ** 6, 0.0145 * math.sin(a)))
    lathe("bell", dome, mats["bell"], foot + Vector((0, 0, 0.0115)), steps=128)
    inside = [(max(px - 0.0011, 0.0), pz - 0.0009) for px, pz in reversed(dome)]
    lathe("bell inside", inside, mats["bell"], foot + Vector((0, 0, 0.0115)), steps=128)
    lathe("bell nut", [(0.0, 0.0), (0.0042, 0.0), (0.0044, 0.0008), (0.0034, 0.0034), (0, 0.0044)], mats["brass"],
          foot + Vector((0, 0, 0.0256)), steps=48)  # fmt: skip
    hammer = foot + Vector((0.0245, -0.0060, 0.0100))
    rod("hammer", 0.0032, 0.0070, hammer, mats["brass"], "X", 0.0008, 32)
    arm = rod(
        "hammer arm",
        0.0010,
        0.0200,
        hammer + Vector((0.0020, 0.0030, -0.0092)),
        mats["steel"],
        "Z",
        0.0002,
        16,
    )
    arm.rotation_euler = (math.radians(-16), 0, 0)
