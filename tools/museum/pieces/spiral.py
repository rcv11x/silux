"""The spiral staircase of the courtyard, up to its balcony: cast iron painted bottle green,
with steps one sees through, an S in each riser and a handrail in one piece from the floor
to the railing above.

    tools/museum/blender.sh tools/museum/render_piece.py spiral OUT.png

Where it stands, how far it goes round and how high is `plan.SPIRAL`, the same `floors.rs`
walks on.
"""

import math

import bmesh
import bpy
import numpy as np
import plan
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt
from shapes import add, lathe, material, rod, tube

from pieces.great_sketches import shot

SHOT = shot((3.6, -3.4, 1.62), (0.0, 0.0, 1.9), 26)
STEPS = 22
# How thick a step is, how far it goes under the next one, and how high the handrail is.
THICK, UNDER, RAIL = 0.014, 0.030, 0.94


def _cast(name, outlines, thick, mat):
    """A plate cast with holes: the first outline is its edge, and the rest are cut out.
    Its edges are a little round, as they come out of the sand."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.fill_mode = "2D", "BOTH"
    curve.extrude, curve.bevel_depth = thick / 2 - 0.0016, 0.0016
    # Cut once: twice, its edges alone were half of what the balcony has.
    curve.bevel_resolution = 0
    outlines = [_in_steps(outlines[0]), *outlines[1:]]
    for outline in outlines:
        line = curve.splines.new("POLY")
        line.points.add(len(outline) - 1)
        for point, (x, y) in zip(line.points, outline):
            point.co = (x, y, 0.0, 1.0)
        line.use_cyclic_u = True
    flat = bpy.data.objects.new(name, curve)
    mesh = bpy.data.meshes.new_from_object(flat)
    bpy.data.objects.remove(flat)
    _evened(mesh)
    mesh.materials.clear()
    mesh.materials.append(mat)
    # Two holes that touch, and it fills them instead of what is between them.
    whole = _area(outlines[0]) - sum(_area(hole) for hole in outlines[1:])
    top = sum(face.area for face in mesh.polygons if face.normal.z > 0.99)
    assert 0.9 < top / whole < 1.1, f"{name}: {top / whole:.0%} of its plate"
    return mesh


def _in_steps(outline, each=0.050):
    """The same outline with no side longer than that: along the whole of a step, its edge was
    a strip in a box as big as the step, that every ray near it had to try."""
    found = []
    for (a, b), (c, d) in zip(outline, [*outline[1:], outline[0]]):
        many = max(math.ceil(math.hypot(c - a, d - b) / each), 1)
        found += [(a + (c - a) * k / many, b + (d - b) * k / many) for k in range(many)]
    return found


def _evened(mesh, each=0.030):
    """Its two faces in triangles as even as they can be, with a corner every `each` inside:
    filled in, they are splinters from side to side, that a ray has to try one by one and the
    light goes along in streaks."""
    made = bmesh.new()
    made.from_mesh(mesh)
    for side in (-1, 1):
        # By where they are and not by where they look: those with no surface look nowhere.
        end = max(vert.co.z * side for vert in made.verts)
        flat = {face for face in made.faces if all(end - vert.co.z * side < 1e-6 for vert in face.verts)}  # fmt: skip
        edges = [edge for edge in {edge for face in flat for edge in face.edges} if sum(face in flat for face in edge.link_faces) == 1]  # fmt: skip
        verts = list({vert for edge in edges for vert in edge.verts})
        verts.sort(key=lambda vert: vert.index)
        number, high = {vert: k for k, vert in enumerate(verts)}, verts[0].co.z
        rim = np.array([vert.co.xy for vert in verts])
        ends = np.array([[number[vert] for vert in edge.verts] for edge in edges])
        a, b = rim[ends[:, 0]], rim[ends[:, 1]]

        def within(p, a=a, b=b):
            # On how many of its edges what goes from there along x falls.
            over = (a[:, 1] > p[:, None, 1]) != (b[:, 1] > p[:, None, 1])
            with np.errstate(divide="ignore", invalid="ignore"):
                x = a[:, 0] + (p[:, None, 1] - a[:, 1]) * (b - a)[:, 0] / (b - a)[:, 1]
            return (over & (p[:, None, 0] < x)).sum(axis=1) % 2 == 1

        low, up = rim.min(axis=0), rim.max(axis=0)
        x, y = (np.arange(p + each / 2, q, each) for p, q in zip(low, up))
        inner = np.stack(np.meshgrid(x, y), axis=-1).reshape(-1, 2)
        apart = np.linalg.norm(inner[:, None] - rim[None], axis=2).min(axis=1)
        inner = inner[within(inner) & (apart > each * 0.3)]
        points = [Vector(p) for p in (*rim, *inner)]
        there, _edges, faces, was, _e, _f = delaunay_2d_cdt(points, ends.tolist(), [], 0, 1e-7)
        there = np.array(there)
        faces = np.array(faces)[within(there[faces].mean(axis=1))]
        bmesh.ops.delete(made, geom=list(flat), context="FACES_ONLY")
        corners = [verts[old[0]] if old and old[0] < len(verts) else made.verts.new((*p, high)) for p, old in zip(there, was)]  # fmt: skip
        for face in faces:
            made.faces.new([corners[k] for k in (face if side > 0 else face[::-1])]).smooth = False
    made.normal_update()
    made.to_mesh(mesh)
    made.free()


def _area(outline):
    x, y = np.array(outline).T
    return abs((x * np.roll(y, -1) - np.roll(x, -1) * y).sum()) / 2


def _ring(x, y, r, steps=14, stretch=1.0, turn=0.0):
    found = []
    for k in range(steps):
        a = 2 * math.pi * k / steps
        px, py = r * stretch * math.cos(a), r * math.sin(a)
        found.append(
            (
                x + px * math.cos(turn) - py * math.sin(turn),
                y + px * math.sin(turn) + py * math.cos(turn),
            )
        )
    return found


def _leaf(x, y, long, wide, turn, steps=8):
    """A pointed hole, as two arcs that meet at both ends."""
    half = [
        (long * (k / steps - 0.5), wide / 2 * math.sin(math.pi * k / steps))
        for k in range(steps + 1)
    ]
    outline = half + [(px, -py) for px, py in half[-2:0:-1]]
    cos, sin = math.cos(turn), math.sin(turn)
    return [(x + px * cos - py * sin, y + px * sin + py * cos) for px, py in outline]


def tread(near, far, wide):
    """What a step is, from above: a slice with its nose round, and holes that get bigger as
    it does. `wide`, how much of the way round it takes."""
    low, high = -wide / 2 - UNDER / far, wide / 2
    arc = lambda r, a, b, n: [  # noqa: E731
        (r * math.cos(a + (b - a) * k / n), r * math.sin(a + (b - a) * k / n)) for k in range(n + 1)
    ]
    edge = arc(far, low, high, 18) + arc(near, high, low, 6)
    holes = []
    r = near + 0.17
    while r < far - 0.085:
        # Flowers of four leaves, as many to a row as there is room for.
        size = 0.030 + 0.018 * (r - near) / (far - near)
        room = r * (high - low) - 0.055
        many = max(int(room / (size * 2.35)), 1)
        for k in range(many):
            a = (low + high) / 2 + (k - (many - 1) / 2) * size * 2.35 / r
            x, y = r * math.cos(a), r * math.sin(a)
            for quarter in range(4):
                turn = a + math.pi / 4 + quarter * math.pi / 2
                px, py = x + size * 0.66 * math.cos(turn), y + size * 0.66 * math.sin(turn)
                holes.append(_leaf(px, py, size * 0.88, size * 0.46, turn))
            holes.append(_ring(x, y, size * 0.10, 8))
        r += size * 2.35
    # A row of beads by its outer edge.
    many = int(far * (high - low) / 0.030)
    for k in range(many):
        a = low + (high - low) * (k + 0.5) / many
        holes.append(_ring((far - 0.034) * math.cos(a), (far - 0.034) * math.sin(a), 0.0062, 8))
    return [edge, *holes]


def riser(long, tall):
    """What closes the front of a step: bars, and in the middle an S in its ring."""
    edge = [(-long / 2, 0), (long / 2, 0), (long / 2, tall), (-long / 2, tall)]
    holes, middle, ring = [], tall / 2, tall * 0.40
    each, x = 0.030, ring + 0.018
    while x < long / 2 - 0.030:
        for side in (-1, 1):
            holes.append(
                _leaf(side * (x + each / 2 - 0.006), middle, tall * 0.70, 0.015, math.pi / 2, 7)
            )
        x += each
    # Round the S, what is left of the disc: its two halves, each hollowed by a stroke.
    thick, r = tall * 0.075, tall * 0.155
    for turned in (0, math.pi):
        outer = [
            (ring * math.cos(a), ring * math.sin(a))
            for a in np.linspace(-0.42 * math.pi, 0.42 * math.pi, 15)
        ]
        inner = []
        for a in np.linspace(0.42 * math.pi, -0.42 * math.pi, 15):
            y = ring * math.sin(a)
            # The S as a wave as wide as its stroke.
            wave = r * math.sin(-y / ring * math.pi * 0.95)
            inner.append((wave + thick * 1.25, y * 0.93))
        half = outer + inner
        cos, sin = math.cos(turned), math.sin(turned)
        holes.append([(px * cos - py * sin, middle + px * sin + py * cos) for px, py in half])
    return [edge, *holes]


class Spiral:
    """Round a post at `at`: its first step looks where `begins` says, and it goes to the left
    going up. All in the scene's own metres."""

    def __init__(self, at, near, far, begins, goes, rises, off=0.0):
        """`off`, how much of the last turn has no railing, for one to get off it there."""
        self.at, self.far, self.near = Vector(at), far, near
        self.begins, self.each, self.ends = begins, goes / STEPS, 1 - off / goes
        self.up = rises / STEPS
        self.iron = material("stair iron", (0.018, 0.050, 0.038), 0.36)
        self.wood = material("stair rail", (0.085, 0.036, 0.016), 0.26)
        self.brass = material("stair brass", (0.62, 0.42, 0.17), 0.24, 1.0)
        self.post(rises)
        self.steps()
        self.railing(rises)

    def on(self, r, angle, z):
        return self.at + Vector((r * math.cos(angle), r * math.sin(angle), z))

    def post(self, rises):
        tall = rises + RAIL + 0.10
        foot = [(0.150, 0.0), (0.150, 0.018), (0.128, 0.030), (0.108, 0.034), (0.096, 0.060), (0.060, 0.078), (0.045, 0.110)]  # fmt: skip
        lathe("stair foot", foot, self.iron, self.at, steps=40)
        rod("stair post", 0.044, tall - 0.10, self.at + Vector((0, 0, tall / 2 + 0.05)), self.iron, "Z", 0.002, 32)  # fmt: skip
        top = [(0.044, 0.0), (0.062, 0.006), (0.062, 0.016), (0.040, 0.026), (0.034, 0.040), (0.058, 0.066), (0.064, 0.092), (0.052, 0.122), (0.022, 0.140), (0.0, 0.146)]  # fmt: skip
        lathe("stair finial", top, self.brass, self.at + Vector((0, 0, tall)), steps=40)

    def steps(self):
        plate = _cast("stair tread", tread(self.near, self.far, self.each), THICK, self.iron)
        # From the post to the rail: straight, and not round, with the next step over it.
        long, tall = self.far - self.near - 0.06, self.up - THICK
        front = _cast("stair riser", riser(long, tall), 0.008, self.iron)
        sleeve = [(0.045, 0.0), (0.066, 0.004), (0.070, 0.018), (0.058, 0.030), (0.058, self.up - 0.034), (0.070, self.up - 0.022), (0.066, self.up - 0.008), (0.045, self.up - 0.004)]  # fmt: skip
        for k in range(STEPS):
            angle, z = self.begins + (k + 0.5) * self.each, (k + 1) * self.up
            add("stair tread", plate, None, self.on(0, 0, z - THICK / 2), (0, 0, angle))
            lathe("stair sleeve", sleeve, self.iron, self.on(0, 0, k * self.up), steps=32)
            # Under its front edge.
            edge = self.begins + k * self.each
            turn = Matrix.Rotation(edge, 3, "Z") @ Matrix.Rotation(math.pi / 2, 3, "X")
            middle = self.on((self.near + self.far) / 2, edge, k * self.up)
            add("stair riser", front, None, middle, turn.to_euler())
            # And a rib under it, that is what carries it to the post.
            ends = [self.on(0.06, angle, z - 0.055), self.on(self.far * 0.55, angle, z - 0.034), self.on(self.far - 0.02, angle, z - 0.018)]  # fmt: skip
            tube("stair rib", ends, 0.0075, self.iron, 6)

    def railing(self, rises):
        """Two bars to a step, one with a ring round it, and over them the handrail, that
        starts in a scroll and ends where the balcony's begins."""
        r = self.far - 0.028
        for k in range(math.floor(STEPS * 2 * self.ends)):
            angle = self.begins + (k + 0.5) * self.each / 2
            step = (k // 2 + 1) * self.up
            top = (k + 0.5) / (STEPS * 2) * rises + self.up * 0.5 + RAIL
            low, high = self.on(r, angle, step - 0.02), self.on(r, angle, top)
            tall = high.z - low.z
            rod("stair bar", 0.0075, tall, (low + high) / 2, self.iron, "Z", 0.001, 12)
            boss = [
                (0.0075, 0.0),
                (0.0150, 0.006),
                (0.0175, 0.014),
                (0.0150, 0.022),
                (0.0075, 0.028),
            ]
            lathe("stair boss", boss, self.iron, low + Vector((0, 0, 0.018)), steps=16)
            if k % 2:
                points = [self.on(r, angle, 0) + Vector((0, 0, high.z - self.at.z - 0.20)) + 0.045 * Vector((-math.sin(angle) * math.cos(a), math.cos(angle) * math.cos(a), math.sin(a))) for a in np.linspace(0, 2 * math.pi, 13)]  # fmt: skip
                tube("stair ring", points, 0.0050, self.iron, 4)
        way = []
        for k in range(STEPS * 4 + 1):
            share = self.ends * k / (STEPS * 4)
            way.append(
                self.on(
                    r, self.begins + share * self.each * STEPS, share * rises + self.up * 0.5 + RAIL
                )
            )
        # The scroll it starts with, that comes down and turns on itself.
        first, back = way[0], Vector((math.sin(self.begins), -math.cos(self.begins), 0.0))
        aside = Vector((math.cos(self.begins), math.sin(self.begins), 0.0))
        curl = []
        for k in range(15):
            a, wide = math.pi * 1.6 * k / 14, 0.095 * (1 - 0.55 * k / 14)
            curl.append(first + back * (0.10 + wide * math.sin(a)) + aside * (0.095 - wide * math.cos(a) - 0.0) + Vector((0, 0, -0.030 * min(a, 1.0))))  # fmt: skip
        tube("stair handrail", [*reversed(curl), *way], 0.0225, self.wood, 8)
        under = [point - Vector((0, 0, 0.026)) for point in way]
        tube("stair flat", under, 0.0070, self.iron, 6)


def build(at):
    """By itself, to be looked at."""
    x, y, z = at
    _x, _y, near, far, begins, goes, rises = plan.SPIRAL
    Spiral((x, y, z), near, far, math.radians(begins), math.radians(goes), rises)
