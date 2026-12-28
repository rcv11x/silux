"""The ordinary things of the building, as well made as what is in the cases: the
extinguishers, and the door of the room that isn't open yet, with its sign and what one
sees through the gap.

Each is put where the plan says, in the plan's metres. `frame` gives a thing its own
axes: x to its right, y into the wall and z up, for whoever looks at it.
"""

import math

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from plan import at
from shapes import _mesh, add, box, emission, lathe, material, rod, smooth, text, tube

UPRIGHT = (math.pi / 2, 0, 0)


def materials():
    return {
        "red": material("extinguisher red", (0.400, 0.012, 0.010), 0.22),
        "black": material("extinguisher rubber", (0.012, 0.012, 0.013), 0.48),
        "brass": material("extinguisher brass", (0.62, 0.42, 0.17), 0.30, 1.0),
        "steel": material("extinguisher steel", (0.50, 0.50, 0.50), 0.30, 1.0),
        "label": material("extinguisher label", (0.60, 0.56, 0.45), 0.62),
        "ink": material("extinguisher ink", (0.018, 0.016, 0.016), 0.80),
        "white": material("extinguisher white", (0.62, 0.61, 0.57), 0.45),
        "tag": material("extinguisher tag", (0.62, 0.42, 0.10), 0.75),
        "pen": material("extinguisher pen ink", (0.012, 0.022, 0.110), 0.80),
    }


class Ordinary:
    def __init__(self, x, y, z, turn, mats):
        """`turn`, how far round from looking to -Y."""
        self.place = Matrix.Translation(at(x, y, z)) @ Matrix.Rotation(turn, 4, "Z")
        self.mats = mats

    def _set(self, obj):
        bpy.context.view_layer.update()
        obj.matrix_world = self.place @ obj.matrix_basis
        return obj

    def box(self, size, x, y, z, mat, bevel=0.002, rot=(0, 0, 0)):
        return self._set(box("ordinary", size, (x, y, z), self.mats[mat], bevel, rot))

    def rod(self, radius, long, x, y, z, mat, axis="X", steps=20, edge=0.0008):
        return self._set(
            rod("ordinary", radius, long, (x, y, z), self.mats[mat], axis, edge, steps)
        )

    def lathe(self, profile, x, y, z, mat, rot=(0, 0, 0), steps=48):
        return self._set(lathe("ordinary", profile, self.mats[mat], (x, y, z), rot, steps))

    def tube(self, points, radius, mat, steps=10):
        return self._set(
            tube("ordinary", [Vector(p) for p in points], radius, self.mats[mat], steps)
        )

    def words(self, body, size, x, y, z, mat="ink", rot=UPRIGHT, bold=0.0):
        made = text("ordinary words", body, size, self.mats[mat], (x, y, z), rot, bold)
        made.data.resolution_u = 4
        return self._set(made)

    def round_words(self, body, size, radius, z, mat="ink", bold=0.0, aside=0.0):
        """Letters on something round, that go round with it."""
        made = text("ordinary words", body, size, self.mats[mat], (0, 0, 0), (0, 0, 0), bold)
        made.data.resolution_u = 4
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        mesh = bpy.data.meshes.new_from_object(made.evaluated_get(graph), depsgraph=graph)
        bpy.data.objects.remove(made)
        for vert in mesh.vertices:
            angle = (vert.co.x + aside) / radius
            vert.co = (radius * math.sin(angle), -radius * math.cos(angle), z + vert.co.y)
        return self._set(add("ordinary words", mesh))

    def _cloth(self, x, wide, over, down):
        """A kitchen cloth over the edge of the cupboard: `over` of it lies on the top and
        `down` of it hangs, in folds that open as they go down. It has two stripes."""
        across, along = 44, 40
        edge, top, turn = -0.500, 0.8935, 0.010
        verts, faces = [], ([], [])
        for i in range(along + 1):
            s = (over + down) * i / along - over
            hangs = max(s, 0.0) / down
            for j in range(across + 1):
                t = j / across - 0.5
                fold = math.sin(t * 17 + 0.8) * 0.6 + math.sin(t * 31 + 2.0) * 0.4
                px = x + t * wide * (1 - 0.10 * hangs) + 0.006 * hangs * math.sin(t * 9)
                if s <= 0:
                    y, z = edge - s, top + 0.0012 * (1 + fold)
                else:
                    bent = min(s / turn, 1.0) * math.pi / 2
                    y = edge - turn * math.sin(bent) - 0.0075 * hangs**0.6 * (1 + fold)
                    z = top - turn * (1 - math.cos(bent)) - max(s - turn, 0.0)
                    z -= 0.012 * t * hangs
                verts.append((px, y, z))
        for i in range(along):
            striped = i in (along - 5, along - 4, along - 8)
            for j in range(across):
                k = i * (across + 1) + j
                faces[striped].append((k, k + across + 1, k + across + 2, k + 1))
        for name, some in zip(("cotton", "stripe"), faces, strict=True):
            made = add("cloth", smooth(_mesh("cloth", verts, some, self.mats[name]), 60))
            _two_faces(made, 0.0009)
            self._set(made)

    def round_patch(self, wide, low, high, radius, mat, steps=20):
        """A label stuck on something round."""
        angles = np.linspace(-wide / 2, wide / 2, steps + 1) / radius
        verts = [
            (radius * math.sin(a), -radius * math.cos(a), z) for z in (low, high) for a in angles
        ]
        n = steps + 1
        faces = [(k, k + 1, k + 1 + n, k + n) for k in range(steps)]
        mesh = _mesh("ordinary patch", verts, faces, self.mats[mat])
        smooth(mesh)
        return self._set(add("ordinary patch", mesh))


