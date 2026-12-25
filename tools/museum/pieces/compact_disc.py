"""The compact disc: one on its spindle, with its written side to whoever looks,
that goes round slowly and splits the torch's light; and its case, with the
cover of a record nobody ever made. Around 1985."""

import math

import surfaces
from mathutils import Euler, Matrix, Vector
from shapes import _mesh, add, box, lathe, material, rod, text, thin_glass, tube

from pieces.optics import Lit, outwards, split_light, with_light
from pieces.parts import MAKER, screw, turned

# In metres, as the standard has them: 120 mm across, 1.2 mm thick, a hole of
# 15 and the tracks from 23 to 58, 1.6 thousandths of a millimetre apart.
OUTER, HOLE, THICK = 0.060, 0.0075, 0.0012
HUB, INNER, WRITTEN, END = 0.0165, 0.0225, 0.0535, 0.0583
TRACKS = 1600.0

CENTRE, LEAN, FACE = (0.055, 0.010, 0.0985), math.radians(7), math.radians(17)
TORCH, POINTS_AT = (-0.395, -0.560, 1.330), (-0.010, 0.005, 0.945)
SPOT = 25

SHOT = dict(
    cam=((0.050, -0.455, 1.010), (0.004, 0.0, 0.9385), 50),
    focus=(-0.010, 0.020, 0.955),
    stop=18.0,
    torch=(TORCH, POINTS_AT, 40, SPOT, 60),
    spill=0.10,
    moon=1.6,
    exposure=1.0,
    board=(0.020, 0.024, 0.034),
)


def _written():
    """The aluminium under the plastic: a mirror with a groove in it that goes
    round twenty thousand times."""
    g = surfaces.Graph("written side")
    own = g.node("TexCoord").outputs["Object"]
    flat = g.node("VectorMath", operation="MULTIPLY")
    g.put(flat.inputs[0], own)
    flat.inputs[1].default_value = (1, 1, 0)
    far = g.node("VectorMath", operation="LENGTH")
    g.put(far.inputs[0], flat.outputs[0])
    away = far.outputs["Value"]
    # Past what is recorded there are no pits, only the groove: brighter.
    empty = g.between(away, WRITTEN - 0.0002, WRITTEN + 0.0002)
    lights = [
        Lit(TORCH, (1.0, 0.84, 0.64), 5.0, 0.075, cone=(POINTS_AT, SPOT)),
        # The windows behind whoever looks and in the roof, wider and fainter.
        Lit((-0.30, -0.72, 0.42), (0.70, 0.82, 1.0), 0.34, 0.20, far=True),
        Lit((0.62, -0.62, 0.30), (0.75, 0.85, 1.0), 0.26, 0.16, far=True),
        Lit((0.10, -0.55, 0.85), (0.72, 0.84, 1.0), 0.24, 0.22, far=True),
    ]
    rainbow = split_light(g, lights, outwards(g), TRACKS)
    dim = g.node("VectorMath", operation="SCALE")
    g.put(dim.inputs[0], rainbow)
    g.put(dim.inputs["Scale"], g.blend(empty, 1.0, 0.45))
    handled = g.scan("Fingerprints002", "Opacity", offset=(0.31, 0.12, 0.45), wide=0.15)
    marks = g.scan("Scratches003", "Opacity", wide=0.16)
    rings = g.node("CombineXYZ")
    g.put(rings.inputs[0], away)
    band = g.times(g.less(g.noise(0.0060, 2.0, 0.5, rings.outputs[0]), 0.5), 0.06)
    shader = g.principled(
        base_color=g.blend(g.plus(empty, band), (0.62, 0.625, 0.64), (0.74, 0.74, 0.75)),
        metallic=1.0,
        roughness=g.plus(0.055, g.times(empty, 0.02)),
        coat_weight=1.0,
        coat_ior=1.58,
        coat_roughness=g.plus(g.plus(0.010, g.times(handled, 0.20)), g.times(marks, 0.12)),
    )
    dust = g.node("BsdfDiffuse")
    g.put(dust.inputs["Color"], surfaces.DUST)
    shader = with_light(g, shader, dim.outputs[0])
    return g.done(g.layer(g.times(g.specks(hairs=False), 0.30), shader, dust.outputs[0]))


def _solid(name, tint, rough=0.0, ior=1.58):
    """Plastic one sees into, that bends what is behind it."""
    g = surfaces.Graph(name)
    shader = g.principled(
        base_color=tint, roughness=rough, ior=ior, transmission_weight=1.0, specular_ior_level=0.5
    )
    return g.done(shader)


