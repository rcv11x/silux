"""The guard's chair, pushed back as he got up, with his jacket on it: navy wool,
brass buttons and his number.

The jacket is hung and left to fall: Blender works out how the cloth folds, in a
scene of its own, the same way every time. What is sewn on it (the collar, the
pockets, the buttons) goes where the cloth ended up.
"""

import math

import bpy
import numpy as np
import surfaces
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from shapes import _mesh, add, box, lathe, material, rod, rod_profile, smooth, text, tube

from pieces.parts import outline_plate, rounded, screw, swept, turned

SEAT = 0.455
# The rail its back ends in: half as wide as it is, how high its middle gets, how
# much lower its ends are, and how far behind the middle of the seat.
RAIL, TOP, DROP, BEHIND, BENT = 0.212, 0.880, 0.020, 0.236, 0.034


def rail(x):
    """How far behind and how high the top of the back is, across."""
    share = np.clip(np.abs(np.asarray(x, dtype=float)) / RAIL, 0, 1.15) ** 2
    return BEHIND - BENT * share, TOP - DROP * share


def materials():
    return {
        "wood": surfaces.varnished_wood("chair wood", 0.46, 0.16),
        "steel": surfaces.valve_metal("chair steel", (0.44, 0.43, 0.41), 1.0, 0.34),
        "dark": material("chair dark", (0.012, 0.012, 0.012), 0.55),
        # Navy that has been through many winters, or no light would find it. The stove and the
        # lamp are orange, and what red there is in a blue comes back violet: hardly any.
        "cloth": _wool("jacket navy", (0.0062, 0.0250, 0.0560)),
        "patch": _wool("jacket elbow", (0.0420, 0.0400, 0.0250)),
        "lining": material("jacket lining", (0.0240, 0.0330, 0.0310), 0.42),
        "brass": surfaces.brass("jacket brass", 0.05),
        "mark": material("jacket mark", (0.016, 0.013, 0.010), 0.55),
        "thread": material("jacket thread", (0.060, 0.105, 0.150), 0.85),
        "pen": material("jacket pen", (0.012, 0.030, 0.026), 0.18),
    }


def _wool(name, tone):
    """Serge: a slanting twill, with the nap gone shiny where it rubs."""
    g = surfaces.Graph(name)
    twill = g.noise(0.0012, 2.0, 0.5, g.moved((1.0, 1.0, 0.35), turn=(0.6, 0.5, 0.0)))
    cloud = g.noise(0.060, 4.0)
    colour = g.blend(twill, tuple(c * 0.75 for c in tone), tuple(c * 1.35 for c in tone))
    colour = g.blend(g.times(cloud, 0.30), colour, tuple(c * 1.7 for c in tone))
    # Of the cloth's own, and little: a pale one would take all of its colour away.
    fluff = g.times(g.specks(hairs=False), 0.05)
    colour = g.blend(fluff, colour, tuple(0.02 + c * 2.2 for c in tone))
    shader = g.principled(
        base_color=colour,
        roughness=0.88,
        normal=g.bump(twill, 0.00012),
        sheen_weight=0.30,
        sheen_tint=tuple(min(c * 9, 1.0) for c in tone),
        specular_ior_level=0.15,
    )
    return g.done(shader)


def build(at):
    """`at`, on the floor under the middle of its seat. It looks to -Y."""
    mats, at = materials(), Vector(at)
    _legs(mats, at)
    _seat(mats, at)
    _back(mats, at)
    _jacket(mats, at)


# -- the chair ----------------------------------------------------------------