def extinguisher(x, y, turn, mats, foot=0.84):
    """Six kilos of powder, as they hung in any corridor: its bottle, its head with the
    two levers, the pin with its seal, the gauge, the hose in its clip and the label that
    says how to use it. `x` and `y`, where it touches the wall."""
    made = Ordinary(x, y, foot, turn, mats)
    r, out = 0.080, -0.098
    # The bottle: a foot to stand on, the seam where its two halves were joined, and its
    # shoulders.
    body = [
        (0.0, 0.010),
        (0.058, 0.010),
        (0.058, 0.0),
        (0.064, 0.0),
        (0.066, 0.004),
        (0.066, 0.020),
    ]
    body += [
        (0.074, 0.026),
        (r, 0.040),
        (r, 0.196),
        (r + 0.0012, 0.1975),
        (r + 0.0012, 0.2005),
        (r, 0.202),
    ]
    body += [(r, 0.396)]
    body += [
        (0.024 + (r - 0.024) * math.cos(a), 0.396 + 0.060 * math.sin(a))
        for a in np.linspace(0.08, math.pi / 2, 14)
    ]
    body += [(0.024, 0.462), (0.0, 0.462)]
    made.lathe(body, 0, out, 0, "red", steps=72)
    collar = [
        (0.0, 0.458),
        (0.026, 0.458),
        (0.027, 0.461),
        (0.027, 0.470),
        (0.022, 0.474),
        (0.022, 0.480),
        (0, 0.480),
    ]
    made.lathe(collar, 0, out, 0, "brass", steps=40)
    nut = [(0.0245, 0.0), (0.0245, 0.012), (0.0225, 0.014), (0, 0.014)]
    made.lathe(nut, 0, out, 0.478, "brass", steps=6)
    # The head: a block of brass, and from it the levers, one that is held and one that is
    # squeezed.
    made.box((0.030, 0.046, 0.044), 0, out, 0.490, "brass", 0.004)
    made.rod(0.0085, 0.030, 0.024, out, 0.512, "brass", "X", 24)
    for z, lean, long in ((0.527, 0.10, 0.128), (0.556, 0.30, 0.140)):
        high = Matrix.Rotation(-lean, 3, "Y") @ Vector((-long / 2 + 0.014, 0, 0))
        made.box((long, 0.024, 0.0032), high.x, out, z + high.z, "black", 0.0012, (0, -lean, 0))
        for side in (-1, 1):
            made.box((long, 0.0026, 0.0115), high.x, out + side * 0.0118, z + high.z - 0.0080, "black", 0.001, (0, -lean, 0))  # fmt: skip
    made.rod(0.0040, 0.034, 0.002, out, 0.552, "steel", "Y", 14)
    # The pin that keeps anyone from doing it for fun, its ring and its yellow seal.
    made.rod(0.0020, 0.046, -0.020, out, 0.541, "steel", "Y", 12)
    ring = [
        (0.0135 * math.cos(a), 0.0, 0.0135 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 21)
    ]
    made.tube([(-0.020 + px, out - 0.026, 0.529 + pz) for px, _py, pz in ring], 0.0011, "steel", 3)
    made.tube(
        [(-0.020, out - 0.024, 0.541), (-0.010, out - 0.030, 0.530), (0.004, out - 0.027, 0.526), (0.014, out - 0.020, 0.535)],
        0.0010, "tag",
    )  # fmt: skip
    # The gauge, that says whether it is still good: green in the middle.
    made.rod(0.0135, 0.011, 0.0, out - 0.0275, 0.506, "steel", "Y", 32)
    made.rod(0.0116, 0.0012, 0.0, out - 0.0334, 0.506, "white", "Y", 32, 0.0002)
    made.box((0.0008, 0.0008, 0.0090), 0.0012, out - 0.0342, 0.505, "ink", 0.0, (0, 0.35, 0))
    for k in range(9):
        a = math.radians(-60 + k * 15)
        spot = (0.0092 * math.sin(a), out - 0.0341, 0.506 + 0.0092 * math.cos(a) - 0.0011)
        made.box((0.0006, 0.0004, 0.0022), *spot, "ink" if k in (0, 8) else "red", 0.0, (0, a, 0))
    # The hose, down one side to its clip, with the horn at its end.
    hose = [
        (0.038, out, 0.512),
        (0.070, out - 0.004, 0.510),
        (0.100, out - 0.010, 0.470),
        (0.1035, out - 0.012, 0.380),
    ]
    hose += [(0.1005, out - 0.012, 0.270), (0.0985, out - 0.012, 0.180)]
    made.tube(hose, 0.0085, "black", 14)
    made.rod(0.0112, 0.022, 0.044, out, 0.512, "steel", "X", 24)
    horn = [
        (0.0, 0.0),
        (0.0145, 0.0),
        (0.0155, 0.004),
        (0.0110, 0.060),
        (0.0098, 0.096),
        (0.0, 0.096),
    ]
    made.lathe(horn, 0.0985, out - 0.012, 0.096, "black", steps=28)
    made.rod(0.0108, 0.016, 0.0985, out - 0.012, 0.196, "steel", "Z", 24)
    clip = [(0.0145 * math.cos(a), 0.0145 * math.sin(a)) for a in np.linspace(-2.2, 2.2, 13)]
    made.tube([(0.0995 + px, out - 0.012 + py, 0.262) for px, py in clip], 0.0018, "steel", 3)
    # What it hangs from: a plate, a hook under its neck and a strap round it.
    made.box((0.052, 0.006, 0.430), 0, -0.004, 0.060, "black", 0.0015)
    for z in (0.10, 0.30, 0.46):
        made.rod(0.0050, 0.0026, 0, -0.0084, z, "steel", "Y", 18)
        made.box((0.0074, 0.0006, 0.0010), 0, -0.0100, z - 0.0005, "ink", 0.0, (0, 0.6, 0))
    for side in (-1, 1):
        made.box((0.0060, 0.092, 0.0060), side * 0.0275, -0.052, 0.452, "black", 0.0012)
    strap = [
        ((r + 0.0018) * math.cos(a), out + (r + 0.0018) * math.sin(a))
        for a in np.linspace(0.35, -math.pi - 0.35, 40)
    ]
    for dz in (-0.0045, 0.0, 0.0045):
        made.tube([(px, py, 0.352 + dz) for px, py in strap], 0.0016, "steel", 3)
    made.box((0.020, 0.005, 0.017), 0.020, out - r - 0.004, 0.3435, "steel", 0.0012, (0, 0, 0.25))
    # What it says, all round its front.
    round_it = Ordinary(x, y, foot, turn, mats)
    round_it.place = made.place @ Matrix.Translation((0, out, 0))
    round_it.round_patch(0.128, 0.066, 0.186, r + 0.0006, "label")
    on = r + 0.0011
    round_it.round_words("EXTINTOR", 0.0150, on, 0.1705, bold=0.0002)
    round_it.round_words("FIRE EXTINGUISHER", 0.0078, on, 0.1575)
    for k, (says, too) in enumerate(
        (
            ("1 · QUITE EL PASADOR", "PULL THE PIN"),
            ("2 · APUNTE A LA BASE DEL FUEGO", "AIM AT THE BASE OF THE FIRE"),
            ("3 · APRIETE LA PALANCA", "SQUEEZE THE LEVER"),
        )
    ):
        round_it.round_words(says, 0.0054, on, 0.1415 - k * 0.0200)
        round_it.round_words(too, 0.0044, on, 0.1335 - k * 0.0200)
    round_it.round_words("6 kg · POLVO · POWDER", 0.0052, on, 0.0780)
    # Stencilled on the steel, over the label: whose it is and when it was made.
    round_it.round_words("SLX 61", 0.0165, r + 0.0008, 0.226, "white", 0.0006)
    # The tag of whoever comes to look at it every year, with what was written on it.
    made.tube([(-0.018, out - 0.020, 0.492), (-0.040, out - 0.050, 0.470), (-0.044, out - 0.066, 0.440)], 0.0006, "steel", 4)  # fmt: skip
    lean, foot = (0.16, 0.10, 0.18), Vector((-0.046, out - 0.0790, 0.378))
    made.box((0.044, 0.0006, 0.066), *foot, "tag", 0.0, lean)
    face = Euler(lean).to_matrix()

    def on_tag(px, pz):
        """Across from its middle and up from its foot, a hair before it."""
        return foot + face @ Vector((px, -0.0009, pz))

    flat = (face @ Euler(UPRIGHT).to_matrix()).to_euler()
    for body, size, pz, mat in (
        ("REVISADO · CHECKED", 0.0036, 0.0505, "ink"),
        ("12 · 2026", 0.0092, 0.0375, "pen"),
        ("PRÓXIMA · NEXT", 0.0032, 0.0285, "ink"),
        ("12 · 2027", 0.0064, 0.0200, "pen"),
    ):
        made.words(body, size, *on_tag(0, pz), mat, flat)
    # Who did it: a line of ink, as signed as any.
    signs = [(-0.013, 0.006), (-0.010, 0.013), (-0.008, 0.005), (-0.004, 0.011), (-0.002, 0.006),
             (0.003, 0.010), (0.005, 0.006), (0.009, 0.009), (0.015, 0.007)]  # fmt: skip
    made.tube([on_tag(px, pz) for px, pz in signs], 0.00028, "pen", 6)
    return made


