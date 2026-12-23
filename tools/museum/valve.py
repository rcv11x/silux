"""A valve with everything a close look finds in one: ribbed plate with its
windows, a grid of fine wire, the cathode at red heat and its heater, toothed
mica, the pinched glass foot and the ring that silvered the top.

Its proportions are those of many valves of the time and of none in
particular; the name printed on it is made up.
"""

import math

import bmesh
import bpy
import surfaces
from shapes import add, emission, lamp, lathe, material, rod, smooth, split_edges, tube

HEAT = (1.0, 0.27, 0.045)


def materials():
    return {
        "nickel": surfaces.valve_metal("nickel", (0.60, 0.575, 0.53), 1.0, 0.30),
        "plate": surfaces.carbon_plate(),
        "copper": material("grid wire", (0.72, 0.42, 0.25), 0.28, 1.0),
        "mica": surfaces.mica(),
        "getter": material("getter ring", (0.20, 0.18, 0.16), 0.38, 1.0),
        "cathode": surfaces.hot_cathode(HEAT),
        "heater": emission("heater", (1.0, 0.36, 0.075), 16.0),
        "foot": surfaces.valve_glass("foot glass", None, dust=0.0, milky=0.045),
        "print": surfaces.worn_print(),
        # Nobody dusts down there.
        "bakelite": surfaces.bakelite("valve base", dust=1.15),
        "brass": surfaces.brass("valve pins"),
        "cement": material("cement", (0.42, 0.37, 0.28), 0.9),
    }


def glass_outline(r, h, wall=0.0, sealed=True):
    """From the bottom up; `wall`, how far inside the outer skin; `sealed`,
    with the point it was closed at."""
    dome_from, inner = h * 0.72, r - wall
    points = [(inner * 0.80, wall), (inner * 0.93, h * 0.015 + wall), (inner, h * 0.055)]
    points += [(inner, h * 0.055 + (dome_from - h * 0.055) * k / 6) for k in range(1, 7)]
    rise = h - dome_from - wall
    for step in range(1, 19):
        a = math.pi / 2 * step / 19
        points.append((inner * math.cos(a), dome_from + rise * math.sin(a)))
    if wall or not sealed:
        return [*points, (0.0, h - wall)]
    # Where it was sealed: the glass drawn to a point and melted shut.
    return [
        *points[:-1],
        (r * 0.150, h * 0.997),
        (r * 0.105, h * 1.012),
        (r * 0.075, h * 1.034),
        (r * 0.052, h * 1.052),
        (r * 0.024, h * 1.060),
        (0.0, h * 1.062),
    ]


def _rounded(a, b, corner, across=22, deep=8):
    """A rounded rectangle, (x, y) counter-clockwise from its front left."""
    points = []
    for k in range(across):
        points.append((-a + corner + 2 * (a - corner) * k / (across - 1), -b))
    corners = (
        ((a - corner, -b + corner), -math.pi / 2),
        ((a - corner, b - corner), 0.0),
        ((-a + corner, b - corner), math.pi / 2),
        ((-a + corner, -b + corner), math.pi),
    )
    for side, ((cx, cy), start) in enumerate(corners):
        for k in range(1, 6):
            angle = start + math.pi / 2 * k / 6
            points.append((cx + corner * math.cos(angle), cy + corner * math.sin(angle)))
        if side == 0:
            points += [(a, -b + corner + 2 * (b - corner) * k / deep) for k in range(deep + 1)]
        elif side == 1:
            points += [(a - corner - 2 * (a - corner) * k / (across - 1), b) for k in range(across)]
        elif side == 2:
            points += [(-a, b - corner - 2 * (b - corner) * k / deep) for k in range(deep + 1)]
    return points


