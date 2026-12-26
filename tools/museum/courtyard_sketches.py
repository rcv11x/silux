"""How the courtyard could be, for the author to choose: two compositions seen from
its door, and the three moments of the end. Pictures only: none of this is in the
engine.

    tools/museum/blender.sh tools/museum/courtyard_sketches.py --shot A --out a.png --device HIP
    tools/museum/blender.sh tools/museum/courtyard_sketches.py --shot white --out 1.png --device HIP

`A`, an old marble fountain round the last valve, right in the middle of the water.
`B`, the valve by itself, high over still water, and the fountain on the wall behind.
`white`, `still` and `whole`: the valve as it goes, the glass and everything else
stopped in the air, and the case back in one piece. They are of A, unless `--of B`.
"""

import argparse
import math
import pathlib
import sys
import warnings

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
warnings.filterwarnings("ignore", category=DeprecationWarning)

import bpy  # noqa: E402
import grey_museum  # noqa: E402
import numpy as np  # noqa: E402
import plan  # noqa: E402
import room as display  # noqa: E402
import stage  # noqa: E402
import surfaces  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from pieces.last_valve import Valve  # noqa: E402
from pieces.parts import Facing  # noqa: E402
from plan import at  # noqa: E402
from shapes import (  # noqa: E402
    _mesh,
    add,
    aim,
    box,
    emission,
    lamp,
    lathe,
    material,
    rod,
    smooth,
    text,
    tube,
)

LOW, DEEP = -0.16, 0.46
MIDDLE = plan.LAST_CASE
WARM, ORANGE = (1.0, 0.80, 0.56), (1.0, 0.36, 0.09)