def _two_faces(obj, thick):
    """What is as thin as a sheet is seen from both sides, and the engine asks each face
    which way it looks."""
    solid = obj.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness, solid.offset = thick, 0.0


def homely():
    """What is for the ones who spend the night there, and not to be looked at."""
    return {
        "clay": material("pot clay", (0.260, 0.095, 0.045), 0.80),
        "soil": material("pot soil", (0.062, 0.040, 0.025), 0.95),
        "blade": material("plant blade", (0.050, 0.095, 0.038), 0.42),
        "pale blade": material("plant rim", (0.250, 0.230, 0.070), 0.50),
        "dry blade": material("dry blade", (0.270, 0.170, 0.070), 0.80),
        "enamel": material("kitchen enamel", (0.480, 0.470, 0.430), 0.28),
        "blue": material("kitchen blue", (0.030, 0.060, 0.150), 0.28),
        "cotton": material("kitchen cloth", (0.430, 0.415, 0.370), 0.92),
        "stripe": material("kitchen stripe", (0.040, 0.070, 0.155), 0.92),
        "worktop": material("kitchen wood", (0.165, 0.085, 0.040), 0.42),
        "steel": material("kitchen steel", (0.52, 0.52, 0.52), 0.20, 1.0),
        "black": material("kitchen black", (0.014, 0.014, 0.015), 0.40),
        "red": material("kitchen red", (0.330, 0.022, 0.014), 0.30),
        "paper": material("kitchen paper", (0.560, 0.530, 0.450), 0.85),
        "ink": material("kitchen ink", (0.018, 0.016, 0.016), 0.85),
        "coffee": material("coffee", (0.020, 0.009, 0.004), 0.08),
        "wire": material("bin wire", (0.030, 0.034, 0.032), 0.40, 0.5),
        "pine": material("crate wood", (0.330, 0.215, 0.110), 0.75),
        "straw": material("crate straw", (0.400, 0.300, 0.120), 0.90),
        "stencil": material("crate stencil", (0.022, 0.018, 0.016), 0.90),
        "glass": material("jar glass", (0.30, 0.33, 0.31), 0.06),
    }