def materials():
    return {
        "written": _written(),
        "mirror": surfaces.valve_metal("mirror band", (0.70, 0.70, 0.71), 1.0, 0.07),
        "clear": thin_glass("polycarbonate", (0.90, 0.93, 0.94)),
        "edge": _solid("disc edge", (0.93, 0.97, 0.97), 0.04),
        "case": thin_glass("case", (0.94, 0.955, 0.96)),
        "case edge": _solid("case edge", (0.95, 0.97, 0.97), 0.03, 1.59),
        "tray": material("tray", (0.020, 0.020, 0.022), 0.42),
        "etched": material("etched", (0.10, 0.10, 0.105), 0.5),
        "brass": surfaces.brass("cd brass", 0.15),
        "black": surfaces.bakelite("cd black", (0.012, 0.012, 0.013), 0.18, 0.4),
        "steel": surfaces.valve_metal("cd steel", (0.55, 0.55, 0.56), 1.0, 0.22),
        "rubber": material("cd rubber", (0.014, 0.014, 0.014), 0.8),
        "paper": surfaces.old_paper("booklet", (0.80, 0.77, 0.70)),
        **{
            name: material(f"cover {name}", tone, 0.42)
            for name, tone in {
                "night": (0.012, 0.022, 0.060),
                "blue": (0.030, 0.090, 0.230),
                "teal": (0.020, 0.200, 0.215),
                "gold": (0.720, 0.330, 0.045),
                "red": (0.520, 0.050, 0.030),
                "cream": (0.780, 0.700, 0.520),
            }.items()
        },
    }


def build(at):
    mats = materials()
    x, y, z = at
    _disc(mats, (x + CENTRE[0], y + CENTRE[1], z + CENTRE[2]))
    _stand(mats, (x + CENTRE[0], y + CENTRE[1], z))
    _case(mats, (x - 0.092, y + 0.050, z))


def _disc(mats, centre):
    """Standing, its written side to -Y and leaning back a little."""
    turn = (math.pi / 2 - LEAN, 0, -FACE)

    def ring(name, outline, mat, steps=256):
        # Turned in half: from its own Z up to whoever looks.
        return lathe(name, outline, mats[mat], centre, turn, steps)

    # The reflecting layer, near the back, and the label's lacquer behind it.
    ring("written", [(END, 0.00102), (INNER, 0.00102)], "written", 512)
    ring("mirror band", [(INNER, 0.00102), (HUB + 0.0018, 0.00102)], "mirror")
    ring("label", [(INNER, 0.00004), (END, 0.00004)], "steel")
    # The plastic: its front over the hub, both edges and the stacking ring.
    ring("hub front", [(HUB + 0.0018, THICK), (HOLE + 0.0003, THICK)], "clear")
    ring("hub back", [(HOLE + 0.0003, 0), (HUB + 0.0018, 0)], "clear")
    ring("hole", [(HOLE + 0.0003, THICK), (HOLE, THICK - 0.0003), (HOLE, 0.0003), (HOLE + 0.0003, 0)],
         "edge")  # fmt: skip
    rim = [(END, THICK), (OUTER - 0.0003, THICK), (OUTER, THICK - 0.0003), (OUTER, 0.0003)]
    ring("rim", [*rim, (OUTER - 0.0003, 0), (END, 0), (END, THICK)], "edge", 512)
    bead = [(0.0172 + 0.0004 * math.cos(a), THICK + 0.0003 * math.sin(a))
            for a in (math.pi * k / 8 for k in range(9))]  # fmt: skip
    ring("stacking ring", bead, "edge")
    # What the factory wrote on the mirror band: a number and a bar code.
    basis = Euler(turn).to_matrix()
    middle = Vector(centre)
    for k, letter in enumerate(f"{MAKER}-74589-1  MADE FOR NO ONE"):
        if letter == " ":
            continue
        a = math.radians(152 - k * 5.4)
        r = 0.02045
        place = middle + basis @ Vector((r * math.cos(a), r * math.sin(a), 0.00106))
        spun = basis @ Matrix.Rotation(a - math.pi / 2, 3, "Z")
        text("matrix", letter, 0.00175, mats["etched"], place, spun.to_euler())
    bars = [int(b) for b in "1011001110001011010011100101101110010110100111"]
    for k, bar in enumerate(bars):
        if bar:
            a = math.radians(-20 - k * 1.7)
            place = middle + basis @ Vector((0.02035 * math.cos(a), 0.02035 * math.sin(a), 0.00104))
            spun = basis @ Matrix.Rotation(a, 3, "Z")
            box("bar", (0.0018, 0.00036, 0.00002), place, mats["etched"], 0.0, spun.to_euler())


