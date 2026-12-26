"""The courtyard: an old marble fountain in the middle of it, with the last valve on top,
and what hangs round it. The guard walks round its pool, on dry stone.

`grey_museum.py` builds the room and calls this for all that stands in it. The engine makes
by itself what moves: the threads of water, the waves, what is seen at the bottom of the
pool and what its lamps send up to the walls. For a picture out of Blender, `PICTURES` asks
for all of that here.
"""

import math

import bpy
import cables
import numpy as np
import plan
import surfaces
from mathutils import Matrix, Vector
from plan import at
from shapes import _mesh, add, aim, box, emission, lamp, lathe, material, rod, smooth, text, tube

PICTURES = False
MIDDLE = plan.LAST_CASE
LEVEL, DEEP = plan.WATER_LEVEL, 0.46
WALL = 10.0 + plan.THICK / 2
ORANGE = (1.0, 0.36, 0.09)
# From, to and how high, on the wall in front of the door.
CHIPS = (17.10, 22.90, 2.66, 1.50)
BANNERS = (
    (13.32, 16.0, 90), (13.32, 20.6, 90), (26.68, 15.4, -90), (26.68, 20.2, -90),
    (13.78, 11.32, 180), (26.22, 11.32, 180),
)  # fmt: skip
EMBLEMS = ("valve", "tape", "chip", "disc", "card", "S")


def materials():
    made = {
        "old marble": surfaces.fountain_marble("fountain marble", LEVEL),
        "bronze": material("fountain bronze", (0.150, 0.105, 0.050), 0.34, 0.9),
        "green bronze": material("old bronze", (0.050, 0.092, 0.068), 0.60, 0.3),
        "band": material("dark band", (0.026, 0.025, 0.024), 0.16),
        "cloth": material("banner cloth", (0.120, 0.012, 0.014), 0.92),
        "night cloth": material("banner night", (0.012, 0.026, 0.060), 0.92),
        "gold": material("banner gold", (0.66, 0.42, 0.14), 0.55),
        "pale": material("banner pale", (0.60, 0.55, 0.44), 0.85),
        "cable": material("balcony cable", (0.016, 0.014, 0.013), 0.55),
        "flex": material("balcony flex", (0.130, 0.085, 0.040), 0.90),
        "board": material("wall board", (0.0055, 0.0300, 0.0190), 0.32),
        "trace": material("wall trace", (0.62, 0.42, 0.16), 0.30, 1.0),
        "chip": material("wall chip", (0.012, 0.012, 0.013), 0.30),
        "sheet": material("balcony sheet", (0.42, 0.41, 0.37), 0.95),
        "porcelain": material("fountain porcelain", (0.60, 0.57, 0.49), 0.14),
        "jewel": emission("terminal jewel", (1.0, 0.38, 0.09), 2.6),
    }
    if PICTURES:
        made |= {
            "coin": material("coin", (0.72, 0.40, 0.16), 0.28, 1.0),
            "silver coin": material("silver coin", (0.70, 0.69, 0.66), 0.24, 1.0),
            "tile": material("pool tile", (0.030, 0.092, 0.098), 0.30),
            "water": clear_water("pool water"),
            "drop": clear_water("drops", False),
        }
    return made


def clear_water(name, sheet=True):
    """Clear, a little green, and bent as water bends; a sheet lets what lights the
    bottom through."""
    g = surfaces.Graph(name)
    shader = g.principled(
        base_color=(0.86, 0.96, 0.94), roughness=0.0, ior=1.333, transmission_weight=1.0
    )
    path, clear = g.node("LightPath"), g.node("BsdfTransparent")
    g.put(clear.inputs["Color"], (0.72, 0.88, 0.86) if sheet else (0.95, 0.98, 0.97))
    return g.done(g.layer(path.outputs["Is Shadow Ray"], shader, clear.outputs[0]))