def plant(x, y, size, mats, seed):
    """Mother-in-law's tongue, that nobody waters and that never quite dies: stiff blades
    with a yellow rim, some bent, and the ones that have already dried."""
    made, rng = Ordinary(x, y, 0.0, 0.0, mats), np.random.default_rng(seed)
    pot = [(0.0, 0.012), (0.090, 0.012), (0.098, 0.018), (0.128, 0.205), (0.138, 0.208), (0.140, 0.238), (0.126, 0.240), (0.120, 0.212), (0.0, 0.212)]  # fmt: skip
    saucer = [
        (0.0, 0.0),
        (0.110, 0.0),
        (0.146, 0.018),
        (0.150, 0.026),
        (0.144, 0.026),
        (0.106, 0.010),
        (0, 0.010),
    ]
    for profile in (pot, saucer):
        made.lathe([(r * size, z * size) for r, z in profile], 0, 0, 0, "clay", steps=56)
    soil = [(0.0, 0.222), (0.060, 0.226), (0.121, 0.214)]
    made.lathe([(r * size, z * size) for r, z in soil], 0, 0, 0, "soil", steps=40)
    for _ in range(150):
        # Clods and grit: it has never been stirred.
        a, out, big = rng.uniform(0, 2 * math.pi), 0.115 * math.sqrt(rng.random()), rng.uniform(0.003, 0.010)  # fmt: skip
        spot = (out * math.cos(a) * size, out * math.sin(a) * size, (0.226 - 0.010 * (out / 0.115) ** 2 - 0.35 * big) * size)  # fmt: skip
        made.box((big * size, big * 0.8 * size, big * 0.7 * size), *spot, "clay" if rng.random() < 0.12 else "soil", big * 0.25, tuple(rng.uniform(-0.6, 0.6, 3)))  # fmt: skip
    roots = []
    while len(roots) < 19:
        # No two come out of the same place, and the ones that dry are the outer ones.
        a, out = rng.uniform(0, 2 * math.pi), 0.088 * math.sqrt(rng.random())
        spot = np.array((out * math.cos(a), out * math.sin(a)))
        if all(np.linalg.norm(spot - other[2]) > 0.021 for other in roots):
            roots.append((a, out, spot))
    roots.sort(key=lambda root: root[1])
    for n, (a, out, _spot) in enumerate(roots):
        dry = n >= 16
        tall = rng.uniform(0.34, 0.78) * (0.72 if dry else 1.0)
        lean = rng.uniform(0.03, 0.20) + out * 1.6 + (0.45 if dry else 0.0)
        bend, twist = rng.uniform(0.0, 0.35) + (1.1 if dry else 0.0), rng.normal(0, 0.7)
        wide = rng.uniform(0.026, 0.036)
        turn = Matrix.Rotation(a, 3, "Z")
        rows, steps = [], 16
        spot, way = Vector((out, 0, 0.215)), lean
        for k in range(steps + 1):
            t = k / steps
            half = wide * (0.62 + 1.15 * t - 1.55 * t**2.6) if t < 1 else 0.0
            half = max(half, 0.0006)
            side = Matrix.Rotation(way, 3, "Y") @ Matrix.Rotation(twist * t, 3, "Z")
            # Folded along its middle, as a gutter.
            fold = 0.30 * half
            row = [(-half, 0, 0), (-half * 0.80, -fold * 0.5, 0), (0, -fold, 0), (half * 0.80, -fold * 0.5, 0), (half, 0, 0)]  # fmt: skip
            rows.append([turn @ (spot + side @ Vector((py, px, pz))) * size for px, py, pz in row])
            spot = spot + Vector((math.sin(way), 0, math.cos(way))) * (tall / steps)
            way += bend / steps
        for name, columns in (("pale blade", (0, 3)), ("blade", (1, 2))):
            verts = [p for row in rows for p in row]
            faces = [(5 * k + c, 5 * k + c + 1, 5 * k + c + 6, 5 * k + c + 5) for k in range(steps) for c in columns]  # fmt: skip
            mesh = _mesh("plant", verts, faces, mats["dry blade" if dry else name])
            leaf = add("plant", smooth(mesh, 60))
            _two_faces(leaf, 0.0016)
            made._set(leaf)
    # One that has fallen, on the floor beside it.
    lies, rows = Matrix.Rotation(1.9, 3, "Z"), []
    for t in np.linspace(0, 1, 15):
        # It has curled as it dried, and touches the floor by its middle.
        half = max(0.017 * (0.62 + 1.15 * t - 1.72 * t**2.6), 0.0004) * size
        px, up = (0.22 + 0.27 * t + 0.05 * math.sin(3 * t)) * size, 0.004 + 0.055 * (t - 0.45) ** 2 * size  # fmt: skip
        rows.append([lies @ Vector((px, side * half + 0.05 * t * t * size, up + 0.35 * abs(side) * half)) for side in (-1, 0, 1)])  # fmt: skip
    faces = [(3 * k + c, 3 * k + c + 1, 3 * k + c + 4, 3 * k + c + 3) for k in range(14) for c in (0, 1)]  # fmt: skip
    leaf = _mesh("plant", [p for row in rows for p in row], faces, mats["dry blade"])
    leaf = add("plant", smooth(leaf, 60))
    _two_faces(leaf, 0.0016)
    made._set(leaf)


