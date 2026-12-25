"""The guard's desk, which is where the round begins: walnut with a leather top, his
lamp lit, and on it the radio, his supper, the keys, the paper and a crossword
that is a letter short."""

import math

import numpy as np
import plan
import surfaces
from mathutils import Vector
from shapes import _mesh, add, box, emission, lamp, lathe, material, rod, smooth, tube

from pieces import chair, keys, night_papers, radio, supper, watch_clock
from pieces.parts import Facing, outline_plate, rounded, turned

# From the chair, as the round starts.
SHOT = dict(
    cam=((0.0, -0.980, 1.240), (-0.080, -0.080, 0.880), 35),
    focus=(-0.080, -0.100, 0.800),
    stop=16.0,
    torch=((-0.262, -0.985, 0.990), (-0.080, -0.080, 0.880), 38, 21, 66),
    spill=0.09,
    lens=False,
    moon=2.6,
    exposure=1.2,
    # Not in a case: it stands on its own floor.
    alone=True,
)
WIDE, DEEP, TALL = 1.60, 0.80, 0.75
WARM = (1.0, 0.80, 0.56)
# Where each thing is, from the middle of the desk, and how it is turned.
RADIO = ((-0.045, 0.195), -4)
NEWS = ((-0.335, -0.140), 9)
PUZZLE = ((-0.010, -0.170), -6)
FLASK, CUP = (0.318, 0.185), (0.232, 0.055)
KEYS = (0.194, -0.128)
WATCH = ((-0.152, 0.032), 7)
SUPPER = ((0.366, -0.070), -36)
LAMP, SHADE, SHONE_ON = (-0.500, 0.215), (-0.342, 0.040, 0.268), (-0.170, -0.105, 0.0)
WATTS = 8.16
# How many rings its bulb is made of, from its tip to its neck: enough for no
# step to be seen between one and the next.
BULB_RINGS = 44


def _opal(k, share):
    """One of those rings: brightest over the filament, and browner and dimmer
    towards the neck."""
    glow = float(np.interp(share, (0.0, 0.14, 0.34, 0.50, 0.68, 0.84, 1.0),
                           (3.2, 3.9, 4.5, 4.1, 2.8, 1.6, 0.8)))  # fmt: skip
    brown = max(share - 0.40, 0.0) / 0.60
    mat = emission(f"lamp bulb {k}", (1.0, 0.80 - 0.21 * brown, 0.52 - 0.315 * brown), glow)
    # It is seen, and what lights is the lamp in it: as one more light for each
    # ring, choosing among them drew a wedge of shadow in the shade.
    mat.cycles.emission_sampling = "NONE"
    return mat


def materials():
    return {
        "wood": surfaces.varnished_wood("desk wood", 0.40, 0.14),
        "leather": _leather("desk leather"),
        "gilt": material("desk gilt", (0.360, 0.235, 0.085), 0.40, 0.7),
        "brass": surfaces.brass("desk brass", 0.18),
        "dark": material("desk dark", (0.012, 0.010, 0.009), 0.80),
        "enamel": surfaces.painted_metal("lamp paint", (0.200, 0.018, 0.012), 0.30, 0.24, 0.0040),
        "inside": _inside("lamp inside"),
        "steel": surfaces.valve_metal("lamp steel", (0.50, 0.49, 0.47), 1.0, 0.26),
        "bulb": [_opal(k, (k + 0.5) / BULB_RINGS) for k in range(BULB_RINGS)],
        "cable": surfaces.bakelite("lamp cable", (0.030, 0.020, 0.014), 0.20, 0.3),
    }


