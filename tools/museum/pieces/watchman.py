"""The clockwork watchman who stands guard over the first message of Linux: a
king penguin of painted tin, as tall as a hand is long, with the coat, the cap
and the keys of a night guard, a lit lantern and a key in his back. He has been
wound up many times: his paint is gone wherever tin meets a finger.
"""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, emission, lamp, lathe, material, rod, smooth, text, tube

from pieces.parts import outline_plate, turned

SHOT = dict(
    cam=((0.095, -0.480, 1.020), (-0.008, 0.0, 0.946), 46),
    focus=(0.0, -0.022, 0.960),
    stop=16.0,
    torch=((-0.420, -0.640, 1.330), (0.000, 0.0, 0.960), 34, 34, 64),
    spill=0.14,
    moon=2.2,
    exposure=1.25,
    board=(0.030, 0.034, 0.040),
)

# His body from the lowest: how high, half as wide, half as deep and how far
# forward. The belly of who stands all night, and hardly any neck.
BODY = (
    (0.0105, 0.0236, 0.0212, 0.0000),
    (0.0240, 0.0282, 0.0256, 0.0010),
    (0.0480, 0.0300, 0.0276, 0.0026),
    (0.0760, 0.0282, 0.0258, 0.0024),
    (0.1000, 0.0236, 0.0216, 0.0014),
    (0.1180, 0.0186, 0.0176, 0.0008),
    (0.1250, 0.0172, 0.0166, 0.0008),
)
HEAD = (
    (0.0960, 0.0252, 0.0232, 0.0016),
    (0.1080, 0.0222, 0.0207, 0.0011),
    (0.1190, 0.0194, 0.0186, 0.0008),
    (0.1270, 0.0188, 0.0184, 0.0012),
    (0.1380, 0.0196, 0.0194, 0.0020),
    (0.1490, 0.0182, 0.0178, 0.0014),
    (0.1560, 0.0148, 0.0146, 0.0008),
)


def _tin(name, paint, wear):
    # A thin plate is all edge: there, only what is right by it counts.
    return surfaces.painted_metal(name, paint, wear, 0.18, 0.0004, told="worn")


def materials():
    paints = {
        "navy": ((0.018, 0.036, 0.098), 1.48),
        "red": ((0.360, 0.030, 0.018), 1.36),
        "white": ((0.640, 0.620, 0.560), 1.36),
        "black": ((0.0100, 0.0100, 0.0115), 1.44),
        "slate": ((0.042, 0.044, 0.050), 1.30),
        "ochre": ((0.660, 0.330, 0.040), 0.70),
        "coral": ((0.560, 0.150, 0.045), 0.60),
        # An edge rolled over a wire, which is where tin is always bare.
        "rolled navy": ((0.018, 0.036, 0.098), 2.15),
        "rolled black": ((0.0100, 0.0100, 0.0115), 2.15),
    }
    return {name: _tin(f"tin {name}", *how) for name, how in paints.items()} | {
        "brass": surfaces.brass("penguin brass", 0.18),
        "steel": surfaces.valve_metal("penguin steel", (0.50, 0.50, 0.50), 1.0, 0.24),
        "ink": material("penguin ink", (0.010, 0.010, 0.012), 0.25),
        "eye": material("penguin eye", (0.70, 0.67, 0.58), 0.20),
        "glass": surfaces.valve_glass("lantern glass", None, 0.25),
        "flame": emission("lantern flame", (1.0, 0.56, 0.18), 22.0),
        "leather": material("penguin leather", (0.085, 0.036, 0.016), 0.5),
    }


def build(at, size=1.0):
    """`at`, where he stands; `size`, against his 17 cm."""
    import bpy

    before = set(bpy.data.objects)
    foot = Vector(at)
    _watchman(materials(), foot)
    if size == 1.0:
        return
    for obj in set(bpy.data.objects) - before:
        obj.location = foot + (Vector(obj.location) - foot) * size
        if obj.type == "LIGHT":
            obj.data.energy *= size * size
        else:
            obj.scale = Vector(obj.scale) * size