def coffee(x, y, turn, mats):
    """The guards' corner: a cupboard with a hotplate, the pot, the cups nobody has
    washed, and what they are asked for on a note."""
    made = Ordinary(x, y, 0.0, turn, mats)
    # Its back is at the wall, at y = 0; whoever looks at it is at -Y.
    made.box((1.10, 0.46, 0.800), 0, -0.235, 0.060, "enamel", 0.004)
    made.box((1.04, 0.40, 0.060), 0, -0.225, 0.0, "black", 0.0)
    made.box((1.14, 0.50, 0.032), 0, -0.250, 0.860, "worktop", 0.006)
    for side in (-1, 1):
        made.box((0.520, 0.018, 0.560), side * 0.266, -0.472, 0.085, "enamel", 0.004)
        made.box((0.520, 0.018, 0.160), side * 0.266, -0.472, 0.672, "enamel", 0.004)
        for z in (0.560, 0.745):
            for px in (-0.040, 0.040):
                made.rod(0.0040, 0.020, side * 0.266 + px, -0.490, z, "steel", "Y", 12)
            made.rod(0.0052, 0.104, side * 0.266, -0.502, z, "steel", "X", 14)
    # The hotplate, its flex, and on it the pot of two storeys.
    made.box((0.270, 0.250, 0.055), -0.300, -0.240, 0.892, "enamel", 0.010)
    made.lathe([(0.0, 0.0), (0.082, 0.0), (0.082, 0.010), (0.076, 0.013), (0.0, 0.013)], -0.300, -0.235, 0.947, "black", steps=48)  # fmt: skip
    made.rod(0.0125, 0.012, -0.300, -0.371, 0.920, "black", "Y", 24)
    made.box((0.0024, 0.0020, 0.009), -0.300, -0.378, 0.921, "red", 0.0)
    made.tube([(-0.435, -0.200, 0.905), (-0.500, -0.120, 0.900), (-0.470, -0.030, 0.930), (-0.440, -0.012, 1.120)], 0.0040, "black", 8)  # fmt: skip
    low = [(0.0, 0.0), (0.050, 0.0), (0.052, 0.003), (0.038, 0.075), (0.040, 0.080), (0.040, 0.086)]
    high = [(0.036, 0.086), (0.038, 0.092), (0.052, 0.170), (0.053, 0.174), (0.047, 0.180), (0.016, 0.194), (0.0, 0.195)]  # fmt: skip
    made.lathe(low + high, -0.300, -0.235, 0.960, "steel", steps=8)
    made.lathe([(0.0, 0.0), (0.0055, 0.0), (0.0095, 0.010), (0.0060, 0.018), (0, 0.019)], -0.300, -0.235, 1.154, "black", steps=20)  # fmt: skip
    made.tube([(-0.250, -0.235, 1.122), (-0.205, -0.235, 1.128), (-0.198, -0.235, 1.085), (-0.210, -0.235, 1.040)], 0.0075, "black", 8)  # fmt: skip
    # Three cups, and one of them with what was left in it.
    for n, (px, py, name, spin) in enumerate(((0.020, -0.330, "blue", 0.6), (0.130, -0.190, "enamel", 2.4), (0.225, -0.340, "red", -0.9))):  # fmt: skip
        cup = [(0.0, 0.0), (0.030, 0.0), (0.0365, 0.006), (0.0390, 0.080), (0.0405, 0.083), (0.0365, 0.083), (0.0345, 0.010), (0.0, 0.009)]  # fmt: skip
        made.lathe(cup, px, py, 0.892, name, steps=40)
        level = 0.052 - n * 0.018
        made.lathe([(0.0, level), (0.0352, level)], px, py, 0.892, "coffee", steps=32)
        ring = [(px + (0.038 + 0.024 * math.sin(a)) * math.cos(spin), py + (0.038 + 0.024 * math.sin(a)) * math.sin(spin), 0.934 + 0.024 * math.cos(a)) for a in np.linspace(0.05, 3.09, 10)]  # fmt: skip
        made.tube(ring, 0.0042, name, 5)
    # A tin of coffee, sugar, a spoon and a cloth over the edge.
    made.lathe([(0.0, 0.0), (0.050, 0.0), (0.050, 0.135), (0.053, 0.136), (0.053, 0.152), (0, 0.153)], 0.400, -0.150, 0.892, "red", steps=56)  # fmt: skip
    label = Ordinary(x, y, 0.0, turn, mats)
    label.place = made.place @ Matrix.Translation((0.400, -0.150, 0.892))
    label.round_patch(0.120, 0.030, 0.105, 0.0506, "paper")
    label.round_words("CAFÉ", 0.0230, 0.0510, 0.074, bold=0.0004)
    label.round_words("COFFEE", 0.0120, 0.0510, 0.047)
    made.box((0.105, 0.060, 0.100), 0.450, -0.320, 0.892, "paper", 0.003, (0, 0, 0.25))
    made.box((0.1062, 0.0612, 0.034), 0.450, -0.320, 0.925, "blue", 0.0, (0, 0, 0.25))
    side = Matrix.Rotation(0.25, 3, "Z")
    for line, size, up in (("AZÚCAR", 0.0170, 0.947), ("SUGAR", 0.0105, 0.932)):
        spot = Vector((0.450, -0.320, up)) + side @ Vector((0, -0.0312, 0))
        made.words(line, size, *spot, "paper", (math.pi / 2, 0, 0.25), bold=0.0003)
    made.tube([(0.268, -0.408, 0.8965), (0.300, -0.402, 0.8960), (0.352, -0.396, 0.8950)], 0.0021, "steel", 8)  # fmt: skip
    bowl = [
        (0.0, 0.0),
        (0.008, 0.0008),
        (0.0145, 0.0042),
        (0.0150, 0.0046),
        (0.0080, 0.0018),
        (0, 0.001),
    ]
    made.lathe(bowl, 0.366, -0.394, 0.8925, "steel", steps=28)
    made._cloth(-0.050, 0.185, 0.110, 0.250)
    # And over it, on the wall, the note.
    made.box((0.210, 0.0012, 0.150), 0.120, -0.0026, 1.330, "paper", 0.0, (0, 0.04, 0))
    for line, size, z in (("EL QUE ACABE EL CAFÉ", 0.0145, 1.440), ("HACE EL SIGUIENTE", 0.0145, 1.415), ("Whoever finishes the pot", 0.0125, 1.380), ("makes the next one", 0.0125, 1.360)):  # fmt: skip
        made.words(line, size, 0.120, -0.0036, z, "ink", bold=0.0001)


def _crushed(made, where, rng):
    """A sheet crushed in one hand: a ball all creases, that go in and out, with a corner that
    sticks out of it."""
    *place, size = where
    ways = rng.normal(size=(9, 3))
    ways /= np.linalg.norm(ways, axis=1, keepdims=True)
    often, begins = rng.uniform(2.2, 6.5, 9), rng.uniform(0, 6.3, 9)
    rings, sides, verts, faces = 12, 18, [], []
    for i in range(rings + 1):
        for j in range(sides):
            a, b = math.pi * i / rings, 2 * math.pi * (j + 0.5 * (i % 2)) / sides
            way = np.array((math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a)))
            # Each crease is a line where it changes its mind.
            folds = np.abs(np.sin(ways @ way * often + begins))
            r = size * (0.46 + 0.86 * folds.mean() - 0.20 * folds.min() + rng.uniform(-0.05, 0.05))
            corner = max(float(ways[0] @ way) - 0.93, 0.0) * 5.5 * size
            verts.append(tuple((r + corner) * way))
    for i in range(rings):
        for j in range(sides):
            k = (j + 1) % sides
            faces.append((i * sides + j, (i + 1) * sides + j, (i + 1) * sides + k, i * sides + k))
    ball = _mesh("litter", verts, faces, made.mats["paper"])
    # Left with all its edges: paper bends in lines, and between them it is flat.
    made._set(add("litter", ball, None, tuple(place)))


