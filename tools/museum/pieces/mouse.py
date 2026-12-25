"""The wooden mouse: a block carved by hand, a button, and the cable that comes
out towards the wrist; and another one on its back, to see its two wheels.
Around 1965."""

import math

import bmesh
import bpy
import surfaces
from mathutils import Vector
from shapes import add, box, lathe, material, rod, smooth, tube

from pieces.parts import Facing, outline_plate, rounded, screw, turned

SHOT = dict(
    cam=((0.055, -0.345, 1.195), (0.006, 0.014, 0.878), 45),
    focus=(0.000, -0.010, 0.895),
    stop=14.0,
    torch=((-0.400, -0.420, 1.300), (0.010, 0.010, 0.880), 27, 27, 60),
    spill=0.12,
    moon=2.0,
    exposure=1.15,
    board=(0.030, 0.034, 0.030),
)

LONG, WIDE, TALL = 0.102, 0.071, 0.041


def _pine(name, seed):
    """Redwood under shellac: rings, end grain, and darker where a palm and
    two fingers rested for years."""
    g = surfaces.Graph(name)
    own = g.node("TexCoord").outputs["Object"]
    bent = g.moved(
        (1.0, 1.0, 1.0), (seed * 0.031, 0.070 + seed * 0.004, -0.115), (0.05, 0.09, 0.02), own
    )
    axes = g.node("SeparateXYZ")
    g.put(axes.inputs[0], bent)
    slow = g.noise(0.060, 3.0, 0.5, g.moved((0.22, 1, 1), at=own))
    far = g.math("SQRT", g.plus(g.times(axes.outputs["Y"], axes.outputs["Y"]),
                                g.times(axes.outputs["Z"], axes.outputs["Z"])))  # fmt: skip
    far = g.plus(far, g.times(g.less(slow, 0.5), 0.012))
    ring = g.math("FRACT", g.times(far, 1 / 0.0037))
    late = g.between(ring, 0.42, 0.93)
    late = g.times(late, g.between(ring, 0.93, 1.0, (1.0, 0.0)))
    fibre = g.noise(0.00055, 4.0, 0.7, g.moved((0.035, 1, 1), at=own))
    pores = g.between(
        g.noise(0.00042, 3.0, 0.7, g.moved((0.05, 1, 1), (3, 1, 2), at=own)), 0.60, 0.72
    )
    tone = g.blend(
        g.plus(g.times(late, 0.78), g.times(fibre, 0.22)),
        (0.440, 0.205, 0.082),
        (0.185, 0.062, 0.024),
    )
    tone = g.blend(g.times(pores, 0.45), tone, (0.090, 0.030, 0.013))
    # A palm on its back and a finger at each side.
    place = g.node("SeparateXYZ")
    g.put(place.inputs[0], own)
    worn = None
    for at, half in (((-0.012, 0.0, TALL), (0.040, 0.030, 0.020)), ((0.020, 0.036, 0.020), (0.022, 0.014, 0.016)),
                     ((0.020, -0.036, 0.020), (0.022, 0.014, 0.016))):  # fmt: skip
        near = g.node("VectorMath", operation="LENGTH")
        scale = tuple(1 / h for h in half)
        g.put(near.inputs[0], g.moved(scale, tuple(-a * b for a, b in zip(at, scale)), at=own))
        spot = g.between(
            g.plus(near.outputs["Value"], g.times(g.noise(0.012, 4.0), 0.5)), 0.55, 1.45, (1.0, 0.0)
        )
        worn = spot if worn is None else g.most(worn, spot)
    tone = g.blend(g.times(worn, 0.62), tone, (0.105, 0.038, 0.016))
    stained = g.between(g.noise(0.020, 5.0, 0.65), 0.46, 0.76)
    tone = g.blend(g.times(stained, 0.34), tone, (0.130, 0.055, 0.025))
    tone = g.blend(g.times(g.edges(0.0075), 0.50), tone, (0.560, 0.330, 0.160))
    tone = g.blend(g.times(g.corners(0.008), 0.6), tone, (0.028, 0.013, 0.007))
    marks = g.scan("Scratches003", "Opacity", wide=0.17)
    dents = g.between(g.noise(0.0080, 2.0, 0.5), 0.70, 0.80)
    normal = g.bump(late, 0.000045, g.bump(pores, -0.00005, g.bump(dents, -0.00025)))
    skin = g.plus(g.plus(0.16, g.times(g.less(1.0, worn), 0.14)), g.times(marks, 0.24))
    shader = g.principled(
        base_color=tone, roughness=0.50, normal=normal, coat_weight=0.75, coat_roughness=skin,
        coat_ior=1.50, coat_normal=g.bump(marks, 0.00003, normal),
    )  # fmt: skip
    return g.done(g.dusted(shader, 0.20))