class Courtyard:
    def __init__(self, which, moment):
        self.which, self.moment = which, moment
        self.rng = np.random.default_rng(88)
        self.museum = grey_museum.Museum(finished=True)
        self.museum.show(80.0, at(20.3, 14.55, 1.6))
        self.clear()
        self.mats = self.materials()
        # Where a thread of water falls, for its rings.
        self.falls = [(24.6, 12.9)]
        (self.around_it if which == "A" else self.over_the_water)()
        self.pool()
        self.banners()
        self.cables()
        self.chips()
        self.upstairs()
        self.papers()
        self.haze()

    def materials(self):
        return {
            "marble": surfaces.polished_marble("fountain marble", 0.05),
            "wet": material("wet marble", (0.105, 0.098, 0.085), 0.10),
            "lime": material("lime", (0.50, 0.49, 0.45), 0.85),
            "bronze": material("fountain bronze", (0.150, 0.105, 0.050), 0.34, 0.9),
            "green bronze": material("old bronze", (0.050, 0.092, 0.068), 0.60, 0.3),
            "brass": surfaces.brass("courtyard brass", 0.10),
            "coin": material("coin", (0.72, 0.40, 0.16), 0.28, 1.0),
            "silver coin": material("silver coin", (0.70, 0.69, 0.66), 0.24, 1.0),
            "tile": material("pool tile", (0.030, 0.092, 0.098), 0.30),
            "water": self.water(),
            "drop": self.water("drops", False),
            "cloth": material("banner cloth", (0.120, 0.012, 0.014), 0.92),
            "night cloth": material("banner night", (0.012, 0.026, 0.060), 0.92),
            "gold": material("banner gold", (0.66, 0.42, 0.14), 0.55),
            "pale": material("banner pale", (0.60, 0.55, 0.44), 0.85),
            "paper": material("flying paper", (0.60, 0.57, 0.48), 0.85),
            "leaf": material("flying leaf", (0.190, 0.080, 0.022), 0.85),
            "cable": material("fat cable", (0.016, 0.014, 0.013), 0.55),
            "flex": material("cloth cable", (0.130, 0.085, 0.040), 0.90),
            "board": material("chip board", (0.0055, 0.0300, 0.0190), 0.32),
            "trace": material("chip trace", (0.62, 0.42, 0.16), 0.30, 1.0),
            "chip": material("chip black", (0.012, 0.012, 0.013), 0.30),
            "sheet": material("balcony sheet", (0.42, 0.41, 0.37), 0.95),
            "dark": material("balcony dark", (0.020, 0.020, 0.022), 0.60),
            "ember": emission("ember", (1.0, 0.46, 0.12), 60.0),
            "glass": self.splinter(),
            "rope": material("rope", (0.150, 0.0120, 0.0150), 0.90),
        }

    @staticmethod
    def water(name="pool water", sheet=True):
        """Clear, a little green, and bent as water bends; a sheet lets what lights
        the bottom through."""
        g = surfaces.Graph(name)
        shader = g.principled(
            base_color=(0.86, 0.96, 0.94), roughness=0.0, ior=1.333, transmission_weight=1.0
        )
        path, clear = g.node("LightPath"), g.node("BsdfTransparent")
        g.put(clear.inputs["Color"], (0.72, 0.88, 0.86) if sheet else (0.95, 0.98, 0.97))
        return g.done(g.layer(path.outputs["Is Shadow Ray"], shader, clear.outputs[0]))

    @staticmethod
    def splinter():
        g = surfaces.Graph("splinters")
        shader = g.principled(
            base_color=(0.90, 0.97, 0.95), roughness=0.0, ior=1.45, transmission_weight=1.0
        )
        path, clear = g.node("LightPath"), g.node("BsdfTransparent")
        g.put(clear.inputs["Color"], (0.93, 0.97, 0.96))
        return g.done(g.layer(path.outputs["Is Shadow Ray"], shader, clear.outputs[0]))

    def clear(self):
        """Takes away what this changes: the block in the middle with its case, the
        dark sheet of water and the sketch of the chips on the wall."""
        museum = self.museum
        gone = {*museum.labels, *museum.sparks, museum.drop, museum.shade, museum.cards.object}
        gone |= {museum.splinters.object, *museum.last}
        bpy.context.view_layer.update()
        middle = Vector(at(*MIDDLE, 0.0))
        for obj in bpy.data.objects:
            if obj.type in ("MESH", "CURVE"):
                # What was mended by the last case would be left in the air.
                box_ = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
                if all((p - middle).to_2d().length < 1.6 and p.z < 2.2 for p in box_):
                    gone.add(obj)
            name = obj.material_slots[0].material.name if obj.material_slots else ""
            # The island is for walking round the case it has now: here there is water.
            if name.startswith("water") or obj.name.startswith(("island", "inlay")):
                gone.add(obj)
            x, y, _z = obj.location
            place = (x + plan.FIRST_CASE[0], y + plan.FIRST_CASE[1])
            if name == "gilt letters" and place[1] < 10.3:
                # The years on that wall: what goes on it would leave half of them.
                gone.add(obj)
            if obj.type == "LIGHT":
                # The other rooms, only what is seen of them through the glass.
                continue
            if abs(place[0] - 26.8) < 1.05 and abs(place[1] - 25.6) < 0.25:
                gone.add(obj)
        for obj in gone:
            bpy.data.objects.remove(obj)

    def put(self, name, size, x, y, z, mat, bevel=0.004, rot=(0, 0, 0)):
        return box(name, size, at(x, y, z), self.mats[mat], bevel, rot)

    def turned(self, name, profile, x, y, z, mat, steps=96, rot=(0, 0, 0)):
        return lathe(name, profile, self.mats[mat], at(x, y, z), rot, steps)

    # -- the water ------------------------------------------------------------

    def pool(self):
        """Its floor of little tiles with coins, its surface with the rings of each
        thread, and a dark wet line where it laps."""
        left, bottom, right, top = plan.WATER
        cx, cy = (left + right) / 2, (bottom + top) / 2
        self.put("pool floor", (right - left, top - bottom, 0.05), cx, cy, LOW - DEEP - 0.05, "tile", 0.0)  # fmt: skip
        for x, y, w, d in ((left, cy, 0.02, top - bottom), (right, cy, 0.02, top - bottom), (cx, bottom, right - left, 0.02), (cx, top, right - left, 0.02)):  # fmt: skip
            self.put("pool wall", (w, d, DEEP), x, y, LOW - DEEP, "tile", 0.0)
            self.put("wet line", (w + 0.006, d + 0.006, 0.075), x, y, LOW - 0.01, "wet", 0.0)
            self.put("lime line", (w + 0.009, d + 0.009, 0.010), x, y, LOW + 0.062, "lime", 0.0)
        for _k in range(170):
            a, far = self.rng.uniform(0, 2 * math.pi), 2.55 + abs(self.rng.normal(0, 0.9))
            x, y = MIDDLE[0] + far * math.cos(a), MIDDLE[1] + far * math.sin(a)
            r = self.rng.uniform(0.010, 0.014)
            tilt = (self.rng.normal(0, 0.08), self.rng.normal(0, 0.08), 0)
            self.turned("coin", [(r, 0), (r, 0.0018), (0, 0.0018)], x, y, LOW - DEEP + 0.002, "coin" if self.rng.random() < 0.7 else "silver coin", 20, tilt)  # fmt: skip
        step = 0.028
        xs, ys = np.arange(left, right + step, step), np.arange(bottom, top + step, step)
        gx, gy = np.meshgrid(xs, ys, indexing="ij")
        high = np.zeros_like(gx)
        for kx, ky, much in ((2.1, 0.9, 0.0010), (-1.3, 2.7, 0.0009), (4.9, -3.1, 0.0005)):
            high += much * np.sin(kx * gx + ky * gy)
        for n, (x, y) in enumerate(self.falls):
            far = np.hypot(gx - x, gy - y)
            high += 0.0062 * np.exp(-far * 1.7) / (1 + 2.0 * far) * np.sin(far * 38.0 + n * 1.9)
        points = np.stack([gx - plan.FIRST_CASE[0], gy - plan.FIRST_CASE[1], high + LOW], axis=-1)
        n, m = gx.shape
        index = np.arange(n * m).reshape(n, m)
        faces = np.stack([index[:-1, :-1], index[1:, :-1], index[1:, 1:], index[:-1, 1:]], axis=-1)
        mesh = bpy.data.meshes.new("pool")
        mesh.from_pydata(points.reshape(-1, 3).tolist(), [], faces.reshape(-1, 4).tolist())
        mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), dtype=bool))
        add("pool", mesh, self.mats["water"])
        # Little lamps under it, for the bottom and its coins to be seen.
        for k in range(8):
            a = 2 * math.pi * (k + 0.5) / 8
            spot = at(MIDDLE[0] + 3.0 * math.cos(a), MIDDLE[1] + 3.0 * math.sin(a), LOW - 0.34)
            lamp("POINT", "under water", 5.0, (1.0, 0.74, 0.48), spot, shadow_soft_size=0.05)
        self.dancing()

    def dancing(self):
        """The light the water throws back on the walls and under the balcony."""
        for x, y, turn, watts in ((16.2, 15.0, 0.0, 34), (23.6, 21.0, 2.0, 34), (17.0, 21.5, 4.0, 24), (23.4, 14.6, 1.0, 24)):  # fmt: skip
            light = lamp("SPOT", "off the water", watts, (1.0, 0.72, 0.46), at(x, y, LOW + 0.05), spot_size=2.6, spot_blend=1.0, shadow_soft_size=0.01)  # fmt: skip
            aim(light, at(x, y, 6.0))
            light.data.use_nodes = True
            nodes, links = light.data.node_tree.nodes, light.data.node_tree.links
            glow = nodes["Emission"]
            where, move = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeMapping")
            move.inputs["Location"].default_value = (turn, turn * 0.7, 0)
            bent, web = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeTexVoronoi")
            bent.inputs["Scale"].default_value = 3.0
            web.feature = "DISTANCE_TO_EDGE"
            web.inputs["Scale"].default_value = 7.5
            mix = nodes.new("ShaderNodeVectorMath")
            mix.operation = "MULTIPLY_ADD"
            mix.inputs[1].default_value = (0.32, 0.32, 0.32)
            line = nodes.new("ShaderNodeMapRange")
            line.inputs["From Min"].default_value, line.inputs["From Max"].default_value = 0.0, 0.11
            line.inputs["To Min"].default_value, line.inputs["To Max"].default_value = 5.0, 0.10
            links.new(where.outputs["Normal"], move.inputs["Vector"])
            links.new(move.outputs[0], bent.inputs["Vector"])
            links.new(bent.outputs["Color"], mix.inputs[0])
            links.new(move.outputs[0], mix.inputs[2])
            links.new(mix.outputs[0], web.inputs["Vector"])
            links.new(web.outputs["Distance"], line.inputs["Value"])
            links.new(line.outputs[0], glow.inputs["Strength"])

    def thread(self, start, way, end_z, r=0.0085):
        """A thread of water from a spout: it falls, thins and breaks into drops."""
        start, way = Vector(start), Vector(way)
        points, now = [], 0.0
        while True:
            spot = start + way * now + Vector((0, 0, -4.905 * now * now))
            if spot.z < end_z:
                break
            points.append(spot)
            now += 0.022
        if self.moment == "still":
            # Stopped, one sees that it was never a thread.
            points = points[: max(len(points) // 2, 3)]
        tube("thread", [at(*p) for p in points], r, self.mats["drop"], 4)
        last = start + way * now
        self.falls.append((last.x, last.y))
        beads = 26 if self.moment != "still" else 60
        for _k in range(beads):
            when = now * self.rng.uniform(0.55, 1.0)
            spot = start + way * when + Vector((0, 0, -4.905 * when * when))
            spot += Vector(self.rng.normal(0, 0.006 + 0.010 * when, 3))
            self.bead(spot, self.rng.uniform(0.0022, 0.0060))
        # What jumps where it falls.
        for _k in range(34):
            a, far, up = self.rng.uniform(0, 2 * math.pi), abs(self.rng.normal(0, 0.075)), abs(self.rng.normal(0, 0.055))  # fmt: skip
            spot = Vector((last.x + far * math.cos(a), last.y + far * math.sin(a), end_z + up))
            self.bead(spot, self.rng.uniform(0.0014, 0.0040))

    def bead(self, spot, r):
        mesh = bpy.data.meshes.get("bead")
        if mesh is None:
            profile = [(r_ * 1.0, z) for r_, z in ((math.sin(a), -math.cos(a)) for a in np.linspace(0, math.pi, 9))]  # fmt: skip
            made = lathe("bead", profile, self.mats["drop"], (0, 0, -9), steps=14)
            mesh = made.data
            mesh.name = "bead"
            mesh.use_fake_user = True
            bpy.data.objects.remove(made)
        obj = add("bead", mesh, None, at(*spot))
        obj.scale = (r, r, r * float(self.rng.uniform(0.9, 1.35)))
        return obj

    # -- the two compositions -------------------------------------------------

    def basin(self, x, y, r, z, high, mat="marble", petals=0):
        """A round bowl of marble with its lip; with petals, like a shell."""
        lip = [
            (r * 0.30, 0.0), (r * 0.34, 0.03), (r * 0.62, high * 0.34), (r * 0.90, high * 0.78), (r * 1.0, high * 0.92),
            (r * 1.03, high * 0.97), (r * 1.03, high), (r * 0.99, high * 1.02), (r * 0.94, high * 0.97), (r * 0.86, high * 0.80),
            (r * 0.58, high * 0.42), (0, high * 0.30),
        ]  # fmt: skip
        made = self.turned("basin", lip, x, y, z, mat, 144)
        if petals:
            for vert in made.data.vertices:
                a, far = math.atan2(vert.co.y, vert.co.x), math.hypot(vert.co.x, vert.co.y)
                much = 1 + 0.055 * (far / r) ** 2 * abs(math.cos(a * petals / 2))
                vert.co.x *= much
                vert.co.y *= much
        self.turned(
            "basin water", [(r * 0.90, high * 0.86), (0, high * 0.86)], x, y, z, "water", 96
        )
        return made

    def fluted(self, x, y, r, z, high, count=20):
        """A drum of column."""
        verts, faces, n = [], [], count * 6
        rows = ((0.0, 1.10), (0.05, 1.10), (0.09, 1.0), (0.91, 0.95), (0.95, 1.06), (1.0, 1.06))
        for up, wide in rows:
            for k in range(n):
                a = 2 * math.pi * k / n
                flute = 0.055 * abs(math.sin(a * count / 2)) if 0.08 < up < 0.92 else 0.055
                q = r * wide * (0.945 + flute)
                verts.append((q * math.cos(a), q * math.sin(a), up * high))
        for j in range(len(rows) - 1):
            for k in range(n):
                a, b = j * n + k, j * n + (k + 1) % n
                faces.append((a, b, b + n, a + n))
        faces.append(tuple(range((len(rows) - 1) * n, len(rows) * n)))
        return add("column", smooth(_mesh("column", verts, faces), 32), self.mats["marble"], at(x, y, z))  # fmt: skip

    def valve(self, z, scale=1.0):
        """The last one, with its glass box if it still has it."""
        x, y = MIDDLE
        white = self.moment == "white"
        fire = emission("last fire", (1.0, 0.82, 0.62) if white else (1.0, 0.30, 0.060), 260.0 if white else 30.0)  # fmt: skip
        before, foot = set(bpy.data.objects), Vector(at(x, y, z))
        # Towards the door, or towards whoever stands at the end.
        turn = {"calm": math.pi + 0.04, "whole": math.radians(132)}.get(
            self.moment, math.radians(45)
        )
        with Facing(foot, turn):
            valve = Valve(foot, fire)
        made = set(bpy.data.objects) - before
        for obj in made:
            obj.location = foot + (Vector(obj.location) - foot) * scale
            obj.scale = tuple(s * scale for s in obj.scale)
        middle = foot + (valve.middle - foot) * scale
        watts = 260.0 if white else 34.0
        colour = (1.0, 0.86, 0.70) if white else ORANGE
        light = lamp("POINT", "S light", watts, colour, middle, shadow_soft_size=0.12)
        light.data.use_shadow = True
        if white:
            self.arcs(middle, scale)
        half, high = 0.44 * scale, 1.16 * scale
        if self.moment == "still":
            self.burst(middle, half)
            return
        c, s = math.cos(turn), math.sin(turn)
        for a in (-half, half):
            for b in (-half, half):
                box("box post", (0.014, 0.014, high), foot + Vector((a * c - b * s, a * s + b * c, 0)), self.mats["brass"], 0.001, (0, 0, turn))  # fmt: skip
            for size, px, py in (((2 * half, 0.014, 0.014), 0, a), ((0.014, 2 * half, 0.014), a, 0)):  # fmt: skip
                box("box rail", size, foot + Vector((px * c - py * s, px * s + py * c, high)), self.mats["brass"], 0.001, (0, 0, turn))  # fmt: skip
        pane = box("box glass", (2 * half - 0.01, 2 * half - 0.01, high), foot, self.mats["glass"], 0.0, (0, 0, turn))  # fmt: skip
        skin = pane.modifiers.new("Solidify", "SOLIDIFY")
        skin.thickness = 0.004

    def arcs(self, middle, scale):
        """Lightning inside the glass, just before."""
        hot = emission("arc", (0.86, 0.90, 1.0), 120.0)
        for k in range(9):
            a = 2 * math.pi * k / 9 + 0.3
            end = middle + Vector((0.215 * math.cos(a), 0.215 * math.sin(a), self.rng.uniform(-0.22, 0.26))) * scale  # fmt: skip
            line = []
            for t in np.linspace(0, 1, 9):
                off = Vector(self.rng.normal(0, 0.022 * math.sin(math.pi * t), 3)) * scale
                line.append(middle.lerp(end, t) + off)
            tube("arc", line, 0.0016, hot, 2)

    def burst(self, middle, half):
        """The panes in long splinters, stopped as they fly: a shell that still has the
        shape of the case. A few big ones, many small, and none right before the eye."""
        verts, faces = [], []
        eye, turned = Vector(at(*SHOTS["still"][1])), Matrix.Rotation(math.radians(45), 3, "Z")
        for k in range(760):
            # Out of one of its five panes: four round it and the one on top.
            side = k % 5
            u, v = self.rng.uniform(-half, half), self.rng.uniform(-0.52, 0.66)
            if side == 4:
                out, on = Vector((0, 0, 1)), Vector((u, self.rng.uniform(-half, half), 0.66))
            else:
                a = side * math.pi / 2
                out = turned @ Vector((math.cos(a), math.sin(a), 0))
                on = out * half + turned @ Vector((-math.sin(a) * u, math.cos(a) * u, 0))
                on.z = v
            gone = 0.05 + abs(self.rng.normal(0, 0.42))
            aside = Vector(self.rng.normal(0, 0.16, 3)) * gone
            spot = middle + on + out * gone + aside - Vector((0, 0, 0.10 * gone))
            if spot.z < at(0, 0, 0.05)[2] or (spot - eye).length < 0.95:
                continue
            long = min(0.020 + self.rng.pareto(2.2) * 0.030, 0.190)
            wide = long * self.rng.uniform(0.14, 0.42)
            # The further it has gone, the less it lies as it did.
            tilt = Vector(self.rng.normal(0, 1, 3)).normalized()
            spun = Matrix.Rotation(self.rng.uniform(0, 2 * math.pi), 3, "Z")
            turn = Matrix.Rotation(min(gone * 3.2, 2.6), 3, tilt) @ out.to_track_quat("Z", "Y").to_matrix() @ spun  # fmt: skip
            flat = [(-long, -wide * 0.3), (long * 0.2, -wide), (long, wide * 0.2), (-long * 0.3, wide)]  # fmt: skip
            base = len(verts)
            for z in (-0.0016, 0.0016):
                verts += [spot + turn @ Vector((a, b, z)) for a, b in flat]
            faces += [(base, base + 3, base + 2, base + 1), (base + 4, base + 5, base + 6, base + 7)]  # fmt: skip
            faces += [(base + k, base + (k + 1) % 4, base + 4 + (k + 1) % 4, base + 4 + k) for k in range(4)]  # fmt: skip
        add("splinters", _mesh("splinters", verts, faces), self.mats["glass"])
        for _k in range(110):
            way = Vector(self.rng.normal(0, 1, 3)).normalized()
            spot = middle + way * abs(self.rng.normal(0.60, 0.45))
            if (spot - eye).length < 1.1:
                continue
            long = float(self.rng.uniform(0.004, 0.020))
            bit = rod("ember", 0.0009, long, spot, self.mats["ember"], "Z", 0.0002, 6)
            bit.rotation_euler = way.to_track_quat("Z", "Y").to_euler()

    def around_it(self):
        """A: three steps of marble, a bowl, and the drum the valve stands on, with
        bronze mouths all round that pour into the bowl and from the bowl into the
        pool."""
        x, y = MIDDLE
        for r, z, high in ((1.72, -0.10, 0.12), (1.52, 0.02, 0.10)):
            step = [(r, 0.0), (r, high - 0.02), (r - 0.02, high), (0, high)]
            self.turned("step", step, x, y, z, "marble", 8, (0, 0, math.pi / 8))
        self.basin(x, y, 1.42, 0.10, 0.44, petals=16)
        self.fluted(x, y, 0.52, 0.16, 0.86)
        for r, z in ((0.60, 0.965), (0.575, 1.005)):
            self.turned("collar", [(r, 0.0), (r + 0.016, 0.014), (r, 0.030)], x, y, z, "bronze", 96)
        self.turned("top", [(0.600, 0.0), (0.640, 0.030), (0.640, 0.062), (0.610, 0.080), (0, 0.080)], x, y, 1.020, "marble", 96)  # fmt: skip
        for k in range(10):
            a = 2 * math.pi * k / 10
            c, s = math.cos(a), math.sin(a)
            mouth = Vector((x + 0.585 * c, y + 0.585 * s, 0.86))
            self.turned("mouth", [(0.050, -0.03), (0.058, 0.0), (0.040, 0.022), (0.018, 0.026), (0.016, 0.060), (0.012, 0.060), (0.011, 0.0)],
                        *mouth, "green bronze", 28, (0, math.pi / 2, a))  # fmt: skip
            self.thread(
                mouth + Vector((0.055 * c, 0.055 * s, 0)), (0.95 * c, 0.95 * s, 0.35), 0.480
            )
        for k in range(16):
            a = 2 * math.pi * (k + 0.5) / 16
            c, s = math.cos(a), math.sin(a)
            # Far enough out to fall in the water, and not on the steps.
            self.thread((x + 1.50 * c, y + 1.50 * s, 0.53), (1.05 * c, 1.05 * s, 0.05), LOW, 0.0105)
        self.valve(1.100, 1.18)
        light = lamp("AREA", "under the bowl", 9.0, ORANGE, at(x, y, 0.47), size=1.2)
        aim(light, at(x, y, 4.0))

    def over_the_water(self):
        """B: the pool as a mirror, and in it, on a tall stem of dark marble, the
        valve by itself. The fountain is on the wall behind it: three mouths and
        three shells."""
        x, y = MIDDLE
        self.turned("round step", [(1.10, 0.0), (1.10, 0.10), (1.08, 0.12), (0, 0.12)], x, y, -0.10, "marble", 128)  # fmt: skip
        verts, faces, n = [], [], 8
        rows = ((0.02, 0.46), (0.10, 0.46), (0.16, 0.36), (1.02, 0.27), (1.08, 0.33), (1.16, 0.60), (1.24, 0.60))  # fmt: skip
        for z, r in rows:
            for k in range(n):
                a = 2 * math.pi * (k + 0.5) / n
                verts.append((r * math.cos(a), r * math.sin(a), z))
        for j in range(len(rows) - 1):
            faces += [(j * n + k, j * n + (k + 1) % n, (j + 1) * n + (k + 1) % n, (j + 1) * n + k) for k in range(n)]  # fmt: skip
        faces.append(tuple(range((len(rows) - 1) * n, len(rows) * n)))
        add("stem", _mesh("stem", verts, faces), self.museum.mats["black marble"], at(x, y, 0), bevel=0.006)  # fmt: skip
        for z, r in ((0.12, 0.475), (1.045, 0.315), (1.245, 0.612)):
            self.turned("stem ring", [(r, 0), (r + 0.010, 0.010), (r, 0.020)], x, y, z, "brass", 8, (0, 0, math.pi / 8))  # fmt: skip
        self.valve(1.245, 1.40)
        # On the wall, under the message of Linux and at both its sides.
        wall = 10.0 + plan.THICK / 2
        for k, fx in enumerate((16.9, 20.0, 23.1)):
            high = 2.55 if k == 1 else 2.15
            self.put("niche", (1.30, 0.10, high + 0.55), fx, wall + 0.05, 0.0, "marble", 0.012)
            self.put("niche inside", (1.02, 0.02, high + 0.20), fx, wall + 0.108, 0.12, "wet", 0.0)
            self.turned("mask", [(0.170, 0.0), (0.180, 0.03), (0.130, 0.10), (0.060, 0.135), (0.036, 0.13), (0.030, 0.175), (0.022, 0.175), (0.02, 0.0)],
                        fx, wall + 0.11, high, "green bronze", 48, (-math.pi / 2, 0, 0))  # fmt: skip
            self.basin(fx, wall + 0.42, 0.50, 1.10, 0.24, petals=12)
            self.put("bracket", (0.16, 0.30, 0.30), fx, wall + 0.24, 0.86, "marble", 0.02)
            self.thread((fx, wall + 0.285, high), (0, 0.42, 0.10), 1.31, 0.0075)
            for dx in (-0.36, 0.0, 0.36):
                self.thread((fx + dx, wall + 0.42 + math.sqrt(max(0.54**2 - dx * dx, 0)), 1.335), (dx * 0.5, 0.36, 0.05), 0.02, 0.0055)  # fmt: skip
            self.put("trough", (1.50, 0.95, 0.24), fx, wall + 0.62, -0.02, "marble", 0.02)
            self.put("trough water", (1.36, 0.81, 0.01), fx, wall + 0.62, 0.225, "water", 0.0)
            light = lamp("SPOT", "niche light", 26.0, (1.0, 0.70, 0.42), at(fx, wall + 0.75, 0.30), spot_size=1.4, spot_blend=0.9)  # fmt: skip
            aim(light, at(fx, wall, 2.2))
        self.falls = self.falls[:1]

    # -- the rest of the room -------------------------------------------------

    def banners(self):
        """What is on, on cloth that hangs from the balcony."""
        spots = [(13.32, 16.0, 90), (13.32, 20.6, 90), (26.68, 15.4, -90), (26.68, 20.2, -90)]
        if self.which == "A":
            # In B the chips are at both sides, right behind these.
            spots += [(15.6, 11.32, 180), (24.4, 11.32, 180)]
        designs = ("valve", "tape", "chip", "disc", "card", "S")
        for n, (x, y, turn) in enumerate(spots):
            a = math.radians(turn)
            c, s = math.cos(a), math.sin(a)
            wide, long, top, cols, rows = 1.05, 3.25, 4.62, 18, 40
            tone = "cloth" if n % 2 else "night cloth"

            def on(u, v, off=0.0, x=x, y=y, c=c, s=s, n=n, wide=wide, long=long, top=top):
                """Across, from the middle, and down, from nought to one."""
                wave = 0.050 * math.sin(u * 6.0 + v * 3.0 + n) * v + 0.030 * math.sin(v * 7.0 + n * 2)  # fmt: skip
                px, py = u * wide, -wave - off
                return Vector(at(x + px * c - py * s, y + px * s + py * c, top - v * long))

            verts = [on(i / cols - 0.5, j / rows) for j in range(rows + 1) for i in range(cols + 1)]
            m = cols + 1
            faces = [(j * m + i, (j + 1) * m + i, (j + 1) * m + i + 1, j * m + i + 1) for j in range(rows) for i in range(cols)]  # fmt: skip
            add("banner", smooth(_mesh("banner", verts, faces), 80), self.mats[tone])
            bar = rod("banner bar", 0.018, wide + 0.12, on(0, 1.0), self.mats["brass"], "X", 0.002, 20)  # fmt: skip
            bar.rotation_euler = (0, math.pi / 2, a)

            def line(points, mat="gold", r=0.0070, on=on):
                tube("banner line", [on(u, v, 0.012) for u, v in points], r, self.mats[mat], 3)

            line([(-0.45, 0.03), (0.45, 0.03)])
            line([(-0.45, 0.97), (0.45, 0.97)])
            self.emblem(designs[n], line)
            for k, words in enumerate(("DE LA VÁLVULA", "AL CHIP", "FROM TUBE TO CHIP")):
                spot = on(0, 0.745 + k * 0.060, 0.075)
                text("banner words", words, (0.100, 0.150, 0.066)[k], self.mats["pale"], spot, (math.pi / 2, 0, a), 0.002)  # fmt: skip

    @staticmethod
    def emblem(what, line):
        """A drawing in gold for each."""
        ring = lambda u, v, r, n=28: [(u + r * math.cos(b), v + 0.323 * r * math.sin(b)) for b in np.linspace(0, 2 * math.pi, n)]  # noqa: E731, E501  # fmt: skip
        if what == "valve":
            line([(-0.17, 0.52), (-0.19, 0.25)] + [(0.19 * math.cos(b), 0.23 - 0.115 * math.sin(b)) for b in np.linspace(math.pi, 0, 14)] + [(0.19, 0.25), (0.17, 0.52), (-0.17, 0.52)])  # fmt: skip
            line([(-0.05, 0.50), (-0.05, 0.27), (0.05, 0.27), (0.05, 0.50)])
        elif what == "tape":
            for r in (0.30, 0.10):
                line(ring(0, 0.34, r))
            for k in range(3):
                b = 2 * math.pi * k / 3
                line(ring(0.19 * math.cos(b), 0.34 + 0.061 * math.sin(b), 0.06, 14))
        elif what == "chip":
            line([(-0.18, 0.28), (0.18, 0.28), (0.18, 0.40), (-0.18, 0.40), (-0.18, 0.28)])
            for k in range(6):
                u = -0.15 + k * 0.06
                line([(u, 0.28), (u, 0.23)])
                line([(u, 0.40), (u, 0.45)])
        elif what == "disc":
            for r in (0.32, 0.24, 0.16, 0.05):
                line(ring(0, 0.34, r))
            line([(0.36, 0.20), (0.12, 0.33)])
        elif what == "card":
            line([(-0.32, 0.22), (0.26, 0.22), (0.32, 0.24), (0.32, 0.46), (-0.32, 0.46), (-0.32, 0.22)])  # fmt: skip
            rng = np.random.default_rng(4)
            for _k in range(16):
                u, v = rng.uniform(-0.27, 0.27), rng.uniform(0.25, 0.43)
                line([(u, v), (u, v + 0.016)])
        else:
            from pieces.last_sketches import _stroke

            line([(px * 3.4, 0.35 - pz * 1.05) for px, pz in _stroke()], r=0.016)

    def cables(self):
        """From every room, along the floor or down from the balcony, to the foot of
        the last valve."""
        x, y = MIDDLE
        a_way = self.which == "A"

        def climbs(a):
            """Out of the water, up the two steps and in under the bowl."""
            ups = ((2.00, LOW - 0.30), (1.80, LOW - 0.04), (1.72, 0.030), (1.56, 0.045), (1.50, 0.130), (1.30, 0.142), (0.45, 0.145))  # fmt: skip
            return [Vector((x + r * math.cos(a), y + r * math.sin(a), z)) for r, z in ups]

        starts = [(20.7, 27.6), (19.6, 27.5), (20.0, 27.8)] if a_way else []
        for k, (sx, sy) in enumerate(starts):
            # In by the door, over the edge of the pool and along its bottom.
            line = [(sx, sy, 0.03), (sx + 0.3 * (k - 1), 25.6, 0.03), (19.0 + 0.10 * k, 24.4, 0.03), (18.5 + 0.12 * k, 23.75, 0.03)]  # fmt: skip
            line += [(18.4 + 0.12 * k, 23.45, LOW - 0.20), (18.3 + 0.12 * k, 22.9, LOW - 0.42), (18.5 + 0.10 * k, 21.0, LOW - 0.42)]  # fmt: skip
            line = [at(*p) for p in [*line, *climbs(math.radians(112 - 5 * k))]]
            tube("cable", line, 0.022 - 0.004 * k, self.mats["cable" if k != 1 else "flex"], 12)
        many = 9 if a_way else 16
        for k in range(many):
            a = 2 * math.pi * (k + 0.35) / many
            if a_way and (0.6 < a < 2.4 or 4.0 < a < 5.5):
                # Nor by the door, nor hanging before the wall of chips.
                continue
            rim = Vector((x + 6.75 * math.cos(a), y + 6.75 * math.sin(a), 4.52))
            rim.x, rim.y = min(max(rim.x, 13.25), 26.75), min(max(rim.y, 11.25), 24.75)
            if a_way:
                # Down the wall, over the stone and under the water.
                foot = Vector((x + 7.0 * math.cos(a), y + 6.4 * math.sin(a), 0.03))
                near = Vector((x + 5.7 * math.cos(a), y + 5.7 * math.sin(a), 0.03))
                line = [rim, rim.lerp(foot, 0.5) + Vector((0, 0, -0.3)), foot, near]
                line += [Vector((x + 5.3 * math.cos(a + 0.05), y + 5.3 * math.sin(a + 0.05), LOW - 0.35))]  # fmt: skip
                line += [Vector((x + 3.2 * math.cos(a + 0.10), y + 3.2 * math.sin(a + 0.10), LOW - 0.42))]  # fmt: skip
                line += climbs(a)
            else:
                # Across the air, as the ropes of a tent, to the top of its stem.
                end = Vector((x + 0.58 * math.cos(a), y + 0.58 * math.sin(a), 1.19))
                line = []
                for t in np.linspace(0, 1, 9):
                    line.append(rim.lerp(end, t) + Vector((0, 0, -1.10 * 4 * t * (1 - t) * (0.7 + 0.3 * math.sin(k * 2.1)))))  # fmt: skip
            tube("cable", [at(*p) for p in line], float(self.rng.uniform(0.012, 0.022)), self.mats["cable" if k % 3 else "flex"], 10)  # fmt: skip
        if self.moment in ("white", "still"):
            for _k in range(60 if self.moment == "white" else 0):
                a = self.rng.uniform(0, 2 * math.pi)
                spot = Vector((x + 1.70 * math.cos(a), y + 1.70 * math.sin(a), 0.05 + abs(self.rng.normal(0, 0.16))))  # fmt: skip
                rod("ember", 0.0020, 0.030, at(*spot), self.mats["ember"], "Z", 0.0004, 6)

    def chips(self):
        """A wall of circuits behind the last valve, lit from under: hundreds of chips,
        and the tracks that go from one to the next as streets do. Between the two
        banners in A; at both sides of the fountains in B."""
        wall, low, high = 10.0 + plan.THICK / 2 + 0.05, 1.55, 2.50
        parts = ((16.55, 6.90),) if self.which == "A" else ((13.0, 2.0), (25.0, 2.0))
        for x0, wide in parts:
            self.put("chips", (wide, 0.06, high), x0 + wide / 2, wall, low, "board", 0.004)
            for z in (low - 0.03, low + high):
                self.put("chips rail", (wide + 0.06, 0.09, 0.03), x0 + wide / 2, wall, z, "brass", 0.004)  # fmt: skip
            spots, step = [], 0.300
            for i in range(int(wide / step)):
                for j in range(int(high / step)):
                    if self.rng.random() < 0.14:
                        continue
                    x, z = x0 + 0.16 + i * step, low + 0.17 + j * step
                    w, h = (0.17, 0.17) if self.rng.random() < 0.35 else (0.090, 0.210)
                    self.put("a chip", (w, 0.030, h), x, wall + 0.045, z - h / 2, "chip", 0.003)
                    spots.append((x, z))
            for _k in range(int(260 * wide)):
                (ax, az), (bx, bz) = (spots[int(n)] for n in self.rng.integers(0, len(spots), 2))
                if abs(ax - bx) + abs(az - bz) > 1.3:
                    continue
                off = self.rng.uniform(-0.07, 0.07)
                line = [(ax + off, az), (ax + off, (az + bz) / 2), (bx + off, (az + bz) / 2 + (bx - ax) * 0.4), (bx + off, bz)]  # fmt: skip
                tube("track", [at(px, wall + 0.032, pz) for px, pz in line], 0.0036, self.mats["trace"], 1)  # fmt: skip
            for _k in range(int(5 * wide)):
                # Some still have something to say.
                x, z = spots[int(self.rng.integers(0, len(spots)))]
                self.put("a light", (0.016, 0.010, 0.016), x + 0.07, wall + 0.064, z + 0.12, "ember", 0.0)  # fmt: skip
            light = lamp("AREA", "chips light", 5.5 * wide, (0.46, 1.0, 0.70), at(x0 + wide / 2, wall + 0.42, low - 0.25), size=wide * 0.96, size_y=0.05, shape="RECTANGLE")  # fmt: skip
            aim(light, at(x0 + wide / 2, wall, low + 1.5))

    def upstairs(self):
        """What is made out on the balcony: things under sheets, a skeleton of racks,
        somebody of bronze; and a window left open, with its curtain."""
        up = plan.BALCONY[4] + 0.22
        rng = self.rng
        for x, y, w, high in ((15.0, 10.55, 0.9, 1.7), (17.6, 10.5, 1.3, 1.2), (22.4, 10.5, 1.1, 1.9), (25.2, 10.6, 0.8, 1.4), (12.55, 14.0, 1.0, 1.6), (12.55, 22.2, 1.2, 1.3), (27.45, 13.6, 0.9, 1.8), (27.4, 22.6, 1.3, 1.5)):  # fmt: skip
            verts, faces, n, m = [], [], 40, 9
            for j in range(m):
                share = j / (m - 1)
                for k in range(n):
                    a = 2 * math.pi * k / n
                    fold = 1 + (0.10 * math.sin(a * 7 + x) + 0.06 * math.sin(a * 11)) * share
                    square = 1.0 / max(abs(math.cos(a)), abs(math.sin(a))) ** 0.7
                    r = w * 0.42 * square * (0.80 + 0.22 * share) * fold
                    verts.append((r * math.cos(a), r * 0.62 * math.sin(a), high * (1 - share)))
            for j in range(m - 1):
                for k in range(n):
                    a, b = j * n + k, j * n + (k + 1) % n
                    faces.append((a, a + n, b + n, b))
            faces.append(tuple(range(n)))
            add("sheet", smooth(_mesh("sheet", verts, faces), 60), self.mats["sheet"], at(x, y, up), (0, 0, float(rng.normal(0, 0.2))))  # fmt: skip
        # The window: over the balcony on the left, where the moon comes from.
        wx, wy, wz = 12.0 + plan.THICK / 2, 18.4, 5.35
        for size, dy, dz in (((0.10, 1.9, 0.08), 0, 0), ((0.10, 1.9, 0.08), 0, 2.0), ((0.10, 0.08, 2.0), -0.91, 0), ((0.10, 0.08, 2.0), 0.91, 0)):  # fmt: skip
            self.put("window", size, wx, wy + dy, wz + dz, "dark", 0.004)
        sky = emission("window sky", (0.24, 0.36, 0.62), 0.55)
        box("window sky", (0.01, 1.74, 1.92), at(wx - 0.02, wy, wz + 0.08), sky, 0.0)
        leaf = Matrix.Rotation(math.radians(58), 3, "Z")
        for dy, dz, size in ((0.45, 0.0, (0.04, 0.88, 0.05)), (0.45, 1.86, (0.04, 0.88, 0.05)), (0.02, 0.0, (0.04, 0.05, 1.9)), (0.88, 0.0, (0.04, 0.05, 1.9)), (0.45, 0.93, (0.03, 0.88, 0.03))):  # fmt: skip
            spot = Vector((wx + 0.05, wy - 0.90, wz + 0.06 + dz)) + leaf @ Vector((0, dy, 0))
            box("window leaf", size, at(*spot), self.mats["dark"], 0.002, leaf.to_euler())
        verts, faces, cols, rows = [], [], 26, 30
        for j in range(rows + 1):
            for i in range(cols + 1):
                u, v = i / cols, j / rows
                blow = 0.85 * v**1.3 * (0.75 + 0.25 * math.sin(u * 3.0))
                fold = 0.055 * math.sin(u * 30 + v * 3) * (0.4 + 0.6 * v)
                verts.append(at(wx + 0.10 + blow + fold, wy + 0.86 - u * 0.95 - 0.12 * v, wz + 1.98 - v * 1.95 + 0.42 * v * v))  # fmt: skip
        m = cols + 1
        faces = [(j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i) for j in range(rows) for i in range(cols)]  # fmt: skip
        add("curtain", smooth(_mesh("curtain", verts, faces), 80), self.mats["sheet"])
        light = lamp("AREA", "window light", 60.0, (0.55, 0.70, 1.0), at(wx + 0.15, wy, wz + 1.0), size=1.7, size_y=1.9, shape="RECTANGLE")  # fmt: skip
        aim(light, at(*MIDDLE, 0.8))

    def papers(self):
        """Leaflets and dry leaves the wind brings: two or three, or all of them."""
        rng, x, y = self.rng, *MIDDLE
        flying = {"calm": 9, "white": 46, "still": 74, "whole": 0}[self.moment]
        lying = {"calm": 26, "white": 14, "still": 10, "whole": 40}[self.moment]
        for n in range(flying + lying):
            leaf = rng.random() < 0.42
            a, far = rng.uniform(0, 2 * math.pi), rng.uniform(1.5, 6.6)
            if n < flying:
                spot = (x + far * math.cos(a), y + far * math.sin(a), rng.uniform(0.5, 4.4))
                turn = tuple(rng.uniform(-math.pi, math.pi, 3))
                eye = next(shot[1] for shot in SHOTS.values() if shot[0] == self.moment)
                if math.dist(spot, eye) < 1.7:
                    # Right before the lens it would cover half of what there is to see.
                    continue
            else:
                far = rng.uniform(6.0, 7.4)
                spot = (min(max(x + far * 1.3 * math.cos(a), 12.4), 27.6), min(max(y + far * 1.3 * math.sin(a), 10.4), 25.6), 0.006)  # fmt: skip
                turn = (0, 0, rng.uniform(0, 6.3))
            w, h = (0.045, 0.030) if leaf else (0.050, 0.105)
            verts, m = [], 6
            for i in range(m):
                for j in range(m):
                    u, v = 2 * i / (m - 1) - 1, 2 * j / (m - 1) - 1
                    shape = (1 - 0.75 * u * u) if leaf else 1.0
                    verts.append((u * w, v * h * shape, 0.016 * math.sin(u * 2 + v + n) * (1 if n < flying else 0.3)))  # fmt: skip
            faces = [(i * m + j, (i + 1) * m + j, (i + 1) * m + j + 1, i * m + j + 1) for i in range(m - 1) for j in range(m - 1)]  # fmt: skip
            add("paper", smooth(_mesh("paper", verts, faces), 80), self.mats["leaf" if leaf else "paper"], at(*spot), turn)  # fmt: skip

    def haze(self):
        """The moon, that comes through the skylight right on it, and the air."""
        x, y = MIDDLE
        moon = lamp("SPOT", "moonbeam", 12000.0, (0.62, 0.76, 1.0), at(x - 1.6, y + 1.2, 13.0), spot_size=0.235, spot_blend=0.55, shadow_soft_size=0.10)  # fmt: skip
        aim(moon, at(x, y, 0.6))
        mat = bpy.data.materials.new("courtyard air")
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        nodes.clear()
        out, thick = nodes.new("ShaderNodeOutputMaterial"), nodes.new("ShaderNodeVolumeScatter")
        thick.inputs["Density"].default_value = 0.0085
        thick.inputs["Anisotropy"].default_value = 0.35
        links.new(thick.outputs[0], out.inputs["Volume"])
        air = box("air", (15.6, 15.6, 7.9), at(20.0, 18.0, 0.02), mat, 0.0)
        air.visible_shadow = False
        if self.moment != "whole":
            self.shaft(at(x - 1.02, y + 0.76, 8.4), at(x, y, 0.55))

    def shaft(self, top, foot, wide=0.72, wider=1.18):
        """The beam itself: air that shines, more in its middle, inside a cone."""
        g = surfaces.Graph("moon shaft")
        axes = g.node("SeparateXYZ")
        g.put(axes.inputs[0], g.node("TexCoord").outputs["Object"])
        across = g.math("SQRT", g.plus(g.math("POWER", axes.outputs["X"], 2.0), g.math("POWER", axes.outputs["Y"], 2.0)))  # fmt: skip
        inside = g.between(across, 0.10, wider * 0.95, (1.0, 0.0))
        streaks = g.between(g.noise(0.35, 3.0, 0.5, g.moved((1.0, 1.0, 0.10))), 0.30, 0.75, (0.45, 1.25))  # fmt: skip
        much = 0.030 if self.moment == "calm" else 0.012
        glow = g.node("Emission")
        g.put(glow.inputs["Color"], (0.56, 0.72, 1.0))
        g.put(glow.inputs["Strength"], g.times(g.times(g.math("POWER", inside, 1.6), streaks), much))  # fmt: skip
        out = g.mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
        g.mat.node_tree.links.new(glow.outputs[0], out.inputs["Volume"])
        way = Vector(foot) - Vector(top)
        made = lathe("moon shaft", [(0, 0.0), (wide, 0.0), (wider, way.length), (0, way.length)], g.mat, top, way.to_track_quat("Z", "Y").to_euler(), 48)  # fmt: skip
        made.visible_shadow = made.visible_diffuse = False


SHOTS = {
    # The eye, what it looks at, the lens and the exposure.
    "A": ("calm", (20.35, 25.62, 1.62), (19.95, 18.0, 1.80), 21, 1.5),
    "B": ("calm", (20.35, 25.62, 1.62), (19.95, 18.0, 1.90), 21, 1.5),
    "white": ("white", (22.75, 15.25, 1.62), (19.9, 18.15, 1.62), 26, 0.35),
    "still": ("still", (21.72, 16.28, 1.60), (19.95, 18.05, 1.66), 23, 1.45),
    "whole": ("whole", (22.10, 20.35, 1.62), (19.95, 17.95, 1.60), 26, 0.9),
}


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shot", choices=SHOTS, required=True)
    parser.add_argument("--of", choices=("A", "B"), default="A")
    stage.add_arguments(parser)
    args = parser.parse_args(argv)
    moment, eye, look, lens, exposure = SHOTS[args.shot]
    which = args.shot if args.shot in "AB" else args.of
    stage.new_scene(args)
    display.night_sky(0.12)
    made = Courtyard(which, moment)
    if moment == "whole":
        # The first light of the day, by the skylight.
        dawn = lamp("AREA", "dawn", 420.0, (1.0, 0.70, 0.50), at(20.0, 18.0, 8.6), size=9.0)
        aim(dawn, at(20.0, 18.0, 0.0))
    made.museum.moon.data.energy = 2.6
    if moment in ("white", "still"):
        # It takes everything there is: the lanterns are left as embers.
        for face, light, _chance in made.museum.lanterns:
            face.color, light.data.energy = (0.10, 0, 0, 1), light.data.energy * 0.10
        made.museum.moon.data.energy = 0.9
    for obj in bpy.data.objects:
        if obj.type == "LIGHT":
            # Nor seen through the water, as a pane of light at the bottom.
            obj.visible_transmission = False
    bpy.context.scene.cycles.use_light_tree = True
    target = Vector(at(*look))
    hand = Vector(at(eye[0] - 0.25, eye[1], eye[2] - 0.25))
    if moment != "white":
        display.torch(tuple(hand), tuple(target), 120, 24, 70, share=0.09, lens=False)
    stage.camera(at(*eye), target, lens, target, 8.0)
    stage.prepare(args, exposure)
    bpy.context.scene.cycles.volume_bounces = 0
    bpy.context.scene.cycles.transmission_bounces = 8
    stage.render(args, exposure)


if __name__ == "__main__":
    main()