def _legs(mats, at):
    """Four feet on casters, and the screw it goes up and down by."""
    wood, steel = mats["wood"], mats["steel"]
    for k in range(4):
        a = math.radians(38 + 90 * k)
        way = Vector((math.cos(a), math.sin(a), 0))
        turn = Matrix.Rotation(a - math.pi / 2, 3, "Z")
        # Its outline, out from the hub and down to the caster.
        outer = [(0.030, 0.158), (0.100, 0.150), (0.190, 0.118), (0.262, 0.078), (0.276, 0.072)]
        inner = [(0.276, 0.050), (0.255, 0.050), (0.180, 0.082), (0.100, 0.106), (0.030, 0.104)]
        outline = [*outer, *inner]
        foot = outline_plate("chair leg", outline, [], 0.036, wood, (0, 0, 0), (0, 0, 0), 0.0050)
        # From lying flat to standing up along its own way.
        stand = turn @ Matrix.Rotation(math.pi / 2, 3, "Z") @ Matrix.Rotation(math.pi / 2, 3, "X")
        foot.rotation_euler = stand.to_euler()
        foot.location = at + stand @ Vector((0, 0, -0.018))
        tip = at + way * 0.262
        rod("caster pin", 0.0055, 0.022, tip + Vector((0, 0, 0.047)), steel, "Z", 0.0010, 20)
        aside = turn @ Matrix.Rotation(0.5 + k * 1.3, 3, "Z")
        axle = tip + aside @ Vector((0, 0.012, 0)) + Vector((0, 0, 0.019))
        for side in (-1, 1):
            wheel = [(0.0188, -0.0065), (0.0190, -0.0050), (0.0190, 0.0050), (0.0188, 0.0065), (0.0110, 0.0070),
                     (0, 0.0070)]  # fmt: skip
            if side < 0:
                wheel = [(0, -0.0070), (0.0110, -0.0070), (0.0188, -0.0065)]
            rot = (aside @ Matrix.Rotation(math.pi / 2, 3, "Y")).to_euler()
            lathe("caster", wheel, mats["dark"], axle, rot, 40)
            cheek = axle + aside @ Vector((side * 0.0098, 0, 0.004))
            box("caster fork", (0.0018, 0.016, 0.026), cheek, steel, 0.0006, aside.to_euler())
        over = tip + aside @ Vector((0, 0.008, 0)) + Vector((0, 0, 0.0400))
        box("caster fork", (0.0216, 0.024, 0.0020), over, steel, 0.0006, aside.to_euler())
    hub = [(0, 0.092), (0.030, 0.092), (0.040, 0.098), (0.044, 0.108), (0.044, 0.158), (0.040, 0.168),
           (0.030, 0.174), (0.024, 0.186), (0.022, 0.196), (0, 0.196)]  # fmt: skip
    lathe("chair hub", hub, wood, at, steps=64)
    thread, high = [(0.0125, 0.190)], 0.192
    while high < 0.396:
        thread += [
            (0.0125, high),
            (0.0142, high + 0.0012),
            (0.0142, high + 0.0020),
            (0.0125, high + 0.0032),
        ]
        high += 0.0046
    lathe("chair screw", thread, steel, at, steps=40)
    collar = [
        (0.0145, 0.232),
        (0.0260, 0.232),
        (0.0275, 0.236),
        (0.0275, 0.250),
        (0.0260, 0.254),
        (0.0145, 0.254),
    ]
    lathe("chair collar", collar, steel, at, steps=48)
    # What carries the seat: a socket and a cross of iron.
    lathe("chair socket", [(0.016, 0.372), (0.030, 0.372), (0.034, 0.378), (0.040, 0.408), (0.040, 0.414)], steel, at,
          steps=48)  # fmt: skip
    for turn in (0.7, 0.7 + math.pi / 2):
        box(
            "chair iron",
            (0.300, 0.030, 0.0060),
            at + Vector((0, 0, 0.4090)),
            steel,
            0.0014,
            (0, 0, turn),
        )


def _seat(mats, at):
    """Shaped by hand: hollow where one sits, and rounded before the knees."""
    rows, columns = 60, 84
    across, along = 0.222, 0.212
    verts, faces = [], []

    def outline(a):
        """A rectangle that forgot its corners, narrower behind."""
        c, s = math.cos(a), math.sin(a)
        r = (abs(c) ** 3.4 + abs(s) ** 3.4) ** (-1 / 3.4)
        return across * r * c * (1 - 0.07 * max(s * r, 0)), along * r * s

    def high(px, py):
        hollow = 0.0135 * math.exp(
            -(((abs(px) - 0.088) / 0.075) ** 2) - ((py - 0.035) / 0.115) ** 2
        )
        ridge = 0.0035 * math.exp(-((px / 0.022) ** 2)) * max(0.0, -(py + 0.02) / 0.2)
        return SEAT - hollow + ridge - 0.10 * max(-(py + 0.150), 0) ** 1.35

    edge = 0.0110
    for j in range(rows + 1):
        # The middle of the top, out to its rim, round it, and back below.
        share = j / rows
        for k in range(columns):
            px, py = outline(2 * math.pi * k / columns)
            if share <= 0.6:
                out = (share / 0.6) ** 0.8 * (1 - edge / across)
                verts.append((px * out, py * out, high(px * out, py * out)))
            elif share <= 0.8:
                bend = (share - 0.6) / 0.2 * math.pi
                out = 1 - edge / across + edge / across * math.sin(bend)
                rim = high(px * (1 - edge / across), py * (1 - edge / across))
                verts.append((px * out, py * out, rim - 0.017 + 0.017 * math.cos(bend)))
            else:
                out = (1 - (share - 0.8) / 0.2) * (1 - edge / across)
                verts.append((px * out, py * out, SEAT - 0.0400 - 0.002 * (1 - out)))
    for j in range(rows):
        for k in range(columns):
            n = (k + 1) % columns
            faces.append(
                (j * columns + k, (j + 1) * columns + k, (j + 1) * columns + n, j * columns + n)
            )
    mesh = _mesh("chair seat", verts, faces)
    add("chair seat", smooth(mesh, 60), mats["wood"], at)


