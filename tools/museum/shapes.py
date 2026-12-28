"""The shapes and materials the museum is made of, over Blender's Python.

Metres everywhere. A shape made here has its edges rounded: no real object
has a perfectly sharp one, and the light on a round edge is what gives it
its size.
"""

import math

import bmesh
import bpy
from mathutils import Vector

# -- materials ----------------------------------------------------------------


def material(name, colour, rough=0.5, metal=0.0):
    """A plain surface; `colour`, a grey or three linear channels."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes["Principled BSDF"]
    rgb = (colour,) * 3 if isinstance(colour, float) else colour
    shader.inputs["Base Color"].default_value = (*rgb, 1.0)
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
    return mat


def _empty(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    return mat, mat.node_tree.nodes, mat.node_tree.links


def emission(name, colour, strength):
    mat, nodes, links = _empty(name)
    glow = nodes.new("ShaderNodeEmission")
    glow.inputs["Color"].default_value = (*colour, 1.0)
    glow.inputs["Strength"].default_value = strength
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(glow.outputs[0], out.inputs["Surface"])
    return mat


def _reflection(nodes, links):
    """How much a pane reflects at each angle. Light goes straight through
    these panes, so both sides of a face are air to glass; the node takes the
    back of one as the way out of the glass, and past 42 degrees reflects
    everything. The inverse index on the back undoes it."""
    side = nodes.new("ShaderNodeNewGeometry")
    index = nodes.new("ShaderNodeMapRange")
    index.inputs["To Min"].default_value = 1.5
    index.inputs["To Max"].default_value = 1 / 1.5
    links.new(side.outputs["Backfacing"], index.inputs["Value"])
    angle = nodes.new("ShaderNodeFresnel")
    links.new(index.outputs["Result"], angle.inputs["IOR"])
    return angle.outputs[0]


def thin_glass(name, tint=(0.97, 0.99, 0.98), rough=0.0, silvered=None, dusty=0.0):
    """Glass that reflects and lets light straight through: no refraction,
    so no caustics to wait for. `silvered`, two heights in the object's own
    metres: clear under the first, a mirror over the second. `dusty`, how
    much of a light that crosses it stays on it: what shows a beam's round
    edge on a pane."""
    mat, nodes, links = _empty(name)
    clear = nodes.new("ShaderNodeBsdfTransparent")
    clear.inputs["Color"].default_value = (*tint, 1.0)
    shine = nodes.new("ShaderNodeBsdfGlossy")
    shine.inputs["Roughness"].default_value = rough
    pane = nodes.new("ShaderNodeMixShader")
    links.new(_reflection(nodes, links), pane.inputs[0])
    links.new(clear.outputs[0], pane.inputs[1])
    links.new(shine.outputs[0], pane.inputs[2])
    last = pane
    if dusty:
        # Seen from either side: half of it scatters back, half goes on.
        film, back, on = (
            nodes.new(f"ShaderNode{kind}")
            for kind in ("MixShader", "BsdfDiffuse", "BsdfTranslucent")
        )
        film.inputs[0].default_value = 0.5
        links.new(back.outputs[0], film.inputs[1])
        links.new(on.outputs[0], film.inputs[2])
        last = nodes.new("ShaderNodeMixShader")
        last.inputs[0].default_value = dusty
        links.new(pane.outputs[0], last.inputs[1])
        links.new(film.outputs[0], last.inputs[2])
    if silvered:
        where = nodes.new("ShaderNodeTexCoord")
        axes = nodes.new("ShaderNodeSeparateXYZ")
        links.new(where.outputs["Object"], axes.inputs[0])
        height = nodes.new("ShaderNodeMapRange")
        height.interpolation_type = "SMOOTHSTEP"
        height.inputs["From Min"].default_value = silvered[0]
        height.inputs["From Max"].default_value = silvered[1]
        links.new(axes.outputs["Z"], height.inputs["Value"])
        mirror = nodes.new("ShaderNodeBsdfGlossy")
        mirror.inputs["Color"].default_value = (0.30, 0.28, 0.26, 1.0)
        mirror.inputs["Roughness"].default_value = 0.12
        last = nodes.new("ShaderNodeMixShader")
        links.new(height.outputs["Result"], last.inputs[0])
        links.new(pane.outputs[0], last.inputs[1])
        links.new(mirror.outputs[0], last.inputs[2])
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(last.outputs[0], out.inputs["Surface"])
    return mat


def haze(name, density, forward=0.3):
    mat, nodes, links = _empty(name)
    scatter = nodes.new("ShaderNodeVolumeScatter")
    scatter.inputs["Density"].default_value = density
    scatter.inputs["Anisotropy"].default_value = forward
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(scatter.outputs[0], out.inputs["Volume"])
    return mat


# -- shapes -------------------------------------------------------------------


def add(name, mesh, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, segments=3):
    """An object of `mesh`, which several can share."""
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location, obj.rotation_euler = loc, rot
    if mat is not None and not mesh.materials:
        mesh.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, segments, "ANGLE"
        mod.harden_normals = True
    return obj


def smooth(mesh, degrees=40):
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=math.radians(degrees))
    return mesh


def _mesh(name, verts, faces, mat=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    if mat is not None:
        mesh.materials.append(mat)
    return mesh


def box(name, size, loc, mat, bevel=0.003, rot=(0, 0, 0)):
    """`loc` is the middle of its base."""
    x, y, z = size[0] / 2, size[1] / 2, size[2]
    verts = [
        (-x, -y, 0),
        (x, -y, 0),
        (x, y, 0),
        (-x, y, 0),
        (-x, -y, z),
        (x, -y, z),
        (x, y, z),
        (-x, y, z),
    ]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return add(name, smooth(_mesh(name, verts, faces)), mat, loc, rot, bevel)


def lathe_mesh(name, profile, mat, steps=48):
    """Turned around Z from (radius, height) points, given from the bottom
    up: from the top down its faces would look inwards."""
    verts, faces = [], []
    for r, z in profile:
        for i in range(steps):
            a = 2 * math.pi * i / steps
            verts.append((r * math.cos(a), r * math.sin(a), z))
    for ring in range(len(profile) - 1):
        for i in range(steps):
            j = (i + 1) % steps
            faces.append(
                (ring * steps + i, ring * steps + j, (ring + 1) * steps + j, (ring + 1) * steps + i)
            )
    return smooth(_mesh(name, verts, faces, mat))


def lathe(name, profile, mat, loc=(0, 0, 0), rot=(0, 0, 0), steps=48):
    return add(name, lathe_mesh(name, profile, mat, steps), None, loc, rot)


def rod_profile(radius, length, edge=0.0008):
    half, e = length / 2, min(edge, radius * 0.4)
    return [
        (0, -half),
        (radius - e, -half),
        (radius, -half + e),
        (radius, half - e),
        (radius - e, half),
        (0, half),
    ]


TURNS = {"X": (0, math.pi / 2, 0), "Y": (math.pi / 2, 0, 0), "Z": (0, 0, 0)}


def rod(name, radius, length, loc, mat, axis="X", edge=0.0008, steps=48):
    """A cylinder centred on `loc`, along `axis`."""
    return lathe(name, rod_profile(radius, length, edge), mat, loc, TURNS[axis], steps)


def extruded(name, outline, width, mat, loc, bevel=0.006):
    """A (y, z) outline given a width along X."""
    n, half = len(outline), width / 2
    verts = [(-half, y, z) for y, z in outline] + [(half, y, z) for y, z in outline]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    faces += [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    mesh = _mesh(name, verts, faces)
    mesh.validate()
    return add(name, smooth(mesh, 30), mat, loc, bevel=bevel, segments=4)


def tube(name, points, radius, mat, steps=10):
    """A wire or a cable through `points`, as one smooth curve."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.bevel_depth = "3D", radius
    curve.bevel_resolution, curve.resolution_u = 4, steps
    line = curve.splines.new("BEZIER")
    line.bezier_points.add(len(points) - 1)
    for point, at in zip(line.bezier_points, points):
        point.co = at
        point.handle_left_type = point.handle_right_type = "AUTO"
    curve.use_fill_caps = True
    curve.materials.append(mat)
    obj = bpy.data.objects.new(name, curve)
    # Its length, for what is woven round it: see `surfaces.braided_cloth`.
    obj.color[0] = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
    bpy.context.collection.objects.link(obj)
    return obj


