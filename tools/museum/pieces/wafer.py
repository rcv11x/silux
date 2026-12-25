"""The wafer: thirty centimetres of silicon with a hundred and some processors on
it, that changes colour as one walks past, and one of them already cut. Around
2020."""

import math

import bpy
import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, lathe, material, rod, smooth, text

from pieces.optics import Lit, along, split_light, with_light
from pieces.parts import MAKER, Facing, screw

RADIUS, THICK, EDGE = 0.150, 0.000775, 0.0030
# One processor and the street a saw will go along, in metres.
DIE, STREET = (0.02310, 0.01760), 0.00009
LEAN, FACE = math.radians(17), math.radians(13)
CENTRE = (-0.030, 0.045, 0.176)
TORCH, POINTS_AT, SPOT = (-0.640, -0.700, 1.560), (-0.010, 0.02, 1.000), 25

SHOT = dict(
    cam=((0.150, -0.800, 1.155), (0.020, 0.0, 1.002), 44),
    focus=(0.02, 0.0, 1.0),
    stop=11.0,
    torch=(TORCH, POINTS_AT, 46, SPOT, 60),
    spill=0.10,
    moon=1.8,
    exposure=1.05,
    board=(0.018, 0.021, 0.030),
)

# What a processor is made of, by how its lines repeat: how far apart they are
# (nanometres) across and up, how much they send, and its own colour, which its
# layers of glass give it.
KINDS = {
    "street": (0, 0, 0.0, (0.34, 0.33, 0.34)),
    "pads": (2600, 2600, 0.35, (0.66, 0.58, 0.44)),
    "logic": (980, 1240, 0.35, (0.40, 0.33, 0.36)),
    "cache": (1560, 820, 1.0, (0.44, 0.40, 0.50)),
    "small cache": (1180, 700, 0.9, (0.36, 0.42, 0.50)),
    "bus": (1900, 1400, 0.5, (0.50, 0.42, 0.34)),
    "graphics": (1320, 1010, 0.7, (0.34, 0.42, 0.38)),
    "memory port": (2100, 1680, 0.6, (0.54, 0.46, 0.38)),
}


def _plan():
    """The processor from above, as squares of colour a fiftieth of a
    millimetre wide: which kind of thing is where. Two images: how the lines
    repeat, and what colour each part has by itself."""
    wide, high = 1156, 880
    names = list(KINDS)
    which = np.full((high, wide), names.index("logic"))
    shade = np.ones((high, wide))
    rng = np.random.default_rng(35)

    def put(kind, x, y, w, h, tone=1.0):
        """In thousandths of its width and of its height."""
        rows = slice(round(y * high / 1000), round((y + h) * high / 1000))
        columns = slice(round(x * wide / 1000), round((x + w) * wide / 1000))
        which[rows, columns] = names.index(kind)
        shade[rows, columns] = tone

    put("pads", 0, 0, 1000, 1000)
    put("logic", 12, 16, 976, 968, 0.9)
    put("memory port", 14, 18, 44, 964)
    put("bus", 940, 18, 44, 964)
    for k in range(24):
        put("pads", 18, 30 + k * 39.5, 30, 22, 1.15)
        put("logic", 946, 30 + k * 39.5, 30, 12, 0.7)
    # Four cores above and four below, each the other's mirror.
    for row in range(2):
        for column in range(4):
            x, y, w, h = 70 + column * 152, 24 + row * 640, 146, 316
            up = row == 1

            def core(kind, px, py, pw, ph, tone=1.0):
                top = 1 - py - ph if up else py
                put(kind, x + px * w, y + top * h, pw * w, ph * h, tone)

            core("logic", 0, 0, 1, 1, 0.95)
            for k in range(4):
                core("cache", 0.04 + k * 0.235, 0.72, 0.215, 0.25, 0.96 + 0.05 * (k % 2))
            core("small cache", 0.05, 0.05, 0.26, 0.22)
            core("small cache", 0.34, 0.05, 0.15, 0.30, 1.1)
            core("graphics", 0.54, 0.05, 0.41, 0.36, 0.8)
            core("bus", 0.05, 0.31, 0.24, 0.10, 0.9)
            for k in range(26):
                px, py = rng.uniform(0.04, 0.82), rng.uniform(0.44, 0.66)
                core(names[rng.choice([2, 4, 5])], px, py, rng.uniform(0.04, 0.14),
                     rng.uniform(0.012, 0.045), rng.uniform(0.75, 1.2))  # fmt: skip
    # Between them, the cache they share: sixteen banks of it.
    for row in range(2):
        for column in range(8):
            x, y = 70 + column * 76, 352 + row * 150
            put("cache", x, y, 71, 142, 1.0 + 0.04 * ((row + column) % 2))
            for k in range(3):
                put("bus", x, y + 34 + k * 36, 71, 3, 0.7)
            put("logic", x + 34, y, 3, 142, 0.6)
    # And what draws, on the right.
    for row in range(6):
        for column in range(3):
            x, y = 690 + column * 82, 24 + row * 128
            put("graphics", x, y, 76, 120, 0.92 + 0.10 * ((row + column) % 2))
            put("small cache", x + 5, y + 8, 28, 40)
            put("small cache", x + 5, y + 66, 28, 40)
            put("logic", x + 38, y + 8, 33, 100, 0.8)
    put("bus", 690, 796, 240, 30, 0.8)
    # The test block, where whoever drew it signs: an S of five by seven.
    for k, row in enumerate(("01111", "10000", "10000", "01110", "00001", "00001", "11110")):
        for j, on in enumerate(row):
            put("cache" if on == "1" else "logic", 770 + j * 16, 966 - k * 19, 15, 17, 1.1)
    # Its finest wiring, seen as a grain.
    shade = shade * (0.92 + 0.16 * rng.random((high, wide)))
    found = []
    table = np.array([(a / 3000, b / 3000, much) for a, b, much, _c in KINDS.values()])
    tones = np.array([c for *_x, c in KINDS.values()])
    for name, values, colour in (
        ("die lines", table[which], False),
        ("die colour", tones[which] * shade[:, :, None], True),
    ):
        image = bpy.data.images.new(name, wide, high, float_buffer=True, is_data=not colour)
        four = np.dstack([values, np.ones((high, wide))]).astype(np.float32)
        image.pixels.foreach_set(four.ravel())
        image.pack()
        found.append(image)
    return found


