"""What several of the pieces have: screws, gears, springs and plates with holes."""

import math

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from shapes import _mesh, add, lathe, material, smooth, text

# Who made all of it: nobody. The one place where the name is written.
MAKER = "SLX"


def turned(way, up="Y"):
    """The rotation that takes +Z to `way`."""
    return Vector(way).to_track_quat("Z", up).to_euler()


class Facing:
    """Everything made inside goes round, by `angle`, the upright line through
    `centre`: it is easier to put a thing together square on."""

    def __init__(self, centre, angle):
        self.centre, self.turn = Vector(centre), Matrix.Rotation(angle, 3, "Z")

    def __enter__(self):
        self.before = set(bpy.data.objects)

    def __exit__(self, *_wrong):
        for obj in set(bpy.data.objects) - self.before:
            if obj.parent:
                # It goes with what it hangs from.
                continue
            obj.location = self.centre + self.turn @ (Vector(obj.location) - self.centre)
            if obj.rotation_mode == "QUATERNION":
                obj.rotation_quaternion = self.turn.to_quaternion() @ obj.rotation_quaternion
            else:
                obj.rotation_euler = (self.turn @ obj.rotation_euler.to_matrix()).to_euler()


def screw(mat, at, r=0.0030, way=(0, 0, 1), spin=0.4, high=None):
    """A cheese head with its slot, turned as whoever drove it left it."""
    high = high or r * 0.62
    slot, deep, steps = r * 0.20, high * 0.55, 40
    e = r * 0.14
    body = lathe(
        "screw",
        [(r, 0), (r, high - e), (r - e, high), (0, high)],
        mat,
        at,
        steps=steps,
    )
    body.rotation_euler = (Vector(way).to_track_quat("Z", "Y") @ _about_z(spin)).to_euler()
    cut = bpy.data.meshes.new("slot")
    shape = bmesh.new()
    bmesh.ops.create_cube(shape, size=1.0)
    bmesh.ops.scale(shape, vec=(r * 2.4, slot, deep * 2), verts=shape.verts)
    bmesh.ops.translate(shape, vec=(0, 0, high), verts=shape.verts)
    shape.to_mesh(cut)
    shape.free()
    _cut(body, cut)
    return body


def _about_z(angle):
    return Matrix.Rotation(angle, 3, "Z").to_quaternion()


def _cut(obj, mesh):
    """Takes `mesh`, which stands where `obj` does, out of it."""
    tool = bpy.data.objects.new("cut", mesh)
    tool.matrix_world = obj.matrix_world.copy()
    tool.location, tool.rotation_euler = obj.location, obj.rotation_euler
    tool.hide_render = True
    bpy.context.collection.objects.link(tool)
    made = obj.modifiers.new("Cut", "BOOLEAN")
    made.object, made.operation, made.solver = tool, "DIFFERENCE", "EXACT"
    return tool