def text(name, body, size, mat, loc, rot, bold=0.0):
    """Lettering, centred on `loc` and facing what `rot` makes of +Z; `bold`,
    how much wider each stroke is. What says the same shares its data."""
    key = f"{body}/{size}/{bold}/{mat.name}"
    curve = bpy.data.curves.get(key)
    if curve is None:
        curve = bpy.data.curves.new(key, "FONT")
        curve.body, curve.size, curve.extrude = body, size, 0.00006
        curve.offset = bold
        curve.align_x, curve.align_y = "CENTER", "CENTER"
        curve.materials.append(mat)
    obj = bpy.data.objects.new(name, curve)
    obj.location, obj.rotation_euler = loc, rot
    bpy.context.collection.objects.link(obj)
    return obj


def _bent(name, body, size, mat, place, bold=0.0, finest=0.06):
    """Lettering as a mesh, each point of it where `place` says: from how far across and up it
    is from its middle. `finest`, of its size, how long what is left straight can be."""
    curve = bpy.data.curves.new(name, "FONT")
    curve.body, curve.size, curve.offset = body, size, bold
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    flat = bpy.data.objects.new(name, curve)
    mesh = bpy.data.meshes.new_from_object(flat)
    bpy.data.objects.remove(flat)
    bpy.data.curves.remove(curve)
    # Cut small enough to bend: letters come as a few long triangles.
    shape = bmesh.new()
    shape.from_mesh(mesh)
    for _cut in range(3):
        long = [edge for edge in shape.edges if edge.calc_length() > size * finest]
        bmesh.ops.subdivide_edges(shape, edges=long, cuts=1)
        bmesh.ops.triangulate(shape, faces=shape.faces[:])
    for vert in shape.verts:
        vert.co = place(vert.co.x, vert.co.y)
    shape.to_mesh(mesh)
    shape.free()
    mesh.materials.clear()
    mesh.materials.append(mat)
    return mesh