class Courtyard:
    def __init__(self, museum):
        self.rng = np.random.default_rng(88)
        self.mats = {**museum.mats, **materials()}
        # Where a thread of water falls, for its rings.
        self.falls = [plan.thing(19)[2]]
        self.floor()
        self.fountain()
        self.pool()
        self.banners()
        self.cables()
        self.chips()
        self.upstairs()

    def put(self, name, size, x, y, z, mat, bevel=0.004, rot=(0, 0, 0)):
        return box(name, size, at(x, y, z), self.mats[mat], bevel, rot)

    def turned(self, name, profile, x, y, z, mat, steps=96, rot=(0, 0, 0)):
        return lathe(name, profile, self.mats[mat], at(x, y, z), rot, steps)

    def middle(self, name, profile, z, mat, steps=96, rot=(0, 0, 0)):
        return self.turned(name, profile, *MIDDLE, z, mat, steps, rot)

    @staticmethod
    def carved(obj):
        """Its stone has to be seen from near, and it is round: each corner carries its
        colour, as in what is in the cases, and not a sheet that would show where it ends."""
        obj["piece"] = 49
        return obj

    # -- the fountain ---------------------------------------------------------

    def floor(self):
        """Stone from the walls to the pool, that is a round hole in it."""
        x, y = MIDDLE
        left, bottom, right, top, _high = plan.ROOMS["courtyard"]
        rows, n = 13, 192
        verts, faces = [], []
        for j in range(rows):
            for k in range(n):
                # Its corners have to be corners: every eighth of a turn there is one.
                a = 2 * math.pi * k / n
                c, s = math.cos(a), math.sin(a)
                far = min(
                    ((right if c > 0 else left) - x) / c if abs(c) > 1e-6 else math.inf,
                    ((top if s > 0 else bottom) - y) / s if abs(s) > 1e-6 else math.inf,
                )
                r = plan.RIM - 0.05 + (far - plan.RIM + 0.05) * j / (rows - 1)
                verts.append(at(x + r * c, y + r * s, 0.0))
        for j in range(rows - 1):
            for k in range(n):
                a, b = j * n + k, j * n + (k + 1) % n
                faces.append((a, a + n, b + n, b))
        add("courtyard floor", _mesh("courtyard floor", verts, faces), self.mats["stone"])
        # A band of dark marble round the parapet, between two lines of brass.
        for r, wide, mat in ((4.95, 0.21, "band"), (4.988, 0.022, "trim"), (4.722, 0.022, "trim")):
            low, up = r - wide, 0.0016 if mat == "band" else 0.0024
            band = [(r, 0.0), (r, up), (low, up), (low, 0.0)]
            self.middle("inlay", band, 0.0, mat, 192)

    def fountain(self):
        """A parapet to sit on, three steps under the water, a bowl like a shell, and
        the drum the valve stands on, with bronze mouths all round that pour into the
        bowl and from the bowl into the pool."""
        x, y = MIDDLE
        wide, pool, high = plan.RIM, plan.POOL, plan.RIM_HIGH
        # Its foot, its waist and the slab on top, worn by those who sat on it.
        self.carved(self.middle("parapet", [
            (wide, 0.0), (wide, 0.045), (wide - 0.012, 0.058), (wide - 0.040, 0.070), (wide - 0.052, 0.085),
            (wide - 0.052, high - 0.115), (wide - 0.040, high - 0.095), (wide - 0.012, high - 0.080), (wide + 0.012, high - 0.066),
            (wide + 0.018, high - 0.050), (wide + 0.018, high - 0.018), (wide + 0.004, high - 0.004), (wide - 0.020, high),
            (pool + 0.020, high), (pool - 0.004, high - 0.005), (pool - 0.015, high - 0.020), (pool - 0.015, high - 0.055), (pool, high - 0.070),
            (pool, LEVEL - DEEP if PICTURES else LEVEL - 0.05),
        ], 0.0, "old marble", 192))  # fmt: skip
        for r, z, tall in ((plan.STEPS, LEVEL - 0.10, 0.12), (1.62, LEVEL + 0.02, 0.10)):
            step = [(r, 0.0), (r, tall - 0.02), (r - 0.02, tall), (0.5, tall)]
            self.carved(self.middle("step", step, z, "old marble", 8, (0, 0, math.pi / 8)))
        self.basin(1.56, 0.36, 0.46, 16)
        self.fluted(0.56, 0.52, 0.80)
        for r, z in ((0.645, 1.285), (0.620, 1.325)):
            self.middle("collar", [(r, 0.0), (r + 0.016, 0.014), (r, 0.030)], z, "bronze")
        foot = plan.LAST_CASE_FOOT
        self.carved(self.middle("top", [
            (0.600, -0.190), (0.625, -0.165), (0.710, -0.115), (0.900, -0.080), (1.010, -0.068), (1.030, -0.060),
            (1.030, -0.016), (1.018, -0.004), (1.000, 0.0), (0, 0.0),
        ], foot, "old marble", 128))  # fmt: skip
        for many, first, far, high, out, up, falls_on, thick in plan.THREADS:
            for k in range(many):
                a = 2 * math.pi * (k + first) / many
                c, s = math.cos(a), math.sin(a)
                if first == 0:
                    mouth = (x + (far - 0.055) * c, y + (far - 0.055) * s, high)
                    self.turned("mouth", [(0.050, -0.03), (0.058, 0.0), (0.040, 0.022), (0.018, 0.026), (0.016, 0.060), (0.012, 0.060), (0.011, 0.0)],
                                *mouth, "green bronze", 28, (0, math.pi / 2, a))  # fmt: skip
                if PICTURES:
                    self.thread((x + far * c, y + far * s, high), (out * c, out * s, up), falls_on, thick)  # fmt: skip
        light = lamp("AREA", "under the bowl", 4.0, ORANGE, at(x, y, 0.77), size=1.2)
        aim(light, at(x, y, 4.0))
        # Under the slab, between each mouth and the next: without them what the moon leaves
        # in its shadow, that is all the middle of the bowl, would be a black hole.
        for k in range(10):
            a = 2 * math.pi * (k + 0.5) / 10
            spot = at(x + 0.84 * math.cos(a), y + 0.84 * math.sin(a), 1.27)
            lamp("POINT", "under the slab", 0.50, (1.0, 0.72, 0.44), spot, shadow_soft_size=0.05)

    def basin(self, r, z, high, petals):
        """A round bowl of marble with its lip, like a shell."""
        lip = [
            (r * 0.30, 0.0), (r * 0.34, 0.03), (r * 0.62, high * 0.34), (r * 0.90, high * 0.78), (r * 1.0, high * 0.92),
            (r * 1.03, high * 0.97), (r * 1.03, high), (r * 0.99, high * 1.02), (r * 0.94, high * 0.97), (r * 0.86, high * 0.80),
            (r * 0.58, high * 0.42), (0, high * 0.30),
        ]  # fmt: skip
        made = self.carved(self.middle("basin", lip, z, "old marble", 144))
        for vert in made.data.vertices:
            a, far = math.atan2(vert.co.y, vert.co.x), math.hypot(vert.co.x, vert.co.y)
            much = 1 + 0.055 * (far / r) ** 2 * abs(math.cos(a * petals / 2))
            vert.co.x *= much
            vert.co.y *= much
        self.middle("basin water", [(r * 0.90, high * 0.86), (0, high * 0.86)], z, "water")

    def fluted(self, r, z, high, count=20):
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
        mesh = smooth(_mesh("column", verts, faces), 32)
        return self.carved(add("column", mesh, self.mats["old marble"], at(*MIDDLE, z)))

    # -- the water ------------------------------------------------------------

    def pool(self):
        """Its lamps, that light the fountain from under, and its water: flat, that the
        engine moves and sees through; or, for a picture, with its waves, its floor of
        little tiles and the coins there are on it."""
        x, y = MIDDLE
        pool, low = plan.POOL, LEVEL - DEEP
        for k in range(8):
            a = 2 * math.pi * (k + 0.5) / 8
            px, py = x + 2.62 * math.cos(a), y + 2.62 * math.sin(a)
            if PICTURES:
                lamp("POINT", "under water", 5.0, (1.0, 0.74, 0.48), at(px, py, LEVEL - 0.34), shadow_soft_size=0.05)  # fmt: skip
            else:
                # Its water lets no light through there: right over it, and as it comes out.
                lamp("POINT", "under water", 3.0, (0.72, 0.65, 0.41), at(px, py, LEVEL + 0.07), shadow_soft_size=0.06)  # fmt: skip
        if not PICTURES:
            self.middle("water", [(pool + 0.004, 0.0), (1.50, 0.0)], LEVEL, "water", 192)
            return
        self.middle("pool floor", [(pool, 0.0), (0, 0.0)], low, "tile", 128)
        for _k in range(170):
            a = self.rng.uniform(0, 2 * math.pi)
            far = min(2.15 + abs(self.rng.normal(0, 0.45)), pool - 0.04)
            r = self.rng.uniform(0.010, 0.014)
            tilt = (self.rng.normal(0, 0.08), self.rng.normal(0, 0.08), 0)
            self.turned("coin", [(r, 0), (r, 0.0018), (0, 0.0018)], x + far * math.cos(a), y + far * math.sin(a), low + 0.002, "coin" if self.rng.random() < 0.7 else "silver coin", 20, tilt)  # fmt: skip
        self.surface()
        self.dancing()

    def surface(self):
        """A ring of water, from the steps to the parapet, with the waves it has."""
        x, y = MIDDLE
        n, rows = 640, 76
        far = np.linspace(1.50, plan.POOL + 0.004, rows)
        turn = np.arange(n) * 2 * math.pi / n
        gx = x + far[:, None] * np.cos(turn)
        gy = y + far[:, None] * np.sin(turn)
        high = np.zeros_like(gx)
        for kx, ky, much in ((2.1, 0.9, 0.0010), (-1.3, 2.7, 0.0009), (4.9, -3.1, 0.0005)):
            high += much * np.sin(kx * gx + ky * gy)
        for k, (px, py) in enumerate(self.falls):
            away = np.hypot(gx - px, gy - py)
            high += 0.0062 * np.exp(-away * 1.7) / (1 + 2.0 * away) * np.sin(away * 38.0 + k * 1.9)
        verts = np.stack([gx - plan.FIRST_CASE[0], gy - plan.FIRST_CASE[1], high + LEVEL], axis=-1)
        index = np.arange(n * rows).reshape(rows, n)
        nxt = np.roll(index, -1, axis=1)
        faces = np.stack([index[:-1], index[1:], nxt[1:], nxt[:-1]], axis=-1)
        mesh = bpy.data.meshes.new("pool")
        mesh.from_pydata(verts.reshape(-1, 3).tolist(), [], faces.reshape(-1, 4).tolist())
        mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), dtype=bool))
        add("pool", mesh, self.mats["water"])

    def dancing(self):
        """The light the water throws back on the walls and under the balcony."""
        for x, y, turn, watts in ((17.6, 16.0, 0.0, 17), (22.4, 20.2, 2.0, 17), (17.8, 20.2, 4.0, 12), (22.3, 15.9, 1.0, 12)):  # fmt: skip
            light = lamp("SPOT", "off the water", watts, (1.0, 0.72, 0.46), at(x, y, LEVEL + 0.05), spot_size=2.6, spot_blend=1.0, shadow_soft_size=0.01)  # fmt: skip
            aim(light, at(x, y, 6.0))
            light.data.use_nodes = True
            nodes, links = light.data.node_tree.nodes, light.data.node_tree.links
            glow = nodes["Emission"]
            where, move = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeMapping")
            move.inputs["Location"].default_value = (turn, turn * 0.7, 0)
            bent, web = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeTexVoronoi")
            bent.inputs["Scale"].default_value = 3.0
            web.feature = "DISTANCE_TO_EDGE"
            web.inputs["Scale"].default_value = 14.0
            mix = nodes.new("ShaderNodeVectorMath")
            mix.operation = "MULTIPLY_ADD"
            mix.inputs[1].default_value = (0.32, 0.32, 0.32)
            # Wide and with no edge: any thinner, and the ceiling would seem to have veins.
            line = nodes.new("ShaderNodeMapRange")
            line.interpolation_type = "SMOOTHERSTEP"
            line.inputs["From Min"].default_value, line.inputs["From Max"].default_value = 0.0, 0.30
            line.inputs["To Min"].default_value, line.inputs["To Max"].default_value = 2.40, 0.42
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
        tube("thread", [at(*p) for p in points], r, self.mats["drop"], 4)
        last = start + way * now
        self.falls.append((last.x, last.y))
        for _k in range(26):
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
            profile = [(math.sin(a), -math.cos(a)) for a in np.linspace(0, math.pi, 9)]
            made = lathe("bead", profile, self.mats["drop"], (0, 0, -9), steps=14)
            mesh = made.data
            mesh.name = "bead"
            mesh.use_fake_user = True
            bpy.data.objects.remove(made)
        obj = add("bead", mesh, None, at(*spot))
        obj.scale = (r, r, r * float(self.rng.uniform(0.9, 1.35)))
        return obj

    # -- what hangs round it --------------------------------------------------

    def banners(self):
        """What is on, on cloth that hangs from the balcony."""
        for n, (x, y, turn) in enumerate(BANNERS):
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
            bar = rod("banner bar", 0.018, wide + 0.12, on(0, 1.0), self.mats["trim"], "X", 0.002, 20)  # fmt: skip
            bar.rotation_euler = (0, math.pi / 2, a)

            def line(points, mat="gold", r=0.0070, on=on):
                tube("banner line", [on(u, v, 0.012) for u, v in points], r, self.mats[mat], 3)

            line([(-0.45, 0.03), (0.45, 0.03)])
            line([(-0.45, 0.97), (0.45, 0.97)])
            self.emblem(EMBLEMS[n], line)
            for k, words in enumerate(("DE LA VÁLVULA", "AL CHIP", "FROM TUBE TO CHIP")):
                spot = on(0, 0.745 + k * 0.060, 0.075)
                text("banner words", words, (0.100, 0.150, 0.066)[k], self.mats["pale"], spot, (math.pi / 2, 0, a), 0.002)  # fmt: skip

    @staticmethod
    def emblem(what, line):
        """A drawing in gold for each."""

        def ring(u, v, r, n=28):
            turns = np.linspace(0, 2 * math.pi, n)
            return [(u + r * math.cos(b), v + 0.323 * r * math.sin(b)) for b in turns]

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
        """From the balcony to under the valve, as the ropes of a tent: high enough to
        walk under them. Each ends in a terminal of the drum, and so they feed it."""
        # The ring all the terminals are bolted to, round the neck of the drum.
        ring = [(0.610, 0.0), (0.636, 0.004), (0.640, 0.010), (0.640, 0.050), (0.636, 0.056), (0.618, 0.060)]  # fmt: skip
        self.middle("bus bar", ring, plan.LAST_CASE_FOOT - 0.200, "bronze", 96)
        for k, (degrees, hangs) in enumerate(cables.CABLES):
            line = cables.cable(degrees, hangs)
            tone = "flex" if k in (1, 4) else "cable"
            wide = (0.021, 0.016, 0.019, 0.014, 0.017)[k]
            tube("cable", [at(*p) for p in line], wide, self.mats[tone], 10)
            # What holds it to the rail.
            r = 0.034
            self.turned("cable end", [(0, -0.045), (r, -0.040), (r, 0.030), (r * 0.7, 0.045), (0, 0.045)],
                        *line[0], "bronze", 24, (0, math.pi / 2.6, math.radians(degrees)))  # fmt: skip
            self.terminal(line, wide, degrees)

    def terminal(self, line, wide, degrees):
        """What a cable goes into: a porcelain insulator with its skirts, bolted to the ring
        round the drum, a lug with its nut at the end of the cable, and a little light that
        says there is current."""
        a = math.radians(degrees)
        out, end = Vector((math.cos(a), math.sin(a), 0)), Vector(line[-1])
        foot = Vector((*MIDDLE, plan.LAST_CASE_FOOT - 0.172)) + out * 0.634
        way = end - foot
        rot, long = way.to_track_quat("Z", "Y").to_euler(), way.length

        def turned(name, profile, spot, mat, steps=40):
            return lathe(name, profile, self.mats[mat], at(*spot), rot, steps)

        turned("terminal flange", [(0.038, 0.0), (0.038, 0.007), (0.026, 0.012), (0.0, 0.012)], foot, "bronze")  # fmt: skip
        for k in range(4):
            b = math.pi / 4 + k * math.pi / 2
            aside = rot.to_matrix() @ Vector((0.031 * math.cos(b), 0.031 * math.sin(b), 0.007))
            turned("terminal bolt", [(0.0050, 0.0), (0.0050, 0.0040), (0.0, 0.0046)], foot + aside, "trim", 6)  # fmt: skip
        # Three skirts, each as a mushroom, and the neck between them.
        body, start, each = [(0.020, 0.010)], 0.024, (long - 0.070) / 3
        for k in range(3):
            z = start + k * each
            body += [(0.019, z), (0.040, z + 0.004), (0.042, z + 0.009), (0.040, z + 0.014), (0.024, z + 0.022), (0.019, z + 0.030)]  # fmt: skip
        body += [(0.017, long - 0.044), (0.0, long - 0.042)]
        turned("insulator", body, foot, "porcelain", 48)
        turned("terminal stud", [(0.0075, long - 0.046), (0.0075, long + 0.012), (0.0, long + 0.013)], foot, "trim", 24)  # fmt: skip
        turned("terminal nut", [(0.0165, long - 0.034), (0.0165, long - 0.022), (0.0075, long - 0.021)], foot, "trim", 6)  # fmt: skip
        # The lug: a sleeve the cable comes out of, along it.
        before = Vector(line[-2]) - end
        turn = before.to_track_quat("Z", "Y").to_euler()
        r = wide + 0.007
        sleeve = [(0.0, -0.016), (r, -0.014), (r + 0.002, -0.006), (r + 0.002, 0.004), (r, 0.006), (r, 0.062), (r + 0.002, 0.064), (r + 0.002, 0.074), (wide, 0.078)]  # fmt: skip
        lathe("lug", sleeve, self.mats["bronze"], at(*end), turn, 32)
        # Beside it, on the ring: a jewel in its bezel.
        b = a + 0.085
        spot = Vector((*MIDDLE, plan.LAST_CASE_FOOT - 0.172)) + Vector((math.cos(b), math.sin(b), 0)) * 0.640  # fmt: skip
        aim_ = (0, math.pi / 2, b)
        lathe("jewel bezel", [(0.0120, 0.0), (0.0120, 0.005), (0.0092, 0.007), (0.0092, 0.004)], self.mats["trim"], at(*spot), aim_, 28)  # fmt: skip
        lathe("jewel", [(0.0092, 0.004), (0.0080, 0.0085), (0.0045, 0.0115), (0.0, 0.0125)], self.mats["jewel"], at(*spot), aim_, 24)  # fmt: skip

    def chips(self):
        """A wall of circuits behind the valve, lit from under: hundreds of chips, and
        the tracks that go from one to the next as streets do."""
        x0, x1, low, high = CHIPS
        wide, wall = x1 - x0, WALL + 0.05
        self.put("chips", (wide, 0.06, high), x0 + wide / 2, wall, low, "board", 0.004)
        for z in (low - 0.03, low + high):
            self.put("chips rail", (wide + 0.06, 0.09, 0.03), x0 + wide / 2, wall, z, "trim", 0.004)  # fmt: skip
        spots, step = [], 0.300
        for i in range(int(wide / step)):
            for j in range(int(high / step)):
                if self.rng.random() < 0.10:
                    continue
                x, z = x0 + 0.19 + i * step, low + 0.15 + j * step
                w, h = (0.17, 0.17) if self.rng.random() < 0.35 else (0.090, 0.210)
                self.put("a chip", (w, 0.030, h), x, wall + 0.045, z - h / 2, "chip", 0.003)
                spots.append((x, z))
        for _k in range(int(200 * wide)):
            (ax, az), (bx, bz) = (spots[int(n)] for n in self.rng.integers(0, len(spots), 2))
            if abs(ax - bx) + abs(az - bz) > 1.3:
                continue
            off = self.rng.uniform(-0.07, 0.07)
            # Where it turns, aslant; and never out of the board.
            turns = float(np.clip((az + bz) / 2 + (bx - ax) * 0.4, low + 0.04, low + high - 0.04))
            line = [(ax + off, az), (ax + off, (az + bz) / 2), (bx + off, turns), (bx + off, bz)]
            track = tube("track", [at(px, wall + 0.032, pz) for px, pz in line], 0.0036, self.mats["trace"], 1)  # fmt: skip
            # There are a thousand, and nobody gets near them.
            track.data.bevel_resolution = 0
        for _k in range(int(6 * wide)):
            # Some still have something to say.
            x, z = spots[int(self.rng.integers(0, len(spots)))]
            made = self.put("a light", (0.016, 0.010, 0.016), x + 0.07, wall + 0.064, z + 0.12, "lantern", 0.0)  # fmt: skip
            made.visible_shadow = False
        # Right by its foot: any lower, and it would wash out the year that is under it.
        light = lamp("AREA", "chips light", 4.6 * wide, (0.46, 1.0, 0.70), at(x0 + wide / 2, wall + 0.32, low - 0.02), size=wide * 0.96, size_y=0.05, shape="RECTANGLE")  # fmt: skip
        aim(light, at(x0 + wide / 2, wall + 0.12, low + 1.1))

    def upstairs(self):
        """What is made out on the balcony: things under sheets."""
        up, rng = plan.BALCONY[4] + 0.22, self.rng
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
            mesh = smooth(_mesh("sheet", verts, faces), 60)
            add("sheet", mesh, self.mats["sheet"], at(x, y, up), (0, 0, float(rng.normal(0, 0.2))))


