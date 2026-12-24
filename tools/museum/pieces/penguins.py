"""Three sketches of the clockwork penguin that will watch over the first message
of Linux, for the author to choose: the night watchman, the railwayman and the
folded one. All three are of tin, as tall as a hand is long, narrow and on
their feet, with a cap, a ring of keys, a lit lantern and a key in their back.
"""

import math

import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, emission, lamp, lathe, material, rod, smooth, text, tube

from pieces.parts import Facing, outline_plate, turned

SHOT = dict(
    cam=((0.020, -0.640, 1.060), (0.000, 0.0, 0.950), 50),
    focus=(0.0, -0.030, 0.965),
    stop=13.0,
    torch=((-0.420, -0.640, 1.330), (0.000, 0.0, 0.960), 34, 34, 64),
    spill=0.14,
    moon=2.2,
    exposure=1.25,
    board=(0.030, 0.034, 0.040),
)


def _tin(name, paint, wear=0.55, reach=0.0030):
    return surfaces.painted_metal(name, paint, wear=wear, dust=0.18, reach=reach)


def materials():
    paints = {
        "navy": ((0.020, 0.040, 0.105), 1.02),
        "green": ((0.022, 0.085, 0.052), 1.02),
        "slate": ((0.046, 0.054, 0.066), 1.02),
        "red": ((0.360, 0.030, 0.018), 0.90),
        "cream": ((0.580, 0.510, 0.375), 0.94),
        "white": ((0.640, 0.630, 0.590), 0.92),
        "black": ((0.014, 0.014, 0.016), 0.98),
        "beak": ((0.500, 0.225, 0.045), 0.50),
        "ochre": ((0.580, 0.340, 0.070), 0.50),
    }
    found = {name: _tin(f"tin {name}", *how) for name, how in paints.items()}
    # A thin plate is all edge: there, only what is right by it counts.
    found |= {f"thin {name}": _tin(f"thin {name}", *how, 0.0004) for name, how in paints.items()}
    return found | {
        "brass": surfaces.brass("penguin brass", 0.18),
        "steel": surfaces.valve_metal("penguin steel", (0.50, 0.50, 0.50), 1.0, 0.24),
        "ink": material("penguin ink", (0.010, 0.010, 0.012), 0.25),
        "eye": material("penguin eye", (0.70, 0.69, 0.64), 0.20),
        "glass": surfaces.valve_glass("lantern glass", None, 0.25),
        "flame": emission("lantern flame", (1.0, 0.56, 0.18), 22.0),
        "leather": material("penguin leather", (0.085, 0.036, 0.016), 0.5),
    }


def build(at):
    mats = materials()
    x, y, z = at
    for off, angle, one in ((-0.155, 14, _watchman), (0.0, 0, _railwayman), (0.155, -13, _folded)):
        foot = Vector((x + off, y, z))
        with Facing(foot, math.radians(angle)):
            one(mats, foot)


# -- what all of them have ----------------------------------------------------


def _body(name, foot, levels, front, back, patch, power=2.0, turn=None):
    """A sheet bent round: `levels` go from the lowest, (height, half its width,
    half its depth, how far forward), and `patch` says how many degrees of its
    front, to each side, have the other paint at a share of its height."""
    ahead, behind = 28, 52
    verts, faces = [], ([], [])
    basis = turn or Matrix.Identity(3)
    fine = _smoothed(levels, 60)
    for k, (up, wide, deep, forward) in enumerate(fine):
        half = math.radians(patch(k / (len(fine) - 1)))
        angles = [-half + 2 * half * j / ahead for j in range(ahead)]
        angles += [half + (2 * math.pi - 2 * half) * j / behind for j in range(behind)]
        for a in angles:
            s, c = math.sin(a), math.cos(a)
            px = math.copysign(abs(s) ** (2 / power), s) * wide
            py = -math.copysign(abs(c) ** (2 / power), c) * deep - forward
            verts.append(foot + basis @ Vector((px, py, up)))
    count = ahead + behind
    for k in range(len(fine) - 1):
        for j in range(count):
            n = (j + 1) % count
            face = (k * count + j, k * count + n, (k + 1) * count + n, (k + 1) * count + j)
            faces[0 if j < ahead else 1].append(face)
    for part, mat in zip(faces, (front, back)):
        used = sorted({v for face in part for v in face})
        new = {v: n for n, v in enumerate(used)}
        mesh = _mesh(name, [verts[v] for v in used], [tuple(new[v] for v in f) for f in part])
        add(name, smooth(mesh, 50), mat)
    low, top = fine[0], fine[-1]
    for (up, wide, deep, forward), way in ((low, -1), (top, 1)):
        ring = []
        for j in range(64):
            a = 2 * math.pi * j / 64
            s, c = math.sin(a), math.cos(a)
            ring.append(foot + basis @ Vector((math.copysign(abs(s) ** (2 / power), s) * wide,
                                               -math.copysign(abs(c) ** (2 / power), c) * deep - forward, up)))  # fmt: skip
        order = tuple(range(64)) if way < 0 else tuple(reversed(range(64)))
        add("end", _mesh("end", ring, [order]), back)
    return fine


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