def _plate(r, tall, mat):
    """Two pressed halves as one sleeve: ribs across it to keep it stiff and
    two windows in the front and the back."""
    a, b, corner = r * 0.50, r * 0.34, r * 0.13
    outline = _rounded(a, b, corner)
    n, rows = len(outline), 90
    ribs = (0.10, 0.50, 0.90)
    windows = ((0.19, 0.41), (0.59, 0.81))
    mesh_verts, faces = [], []
    for row in range(rows + 1):
        up = row / rows
        swell = sum(math.exp(-(((up - rib) * tall / 0.0010) ** 2)) for rib in ribs) * r * 0.045
        for x, y in outline:
            long = math.hypot(x, y)
            mesh_verts.append((x + x / long * swell, y + y / long * swell, up * tall))
    for row in range(rows):
        up = (row + 0.5) / rows
        for k in range(n):
            j = (k + 1) % n
            x, y = (outline[k][0] + outline[j][0]) / 2, (outline[k][1] + outline[j][1]) / 2
            open_ = abs(y) > b * 0.96 and abs(x) < a * 0.40
            if open_ and any(low < up < high for low, high in windows):
                continue
            faces.append((row * n + k, row * n + j, (row + 1) * n + j, (row + 1) * n + k))
    mesh = bpy.data.meshes.new("plate")
    mesh.from_pydata(mesh_verts, [], faces)
    mesh.materials.append(mat)
    return smooth(mesh, 50)


def _toothed(radius, teeth, thick, mat):
    """A mica disc whose teeth hold it still against the glass."""
    shape = bmesh.new()
    ring = []
    for k in range(teeth * 4):
        a = 2 * math.pi * k / (teeth * 4)
        long = radius if k % 4 in (1, 2) else radius * 0.925
        ring.append(shape.verts.new((long * math.cos(a), long * math.sin(a), 0)))
    face = shape.faces.new(ring)
    raised = bmesh.ops.extrude_face_region(shape, geom=[face])["geom"]
    bmesh.ops.translate(
        shape, vec=(0, 0, thick), verts=[v for v in raised if isinstance(v, bmesh.types.BMVert)]
    )
    bmesh.ops.recalc_face_normals(shape, faces=shape.faces[:])
    mesh = bpy.data.meshes.new("mica")
    shape.to_mesh(mesh)
    shape.free()
    mesh.materials.append(mat)
    return mesh


def _around(name, body, size, mat, radius, at, facing):
    """Lettering round an upright drum, its middle looking to `facing`."""
    curve = bpy.data.curves.new(name, "FONT")
    curve.body, curve.size = body, size
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    flat = bpy.data.objects.new(name, curve)
    mesh = bpy.data.meshes.new_from_object(flat)
    bpy.data.objects.remove(flat)
    bpy.data.curves.remove(curve)
    shape = bmesh.new()
    shape.from_mesh(mesh)
    for _cut in range(3):
        long = [edge for edge in shape.edges if edge.calc_length() > size * 0.10]
        bmesh.ops.subdivide_edges(shape, edges=long, cuts=1)
        bmesh.ops.triangulate(shape, faces=shape.faces[:])
    for vert in shape.verts:
        a, up = facing + vert.co.x / radius, vert.co.y
        vert.co = (radius * math.cos(a), radius * math.sin(a), up)
    shape.to_mesh(mesh)
    shape.free()
    mesh.materials.clear()
    mesh.materials.append(mat)
    return add(name, mesh, None, at)


def _ring(name, radius, thick, mat, at):
    points = 40
    line = [
        (at[0] + radius * math.cos(a), at[1] + radius * math.sin(a), at[2])
        for a in (2 * math.pi * k / points for k in range(points + 1))
    ]
    return tube(name, line, thick, mat, 2)


def _skins(mats, bottom, h):
    """The glass and its inner face, shared by the valves whose silver starts
    at the same height."""
    key = f"{bottom:.4f}/{h:.4f}"
    if key not in mats:
        silver = (bottom + h * 0.770, bottom + h * 0.865)
        mats[key] = (
            surfaces.valve_glass(f"valve glass {key}", silver),
            surfaces.valve_glass(f"valve inside {key}", silver, dust=0.0),
        )
    return mats[key]