def printed_round(name, body, size, mat, radius, centre, rot):
    """Lettering printed round a drum that lies along X: `centre` is on its
    axis, and what `rot` makes of +Z is where the letters look."""

    def place(x, y):
        return x, radius * math.sin(y / radius), radius * math.cos(y / radius)

    return add(name, _bent(name, body, size, mat, place), None, centre, rot)


def printed_on(name, body, size, mat, place, bold=0.0):
    """Lettering printed on something that waves, as a cloth: `place` says where in the scene
    each point of it is, from how far across and up it is from the middle of the words."""
    return add(name, _bent(name, body, size, mat, place, bold, 0.25), None)


def ribbon(name, path, width, mat, loc, thickness=0.0002):
    """A strip `width` wide along X that follows a (y, z) path: paper."""
    half = width / 2
    verts = [(s * half, y, z) for y, z in path for s in (-1, 1)]
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(path) - 1)]
    mesh = _mesh(name, verts, faces)
    mesh.shade_smooth()
    obj = add(name, mesh, mat, loc)
    solid = obj.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness = thickness
    split_edges(obj)
    return obj


def split_edges(obj, degrees=40):
    """Keeps the smooth faces of something apart from its rim, once a modifier
    has given it one: joined, the light would bend along its edges, as if a
    paper were a cushion."""
    edges = obj.modifiers.new("Edges", "EDGE_SPLIT")
    edges.split_angle = math.radians(degrees)


# -- light --------------------------------------------------------------------


def aim(obj, target):
    way = Vector(target) - Vector(obj.location)
    obj.rotation_euler = way.to_track_quat("-Z", "Y").to_euler()


def lamp(kind, name, watts, colour, loc, seen=False, **settings):
    """A light; `seen`, whether the camera and the reflections show it."""
    data = bpy.data.lights.new(name, kind)
    data.energy, data.color = watts, colour
    for key, value in settings.items():
        setattr(data, key, value)
    obj = bpy.data.objects.new(name, data)
    obj.location = loc
    obj.visible_camera = False
    obj.visible_glossy = seen
    bpy.context.collection.objects.link(obj)
    return obj