def _stand(mats, foot):
    """A spindle with its little motor, on a brass post."""
    x, y, z = foot
    level = math.cos(LEAN)
    way = Vector((-math.sin(FACE) * level, -math.cos(FACE) * level, math.sin(LEAN)))
    centre = Vector((x, y, z + CENTRE[2]))
    # The post goes behind the disc, whichever way it faces.
    x, y = x + 0.030 * math.sin(FACE), y + 0.030 * (math.cos(FACE) - 1)
    rot = turned(way)
    base = [(0.0, 0.0), (0.0400, 0.0), (0.0410, 0.0010), (0.0410, 0.0060), (0.0385, 0.0085),
            (0.0290, 0.0100), (0.0275, 0.0118), (0.0100, 0.0128), (0.0, 0.0128)]  # fmt: skip
    lathe("foot", base, mats["black"], (x, y + 0.030, z), steps=128)
    lathe("collar", [(0.0095, 0.0), (0.0095, 0.0040), (0.0080, 0.0056), (0.0050, 0.0062)], mats["brass"],
          (x, y + 0.030, z + 0.0126), steps=64)  # fmt: skip
    rod("post", 0.0048, CENTRE[2] - 0.022, (x, y + 0.030, z + 0.0126 + (CENTRE[2] - 0.022) / 2),
        mats["brass"], "Z", 0.0004)  # fmt: skip
    for k in range(3):
        a = math.radians(90 + 120 * k)
        screw(mats["brass"], (x + 0.033 * math.cos(a), y + 0.030 + 0.033 * math.sin(a), z + 0.0092),
              0.0021, spin=k * 1.3)  # fmt: skip
    # The motor behind it, and what holds the disc in front: a cap with three
    # balls that push on the edge of the hole.
    motor = [(0.0, -0.026), (0.0150, -0.026), (0.0165, -0.0245), (0.0165, -0.0065), (0.0150, -0.005),
             (0.0060, -0.005), (0.0060, -0.0006), (0.0128, -0.0006), (0.0128, 0.0)]  # fmt: skip
    lathe("motor", motor, mats["black"], centre, rot, 96)
    cap = [
        (0.0072, 0.0),
        (0.0072, 0.0021),
        (0.0066, 0.0030),
        (0.0040, 0.0034),
        (0.0036, 0.0030),
        (0, 0.0030),
    ]
    lathe("cap", cap, mats["brass"], centre, rot, 96)
    basis = rot.to_matrix()
    for k in range(3):
        a = math.radians(30 + 120 * k)
        place = centre + basis @ Vector((0.0066 * math.cos(a), 0.0066 * math.sin(a), 0.0018))
        lathe("ball", [(0.0011 * math.sin(math.pi * j / 12), -0.0011 * math.cos(math.pi * j / 12))
                       for j in range(13)], mats["steel"], place, steps=24)  # fmt: skip


