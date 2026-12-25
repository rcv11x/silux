"""The guard's supper: a flask with its cup of coffee, and half a sandwich in brown
paper, ham and cheese, with the last bite still showing."""

import math

import bmesh
import bpy
import numpy as np
import surfaces
from mathutils import Vector
from shapes import _mesh, add, lathe, material, smooth, tube

# -- the flask ----------------------------------------------------------------


def _hammered(name, paint):
    """Hammer-finish enamel: it pulls itself into little cells as it dries."""
    g = surfaces.Graph(name)
    cells = g.node("TexVoronoi")
    g.put(cells.inputs["Vector"], g.at)
    cells.inputs["Scale"].default_value = 1 / 0.0044
    pool = g.between(cells.outputs["Distance"], 0.05, 0.60)
    tone = g.blend(pool, tuple(c * 1.22 for c in paint), tuple(c * 0.78 for c in paint))
    big = g.between(g.noise(0.034, 3.0), 0.50, 0.72, (0.0, 0.16))
    ragged = g.plus(g.times(g.edges(0.0040), 0.62), g.times(g.noise(0.0050, 7.0, 0.72), 0.75))
    bare = g.between(g.plus(ragged, big), 0.985, 1.005)
    colour = g.blend(bare, tone, (0.46, 0.45, 0.43))
    handled = g.scan("Fingerprints002", "Opacity")
    rough = g.blend(bare, g.plus(0.20, g.times(handled, 0.20)), 0.34)
    shader = g.principled(
        base_color=colour, metallic=bare, roughness=rough, normal=g.bump(pool, 0.00016)
    )
    return g.done(g.dusted(shader, 0.12))


def flask_materials():
    return {
        "paint": _hammered("flask paint", (0.022, 0.060, 0.078)),
        "steel": surfaces.valve_metal("flask steel", (0.60, 0.59, 0.57), 1.0, 0.24),
        "stopper": surfaces.bakelite("flask stopper", (0.420, 0.345, 0.215), 0.10, 0.6),
        "coffee": material("coffee", (0.0085, 0.0040, 0.0022), 0.05),
        "froth": material("coffee froth", (0.110, 0.052, 0.022), 0.45),
        "band": material("flask band", (0.560, 0.500, 0.370), 0.36),
    }


def flask(mats, at):
    steel = [
        (0, 0),
        (0.0420, 0),
        (0.0440, 0.0012),
        (0.0452, 0.0040),
        (0.0452, 0.0135),
        (0.0440, 0.0150),
    ]
    lathe("flask foot", steel, mats["steel"], at, steps=96)
    body = [(0.0440, 0.0140), (0.0456, 0.0158)]
    # Two beads pressed in the sheet, to stiffen it.
    for bead in (0.0330, 0.1840):
        body += [
            (0.0456, bead - 0.0040),
            (0.0470, bead - 0.0016),
            (0.0470, bead + 0.0016),
            (0.0456, bead + 0.0040),
        ]
    body += [(0.0456, 0.2060), (0.0450, 0.2095), (0.0436, 0.2115)]
    lathe("flask", body, mats["paint"], at, steps=96)
    for low in (0.0420, 0.1700):
        band = [
            (0.0456, low),
            (0.0459, low + 0.0003),
            (0.0459, low + 0.0027),
            (0.0456, low + 0.0030),
        ]
        lathe("flask band", band, mats["band"], at, steps=96)
    shoulder = [(0.0438, 0.2100), (0.0446, 0.2112), (0.0446, 0.2150), (0.0428, 0.2178), (0.0350, 0.2245),
                (0.0322, 0.2262), (0.0316, 0.2280)]  # fmt: skip
    # The thread its cup screws on.
    for k in range(4):
        z = 0.2290 + k * 0.0042
        shoulder += [(0.0316, z), (0.0326, z + 0.0008), (0.0326, z + 0.0018), (0.0316, z + 0.0026)]
    shoulder += [(0.0316, 0.2470), (0.0306, 0.2482), (0.0270, 0.2482)]
    lathe("flask neck", shoulder, mats["steel"], at, steps=96)
    stopper = [(0.0268, 0.2440), (0.0268, 0.2560), (0.0258, 0.2580), (0.0170, 0.2592), (0.0150, 0.2606),
               (0.0146, 0.2700), (0.0132, 0.2722), (0, 0.2726)]  # fmt: skip
    lathe("flask stopper", stopper, mats["stopper"], at, steps=72)