def litter(x, y, mats):
    """A bin of wire, with the leaflets nobody took home."""
    made, rng = Ordinary(x, y, 0.0, 0.3, mats), np.random.default_rng(26)
    low, high, tall = 0.115, 0.155, 0.360
    for n in range(28):
        a = 2 * math.pi * n / 28
        for end in (a + 0.55, a - 0.55):
            made.tube([(low * math.cos(a), low * math.sin(a), 0.006), (high * math.cos((a + end) / 2) * 0.875, high * math.sin((a + end) / 2) * 0.875, tall / 2), (high * math.cos(end), high * math.sin(end), tall)], 0.0014, "wire", 3)  # fmt: skip
    for r, z in ((low, 0.006), (high, tall), ((low + high) / 2, tall / 2)):
        ring = [(r * math.cos(a), r * math.sin(a), z) for a in np.linspace(0, 2 * math.pi, 41)]
        made.tube(ring, 0.0030, "wire", 2)
    made.lathe([(0.0, 0.0), (low, 0.0), (low, 0.004), (0, 0.004)], 0, 0, 0.004, "wire", steps=40)
    lie = []
    for _ in range(17):
        # Each falls to the lowest place there is for it, on the bottom or on the others.
        size, found = rng.uniform(0.026, 0.040), None
        for _try in range(90):
            a, out = rng.uniform(0, 2 * math.pi), (low - size - 0.004) * math.sqrt(rng.random())
            px, py, z = out * math.cos(a), out * math.sin(a), 0.008 + 0.88 * size
            for ox, oy, oz, other in lie:
                near = 0.90 * (size + other)
                off = near * near - (px - ox) ** 2 - (py - oy) ** 2
                z = max(z, oz + math.sqrt(off)) if off > 0 else z
            if found is None or z < found[2]:
                found = (px, py, z, size)
        lie.append(found)
        _crushed(made, found, rng)


def crate(x, y, turn, mats):
    """What came for the room that isn't open yet: a crate of pine with its lid leaning on
    it, straw, and the corner of something that has a screen."""
    made, rng = Ordinary(x, y, 0.0, turn, mats), np.random.default_rng(1983)
    wide, deep, tall = 0.92, 0.66, 0.62
    for side in (-1, 1):
        for k in range(5):
            z = 0.085 + k * 0.108
            off = rng.normal(0, 0.0012)
            made.box((wide, 0.018, 0.101), 0, side * deep / 2 + off, z, "pine", 0.002)
            made.box((0.018, deep, 0.101), side * wide / 2 + off, 0, z, "pine", 0.002)
        for px in (-1, 1):
            made.box((0.070, 0.022, tall - 0.02), px * (wide / 2 - 0.045), side * (deep / 2 + 0.020), 0.080, "pine", 0.003)  # fmt: skip
            for z in (0.13, 0.35, 0.60):
                made.rod(0.0042, 0.003, px * (wide / 2 - 0.045) + 0.012, side * (deep / 2 + 0.0318), z, "steel", "Y", 12)  # fmt: skip
        made.box((wide + 0.04, 0.085, 0.080), 0, side * (deep / 2 - 0.05), 0.0, "pine", 0.003)
    made.box((wide - 0.02, deep - 0.02, 0.018), 0, 0, 0.082, "pine", 0.0)
    front = -deep / 2 - 0.0102
    for body, size, z in (("SALA DE LOS OCHENTA", 0.052, 0.475), ("FRÁGIL · FRAGILE", 0.066, 0.355), ("ESTE LADO ARRIBA", 0.031, 0.268), ("THIS WAY UP", 0.031, 0.222)):  # fmt: skip
        made.words(body, size, 0, front, z, "stencil")
    # The lid, against its side, with the nails that came out.
    lean = Matrix.Rotation(-0.215, 3, "Y")

    def on_the_lid(out, py, up):
        return Vector((wide / 2 + 0.151, py, 0.0)) + lean @ Vector((out, 0, up))

    for k in range(6):
        off = rng.normal(0, 0.004)
        made.box((0.018, 0.105, wide), *on_the_lid(0, -0.275 + k * 0.110, 0.004 + abs(off)), "pine", 0.002, (0, -0.215, 0))  # fmt: skip
    for up in (0.12, 0.72):
        made.box((0.018, 0.655, 0.070), *on_the_lid(0.0185, 0, up), "pine", 0.003, (0, -0.215, 0))
        for k in range(6):
            spot = on_the_lid(0.0285, -0.275 + k * 0.110, up + 0.035)
            made.rod(0.0040, 0.003, *spot, "steel", "X", 12)
            # Bent by the bar it was opened with.
            tip = on_the_lid(-0.040, -0.275 + k * 0.110 + rng.normal(0, 0.004), up + 0.031)
            made.tube([on_the_lid(-0.008, -0.275 + k * 0.110, up + 0.035), tip], 0.0013, "steel", 4)
    # Straw, that fills it up to there: what is under it isn't seen, and each of those on top
    # lies on it from an end to the other, bent as it fell.
    lumpy = rng.uniform(0, 6.3, 6)

    def bed(px, py):
        waves = math.sin(px * 13 + lumpy[0]) * math.cos(py * 11 + lumpy[1]) + 0.6 * math.sin(px * 29 + py * 23 + lumpy[2])  # fmt: skip
        up = 0.030 * math.exp(-((((px + 0.08) / 0.26) ** 2 + ((py - 0.02) / 0.22) ** 2) ** 3))
        return 0.500 + 0.011 * waves + up + 0.020 * (abs(px) / 0.44) ** 3

    wide_in, deep_in = wide / 2 - 0.012, deep / 2 - 0.012
    across, along = 46, 34
    verts = [(wide_in * (2 * i / across - 1), deep_in * (2 * j / along - 1)) for j in range(along + 1) for i in range(across + 1)]  # fmt: skip
    verts = [(px, py, bed(px, py) - 0.006) for px, py in verts]
    row = across + 1
    faces = [(j * row + i, j * row + i + 1, (j + 1) * row + i + 1, (j + 1) * row + i) for j in range(along) for i in range(across)]  # fmt: skip
    made._set(add("straw bed", smooth(_mesh("straw bed", verts, faces, mats["straw"]), 60)))
    for n in range(1500):
        a, long = rng.uniform(0, 2 * math.pi), rng.uniform(0.05, 0.16)
        spilt = n % 14 == 0
        if spilt:
            px, py = rng.uniform(-0.80, 0.75), -rng.uniform(0.37, 0.72)
        else:
            px, py = rng.uniform(-0.93, 0.93) * wide_in, rng.uniform(-0.93, 0.93) * deep_in
        bend, over, spots = rng.normal(0, 0.55), rng.uniform(0.0005, 0.0085), []
        for t in np.linspace(-0.5, 0.5, 5):
            turn = a + bend * t
            qx, qy = px + long * t * math.cos(turn), py + long * t * math.sin(turn)
            if spilt:
                spots.append((qx, min(qy, -deep / 2 - 0.035), 0.0016 + 0.004 * abs(t)))
                continue
            qx, qy = (min(max(q, -most), most) for q, most in ((qx, wide_in - 0.004), (qy, deep_in - 0.004)))  # fmt: skip
            spots.append((qx, qy, bed(qx, qy) + over * (1.2 - 2.0 * abs(t))))
        made.tube(spots, rng.uniform(0.0007, 0.0013), "straw", 1)
    # What is in it: a television of its time, lying askew, with its back up.
    lies = Matrix.Rotation(0.30, 3, "Z") @ Matrix.Rotation(0.16, 3, "Y") @ Matrix.Rotation(0.10, 3, "X")  # fmt: skip
    euler, middle = lies.to_euler(), Vector((-0.080, 0.020, 0.465))

    def on_it(size, px, py, pz, mat, bevel):
        # A box turns about the middle of its foot.
        spot = middle + lies @ Vector((px, py, pz - size[2] / 2))
        made.box(size, *spot, mat, bevel, tuple(euler))

    on_it((0.420, 0.340, 0.330), 0, 0, 0, "red", 0.018)
    # A groove where its two halves meet, its vents, the plate of whoever made it, its feet, that
    # are up, and the well its handle folds into.
    on_it((0.4216, 0.0030, 0.3316), 0, -0.080, 0, "black", 0.0)
    for k in range(9):
        on_it((0.150, 0.0050, 0.0050), 0.085, 0.040 + k * 0.0115, 0.1645, "black", 0.0)
    on_it((0.092, 0.042, 0.0050), -0.120, 0.085, 0.1645, "paper", 0.0004)
    for k in range(4):
        on_it((0.070 - 0.012 * (k % 3), 0.0022, 0.0006), -0.122, 0.098 - k * 0.0085, 0.1660, "stencil", 0.0)  # fmt: skip
    for px in (-0.165, 0.165):
        for py in (-0.045, 0.145):
            on_it((0.026, 0.026, 0.012), px, py, 0.1690, "black", 0.004)
    on_it((0.180, 0.030, 0.0016), 0.0, -0.125, 0.1652, "black", 0.003)
    on_it((0.150, 0.014, 0.012), 0.0, -0.125, 0.1680, "steel", 0.004)
    on_it((0.300, 0.012, 0.235), -0.040, -0.165, 0.010, "black", 0.020)