def _case(mats, foot):
    """The hinged case of clear plastic, leaning on a wire easel, with its
    booklet: 142 by 125 mm, 10 thick."""
    x, y, z = foot
    lean, face = math.radians(19), math.radians(17)
    turn = Matrix.Rotation(face, 3, "Z") @ Matrix.Rotation(-lean, 3, "X")
    origin = Vector((x, y, z + 0.0065))

    def on(px, py, pz):
        """Across it from its middle, out towards whoever looks, and up."""
        return origin + turn @ Vector((px, -py, pz))

    def slab(name, size, px, py, pz, mat, bevel=0.0):
        return box(name, size, on(px, py, pz), mats[mat], bevel, turn.to_euler())

    wide, high, wall = 0.1420, 0.1245, 0.0012
    slab("tray", (0.1370, 0.0050, 0.1180), 0.0, -0.0016, 0.0032, "tray", 0.0010)
    slab("spine", (0.0118, 0.0074, 0.1180), -0.0630, 0.0, 0.0032, "tray", 0.0008)
    for k in range(26):
        slab("rib", (0.0078, 0.0004, 0.0016), -0.0630, 0.0040, 0.010 + k * 0.0041, "tray", 0.0002)
    # The clear shell: front, back and four thin edges that catch the light.
    slab("front", (wide, 0.0002, high), 0.0, 0.0050, 0.0, "case")
    slab("inside", (wide - 0.003, 0.0002, high - 0.003), 0.0, 0.0050 - wall, 0.0015, "case")
    slab("back", (wide, 0.0002, high), 0.0, -0.0050, 0.0, "case")
    for pz in (0.0, high - wall):
        slab("edge", (wide, 0.0100, wall), 0.0, 0.0, pz, "case edge", 0.0003)
    for px in (-wide / 2 + wall / 2, wide / 2 - wall / 2):
        slab("edge", (wall, 0.0100, high), px, 0.0, 0.0, "case edge", 0.0003)
    for px, pz in (
        (-0.030, 0.0012),
        (0.045, 0.0012),
        (-0.030, high - 0.0030),
        (0.045, high - 0.0030),
    ):
        slab("tab", (0.0085, 0.0018, 0.0018), px + 0.004, 0.0034, pz, "case edge", 0.0004)
    # The booklet, behind the front: a moon over a wave.
    left, low, side = -0.0555, 0.0026, 0.1192
    slab("booklet", (side, 0.0010, side), left + side / 2, 0.0026, low, "paper", 0.0002)
    ahead = 0.00318

    def flat(name, points, out, mat):
        """A shape printed on the cover: its corners from its lower left."""
        verts = [on(left + px, ahead + out, low + pz) for px, pz in points]
        add(name, _mesh(name, verts, [tuple(range(len(verts)))]), mats[mat])

    m = 0.0012
    flat("sky", [(m, m), (side - m, m), (side - m, side - m), (m, side - m)], 0.0, "night")
    cx, cz = 0.0745, 0.0700
    for k, (r, tone) in enumerate(((0.0400, "blue"), (0.0325, "teal"), (0.0250, "gold"), (0.0175, "red"),
                                   (0.0105, "cream"))):  # fmt: skip
        circle = [(cx + r * math.cos(2 * math.pi * j / 96), cz + r * math.sin(2 * math.pi * j / 96))
                  for j in range(96)]  # fmt: skip
        flat("circle", circle, 0.00003 * (k + 1), tone)
    # Its lower half, cut in strips further and further apart, as on water.
    for k in range(9):
        top = cz - 0.0030 - k * 0.0044
        tall = 0.0007 + k * 0.00034
        flat(
            "strip",
            [
                (cx - 0.0402, top - tall),
                (cx + 0.0402, top - tall),
                (cx + 0.0402, top),
                (cx - 0.0402, top),
            ],
            0.0002,
            "night",
        )
    way = (turn @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
    for body, size, px, pz, tone in (
        ("LA RONDA DE NOCHE", 0.0074, side / 2, 0.0215, "cream"),
        ("THE NIGHT ROUND", 0.0046, side / 2, 0.0142, "gold"),
        ("74:58,9", 0.0032, side / 2, 0.0072, "cream"),
        ("DIGITAL", 0.0030, side - 0.0125, side - 0.0068, "cream"),
        (f"{MAKER} 0047", 0.0030, 0.0128, side - 0.0068, "cream"),
    ):
        text(
            "cover", body, size, mats[tone], on(left + px, ahead + 0.00026, low + pz), way, 0.00006
        )
    # The easel: one bent wire, with two hooks in front.
    for px in (-0.038, 0.038):
        points = [on(px, 0.0125, 0.0085), on(px, 0.0118, 0.0010), on(px, 0.0085, -0.0024),
                  on(px, -0.0030, -0.0026), on(px, -0.0085, 0.0040), on(px, -0.0090, 0.0500)]  # fmt: skip
        tube("easel", points, 0.0011, mats["brass"], 12)
    tube("easel", [on(-0.038, -0.0090, 0.0500), on(-0.030, -0.0092, 0.062), on(0.030, -0.0092, 0.062),
                   on(0.038, -0.0090, 0.0500)], 0.0011, mats["brass"], 12)  # fmt: skip
    foot_at = Vector((x, y, z)) + Matrix.Rotation(face, 3, "Z") @ Vector((0, 0.060, 0.0011))
    tube("easel leg", [on(0.0, -0.0092, 0.062), foot_at], 0.0011, mats["brass"], 4)