def _eye(mats, at, way, r=0.0042, lid=None):
    """Printed on the tin: a white round, a black one and a glint."""
    rot = turned(way)
    lathe("eye", [(r, 0.0), (r * 0.94, 0.0004), (0.0, 0.0007)], mats["eye"], at, rot, 40)
    basis = rot.to_matrix()
    lathe("pupil", [(r * 0.56, 0.0), (r * 0.50, 0.0004), (0.0, 0.0006)], mats["ink"],
          at + basis @ Vector((0, 0, 0.00065)), rot, 32)  # fmt: skip
    lathe("glint", [(r * 0.15, 0.0), (0.0, 0.0002)], mats["eye"],
          at + basis @ Vector((r * 0.18, r * 0.20, 0.0013)), rot, 16)  # fmt: skip
    if lid:
        half = [
            (r * 1.12 * math.cos(math.pi * k / 16), r * 1.12 * math.sin(math.pi * k / 16))
            for k in range(17)
        ]
        outline_plate(
            "lid",
            half,
            [],
            0.0009,
            mats[lid],
            at + basis @ Vector((0, r * 0.10, 0.0006)),
            rot,
            0.0002,
        )


def _beak(mats, at, way, long, wide, tall, mat="beak"):
    """Two leaves of tin, folded and joined at the point."""
    rot = turned(way, "Y").to_matrix()
    for part, share in ((1, 1.0), (-1, 0.72)):
        verts, faces, steps, rows = [], [], 14, 12
        for k in range(rows + 1):
            t = k / rows
            thin = (1 - t) ** 0.72
            for j in range(steps + 1):
                a = math.pi * j / steps
                verts.append(at + rot @ Vector((wide * thin * math.cos(a),
                                                part * tall * share * thin * math.sin(a) - tall * 0.55 * t * t,
                                                long * t * (1.0 if part > 0 else 0.93))))  # fmt: skip
        for k in range(rows):
            for j in range(steps):
                a, b = k * (steps + 1) + j, (k + 1) * (steps + 1) + j
                quad = (a, a + 1, b + 1, b)
                faces.append(quad if part > 0 else tuple(reversed(quad)))
        add("beak", smooth(_mesh("beak", verts, faces), 60), mats[mat])


def _wing(mats, root, down, out, long, wide, mat, bend=0.10, tip=0.35):
    """A flipper: one plate, a little hollow, hung from a rivet. `down`, the way
    it hangs, and `out`, the way its face looks."""
    down, out = Vector(down).normalized(), Vector(out).normalized()
    side = down.cross(out).normalized()
    verts, faces, rows, across = [], [], 26, 10
    for k in range(rows + 1):
        t = k / rows
        half = (
            wide
            / 2
            * (math.sin(math.pi * min(t * 1.10 + 0.16, 1.0) ** 0.75) ** 0.62 * (1 - tip * t) + 0.02)
        )
        for j in range(across + 1):
            s = -1 + 2 * j / across
            hollow = bend * wide * (1 - s * s) + long * 0.10 * t * t
            verts.append(root + down * long * (t - 0.10) + side * s * half + out * hollow)
    for k in range(rows):
        for j in range(across):
            a, b = k * (across + 1) + j, (k + 1) * (across + 1) + j
            faces.append((a, b, b + 1, a + 1))
    made = add("wing", smooth(_mesh("wing", verts, faces), 70), mats[f"thin {mat}"])
    solid = made.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness, solid.offset = 0.0009, 0.0
    lathe("rivet", [(0.0026, 0.0), (0.0024, 0.0009), (0.0012, 0.0016), (0.0, 0.0018)], mats["brass"],
          root + out * bend * wide * 1.05, turned(out), 28)  # fmt: skip
    return root + down * long * 0.88 + out * long * 0.08