def eighties(y, mats, building):
    """The door of the room that isn't open yet: one of its leaves has been left ajar and
    its light comes out, with a sign over it that says so."""
    neon = {
        "pink": building.mats["neon"],
        "cyan": emission("neon cyan", (0.08, 0.72, 1.0), 7.0),
        "sun": emission("neon sun", (1.0, 0.30, 0.10), 6.0),
        "plum": material("eighties wall", (0.030, 0.012, 0.045), 0.60),
        "floor": material("eighties floor", (0.020, 0.012, 0.030), 0.10),
        "black": material("eighties cabinet", (0.014, 0.012, 0.018), 0.30),
        "board": material("sign board", (0.010, 0.009, 0.011), 0.35),
        "enamel": material("sign enamel", (0.560, 0.520, 0.430), 0.55),
        "ink": material("sign ink", (0.018, 0.015, 0.016), 0.85),
        "red": material("sign red", (0.300, 0.030, 0.090), 0.60),
        "steel": material("sign steel", (0.46, 0.46, 0.47), 0.30, 1.0),
        "strip": emission("door glow", (1.0, 0.10, 0.62), 1.6),
    }
    # -- the sign over the door: it looks to -X -----------------------------------
    sign = Ordinary(28.0 - 0.12, y, 2.56, -math.pi / 2, neon)
    sign.box((2.02, 0.034, 0.56), 0, -0.030, 0, "board", 0.006)
    for px in (-0.98, 0.98):
        for z in (0.04, 0.52):
            sign.rod(0.008, 0.010, px, -0.050, z, "steel", "Y", 18)
    for body, size, z, mat in (
        ("PRÓXIMAMENTE", 0.185, 0.355, "pink"),
        ("COMING SOON", 0.128, 0.130, "cyan"),
    ):
        made = sign.words(body, size, 0, -0.078, z, mat)
        made.data = made.data.copy()
        # The outline of each letter, bent out of one tube.
        made.data.dimensions, made.data.fill_mode = "3D", "FULL"
        made.data.extrude, made.data.offset = 0.0, 0.0
        made.data.bevel_depth, made.data.bevel_resolution = size * 0.026, 2
        made.data.space_character = 1.10
    for px in np.linspace(-0.82, 0.82, 7):
        for z in (0.300, 0.415, 0.095, 0.165):
            sign.rod(0.0028, 0.046, px, -0.056, z, "steel", "Y", 8)
    for px in (-0.70, 0.70):
        # Up to the ceiling, that is where it hangs from.
        sign.tube([(px, -0.012, 0.545), (px, -0.030, 0.62), (px, -0.030, 1.10), (px, -0.030, 1.64)], 0.0050, "steel", 6)  # fmt: skip
        sign.rod(0.022, 0.012, px, -0.030, 1.634, "steel", "Z", 24)
    # -- and an enamel plate on the leaf that is shut -----------------------------
    plate = Ordinary(27.93, y + 0.592, 1.50, -math.pi / 2, neon)
    plate.box((0.44, 0.006, 0.250), 0, -0.004, 0, "enamel", 0.0022)
    for px in (-0.205, 0.205):
        for z in (0.016, 0.234):
            plate.rod(0.0048, 0.003, px, -0.0085, z, "steel", "Y", 16)
    plate.words("SALA DE LOS OCHENTA", 0.0285, 0, -0.0078, 0.196, "ink", bold=0.0003)
    plate.words("THE EIGHTIES ROOM", 0.0205, 0, -0.0078, 0.158, "ink")
    plate.box((0.36, 0.0006, 0.0016), 0, -0.0076, 0.132, "red", 0.0)
    plate.words("EN OBRAS. ABRIMOS PRONTO.", 0.0175, 0, -0.0078, 0.098, "red")
    plate.words("Under construction. Opening soon.", 0.0150, 0, -0.0078, 0.062, "ink")
    # -- what there is behind: enough for whoever puts an eye to the gap ----------
    box("eighties", (2.6, 3.4, 0.02), at(29.42, y, -0.005), neon["floor"], 0.0)
    box("eighties", (0.04, 3.4, 2.7), at(30.72, y, 0), neon["plum"], 0.0)
    for side in (-1, 1):
        box("eighties", (2.6, 0.04, 2.7), at(29.42, y + side * 1.70, 0), neon["plum"], 0.0)
        box("eighties", (0.04, 0.52, 2.7), at(28.14, y + side * 1.45, 0), neon["plum"], 0.0)
    box("eighties", (2.6, 3.4, 0.04), at(29.42, y, 2.70), neon["plum"], 0.0)
    box("eighties", (0.04, 2.4, 0.30), at(28.14, y, 2.40), neon["plum"], 0.0)
    wall = Ordinary(30.70, y, 0, -math.pi / 2, neon)
    # A sun that goes down over a city, all of it tube.
    middle, big = (-0.10, 1.30), 0.62
    for n, z in enumerate((0.0, 0.10, 0.19, 0.27, 0.345, 0.42, 0.49)):
        half = math.sqrt(max(big * big - z * z, 0.0))
        wall.rod(0.0075, 2 * half, middle[0], -0.030, middle[1] + z, "sun" if n > 2 else "pink", "X", 10)  # fmt: skip
    arc = [
        (middle[0] + big * math.cos(a), -0.030, middle[1] + big * math.sin(a))
        for a in np.linspace(0, math.pi, 33)
    ]
    wall.tube(arc, 0.0085, "sun", 3)
    line, tall = [], (0.22, 0.42, 0.42, 0.30, 0.60, 0.60, 0.34, 0.50, 0.50, 0.20, 0.38, 0.38, 0.16)
    for k, high in enumerate(tall):
        x0 = -1.52 + k * (3.04 / len(tall))
        line += [(x0, 0.78 + high), (x0 + 3.04 / len(tall), 0.78 + high)]
    for (x0, z0), (x1, z1) in zip(line, line[1:]):
        if (x0, z0) == (x1, z1):
            continue
        long, axis = math.dist((x0, z0), (x1, z1)), "X" if abs(x1 - x0) > abs(z1 - z0) else "Z"
        wall.rod(0.0065, long + 0.010, (x0 + x1) / 2, -0.055, (z0 + z1) / 2, "cyan", axis, 10)
    # The floor, in squares of light that go away.
    for k in range(9):
        box(
            "eighties",
            (2.5, 0.010, 0.004),
            at(29.42, y - 1.60 + k * 0.40, 0.015),
            neon["pink"],
            0.0,
        )
    for k in range(6):
        box("eighties", (0.010, 3.3, 0.004), at(28.40 + k * 0.42, y, 0.015), neon["pink"], 0.0)
    # And a machine of the ones that ate coins, waiting for them.
    _arcade(Ordinary(30.05, y - 0.62, 0, -math.pi / 2 + 0.42, neon), neon)