def moonbeam():
    """The moon, that comes through the skylight right on the valve: the light it gives,
    softer than the valve's own. As wide as it is, the shadow of the slab has no hard edge
    on the water of the bowl."""
    x, y = MIDDLE
    moon = lamp("SPOT", "moonbeam", 1500.0, (0.62, 0.76, 1.0), at(x - 1.6, y + 1.2, 13.0), spot_size=0.235, spot_blend=0.75, shadow_soft_size=1.10)  # fmt: skip
    aim(moon, at(x, y, 0.6))
    return moon


def shaft(much=0.016, wide=0.72, wider=1.18):
    """The beam itself: air that shines, more in its middle, inside a cone. For pictures:
    the engine has its own."""
    x, y = MIDDLE
    top, foot = at(x - 1.02, y + 0.76, 8.4), at(x, y, 0.95)
    g = surfaces.Graph("moon shaft")
    axes = g.node("SeparateXYZ")
    g.put(axes.inputs[0], g.node("TexCoord").outputs["Object"])
    square = g.plus(g.math("POWER", axes.outputs["X"], 2.0), g.math("POWER", axes.outputs["Y"], 2.0))  # fmt: skip
    inside = g.between(g.math("SQRT", square), 0.10, wider * 0.95, (1.0, 0.0))
    streaks = g.between(g.noise(0.35, 3.0, 0.5, g.moved((1.0, 1.0, 0.10))), 0.30, 0.75, (0.45, 1.25))  # fmt: skip
    glow = g.node("Emission")
    g.put(glow.inputs["Color"], (0.56, 0.72, 1.0))
    g.put(glow.inputs["Strength"], g.times(g.times(g.math("POWER", inside, 1.6), streaks), much))
    out = g.mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
    g.mat.node_tree.links.new(glow.outputs[0], out.inputs["Volume"])
    way = Vector(foot) - Vector(top)
    turn: Matrix = way.to_track_quat("Z", "Y").to_matrix()
    made = lathe("moon shaft", [(0, 0.0), (wide, 0.0), (wider, way.length), (0, way.length)], g.mat, top, turn.to_euler(), 48)  # fmt: skip
    made.visible_shadow = made.visible_diffuse = False