def outline_plate(name, outline, holes, thick, mat, at, rot=(0, 0, 0), bevel=0.0006):
    """A plate cut to `outline`, points in X and Y, with its `holes`: a round one
    is (x, y, radius), and any other, a list of points. From nought up to
    `thick`."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.fill_mode = "2D", "BOTH"
    curve.extrude, curve.bevel_depth = thick / 2 - bevel, bevel
    curve.bevel_resolution, curve.offset = 2, -bevel

    def loop(points):
        line = curve.splines.new("POLY")
        line.points.add(len(points) - 1)
        for point, (x, y) in zip(line.points, points):
            point.co = (x, y, 0, 1)
        line.use_cyclic_u = True

    loop(outline)
    for hole in holes:
        if isinstance(hole, list):
            loop(list(reversed(hole)))
            continue
        x, y, r = hole
        steps = max(24, min(int(r * 6000), 96))
        loop(
            [
                (
                    x + r * math.cos(2 * math.pi * k / steps),
                    y - r * math.sin(2 * math.pi * k / steps),
                )
                for k in range(steps)
            ]
        )
    flat = bpy.data.objects.new(name, curve)
    mesh = bpy.data.meshes.new_from_object(flat)
    bpy.data.objects.remove(flat)
    mesh.transform(Matrix.Translation((0, 0, thick / 2)))
    mesh.materials.clear()
    mesh.materials.append(mat)
    return add(name, smooth(mesh, 35), None, at, rot)


def name_plate(size, words, tall, at, rot, brass):
    """A black field with thick pale letters in a frame of brass: engraved in the
    brass itself, by a torch nobody reads them."""

    def plain(name, colour, rough):
        return bpy.data.materials.get(name) or material(name, colour, rough)

    wide, high = size
    out = Euler(rot).to_matrix() @ Vector((0, 0, 1))
    outline_plate("plate", rounded(wide, high, high * 0.12), [], 0.0008, brass, at, rot, 0.0002)
    field = rounded(wide - high * 0.18, high * 0.82, high * 0.06)
    black = plain("plate black", (0.012, 0.011, 0.010), 0.42)
    outline_plate("plate field", field, [], 0.0010, black, at, rot, 0.0001)
    pale = plain("plate letters", (0.66, 0.60, 0.46), 0.55)
    place = Vector(at) + out * 0.00103
    text("plate words", words, tall, pale, place, rot, tall * 0.014)


def rounded(wide, deep, corner, steps=8):
    """The outline of a rectangle with round corners, round its middle."""
    found = []
    for sx, sy, start in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for k in range(steps + 1):
            a = math.radians(start + 90 * k / steps)
            found.append(
                (
                    sx * (wide / 2 - corner) + corner * math.cos(a),
                    sy * (deep / 2 - corner) + corner * math.sin(a),
                )
            )
    return found


def key_cap(at, wide, deep, mat, rot, high=0.0106):
    """A key, wider at its foot, and its top a little hollow where the finger
    goes."""
    less = high * 0.20
    verts, faces = [], []
    for w, d, z in (
        (wide, deep, 0.0),
        (wide - less * 1.4, deep - less * 1.4, high * 0.86),
        (wide - less * 2, deep - less * 2, high),
    ):
        verts += [(px, py, z) for px, py in rounded(w, d, high * (0.26 if z else 0.15), 4)]
    count = len(verts) // 3
    for ring in range(2):
        for k in range(count):
            a, b = ring * count + k, ring * count + (k + 1) % count
            faces.append((a, b, b + count, a + count))
    n = len(verts)
    verts.append((0, 0, high * 0.96))
    faces += [(2 * count + k, 2 * count + (k + 1) % count, n) for k in range(count)]
    return add("key", smooth(_mesh("key", verts, faces), 50), mat, at, rot)


def gear(name, radius, teeth, thick, mat, at, rot=(0, 0, 0), bore=0.0, holes=0):
    """A spur gear, its teeth as tall as they are wide."""
    deep = 2 * math.pi * radius / teeth * 0.62
    outline = []
    for k in range(teeth):
        for share, r in ((0.0, -0.5), (0.20, 0.5), (0.45, 0.5), (0.65, -0.5)):
            a = 2 * math.pi * (k + share) / teeth
            outline.append(((radius + r * deep) * math.cos(a), (radius + r * deep) * math.sin(a)))
    cut = [(0, 0, bore)] if bore else []
    for k in range(holes):
        a = 2 * math.pi * k / holes
        cut.append((radius * 0.60 * math.cos(a), radius * 0.60 * math.sin(a), radius * 0.17))
    return outline_plate(name, outline, cut, thick, mat, at, rot, min(0.0003, deep * 0.12))


def rack(name, long, pitch, wide, tall, mat, at, rot=(0, 0, 0)):
    """A straight bar with teeth on top, along X from its middle."""
    count = int(long / pitch)
    outline = [(-long / 2, -tall), (long / 2, -tall)]
    for k in reversed(range(count)):
        left = -long / 2 + k * pitch
        for share, up in ((0.90, 0.0), (0.68, 1.0), (0.42, 1.0), (0.20, 0.0)):
            outline.append((left + share * pitch, up * pitch * 0.62))
    turn = Matrix.Rotation(math.pi / 2, 4, "X")
    made = outline_plate(name, outline, [], wide, mat, at, rot, pitch * 0.06)
    made.data.transform(turn)
    made.data.transform(Matrix.Translation((0, wide / 2, 0)))
    return made


def helix(name, radius, turns, tall, wire, mat, at, rot=(0, 0, 0), steps=20, ends=0.0):
    """A coil spring along Z, or a winding if its wire has no gaps; `ends`, how
    much of a turn lies flat at each end."""
    points, count = [], int(turns * steps)
    for k in range(count + 1):
        a = 2 * math.pi * k / steps
        share = k / count
        if ends:
            flat = ends / turns
            share = min(max((share - flat) / (1 - 2 * flat), 0.0), 1.0)
        points.append((radius * math.cos(a), radius * math.sin(a), share * tall))
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", wire, 3
    line = curve.splines.new("POLY")
    line.points.add(len(points) - 1)
    for point, place in zip(line.points, points):
        point.co = (*place, 1)
    curve.use_fill_caps = True
    curve.materials.append(mat)
    obj = bpy.data.objects.new(name, curve)
    obj.location, obj.rotation_euler = at, rot
    bpy.context.collection.objects.link(obj)
    for spline in curve.splines:
        spline.use_smooth = True
    return obj


def coiled(name, path, radius, wire, pitch, mat):
    """A telephone's cord: a coil that goes along a smooth line through `path`,
    a little looser here and tighter there."""
    points = np.array([tuple(p) for p in path])
    ends = np.vstack([2 * points[0] - points[1], points, 2 * points[-1] - points[-2]])
    line = []
    for k in range(1, len(ends) - 2):
        a, b, c, d = ends[k - 1 : k + 3]
        for t in np.linspace(0, 1, 60, endpoint=False):
            line.append(
                0.5
                * (
                    2 * b
                    + (c - a) * t
                    + (2 * a - 5 * b + 4 * c - d) * t**2
                    + (3 * b - a - 3 * c + d) * t**3
                )
            )
    line = np.array(line)
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    steps = 14
    count = int(far[-1] / pitch * steps)
    spots = np.linspace(0, far[-1], count)
    middle = np.stack([np.interp(spots, far, line[:, n]) for n in range(3)], axis=1)
    ahead = np.gradient(middle, axis=0)
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    side = np.cross(ahead, [0, 0, 1.0])
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-6)
    up = np.cross(side, ahead)
    loose = 1 + 0.22 * np.sin(spots * 31) + 0.12 * np.sin(spots * 77 + 1)
    angle = 2 * math.pi * np.cumsum(1 / loose) / steps
    # It comes out straight at both ends.
    wound = radius * np.clip(np.minimum(spots, far[-1] - spots) / 0.012, 0.05, 1)[:, None]
    around = middle + wound * (np.cos(angle)[:, None] * side + np.sin(angle)[:, None] * up)
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", wire, 2
    spline = curve.splines.new("POLY")
    spline.points.add(count - 1)
    spline.points.foreach_set("co", np.hstack([around, np.ones((count, 1))]).ravel())
    spline.use_smooth = True
    curve.use_fill_caps = True
    curve.materials.append(mat)
    made = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(made)
    return made


def swept(name, outline, path, mat, closed=False):
    """An `outline` (across, up) carried along `path`, flat on the ground."""
    verts, faces, count = [], [], len(outline)
    points = [Vector(p) for p in path]
    for k, here in enumerate(points):
        before = points[k - 1] if k or closed else here
        after = points[(k + 1) % len(points)] if k + 1 < len(points) or closed else here
        ahead = (after - before).normalized()
        aside = Vector((ahead.y, -ahead.x, 0)).normalized()
        verts += [here + aside * a + Vector((0, 0, up)) for a, up in outline]
    last = len(points) if closed else len(points) - 1
    for k in range(last):
        n = (k + 1) % len(points)
        for j in range(count):
            i = (j + 1) % count
            faces.append((k * count + j, k * count + i, n * count + i, n * count + j))
    if not closed:
        faces += [tuple(range(count)), tuple(reversed(range((last) * count, (last + 1) * count)))]
    mesh = _mesh(name, verts, faces)
    shape = bmesh.new()
    shape.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(shape, faces=shape.faces)
    shape.to_mesh(mesh)
    shape.free()
    return add(name, smooth(mesh, 35), mat)
