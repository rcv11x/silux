"""What else there is in the guard's sandwich, over the ham and the cheese: lettuce, whose
frill comes out all round, and slices of tomato, bitten where the bread is. And the crumbs
of all of it, no two alike.

`placed(x, y, z)` takes arrays from the sandwich to the scene; `bitten(across)` says how far
back the mouth got at each place, and `front`, where the bread began.
"""

import math

import bpy
import numpy as np
import surfaces
from shapes import _mesh, add, smooth


def materials():
    return {
        "lettuce": _lettuce("lettuce"),
        "tomato": _tomato("tomato"),
        "skin": surfaces.bakelite("tomato skin", (0.300, 0.016, 0.008), 0.0, 0.2),
    }


def _lettuce(name):
    """Paler towards its rib, darker and yellower in clouds, and light goes through it."""
    g = surfaces.Graph(name)
    veins = g.between(g.noise(0.0050, 4.0, 0.7), 0.42, 0.62)
    tone = g.blend(veins, (0.180, 0.300, 0.070), (0.066, 0.180, 0.020))
    front = g.principled(base_color=tone, roughness=0.34, normal=g.bump(veins, 0.00030))
    through = g.node("BsdfTranslucent")
    g.put(through.inputs["Color"], (0.210, 0.340, 0.040))
    return g.done(g.layer(0.35, front, through.outputs[0]))


def _tomato(name):
    """Its flesh, wet, with the paler walls between its seeds."""
    g = surfaces.Graph(name)
    wall = g.between(g.noise(0.0090, 2.0), 0.46, 0.58)
    tone = g.blend(wall, (0.330, 0.030, 0.014), (0.520, 0.135, 0.075))
    seed = g.between(g.noise(0.0024, 1.0), 0.66, 0.72)
    tone = g.blend(g.times(seed, 0.8), tone, (0.560, 0.400, 0.170))
    return g.done(g.principled(base_color=tone, roughness=0.16, normal=g.bump(seed, 0.00020)))


def _sheet(name, points, mat, thick, degrees=60):
    rows, columns = points.shape[:2]
    faces = [
        (j * columns + i, j * columns + i + 1, (j + 1) * columns + i + 1, (j + 1) * columns + i)
        for j in range(rows - 1)
        for i in range(columns - 1)
    ]
    made = add(name, smooth(_mesh(name, points.reshape(-1, 3).tolist(), faces), degrees), mat)
    solid = made.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness, solid.offset = thick, 0.0
    return made


def lettuce(mats, placed, front, long, low, bitten, rng):
    """Two leaves, one over the other: flat under the bread, and in frills where it ends."""
    for n in range(2):
        rows, columns = 110, 46
        across = np.linspace(-1, 1, columns)[None, :]
        half = 0.0385 + 0.0022 * n
        x = np.repeat(across * half, rows, axis=0)
        starts = front + bitten(x) - 0.0022 - 0.0016 * n
        share = np.linspace(0, 1, rows)[:, None]
        y = starts + (long / 2 - 0.012 - starts) * share
        edge = np.clip((np.abs(x) - 0.0290) / (half - 0.0290), 0, 1)
        # Where the paper is still round it, it is squeezed in.
        held = np.clip((y - front - 0.036) / 0.012, 0, 1)
        x = np.sign(x) * np.minimum(np.abs(x), half + (0.0312 - half) * held)
        edge = edge * (1 - 0.85 * held)
        # As the edge of a leaf grows faster than its middle, it has nowhere to go but up
        # and down: long waves, and shorter ones on them.
        first, second = rng.uniform(0, 7, 2)
        wave = np.sin(y * 2 * math.pi / 0.0190 + first + np.sign(x) * 1.3)
        wave = wave + 0.55 * np.sin(y * 2 * math.pi / 0.0078 + second + 3.0 * wave)
        z = low + 0.0011 * n + edge**1.4 * (0.0034 * wave - 0.0040)
        z = z + 0.00035 * np.sin(x * 700 + first) * np.sin(y * 560 + second)
        x = x + np.sign(x) * edge * 0.0018 * np.sin(y * 2 * math.pi / 0.0125 + second)
        # By the mouth it hangs down a little, torn.
        torn = np.exp(-share * 22)
        z = z - torn * 0.0016 * (1 + 0.6 * np.sin(x * 520 + first))
        _sheet("lettuce", placed(x, y, z), mats["lettuce"], 0.00042)


