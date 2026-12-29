"""The whole museum in grey boxes of the right size, with its light in place,
to judge the round before anything is modelled. Only the first display case is
the real one.

What moves is worked out from the time alone, so any picture can be made on
its own and in any order: `Museum.show(t)` puts everything where it is at `t`.
"""

import functools
import math
import random

import bpy
import cables
import courtyard
import numpy as np
import plan
import punched
import room as display
from mathutils import Euler, Matrix, Quaternion, Vector
from moves import (
    Cards,
    Tracks,
    about,
    dripping,
    flashing,
    looping,
    needle,
    sparks,
    turned,
    when_it_hits,
)
from pieces.great_machine import tell
from plan import at
from shapes import add, aim, box, emission, lamp, lathe, material, rod, text, tube
from walk import ENDING, LENGTH, Way, eased

NIGHT = display.NIGHT
WARM, ORANGE = (1.0, 0.80, 0.56), (1.0, 0.30, 0.055)
G = 9.81

# When things happen, in seconds of the round.
PASSES_THE_LAMP = 20.0
MACHINE_STARTS = 25.2
CARDS_FLY = 44.6
REELS_START = 49.6
# How often the skylight drips: the engine is told, for the rings on the water.
DRIPS = 3.6
# Half as long and half as wide as each ember that flies.
EMBER = (0.016, 0.0027)
# Where the other leak is, over the stone.
LEAK = (25.95, 20.20)
SCREEN_ON = 61.4
OVERLOAD, SPARKS, BREAKS, GOES_BACK, WHOLE = 95.4, 101.0, 104.0, 112.9, 115.9
# The courtyard's lanterns, in watts, how bright they look and their colour, that of an old
# bulb: each has its own piece of wall, and it is the S that lights the room.
LANTERN, LANTERN_FACE, OLD_BULB = 3.4, 1.7, (1.0, 0.66, 0.34)
# The cases with a light of their own at night, by their number, and its watts: neither the moon
# nor any lamp gets to them.
LIT_CASES = {21: 0.22, 22: 0.22, 24: 0.20, 27: 0.12, 30: 0.12}
# The lamp that swings among the valves, which only lights what is under it; and
# what each bay of them adds to the light of its own glass.
BULB, BANK = 42.0, 11.0
# What the guard's heater gives, that gets no further than his chair; and the lamp of the
# operator's table, among the tapes.
HEATER, TABLE = 6.0, 9.0
# What the last valve gives, and what falls on it from the roof: less, for it to be the
# brightest thing there. And how much bigger than drawn it is.
HEART, HALO, LAST_VALVE = 78.0, 5.0, 2.40


def last_turn(t):
    """How far round the last valve is. Its S always looks at the guard: at the door until
    somebody comes in, and then it turns as they go round it, swaying a little."""
    each, angles = _looks()
    return float(np.interp(t * each, np.arange(len(angles)), angles))


@functools.cache
def _looks(each=10):
    way, (x, y) = Way(), plan.LAST_CASE
    wanted = []
    for k in range(round(LENGTH * each) + 1):
        px, py = way.spot(way.gone(k / each)[0])
        if k / each < 66:
            px, py = 20.2, 26.3
        wanted.append(math.atan2(py - y, px - x) + math.pi / 2)
    wanted = np.unwrap(wanted)
    # It has its weight: it begins before and ends after.
    reach = np.exp(-0.5 * (np.arange(-30, 31) / each / 1.1) ** 2)
    found = np.convolve(np.pad(wanted, 30, mode="edge"), reach / reach.sum(), mode="valid")
    now = np.arange(len(found)) / each
    return each, found + math.radians(5) * np.sin(2 * math.pi * now / 11.0)


# When everything is taken out of Blender for the engine.
TAKEN = 80.0


def _glow(name, colour, strength):
    """Light whose strength each object says in the red of its colour."""
    mat = emission(name, colour, 1.0)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    light = next(node for node in nodes if node.type == "EMISSION")
    about, split = nodes.new("ShaderNodeObjectInfo"), nodes.new("ShaderNodeSeparateColor")
    times = nodes.new("ShaderNodeMath")
    times.operation, times.inputs[1].default_value = "MULTIPLY", strength
    links.new(about.outputs["Color"], split.inputs[0])
    links.new(split.outputs[0], times.inputs[0])
    links.new(times.outputs[0], light.inputs["Strength"])
    return mat


def _glass(name, share, tint=(0.75, 0.90, 0.88)):
    """A pane for a fast render: mostly not there, with some shine and film."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    clear, film = nodes.new("ShaderNodeBsdfTransparent"), nodes.new("ShaderNodeBsdfPrincipled")
    film.inputs["Base Color"].default_value = (*tint, 1.0)
    film.inputs["Roughness"].default_value = 0.12
    mix, out = nodes.new("ShaderNodeMixShader"), nodes.new("ShaderNodeOutputMaterial")
    mix.inputs[0].default_value = share
    links.new(clear.outputs[0], mix.inputs[1])
    links.new(film.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    mat.surface_render_method = "BLENDED"
    mat.use_transparent_shadow = True
    return mat


def _water():
    """Dark and nearly a mirror, with waves that a value moves."""
    mat = material("water", (0.006, 0.012, 0.014), 0.035)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    waves, bump = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeBump")
    waves.noise_dimensions = "4D"
    waves.inputs["Scale"].default_value, waves.inputs["Detail"].default_value = 2.6, 2.0
    where = nodes.new("ShaderNodeNewGeometry")
    links.new(where.outputs["Position"], waves.inputs["Vector"])
    links.new(waves.outputs[0], bump.inputs["Height"])
    bump.inputs["Distance"].default_value = 0.02
    shader = nodes["Principled BSDF"]
    links.new(bump.outputs[0], shader.inputs["Normal"])
    return mat, waves.inputs["W"], bump.inputs["Strength"]


class Flock:
    """Many small pieces in one mesh, each with its own place and turn:
    cards, splinters. Moving the points of one object costs next to nothing."""

    def __init__(self, name, pieces, faces, mat):
        """`pieces`, (how many, points each, 3) round each one's middle."""
        self.pieces = np.asarray(pieces, dtype=np.float32)
        count, points = self.pieces.shape[:2]
        every = [tuple(v + n * points for v in face) for n in range(count) for face in faces]
        self.mesh = bpy.data.meshes.new(name)
        self.mesh.from_pydata(self.pieces.reshape(-1, 3).tolist(), [], every)
        self.mesh.materials.append(mat)
        self.object = add(name, self.mesh)

    def pose(self, where, axes, angles):
        """Each piece's middle, and how far it has turned round its axis."""
        c, s = np.cos(angles)[:, None, None], np.sin(angles)[:, None, None]
        k, v = axes[:, None, :], self.pieces
        turned = v * c + np.cross(k, v) * s + k * np.sum(k * v, axis=2, keepdims=True) * (1 - c)
        placed = turned + where[:, None, :]
        self.mesh.vertices.foreach_set("co", placed.astype(np.float32).ravel())
        self.mesh.update()

    def hide(self, hidden):
        self.object.hide_render = hidden


def _directions(rng, count):
    found = rng.normal(size=(count, 3))
    return found / np.linalg.norm(found, axis=1, keepdims=True)