def _leather(name):
    """Bottle green, gone pale and shiny where two arms have leant for years."""
    g = surfaces.Graph(name)
    grain = g.node("TexVoronoi", feature="DISTANCE_TO_EDGE")
    g.put(grain.inputs["Vector"], g.at)
    grain.inputs["Scale"].default_value = 1 / 0.0026
    pebble = g.between(grain.outputs["Distance"], 0.0, 0.16)
    tone = g.blend(g.noise(0.110, 4.0), (0.0110, 0.0270, 0.0185), (0.0210, 0.0440, 0.0300))
    worn = g.between(g.noise(0.060, 5.0, 0.62), 0.50, 0.78, (0.0, 0.40))
    tone = g.blend(worn, tone, (0.0420, 0.0560, 0.0360))
    marks = g.scan("Scratches003", "Opacity", wide=0.34)
    tone = g.blend(g.times(marks, 0.30), tone, (0.095, 0.095, 0.066))
    handled = g.scan("Fingerprints002", "Opacity")
    rough = g.plus(g.less(0.46, g.times(worn, 0.16)), g.times(handled, 0.12))
    normal = g.bump(pebble, 0.00014, g.bump(marks, 0.00003))
    return g.done(g.dusted(g.principled(base_color=tone, roughness=rough, normal=normal), 0.08))


def _inside(name):
    """The shade's lining, a hand from a lit bulb. A picture that shows the desk
    would have it all white; it is far darker than it was, for its light to be
    seen falling off from the bulb to the rim, and browner there from the heat.
    What the desk is lit by is the lamp's own light: see `_lamp`."""
    g = surfaces.Graph(name)
    axes = g.node("SeparateXYZ")
    g.put(axes.inputs[0], g.node("TexCoord").outputs["Object"])
    deep = g.between(axes.outputs["Z"], 0.0, 0.050)
    tone = g.blend(deep, (0.0032, 0.0023, 0.0014), (0.0210, 0.0184, 0.0142))
    return g.done(g.principled(base_color=tone, roughness=0.45, specular_ior_level=0.1))


def build(at):
    """`at`, the middle of its feet, on the floor. It gives its lamp."""
    mats = materials()
    x, y, z = at

    def here(px, py, pz=0.0):
        """From the middle of its top."""
        return Vector((x + px, y + py, z + TALL + pz))

    _table(mats, Vector(at))
    top = 0.0007
    (px, py), turn = RADIO
    with Facing(here(px, py), math.radians(turn)):
        radio.build(here(px, py, top))
    papers = night_papers.materials()
    (px, py), turn = NEWS
    night_papers.newspaper(papers, here(px, py, top), math.radians(turn))
    (px, py), turn = PUZZLE
    night_papers.crossword(papers, here(px, py, top), math.radians(turn))
    flask = supper.flask_materials()
    supper.flask(flask, here(*FLASK, top))
    with Facing(here(*CUP), math.radians(-28)):
        supper.cup(flask, here(*CUP, top))
    keys.bunch(keys.materials(), here(*KEYS, top))
    (px, py), turn = WATCH
    with Facing(here(px, py), math.radians(turn)):
        watch_clock.build(here(px, py, top))
    (px, py), turn = SUPPER
    with Facing(here(px, py), math.radians(turn)):
        supper.sandwich(supper.food_materials(), here(px, py, top))
    return _lamp(mats, here)


# -- the desk -----------------------------------------------------------------