def _back(mats, at):
    """Two posts, five laths and a bent rail, all leaning a little."""
    wood = mats["wood"]
    for side in (-1, 1):
        foot = Vector((side * 0.178, 0.176, SEAT - 0.020))
        y, z = rail(0.196)
        head = Vector((side * 0.196, y, z - 0.040))
        way = head - foot
        post = [(0, 0), (0.0120, 0), (0.0135, 0.004), (0.0165, way.length * 0.30), (0.0150, way.length * 0.70),
                (0.0125, way.length), (0, way.length)]  # fmt: skip
        lathe("chair post", post, wood, at + foot, turned(way), 32)
    for k in range(5):
        px = (k - 2) * 0.064
        y, z = rail(px * 1.06)
        foot, head = (
            Vector((px, 0.180 - 0.10 * px**2, SEAT - 0.010)),
            Vector((px * 1.06, y, z - 0.070)),
        )
        way = head - foot
        turn = way.to_track_quat("Z", "Y").to_matrix() @ Matrix.Rotation(-px * 0.7, 3, "Z")
        box("chair lath", (0.034, 0.0095, way.length), at + foot, wood, 0.0030, turn.to_euler())
    # The rail: a section carried along its bend.
    tall, thick = 0.082, 0.0215
    section = [(px, py - tall / 2) for px, py in rounded(thick, tall, 0.0085, 5)]
    line = []
    for px in np.linspace(-RAIL, RAIL, 41):
        y, z = rail(px)
        line.append(at + Vector((px, float(y), float(z))))
    swept("chair rail", section, line, wood)
    for side in (-1, 1):
        y, z = rail(0.190)
        head = at + Vector((side * 0.190, float(y) - thick / 2 - 0.0002, float(z) - 0.045))
        screw(mats["steel"], head, 0.0042, (0, -1, 0), 0.9 * side)


# -- the jacket ---------------------------------------------------------------

LONG, ARM, HALF = 0.600, 0.570, 0.228
# As it falls and as it is seen, its body has these points down and across, and each
# sleeve, down and around: less than a finger apart, for a fold of thick wool to be round.
# Its pockets, its seams and its buttons are told by them.
FALLING, SLEEVE = (75, 131), (63, 44)
(ROWS, COLUMNS), (SLEEVE_ROWS, ROUND) = FALLING, SLEEVE
FALLS = 70


def _pattern():
    """The jacket before it falls: its body, from one front edge round the back
    to the other, and its two sleeves. Each point as it is cut, and as it is hung,
    with the fronts over the seat; the faces; and how firmly each point is held."""
    cut, hung, faces, held = [], [], [], []
    (rows, columns), (sleeve_rows, around) = FALLING, SLEEVE
    # How far down the fronts meet the seat.
    seat = TOP - SEAT - 0.030
    for j in range(rows):
        down = LONG * j / (rows - 1)
        # The fronts part at the neck, and nearly meet at the first button.
        gap = 0.010 + 0.070 * max(0.0, 1 - down / 0.190) ** 0.9
        half = HALF + 0.030 * (down / LONG) - 0.013 * max(1 - down / 0.050, 0.0)
        for k in range(columns):
            share = k / (columns - 1)
            # A quarter for each front and half for the back.
            if share < 0.25:
                x, front = -gap - (half - gap) * (share / 0.25), True
            elif share <= 0.75:
                x, front = -half + 2 * half * (share - 0.25) / 0.5, False
            else:
                x, front = half - (half - gap) * ((share - 0.75) / 0.25), True
            y, z = (float(v) for v in rail(x * RAIL / HALF * 0.98))
            off = 0.0240 * min(1.0, math.sqrt(down / 0.022)) + 0.010 * (down / LONG)
            # Round at its sides, and not a fold.
            side = max(0.0, abs(x) / half - 0.90) / 0.10
            off *= math.sqrt(max(1 - side**2, 0.0)) if down > 0.02 else 1.0
            plain = (x, y + (-off if front else off), z + 0.0060 - down)
            cut.append(plain)
            held.append(1.0 if j == 0 else 0.0)
            if front:
                # The chair's back leans, and what is past the seat lies on it,
                # but at the sides, where it hangs beside it.
                lean, past = 0.062 * min(down, seat) / 0.42, max(down - seat, 0.0)
                over = min(max((0.232 - abs(x)) / 0.050, 0.0), 1.0)
                ahead = y - off - lean - 0.006
                plain = (x, ahead - past * over, z + 0.0060 - down + past * over)
            hung.append(plain)
    for j in range(rows - 1):
        for k in range(columns - 1):
            a = j * columns + k
            faces.append((a, a + 1, a + columns + 1, a + columns))
    for side in (-1, 1):
        first = len(cut)
        y, z = (float(v) for v in rail(RAIL * 1.03))
        for j in range(sleeve_rows):
            down = j / (sleeve_rows - 1)
            # Sewn flat to the shoulder, and round from there on.
            open_ = math.sin(min(down / 0.13, 1) * math.pi / 2)
            deep = 0.036 + (0.044 - 0.024 * down) * open_
            thick = 0.004 + (0.032 - 0.008 * down) * open_
            out = 0.006 + 0.044 * open_
            for k in range(around):
                a = 2 * math.pi * k / around
                across, along = math.cos(a), math.sin(a)
                # The top of it is set in the shoulder: higher in the middle.
                low = ARM * down + 0.085 * along**2 * (1 - down) ** 4
                low += 0.012 * (1 - across) * (1 - down) ** 6
                # Its seam goes round the side, onto the back and the front.
                onto = 0.052 * along**2 * (1 - open_)
                spot = (
                    side * (HALF - 0.018 + out + thick * across - onto),
                    y - 0.004 - 0.020 * down + deep * along,
                    z - low,
                )
                cut.append(spot)
                hung.append(spot)
                held.append(1.0 if j == 0 else 0.0)
        for j in range(sleeve_rows - 1):
            for k in range(around):
                n = (k + 1) % around
                a, b = first + j * around, first + (j + 1) * around
                face = (a + k, a + n, b + n, b + k)
                faces.append(face if side < 0 else face[::-1])
    return cut, hung, faces, held