class Museum:
    def __init__(self, finished=False):
        """`finished`, in the building `building.py` makes and with the pieces
        that are done in their cases; the rest of what is in it is still in
        grey."""
        self.finished = finished
        self.rng = np.random.default_rng(74589)
        self.chance = random.Random(74589)
        self.labels, self.turning = [], []
        # What goes along a way of its own, and the lamps that change: see
        # `moves.py` and `lamps.rs`.
        self.tracks, self.lamps = Tracks(), []
        # Where the skylight drips, when for the first time and how often: in grey, never.
        self.drip = [0.0, 0.0, 0.0, 0.0]
        self.mats = {
            "wall": material("grey wall", 0.30, 0.85),
            "floor": material("grey floor", 0.11, 0.30),
            "stone": material("stone", 0.34, 0.22),
            "thing": material("grey thing", 0.34, 0.50),
            "dark": material("dark grey", 0.060, 0.45),
            "metal": material("grey metal", 0.45, 0.32, 0.8),
            "wood": material("grey wood", (0.120, 0.075, 0.048), 0.45),
            "paper": material("grey card", (0.62, 0.55, 0.40), 0.75),
            "pane": _glass("grey pane", 0.025),
            "splinter": _glass("splinter", 0.30, (0.72, 0.92, 0.90)),
            "tube": _glow("tube", ORANGE, 38.0),
            "lantern": _glow("lantern", (1.0, 0.74, 0.44), LANTERN_FACE),
            "green": emission("green trace", (0.10, 1.0, 0.32), 5.0),
            "exit": emission("grey exit", (0.02, 0.80, 0.24), 2.2),
            "neon": emission("neon", (1.0, 0.10, 0.62), 9.0),
            "blue": emission("cold blue", (0.12, 0.42, 1.0), 9.0),
            "pilot": emission("pilot", (1.0, 0.30, 0.035), 6.0),
            "screen": _glow("screen", (0.42, 0.78, 1.0), 3.5),
            "chip": _glow("the S", (1.0, 0.36, 0.08), 7.0),
            "spark": emission("spark", (1.0, 0.72, 0.35), 40.0),
            "sky": emission("night sky", NIGHT, 0.10),
            "number": emission("number", (1.0, 1.0, 1.0), 0.9),
        }
        self.mats["trim"] = self.mats["metal"]
        self.mats["water"], self.phase, self.ripple = _water()
        self._moon()
        if finished:
            import building

            self.mats |= building.materials()
            # What the grey boxes call each thing that has its finish already.
            same = {"wood": "walnut", "stone": "marble", "floor": "computer floor"}
            for grey, real in {**same, "wall": "ceiling"}.items():
                self.mats[grey] = self.mats[real]
            # What is still a box is of dark enamel: pale, it was the first thing
            # one saw in each room.
            self.mats["thing"], self.mats["dark"] = self.mats["grey thing"], self.mats["dark grey"]
            self.mats["paper"] = self.mats["grey card"]
            self.mats["flying card"] = material("flying card", (0.560, 0.470, 0.300), 0.8)
            self.mats["card stripe"] = material("card stripe", (0.360, 0.075, 0.045), 0.8)
            self.mats["drop"] = material("drop", (0.30, 0.34, 0.36), 0.05)
            self.mats["trim"] = material("case brass", (0.40, 0.265, 0.115), 0.30, 0.9)
            building.Building(self)
        else:
            self._shell()
        self._valves_room()
        self._tapes_room()
        self._courtyard()
        for number, _name, where, along in plan.CASES:
            self._case(number, where, along)
        if finished:
            import cards
            import corners
            import details

            mats = {name[5:]: mat for name, mat in self.mats.items() if name.startswith("card ")}
            cards.others(mats)
            corners.Corners(details.Details(self))
            self._ways(self._traces())

    # -- helpers --------------------------------------------------------------

    def put(self, size, x, y, z, mat="thing", bevel=0.006, turn=0.0):
        """A box by the middle of its base, in the plan's metres."""
        return box("grey", size, at(x, y, z), self.mats[mat], bevel, (0, 0, turn))

    def light(self, kind, watts, colour, x, y, z, target=None, shadow=True, **settings):
        made = lamp(kind, "grey light", watts, colour, at(x, y, z), **settings)
        if target:
            aim(made, at(*target))
        # Those without one are for the quick video. In the finished museum they
        # would go through the walls, and leave no corner dark.
        made.data.use_shadow = shadow or self.finished
        return made

    def number(self, number, x, y, z, size=0.20):
        """Its number over it, which turns to whoever looks."""
        if number:
            tag = text("number", str(number), size, self.mats["number"], at(x, y, z), (0, 0, 0))
            self.labels.append(tag)

    # -- the building ---------------------------------------------------------

    def _shell(self):
        for axis, across, start, end, high, holes in plan.WALLS:
            here = start
            pieces = []
            for low, far, sill, head in sorted(holes):
                pieces += [(here, low, 0.0, high), (low, far, 0.0, sill), (low, far, head, high)]
                here = far
            for a, b, low, top in [*pieces, (here, end, 0.0, high)]:
                if b - a < 0.01 or top - low < 0.01:
                    continue
                size = (b - a, plan.THICK) if axis == "x" else (plan.THICK, b - a)
                x, y = ((a + b) / 2, across) if axis == "x" else (across, (a + b) / 2)
                self.put((*size, top - low), x, y, low, "wall", 0.0)
            for a, b, sill, head in holes:
                if sill > 0 and (a, b, sill, head) != plan.PEEP:
                    self._bars(axis, across, a, b, sill, head)
        for name, (left, bottom, right, top, high) in plan.ROOMS.items():
            wide, deep, x, y = right - left, top - bottom, (left + right) / 2, (bottom + top) / 2
            if name != "courtyard":
                self.put((wide + 0.2, deep + 0.2, 0.1), x, y, -0.1, "floor", 0.0)
                self.put((wide + 0.2, deep + 0.2, 0.1), x, y, high, "wall", 0.0)
        # The gaps between rooms: a floor, a roof, and nothing else.
        for left, bottom, right, top, high in ((10, 8, 12, 28, 4.6), (12, 26, 28, 28, 4.6)):
            size = (right - left, top - bottom, 0.1)
            for z, mat in ((-0.1, "floor"), (high, "wall")):
                self.put(size, (left + right) / 2, (bottom + top) / 2, z, mat, 0.0)
        self._sky()
        self._doors()

    def _moon(self):
        """The same for every room."""
        down, side = math.radians(38), math.radians(20)
        self.moon = lamp("SUN", "moon", 2.6, NIGHT, (0, 0, 0), angle=math.radians(0.6))
        way = (
            math.cos(down) * math.cos(side),
            math.cos(down) * math.sin(side),
            -math.sin(down),
        )
        aim(self.moon, way)

    def _sky(self):
        """The night behind the windows and over the skylight: it is seen, and
        lights nothing."""
        for size, x, y, z in (
            ((0.02, 44.0, 9.0), -1.5, 19.0, -1.0),
            ((34.0, 0.02, 9.0), 14.0, 39.2, -1.0),
            ((20.0, 20.0, 0.02), 20.0, 18.0, 10.5),
        ):
            pane = self.put(size, x, y, z, "sky", 0.0)
            pane.visible_shadow = pane.visible_diffuse = pane.visible_volume_scatter = False

    def _bars(self, axis, across, a, b, sill, head):
        """A window's bars, for the moon to draw on the floor."""
        count = max(round((b - a) / (0.62 if b - a < 3 else 1.6)), 1)
        for k in range(1, count):
            along = a + (b - a) * k / count
            x, y = (along, across) if axis == "x" else (across, along)
            self.put((0.05, 0.05, head - sill), x, y, sill, "dark", 0.0)
        rows = max(round((head - sill) / 0.9), 1)
        for k in range(1, rows):
            x, y = ((a + b) / 2, across) if axis == "x" else (across, (a + b) / 2)
            size = (b - a, 0.04, 0.04) if axis == "x" else (0.04, b - a, 0.04)
            self.put(size, x, y, sill + (head - sill) * k / rows, "dark", 0.0)

    def _doors(self):
        # The two that wait for the next museum: shut, with light under them.
        for y, mat, colour in (
            (32.8, "neon", (1.0, 0.10, 0.62)),
            (14.4, "blue", (0.12, 0.42, 1.0)),
        ):
            for side in (-1, 1):
                self.put((0.06, 1.18, 2.37), 27.98, y + side * 0.6, 0.03, "dark", 0.004)
                self.put((0.05, 0.04, 0.30), 27.92, y + side * 0.10, 0.95, "metal")
            self.put((0.02, 2.36, 0.022), 28.02, y, 0.002, mat, 0.0)
            self.light(
                "AREA",
                14,
                colour,
                27.80,
                y,
                0.05,
                (26.0, y, 0.0),
                shape="RECTANGLE",
                size=2.3,
                size_y=0.05,
            )
        # The way out, with its green sign, where the first case has it.
        x, y = 8.85, 28.0 - plan.THICK / 2
        self.put((0.94, 0.05, 2.06), x, y - 0.02, 0, "dark")
        for side in (-1, 1):
            self.put((0.15, 0.02, 0.52), x + side * 0.236, y - 0.05, 1.33, "pilot", 0.0).color = (
                1,
                1,
                1,
                1,
            )
            self.put((0.08, 0.10, 2.15), x + side * 0.52, y - 0.03, 0, "thing")
        self.put((0.34, 0.05, 0.13), x, y - 0.05, 2.32, "exit", 0.0)
        self.light("AREA", 9, (0.03, 1.0, 0.30), x, y - 0.45, 2.40, (x, y, 1.2), size=0.3)

    def _case(self, number, where, along):
        """A cabinet and its glass, with something in it and its card."""
        x, y = where
        wide, deep, tall = plan.CASE
        turn = 0.0 if along == "x" else math.pi / 2
        c, s = math.cos(turn), math.sin(turn)

        def there(px, py):
            return x + px * c - py * s, y + px * s + py * c

        self.put((wide, deep, 0.84), x, y, 0, "wood", 0.006, turn)
        for px in (-1, 1):
            for py in (-1, 1):
                self.put((0.014, 0.014, 0.50), *there(px * 0.445, py * 0.315), 0.84, "trim", 0.0012)
        for py in (-1, 1):
            self.put(
                (0.89, 0.012, 0.012), *there(0, py * 0.315), tall - 0.006, "trim", 0.0012, turn
            )
        for px in (-1, 1):
            self.put(
                (0.012, 0.63, 0.012), *there(px * 0.445, 0), tall - 0.006, "trim", 0.0012, turn
            )
        self.put((0.88, 0.62, 0.49), x, y, 0.842, "pane", 0.0, turn).visible_shadow = False
        # On what is shown, and hardly beyond: each case is an island in the dark.
        self.light("SPOT", 22, WARM, x, y, 2.9, (x, y, 0.9), spot_size=0.52, spot_blend=0.85)
        self.number(number, x, y, 1.52)
        if self.finished:
            import alive
            import cards
            import showcase

            if "card print" not in self.mats:
                self.mats |= {f"card {name}": mat for name, mat in cards.materials().items()}
            mats = {name[5:]: mat for name, mat in self.mats.items() if name.startswith("card ")}
            cards.stand(mats, number, where, showcase.looks_at(x, y, along))
            if number in LIT_CASES:
                self._case_light(x, y, showcase.looks_at(x, y, along), LIT_CASES[number])
            if number in showcase.PIECES:
                alive.wake(self, number, showcase.fill(number, where, along))
                return
        sizes = ((0.42, 0.30, 0.26), (0.30, 0.30, 0.34), (0.50, 0.34, 0.16), (0.36, 0.26, 0.30))
        running = {22: self._paper_tape, 23: self._drum}.get(number)
        if running:
            running(there, turn)
        else:
            self.put(sizes[number % 4], *there(0, 0.04), 0.845, "thing", 0.012, turn)
        self.put((0.15, 0.10, 0.006), *there(-0.30, -0.22), 0.86, "paper", 0.0, turn)

    def _case_light(self, x, y, looks, watts):
        """What is left on at night in the cases no other light gets to: a strip under the rim,
        on the side one looks from, in a channel of brass that keeps it out of one's eyes. It
        shines down and in, on what is shown."""
        out, across = (math.sin(looks), -math.cos(looks)), (math.cos(looks), math.sin(looks))
        # No lower than the rim: from a few steps away its edge would be a bright line, thinner than
        # a point of the picture, that comes and goes.
        px, py, high = x + out[0] * 0.287, y + out[1] * 0.287, plan.CASE[2] - 0.0095
        turned = (0.0, 0.0, looks)
        if "case strip" not in self.mats:
            self.mats["case strip"] = emission("case strip", (1.0, 0.74, 0.44), 3.0)
        box("case channel", (0.600, 0.0130, 0.0060), at(px, py, high), self.mats["trim"], 0.0008, turned)  # fmt: skip
        inner = at(px - out[0] * 0.0010, py - out[1] * 0.0010, high - 0.0016)
        box("case strip", (0.584, 0.0080, 0.0016), inner, self.mats["case strip"], 0.0, turned)
        # Its two ends hang from the rim.
        for side in (-1, 1):
            hook = at(px + across[0] * side * 0.296, py + across[1] * side * 0.296, high + 0.0035)
            box("case channel", (0.0050, 0.0110, 0.0060), hook, self.mats["trim"], 0.0006, turned)
        made = lamp("AREA", "case light", watts, (1.0, 0.76, 0.48), at(px, py, high - 0.0030), size=0.58, size_y=0.010, shape="RECTANGLE")  # fmt: skip
        made.rotation_euler = (0.62, 0.0, looks)

    def turns(self, obj, axis, speed):
        """From now on it goes round `axis`, through its own middle, at that
        many radians a second: see `show`."""
        base = obj.rotation_euler.to_quaternion()
        obj.rotation_mode = "QUATERNION"
        self.turning.append((obj, Vector(axis).normalized(), speed, base))

    def _paper_tape(self, there, turn):
        """Two reels, what reads the tape between them and the tape itself."""
        c, s = math.cos(turn), math.sin(turn)
        self.put((0.70, 0.20, 0.05), *there(0, 0.05), 0.845, "dark", 0.006, turn)
        self.put((0.70, 0.02, 0.30), *there(0, 0.13), 0.895, "thing", 0.004, turn)
        for side in (-1, 1):
            x, y = there(side * 0.215, 0.075)
            for off, r, thick, mat in ((0, 0.085, 0.020, "paper"), (0, 0.022, 0.034, "metal")):
                reel = rod("tape reel", r, thick, at(x, y, 1.055 + off), self.mats[mat], "Z")
                reel.rotation_euler = (math.pi / 2, 0, turn)
                self.turns(reel, (s, -c, 0), 2.1)
            # Off its middle, for one to see it turn.
            for k in range(3):
                a = 2 * math.pi * k / 3
                hole = rod("tape hole", 0.010, 0.024, (0, 0, 0), self.mats["dark"], "Z", steps=16)
                for vert in hole.data.vertices:
                    vert.co.x += 0.050 * math.cos(a)
                    vert.co.y += 0.050 * math.sin(a)
                hole.location, hole.rotation_euler = at(x, y, 1.055), (math.pi / 2, 0, turn)
                self.turns(hole, (s, -c, 0), 2.1)
        self.put((0.14, 0.10, 0.11), *there(0, 0.065), 0.915, "metal", 0.008, turn)
        self.put((0.030, 0.012, 0.012), *there(0, 0.012), 1.000, "green", 0.0, turn)
        # From the bottom of one reel, through it, to the bottom of the other.
        self.put((0.44, 0.022, 0.0015), *there(0, 0.075), 0.970, "paper", 0.0, turn)
        for k in range(4):
            self.put((0.010, 0.010, 0.010), *there(0.28 + k * 0.018, -0.052), 0.868, "pilot", 0.0)
        x, y = there(0, -0.05)
        self.light("POINT", 0.35, (0.35, 1.0, 0.55), x, y, 1.02, shadow=False)

    def _drum(self, there, turn):
        """A cylinder that never stops, and the heads that read it going by."""
        c, s = math.cos(turn), math.sin(turn)
        self.put((0.66, 0.30, 0.04), *there(0, 0.04), 0.845, "dark", 0.006, turn)
        for side in (-1, 1):
            self.put((0.030, 0.24, 0.27), *there(side * 0.275, 0.04), 0.885, "thing", 0.006, turn)
        x, y = there(0, 0.04)
        drum = rod("drum", 0.105, 0.50, at(x, y, 1.030), self.mats["metal"], "Z")
        axle = rod("axle", 0.016, 0.62, at(x, y, 1.030), self.mats["dark"], "Z")
        parts = [drum, axle]
        for k in range(23):
            track = rod("track", 0.1058, 0.010, (0, 0, 0), self.mats["dark"], "Z", 0.0002)
            for vert in track.data.vertices:
                vert.co.z += -0.231 + k * 0.021
            parts.append(track)
        # Where each turn starts.
        mark = box("mark", (0.004, 0.020, 0.49), (0, 0, 0), self.mats["pilot"], 0.0)
        for vert in mark.data.vertices:
            vert.co.x += 0.1055
        parts.append(mark)
        for part in parts:
            part.location = at(x, y, 1.030)
            part.rotation_euler = (0, math.pi / 2, turn)
            self.turns(part, (c, s, 0), 9.0)
        for k in range(12):
            self.put(
                (0.018, 0.050, 0.030),
                *there(-0.231 + k * 0.042, -0.095),
                1.016,
                "thing",
                0.002,
                turn,
            )
        self.put((0.54, 0.014, 0.014), *there(0, -0.115), 1.024, "metal", 0.0, turn)
        for k in range(6):
            self.put((0.010, 0.010, 0.010), *there(0.18 + k * 0.018, -0.115), 0.865, "pilot", 0.0)
        x, y = there(0, -0.18)
        self.light("POINT", 0.5, ORANGE, x, y, 0.98, shadow=False)

    # -- the rooms ------------------------------------------------------------

    def _desk(self):
        """The guard's, seen from the chair."""
        x, y = plan.thing(1)[2]
        self.number(1, x - 0.08, y + 0.2, 1.22, 0.10)
        px, py = next(entry[2] for entry in plan.THINGS if entry[1] == "guard's chair")
        if self.finished:
            from pieces import chair, desk
            from pieces.parts import Facing

            before = set(bpy.data.objects)
            self.desk_lamp = desk.build(at(x, y))
            with Facing(at(px, py), math.radians(plan.CHAIR_TURN)):
                chair.build(at(px, py))
            self._heater()
            for obj in set(bpy.data.objects) - before:
                obj["piece"] = 1
            return
        self.put((0.44, 0.42, 0.04), px, py, 0.42, "wood", turn=math.radians(plan.CHAIR_TURN))
        self.put((1.6, 0.8, 0.05), x, y, 0.70, "wood")
        for px in (-0.74, 0.74):
            for py in (-0.34, 0.34):
                self.put((0.06, 0.06, 0.70), x + px, y + py, 0, "wood")
        self.put((0.42, 0.22, 0.28), x - 0.08, y + 0.16, 0.75, "wood", 0.02)
        self.put((0.10, 0.01, 0.10), x + 0.03, y + 0.045, 0.83, "green", 0.0)
        rod("flask", 0.045, 0.29, at(x + 0.32, y + 0.12, 0.895), self.mats["metal"], "Z")
        self.put((0.30, 0.38, 0.012), x - 0.50, y - 0.10, 0.75, "paper", 0.0, 0.25)
        self.put((0.21, 0.28, 0.006), x - 0.05, y - 0.20, 0.75, "paper", 0.0, -0.1)
        self.put((0.14, 0.10, 0.07), x + 0.34, y - 0.16, 0.75, "paper", 0.02, 0.4)
        rod("clock", 0.055, 0.04, at(x + 0.12, y - 0.10, 0.772), self.mats["metal"], "Z")
        self.light("SPOT", 16, WARM, x - 0.62, y + 0.24, 1.28, (x, y - 0.1, 0.75), spot_size=1.5)
        self.put((0.14, 0.14, 0.12), x - 0.62, y + 0.24, 1.27, "dark", 0.03)
        self.put((0.02, 0.02, 0.52), x - 0.70, y + 0.32, 0.75, "metal", 0.0)

    def _heater(self):
        """The guard's, on at his feet: what lights the chair he got up from."""
        from pieces import heater
        from pieces.parts import Facing

        px, py = next(entry[2] for entry in plan.THINGS if entry[1] == "guard's heater")
        foot, turn = Vector(at(px, py)), math.radians(plan.HEATER_TURN)
        around = Matrix.Rotation(turn, 3, "Z")
        # Where its flex ends, before all of it is turned: at the end of the plug.
        plug = Vector(at(plan.HEATER_PLUG[0] + 0.049, plan.HEATER_PLUG[1], 0.285))
        with Facing(foot, turn):
            heater.build(foot, foot + around.inverted() @ (plug - foot))
        way = around @ Vector((0, -1, 0))
        x, y = px + way.x * 0.115, py + way.y * 0.115
        to = (x + way.x, y + way.y, 0.42)
        self.light("AREA", HEATER, heater.RED, x, y, heater.MIDDLE, to, size=0.26)

    def _valves_room(self):
        self._desk()
        # A lamp over the door, and what hangs by it: something to walk to.
        self.light("SPOT", 15, WARM, 5.2, 7.2, 2.9, (5.2, 7.7, 0), spot_size=1.6, spot_blend=0.9)
        if not self.finished:
            self.put((0.70, 0.04, 0.95), 7.6, 7.85, 1.20, "paper", 0.0)
        self.put((0.50, 0.30, 1.85), 3.1, 7.70, 0, "thing", 0.01)
        self.number(2, 7.4, 10.0, 1.56)

        # The great machine: eight bays with their valves in rows.
        _n, _name, (mx, my), (deep, long, tall), _up = plan.thing(3)
        front, bays = mx + deep / 2, 8
        wide = long / bays
        # What lights in it, by bay and row, and its lamps: each, how strong it
        # is and in which bay.
        self.tubes, self.banks = [], []
        if self.finished:
            self._great_machine(mx, my)
            front = mx + 0.08
        else:
            self.put((deep - 0.30, long, tall), mx - 0.15, my, 0, "dark")
        for bay in range(bays):
            y = my - long / 2 + (bay + 0.5) * wide
            glow = self.light(
                "AREA", 0.0, ORANGE, front + 0.06, y, 1.45, (front + 3, y, 1.2),
                shadow=bay % 2 == 0, shape="RECTANGLE", size=0.8, size_y=1.9,
            )  # fmt: skip
            self.banks.append((glow, BANK, bay))
            if self.finished:
                continue
            self.put((0.30, 0.07, tall), front - 0.15, y - wide / 2 + 0.035, 0, "thing")
            self.put((0.30, wide - 0.07, 0.42), front - 0.15, y + 0.035, 0, "thing")
            self.put((0.30, wide - 0.07, 0.22), front - 0.15, y + 0.035, tall - 0.22, "thing")
            for row in range(6):
                self.put(
                    (0.26, wide - 0.08, 0.02),
                    front - 0.16,
                    y + 0.035,
                    0.44 + row * 0.335,
                    "metal",
                    0.0,
                )
                bank = self._bank(front - 0.10, y + 0.035, 0.46 + row * 0.335, wide - 0.20)
                self.tubes.append((bank, bay, row))
        self.number(3, front + 0.05, my, tall + 0.18, 0.34)

        self._scope()
        # Core memory, the telephone and the lamp.
        x, y = plan.thing(5)[2]
        self.stand_in((0.60, 0.50, 0.90), x, y, 0, "wood")
        self.stand_in((0.44, 0.36, 0.05), x, y, 0.90, "metal")
        self.light("SPOT", 4, WARM, x, y, 2.2, (x, y, 0.9), spot_size=0.6)
        self.number(5, x, y, 1.35)
        x, y = plan.thing(6)[2]
        if self.finished:
            self._valves_things()
        else:
            self.put((0.14, 0.20, 0.28), x, y, 1.36, "dark", 0.02)
            self.handset = self.put((0.05, 0.06, 0.22), 0, 0, 0, "dark", 0.02)
            self.handset.location = at(x - 0.10, y, 0.62)
            self.hook = (x - 0.10, y, 1.38)
        self.light("SPOT", 5, WARM, x - 0.7, y, 3.0, (x, y, 1.3), spot_size=0.7)
        self.number(6, x - 0.12, y, 1.82)
        x, y = plan.thing(7)[2]
        self.nail = (x, y, 4.55)
        self.shade = lathe(
            "shade", [(0.21, 0.0), (0.07, 0.14), (0.03, 0.22)], self.mats["dark"], at(x, y, 2.8)
        )
        self.bulb = self.light(
            "SPOT", BULB, WARM, x, y, 2.86, (x, y, 0), spot_size=1.5, spot_blend=0.75
        )
        self.bulb.data.shadow_soft_size = 0.03

    def _great_machine(self, x, y):
        """The finished one, looking into the room."""
        from pieces.great_machine import Machine
        from pieces.parts import Facing

        before = set(bpy.data.objects)
        foot = at(x, y)
        with Facing(foot, math.pi / 2):
            machine = Machine(foot)
        for obj in set(bpy.data.objects) - before:
            if obj.type == "LIGHT":
                continue
            name = obj.material_slots[0].material.name if obj.material_slots else ""
            # What is switched on asks its object how much, and a piece's corners
            # say it instead.
            if name.startswith("tube"):
                self.tubes.append((obj, 0, 0))
            else:
                obj["piece"] = 3
        self.banks += machine.lamps

    def _bank(self, x, y, z, wide):
        """Eleven valves of a shelf, in two rows: what is alight in all of them, in
        one mesh, and their bases and plates in another. A valve isn't a bar of
        light: it is a line of fire that its plate hides half of."""
        spots = [(0.030, (k - 2.5) * wide / 6) for k in range(6)]
        spots += [(-0.080, (k - 2) * wide / 6) for k in range(5)]

        def tubes(name, parts, mat):
            """Each part: how wide it is, from where to where, and its sides."""
            verts, faces = [], []
            for px, py in spots:
                for r, low, high, sides in parts:
                    base = len(verts)
                    for up in (low, high):
                        for a in range(sides):
                            angle = 2 * math.pi * a / sides
                            verts.append((px + r * math.cos(angle), py + r * math.sin(angle), up))
                    for a in range(sides):
                        b = (a + 1) % sides
                        faces.append((base + a, base + b, base + sides + b, base + sides + a))
                    faces.append(tuple(range(base + sides, base + 2 * sides)))
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(verts, [], faces)
            return add(name, mesh, self.mats[mat], at(x, y, z))

        tubes("bank feet", ((0.0190, 0.0, 0.030, 14), (0.0135, 0.070, 0.112, 12)), "dark")
        # The mirror its top has inside, which is what shines of it from afar.
        tubes("bank tops", ((0.0165, 0.138, 0.150, 12), (0.0125, 0.150, 0.160, 12)), "metal")
        return tubes("bank", ((0.0048, 0.030, 0.138, 6), (0.0125, 0.113, 0.1165, 12)), "tube")

    def _scope(self):
        """A round screen at the end of a tube, on a foot."""
        x, y = plan.thing(4)[2]
        way = Vector((-0.55, -0.83, 0.10)).normalized()
        if not self.finished:
            self.put((0.50, 0.50, 0.95), x, y, 0, "wood")
            body = rod("scope", 0.085, 0.42, at(x, y, 1.28), self.mats["dark"], "Z")
            body.rotation_euler = way.to_track_quat("Z", "Y").to_euler()
            face = rod(
                "trace", 0.068, 0.004, Vector(at(x, y, 1.28)) + way * 0.212, self.mats["green"], "Z"
            )
            face.rotation_euler = body.rotation_euler
            rod("foot", 0.02, 0.26, at(x, y, 1.07), self.mats["metal"], "Z")
        self.light(
            "POINT", 1.6, (0.10, 1.0, 0.32), x + way.x * 0.4, y + way.y * 0.4, 1.32, shadow=False
        )
        self.number(4, x, y, 1.62)

    def _tapes_room(self):
        _n, _name, (cx, cy), (long, deep, tall), _up = plan.thing(8)
        self.reels, self.loops = [], []
        if self.finished:
            from pieces.great_tapes import ASLEEP, Tapes

            before = set(bpy.data.objects)
            tapes = Tapes(at(cx, cy))
            for obj in set(bpy.data.objects) - before:
                obj["piece"] = 8
            for parts, k, side in tapes.reels:
                if k in ASLEEP:
                    continue
                for part in parts:
                    # For its third angle to be the one it turns by.
                    part.rotation_mode = "ZYX"
                    self.reels.append((part, k, side))
            self.loops = [loop for loop in tapes.loops if loop[1] not in ASLEEP]
            # A little on those at the end, that nobody gets near.
            self.light(
                "AREA", 7.0, (0.72, 0.84, 1.0), 18.6, 35.2, 3.7, (18.9, 36.5, 0.9),
                shape="RECTANGLE", size=6.0, size_y=0.3,
            )  # fmt: skip
        flange = display._reel(self.mats["metal"])
        for k in range(0 if self.finished else 16):
            x = cx - long / 2 + (k + 0.5) * long / 16
            self.put((0.68, deep, tall), x, cy, 0, "thing", 0.01)
            self.put((0.56, 0.02, 0.88), x, cy - deep / 2 - 0.004, 0.80, "dark", 0.0)
            for side in (-1, 1):
                where = at(x + side * 0.137, cy - deep / 2 - 0.022, 1.50)
                reel = add("reel", flange, None, where, (math.pi / 2, 0, 0))
                reel.rotation_mode = "ZYX"
                self.reels.append((reel, k, side))
            for light in range(3):
                self.put(
                    (0.012, 0.012, 0.012),
                    x - 0.1 + light * 0.05,
                    cy - deep / 2 - 0.01,
                    1.76,
                    "pilot",
                    0.0,
                )
            # Their pilots light the front they are on, and a few still have the
            # tube over their reels.
            self.light(
                "POINT", 0.055, (1.0, 0.27, 0.030), x - 0.05, cy - deep / 2 - 0.055, 1.775,
                shadow=False, shadow_soft_size=0.02,
            )  # fmt: skip
            if k in (1, 2, 4, 6, 7, 10, 13, 15):
                self.light(
                    "AREA", 2.2, (1.0, 0.86, 0.66), x, cy - deep / 2 - 0.10, 1.80,
                    (x, cy - deep / 2, 1.2), shadow=False, size=0.4,
                )  # fmt: skip
        self.number(8, cx - 3.2, cy - 0.3, tall + 0.22, 0.30)

        # The punch, and what comes out of it.
        x, y = plan.thing(9)[2]
        self.stand_in((0.80, 1.20, 0.80), x, y, 0, "thing", 0.02)
        self.stand_in((0.50, 0.70, 0.25), x - 0.08, y, 0.80, "dark", 0.02)
        self.light("SPOT", 8, WARM, x + 0.3, y, 3.4, (x, y, 0.8), spot_size=0.7)
        self.number(9, x, y, 1.36, 0.26)
        self._cards(x + 0.25, y, 1.06)

        x, y = plan.thing(10)[2]
        for k, (dx, dz) in enumerate(((-0.22, 0), (0.22, 0), (-0.22, 0.40), (0.20, 0.40))):
            self.stand_in((0.40, 0.55, 0.38), x + dx, y, dz, "paper", 0.006, 0.03 * k)
        self.number(10, x, y, 1.05)
        x, y = plan.thing(11)[2]
        self.stand_in((2.20, 0.90, 0.74), x, y, 0, "thing", 0.02)
        self.stand_in((2.20, 0.30, 0.50), x, y - 0.28, 0.74, "thing", 0.02)
        for k in range(100):
            if self.chance.random() < 0.6:
                px, pz = x - 0.95 + (k % 20) * 0.10, 0.84 + (k // 20) * 0.075
                self.stand_in((0.018, 0.012, 0.018), px, y - 0.125, pz, "pilot", 0.0)
        self.number(11, x, y, 1.48)
        x, y = plan.thing(12)[2]
        self.stand_in((0.60, 0.65, 0.95), x, y, 0, "thing", 0.03)
        self.stand_in((0.24, 0.02, 0.30), x, y + 0.10, 0.95, "paper", 0.0)
        self.light("SPOT", 7, WARM, x, y, 3.2, (x, y, 0.8), spot_size=0.7)
        self.number(12, x, y, 1.46)
        x, y = plan.thing(13)[2]
        if not self.finished:
            for k in range(8):
                rod("disc", 0.36, 0.012, at(x, y, 0.30 + k * 0.10), self.mats["metal"], "Z")
            rod("axle", 0.06, 1.05, at(x, y, 0.55), self.mats["dark"], "Z")
        self.light("SPOT", 7, WARM, x, y - 1.2, 3.2, (x, y, 0.7), spot_size=0.6)
        self.number(13, x, y, 1.32)
        x, y = plan.thing(14)[2]
        self.stand_in((0.60, 0.60, 0.006), x, y, 0.0, "dark", 0.0)
        # Its own piece of floor, and not the joints of what is under it.
        loose = "loose tile" if self.finished else "floor"
        from building import LIES

        self.put((0.594, 0.594, 0.035), x + LIES[0], y + LIES[1], 0, loose, 0.002, LIES[2])
        self.number(14, x, y, 0.32, 0.14)
        self._fan()
        self._home_computer()
        if self.finished:
            self._tapes_things()
        x, y = plan.thing(0)[2]
        if not self.finished:
            # Finished, there are stairs in it: see `building._landing`.
            self.put((1.70, 1.20, 4.2), x, y, 0, "wall", 0.0)

    def _fan(self):
        x, y = plan.thing(15)[2]
        self.blades, self.fan = [], (x, y + 0.06, 1.15)
        if not self.finished:
            rod("stand", 0.018, 1.0, at(x, y, 0.5), self.mats["metal"], "Z")
            rod("foot", 0.20, 0.03, at(x, y, 0.015), self.mats["dark"], "Z")
            rod("hub", 0.04, 0.10, at(x, y, 1.15), self.mats["dark"], "Y")
            self.blades = [self.put((0.13, 0.012, 0.20), 0, 0, 0, "metal", 0.0) for _k in range(4)]
        # Low and close, to throw the blades' shadow on the wall.
        self.light("SPOT", 26, WARM, x + 0.5, y + 1.0, 0.35, (x, y, 1.2), spot_size=0.9)
        self.number(15, x, y, 1.62)

    def _home_computer(self):
        x, y = plan.thing(16)[2]
        self.stand_in((0.70, 1.20, 0.70), x, y, 0, "wood")
        self.stand_in((0.40, 0.48, 0.40), x + 0.10, y, 0.70, "dark", 0.03)
        # What is lit on it, all of it switched on at once.
        self.screen = [self.stand_in((0.01, 0.38, 0.29), x - 0.105, y, 0.755, "screen", 0.0)]
        self.stand_in((0.24, 0.42, 0.05), x - 0.24, y, 0.70, "thing", 0.01)
        self.tv = self.light(
            "AREA", 0.0, (0.42, 0.78, 1.0), x - 0.16, y, 0.95, (x - 2, y + 0.6, 0.6), size=0.34
        )
        self.number(16, x, y, 1.32)

    def stand_in(self, *box_, **more):
        """A grey box where there will be something, while there isn't."""
        return None if self.finished else self.put(*box_, **more)

    def _placed(self, make, where, degrees, piece):
        """What `make` makes round a point of the plan, turned that much from
        looking down it. What goes round goes with it."""
        from pieces.parts import Facing

        before, foot = set(bpy.data.objects), Vector(at(*where))
        with Facing(foot, math.radians(degrees)):
            made = make(foot)
        around = Matrix.Rotation(math.radians(degrees), 3, "Z")
        for obj in set(bpy.data.objects) - before:
            if "spin" in obj:
                told = list(obj["spin"])
                pivot = foot + around @ (Vector(told[:3]) - foot)
                obj["spin"] = [*pivot, *(around @ Vector(told[3:6])), *told[6:]]
            name = obj.material_slots[0].material.name if obj.material_slots else ""
            if not name.startswith("screen"):
                obj["piece"] = piece
        return made

    def _tapes_things(self):
        """Everything there is on the floor of that room."""
        from pieces.great_machine import lit
        from pieces.tapes_things import Room

        room = Room()
        self._tapes_work()

        def there(number, high=0.0):
            x, y = plan.thing(number)[2]
            return x, y, high

        self._placed(room.punch, there(9), 90, 9)
        self._placed(room.cards, there(10), 0, 10)
        self._placed(room.console, there(11), 180, 11)
        self._placed(room.teletype, there(12), -104, 12)
        self._placed(room.discs, there(13), -52, 13)
        self._placed(room.tile, there(14), 0, 14)
        self._placed(room.fan, there(15), 170, 15)
        screen = {
            "back": lit("screen", (0.10, 0.22, 0.62), 0.55),
            "words": lit("screen words", (0.55, 0.78, 1.0), 5.5),
        }
        self.screen = self._placed(
            lambda foot: room.home_computer(foot, screen), there(16), -90, 16
        )

    def _tapes_work(self):
        """The table of whoever works there, with its lamp, and what is half done round it."""
        from pieces import tapes_work

        work = tapes_work.Work()
        spots = {name: where for number, name, where, _size, _up in plan.THINGS if not number}
        x, y = spots["operator's table"]
        place, way = self._placed(work.table, (x, y, 0.0), 0, 50)
        light = lamp("SPOT", "work lamp", TABLE, tapes_work.WARM, place, spot_size=2.1, spot_blend=0.6, shadow_soft_size=0.03)  # fmt: skip
        aim(light, place + way)
        x, y = spots["trolley"]
        self._placed(work.trolley, (x, y, 0.0), plan.TROLLEY_TURN, 51)
        x, y = spots["open boxes"]
        self._placed(work.boxes, (x, y, 0.0), 0, 52)

    def _valves_things(self):
        from moves import swinging
        from pieces.valves_things import Things

        things = Things()
        x, y = plan.thing(4)[2]
        self._placed(things.scope, (x, y, 0.0), -33.5, 4)
        x, y = plan.thing(5)[2]
        self._placed(things.memory, (x, y, 0.0), 90, 5)
        x, y = 10.0 - plan.THICK / 2, plan.thing(6)[2][1]
        foot, turn = Vector(at(x, y, 1.55)), Matrix.Rotation(math.radians(-90), 3, "Z")

        def hang(nail, long):
            """Somebody left it off its hook, and it hasn't stopped yet: along
            the wall, that is what it has room for."""
            nail = foot + turn @ (nail - foot)
            return swinging(self.tracks, nail, long, 30.0, 90.0, along=(0, 1, 0), much=0.62)

        self._placed(lambda foot: things.telephone(foot, hang), (x, y, 1.55), -90, 6)

    def _courtyard(self):
        courtyard.Courtyard(self)
        self.moonbeam = courtyard.moonbeam() if self.finished else None
        # The roof with its panes, and the balcony that is only made out.
        a, b, c, d = plan.SKYLIGHT
        for x0, y0, x1, y1 in ((12, 10, 28, b), (12, d, 28, 26), (12, b, a, d), (c, b, 28, d)):
            self.put((x1 - x0, y1 - y0, 0.2), (x0 + x1) / 2, (y0 + y1) / 2, 8.0, "wall", 0.0)
        for k in range(1, 6):
            self.put((0.08, d - b, 0.12), a + (c - a) * k / 6, (b + d) / 2, 8.0, "dark", 0.0)
            self.put((c - a, 0.08, 0.12), (a + c) / 2, b + (d - b) * k / 6, 8.0, "dark", 0.0)
        a, b, c, d, up = plan.BALCONY
        for x0, y0, x1, y1 in ((12, 10, 28, b), (12, d, 28, 26), (12, b, a, d), (c, b, 28, d)):
            self.put((x1 - x0, y1 - y0, 0.22), (x0 + x1) / 2, (y0 + y1) / 2, up, "stone", 0.0)
        # The leak, the chips' wall and the bucket.
        x, y = plan.thing(19)[2]
        self.drop = rod("drop", 0.012, 0.03, at(x, y, 4), self.mats["pane"], "Z", steps=12)
        self.number(19, x, y, 0.35, 0.14)
        x, y = plan.thing(17)[2]
        if self.finished:
            from pieces import chip_wall

            wall = 26.0 - plan.THICK / 2
            self._placed(chip_wall.build, (x, wall, 1.02), 0, 17)
            # What the tube of its lamp gives.
            self.light("AREA", 7, WARM, x, wall - 0.235, 1.95, (x, wall, 1.35), shape="RECTANGLE", size=1.05, size_y=0.03)  # fmt: skip
        else:
            self.put((1.80, 0.12, 1.60), x, y, 0.9, "dark")
            for k in range(24):
                px, pz = x - 0.75 + (k % 8) * 0.21, 1.12 + (k // 8) * 0.48
                self.put((0.13, 0.02, 0.13), px, y - 0.07, pz, "metal", 0.0)
            self.light("SPOT", 8, WARM, x - 0.4, y - 1.6, 3.6, (x, y, 1.6), spot_size=0.8)
        self.number(17, x, y - 0.1, 2.75)
        x, y = plan.thing(18)[2]
        if not self.finished:
            rod("bucket", 0.16, 0.30, at(x, y, 0.15), self.mats["metal"], "Z")
        self.stand_in((0.03, 0.03, 1.3), x + 0.12, y, 0.1, "wood", 0.0)
        self.number(18, x, y, 1.62, 0.14)
        # Lanterns on the walls: what is overloaded at the end.
        self.lanterns = []
        for x, y in plan.LANTERNS:
            face = self.put(plan.LANTERN_SIZE, x, y, plan.LANTERN_LOW, "lantern", 0.03)
            if self.finished:
                self._bracket(x, y)
            # Its bulb is inside, and its glass lets it out: before it, the lantern itself
            # would throw its shadow on the wall it hangs from.
            face.visible_shadow = False
            up = plan.LANTERN_LOW + plan.LANTERN_SIZE[2] / 2
            light = self.light("POINT", LANTERN, OLD_BULB, x, y, up, shadow_soft_size=0.065)
            self.lanterns.append((face, light, self.chance.random()))
        # They go out round the walls, towards the last case as it is seen from
        # where one stands: whoever looks at them ends up looking at it.
        eye = Vector(at(21.95, 16.05, 2.5))

        def heading(each):
            way = each[0].location - eye
            return (math.degrees(math.atan2(way.y, way.x)) - 142) % 360

        self.lanterns.sort(key=heading)
        self._last_case(cables.cable(*cables.CABLES[1]))

    def _bracket(self, x, y):
        """What holds a lantern: its caps of dark brass, the bars between them, and the
        arm that comes out of the plate on the wall."""
        out = (1, 0) if x < 13 else (-1, 0) if x > 27 else (0, 1) if y < 11 else (0, -1)
        back = 0.300 - 0.120
        for z, high in ((2.438, 0.016), (2.746, 0.016)):
            self.put((0.176, 0.176, high), x, y, z, "brass", 0.004)
        self.put((0.110, 0.110, 0.020), x, y, 2.762, "brass", 0.005)
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.put((0.010, 0.010, 0.300), x + sx * 0.081, y + sy * 0.081, 2.450, "brass", 0.001)  # fmt: skip
        px, py = x - out[0] * back, y - out[1] * back
        wide = (0.014, 0.110) if out[0] else (0.110, 0.014)
        self.put((*wide, 0.240), px + out[0] * 0.007, py + out[1] * 0.007, 2.560, "brass", 0.003)  # fmt: skip
        arm = [at(px, py, 2.70), at(px + out[0] * 0.05, py + out[1] * 0.05, 2.79), at(x - out[0] * 0.03, y - out[1] * 0.03, 2.810), at(x, y, 2.775)]  # fmt: skip
        tube("lantern arm", arm, 0.0075, self.mats["brass"], 8)

    def _last_case(self, cable):
        """The processor with its S under a glass box, whole and in pieces, on top of the
        fountain. `cable`, the one the sparks run along, as in the plan."""
        x, y = plan.LAST_CASE
        half, low = plan.LAST_CASE_HALF, plan.LAST_CASE_FOOT
        high = low + plan.LAST_CASE_TALL
        turn = plan.LAST_CASE_TURN
        c, s = math.cos(turn), math.sin(turn)

        def frame(size, px, py, z):
            self.put(size, x + px * c - py * s, y + px * s + py * c, z, "trim", 0.0012, turn)

        for a in (-half, half):
            for b in (-half, half):
                frame((0.018, 0.018, high - low), a, b, low)
            frame((2 * half, 0.018, 0.018), 0, a, high)
            frame((0.018, 2 * half, 0.018), a, 0, high)
        self.valve = None
        if self.finished:
            self._last_valve(x, y, low)
        else:
            rod("stem", 0.02, 0.40, at(x, y, low + 0.20), self.mats["metal"], "Z")
            self.chip = self.put((0.42, 0.05, 0.42), 0, 0, 0, "dark", 0.012)
            self.mark = text(
                "S", "S", 0.36, self.mats["chip"], (0, 0, 0), (math.pi / 2, 0, 0), bold=0.012
            )
            self.back = text(
                "S",
                "S",
                0.36,
                self.mats["chip"],
                (0, 0, 0),
                (math.pi / 2, 0, math.pi),
                bold=0.012,
            )
            self.middle = Vector(at(x, y, low + 0.62))
            self.heart = self.light("POINT", HEART, WARM, x, y, low + 1.05, shadow=False)
        self.halo = self.light(
            "SPOT", HALO, WARM, x, y, 7.6, (x, y, 1), spot_size=0.42, spot_blend=0.6
        )
        self.whole = self.put((2 * half, 2 * half, high - low), x, y, low, "pane", 0.0, turn)
        self.whole.visible_shadow = False
        self._splinters(at(x, y, (low + high) / 2), half, (high - low) / 2, turn)
        # Down from the balcony, over the head of whoever looks: they are seen coming.
        self.cable = [at(*spot) for spot in cable]
        self.sparks = [
            rod("spark", 0.016, 0.030, at(0, 0, -5), self.mats["spark"], "Z", steps=8)
            for _k in range(26)
        ]
        self.flash = self.light("POINT", 0.0, (1.0, 0.66, 0.30), x, y, 0.3, shadow=False)

    def _last_valve(self, x, y, low):
        """The finished one, that shows an S to whoever comes in and another to
        whoever goes round it. See `last_turn`."""
        from pieces.last_valve import Valve
        from pieces.parts import Facing

        before = set(bpy.data.objects)
        foot = at(x, y, low)
        with Facing(foot, last_turn(0.0)):
            self.valve = Valve(foot, self.mats["chip"], LAST_VALVE)
        for obj in set(bpy.data.objects) - before:
            if obj not in self.valve.fires:
                obj["piece"] = 40
            if obj in self.valve.turning:
                obj["base"] = [*obj.location, *obj.rotation_euler]
        self.middle = self.valve.middle
        self.heart = self.light("POINT", HEART, (1.0, 0.40, 0.12), x, y, 0, shadow=False)
        self.heart.location, self.heart.data.shadow_soft_size = self.middle, 0.12

    # -- what moves by itself, for the engine ---------------------------------

    def _traces(self):
        """What people left, and what the building does by itself. It gives where
        sparks come from: the place, how high the floor is under it and which way
        they fly."""
        from pieces.traces import Traces

        traces, wall = Traces(), plan.THICK / 2
        self._placed(traces.tickets, (9.55, 26.50, 0.0), -90, 41)
        self._placed(traces.map, (10.0 - wall, 26.50, 1.86), -90, 41)
        # Clear of the desk's top, that sticks out over its doors.
        self._placed(traces.umbrella, (9.238, 25.98, 0.942), -90, 41)
        self._placed(traces.book, (2.90, 27.30, 0.0), 35, 42)
        self._placed(traces.audio_guide, (2.20, 18.25, 0.905), 90, 43)
        self._placed(lambda foot: traces.glove(foot, 0.6), (17.55, 10.62, 0.450), 0, 44)
        # The flask goes round with him, and each time there is less in its cup.
        for where, turn, left in (
            ((9.52, 27.02, 0.932), 2.4, 0.66),
            ((11.78, 29.44, 0.752), 0.7, 0.33),
            ((18.95, 12.12, 0.001), 0.5, 0.0),
        ):
            self._placed(lambda foot, t=turn, n=left: traces.flask(foot, t, n), where, 0, 45)
        x, y = plan.thing(18)[2]
        self._placed(traces.mop, (x, y, 0.0), 20, 18)
        self._placed(traces.wet_floor, (x + 1.15, y - 0.35, 0.0), 58, 18)
        self._placed(traces.bucket, (*LEAK, 0.0), 0, 46)
        box_ = (28.0 - wall, 35.20, 1.55)
        off = self._placed(traces.fuse_box, box_, -90, 47)
        panel = Vector(at(*box_)) + Matrix.Rotation(math.radians(-90), 3, "Z") @ off
        # Cloth cables that were mended: the machine's, and the one to the last case, twice.
        found = {"panel": (panel, 0.0, (-0.9, -0.1, 0.1))}
        cable = cables.cable(*cables.CABLES[1])
        far, near = len(cable) // 2, len(cable) - 3
        for name, where, along, way in (
            ("machine", (0.18, 20.305, 3.45), (0, 0, 1), (0.8, 0.25, 0.0)),
            ("way", tuple(cable[far]), tuple(cable[far + 1] - cable[far - 1]), (0.5, 0.2, 0.9)),
            # Where it gets to the top of the fountain, before whoever stands there.
            ("last", tuple(cable[near]), tuple(cable[near + 1] - cable[near - 1]), (0.45, -0.10, 1.0)),
        ):  # fmt: skip
            self._placed(lambda foot, a=along: traces.splice(foot, a), where, 0, 48)
            spot = Vector(at(*where)) + Vector(way).normalized() * 0.03
            found[name] = (spot, 0.0, way)
        return found

    def _embers(self, places):
        """What flies off, and the light it gives while it is white hot."""
        first, rest = sparks(self.tracks, places, np.random.default_rng(1101))
        # Thicker than an ember is, for it to be seen from across a room.
        long, r = EMBER
        bar = [(x, y, z) for x in (-long, long) for y in (-r, r) for z in (-r, r)]
        faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        pieces = np.array(rest)[:, None, :] + np.array(bar)[None]
        mat = emission("flying embers", (1.0, 0.42, 0.10), 190.0)
        made = Flock("embers", pieces, faces, mat).object
        made["flock"] = [first, len(rest)]
        tell(made, (0.0, 6.0, 0.0))
        base, track = flashing(self.tracks, places)
        light = [26.0 * c / (4 * math.pi) for c in (1.0, 0.74, 0.42)]
        ahead = base + np.array([1.0, 0, 0])
        lit = base + np.array([0.06, 0, 0])
        self.lamps.append([2, track, *lit, *ahead, *light, 158.0, 0.9, 3.6])

    def _ways(self, places):
        """The way of each thing the engine moves. Everything stays here where it
        is taken out of Blender."""
        self._embers({name: tuple(told) for name, told in places.items()})
        # The guard's lamp has lit the desk already: what is missing is its shine.
        spot = self.desk_lamp.matrix_basis.translation
        down = Vector(at(*plan.thing(1)[2], 0.75)) + Vector((-0.20, -0.10, 0))
        light = [self.desk_lamp.data.energy * c / (4 * math.pi) for c in WARM]
        self.lamps.append([3, -1, *spot, *down, *light, 156.0, 0.35, 2.4])
        rng = np.random.default_rng(2612)
        for k, (loop, n, side) in enumerate(self.loops):
            loop["track"] = looping(
                self.tracks, REELS_START + n * 0.55, side, np.random.default_rng(100 + k // 2)
            )
        for obj in list(bpy.data.objects):
            if "swing" in obj:
                share, quick = obj["swing"]
                # It lies along its own X, and turns round its own Y.
                axis = obj.matrix_basis.to_3x3() @ Vector((0, 1, 0))
                obj["track"] = needle(
                    self.tracks,
                    obj.location,
                    share,
                    MACHINE_STARTS + 0.2,
                    quick > 0.5,
                    tuple(axis),
                    rng,
                )
        self._flock_of(self._jammed())
        if self.valve:
            each, angles = _looks()
            turns = about((0, 0, 1), angles - last_turn(TAKEN))
            track = self.tracks.add(self.valve.middle, 0.0, each, turns, [(0, 0, 0)])
            for obj in self.valve.turning:
                obj["track"] = track
        x, y = plan.thing(19)[2]
        bead = [(0, -0.013), (0.0075, -0.010), (0.0100, -0.003), (0.0070, 0.006), (0.0020, 0.017), (0, 0.022)]  # fmt: skip
        middle = at(x, y, -1.2)
        drop = lathe("detail", bead, self.mats["drop"], middle, steps=12)
        low = plan.WATER_LEVEL + 0.02
        drop["track"] = dripping(self.tracks, middle, 7.92, low, DRIPS)
        self.drip = [*middle[:2], when_it_hits(7.92, low), DRIPS]
        # And another that somebody put a bucket under.
        middle = at(*LEAK, -1.2)
        drop = lathe("detail", bead, self.mats["drop"], middle, steps=12)
        drop["track"] = dripping(self.tracks, middle, 7.92, 0.13, 4.7)

    def _jammed(self):
        """The punch spits its cards out, and they fall round what there is there: the
        punch itself, the wall, and the stand with its text, that none is to cover."""
        from pieces.tapes_things import Room
        from walk import EYES

        x, y = plan.thing(9)[2]

        def of_the_punch(px, py, z=0.0):
            """From its own frame, that looks to its -Y, to the scene's: it looks to +X."""
            return np.array(at(x - py, y + px, z))

        def solid(low, high):
            a, b = of_the_punch(*low, 0.0), of_the_punch(*high)
            return np.minimum(a, b), np.maximum(a, b)

        solids = [
            solid((-0.58, -0.34), (0.58, 0.36, 0.75)),
            solid((-0.56, 0.0), (0.56, 0.34, 0.94)),
            solid((-0.55, 0.10), (-0.33, 0.25, 1.09)),
            solid((0.33, 0.10), (0.55, 0.25, 1.09)),
            solid((-0.14, 0.04), (0.14, 0.24, 1.055)),
            (np.array(at(-0.4, 28.0)), np.array(at(0.14, 37.6, 4.2))),
            (np.array(at(2.18, 32.68)), np.array(at(2.52, 33.02, 3.0))),
        ]
        px, py, z = Room.OUT
        way = of_the_punch(*Room.WAY[:2]) - of_the_punch(0, 0) + (0, 0, Room.WAY[2])
        rng = np.random.default_rng(80)
        eye = np.array(at(5.90, 31.30, EYES))
        return Cards(self.tracks, of_the_punch(px, py, z), way, CARDS_FLY, rng, solids, (eye, 0.9))

    def _flock_of(self, flying):
        """The cards on the floor, where they end up, and the stripe each has along its
        edge: both go with the same tracks. What each is like is in `punched.py`."""
        rng = np.random.default_rng(80)
        body, stripes = [], []
        for where, turn in flying.rest:
            card, across = punched.flat(*punched.punched(rng))
            how = punched.spoiled(rng)
            # Bent, some of it would be under what it lies on: up by as much.
            lies = turned(card * (1, 1, 0), turn)[:, 2].min()
            sinks = lies - turned(punched.bent(card, *how), turn)[:, 2].min()
            up = where + (0, 0, max(sinks, 0.0) + punched.THICK / 2)

            def curved(points, how=how, turn=turn, up=up):
                return turned(punched.bent(points, *how), turn) + up

            body.append(curved(card))
            stripe, bands = punched.stripe((0.0052, 0.0010))
            stripes.append(curved(stripe))
        for name, pieces, faces, mat in (
            ("flying cards", body, across, "flying card"),
            ("card stripes", stripes, bands, "card stripe"),
        ):
            made = Flock(name, np.array(pieces), faces, self.mats[mat]).object
            made["flock"] = [flying.first, flying.count]

    # -- what flies -----------------------------------------------------------

    def _cards(self, x, y, z):
        """Cards of 187 by 83 mm, thrown up and slowed by the air."""
        count, rng = 700, self.rng
        long, wide = 0.0935, 0.0415
        card = [(-long, -wide, 0), (long, -wide, 0), (long, wide, 0), (-long, wide, 0)]
        self.cards = Flock(
            "cards", np.tile(card, (count, 1, 1)), [(0, 1, 2, 3)], self.mats["paper"]
        )
        self.card_from = np.array(at(x, y, z)) + rng.uniform(-0.08, 0.08, (count, 3))
        heading = rng.normal(-0.10, 0.62, count)
        speed = rng.uniform(3.0, 11.0, count)
        self.card_speed = np.stack(
            [np.cos(heading) * speed, np.sin(heading) * speed, rng.uniform(3.5, 9.5, count)], axis=1
        )
        self.card_start = CARDS_FLY + np.sort(rng.uniform(0, 1, count)) ** 1.4 * 3.2
        self.card_axis, self.card_spin = _directions(rng, count), rng.uniform(3, 11, count)

    def _fly_cards(self, t):
        self.cards.hide(t < CARDS_FLY or t > 74)
        if t < CARDS_FLY or t > 74:
            return
        gone = np.maximum(t - self.card_start, 0.0)[:, None]
        # Air slows a card down so much that it falls at 1.9 m/s and no more.
        k = G / 1.9
        slowed = 1 - np.exp(-k * gone)
        where = self.card_from + self.card_speed * slowed / k * np.array([2.4, 2.4, 1.6])
        where[:, 2] += (G / k**2) * slowed[:, 0] - G / k * gone[:, 0]
        floor = 0.004 + 0.012 * (np.arange(len(where)) % 7) / 7
        landed = where[:, 2] <= floor
        where[:, 2] = np.maximum(where[:, 2], floor)
        turned = self.card_spin * np.minimum(gone[:, 0], 2.2)
        turned = np.where(landed, self.card_spin * 0.3, turned)
        axes = np.where(landed[:, None], np.array([[0.0, 0.0, 1.0]]), self.card_axis)
        # Not thrown yet: under the floor.
        where[gone[:, 0] <= 0] = (0, 0, -3)
        self.cards.pose(where, axes, turned)

    def _splinters(self, middle, half, tall, turn):
        """The five panes cut in long splinters that fit each other, of very
        different sizes. The box is worked out straight and turned at the end."""
        rng, thick, columns, cells = self.rng, 0.003, 17, 6

        def cuts(count, least, most):
            """From -1 to 1 in uneven steps."""
            steps = np.concatenate([[0.0], np.cumsum(rng.uniform(least, most, count))])
            return 2 * steps / steps[-1] - 1

        pieces, centres, normals = [], [], []
        faces = [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
        sides = (
            ((1, 0, 0), (0, 1, 0), (0, 0, 1), half, tall),
            ((-1, 0, 0), (0, -1, 0), (0, 0, 1), half, tall),
            ((0, 1, 0), (-1, 0, 0), (0, 0, 1), half, tall),
            ((0, -1, 0), (1, 0, 0), (0, 0, 1), half, tall),
            ((0, 0, 1), (1, 0, 0), (0, 1, 0), half, half),
        )
        for normal, across, up, wide, long in sides:
            normal, across, up = (np.array(v, dtype=float) for v in (normal, across, up))
            out = tall if normal[2] else half
            grid = np.zeros((columns + 1, cells + 1, 2))
            over, along = cuts(columns, 0.35, 1.9), cuts(cells, 0.6, 1.5)
            for i in range(columns + 1):
                for j in range(cells + 1):
                    a, b = over[i], along[j]
                    if 0 < i < columns:
                        a += rng.uniform(-0.32, 0.32) * min(a - over[i - 1], over[i + 1] - a)
                    if 0 < j < cells:
                        b += rng.uniform(-0.42, 0.42) * min(b - along[j - 1], along[j + 1] - b)
                    grid[i, j] = a * wide, b * long
            for i in range(columns):
                for j in range(cells):
                    c = [grid[i, j], grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1]]
                    cut = ((0, 1, 2), (0, 2, 3)) if rng.random() < 0.5 else ((0, 1, 3), (1, 2, 3))
                    for corners in cut:
                        flat = np.array([c[n] for n in corners])
                        points = flat[:, :1] * across + flat[:, 1:] * up + normal * out
                        centre = points.mean(axis=0)
                        both = np.concatenate([points + normal * thick, points - normal * thick])
                        pieces.append(both - centre)
                        centres.append(centre)
                        normals.append(normal)
        centres, normals = np.array(centres), np.array(normals)
        count = len(centres)
        # It gives way at the foot, where the sparks come in.
        away = np.linalg.norm(centres - np.array([0, 0, -tall]), axis=1)
        speed = (1.2 + 2.9 * np.exp(-((away / 0.95) ** 2))) * rng.uniform(0.5, 1.4, count)
        burst = centres + np.array([0, 0, 0.1])
        burst /= np.linalg.norm(burst, axis=1, keepdims=True)
        way = normals * 0.55 + burst * 0.6 + _directions(rng, count) * 0.28
        # The frame never lets go of all of them.
        offs = np.abs(centres)
        held = (np.maximum(offs[:, 0], offs[:, 1]) > half * 0.9) & (offs[:, 2] > tall * 0.80)
        c, s = math.cos(turn), math.sin(turn)
        turned = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        self.splinters = Flock("splinters", np.array(pieces) @ turned, faces, self.mats["splinter"])
        centres, way = centres @ turned + np.array(middle), way @ turned
        self.glass_from, self.glass_speed = centres, way * speed[:, None]
        # Towards where one stands, before and after, only the slow ones go.
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        for x, y in ((21.95, 16.05), (22.75, 18.20), (21.90, 19.90)):
            ahead = np.array(at(x, y, 1.6)) - centres
            ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
            self.glass_speed[np.sum(way * ahead, axis=1) > 0.86] *= 0.50
        self.glass_speed[held & (rng.random(count) < 0.6)] = 0
        still = np.linalg.norm(self.glass_speed, axis=1) == 0
        self.glass_axis = _directions(rng, count)
        self.glass_spin = np.where(still, 0, rng.uniform(2, 13, count))

    @staticmethod
    def slowed(t):
        """How much time has really gone by since the glass broke: at its own
        pace for a moment, then almost still, and back again."""
        gone = t - BREAKS
        if gone <= 0 or t >= WHOLE:
            return 0.0
        if gone < 0.06:
            return gone
        if gone < 0.26:
            share = (gone - 0.06) / 0.20
            return 0.06 + 0.20 * (share - 0.97 * share**2 / 2)
        at_slow = 0.06 + 0.20 * (1 - 0.97 / 2)
        last = at_slow + (GOES_BACK - BREAKS - 0.26) * 0.03
        if t < GOES_BACK:
            return at_slow + (gone - 0.26) * 0.03
        return last * (1 - eased((t - GOES_BACK) / (WHOLE - GOES_BACK)))

    def _fly_glass(self, t):
        real = self.slowed(t)
        self.whole.hide_render = real > 0
        self.splinters.hide(real <= 0)
        if real > 0:
            where = self.glass_from + self.glass_speed * real
            where[:, 2] -= G * real**2 / 2 * (np.linalg.norm(self.glass_speed, axis=1) > 0)
            self.splinters.pose(where, self.glass_axis, self.glass_spin * real)

    # -- every picture --------------------------------------------------------

    def show(self, t, eye):
        """Everything where it is at `t`, seen from `eye`."""
        for tag in self.labels:
            way = Vector(eye) - tag.location
            tag.rotation_euler = (math.pi / 2, 0, math.atan2(way.y, way.x) + math.pi / 2)
        for obj, axis, speed, base in self.turning:
            obj.rotation_quaternion = Quaternion(axis, speed * t) @ base
        self._valves_at(t)
        self._tapes_at(t)
        self._fly_cards(t)
        self._courtyard_at(t)
        self._fly_glass(t)

    def _valves_at(self, t):
        # A pendulum that dies away: from 1.75 m of cord, 2.65 s each way back.
        gone, long = t - PASSES_THE_LAMP, 1.72
        swing = (
            0.34 * math.exp(-gone / 13) * math.sin(math.sqrt(G / long) * gone) if gone > 0 else 0
        )
        x, y, z = self.nail
        where = at(
            x + long * math.sin(swing), y + 0.3 * long * math.sin(swing), z - long * math.cos(swing)
        )
        self.shade.location, self.shade.rotation_euler = where, (0.3 * swing, -swing, 0)
        self.bulb.location, self.bulb.rotation_euler = where, (0.3 * swing, -swing, 0)
        # Starting the machine pulls everything else down for a moment.
        dip = 1 - 0.70 * eased((t - MACHINE_STARTS) / 0.5) * (
            1 - eased((t - MACHINE_STARTS - 1.2) / 2.5)
        )
        self.bulb.data.energy = BULB * dip
        for lamp_, watts, bay in self.banks:
            since = t - MACHINE_STARTS - 0.5 - bay * 0.42
            lamp_.data.energy = watts * (1 - math.exp(-max(since, 0) / 0.9))
        for bank, bay, row in self.tubes:
            late = max(t - MACHINE_STARTS - 0.5 - bay * 0.42 - row * 0.13, 0)
            bank.color = (0.002 + (1 - math.exp(-late / 0.8)), 0, 0, 1)
        if self.finished:
            return
        x, y, z = self.hook
        swing = 0.20 * math.sin(math.sqrt(G / 0.75) * t) * (0.6 + 0.4 * math.sin(t * 0.21))
        self.handset.location = at(x, y + 0.75 * math.sin(swing), z - 0.75 * math.cos(swing))
        self.handset.rotation_euler = (swing, 0, 0)

    def _tapes_at(self, t):
        for reel, k, side in self.reels:
            gone = max(t - REELS_START - k * 0.55, 0.0)
            # One second to reach its pace, and never two at the same one.
            turned = (3.4 + (k * 7 % 5) * 0.35) * (gone - min(gone, 1) + min(gone, 1) ** 2 / 2)
            reel.rotation_euler = (math.pi / 2, 0, turned + side * 0.7 + k)
        x, y, z = self.fan
        for k, blade in enumerate(self.blades):
            angle = t * 2.4 + k * math.pi / 2
            blade.location = at(x + math.sin(angle) * 0.03, y, z + math.cos(angle) * 0.03)
            blade.rotation_euler = (0, angle, 0)
        lit = eased((t - SCREEN_ON) / 0.7)
        for each in self.screen:
            each.color = (lit, 0, 0, 1)
        if not self.finished:
            # First a line across it, which opens.
            self.screen[0].scale = (1, 1, 0.02 + 0.98 * eased((t - SCREEN_ON - 0.25) / 0.45))
        self.tv.data.energy = 16 * lit

    def _courtyard_at(self, t):
        self.phase.default_value = t * 0.35
        shaken = 1 - eased((t - BREAKS) / 5) if t > BREAKS else 0.0
        self.ripple.default_value = (
            0.16 + 0.8 * shaken + 0.25 * eased((t - OVERLOAD) / 5) * (t < BREAKS)
        )
        fall = (t % 3.6) / 3.6 * 3.0
        self.drop.location = at(*plan.thing(19)[2], max(7.9 - G / 2 * fall**2 * 0.55, -1))
        # The lanterns: at rest, too bright, out one by one, and back.
        for n, (face, light, chance) in enumerate(self.lanterns):
            power = 1.0
            if OVERLOAD <= t < WHOLE:
                dies = OVERLOAD + 0.5 + n * 0.46 + chance * 0.1
                power = 1 + 3.2 * eased((t - OVERLOAD) / (dies - OVERLOAD))
                power *= 1 - eased((t - dies) / 0.35)
            elif t >= WHOLE:
                power = 1.7 * eased((t - WHOLE - n * 0.10) / 1.8)
            face.color, light.data.energy = (power, 0, 0, 1), LANTERN * power
        self.moon.data.energy = 2.6 + 1.4 * eased((t - OVERLOAD - 4) / 3) * (
            1 - eased((t - WHOLE) / 3)
        )
        lit = 0.55 + 0.45 * eased((t - ENDING) / 4) + 0.8 * eased((t - WHOLE) / 3)
        self.heart.data.energy, self.halo.data.energy = HEART * lit, HALO * lit
        self._sparks_at(t)
        if self.valve:
            for obj in self.valve.fires:
                obj.color = (lit, 0, 0, 1)
            around = Matrix.Rotation(last_turn(t) - last_turn(0.0), 3, "Z")
            for obj in self.valve.turning:
                base = obj["base"]
                obj.location = self.middle + around @ (Vector(base[:3]) - self.middle)
                obj.rotation_euler = (around @ Euler(base[3:]).to_matrix()).to_euler()
            return
        turn = 0.5 + 0.10 * t if t < BREAKS else 0.5 + 0.10 * (BREAKS + self.slowed(t))
        turn = turn if t < WHOLE else 0.5 + 0.10 * (BREAKS + t - WHOLE)
        for part, out, more in (
            (self.chip, 0.0, 0.0),
            (self.mark, 0.032, 0.0),
            (self.back, 0.032, math.pi),
        ):
            a = turn + more
            part.location = self.middle + Vector((math.sin(a) * out, -math.cos(a) * out, 0))
        self.chip.location.z -= 0.21
        self.chip.rotation_euler = (0, 0, turn)
        self.mark.rotation_euler = (math.pi / 2, 0, turn)
        self.back.rotation_euler = (math.pi / 2, 0, turn + math.pi)
        self.mark.color = self.back.color = (lit, 0, 0, 1)

    def _sparks_at(self, t):
        share = (t - SPARKS) / (BREAKS - SPARKS)
        running = 0 < share < 1
        self.flash.data.energy = 22.0 if running else 0.0
        for spark in self.sparks:
            spark.hide_render = not running
        if not running:
            return
        place = share * (len(self.cable) - 1)
        k = min(int(place), len(self.cable) - 2)
        here = Vector(self.cable[k]).lerp(Vector(self.cable[k + 1]), place - k)
        self.flash.location = here + Vector((0, 0, 0.12))
        for n, spark in enumerate(self.sparks):
            # Each one flies for a third of a second, over and over.
            life = (t * 3 + n / len(self.sparks)) % 1.0
            a, up = n * 2.4 + int(t * 3 + n / len(self.sparks)) * 1.7, 0.6 + (n * 7 % 5) * 0.25
            out = 0.55 * life
            height = up * life - 1.1 * life**2
            spark.location = here + Vector((math.cos(a) * out, math.sin(a) * out, max(height, 0.0)))