def cup(mats, at):
    """Its lid, the other way up, with some coffee left."""
    outside = [(0, 0.0008), (0.0290, 0.0008), (0.0300, 0), (0.0322, 0), (0.0336, 0.0016), (0.0352, 0.0180),
               (0.0352, 0.0200), (0.0362, 0.0216), (0.0362, 0.0240), (0.0356, 0.0256), (0.0372, 0.0520),
               (0.0378, 0.0534), (0.0376, 0.0546), (0.0366, 0.0546), (0.0360, 0.0530), (0.0344, 0.0250),
               (0.0322, 0.0030), (0, 0.0024)]  # fmt: skip
    lathe("flask cup", outside, mats["steel"], at, steps=96)
    level = 0.0330
    lathe(
        "coffee",
        [(0.0349, level), (0.0343, level + 0.0002), (0, level)],
        mats["coffee"],
        at,
        steps=64,
    )
    lathe("coffee froth", [(0.0350, level + 0.0001), (0.0349, level + 0.0009), (0.0334, level + 0.0005)],
          mats["froth"], at, steps=64)  # fmt: skip
    ear = [(0.0350, 0.0440), (0.0480, 0.0450), (0.0560, 0.0350), (0.0520, 0.0210), (0.0345, 0.0130)]
    tube("cup ear", [Vector(at) + Vector((r, 0, z)) for r, z in ear], 0.0024, mats["steel"])


# -- the sandwich -------------------------------------------------------------

LONG, HALF = 0.150, 0.0330
# The flat of each half: the lower one's, and the upper one's. Between them, ham.
FLAT, LID = 0.0230, 0.0315


def food_materials():
    return {
        "paper": _kraft("brown paper"),
        "crust": _crust("bread crust"),
        "crumb": _crumb("bread crumb"),
        "ham": _ham("ham"),
        "cheese": material("cheese", (0.610, 0.370, 0.085), 0.42),
    }


def _kraft(name):
    """Brown paper: fibres, creases gone pale, and grease where the bread was."""
    g = surfaces.Graph(name)
    fibre = g.noise(0.0030, 4.0, 0.7, g.moved((1.0, 0.25, 1.0), turn=(0, 0, 0.4)))
    tone = g.blend(fibre, (0.215, 0.105, 0.038), (0.340, 0.180, 0.074))
    pale = g.between(g.edges(0.0030), 0.35, 0.95, (0.0, 0.35))
    tone = g.blend(pale, tone, (0.450, 0.275, 0.135))
    grease = g.between(g.noise(0.030, 3.0), 0.56, 0.62)
    tone = g.blend(g.times(grease, 0.55), tone, (0.115, 0.050, 0.015))
    rough = g.blend(grease, 0.78, 0.42)
    front = g.principled(base_color=tone, roughness=rough, normal=g.bump(fibre, 0.00003))
    through = g.node("BsdfTranslucent")
    g.put(through.inputs["Color"], (0.400, 0.220, 0.095))
    return g.done(g.layer(0.10, front, through.outputs[0]))


def _crust(name):
    """Browner where it rose the most, with flour in the hollows."""
    g = surfaces.Graph(name)
    blotch = g.noise(0.013, 5.0, 0.62)
    fine = g.noise(0.0024, 4.0, 0.7)
    baked = g.blend(g.between(blotch, 0.36, 0.62), (0.105, 0.030, 0.007), (0.330, 0.118, 0.026))
    # Paler down its sides, where the next loaf was.
    up = g.between(g.upward(), -0.20, 0.55)
    tone = g.blend(up, (0.420, 0.205, 0.062), baked)
    flour = g.times(g.between(fine, 0.54, 0.72), g.between(g.noise(0.022, 2.0), 0.50, 0.66))
    tone = g.blend(g.times(flour, 0.40), tone, (0.600, 0.480, 0.330))
    normal = g.bump(fine, 0.00025, g.bump(g.noise(0.0085, 3.0), 0.0011))
    return g.done(g.principled(base_color=tone, roughness=0.42, normal=normal))