def _pressed(grid, closed=False, turns=3):
    """What the threads are too few to say is evened out, and as big as it was: each point
    goes a little towards the ones beside it, and then nearly as much back (Taubin, 1995)."""
    for much in (0.42, -0.44) * turns:
        ends = np.concatenate([2 * grid[:1] - grid[1:2], grid, 2 * grid[-1:] - grid[-2:-1]])
        mean = ends[:-2] + ends[2:]
        if closed:
            mean = mean + np.roll(grid, 1, 1) + np.roll(grid, -1, 1)
        else:
            ends = np.concatenate([2 * grid[:, :1] - grid[:, 1:2], grid, 2 * grid[:, -1:] - grid[:, -2:-1]], 1)  # fmt: skip
            mean = mean + ends[:, :-2] + ends[:, 2:]
        grid = grid + much * (mean / 4 - grid)
    return grid


def _clear(body):
    """Out of the wood: cloth that is pressed on it goes in a little."""
    x, y, z = (body[:, :, n] for n in range(3))
    behind, high = rail(x)
    down = np.clip((high - z) / 0.42, 0.0, 1.0)
    middle = behind + (0.180 - 0.10 * x**2 - behind) * down
    half = np.where(down < 0.18, 0.0125, 0.0180) + 0.0045
    share = np.arange(body.shape[1]) / (body.shape[1] - 1)
    front = (share < 0.25) | (share > 0.75)
    # How far it is over the wood, and at the least a hair: little by little, that a fold cut
    # flat where it touches is seen as what it is.
    soft, over = 0.0045, np.where(front, middle - half - y, y - middle - half)
    over = 0.5 * (over + np.sqrt(over**2 + soft**2))
    kept = np.where(front, middle - half - over, middle + half + over)
    # Not where it goes over the top, nor past its sides or on the seat.
    beside = (np.abs(x) < RAIL + 0.004) & (high - z > 0.016) & (z > SEAT + 0.010)
    made = body.copy()
    made[:, :, 1] = np.where(beside, kept, y)
    return made


def _fallen():
    """Where the jacket ends once it has fallen: the points of its body and those
    of each sleeve, down and across."""
    cut, hung, faces, held = _pattern()
    scene = bpy.data.scenes.new("hanging")
    made = []

    def put(name, mesh):
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        made.append(obj)
        return obj

    # The back of the chair and its seat, as plain as cloth needs them.
    verts, solid = [], []
    across = np.linspace(-RAIL, RAIL, 25)
    for px in across:
        y, z = (float(v) for v in rail(px))
        # Under the rail it leans, down to where the laths go in the seat.
        foot = 0.180 - 0.10 * px**2
        around = (
            (foot - 0.015, -0.42), (foot + 0.015, -0.42), (y + 0.015, -0.084), (y + 0.0125, -0.004),
            (y + 0.005, 0.0), (y - 0.005, 0.0), (y - 0.0125, -0.004), (y - 0.015, -0.084),
        )  # fmt: skip
        verts += [(px, py, z + up) for py, up in around]
    for k in range(len(across) - 1):
        for n in range(8):
            m = (n + 1) % 8
            solid.append((k * 8 + m, (k + 1) * 8 + m, (k + 1) * 8 + n, k * 8 + n))
    solid += [tuple(reversed(range(8))), tuple(range(len(verts) - 8, len(verts)))]
    boxes = [put("back", _mesh("back", verts, solid))]
    seat = [
        (sx * 0.215, sy * 0.205, z)
        for z in (SEAT - 0.04, SEAT)
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))
    ]
    sides = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    boxes.append(put("seat", _mesh("seat", seat, sides)))
    for each in boxes:
        each.modifiers.new("Collision", "COLLISION")
        each.collision.thickness_outer, each.collision.cloth_friction = 0.0060, 12.0

    coat = put("coat", _mesh("coat", hung, faces))
    coat.shape_key_add(name="hung")
    pattern = coat.shape_key_add(name="cut")
    pattern.data.foreach_set("co", np.array(cut, dtype=np.float32).ravel())
    # Only for how long each thread is, and not where it starts.
    pattern.value = 0.0
    group = coat.vertex_groups.new(name="held")
    for n, much in enumerate(held):
        if much:
            group.add([n], much, "REPLACE")
    cloth = coat.modifiers.new("Cloth", "CLOTH")
    how, against = cloth.settings, cloth.collision_settings
    how.rest_shape_key = pattern
    how.quality, how.mass, how.air_damping = 12, 0.32, 2.5
    how.tension_stiffness = how.compression_stiffness = 22.0
    # Wool with its lining: it bends, and doesn't crease.
    how.shear_stiffness, how.bending_stiffness = 8.0, 6.5
    how.tension_damping = how.compression_damping = 12.0
    how.bending_damping = 2.0
    # There is more cloth than room for it: that is what folds are.
    how.shrink_min = -0.030
    how.vertex_group_mass = "held"
    against.collision_quality, against.distance_min = 2, 0.0040
    against.use_self_collision, against.self_distance_min = True, 0.0050
    cloth.point_cache.frame_start, cloth.point_cache.frame_end = 1, FALLS
    scene.frame_start, scene.frame_end = 1, FALLS
    for frame in range(1, FALLS + 1):
        scene.frame_set(frame)
    layer = scene.view_layers[0]
    layer.update()
    found = coat.evaluated_get(layer.depsgraph).to_mesh()
    ended = np.empty(len(found.vertices) * 3, dtype=np.float32)
    found.vertices.foreach_get("co", ended)
    for obj in made:
        bpy.data.objects.remove(obj)
    bpy.data.scenes.remove(scene)
    ended = ended.reshape(-1, 3)
    of_body, of_sleeve = FALLING[0] * FALLING[1], SLEEVE[0] * SLEEVE[1]
    found = [_clear(_pressed(ended[:of_body].reshape(*FALLING, 3)))]
    for side in range(2):
        first = of_body + side * of_sleeve
        sleeve = _pressed(ended[first : first + of_sleeve].reshape(*SLEEVE, 3), True)
        found.append(_sewn(found[0], sleeve))
    return found