# -- sheets bent round ----------------------------------------------------------


def _says(mesh, worn):
    """How near an edge each of its points is, from nought to one: where fingers
    took the paint."""
    mesh.attributes.new("worn", "FLOAT", "POINT").data.foreach_set("value", worn)
    return mesh


def _smoothed(levels, count):
    """More levels between those there are, on a curve through them."""
    padded = [levels[0], *levels, levels[-1]]
    spans, found = len(levels) - 1, []
    for k in range(count + 1):
        t = min(k / count * spans, spans - 1e-6)
        i, t = int(t), t - int(t)
        a, b, c, d = padded[i : i + 4]
        found.append(tuple(
            0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t**3)
            for p, q, r, s in zip(a, b, c, d)
        ))  # fmt: skip
    return found


class Skin:
    """What a list of levels says, at any height and any way round: nought is
    his front, and his left is over nought."""

    def __init__(self, foot, levels):
        self.foot, self.fine = foot, np.array(_smoothed(levels, 90))
        self.low, self.top = levels[0][0], levels[-1][0]

    def at(self, angle, up, off=0.0):
        wide, deep, ahead = (
            float(np.interp(up, self.fine[:, 0], self.fine[:, n])) for n in (1, 2, 3)
        )
        return self.foot + Vector(
            ((wide + off) * math.sin(angle), -(deep + off) * math.cos(angle) - ahead, up)
        )

    def out(self, angle, up):
        a, b = self.at(angle + 0.02, up), self.at(angle - 0.02, up)
        c, d = self.at(angle, up + 0.001), self.at(angle, up - 0.001)
        return (a - b).cross(c - d).normalized()

    def sheet(self, name, mat, sides, ends, off=0.0, rows=96, across=96):
        """Between the two angles `sides(share)` says at each height and the two
        heights `ends(angle)` says at each way round."""
        verts, faces, worn = [], [], []
        for k in range(rows + 1):
            share = k / rows
            left, right = sides(share)
            for j in range(across + 1):
                angle = left + (right - left) * j / across
                low, top = ends(angle)
                verts.append(self.at(angle, low + (top - low) * share, off))
                around = min(j, across - j) / across * abs(right - left) * 0.024
                away = min(around, share * (top - low), (1 - share) * (top - low))
                worn.append(math.exp(-away / 0.0030))
        for k in range(rows):
            for j in range(across):
                a, b = k * (across + 1) + j, (k + 1) * (across + 1) + j
                faces.append((a, a + 1, b + 1, b))
        return add(name, _says(smooth(_mesh(name, verts, faces), 50), worn), mat)


def _opens(share):
    """How far round, to each side, his coat lets his front be seen."""
    return math.radians(47 - 40 * max(share - 0.45, 0) ** 1.4 - 26 * max(0.30 - share, 0))