def tomato(mats, placed, front, long, low, bitten, rng):
    """Three slices in a row; the first one is bitten."""
    for k, middle in enumerate((front + 0.030, front + 0.074, front + 0.118)):
        if middle > long / 2 - 0.022:
            break
        off, thick, r = rng.uniform(-0.004, 0.004), 0.0042, 0.0290 - 0.0014 * k
        turns = np.linspace(0, 2 * math.pi, 73)
        away = np.concatenate([np.linspace(0.02, 0.965, 14), [1.0]])
        a, share = np.meshgrid(turns, away)
        round_ = r * (1 + 0.020 * np.sin(5 * a + k) + 0.012 * np.sin(11 * a))
        x, y = off + share * round_ * np.cos(a), middle + share * round_ * np.sin(a)
        y = np.maximum(y, front + bitten(x) - 0.0006)
        for up, high in ((True, low + thick), (False, low)):
            z = np.full(x.shape, high)
            points = placed(x, y, z)
            rows, columns = points.shape[:2]
            faces = [
                (j * columns + i, j * columns + i + 1, (j + 1) * columns + i + 1, (j + 1) * columns + i)
                for j in range(rows - 1)
                for i in range(columns - 1)
            ]  # fmt: skip
            faces = [face[::-1] for face in faces] if up else faces
            add("tomato", smooth(_mesh("tomato", points.reshape(-1, 3).tolist(), faces), 50), mats["tomato"])  # fmt: skip
        rim = [placed(x[-1], y[-1], np.full(73, low + h)) for h in (0.0, thick * 0.5, thick)]
        rim[1][:, :2] += (rim[1][:, :2] - rim[1][:, :2].mean(axis=0)) * 0.012
        wall = np.stack(rim)
        faces = [(j * 73 + i, j * 73 + i + 1, (j + 1) * 73 + i + 1, (j + 1) * 73 + i) for j in range(2) for i in range(72)]  # fmt: skip
        add("tomato skin", smooth(_mesh("tomato skin", wall.reshape(-1, 3).tolist(), faces), 50), mats["skin"])  # fmt: skip


def crumbs(mats, at, front, rng, count=130, up=0.0062):
    """Bits of bread, of crumb and of crust: most as big as a grain of sand, a few as a
    lentil, fewer the further they are from the bite. Each, a pebble of its own."""
    import bmesh

    ball = bmesh.new()
    bmesh.ops.create_icosphere(ball, subdivisions=2, radius=1.0)
    ball.verts.index_update()
    base = np.array([v.co for v in ball.verts])
    faces = np.array([[v.index for v in f.verts] for f in ball.faces])
    ball.free()
    found = {"crumb": ([], []), "crust": ([], [])}
    for k in range(count):
        far, turn = rng.gamma(2.0, 0.013), rng.uniform(math.pi * 1.02, math.pi * 1.98)
        x, y = rng.normal(0, 0.021) + far * math.cos(turn), front + 0.012 + far * math.sin(turn)
        size = min(0.00030 + rng.gamma(1.4, 0.00034), 0.0022)
        ways = rng.normal(size=(5, 3)) * 1.7
        bumps = sum(np.sin(base @ way + rng.uniform(0, 7)) for way in ways)
        shape = base * (1 + 0.17 * bumps)[:, None] * rng.uniform(0.6, 1.25, 3) * size
        verts, tris = found["crust" if k % 4 == 0 else "crumb"]
        tris.append(faces + sum(len(v) for v in verts))
        # On the paper, that is seldom as low as the table.
        verts.append(shape + (at.x + x, at.y + y, at.z + up + size * 0.5))
    for name, (verts, tris) in found.items():
        mesh = bpy.data.meshes.new("crumbs")
        mesh.from_pydata(np.concatenate(verts).tolist(), [], np.concatenate(tris).tolist())
        add("crumbs", smooth(mesh, 60), mats[name])