def _winder(mats, at, way, size=1.0, spin=0.5):
    """The key in its back: a stem and two round wings."""
    way = Vector(way).normalized()
    rot = turned(way).to_matrix() @ Matrix.Rotation(spin, 3, "Z")
    lathe("socket", [(0.0052 * size, 0.0), (0.0052 * size, 0.0010), (0.0036 * size, 0.0020), (0.0, 0.0022)],
          mats["brass"], at, turned(way), 40)  # fmt: skip
    rod(
        "stem",
        0.0019 * size,
        0.0170 * size,
        at + way * 0.0085 * size,
        mats["brass"],
        "Z",
        0.0003,
        24,
    ).rotation_euler = turned(way)
    r, off = 0.0078 * size, 0.0083 * size
    outline = []
    for side in (1, -1):
        for k in range(25):
            a = math.radians(-138 + 276 * k / 24)
            outline.append((side * (off + r * math.cos(a)), side * r * math.sin(a)))
    holes = [(off, 0.0, r * 0.52), (-off, 0.0, r * 0.52)]
    stand = rot @ Matrix.Rotation(math.pi / 2, 3, "X")
    outline_plate("winder", outline, holes, 0.0022 * size, mats["brass"], at + way * 0.0230 * size + rot @ Vector((0, 0.0011 * size, 0)),
                  stand.to_euler(), 0.0005)  # fmt: skip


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
        ((-20, 0.0225, "brass"), (4, 0.0260, "steel"), (27, 0.0200, "brass"))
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
        outline_plate(
            "bow", bow, [(0, 0, 0.0021)], 0.0011, mats[mat], place, turn.to_euler(), 0.0002
        )


def _lantern(mats, hook, kind, tall=0.0340):
    """Lit, hanging from `hook`: a round one, a square one or a small one with
    its lens."""
    top = hook - Vector((0, 0, 0.0130))
    r = tall * 0.27
    bail = [top + Vector((-r * 0.95, 0, -0.0030)), top + Vector((-r * 0.85, 0, 0.0060)), hook,
            top + Vector((r * 0.85, 0, 0.0060)), top + Vector((r * 0.95, 0, -0.0030))]  # fmt: skip
    tube("bail", bail, 0.00050, mats["steel"], 12)
    low = top - Vector((0, 0, tall))
    paint = {"round": "brass", "square": "black", "folded": "red"}[kind]
    if kind == "square":
        s = tall * 0.46
        box("lantern foot", (s, s, tall * 0.14), low, mats[paint], 0.0006)
        box(
            "lantern top",
            (s, s, tall * 0.12),
            low + Vector((0, 0, tall * 0.74)),
            mats[paint],
            0.0006,
        )
        lathe("chimney", [(s * 0.40, 0.0), (s * 0.34, tall * 0.08), (s * 0.18, tall * 0.13), (0, tall * 0.14)],
              mats[paint], low + Vector((0, 0, tall * 0.85)), steps=48)  # fmt: skip
        for px in (-1, 1):
            for py in (-1, 1):
                box("lantern post", (0.0013, 0.0013, tall * 0.62),
                    low + Vector((px * (s / 2 - 0.0008), py * (s / 2 - 0.0008), tall * 0.13)), mats[paint], 0.0002)  # fmt: skip
        for px, py in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            size = (0.0003, s - 0.0026, tall * 0.60) if px else (s - 0.0026, 0.0003, tall * 0.60)
            box(
                "lantern pane",
                size,
                low + Vector((px * (s / 2 - 0.0008), py * (s / 2 - 0.0008), tall * 0.14)),
                mats["glass"],
                0.0,
            )
    else:
        foot = [
            (0.0, 0.0),
            (r * 1.10, 0.0),
            (r * 1.16, 0.0008),
            (r * 1.16, tall * 0.10),
            (r * 0.86, tall * 0.17),
            (0.0, tall * 0.18),
        ]
        lathe("lantern foot", foot, mats[paint], low, steps=56)
        cap = [(r * 0.70, 0.0), (r * 1.10, 0.0), (r * 1.08, tall * 0.03), (r * 0.60, tall * 0.13), (r * 0.52, tall * 0.21),
               (r * 0.30, tall * 0.25), (0.0, tall * 0.26)]  # fmt: skip
        lathe("lantern cap", cap, mats[paint], low + Vector((0, 0, tall * 0.74)), steps=56)
        glass = [
            (r * 0.72, 0.0),
            (r * 0.98, tall * 0.16),
            (r * 1.00, tall * 0.30),
            (r * 0.80, tall * 0.50),
            (r * 0.70, tall * 0.60),
        ]
        lathe("lantern glass", glass, mats["glass"], low + Vector((0, 0, tall * 0.155)), steps=56)
        for k in range(4):
            a = math.pi / 4 + math.pi / 2 * k
            off = Vector((r * 1.10 * math.cos(a), r * 1.10 * math.sin(a), 0))
            rod(
                "lantern wire",
                0.00036,
                tall * 0.64,
                low + off + Vector((0, 0, tall * 0.44)),
                mats["steel"],
                "Z",
                0.0001,
                10,
            )
    flame = [(0.0, 0.0), (0.0014, 0.0012), (0.0017, 0.0030), (0.0010, 0.0064), (0.0, 0.0092)]
    middle = low + Vector((0, 0, tall * 0.26))
    lathe("flame", flame, mats["flame"], middle, steps=20)
    lamp(
        "POINT",
        "lantern light",
        0.055,
        (1.0, 0.60, 0.26),
        middle + Vector((0, 0, 0.0050)),
        shadow_soft_size=0.0025,
    )