def _coat(mats, foot):
    """White in front, and over it a navy coat cut away like a tailcoat, with a
    rolled edge and two rows of buttons."""
    skin = Skin(foot, BODY)
    full = (skin.low, skin.top)
    skin.sheet("front", mats["white"], lambda t: (-_opens(t) - 0.12, _opens(t) + 0.12),
               lambda _a: full, -0.0006)  # fmt: skip
    skin.sheet("coat", mats["navy"], lambda t: (_opens(t), 2 * math.pi - _opens(t)), lambda _a: full,
               0.0004, 96, 200)  # fmt: skip
    tall = skin.top - skin.low
    for side in (-1, 1):
        edge = [skin.at(side * _opens(k / 24), skin.low + tall * k / 24, 0.0004) for k in range(22)]
        tube("coat edge", edge, 0.00075, mats["rolled navy"], 6)
        for k in range(4):
            up = 0.0440 + k * 0.0150
            angle = side * (_opens((up - skin.low) / tall) + 0.19)
            dome = [(0.0021, 0), (0.0020, 0.0008), (0.0011, 0.0014), (0.0, 0.0015)]
            lathe("button", dome, mats["brass"], skin.at(angle, up, 0.0003), turned(skin.out(angle, up)), 28)  # fmt: skip
    # What closes it under, and the hem.
    under = [skin.at(2 * math.pi * k / 72, skin.low) for k in range(72)]
    add("under", _mesh("under", under, [tuple(reversed(range(72)))]), mats["navy"])
    hem = [skin.at(2 * math.pi * k / 72, skin.low + 0.0006, 0.0003) for k in range(73)]
    tube("hem", hem, 0.0009, mats["rolled navy"], 3)
    # The tail, that a coat can't hide.
    tail = [
        (-0.0085, 0.0),
        (0.0085, 0.0),
        (0.0060, -0.0130),
        (0.0018, -0.0205),
        (-0.0018, -0.0205),
        (-0.0060, -0.0130),
    ]
    outline_plate("tail", tail, [], 0.0022, mats["navy"], foot + Vector((0, 0.0190, 0.0190)),
                  (math.radians(128), 0, 0), 0.0008)  # fmt: skip
    _belt(mats, skin)
    return skin


def _belt(mats, skin):
    up = 0.0330
    ring = [skin.at(2 * math.pi * k / 48, up, 0.0012) for k in range(49)]
    for off in (-0.0012, 0.0, 0.0012):
        tube("belt", [p + Vector((0, 0, off)) for p in ring], 0.0010, mats["leather"], 3)
    buckle = [(-0.0042, -0.0034), (0.0042, -0.0034), (0.0042, 0.0034), (-0.0042, 0.0034)]
    hole = [(-0.0026, -0.0019), (0.0026, -0.0019), (0.0026, 0.0019), (-0.0026, 0.0019)]
    outline_plate("buckle", buckle, [hole], 0.0010, mats["brass"], skin.at(0, up, 0.0020),
                  turned(skin.out(0, up)), 0.0003)  # fmt: skip


def _hood(mats, foot):
    """Black from the crown to the shoulders, with a point down his chest and
    another down his back: a sheet over the other, whose edge is seen. And at
    each side of the neck, the drop of ochre his kind has."""
    skin = Skin(foot, HEAD)

    def ends(angle):
        turn = math.atan2(math.sin(angle), math.cos(angle))
        front = math.exp(-((turn / 0.52) ** 2))
        behind = math.exp(-(((math.pi - abs(turn)) / 0.75) ** 2))
        return 0.1195 - 0.0070 * front - 0.0170 * behind, skin.top

    skin.sheet("hood", mats["black"], lambda _t: (-math.pi, math.pi), ends, 0.0010, 90, 220)
    edge = [
        skin.at(a, ends(a)[0], 0.0010) for a in (-math.pi + 2 * math.pi * k / 90 for k in range(91))
    ]
    tube("hood edge", edge, 0.0006, mats["rolled black"], 3)
    crown = [skin.at(2 * math.pi * k / 64, skin.top) for k in range(64)]
    add("crown", _mesh("crown", crown, [tuple(range(64))]), mats["black"])
    for side in (-1, 1):
        _drop(mats, skin, side)
    return skin