def _crumb(name):
    g = surfaces.Graph(name)
    hole = g.between(g.noise(0.0038, 4.0, 0.6), 0.32, 0.56)
    tone = g.blend(hole, (0.250, 0.135, 0.048), (0.480, 0.325, 0.150))
    shader = g.principled(base_color=tone, roughness=0.92, normal=g.bump(hole, 0.0006))
    return g.done(shader)


def _ham(name):
    """Cured, with its fat in streaks."""
    g = surfaces.Graph(name)
    fat = g.between(g.noise(0.0075, 3.0, 0.5, g.moved((0.35, 1.0, 1.0))), 0.56, 0.66)
    tone = g.blend(g.noise(0.0050, 3.0), (0.125, 0.012, 0.009), (0.265, 0.034, 0.022))
    tone = g.blend(g.times(fat, 0.70), tone, (0.520, 0.300, 0.200))
    return g.done(g.principled(base_color=tone, roughness=0.44))


def _fold(value, period):
    """Up and down in straight lines, from -1 to 1: a crease at every turn."""
    share = np.mod(value / period, 1.0)
    return 1 - 4 * np.abs(share - 0.5)


def creased(u, v, rng, size=0.050):
    """Paper that was once a ball: flat facets that meet in straight creases."""
    u, v = np.asarray(u, dtype=float), np.asarray(v, dtype=float)
    shift = rng.uniform(0, 7, 4)
    a = u + size * 0.30 * _fold(v + shift[0], size * 2.3)
    b = v + size * 0.26 * _fold(u + shift[1], size * 1.9)
    total = np.zeros_like(a)
    for k in range(6):
        turn, period = rng.uniform(0, math.pi), size * rng.uniform(0.55, 1.7)
        along = a * math.cos(turn) + b * math.sin(turn) + rng.uniform(0, 1)
        total += _fold(along, period) * period / size * 0.55
    return total / 3.0


def lumps(u, v, rng, size):
    """Soft bumps about `size` wide, never twice the same, from -1 to 1 or so."""
    total = np.zeros_like(np.asarray(u, dtype=float))
    for _ in range(22):
        turn, step = rng.uniform(0, 2 * math.pi), 2 * math.pi / (size * rng.uniform(0.9, 2.4))
        total += np.sin((u * math.cos(turn) + v * math.sin(turn)) * step + rng.uniform(0, 7))
    return total / 5.0


def _grid(name, points, mat, closed=False, back=False, degrees=22):
    """`points`, (rows, columns, 3); `closed`, whether a row meets itself."""
    rows, columns = points.shape[:2]
    faces = []
    for j in range(rows - 1):
        for i in range(columns if closed else columns - 1):
            k = (i + 1) % columns
            face = (j * columns + i, j * columns + k, (j + 1) * columns + k, (j + 1) * columns + i)
            faces.append(face[::-1] if back else face)
    return add(name, smooth(_mesh(name, points.reshape(-1, 3).tolist(), faces), degrees), mat)


def _thickened(obj, thick):
    """Paper has two sides, and is seen from both."""
    made = obj.modifiers.new("Solidify", "SOLIDIFY")
    made.thickness, made.offset = thick, 0.0
    return obj


def _bitten(across, upper):
    """How far back the bread is gone at each place across: a mouth's curve,
    with the teeth's little ones on it."""
    across = np.asarray(across, dtype=float)
    mouth = 0.0230 * np.exp(-(((across + 0.004) / 0.0225) ** 2))
    second = 0.0130 * np.exp(-(((across - 0.021) / 0.0110) ** 2))
    wide = 0.0088 if upper else 0.0072
    teeth = 0.0019 * np.abs(np.sin(math.pi * (across + (0.002 if upper else 0.0)) / wide))
    return np.maximum(mouth, second) - teeth + (0.0030 if upper else 0.0)