def _seam(mats, points, mat):
    """Where two sheets meet, with the tabs that go through and are bent."""
    tube("seam", points, 0.00055, mats[f"thin {mat}"], 6)
    for k in range(1, len(points) - 1):
        a, b = points[k - 1], points[k + 1]
        way = (Vector(b) - Vector(a)).normalized()
        box("tab", (0.0011, 0.0024, 0.0042), Vector(points[k]) - way * 0.0021, mats["steel"], 0.0003,
            way.to_track_quat("Z", "Y").to_euler())  # fmt: skip


# -- one: the night watchman --------------------------------------------------


def _watchman(mats, foot):
    """Tall as a bottle, in a long navy coat with two rows of buttons, a flat
    cap and boots."""
    levels = [(0.0120, 0.0245, 0.0215, 0.0), (0.0300, 0.0272, 0.0238, 0.0), (0.0620, 0.0262, 0.0228, 0.0),
              (0.0950, 0.0226, 0.0198, 0.0), (0.1150, 0.0180, 0.0160, 0.0), (0.1235, 0.0150, 0.0140, 0.0005)]  # fmt: skip
    # The coat opens from the neck down over a cream front.
    _body(
        "coat",
        foot,
        levels,
        mats["cream"],
        mats["navy"],
        lambda t: 5 + 33 * max(t - 0.38, 0) ** 0.8,
        2.15,
    )
    head = [(0.1235, 0.0150, 0.0140, 0.0005), (0.1290, 0.0172, 0.0166, 0.0012), (0.1400, 0.0184, 0.0180, 0.0018),
            (0.1500, 0.0170, 0.0166, 0.0014), (0.1560, 0.0142, 0.0140, 0.0008)]  # fmt: skip
    _body("head", foot, head, mats["white"], mats["black"], lambda t: 62 - 20 * abs(t - 0.4), 2.0)
    for side in (-1, 1):
        a = math.radians(30 * side)
        way = Vector((math.sin(a), -math.cos(a), 0.05))
        _eye(
            mats,
            foot + Vector((0.0176 * math.sin(a), -0.0018 - 0.0174 * math.cos(a), 0.1448)),
            way,
            0.0038,
            "black",
        )
    _beak(mats, foot + Vector((0, -0.0180, 0.1370)), (0, -1, -0.10), 0.0250, 0.0046, 0.0034)
    # A cap with a wide crown, a band, a badge and a shining peak.
    crown = [
        (0.0146, 0.0),
        (0.0152, 0.0050),
        (0.0212, 0.0098),
        (0.0220, 0.0112),
        (0.0212, 0.0126),
        (0.0120, 0.0140),
        (0.0, 0.0144),
    ]
    tilt = (math.radians(7), 0, 0)
    top = foot + Vector((0, -0.0006, 0.1552))
    lathe("cap", crown, mats["navy"], top, tilt, 96)
    lathe(
        "cap band",
        [(0.0148, 0.0002), (0.0156, 0.0004), (0.0158, 0.0044), (0.0152, 0.0048)],
        mats["red"],
        top,
        tilt,
        96,
    )
    _peak(mats, top + Vector((0, 0, 0.0008)), 0.0152, 0.0120, "black", 24)
    lathe("badge", [(0.0034, 0), (0.0032, 0.0007), (0.0, 0.0010)], mats["brass"], top + Vector((0, -0.0174, 0.0072)),
          turned((0, -1, 0.35)), 32)  # fmt: skip
    text(
        "S",
        "S",
        0.0050,
        mats["ink"],
        top + Vector((0, -0.0185, 0.0076)),
        (math.radians(71), 0, 0),
        0.0001,
    )
    for k in range(4):
        for side in (-1, 1):
            up = 0.0420 + k * 0.0170
            wide = 0.0272 - max(up - 0.05, 0) * 0.080
            a = math.radians(side * (22 + k * 3.6))
            place = foot + Vector((wide * math.sin(a) * 0.98, -wide * 0.885 * math.cos(a), up))
            lathe("button", [(0.0019, 0), (0.0018, 0.0007), (0.0, 0.0011)], mats["brass"], place,
                  turned((math.sin(a), -math.cos(a), 0)), 24)  # fmt: skip
    belt = [foot + Vector((0.0272 * math.sin(a), -0.0238 * math.cos(a), 0.0360))
            for a in (2 * math.pi * k / 40 for k in range(41))]  # fmt: skip
    tube("belt", belt, 0.0013, mats["leather"], 3)
    hand = _wing(
        mats,
        foot + Vector((-0.0215, -0.0040, 0.1060)),
        (-0.62, -0.62, -0.50),
        (-0.75, 0.45, 0.35),
        0.0560,
        0.0190,
        "navy",
    )
    _lantern(mats, hand + Vector((0, 0, -0.0010)), "round", 0.0380)
    _wing(
        mats,
        foot + Vector((0.0215, -0.0020, 0.1060)),
        (0.22, -0.10, -1.0),
        (1.0, -0.10, 0.10),
        0.0620,
        0.0190,
        "navy",
    )
    _keys(mats, foot + Vector((0.0125, -0.0248, 0.0360)), 0.0070, (0.35, -1, 0))
    for side in (-1, 1):
        boot = [(-0.0075, 0.0105), (0.0075, 0.0105), (0.0086, -0.0060), (0.0080, -0.0170), (0.0040, -0.0215), (-0.0040, -0.0215),
                (-0.0080, -0.0170), (-0.0086, -0.0060)]  # fmt: skip
        outline_plate(
            "boot",
            boot,
            [],
            0.0085,
            mats["black"],
            foot + Vector((side * 0.0118, -0.0030, 0.0022)),
            (0, 0, side * 0.12),
            0.0026,
        )
        outline_plate("sole", [(px * 1.06, py * 1.04) for px, py in boot], [], 0.0022, mats["leather"],
                      foot + Vector((side * 0.0118, -0.0030, 0.0002)), (0, 0, side * 0.12), 0.0004)  # fmt: skip
    _winder(mats, foot + Vector((0, 0.0226, 0.0700)), (0, 1, 0.02), 1.15)