def _table(mats, at):
    x, y, z = at
    wood, upright = mats["wood"], (math.pi / 2, 0, 0)

    def put(name, size, px, py, pz, mat=wood, bevel=0.004):
        return box(name, size, (x + px, y + py, z + pz), mat, bevel)

    # The top: a thick edge, a step under it, and the leather let into it.
    put("desk top", (WIDE, DEEP, 0.030), 0, 0, TALL - 0.030, bevel=0.0070)
    put("desk step", (WIDE - 0.036, DEEP - 0.036, 0.016), 0, 0, TALL - 0.045, bevel=0.0050)
    put("desk frame", (WIDE - 0.060, DEEP - 0.060, 0.030), 0, 0, TALL - 0.074)
    inlay = (x, y, z + TALL - 0.0005)
    outline_plate(
        "inlay", rounded(1.320, 0.560, 0.010, 5), [], 0.0012, mats["leather"], inlay, bevel=0.0003
    )
    for out, thick in ((0.0, 0.0016), (0.0060, 0.0007)):
        wide, deep = 1.290 - 2 * out, 0.530 - 2 * out
        hole = rounded(wide - 2 * thick, deep - 2 * thick, 0.008, 5)
        line = (x, y, z + TALL + 0.0006)
        outline_plate(
            "gilt line",
            rounded(wide, deep, 0.009, 5),
            [hole],
            0.00016,
            mats["gilt"],
            line,
            bevel=0.00004,
        )
    # Two pedestals with three drawers each, one more between them, and a back.
    for side in (-1, 1):
        px = side * 0.560
        put("pedestal", (0.410, 0.680, 0.612), px, 0.0, 0.064)
        put("plinth", (0.380, 0.640, 0.066), px, 0.0, 0.0, mats["dark"], 0.002)
        put("plinth rail", (0.424, 0.694, 0.022), px, 0.0, 0.058, bevel=0.0060)
        low = 0.092
        for tall in (0.226, 0.166, 0.156):
            _drawer(mats, Vector((x + px, y - 0.340, z + low)), 0.366, tall)
            low += tall + 0.008
        # What is seen of it on the way to the door.
        for dx in (-1, 1):
            panel = rounded(0.560, 0.480, 0.004, 3)
            hole = rounded(0.460, 0.380, 0.003, 3)
            out = (math.pi / 2, 0, math.pi / 2 * dx)
            face = (x + px + dx * 0.2045, y, z + 0.372)
            outline_plate("side frame", panel, [hole], 0.0090, wood, face, out, 0.0024)
    _drawer(mats, Vector((x, y - 0.320, z + 0.592)), 0.690, 0.078)
    put("desk back", (0.730, 0.020, 0.520), 0, 0.300, 0.156)
    hole = rounded(0.580, 0.360, 0.003, 3)
    outline_plate(
        "back frame", rounded(0.690, 0.470, 0.004, 3), [hole], 0.0090, wood,
        (x, y + 0.309, z + 0.415), (math.pi / 2, 0, math.pi), 0.0024,
    )  # fmt: skip
    for side in (-1, 1):
        outline_plate(
            "back frame", rounded(0.360, 0.500, 0.004, 3), [rounded(0.250, 0.390, 0.003, 3)], 0.0090, wood,
            (x + side * 0.560, y + 0.3395, z + 0.372), (math.pi / 2, 0, math.pi), 0.0024,
        )  # fmt: skip
    # One little door-plate, as every piece of the museum's furniture has.
    outline_plate("desk plate", rounded(0.040, 0.016, 0.003, 4), [(-0.0165, 0, 0.0012), (0.0165, 0, 0.0012)],
                  0.0010, mats["brass"], (x + 0.700, y - 0.3702, z + TALL - 0.060), upright, 0.0002)  # fmt: skip


def _drawer(mats, foot, wide, tall):
    """Its front, by the middle of its lower edge, looking to -Y."""
    upright = (math.pi / 2, 0, 0)
    middle = foot + Vector((0, 0, tall / 2))
    front = rounded(wide, tall, 0.0030, 3)
    outline_plate("drawer", front, [], 0.0180, mats["wood"], middle, upright, 0.0035)
    face = middle + Vector((0, -0.0180, 0))
    if tall > 0.1:
        hole = rounded(wide - 0.056, tall - 0.056, 0.0020, 3)
        rim = rounded(wide - 0.036, tall - 0.036, 0.0026, 3)
        outline_plate("drawer rim", rim, [hole], 0.0040, mats["wood"], face, upright, 0.0016)
    # A pull that swings from two posts, and the lock over it.
    brass = mats["brass"]
    for side in (-1, 1):
        lathe("pull post", [(0.0100, 0), (0.0100, 0.0012), (0.0052, 0.0030), (0.0050, 0.0125), (0.0040, 0.0140),
                            (0, 0.0142)], brass, face + Vector((side * 0.040, 0, 0)), upright, 32)  # fmt: skip
    bow = [(-0.040, 0.0095, 0.0), (-0.0405, 0.0125, -0.0100), (-0.030, 0.0140, -0.0200), (0.0, 0.0145, -0.0225),
           (0.030, 0.0140, -0.0200), (0.0405, 0.0125, -0.0100), (0.040, 0.0095, 0.0)]  # fmt: skip
    tube("pull", [face + Vector((px, -out, up)) for px, out, up in bow], 0.0026, brass)
    lock = face + Vector((0, 0, tall / 2 - 0.0150))
    lathe(
        "lock",
        [(0.0072, 0), (0.0072, 0.0010), (0.0060, 0.0018), (0, 0.0018)],
        brass,
        lock,
        upright,
        32,
    )
    box(
        "keyhole",
        (0.0018, 0.0060, 0.0003),
        lock + Vector((0, -0.0018, -0.0010)),
        mats["dark"],
        0.0,
        upright,
    )