def _printed(name, plan, whole=True):
    """Its face. `whole`, the dies one beside another; if not, only one."""
    g = surfaces.Graph(name)
    own = g.node("SeparateXYZ")
    g.put(own.inputs[0], g.node("TexCoord").outputs["Object"])
    x, y = own.outputs["X"], own.outputs["Y"]
    place = []
    for value, size in ((x, DIE[0]), (y, DIE[1])):
        share = g.plus(g.times(value, 1.0 / size), 0.5)
        place.append(g.math("FRACT", g.plus(share, 40.0)) if whole else share)
    on = g.node("CombineXYZ")
    g.put(on.inputs[0], place[0])
    g.put(on.inputs[1], place[1])
    maps = []
    for image, how in zip(plan, ("Closest", "Linear"), strict=True):
        made = g.node("TexImage", interpolation=how)
        made.image, made.extension = image, "EXTEND"
        g.put(made.inputs["Vector"], on.outputs[0])
        maps.append(made.outputs[0])
    lines = g.node("SeparateColor")
    g.put(lines.inputs[0], maps[0])
    street = None
    for share, size in zip(place, DIE):
        off = g.math("ABSOLUTE", g.less(share, 0.5))
        here = g.math("GREATER_THAN", off, 0.5 - STREET / size)
        street = here if street is None else g.most(street, here)
    inside = g.less(1.0, street)
    colour = g.blend(street, maps[1], (0.30, 0.295, 0.31))
    if whole:
        # The dies at the rim aren't whole; past them, bare silicon.
        flat = g.node("CombineXYZ")
        g.put(flat.inputs[0], x)
        g.put(flat.inputs[1], y)
        far = g.node("VectorMath", operation="LENGTH")
        g.put(far.inputs[0], flat.outputs[0])
        bare = g.math("GREATER_THAN", far.outputs["Value"], RADIUS - EDGE)
        colour = g.blend(bare, colour, (0.40, 0.40, 0.42))
        inside = g.times(inside, g.less(1.0, bare))
    lights = [
        Lit(TORCH, (1.0, 0.84, 0.64), 2.6, 0.11, cone=(POINTS_AT, SPOT)),
        Lit((-0.30, -0.72, 0.42), (0.70, 0.82, 1.0), 0.30, 0.24, far=True),
        Lit((0.62, -0.62, 0.30), (0.75, 0.85, 1.0), 0.22, 0.20, far=True),
        Lit((0.10, -0.45, 0.90), (0.72, 0.84, 1.0), 0.24, 0.26, far=True),
    ]
    total = None
    for part, way in (("Red", (1, 0, 0)), ("Green", (0, 1, 0))):
        spacing = g.times(lines.outputs[part], 3000.0)
        found = split_light(g, lights, along(g, way), spacing, (1.0, 0.5, 0.25))
        both = g.node("VectorMath", operation="ADD")
        g.put(both.inputs[0], found)
        g.put(both.inputs[1], total if total is not None else (0.0, 0.0, 0.0))
        total = both.outputs[0]
    seen = g.node("VectorMath", operation="SCALE")
    g.put(seen.inputs[0], total)
    g.put(seen.inputs["Scale"], g.times(g.times(lines.outputs["Blue"], inside), 0.68))
    shader = g.principled(
        base_color=colour,
        metallic=1.0,
        roughness=g.plus(0.050, g.times(lines.outputs["Blue"], 0.05)),
        coat_weight=0.6,
        coat_roughness=0.012,
        coat_ior=1.46,
    )
    dust = g.node("BsdfDiffuse")
    g.put(dust.inputs["Color"], surfaces.DUST)
    shader = with_light(g, shader, seen.outputs[0])
    return g.done(g.layer(g.times(g.specks(hairs=False), 0.22), shader, dust.outputs[0]))