def _sewn(body, sleeve):
    """A sleeve as it is sewn: its end lies on the jacket all round the armhole,
    and what faces the body goes under its cloth. As it falls, each goes its own
    way, and one sees between them."""
    high, wide = body.shape[:2]
    faces = [
        (j * wide + k, j * wide + k + 1, (j + 1) * wide + k + 1, (j + 1) * wide + k)
        for j in range(high - 1)
        for k in range(wide - 1)
    ]
    tree = BVHTree.FromPolygons(body.reshape(-1, 3).tolist(), faces)
    made, rows = sleeve.copy(), 26

    def eased(t):
        t = min(max(t, 0.0), 1.0)
        return t * t * (3 - 2 * t)

    for j in range(rows):
        for k in range(sleeve.shape[1]):
            inner = (1 - math.cos(2 * math.pi * k / sleeve.shape[1])) / 2
            seam = 1 - eased((j - 1) / 8)
            under = eased((inner - 0.42) / 0.30) * (1 - eased((j - 10) / (rows - 11)))
            much = max(seam, under)
            if much <= 0:
                continue
            where, way, _face, _far = tree.find_nearest(sleeve[j, k].tolist())
            off = 0.0012 * (1 - under) - 0.0070 * under
            target = np.array(where) + np.array(way) * off
            made[j, k] = sleeve[j, k] * (1 - much) + target * much
    for _round in range(4):
        # Where one turns into the other, as round as cloth is.
        near = (np.roll(made, 1, axis=1) + np.roll(made, -1, axis=1))[1:rows]
        made[1:rows] = 0.5 * made[1:rows] + 0.125 * (near + made[: rows - 1] + made[2 : rows + 1])
    return made