# -- the lamp -----------------------------------------------------------------


def _lamp(mats, here):
    """A bendy one: its neck stays wherever it is left."""
    foot = here(*LAMP, 0.0007)
    base = [(0, 0), (0.0720, 0), (0.0735, 0.0012), (0.0740, 0.0090), (0.0725, 0.0120), (0.0640, 0.0165),
            (0.0400, 0.0215), (0.0190, 0.0250), (0.0150, 0.0280), (0.0140, 0.0340), (0.0128, 0.0352),
            (0, 0.0352)]  # fmt: skip
    lathe("lamp foot", base, mats["enamel"], foot, steps=96)
    ring = [
        (0.0105, 0.0350),
        (0.0115, 0.0356),
        (0.0115, 0.0420),
        (0.0090, 0.0432),
        (0.0060, 0.0434),
    ]
    lathe("lamp ring", ring, mats["brass"], foot, steps=48)
    switch = foot + Vector((0.030, -0.036, 0.0222))
    rod("lamp switch", 0.0066, 0.0050, switch, mats["brass"], "Z", 0.0008, 32)
    rod(
        "lamp switch",
        0.0042,
        0.0070,
        switch + Vector((0, 0, 0.0040)),
        mats["dark"],
        "Z",
        0.0010,
        32,
    )

    shade, target = here(*SHADE), here(*SHONE_ON)
    way = (target - shade).normalized()
    neck = shade - way * 0.112
    path = [
        foot + Vector((0, 0, 0.042)),
        foot + Vector((-0.004, 0.003, 0.140)),
        foot + Vector((0.004, -0.004, 0.250)),
        neck - way * 0.036 + Vector((-0.034, 0.030, -0.006)),
        neck,
    ]
    _corrugated("lamp neck", path, 0.0064, 0.00070, 0.0036, mats["steel"])
    _shade(mats, shade, way)
    light = lamp("POINT", "desk lamp", WATTS, WARM, shade - way * 0.030, shadow_soft_size=0.018)
    back = foot + Vector((-0.020, 0.071, 0.0050))
    lead = [back, back + Vector((-0.010, 0.045, 0.0)), back + Vector((0.004, 0.115, -0.0005))]
    lead += [lead[-1] + Vector((0.001, 0.0195, -0.020)), lead[-1] + Vector((0.002, 0.0200, -0.300))]
    tube("lamp cable", lead, 0.0027, mats["cable"])
    return light


def _shade(mats, mouth, way):
    """`mouth`, the middle of its opening, which looks along `way`."""
    rot = turned(-way)
    outside = [(0.0655, 0.0), (0.0662, 0.0008), (0.0658, 0.0040), (0.0625, 0.0230), (0.0540, 0.0420),
               (0.0410, 0.0560), (0.0280, 0.0640), (0.0205, 0.0680), (0.0190, 0.0710), (0.0186, 0.0960),
               (0.0170, 0.0985), (0.0080, 0.1000), (0.0070, 0.1120), (0, 0.1125)]  # fmt: skip
    inside = [(0, 0.0660), (0.0200, 0.0660), (0.0275, 0.0625), (0.0400, 0.0548), (0.0528, 0.0410),
              (0.0612, 0.0226), (0.0645, 0.0040), (0.0648, 0.0008), (0.0655, 0.0)]  # fmt: skip
    lathe("lamp shade", outside, mats["enamel"], mouth, rot, 144)
    # Round too between those points: the engine lights it corner by corner.
    line = np.array(inside)
    far = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
    spots = np.unique(np.concatenate([far, np.linspace(0, far[-1], 48)]))
    inside = [
        (float(np.interp(s, far, line[:, 0])), float(np.interp(s, far, line[:, 1]))) for s in spots
    ]
    lathe("lamp inside", inside, mats["inside"], mouth, rot, 144)
    socket = [(0, 0.0445), (0.0112, 0.0445), (0.0118, 0.0455), (0.0118, 0.0480), (0.0134, 0.0490),
              (0.0134, 0.0660)]  # fmt: skip
    lathe("lamp socket", socket, mats["brass"], mouth, rot, 48)
    # The bulb, opal glass: a ring after another, from its tip to its neck, each
    # as bright as it is seen, for it to be round and not a disc.
    round_ = [(0.0195 * math.cos(a), 0.0205 + 0.0195 * math.sin(a)) for a in
              np.linspace(-math.pi / 2, 0.23 * math.pi, 60)]  # fmt: skip
    # From its widest it goes into the neck in one curve, and not in a corner.
    (ax, ay), (dx, dy) = round_[-1], (0.0100, 0.0450)
    bx, by = ax - 0.0036, ay + 0.0040
    neck = [
        ((1 - t) ** 2 * ax + 2 * t * (1 - t) * bx + t * t * dx,
         (1 - t) ** 2 * ay + 2 * t * (1 - t) * by + t * t * dy)
        for t in np.linspace(0.05, 1, 20)
    ]  # fmt: skip
    line = np.array(round_ + neck)
    far = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
    spots = np.linspace(0, far[-1], BULB_RINGS + 1)
    glass = [
        (float(np.interp(s, far, line[:, 0])), float(np.interp(s, far, line[:, 1]))) for s in spots
    ]
    for k, (low, high) in enumerate(zip(glass, glass[1:])):
        ring = lathe("lamp bulb", [low, high], mats["bulb"][k], mouth, rot, 96)
        # The light is inside it.
        ring.visible_shadow = False