def _arcade(made, neon):
    side = [(-0.38, 0.0), (0.36, 0.0), (0.36, 1.72), (-0.30, 1.78), (-0.34, 1.56), (-0.10, 1.48), (-0.16, 1.06), (-0.46, 0.94), (-0.46, 0.84), (-0.34, 0.78)]  # fmt: skip
    for px in (-0.31, 0.31):
        verts = [(px + dx, py, z) for dx in (-0.010, 0.010) for py, z in side]
        n = len(side)
        faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
        faces += [(k, k + n, (k + 1) % n + n, (k + 1) % n) for k in range(n)]
        made._set(add("arcade", _mesh("arcade", verts, faces, neon["black"]), None, bevel=0.003))
        edge = [(px, py - 0.004, z) for py, z in side[3:]]
        for a, b in zip(edge, edge[1:]):
            made.tube([a, b], 0.0040, "pink", 2)
    made.box((0.60, 0.62, 0.86), 0, 0.03, 0.0, "black", 0.0)
    made.box((0.60, 0.30, 0.90), 0, 0.20, 0.86, "black", 0.0)
    made.box((0.60, 0.026, 0.50), 0, -0.125, 1.02, "black", 0.0, (-0.14, 0, 0))
    made.box((0.46, 0.004, 0.36), 0, -0.142, 1.09, "strip", 0.0, (-0.14, 0, 0))
    made.box((0.58, 0.012, 0.150), 0, -0.312, 1.600, "sun", 0.0, (0.20, 0, 0))
    # A figure of its own, in squares.
    figure = (
        "..#..#..",
        "...##...",
        "..####..",
        ".##..##.",
        "########",
        "#.####.#",
        "#.#..#.#",
        "...##...",
    )
    for row, line in enumerate(figure):
        for k, dot in enumerate(line):
            if dot == "#":
                z = 1.345 - row * 0.022
                made.box((0.0200, 0.003, 0.0200), -0.077 + k * 0.022, -0.149 + (z - 1.27) * 0.141, z, "cyan", 0.0, (-0.14, 0, 0))  # fmt: skip
    made.box((0.60, 0.30, 0.020), 0, -0.31, 0.930, "black", 0.004, (0.20, 0, 0))
    made.rod(0.0060, 0.070, -0.16, -0.330, 0.985, "steel", "Z", 12)
    made.lathe([(0.0, -0.018), (0.014, -0.010), (0.018, 0.0), (0.014, 0.010), (0, 0.018)], -0.16, -0.330, 1.030, "sun", steps=20)  # fmt: skip
    for k in range(3):
        made.rod(
            0.0150, 0.012, 0.04 + k * 0.060, -0.330, 0.955, ("sun", "cyan", "pink")[k], "Z", 18
        )