def _peak(mats, at, r, long, mat, drop):
    """A cap's peak: part of a cone, forward and down."""
    verts, faces, across, deep = [], [], 28, 6
    lean = math.tan(math.radians(drop))
    for k in range(deep + 1):
        t = k / deep
        for j in range(across + 1):
            a = math.radians(-66 + 132 * j / across)
            reach = r + long * t * math.cos(a * 0.92) ** 0.6
            verts.append(
                at
                + Vector(
                    (reach * math.sin(a), -reach * math.cos(a), -long * t * lean * (0.4 + 0.6 * t))
                )
            )
    for k in range(deep):
        for j in range(across):
            a, b = k * (across + 1) + j, (k + 1) * (across + 1) + j
            faces.append((a, b, b + 1, a + 1))
    made = add("peak", smooth(_mesh("peak", verts, faces), 60), mats[f"thin {mat}"])
    solid = made.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness, solid.offset = 0.0009, 0.0


# -- two: the railwayman ------------------------------------------------------


def _railwayman(mats, foot):
    """Two halves of tin with their seam at the sides, green, on legs of wire
    and big flat feet of steel, with a kepi, a collar for its head to turn in
    and a square lantern held up."""
    levels = [(0.0300, 0.0200, 0.0130, 0.0), (0.0400, 0.0268, 0.0172, 0.0), (0.0660, 0.0288, 0.0186, 0.0),
              (0.0920, 0.0262, 0.0172, 0.0), (0.1120, 0.0200, 0.0142, 0.0), (0.1190, 0.0148, 0.0120, 0.0)]  # fmt: skip
    _body(
        "body", foot, levels, mats["cream"], mats["green"], lambda t: 50 - 26 * (t - 0.35) ** 2, 2.5
    )
    fine = _smoothed(levels, 60)
    for side in (-1, 1):
        points = [
            foot + Vector((side * (wide + 0.0002), -f, up)) for up, wide, _d, f in fine[4:58:9]
        ]
        _seam(mats, points, "green")
    collar = [
        (0.0120, 0.0),
        (0.0152, 0.0),
        (0.0158, 0.0010),
        (0.0158, 0.0030),
        (0.0150, 0.0040),
        (0.0120, 0.0040),
    ]
    lathe("collar", collar, mats["brass"], foot + Vector((0, 0, 0.1180)), steps=72)
    # Its head looks a little aside: it has heard something.
    look = Matrix.Rotation(math.radians(-22), 3, "Z")
    head = [(0.1218, 0.0138, 0.0138, 0.0), (0.1250, 0.0162, 0.0162, 0.0), (0.1360, 0.0172, 0.0172, 0.0),
            (0.1470, 0.0168, 0.0168, 0.0), (0.1500, 0.0160, 0.0160, 0.0)]  # fmt: skip
    _body("head", foot, head, mats["black"], mats["black"], lambda _t: 40, 2.0, look)
    for side in (-1, 1):
        a = math.radians(36 * side)
        way = look @ Vector((math.sin(a), -math.cos(a), 0.0))
        cheek = foot + look @ Vector((0.0174 * math.sin(a), -0.0174 * math.cos(a), 0.1385))
        lathe(
            "spectacle",
            [(0.0050, 0.0), (0.0062, 0.0), (0.0062, 0.0012), (0.0050, 0.0012)],
            mats["brass"],
            cheek,
            turned(way),
            48,
        )
        _eye(mats, cheek, way, 0.0050)
        b = math.radians(82 * side)
        patch = foot + look @ Vector((0.0171 * math.sin(b), -0.0171 * math.cos(b), 0.1315))
        made = lathe("ear patch", [(0.0052, 0.0), (0.0050, 0.0004), (0.0, 0.0006)], mats["ochre"], patch,
                     turned(look @ Vector((math.sin(b), -math.cos(b), 0))), 40)  # fmt: skip
        made.scale = (0.80, 1.45, 1.0)
    _beak(
        mats,
        foot + look @ Vector((0, -0.0168, 0.1310)),
        look @ Vector((0, -1, -0.16)),
        0.0300,
        0.0040,
        0.0032,
        "slate",
    )
    top = foot + Vector((0, 0, 0.1496))
    kepi = [
        (0.0168, 0.0),
        (0.0172, 0.0012),
        (0.0162, 0.0170),
        (0.0158, 0.0180),
        (0.0150, 0.0176),
        (0.0, 0.0172),
    ]
    tilt = (look @ Matrix.Rotation(math.radians(5), 3, "X")).to_euler()
    lathe("kepi", kepi, mats["green"], top, tilt, 96)
    for low, tall in ((0.0010, 0.0032), (0.0148, 0.0012)):
        lathe(
            "kepi band",
            [
                (0.0172, low),
                (0.0176, low),
                (0.0174 - tall * 0.06, low + tall),
                (0.0168, low + tall),
            ],
            mats["ochre"],
            top,
            tilt,
            96,
        )
    before = set(_objects())
    _peak(mats, top, 0.0168, 0.0100, "black", 14)
    for obj in set(_objects()) - before:
        obj.data.transform(Matrix.Translation(foot) @ look.to_4x4() @ Matrix.Translation(-foot))
    plate = top + look @ Vector((0, -0.0174, 0.0098))
    lean = (look @ Matrix.Rotation(math.radians(86), 3, "X")).to_euler()
    outline_plate(
        "number",
        [(-0.0064, -0.0032), (0.0064, -0.0032), (0.0064, 0.0032), (-0.0064, 0.0032)],
        [],
        0.0007,
        mats["brass"],
        plate,
        lean,
        0.0002,
    )
    text(
        "number", "0034", 0.0042, mats["ink"], plate + look @ Vector((0, -0.0009, 0)), lean, 0.0001
    )
    hand = _wing(
        mats,
        foot + Vector((0.0262, -0.0020, 0.1020)),
        (0.70, -0.55, 0.30),
        (0.40, 0.50, 0.90),
        0.0540,
        0.0170,
        "green",
        0.08,
    )
    _lantern(mats, hand + Vector((0, 0, -0.0010)), "square", 0.0400)
    _wing(
        mats,
        foot + Vector((-0.0262, -0.0020, 0.1020)),
        (-0.34, -0.06, -1.0),
        (-1.0, -0.05, 0.25),
        0.0560,
        0.0170,
        "green",
        0.08,
    )
    _keys(mats, foot + Vector((-0.0110, -0.0188, 0.0560)), 0.0080, (-0.12, -1, 0))
    for side in (-1, 1):
        rod(
            "leg",
            0.0019,
            0.0300,
            foot + Vector((side * 0.0100, 0, 0.0170)),
            mats["steel"],
            "Z",
            0.0003,
            20,
        )
        shape = [(-0.0050, 0.0120), (0.0050, 0.0120), (0.0098, -0.0120), (0.0112, -0.0205), (0.0060, -0.0180), (0.0032, -0.0240),
                 (0.0, -0.0190), (-0.0032, -0.0240), (-0.0060, -0.0180), (-0.0112, -0.0205), (-0.0098, -0.0120)]  # fmt: skip
        outline_plate(
            "foot",
            shape,
            [],
            0.0016,
            mats["thin slate"],
            foot + Vector((side * 0.0128, -0.0010, 0.0004)),
            (0, 0, side * 0.16),
            0.0004,
        )
        lathe(
            "ankle",
            [(0.0048, 0.0), (0.0044, 0.0020), (0.0024, 0.0034)],
            mats["steel"],
            foot + Vector((side * 0.0100, 0, 0.0018)),
            steps=32,
        )
    _winder(mats, foot + Vector((0, 0.0186, 0.0760)), (0, 1, 0), 1.35, 1.0)