def valve(
    mats,
    at,
    r=0.0235,
    h=0.108,
    base=0.020,
    turn=0.0,
    watts=0.1,
    facing=-math.pi / 2,
    cap=False,
    name="T-13",
):
    """Standing at `at`, `h` tall over its `base`. With `cap`, a metal one for
    a wire in place of the sealed point; gives where its top is."""
    x, y, z = at
    spin_x, spin_y = math.cos(turn), math.sin(turn)

    def put(px, py, pz):
        """From the valve's own axes, over the glass's bottom."""
        return (x + px * spin_x - py * spin_y, y + px * spin_y + py * spin_x, z + base + pz)

    if base:
        _base(mats, (x, y, z), r, base)
    glass, inside = _skins(mats, z + base, h)
    lathe("glass", glass_outline(r, h, sealed=not cap), glass, put(0, 0, 0), steps=128)
    lathe("glass inside", glass_outline(r, h, 0.0009), inside, put(0, 0, 0), steps=128)

    low, high = h * 0.235, h * 0.655
    tall = high - low
    plate = add("plate", _plate(r, tall, mats["plate"]), None, put(0, 0, low), (0, 0, turn))
    sheet = plate.modifiers.new("Sheet", "SOLIDIFY")
    sheet.thickness, sheet.offset = 0.00035, -1
    split_edges(plate, 50)
    _seams(mats, put, turn, r, low, tall)

    # Mica over and under, and a smaller one that shades the ring.
    disc = _toothed(r - 0.0011, 26, 0.00035, mats["mica"])
    for level in (low - h * 0.016, high + h * 0.012):
        add("mica", disc, None, put(0, 0, level), (0, 0, turn))
    add("mica", _toothed(r * 0.52, 14, 0.0003, mats["mica"]), None, put(0, 0, high + h * 0.052))

    # The grid's two posts, a little copper, and its wire round them.
    gx, gy = r * 0.225, r * 0.150
    for side in (-1, 1):
        rod("post", r * 0.026, tall * 1.16, put(side * gx, 0, low + tall / 2), mats["copper"], "Z")
    turns = int(tall / 0.00105)
    wire = []
    for k in range(turns * 14 + 1):
        a = 2 * math.pi * k / 14
        wire.append(put(gx * math.cos(a), gy * math.sin(a), low + tall * k / (turns * 14)))
    tube("grid", wire, 0.000085, mats["copper"], 1)

    # The cathode, and the heater's bends where they come out of it.
    rod("cathode", r * 0.066, tall * 1.09, put(0, 0, low + tall / 2), mats["cathode"], "Z")
    bend, reach = r * 0.034, tall * 0.045
    for level, way in ((high + tall * 0.045, 1), (low - tall * 0.045, -1)):
        hairpin = [
            put(-bend, 0, level - way * 0.001),
            put(-bend, 0, level + way * reach * 0.6),
            put(0, 0, level + way * reach),
            put(bend, 0, level + way * reach * 0.6),
            put(bend, 0, level - way * 0.001),
        ]
        tube("heater", hairpin, r * 0.0125, mats["heater"], 10)

    _supports(mats, put, r, h, low, high)
    _foot(mats, put, turn, r, h, low)

    # What silvered the glass, on its stalk.
    ring_z = h * 0.775
    _ring("getter", r * 0.27, r * 0.020, mats["getter"], put(0, r * 0.10, ring_z))
    tube(
        "stalk",
        [
            put(0, r * 0.52, high + h * 0.01),
            put(0, r * 0.50, high + h * 0.06),
            put(0, r * 0.37, ring_z),
        ],
        r * 0.014,
        mats["nickel"],
        8,
    )

    for size, body, up in ((r * 0.36, name, h * 0.128), (r * 0.17, "6,3 V", h * 0.088)):
        _around("print", body, size, mats["print"], r + 0.00004, put(0, 0, up), facing)

    for level, share in ((low - h * 0.045, 0.45), (high + h * 0.045, 0.35)):
        lamp("POINT", "valve", watts * share, HEAT, put(0, 0, level), shadow_soft_size=r * 0.06)
    for level in (0.30, 0.70):
        lamp(
            "POINT", "valve", watts * 0.035, HEAT, put(0, -r * 0.24, low + tall * level),
            shadow_soft_size=r * 0.05,
        )  # fmt: skip
    if not cap:
        return put(0, 0, h * 1.062)
    lathe(
        "cap",
        [(0.0056, -0.0016), (0.0060, 0.0004), (0.0060, 0.0078), (0.0050, 0.0090), (0, 0.0090)],
        mats["nickel"],
        put(0, 0, h),
        steps=48,
    )
    return put(0, 0, h + 0.0090)