def materials():
    plan = _plan()
    return {
        "face": _printed("wafer", plan),
        "one": _printed("die", plan, whole=False),
        "silicon": surfaces.valve_metal("silicon", (0.34, 0.34, 0.37), 0.9, 0.10),
        "ground": surfaces.valve_metal("ground silicon", (0.22, 0.22, 0.24), 0.8, 0.42),
        "black": material("anodised", (0.045, 0.046, 0.050), 0.30, 0.7),
        "steel": surfaces.valve_metal("wafer steel", (0.55, 0.55, 0.56), 1.0, 0.20),
        "rubber": material("wafer rubber", (0.55, 0.52, 0.46), 0.6),
        "wood": surfaces.varnished_wood("wafer wood", dark=0.50, dust=0.10),
        "velvet": surfaces.lining("velvet", (0.012, 0.014, 0.020)),
        "etched": material("wafer mark", (0.10, 0.10, 0.11), 0.5),
        "brass": surfaces.brass("wafer brass", 0.10),
    }


def build(at):
    mats = materials()
    x, y, z = at
    centre = Vector((x + CENTRE[0], y + CENTRE[1], z + CENTRE[2]))
    with Facing(centre, FACE):
        _wafer(mats, centre)
        _cradle(mats, centre, z)
    _cut_one(mats, Vector((x + 0.190, y - 0.085, z)))


def _outline(r, inset=0.0):
    """Round but for the notch at the bottom that says which way it goes."""
    points, half = [], math.radians(0.75)
    for k in range(721):
        a = -math.pi / 2 + half + (2 * math.pi - 2 * half) * k / 720
        points.append(((r - inset) * math.cos(a), (r - inset) * math.sin(a)))
    points.append((0.0, -(r - inset) + 0.0013))
    return points


def _wafer(mats, centre):
    turn = Matrix.Rotation(math.pi / 2 - LEAN, 3, "X").to_euler()
    bevel = 0.00022
    rings = [(_outline(RADIUS, bevel), -THICK), (_outline(RADIUS), -THICK + bevel),
             (_outline(RADIUS), -bevel), (_outline(RADIUS, bevel), 0.0)]  # fmt: skip
    count = len(rings[0][0])
    verts = [(px, py, pz) for points, pz in rings for px, py in points]
    faces = [
        (k * count + j, k * count + (j + 1) % count, (k + 1) * count + (j + 1) % count, (k + 1) * count + j)
        for k in range(len(rings) - 1)
        for j in range(count)
    ]  # fmt: skip
    add("wafer edge", smooth(_mesh("wafer edge", verts, faces), 50), mats["silicon"], centre, turn)
    back = [(px, py, -THICK) for px, py in reversed(rings[0][0])]
    add(
        "wafer back", _mesh("wafer back", back, [tuple(range(count))]), mats["ground"], centre, turn
    )
    face = [(px, py, 0.0) for px, py in rings[0][0]]
    add("wafer", _mesh("wafer", face, [tuple(range(count))]), mats["face"], centre, turn)
    basis = turn.to_matrix()
    for k, letter in enumerate(f"{MAKER}300-74589-07"):
        a = math.radians(-97.5 - k * 0.62)
        place = centre + basis @ Vector(
            ((RADIUS - 0.0019) * math.cos(a), (RADIUS - 0.0019) * math.sin(a), 0.00003)
        )
        spun = basis @ Matrix.Rotation(a + math.pi / 2, 3, "Z")
        text("mark", letter, 0.0017, mats["etched"], place, spun.to_euler())