def _corrugated(name, path, radius, ridge, pitch, mat):
    """A flexible pipe through `path`: a ridge every `pitch`."""
    points = np.array([tuple(p) for p in path])
    ends = np.vstack([2 * points[0] - points[1], points, 2 * points[-1] - points[-2]])
    line = []
    for k in range(1, len(ends) - 2):
        a, b, c, d = ends[k - 1 : k + 3]
        for t in np.linspace(0, 1, 80, endpoint=False):
            line.append(
                0.5
                * (
                    2 * b
                    + (c - a) * t
                    + (2 * a - 5 * b + 4 * c - d) * t**2
                    + (3 * b - a - 3 * c + d) * t**3
                )
            )
    line = np.array([*line, points[-1]])
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    count, sides = int(far[-1] / pitch * 5), 20
    spots = np.linspace(0, far[-1], count)
    middle = np.stack([np.interp(spots, far, line[:, n]) for n in range(3)], axis=1)
    ahead = np.gradient(middle, axis=0)
    side, verts, faces = Vector((0, 1, 0)), [], []
    for k in range(count):
        front = Vector(ahead[k]).normalized()
        side = (side - front * side.dot(front)).normalized()
        up = front.cross(side)
        r = radius + ridge * math.cos(2 * math.pi * spots[k] / pitch)
        for n in range(sides):
            a = 2 * math.pi * n / sides
            verts.append(Vector(middle[k]) + (side * math.cos(a) + up * math.sin(a)) * r)
    for k in range(count - 1):
        for n in range(sides):
            m = (n + 1) % sides
            faces.append((k * sides + n, k * sides + m, (k + 1) * sides + m, (k + 1) * sides + n))
    add(name, smooth(_mesh(name, verts, faces), 60), mat)


# -- where it stands, for a picture of it ---------------------------------------


def around():
    """A floor and a wall behind, as dark as the museum's."""
    floor = surfaces.scanned("desk floor", "herringbone_parquet", 0.45)
    wall = surfaces.scanned("desk wall", "painted_plaster_wall", 0.55)
    enamel = material("desk enamel", (0.034, 0.066, 0.053), 0.40)
    box("floor", (8, 8, 0.1), (0, 1.5, -0.1), floor, 0.0)
    box("wall", (8, 0.2, 1.8), (0, 4.8, 1.24), wall, 0.0)
    box("enamel", (8, 0.22, 1.24), (0, 4.8, 0.0), enamel, 0.0)
    # And the chair, where the plan has it.
    middle, place = (
        next(entry[2] for entry in plan.THINGS if entry[1] == f"guard's {what}")
        for what in ("desk", "chair")
    )
    spot = (place[0] - middle[0], place[1] - middle[1], 0.0)
    with Facing(spot, math.radians(plan.CHAIR_TURN)):
        chair.build(spot)