def _drop(mats, skin, side):
    """A comma of ochre, wide behind the cheek and thin on its way to the chest."""
    verts, faces, rows, across = [], [], 40, 12
    path = np.array(
        [(1.46, 0.1385), (1.34, 0.1310), (1.08, 0.1235), (0.74, 0.1165), (0.46, 0.1095)]
    )
    along = np.linspace(0, len(path) - 1, rows + 1)
    line = np.stack([np.interp(along, range(len(path)), path[:, n]) for n in (0, 1)], axis=1)
    for _round in range(6):
        line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
    for k, (angle, up) in enumerate(line):
        t = k / rows
        half = 0.0056 * math.sin(math.pi * min(t * 0.86 + 0.10, 1.0) ** 0.62) ** 0.8
        a, b = line[max(k - 1, 0)], line[min(k + 1, rows)]
        way = np.array([(b[0] - a[0]) * 0.020, b[1] - a[1]])
        way /= np.linalg.norm(way)
        for j in range(across + 1):
            s = (-1 + 2 * j / across) * half
            verts.append(skin.at(side * (angle - way[1] * s / 0.020), up + way[0] * s, 0.0013))
    for k in range(rows):
        for j in range(across):
            a, b = k * (across + 1) + j, (k + 1) * (across + 1) + j
            faces.append((a, b, b + 1, a + 1) if side > 0 else (a, a + 1, b + 1, b))
    # Printed on the tin, like his eyes.
    add("drop", smooth(_mesh("drop", verts, faces), 60), mats["ochre"])


# -- his face, his hands and his feet -------------------------------------------


def _eye(mats, skin, side):
    """Printed on the tin: a round, a black one and a glint, under a lid that
    has seen many nights."""
    r, angle, up = 0.0046, math.radians(38 * side), 0.1425
    way = skin.out(angle, up)
    level = Vector((0, 0, 1)).cross(way).normalized()
    basis = Matrix((level, way.cross(level), way)).transposed()
    rot, at = basis.to_euler(), skin.at(angle, up, 0.0010)
    lathe("eye ring", [(r * 1.18, 0.0), (r * 1.14, 0.0006), (r * 0.90, 0.0009)], mats["brass"], at, rot, 48)  # fmt: skip
    lathe("eye", [(r, 0.0004), (r * 0.94, 0.0008), (0.0, 0.0012)], mats["eye"], at, rot, 40)
    lathe("pupil", [(r * 0.55, 0.0), (r * 0.48, 0.0005), (0.0, 0.0007)], mats["ink"],
          at + basis @ Vector((-side * r * 0.10, -r * 0.08, 0.0010)), rot, 32)  # fmt: skip
    lathe("glint", [(r * 0.14, 0.0), (0.0, 0.0002)], mats["eye"],
          at + basis @ Vector((r * 0.10, r * 0.14, 0.0018)), rot, 16)  # fmt: skip
    half = [
        (r * 1.16 * math.cos(math.pi * k / 20), r * 1.16 * math.sin(math.pi * k / 20))
        for k in range(21)
    ]
    # Lower at its outer end: patient, and not cross.
    lids = (basis @ Matrix.Rotation(-side * 0.24, 3, "Z")).to_euler()
    outline_plate("lid", half, [], 0.0010, mats["slate"], at + basis @ Vector((0, r * 0.60, 0.0010)),
                  lids, 0.0003)  # fmt: skip


def _beak(mats, at, way, long, wide, tall):
    """Two leaves of tin, long and thin, that droop at the point: the upper one
    black, and the lower one with its stripe of coral."""
    rot = turned(way, "Y").to_matrix()
    for part, share, mat in ((1, 0.80, "black"), (-1, 1.15, "coral")):
        verts, faces, steps, rows = [], [], 16, 22
        for k in range(rows + 1):
            t = k / rows
            thin = (1 - t) ** 0.62 * (1 - 0.18 * math.sin(math.pi * t))
            for j in range(steps + 1):
                a = math.pi * j / steps
                verts.append(at + rot @ Vector((wide * thin * math.cos(a),
                                                part * tall * share * thin * math.sin(a) - tall * 0.95 * t**2.2,
                                                long * t * (1.0 if part > 0 else 0.95))))  # fmt: skip
        for k in range(rows):
            for j in range(steps):
                a, b = k * (steps + 1) + j, (k + 1) * (steps + 1) + j
                quad = (a, a + 1, b + 1, b)
                faces.append(quad if part > 0 else tuple(reversed(quad)))
        add("beak", smooth(_mesh("beak", verts, faces), 60), mats[mat])
    for part in (-1, 1):
        nostril = at + rot @ Vector((part * wide * 0.62, tall * 0.55, long * 0.20))
        rod(
            "nostril", 0.0005, 0.0030, nostril, mats["ink"], "Z", 0.0001, 10
        ).rotation_euler = turned(way)