def _cradle(mats, centre, floor):
    """Two arms with a groove of rubber each, and a third behind."""
    turn = Matrix.Rotation(-LEAN, 3, "X")
    foot_y = centre.y + 0.020
    box("cradle", (0.200, 0.120, 0.010), (centre.x, foot_y, floor), mats["black"], 0.0025)
    box(
        "cradle edge",
        (0.1995, 0.1195, 0.0012),
        (centre.x, foot_y, floor + 0.0100),
        mats["black"],
        0.0006,
    )
    for side in (-1, 1):
        a = math.radians(-90 + side * 27)
        rest = centre + turn @ Vector((RADIUS * math.cos(a), 0.0004, RADIUS * math.sin(a)))
        rod("roller", 0.0070, 0.0085, rest + turn @ Vector((0.0058 * math.cos(a), 0, 0.0058 * math.sin(a))),
            mats["rubber"], "Y", 0.0012)  # fmt: skip
        hub = rest + turn @ Vector((0.0058 * math.cos(a), 0, 0.0058 * math.sin(a)))
        for off in (-0.0062, 0.0062):
            rod("flange", 0.0092, 0.0022, hub + Vector((0, off, 0)), mats["black"], "Y", 0.0006)
        rod("axle", 0.0026, 0.040, hub + Vector((0, 0.012, 0)), mats["steel"], "Y", 0.0004)
        tall = hub.z - floor - 0.006
        box(
            "post",
            (0.014, 0.010, tall + 0.014),
            (hub.x, hub.y + 0.0170, floor + 0.0104),
            mats["black"],
            0.0018,
        )
        screw(mats["steel"], (hub.x, hub.y + 0.0118, hub.z - 0.0001), 0.0030, (0, -1, 0), spin=side)
    # What it leans on.
    top = centre + turn @ Vector((0.0, 0.0060, 0.060))
    low = Vector((centre.x, foot_y + 0.046, floor + 0.010))
    middle, way = (top + low) / 2, top - low
    stay = rod("stay", 0.0045, way.length, middle, mats["steel"], "Z", 0.0006)
    stay.rotation_euler = way.to_track_quat("Z", "Y").to_euler()
    pad = [
        (0.0, 0.0),
        (0.0090, 0.0),
        (0.0100, 0.0010),
        (0.0100, 0.0034),
        (0.0090, 0.0044),
        (0.0, 0.0044),
    ]
    lathe("pad", pad, mats["rubber"], centre + turn @ Vector((0.0, 0.0055, 0.060)),
          (turn @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler())  # fmt: skip


def _cut_one(mats, foot):
    """One of them by itself, on its block of walnut."""
    face = math.radians(-14)
    tilt = math.radians(26)
    whole = Matrix.Rotation(face, 3, "Z")
    # A wedge, for it to look at whoever does.
    wide, deep, low, high = 0.082, 0.070, 0.010, 0.010 + 0.070 * math.tan(tilt)
    verts = [(-wide / 2, -deep / 2, 0), (wide / 2, -deep / 2, 0), (wide / 2, deep / 2, 0), (-wide / 2, deep / 2, 0),
             (-wide / 2, -deep / 2, low), (wide / 2, -deep / 2, low), (wide / 2, deep / 2, high),
             (-wide / 2, deep / 2, high)]  # fmt: skip
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    add("block", smooth(_mesh("block", verts, faces)), mats["wood"], foot, whole.to_euler(), 0.0022)
    slope = whole @ Matrix.Rotation(tilt, 3, "X")
    middle = foot + whole @ Vector((0, 0, (low + high) / 2))

    def on(px, py, pz):
        return middle + slope @ Vector((px, py, pz))

    box(
        "velvet",
        (0.050, 0.040, 0.0012),
        on(0, 0.004, 0.0),
        mats["velvet"],
        0.0004,
        slope.to_euler(),
    )
    box("frame", (0.054, 0.044, 0.0007), on(0, 0.004, 0.0), mats["brass"], 0.0003, slope.to_euler())
    w, h = DIE
    box(
        "die",
        (w - 0.0002, h - 0.0002, THICK),
        on(0, 0.004, 0.0012),
        mats["silicon"],
        0.00003,
        slope.to_euler(),
    )
    corners = [(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)]
    flat = [(px * 0.992, py * 0.992, pz) for px, py, pz in corners]
    add("die face", _mesh("die face", flat, [(0, 1, 2, 3)]), mats["one"], on(0, 0.004, 0.0012 + THICK + 0.00001),
        slope.to_euler())  # fmt: skip