def materials():
    return {
        "wood": _pine("mouse wood", 1),
        "other wood": _pine("other mouse wood", 7),
        "red": surfaces.bakelite("mouse button", (0.330, 0.014, 0.008), 0.18, 1.0),
        "black": surfaces.bakelite("mouse black", dust=0.20, touched=0.4),
        "steel": surfaces.valve_metal("mouse steel", (0.50, 0.50, 0.51), 1.0, 0.22),
        "dark steel": surfaces.valve_metal("mouse dark steel", (0.16, 0.16, 0.165), 1.0, 0.32),
        "brass": surfaces.brass("mouse brass", 0.24),
        "plate": surfaces.brushed_aluminium("mouse plate", 0.22),
        "cloth": surfaces.braided_cloth(
            "mouse cable", (0.115, 0.110, 0.100), (0.018, 0.017, 0.016), 18
        ),
        "red wire": material("mouse red wire", (0.42, 0.022, 0.014), 0.42),
        "white wire": material("mouse white wire", (0.56, 0.52, 0.42), 0.42),
        "green wire": material("mouse green wire", (0.030, 0.150, 0.070), 0.42),
        "inside": material("mouse inside", (0.055, 0.024, 0.011), 0.85),
        "solder": surfaces.valve_metal("mouse solder", (0.56, 0.57, 0.58), 1.0, 0.36),
        "ink": material("mouse ink", (0.10, 0.045, 0.022), 0.7),
    }


def build(at):
    mats = materials()
    x, y, z = at
    with Facing((x - 0.030, y - 0.050, z), math.radians(24)):
        _standing(mats, lambda px, py, pz=0.0: Vector((x - 0.030 + px, y - 0.050 + py, z + pz)))
    with Facing((x + 0.075, y + 0.075, z), math.radians(-20)):
        _on_its_back(mats, lambda px, py, pz=0.0: Vector((x + 0.075 + px, y + 0.075 + py, z + pz)))


def _body(name, mat, at, rot=(0, 0, 0)):
    """The block: rounded over its back as a knife and sandpaper leave it, never
    the same on both sides."""
    mesh = bpy.data.meshes.new(name)
    shape = bmesh.new()
    across, along = 30, 40
    rows = []

    def surface(u, v):
        """`u` along it and `v` over it, from one lower edge to the other."""
        a = math.pi * v
        # A squarish arch: between a circle and a box.
        power = 0.50
        c, s = math.cos(a), math.sin(a)
        side = math.copysign(abs(c) ** power, c)
        high = abs(s) ** (power * 0.92)
        back = u * 2 - 1
        end = (1 - abs(back) ** 7.0) ** (1 / 3.4)
        wide = WIDE / 2 * (0.900 + 0.100 * end) * (1 - 0.055 * max(back, 0) ** 2)
        tall = (
            TALL
            * (0.70 + 0.30 * end)
            * (1 - 0.15 * max(back, 0) ** 1.7 - 0.05 * max(-back, 0) ** 2)
        )
        carved = 0.00042 * math.sin(back * 5 + a * 3) + 0.00026 * math.sin(back * 11 - a * 5 + 1)
        # Its foot was planed flat.
        carved *= min(high * 1.6, 1.0)
        return Vector(
            (back * LONG / 2 * (0.985 + 0.015 * high), side * wide + carved, high * tall + carved)
        )

    for i in range(along + 1):
        share = i / along
        u = 0.5 - 0.5 * math.cos(math.pi * share)
        rows.append([shape.verts.new(surface(u, j / across)) for j in range(across + 1)])
    for i in range(along):
        for j in range(across):
            shape.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
    shape.faces.new(tuple(rows[0]))
    shape.faces.new(tuple(reversed(rows[-1])))
    edge = [row[0] for row in rows] + [row[-1] for row in reversed(rows)]
    shape.faces.new(tuple(edge))
    bmesh.ops.recalc_face_normals(shape, faces=shape.faces)
    shape.to_mesh(mesh)
    shape.free()
    return add(name, smooth(mesh, 42), mat, at, rot, 0.0016)


def _dig(body, size, at, corner=0.004):
    """A hole cut in a block, in its own metres, with round corners."""
    tool = outline_plate("dug", rounded(size[0], size[1], corner), [], size[2], body.data.materials[0],
                         (0, 0, 0), bevel=0.0002)  # fmt: skip
    tool.parent = body
    tool.location = at
    tool.hide_render = tool.hide_viewport = True
    made = body.modifiers.new("Dig", "BOOLEAN")
    made.object, made.operation, made.solver = tool, "DIFFERENCE", "EXACT"