def _seams(mats, put, turn, r, low, tall):
    """Where the plate's halves meet: a doubled edge, folded over in tabs."""
    from shapes import box

    for side in (-1, 1):
        box(
            "seam",
            (r * 0.17, 0.0008, tall * 0.985),
            put(side * r * 0.575, 0, low + tall * 0.0075),
            mats["plate"],
            0.00012,
            (0, 0, turn),
        )
        for k in range(5):
            box(
                "tab",
                (r * 0.085, 0.0017, tall * 0.055),
                put(side * r * 0.612, 0, low + tall * (0.075 + 0.199 * k)),
                mats["plate"],
                0.00025,
                (0, 0, turn),
            )


def _supports(mats, put, r, h, low, high):
    """The plate's two posts and four more, each with its eyelets."""
    posts = [(-0.70, 0.0, 0.032), (0.70, 0.0, 0.032)]
    posts += [(sx * 0.34, sy * 0.52, 0.018) for sx in (-1, 1) for sy in (-1, 1)]
    for px, py, thick in posts:
        length = (high - low) + h * 0.085
        rod(
            "support",
            r * thick,
            length,
            put(px * r, py * r, (low + high) / 2),
            mats["nickel"],
            "Z",
            0.0002,
            16,
        )
        for level in (low - h * 0.016, high + h * 0.012):
            rod(
                "eyelet",
                r * (thick + 0.022),
                0.0016,
                put(px * r, py * r, level + 0.0002),
                mats["nickel"],
                "Z",
                0.0002,
                20,
            )


def _foot(mats, put, turn, r, h, low):
    """The glass tube the wires come up through, pinched shut on them."""
    from shapes import box

    lathe(
        "foot",
        [
            (r * 0.78, 0.0008),
            (r * 0.52, h * 0.012),
            (r * 0.36, h * 0.040),
            (r * 0.31, h * 0.080),
            (r * 0.28, h * 0.105),
        ],
        mats["foot"],
        put(0, 0, 0),
        steps=64,
    )
    box(
        "pinch",
        (r * 0.86, r * 0.17, h * 0.046),
        put(0, 0, h * 0.098),
        mats["foot"],
        r * 0.07,
        (0, 0, turn),
    )
    ends = ((-0.70, 0.0), (-0.34, 0.52), (-0.03, 0.0), (0.03, 0.0), (0.34, -0.52), (0.70, 0.0))
    for k, (ex, ey) in enumerate(ends):
        px = (k - 2.5) * r * 0.135
        tube(
            "lead",
            [
                put(px * 0.8, 0, 0.002),
                put(px, 0, h * 0.10),
                put(px, 0, h * 0.150),
                put((px + ex * r) / 2, ey * r * 0.45, h * 0.178),
                put(ex * r, ey * r, low - h * 0.012),
            ],
            r * 0.017,
            mats["nickel"],
            10,
        )


def _base(mats, at, r, base):
    """Bakelite with its ridge, cemented to the glass, and its pins."""
    x, y, z = at
    lathe(
        "valve base",
        [
            (r * 0.70, 0.0),
            (r * 0.80, 0.0006),
            (r * 0.82, 0.0020),
            (r * 0.82, base * 0.52),
            (r * 0.86, base * 0.60),
            (r * 0.95, base * 0.66),
            (r * 0.965, base * 0.72),
            (r * 0.965, base * 0.99),
            (r * 0.945, base * 1.03),
            (r * 0.88, base * 1.03),
        ],
        mats["bakelite"],
        (x, y, z),
        steps=96,
    )
    lathe(
        "cement",
        [(r * 0.90, base * 0.985), (r * 0.895, base * 1.045), (r * 0.80, base * 1.055)],
        mats["cement"],
        (x, y, z),
        steps=64,
    )