def _jacket(mats, at):
    parts = _fallen()
    faces, first = [], 0
    for n, part in enumerate(parts):
        high, wide = part.shape[:2]
        for j in range(high - 1):
            for k in range(wide if n else wide - 1):
                a, b = first + j * wide, first + (j + 1) * wide
                face = (a + k, a + (k + 1) % wide, b + (k + 1) % wide, b + k)
                faces.append(face if n < 2 else face[::-1])
        first += high * wide
    points = np.concatenate([part.reshape(-1, 3) for part in parts])
    points = points + np.array(at, dtype=np.float32)
    mesh = _mesh("jacket", points.tolist(), faces)
    coat = add("jacket", smooth(mesh, 75), mats["cloth"])
    mesh.materials.append(mats["lining"])
    thick = coat.modifiers.new("Solidify", "SOLIDIFY")
    thick.thickness, thick.offset, thick.material_offset = 0.0024, -1.0, 1
    normals = np.empty(len(points) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("normal", normals)
    normals = normals.reshape(-1, 3)
    body = points[: ROWS * COLUMNS].reshape(ROWS, COLUMNS, 3)
    facing = normals[: ROWS * COLUMNS].reshape(ROWS, COLUMNS, 3)

    def patch(name, rows, columns, off, mat, thick=0.0022):
        """Another piece of the cloth, sewn over that part of it."""
        there = body[np.ix_(rows, columns)] + facing[np.ix_(rows, columns)] * off
        high, wide = there.shape[:2]
        square = [
            (j * wide + k, j * wide + k + 1, (j + 1) * wide + k + 1, (j + 1) * wide + k)
            for j in range(high - 1)
            for k in range(wide - 1)
        ]
        made = add(name, smooth(_mesh(name, there.reshape(-1, 3).tolist(), square), 75), mats[mat])
        solid = made.modifiers.new("Solidify", "SOLIDIFY")
        solid.thickness, solid.offset = thick, 1.0
        return made

    def button(row, column, size=0.0095):
        place, way = Vector(body[row, column]), Vector(facing[row, column]).normalized()
        dome = [(size, 0.0026), (size * 1.04, 0.0036), (size * 0.98, 0.0046), (size * 0.80, 0.0056),
                (size * 0.40, 0.0064), (0, 0.0066)]  # fmt: skip
        lathe("button", dome, mats["brass"], place, turned(way), 40)

    quarter = COLUMNS // 4
    # Pocket flaps, one on each front, and a small one over the heart.
    for low, high in ((8, 24), (COLUMNS - 25, COLUMNS - 9)):
        patch("pocket", range(46, 52), range(low, high), 0.0006, "cloth", 0.0030)
        button(50, (low + high) // 2, 0.0062)
    patch("pocket", range(22, 26), range(10, 22), 0.0006, "cloth", 0.0028)
    # The buttons down one front, and the holes nobody has used since he got up.
    for row in (24, 36, 48, 60):
        button(row, 3)
    # His number, on the other side.
    row, column = 21, COLUMNS - 17
    place, way = Vector(body[row, column]), Vector(facing[row, column]).normalized()
    up = Vector(body[row - 3, column] - body[row + 3, column]).normalized()
    right = up.cross(way).normalized()
    turn = Matrix((right, way.cross(right).normalized(), way)).transposed()
    rot = turn.to_euler()
    outline_plate(
        "badge",
        rounded(0.046, 0.026, 0.0125, 8),
        [],
        0.0016,
        mats["brass"],
        place + way * 0.0030,
        rot,
        0.0005,
    )
    number = text("badge word", "47", 0.0180, mats["mark"], place + way * 0.0048, rot, 0.0004)
    number.data.resolution_u, number.data.extrude = 4, 0.0
    _pen(mats, body, facing)
    _stitched(mats, body, facing)
    for side in (-1, 1):
        _strap(mats, body, facing, side, quarter)
    _collar(mats, body, facing)
    _cuffs(mats, points, normals)
    _elbows(mats, points, normals)


def _pen(mats, body, facing):
    """The one he does the crossword with, clipped to the pocket over the heart."""
    place, way = Vector(body[22, 13]), Vector(facing[22, 13]).normalized()
    up = Vector(body[18, 13] - body[24, 13]).normalized()
    middle = place + way * 0.0052 + up * 0.008
    lathe("pen cap", rod_profile(0.0046, 0.046, 0.0012), mats["pen"], middle, turned(up), 24)
    ring = rod_profile(0.0049, 0.0022, 0.0003)
    lathe("pen ring", ring, mats["brass"], middle - up * 0.004, turned(up), 24)
    aside = up.cross(way).normalized()
    turn = Matrix((aside, way.cross(aside).normalized(), way)).transposed().to_euler()
    box("pen clip", (0.0022, 0.031, 0.0010), middle + way * 0.0050 - up * 0.001, mats["brass"], 0.0003, turn)  # fmt: skip


def _stitches(mats, line, ways, off=0.0009):
    """A seam along `line`: each stitch four millimetres long, and then a gap."""
    line, ways = np.asarray(line, dtype=float), np.asarray(ways, dtype=float)
    far = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])

    def there(along):
        spot = Vector([float(np.interp(along, far, line[:, k])) for k in range(3)])
        way = Vector([float(np.interp(along, far, ways[:, k])) for k in range(3)]).normalized()
        return spot + way * off

    for k in range(int(far[-1] / 0.0056)):
        start = k * 0.0056
        ends = [there(start), there(start + 0.0020), there(start + 0.0040)]
        tube("stitch", ends, 0.00032, mats["thread"], 1)


def _stitched(mats, body, facing):
    """What holds it together: down the edge of each front, round its hem, and on the flaps
    of its pockets."""
    for k in (1, COLUMNS - 2):
        _stitches(mats, body[26 : ROWS - 2, k], facing[26 : ROWS - 2, k])
    _stitches(mats, body[ROWS - 4, 1 : COLUMNS - 1], facing[ROWS - 4, 1 : COLUMNS - 1])
    for low, high, top, foot, off in (
        (8, 24, 46, 51, 0.0042),
        (COLUMNS - 25, COLUMNS - 9, 46, 51, 0.0042),
        (10, 22, 22, 25, 0.0040),
    ):
        _stitches(mats, body[top, low : high - 1], facing[top, low : high - 1], off)
        _stitches(mats, body[foot, low : high - 1], facing[foot, low : high - 1], off)