def _standing(mats, here):
    lift = 0.0052
    _body("mouse", mats["wood"], here(0, 0, lift))
    # Its button, a little off the middle, as whoever made it found easier.
    top = Vector((0.0300, 0.0085, lift + TALL * 0.905))
    lean = (0.03, 0.150, 0)
    ring = [
        (0.0066, -0.0030),
        (0.0102, -0.0030),
        (0.0102, 0.0010),
        (0.0094, 0.0020),
        (0.0070, 0.0020),
        (0.0066, 0.0012),
    ]
    lathe("button ring", [*ring, ring[0]], mats["plate"], here(*top), lean, 72)
    cap = [
        (0.0062, -0.0030),
        (0.0062, 0.0046),
        (0.0056, 0.0056),
        (0.0040, 0.0060),
        (0.0020, 0.0056),
        (0.0, 0.0054),
    ]
    lathe("button", cap, mats["red"], here(*top), lean, 72)
    # What can be seen of the wheels from here, and the cable.
    _wheels(mats, here, lift, 1)
    lathe("grommet", [(0.0030, 0.0), (0.0056, 0.0), (0.0060, 0.0006), (0.0060, 0.0024), (0.0050, 0.0036), (0.0030, 0.0040)],
          mats["black"], here(-LONG / 2 * 0.985 - 0.0002, 0.004, lift + 0.0150), turned((-1, 0, 0)), 48)  # fmt: skip
    points = [here(-0.0400, 0.0040, lift + 0.0150), here(-0.0560, 0.0040, lift + 0.0150),
              here(-0.0700, 0.0080, lift + 0.0085), here(-0.0790, 0.0220, 0.0034)]  # fmt: skip
    # Wound up behind it, one turn over another, as one puts a cable away.
    for k in range(27):
        a, r = math.radians(200 - k * 30), 0.0330 - 0.0006 * k
        over = 0.0027 + 0.0050 * min(max(k - 9, 0) / 4, 1) + 0.0048 * min(max(k - 20, 0) / 4, 1)
        points.append(here(-0.0420 + r * math.cos(a), 0.0740 + 0.86 * r * math.sin(a), over))
    tube("cable", points, 0.0026, mats["cloth"], 12)


def _wheels(mats, here, lift, up):
    """Two discs of steel with a sharp rim, square to one another: one rolls
    when it goes one way, and the other when it goes across. `up`, 1 with
    them down and -1 on its back."""
    r = 0.0150
    for (px, py), way in (((-0.012, 0.0), "Y"), ((0.026, -0.012), "X")):
        middle = here(px, py, lift + up * (r - 0.0050))
        rim = [(0.0040, -0.0019), (r - 0.0022, -0.0019), (r - 0.0002, -0.0005), (r, 0.0), (r - 0.0002, 0.0005),
               (r - 0.0022, 0.0019), (0.0040, 0.0019)]  # fmt: skip
        axis = {"X": (1, 0, 0), "Y": (0, 1, 0)}[way]
        lathe("wheel", [*rim, rim[0]], mats["steel"], middle, turned(axis), 128)
        hub = [
            (0.0, -0.0036),
            (0.0046, -0.0036),
            (0.0050, -0.0032),
            (0.0050, 0.0032),
            (0.0046, 0.0036),
            (0, 0.0036),
        ]
        lathe("hub", hub, mats["brass"], middle, turned(axis), 48)
        rod("axle", 0.0016, 0.0300, middle, mats["dark steel"], way, 0.0003)