def sandwich(mats, at):
    """Lying along Y, its bitten end towards -Y, on its paper."""
    rng = np.random.default_rng(12)
    at = Vector(at)
    front = -LONG / 2

    def placed(x, y, z):
        return np.stack([x + at.x, y + at.y, z + at.z], axis=-1)

    # The paper it lies on, opened out.
    columns, rows = 64, 58
    u, v = np.meshgrid(np.linspace(-0.092, 0.098, columns), np.linspace(-0.104, 0.112, rows))
    rough = creased(u, v, rng) * 0.5 + 0.5
    away = np.maximum(np.abs(u) / 0.098, np.abs(v) / 0.112)
    height = 0.0008 + rough * 0.0058 * (0.25 + away)
    height += 0.026 * np.clip(away - 0.62, 0, 1) ** 1.5 * (0.6 + 0.8 * rough)
    # Its edges, torn off a roll and pulled in by the creases.
    wander = 0.0035 * _fold(u * 1.0 + v * 0.7, 0.031) * away
    _thickened(
        _grid("supper paper", placed(u + wander, v - wander, height), mats["paper"]), 0.00022
    )

    lift = 0.0042
    across = HALF * np.sin(np.linspace(-math.pi / 2, math.pi / 2, 61))
    _bread(mats, placed, across, front, lift, rng)
    _filling(mats, placed, front, lift, rng)
    _sleeve(mats, placed, front, lift, rng)
    _crumbs(mats, at, front, rng)


def _bread(mats, placed, across, front, lift, rng):
    round_off = np.sqrt(np.clip(1 - (np.abs(across) / HALF) ** 2.6, 0, 1))
    for upper in (True, False):
        flat = LID if upper else FLAT
        rim = flat + 0.0285 * round_off if upper else flat - 0.0225 * round_off
        starts = front + _bitten(across, upper)
        # The crust, from the bite to under the paper.
        rows = 90
        share = np.linspace(0, 1, rows)[:, None]
        x = np.repeat(across[None, :], rows, axis=0)
        y = starts[None, :] + (LONG / 2 - starts[None, :]) * share
        z = np.repeat(rim[None, :], rows, axis=0) + lift
        bumps = creased(x * 1.3, y * 0.8, rng, 0.030) * 0.0007 * round_off[None, :]
        if upper:
            # Where the baker's blade opened it.
            for middle in (-0.052, -0.012, 0.030):
                cut = np.abs((y - middle) * 0.85 + x * 0.52)
                bumps = bumps - 0.0030 * np.exp(-((cut / 0.0042) ** 2)) * (np.abs(x) < 0.024)
                bumps = bumps + 0.0016 * np.exp(-(((cut - 0.0085) / 0.0036) ** 2)) * (
                    np.abs(x) < 0.026
                )
        _grid(
            "crust",
            placed(x, y, z + (bumps if upper else -bumps)),
            mats["crust"],
            back=not upper,
            degrees=60,
        )
        # The bite, all holes, and the flat the filling lies against.
        ups, many = 44, np.linspace(-HALF, HALF, 101)
        share = np.linspace(0, 1, ups)[:, None]
        x = np.repeat(many[None, :], ups, axis=0)
        z = flat + (np.interp(many, across, rim)[None, :] - flat) * share
        inside = np.clip(np.sin(math.pi * share), 0, 1) ** 0.4
        inside = inside * np.clip((HALF - np.abs(x)) / 0.003, 0, 1)
        holes = np.clip(lumps(x, z, rng, 0.0042) - 0.35, 0, 1.2) * 0.0036
        holes = holes + np.clip(lumps(x, z, rng, 0.0019) - 0.20, 0, 1.2) * 0.0013
        torn = lumps(x, z, rng, 0.0110) * 0.0011
        bite = np.interp(many, across, starts)
        y = bite[None, :] + (holes + torn) * inside
        _grid("crumb", placed(x, y, z + lift), mats["crumb"], back=not upper, degrees=70)
        rows = 40
        share = np.linspace(0, 1, rows)[:, None]
        x = np.repeat(across[None, :], rows, axis=0)
        y = starts[None, :] + (LONG / 2 - starts[None, :]) * share
        z = np.full(x.shape, flat + lift) + rng.normal(0, 0.00025, x.shape)
        _grid("crumb", placed(x, y, z), mats["crumb"], back=upper, degrees=70)