def _strap(mats, body, facing, side, quarter):
    """The strap on a shoulder, over the seam where front, back and sleeve meet: to a point
    towards the neck, where its button is."""
    middle = float(body[0, :, 0].mean())
    fronts = range(quarter + 1) if side < 0 else range(COLUMNS - quarter - 1, COLUMNS)
    backs = range(quarter, COLUMNS // 2) if side < 0 else range(COLUMNS // 2, COLUMNS - quarter)

    def on(row, columns, x):
        """The cloth of that row where it is that far across, and which way it looks."""
        order = sorted(columns, key=lambda k: body[row, k, 0])
        across = body[row, order, 0]
        return [
            np.array([np.interp(x, across, what[row, order, k]) for k in range(3)])
            for what in (body, facing)
        ]

    reach, long, verts = 3, 15, []
    for x in np.linspace(0.226, 0.108, long):
        x = middle + side * x
        ridge = (on(0, fronts, x)[0] + on(0, backs, x)[0]) / 2 + (0, 0, 0.0048)
        # Its end, to a point.
        wide = min(1.0, 0.12 + (abs(x - middle) - 0.108) / 0.018)
        for s in range(-reach, reach + 1):
            spot, way = on(abs(s), fronts if s < 0 else backs, x)
            spot = ridge if s == 0 else spot + way * 0.0046
            verts.append(tuple(ridge * (1 - wide) + spot * wide))
    each = 2 * reach + 1
    faces = []
    for j in range(long - 1):
        for k in range(each - 1):
            a = j * each + k
            face = (a, a + 1, a + each + 1, a + each)
            faces.append(face if side < 0 else face[::-1])
    made = add("strap", smooth(_mesh("strap", verts, faces), 75), mats["cloth"])
    solid = made.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness, solid.offset = 0.0026, 0.0
    grid = np.array(verts).reshape(long, each, 3)
    for k in (1, each - 2):
        _stitches(mats, grid[: long - 3, k], np.tile((0.0, 0.0, 1.0), (long - 3, 1)), 0.0016)
    dome = [(0.0068, 0.0010), (0.0070, 0.0020), (0.0056, 0.0034), (0.0028, 0.0041), (0, 0.0043)]
    lathe("button", dome, mats["brass"], Vector(grid[long - 4, reach]), turned(Vector((0, 0, 1))), 36)  # fmt: skip


def _elbows(mats, points, normals):
    """A patch on each, sewn by hand: the wool goes there before anywhere else."""
    first = ROWS * COLUMNS
    for side in range(2):
        start = first + side * SLEEVE_ROWS * ROUND
        ring = points[start : start + SLEEVE_ROWS * ROUND].reshape(SLEEVE_ROWS, ROUND, 3)
        ways = normals[start : start + SLEEVE_ROWS * ROUND].reshape(SLEEVE_ROWS, ROUND, 3)

        def on(row, k, ring=ring, ways=ways):
            low, before = int(row), int(math.floor(k))
            a, b = row - low, k - before
            found = []
            for what in (ring, ways):
                rows = [what[low + j, before % ROUND] * (1 - b) + what[low + j, (before + 1) % ROUND] * b for j in (0, 1)]  # fmt: skip
                found.append(rows[0] * (1 - a) + rows[1] * a)
            return found

        turns, rounds, verts, faces = 32, 6, [], []
        for j in range(rounds + 1):
            for k in range(turns):
                a, r = 2 * math.pi * k / turns, j / rounds
                spot, way = on(33 + 7.0 * r * math.sin(a), 8 + 5.2 * r * math.cos(a))
                verts.append(tuple(spot + way * 0.0012))
        for j in range(rounds):
            for k in range(turns):
                a, b = j * turns + k, j * turns + (k + 1) % turns
                face = (a, b, b + turns, a + turns)
                faces.append(face if side == 0 else face[::-1])
        made = add("elbow", smooth(_mesh("elbow", verts, faces), 75), mats["patch"])
        solid = made.modifiers.new("Solidify", "SOLIDIFY")
        solid.thickness, solid.offset = 0.0014, 1.0
        edge = [on(33 + 6.4 * math.sin(a), 8 + 4.7 * math.cos(a)) for a in np.linspace(0, 2 * math.pi, 49)]  # fmt: skip
        _stitches(mats, [spot for spot, _way in edge], [way for _spot, way in edge], 0.0030)


def _collar(mats, body, facing):
    """A band that stands round the neck and falls over itself, and the lapels
    that go on from it, folded back over the fronts."""
    neck = [k for k in range(COLUMNS) if abs(body[0, k, 0] - body[0, :, 0].mean()) < 0.098]
    behind = [k for k in neck if COLUMNS * 0.25 < k < COLUMNS * 0.75]
    line = body[0, behind]
    middle, half = line[:, 0].mean(), np.ptp(line[:, 0]) / 2
    rows, points = 17, []
    for j in range(rows):
        share = j / (rows - 1)
        ring = []
        for column, (x, y, z) in zip(behind, line):
            a = (x - middle) / half
            # Up a little, over, and down behind: less of it towards its ends,
            # which go forward to meet the lapels. No two spots fell the same.
            wave = 0.0022 * math.sin(a * 5.1 + 0.8) + 0.0015 * math.sin(a * 11.0)
            stand = 0.019 * (1 - 0.75 * abs(a) ** 3)
            up = stand * math.sin(min(share / 0.42, 1) * math.pi / 2)
            over = max(share - 0.42, 0) / 0.58
            down = (0.056 - 0.016 * a * a) * over**1.15
            bow = 0.0065 * math.sin(min(share / 0.42, 1) * math.pi / 2) + 0.0125 * over**0.6
            wide = 1 + 0.10 * over
            spot = np.array([middle + (x - middle) * wide, y + 0.002 + bow - 0.014 * abs(a) ** 3 * (1 - over),
                             z + up - down + 0.5 * wave * share])  # fmt: skip
            # What falls lies on the back of the jacket.
            row = max(down - 0.010, 0.0) / LONG * (ROWS - 1)
            low = int(row)
            lies = body[low, column] * (1 - row + low) + body[low + 1, column] * (row - low)
            spot[1] = max(spot[1], lies[1] + 0.0065 + 0.6 * wave) if over else spot[1]
            ring.append(tuple(spot))
        points.append(ring)
    grid = np.array(points)
    wide = grid.shape[1]
    square = [
        (j * wide + k, (j + 1) * wide + k, (j + 1) * wide + k + 1, j * wide + k + 1)
        for j in range(rows - 1)
        for k in range(wide - 1)
    ]
    made = add(
        "collar", smooth(_mesh("collar", grid.reshape(-1, 3).tolist(), square), 75), mats["cloth"]
    )
    solid = made.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness, solid.offset = 0.0034, 1.0
    # A lapel on each side: from the edge of the front outwards, and to a point.
    for side in (0, 1):
        verts, faces, steps, tall = [], [], 10, 25
        for j in range(tall):
            share = j / (tall - 1)
            reach = (
                15.0 * (1 - share) ** 0.75 if share > 0.12 else 15.0 * (0.62 + 0.36 * share / 0.12)
            )
            for n in range(steps):
                spot = reach * n / (steps - 1)
                low = int(spot)
                b = spot - low
                a0, a1 = (low, low + 1) if side == 0 else (COLUMNS - 1 - low, COLUMNS - 2 - low)
                place = body[j, a0] * (1 - b) + body[j, a1] * b
                way = facing[j, a0] * (1 - b) + facing[j, a1] * b
                lift = 0.0030 + 0.0045 * math.sin(math.pi * n / (steps - 1)) ** 0.7 * (1 - share)
                verts.append(tuple(place + way * lift))
        for j in range(tall - 1):
            for n in range(steps - 1):
                a = j * steps + n
                face = (a, a + 1, a + steps + 1, a + steps)
                faces.append(face if side == 0 else face[::-1])
        made = add("lapel", smooth(_mesh("lapel", verts, faces), 75), mats["cloth"])
        solid = made.modifiers.new("Solidify", "SOLIDIFY")
        solid.thickness, solid.offset = 0.0026, 1.0


def _cuffs(mats, points, normals):
    """A turned-back end to each sleeve, with two small buttons."""
    first = ROWS * COLUMNS
    for side in range(2):
        start = first + side * SLEEVE_ROWS * ROUND
        ring = points[start : start + SLEEVE_ROWS * ROUND].reshape(SLEEVE_ROWS, ROUND, 3)
        ways = normals[start : start + SLEEVE_ROWS * ROUND].reshape(SLEEVE_ROWS, ROUND, 3)
        rows = range(SLEEVE_ROWS - 9, SLEEVE_ROWS)
        there = ring[rows] + ways[rows] * 0.0008
        faces = []
        for j in range(len(rows) - 1):
            for k in range(ROUND):
                n = (k + 1) % ROUND
                face = (j * ROUND + k, j * ROUND + n, (j + 1) * ROUND + n, (j + 1) * ROUND + k)
                faces.append(face if side == 0 else face[::-1])
        made = add(
            "cuff", smooth(_mesh("cuff", there.reshape(-1, 3).tolist(), faces), 75), mats["cloth"]
        )
        solid = made.modifiers.new("Solidify", "SOLIDIFY")
        solid.thickness, solid.offset = 0.0026, 1.0
        for row in (SLEEVE_ROWS - 7, SLEEVE_ROWS - 4):
            k = ROUND // 4 + 2
            dome = [(0.0062, 0.0030), (0.0064, 0.0040), (0.0050, 0.0050), (0, 0.0056)]
            lathe(
                "button",
                dome,
                mats["brass"],
                Vector(ring[row, k]),
                turned(Vector(ways[row, k])),
                32,
            )