def _flipper(mats, root, down, out, long, wide, thick, curl=0.10):
    """An arm of two pressed shells: as thick as a finger at the shoulder and
    sharp at its edges, navy outside and white inside. It gives its tip."""
    down, out = Vector(down).normalized(), Vector(out)
    out = (out - down * out.dot(down)).normalized()
    side = down.cross(out).normalized()
    rows, around = 54, 40
    verts, shells = [], ([], [])
    for k in range(rows + 1):
        t = k / rows
        # Round at the shoulder, widest a third of the way, and a blunt point.
        half = wide / 2 * min(1.0, (t / 0.13 + 0.02) ** 0.5) * (1 - max(t - 0.30, 0) ** 1.5 * 0.95)
        half *= math.sqrt(max(1 - max((t - 0.86) / 0.142, 0) ** 2, 0.0))
        deep = thick / 2 * min(1.0, (t / 0.12 + 0.02) ** 0.5) * (1 - 0.62 * t)
        deep *= math.sqrt(max(1 - max((t - 0.86) / 0.142, 0) ** 2, 0.0))
        # It bends at the elbow, out and a little forward.
        middle = root + down * long * (t - 0.08) + out * long * curl * (1.6 * t * t - 0.35 * t)
        middle += side * long * 0.05 * math.sin(math.pi * t)
        for j in range(around):
            a = 2 * math.pi * j / around
            c, s = math.cos(a), math.sin(a)
            # Fuller outside than inside, and thin where its two shells meet.
            swell = math.copysign(abs(s) ** 1.25, s) * (1.0 if s > 0 else 0.62)
            verts.append(middle + side * half * c + out * deep * swell)
    for k in range(rows):
        for j in range(around):
            n = (j + 1) % around
            a, b = k * around, (k + 1) * around
            shells[0 if j < around // 2 else 1].append((a + j, a + n, b + n, b + j))
    ends = (tuple(range(around)), tuple(range(rows * around, (rows + 1) * around)))
    shells[0].extend((tuple(reversed(ends[0])), ends[1]))
    for faces, mat, way in zip(shells, ("navy", "white"), (out, -out)):
        used = sorted({v for face in faces for v in face})
        new = {v: n for n, v in enumerate(used)}
        mesh = _mesh("flipper", [verts[v] for v in used], [tuple(new[v] for v in f) for f in faces])
        _outwards(mesh, way)
        # Bare by its seam and at its tip, which is what hits things.
        worn = [
            math.exp(-min(v % around % (around // 2), -v % around % (around // 2)) / 1.6)
            + max(v // around / rows - 0.90, 0) * 6
            for v in used
        ]
        add("flipper", _says(smooth(mesh, 60), [min(w, 1.0) for w in worn]), mats[mat])
    seam = [verts[k * around] for k in range(2, rows)]
    seam += [verts[k * around + around // 2] for k in range(rows - 1, 1, -1)]
    tube("flipper seam", seam, 0.00055, mats["rolled navy"], 2)
    rivet = [(0.0034, 0.0), (0.0032, 0.0010), (0.0016, 0.0019), (0.0, 0.0021)]
    lathe("rivet", rivet, mats["brass"], root + down * long * 0.04 + out * thick * 0.50, turned(out), 32)  # fmt: skip
    return root + down * long * 0.86 + out * long * curl * 0.80


def _outwards(mesh, way):
    """Its faces look along `way`: a sheet seen from behind is all edge to its
    paint."""
    middle = mesh.polygons[len(mesh.polygons) // 2 + 5]
    if middle.normal.dot(way) < 0:
        mesh.flip_normals()


def _foot(mats, at, turn):
    """Three toes and the web between them, of black tin, with their claws."""
    toes, outline = (-27, 0, 27), []
    for n, toe in enumerate(toes):
        a = math.radians(toe)
        for lean, reach in ((-9, 0.0205), (-4, 0.0232), (4, 0.0232), (9, 0.0205)):
            b = a + math.radians(lean)
            outline.append((reach * math.sin(b), -reach * math.cos(b)))
        if n < 2:
            b = math.radians(toe + 13.5)
            outline.append((0.0176 * math.sin(b), -0.0176 * math.cos(b)))
    outline = [(-0.0050, 0.0040), *outline, (0.0050, 0.0040)]
    outline_plate("foot", outline, [], 0.0036, mats["slate"], at, (0, 0, turn), 0.0014)
    around = Matrix.Rotation(turn, 3, "Z")
    for toe in toes:
        a = math.radians(toe)
        way = around @ Vector((math.sin(a), -math.cos(a), 0))
        ridge = [at + way * far + Vector((0, 0, up)) for far, up in
                 ((0.002, 0.0044), (0.010, 0.0042), (0.0180, 0.0036), (0.0215, 0.0026))]  # fmt: skip
        tube("toe", ridge, 0.0013, mats["slate"], 6)
        claw = [(0.0010, 0.0), (0.0007, 0.0016), (0.0, 0.0034)]
        lathe("claw", claw, mats["ink"], at + way * 0.0222 + Vector((0, 0, 0.0020)),
              turned(way + Vector((0, 0, -0.30))), 16)  # fmt: skip
    shin = [(0.0068, 0.0), (0.0062, 0.0040), (0.0070, 0.0090), (0.0, 0.0092)]
    lathe("shin", shin, mats["slate"], at + Vector((0, 0, 0.0030)), steps=40)


# -- what he carries ------------------------------------------------------------


def _cap(mats, foot):
    """A wide crown, a red band, a badge and a shining peak, worn low."""
    tilt = (math.radians(6), 0, 0)
    top = foot + Vector((0, -0.0006, 0.1520))
    crown = [
        (0.0166, 0.0),
        (0.0172, 0.0050),
        (0.0226, 0.0096),
        (0.0236, 0.0110),
        (0.0228, 0.0124),
        (0.0130, 0.0142),
        (0.0, 0.0147),
    ]
    lathe("cap", crown, mats["navy"], top, tilt, 120)
    piping = [(0.0234, 0.0104), (0.0241, 0.0107), (0.0241, 0.0113), (0.0234, 0.0117)]
    lathe("cap piping", piping, mats["red"], top, tilt, 96)
    band = [(0.0168, 0.0002), (0.0177, 0.0004), (0.0179, 0.0044), (0.0173, 0.0048)]
    lathe("cap band", band, mats["red"], top, tilt, 96)
    verts, faces, across, deep, r, long = [], [], 40, 10, 0.0170, 0.0120
    lean = math.tan(math.radians(22))
    for k in range(deep + 1):
        t = k / deep
        for j in range(across + 1):
            a = math.radians(-64 + 128 * j / across)
            reach = r + long * t * math.cos(a * 0.92) ** 0.6
            drop = -long * t * lean * (0.4 + 0.6 * t)
            verts.append(top + Vector((reach * math.sin(a), -reach * math.cos(a), 0.0008 + drop)))
    for k in range(deep):
        for j in range(across):
            a, b = k * (across + 1) + j, (k + 1) * (across + 1) + j
            faces.append((a, b, b + 1, a + 1))
    peak = add("peak", smooth(_mesh("peak", verts, faces), 60), mats["black"])
    solid = peak.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness, solid.offset = 0.0010, 0.0
    rim = [verts[deep * (across + 1) + j] for j in range(across + 1)]
    tube("peak rim", rim, 0.00065, mats["brass"], 4)
    badge = top + Vector((0, -0.0190, 0.0072))
    lathe("badge", [(0.0038, 0), (0.0036, 0.0008), (0.0, 0.0011)], mats["brass"], badge,
          turned((0, -1, 0.42)), 36)  # fmt: skip
    text("S", "S", 0.0056, mats["ink"], badge + Vector((0, -0.0011, 0.0004)), (math.radians(68), 0, 0),
         0.0001)  # fmt: skip


def _winder(mats, at, way, size=1.0, spin=0.5):
    """The key in his back: a stem and two round wings."""
    way = Vector(way).normalized()
    rot = turned(way).to_matrix() @ Matrix.Rotation(spin, 3, "Z")
    lathe("socket", [(0.0052 * size, 0.0), (0.0052 * size, 0.0010), (0.0036 * size, 0.0020), (0.0, 0.0022)],
          mats["brass"], at, turned(way), 40)  # fmt: skip
    stem = rod("stem", 0.0019 * size, 0.0170 * size, at + way * 0.0085 * size, mats["brass"], "Z", 0.0003, 24)  # fmt: skip
    stem.rotation_euler = turned(way)
    r, off = 0.0078 * size, 0.0083 * size
    outline = []
    for side in (1, -1):
        for k in range(25):
            a = math.radians(-138 + 276 * k / 24)
            outline.append((side * (off + r * math.cos(a)), side * r * math.sin(a)))
    holes = [(off, 0.0, r * 0.52), (-off, 0.0, r * 0.52)]
    stand = rot @ Matrix.Rotation(math.pi / 2, 3, "X")
    place = at + way * 0.0230 * size + rot @ Vector((0, 0.0011 * size, 0))
    outline_plate("winder", outline, holes, 0.0022 * size, mats["brass"], place, stand.to_euler(), 0.0005)  # fmt: skip


def _keys(mats, at, r=0.0085, face=(0, -1, 0)):
    """A ring and three keys of different sizes, one over another."""
    basis = turned(face).to_matrix()

    def on(px, py, pz=0.0):
        return at + basis @ Vector((px, py, pz))

    ring = [
        on(r * math.cos(2 * math.pi * k / 24), -r + r * math.sin(2 * math.pi * k / 24))
        for k in range(25)
    ]
    tube("key ring", ring, 0.00055, mats["steel"], 4)
    for k, (lean, long, mat) in enumerate(
        ((-20, 0.0165, "brass"), (4, 0.0185, "steel"), (27, 0.0145, "brass"))
    ):
        a = math.radians(lean)
        root = (r * math.sin(a) * 0.9, -r - r * math.cos(a) * 0.9)
        turn = basis @ Matrix.Rotation(a, 3, "Z")
        w = 0.0011
        blade = [(-w, 0.0), (-w, -long), (w, -long), (w, -long + 0.0008), (w + 0.0034, -long + 0.0008),
                 (w + 0.0034, -long + 0.0022), (w + 0.0016, -long + 0.0022), (w + 0.0016, -long + 0.0034),
                 (w + 0.0030, -long + 0.0034), (w + 0.0030, -long + 0.0050), (w, -long + 0.0050), (w, 0.0)]  # fmt: skip
        place = on(*root, 0.0006 + k * 0.0011)
        outline_plate("key", blade, [], 0.0010, mats[mat], place, turn.to_euler(), 0.0002)
        bow = [
            (0.0040 * math.cos(2 * math.pi * j / 32), 0.0040 * math.sin(2 * math.pi * j / 32))
            for j in range(32)
        ]
        hole = [(0, 0, 0.0021)]
        outline_plate("bow", bow, hole, 0.0011, mats[mat], place, turn.to_euler(), 0.0002)


def _lantern(mats, hook, tall=0.0400):
    """Of brass, round, lit, and hanging straight down from `hook`."""
    top, r = hook - Vector((0, 0, 0.0130)), tall * 0.27
    bail = [top + Vector((-r * 0.95, 0, -0.0030)), top + Vector((-r * 0.85, 0, 0.0060)), hook,
            top + Vector((r * 0.85, 0, 0.0060)), top + Vector((r * 0.95, 0, -0.0030))]  # fmt: skip
    tube("bail", bail, 0.00055, mats["steel"], 12)
    low = top - Vector((0, 0, tall))
    foot = [(0.0, 0.0), (r * 1.10, 0.0), (r * 1.16, 0.0008), (r * 1.16, tall * 0.10), (r * 0.86, tall * 0.17),
            (0.0, tall * 0.18)]  # fmt: skip
    lathe("lantern foot", foot, mats["brass"], low, steps=64)
    cap = [(r * 0.70, 0.0), (r * 1.10, 0.0), (r * 1.08, tall * 0.03), (r * 0.60, tall * 0.13), (r * 0.52, tall * 0.21),
           (r * 0.30, tall * 0.25), (0.0, tall * 0.26)]  # fmt: skip
    lathe("lantern cap", cap, mats["brass"], low + Vector((0, 0, tall * 0.74)), steps=64)
    glass = [(r * 0.72, 0.0), (r * 0.98, tall * 0.16), (r * 1.00, tall * 0.30), (r * 0.80, tall * 0.50),
             (r * 0.70, tall * 0.60)]  # fmt: skip
    lathe("lantern glass", glass, mats["glass"], low + Vector((0, 0, tall * 0.155)), steps=64)
    for k in range(4):
        a = math.pi / 4 + math.pi / 2 * k
        off = Vector((r * 1.10 * math.cos(a), r * 1.10 * math.sin(a), tall * 0.44))
        rod("lantern wire", 0.00042, tall * 0.64, low + off, mats["steel"], "Z", 0.0001, 10)
    middle = low + Vector((0, 0, tall * 0.26))
    flame = [(0.0, 0.0), (0.0016, 0.0012), (0.0020, 0.0032), (0.0012, 0.0070), (0.0, 0.0104)]
    lathe("flame", flame, mats["flame"], middle, steps=24)
    lamp("POINT", "lantern light", 0.110, (1.0, 0.56, 0.22), middle + Vector((0, 0, 0.0050)),
         shadow_soft_size=0.0030)  # fmt: skip


def _watchman(mats, foot):
    skin = _coat(mats, foot)
    hood = _hood(mats, foot)
    for side in (-1, 1):
        _eye(mats, hood, side)
        _foot(mats, foot + Vector((side * 0.0128, -0.0040, 0.0002)), side * 0.20)
    _beak(mats, hood.at(0, 0.1345, -0.0006), (0, -1, 0.10), 0.0340, 0.0046, 0.0036)
    _cap(mats, foot)
    # One hand holds the light up before him, and the other rests by his keys.
    hand = _flipper(mats, foot + Vector((-0.0232, -0.0020, 0.1015)), (-0.60, -0.62, -0.50),
                    (-0.62, 0.35, 0.62), 0.0600, 0.0205, 0.0078)  # fmt: skip
    ring = [hand + Vector((0.0030 * math.cos(a), 0, 0.0030 * math.sin(a) - 0.0022))
            for a in (2 * math.pi * k / 20 for k in range(21))]  # fmt: skip
    tube("hand ring", ring, 0.0006, mats["steel"], 3)
    _lantern(mats, hand + Vector((0, 0, -0.0050)))
    _flipper(mats, foot + Vector((0.0236, 0.0000, 0.1015)), (0.34, -0.06, -1.0), (1.0, -0.16, 0.30),
             0.0660, 0.0215, 0.0080, 0.12)  # fmt: skip
    _keys(mats, skin.at(0.62, 0.0345, 0.0024), 0.0055, (0.55, -1, 0))
    _winder(mats, skin.at(math.pi, 0.0680, 0.0004), (0, 1, 0.02), 1.25)