def _filling(mats, placed, front, lift, rng):
    """Ham in folds, and two slices of cheese that come out at a side."""
    rows, columns = 34, 60
    share = np.linspace(0, 1, rows)[:, None]
    for n, (low, half, mat) in enumerate(
        (
            (0.0244, 0.0352, "cheese"),
            (0.0266, 0.0362, "ham"),
            (0.0276, 0.0374, "ham"),
            (0.0286, 0.0358, "ham"),
            (0.0296, 0.0368, "ham"),
            (0.0306, 0.0350, "ham"),
        )
    ):
        across = np.linspace(-half, half, columns)[None, :] + rng.normal(0, 0.0012)
        x = np.repeat(across, rows, axis=0)
        starts = front + _bitten(across, n % 2 == 0) - 0.0012 - 0.0009 * n
        y = starts + (LONG / 2 - 0.004 - starts) * share
        z = np.full(x.shape, low + lift)
        if mat == "ham":
            wave = lumps(x, y, rng, 0.0130) * 0.00055
            edge = np.clip((np.abs(x) - 0.0285) / 0.009, 0, 1)
            z = z + wave * (1 + 2.4 * edge) - edge**1.5 * (0.0030 + 0.0012 * n % 0.0031)
            x = x + edge * np.sign(x) * lumps(y, y * 0.3, rng, 0.0160) * 0.0016
        else:
            edge = np.clip((np.abs(x) - 0.0315) / 0.004, 0, 1)
            z = z - edge * 0.0009
        _thickened(
            _grid(mat, placed(x, y, z), mats[mat], degrees=50), 0.0007 if mat == "ham" else 0.0030
        )


def _sleeve(mats, placed, front, lift, rng):
    """The paper still round the half that is left: tight at its far end, and
    pushed open where the hand went back for more."""
    rows, columns = 76, 120
    angle = np.linspace(0, 2 * math.pi, columns, endpoint=False)[None, :]
    share = np.linspace(0, 1, rows)[:, None]
    middle = 0.0290 + lift
    mouth = front + 0.052 + 0.0095 * _fold(angle * 0.05 + 0.02, 0.071) + 0.006 * _fold(angle, 1.9)
    y = mouth + (LONG / 2 + 0.030 - mouth) * share
    angle = np.repeat(angle, rows, axis=0)
    folds = creased(angle * 0.036, y, rng, 0.034)
    out = 0.0034 + 0.0030 * (folds + 0.4)
    # Long folds, from gathering it in the hand.
    out = out + 0.0022 * _fold(angle * 0.036 + 0.12 * y, 0.027)
    open_ = np.clip(1 - share / 0.24, 0, 1) ** 1.6
    out = out + open_ * (0.0085 + 0.0060 * _fold(angle, 1.31))
    # Past the bread's end it is pinched and twisted.
    past = np.clip((y - LONG / 2 + 0.004) / 0.034, 0, 1)
    wide = (HALF + out) * (1 - 0.55 * past)
    tall = (0.0300 + out) * (1 - 0.72 * past)
    turn = angle + past * 0.7
    super_ = (np.abs(np.cos(turn)) ** 2.4 + np.abs(np.sin(turn)) ** 2.4) ** (-1 / 2.4)
    x = wide * super_ * np.cos(turn)
    z = middle - 0.0125 * past + tall * super_ * np.sin(turn)
    z = np.maximum(z, 0.0030 + 0.0012 * (folds + 1))
    made = _grid("supper paper", placed(x, y, z), mats["paper"], closed=True)
    _thickened(made, 0.00022)


def _crumbs(mats, at, front, rng):
    verts, faces = [], []
    for _ in range(46):
        far = rng.gamma(2.2, 0.011)
        turn = rng.uniform(math.pi * 1.02, math.pi * 1.98)
        x, y = rng.normal(0, 0.020) + far * math.cos(turn), front + 0.012 + far * math.sin(turn)
        size = 0.0005 + rng.gamma(1.6, 0.00042)
        shape = bmesh.new()
        bmesh.ops.create_icosphere(shape, subdivisions=1, radius=size)
        first = len(verts)
        for vert in shape.verts:
            push = rng.uniform(0.65, 1.25)
            place = vert.co * push
            verts.append((at.x + x + place.x, at.y + y + place.y, at.z + 0.0062 + place.z * 0.8))
        shape.verts.index_update()
        faces += [tuple(first + vert.index for vert in face.verts) for face in shape.faces]
        shape.free()
    mesh = bpy.data.meshes.new("crumbs")
    mesh.from_pydata(verts, [], faces)
    add("crumbs", smooth(mesh, 60), mats["crumb"])