def _objects():
    import bpy

    return bpy.data.objects


# -- three: the folded one ----------------------------------------------------


def _folded(mats, foot):
    """One sheet folded flat by flat, like a paper boat, slate and white with a
    red scarf, on a round stand: a lantern on its chest, a cap as sharp as the
    rest and its key as big as its head."""
    stand = [
        (0.0, 0.0),
        (0.0330, 0.0),
        (0.0340, 0.0008),
        (0.0340, 0.0060),
        (0.0322, 0.0078),
        (0.0, 0.0078),
    ]
    lathe("stand", stand, mats["red"], foot + Vector((0, 0, 0.0002)), steps=96)
    lathe(
        "stand line",
        [(0.0341, 0.0026), (0.0343, 0.0030), (0.0343, 0.0038), (0.0341, 0.0042)],
        mats["ochre"],
        foot,
        steps=96,
    )
    z = 0.0078

    def ring(up, wide, deep, front, chest):
        """Eight corners: the keel, the chest's edges, the sides and the back."""
        return [(0.0, -deep - front, up), (chest, -deep - front * 0.35, up), (wide, -deep * 0.15, up), (wide * 0.72, deep * 0.80, up),
                (0.0, deep, up), (-wide * 0.72, deep * 0.80, up), (-wide, -deep * 0.15, up), (-chest, -deep - front * 0.35, up)]  # fmt: skip

    rows = [ring(z, 0.0200, 0.0150, 0.0010, 0.0120), ring(z + 0.0340, 0.0290, 0.0205, 0.0060, 0.0170),
            ring(z + 0.0760, 0.0230, 0.0170, 0.0048, 0.0130), ring(z + 0.1080, 0.0118, 0.0108, 0.0016, 0.0066)]  # fmt: skip
    _facets(mats, foot, rows, {0, 7}, "white", "slate")
    head = [ring(z + 0.1080, 0.0118, 0.0108, 0.0016, 0.0066), ring(z + 0.1240, 0.0178, 0.0160, 0.0040, 0.0098),
            ring(z + 0.1410, 0.0160, 0.0150, 0.0010, 0.0092), ring(z + 0.1440, 0.0142, 0.0136, 0.0004, 0.0082)]  # fmt: skip
    _facets(mats, foot, head, {0, 7}, "white", "slate")
    # The scarf, folded too, with one end hanging.
    scarf = [ring(z + 0.1010, 0.0170, 0.0150, 0.0040, 0.0100), ring(z + 0.1062, 0.0186, 0.0166, 0.0050, 0.0108),
             ring(z + 0.1120, 0.0158, 0.0142, 0.0036, 0.0092)]  # fmt: skip
    _facets(mats, foot, scarf, set(), "red", "red")
    end = [
        (-0.0050, 0.0),
        (0.0050, 0.0),
        (0.0062, -0.0330),
        (0.0030, -0.0290),
        (0.0, -0.0335),
        (-0.0030, -0.0290),
        (-0.0062, -0.0330),
    ]
    outline_plate(
        "scarf end",
        end,
        [],
        0.0010,
        mats["thin red"],
        foot + Vector((-0.0105, -0.0212, z + 0.1050)),
        (math.radians(98), 0.10, -0.42),
        0.0002,
    )
    for side in (-1, 1):
        way = Vector((side * 0.62, -0.78, 0.02))
        place = foot + Vector((side * 0.0098, -0.0162, z + 0.1305))
        size = [(-0.0046, -0.0018), (0.0046, -0.0010), (0.0040, 0.0022), (-0.0040, 0.0030)]
        size = [(px * -side, py) for px, py in size]
        size = size if side < 0 else list(reversed(size))
        outline_plate("eye", size, [], 0.0006, mats["ink"], place, turned(way), 0.0001)
        lathe(
            "glint",
            [(0.0008, 0.0), (0.0, 0.0002)],
            mats["eye"],
            place + way * 0.0008 + Vector((side * 0.0012, 0, 0.0008)),
            turned(way),
            12,
        )
    beak = [
        (-0.0050, 0.0, 0.0),
        (0.0, 0.0, 0.0042),
        (0.0050, 0.0, 0.0),
        (0.0, 0.0, -0.0026),
        (0.0, -0.0270, -0.0040),
    ]
    at = foot + Vector((0, -0.0192, z + 0.1240))
    add(
        "beak",
        _mesh("beak", [at + Vector(p) for p in beak], [(1, 0, 4), (2, 1, 4), (3, 2, 4), (0, 3, 4)]),
        mats["ochre"],
        bevel=0.0004,
    )
    # A cap of eight sides, pushed back, with a square peak.
    cap = [ring(z + 0.1420, 0.0160, 0.0154, 0.0010, 0.0092), ring(z + 0.1460, 0.0162, 0.0156, 0.0010, 0.0094),
           ring(z + 0.1540, 0.0204, 0.0196, 0.0014, 0.0120), ring(z + 0.1580, 0.0150, 0.0150, 0.0004, 0.0088)]  # fmt: skip
    _facets(mats, foot, cap, set(), "slate", "slate")
    peak = [(-0.0100, 0.0), (-0.0116, -0.0130), (0.0116, -0.0130), (0.0100, 0.0)]
    outline_plate(
        "peak",
        peak,
        [],
        0.0010,
        mats["thin red"],
        foot + Vector((0, -0.0142, z + 0.1432)),
        (math.radians(14), 0, 0),
        0.0003,
    )
    lathe(
        "badge",
        [(0.0030, 0), (0.0028, 0.0006), (0.0, 0.0008)],
        mats["brass"],
        foot + Vector((0, -0.0196, z + 0.1506)),
        turned((0, -1, -0.45)),
        24,
    )
    # Its wings are two folds that stick out, and one holds the lantern.
    for side in (-1, 1):
        lift = 0.30 if side < 0 else -0.05
        a = foot + Vector((side * 0.0215, 0.0, z + 0.0900))
        b = foot + Vector((side * 0.0330, -0.0060 - 0.0200 * (side < 0), z + 0.0640 + lift * 0.02))
        c = foot + Vector(
            (
                side * (0.0420 if side < 0 else 0.0350),
                -0.0130 - 0.0260 * (side < 0),
                z + (0.0560 if side < 0 else 0.0260),
            )
        )
        d = foot + Vector((side * 0.0285, 0.0080 - 0.0140 * (side < 0), z + 0.0480))
        wing = add("wing", _mesh("wing", [a, b, c, d], [(0, 1, 3), (1, 2, 3)]), mats["thin slate"])
        solid = wing.modifiers.new("Solidify", "SOLIDIFY")
        solid.thickness, solid.offset = 0.0011, 0.0
        if side < 0:
            _lantern(mats, c + Vector((0, 0, 0.0002)), "folded", 0.0340)
    _keys(mats, foot + Vector((0.0200, -0.0205, z + 0.0480)), 0.0072, (0.75, -0.75, 0.0))
    _winder(mats, foot + Vector((0, 0.0196, z + 0.0600)), (0, 1, 0.0), 1.9, 0.35)
    for side in (-1, 1):
        toes = [
            (-0.0070, 0.0),
            (0.0070, 0.0),
            (0.0094, -0.0150),
            (0.0036, -0.0128),
            (0.0, -0.0172),
            (-0.0036, -0.0128),
            (-0.0094, -0.0150),
        ]
        outline_plate(
            "foot",
            toes,
            [],
            0.0016,
            mats["thin slate"],
            foot + Vector((side * 0.0110, -0.0110, z)),
            (0, 0, side * 0.18),
            0.0003,
        )


def _facets(mats, foot, rows, light, front, back):
    """Flats between one ring of corners and the next, each its own fold."""
    count = len(rows[0])
    for mat, wanted in ((front, True), (back, False)):
        verts, faces = [], []
        for low, high in zip(rows, rows[1:]):
            for j in range(count):
                if (j in light) != wanted:
                    continue
                n = (j + 1) % count
                base = len(verts)
                verts += [foot + Vector(p) for p in (low[j], low[n], high[n], high[j])]
                faces += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
        if not verts:
            continue
        made = add("folds", _mesh("folds", verts, faces), mats[mat])
        weld = made.modifiers.new("Weld", "WELD")
        weld.merge_threshold = 0.00005
        bevel = made.modifiers.new("Bevel", "BEVEL")
        bevel.width, bevel.segments, bevel.limit_method = 0.0005, 2, "ANGLE"
        bevel.angle_limit = math.radians(12)
    for ring, flip in ((rows[0], False), (rows[-1], True)):
        corners = [foot + Vector(p) for p in ring]
        order = tuple(range(count))
        add(
            "fold end",
            _mesh("fold end", corners, [order if flip else tuple(reversed(order))]),
            mats[back],
        )