def _on_its_back(mats, here):
    """The other one: its lid is off, and one sees how it works."""
    lift = TALL * 0.985
    body = _body("other mouse", mats["other wood"], here(0, 0, lift), (math.pi, 0, 0))
    _dig(body, (0.080, 0.050, 0.0290), (0.002, 0.0, -0.0010), 0.0060)
    floor = lift - 0.0280
    box("dug floor", (0.0790, 0.0490, 0.0006), here(0.002, 0, floor), mats["inside"], 0.0)
    _wheels(mats, here, lift, -1)
    r = 0.0150
    # What each wheel turns: a can with its three wires, on a bracket.
    for (px, py), (ox, oy), way in (((-0.012, 0.0), (0, 1), "Y"), ((0.026, -0.012), (-1, 0), "X")):
        cx, cy = px + ox * 0.0158, py + oy * 0.0158
        z = lift - (r - 0.0050)
        can = [
            (0.0, -0.0050),
            (0.0072, -0.0050),
            (0.0078, -0.0044),
            (0.0078, 0.0044),
            (0.0072, 0.0050),
            (0, 0.0050),
        ]
        axis = Vector({"X": (1, 0, 0), "Y": (0, 1, 0)}[way])
        lathe("can", can, mats["plate"], here(cx, cy, z), turned(axis), 64)
        size = (0.0014, 0.0220, 0.0200) if way == "X" else (0.0220, 0.0014, 0.0200)
        off = Vector((ox, oy, 0)) * -0.0062
        box("bracket", size, here(cx + off.x, cy + off.y, floor + 0.0004), mats["brass"], 0.0004)
        for side in (-1, 1):
            foot = Vector((0, side * 0.0082, 0)) if way == "X" else Vector((side * 0.0082, 0, 0))
            screw(mats["steel"], here(cx + off.x + foot.x, cy + off.y + foot.y, floor + 0.0150), 0.0017,
                  (ox, oy, 0), spin=side)  # fmt: skip
        for k, colour in enumerate(("red wire", "white wire", "green wire")):
            a = math.radians(50 + 40 * k)
            out = Vector((ox, oy, 0)) * 0.0050
            side = Vector((0, 1, 0)) if way == "X" else Vector((1, 0, 0))
            start = (
                here(cx + out.x, cy + out.y, z)
                + side * 0.0050 * math.cos(a)
                + Vector((0, 0, 0.0050 * math.sin(a)))
            )
            lathe("tag", [(0, 0), (0.0011, 0.0002), (0.0008, 0.0012), (0, 0.0016)], mats["solder"], start,
                  turned((ox, oy, 0)), 16)  # fmt: skip
            points = [start + Vector((ox, oy, 0)) * 0.0010, start + Vector((ox, oy, 0.6)) * 0.0045,
                      here(cx - 0.0060, cy * 0.4 + 0.0145 + k * 0.0013, floor + 0.0060 + k * 0.0012),
                      here(-0.0300, 0.0100 + k * 0.0016, floor + 0.0050 + k * 0.0016),
                      here(-0.0400, 0.0030 + k * 0.0014, floor + 0.0090)]  # fmt: skip
            tube("wire", points, 0.00072, mats[colour], 16)
    # Four screws' holes, where its lid went, and a number burnt in the wood.
    for px in (-0.0430, 0.0440):
        for py in (-0.0230, 0.0230):
            lathe("hole", [(0.0, 0.0), (0.0013, 0.0), (0.0019, 0.0002)], mats["inside"],
                  here(px * 1.005, py * 1.06, lift + 0.00012), steps=24)  # fmt: skip
    points = [here(-0.0380, 0.0040, floor + 0.0090), here(-0.0600, 0.0040, lift - 0.0170),
              here(-0.0770, 0.0100, 0.0120), here(-0.0840, 0.0290, 0.0030), here(-0.0680, 0.0500, 0.0027),
              here(-0.0300, 0.0560, 0.0027), here(0.0140, 0.0520, 0.0055)]  # fmt: skip
    tube("other cable", points, 0.0026, mats["cloth"], 24)
    # A plug with three pins at its end.
    way = Vector((0.075, -0.004, 0.0004)).normalized()
    end = here(0.0140, 0.0520, 0.0055)
    shell = [(0.0030, -0.004), (0.0036, -0.004), (0.0060, 0.0020), (0.0060, 0.0140), (0.0068, 0.0144),
             (0.0068, 0.0170), (0.0060, 0.0174), (0.0060, 0.0260), (0.0054, 0.0264), (0.0, 0.0264)]  # fmt: skip
    lathe("plug", shell, mats["black"], end + Vector((0, 0, 0.0014)), turned(way), 64)
    for k in range(3):
        a = 2 * math.pi * k / 3
        off = turned(way).to_matrix() @ Vector((0.0032 * math.cos(a), 0.0032 * math.sin(a), 0.0290))
        pin = rod(
            "pin",
            0.0007,
            0.0070,
            end + Vector((0, 0, 0.0014)) + off,
            mats["brass"],
            "Z",
            0.0002,
            16,
        )
        pin.rotation_euler = turned(way)
    # Its lid, beside it, with the two slots the wheels came out by.
    lid = here(0.0850, -0.0560, 0.0)
    slots = rounded(0.0880, 0.0600, 0.0070)
    outline_plate("lid", slots, [(-0.0400, -0.0235, 0.0014), (0.0400, -0.0235, 0.0014), (-0.0400, 0.0235, 0.0014),
                                 (0.0400, 0.0235, 0.0014), (-0.012, 0.0, 0.0085), (0.026, -0.012, 0.0085)],
                  0.0016, mats["plate"], lid, (0, 0, 0.35), 0.0004)  # fmt: skip
    for k, (px, py) in enumerate(
        ((-0.060, 0.022), (-0.070, 0.006), (-0.056, 0.008), (-0.074, 0.020))
    ):
        way = (0.92 * (-1) ** k, 0.35 * (k - 1), 0.30)
        screw(mats["steel"], lid + Vector((px, py, 0.0016)), 0.0024, way, spin=k * 1.4)
