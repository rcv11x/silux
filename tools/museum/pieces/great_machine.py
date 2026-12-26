"""The great machine: eight black racks along the wall, taller than a door. Six of
valves in the open, one that tells what it is doing with little lamps and meters,
and one where it is told what to do, with cables from hole to hole. Before it, the
desk of whoever ran it, with its chair; a ladder that slides along a rail; and the
box of spare valves.

It is as long as `plan.py` gives it and faces -Y. What is alight goes with the
names `museum_to_engine.SWITCHED` knows, and says at each of its corners how it
comes on: see `lit`.
"""

import math

import bpy
import numpy as np
import surfaces
from mathutils import Euler, Matrix, Vector
from shapes import (
    _mesh,
    add,
    aim,
    box,
    lamp,
    lathe,
    lathe_mesh,
    material,
    rod,
    smooth,
    text,
    tube,
)

from pieces.great_sketches import shot
from pieces.parts import MAKER, outline_plate, rounded

SHOT = shot((0.35, -7.70, 1.62), (0.0, 0.0, 1.35), 26) | {"many": True}
UPRIGHT = (math.pi / 2, 0, 0)
ORANGE = (1.0, 0.30, 0.055)
# How many racks, how wide each is, where their fronts are and how deep they are.
RACKS, WIDE, FRONT, DEEP, TALL = 8, 0.95, -0.08, 0.60, 2.66
# Which of them tells, and which is told.
PANEL, BOARD = 2, 5
# The rows of a rack: how high the first is, how far apart they are, how much they
# slope, and how many valves there are along each of its two lines.
ROWS, FIRST, APART, SLOPE, LINE = 6, 0.66, 0.262, math.radians(24), 8
# A valve, as wide and as tall as one of those.
R, H = 0.0225, 0.120
# How each thing alight comes on: `case.vert` has the same numbers.
STEADY, TREMBLES, DIES, BLINKS = 0, 1, 2, 3
# What whoever was in charge of it wrote down, a page and the other.
LOG = (
    ("REGISTRO · LOG", "", "21:10  Arranque.", "21:14  Válvula 3C2, muerta.", "21:20  Cambiada.",
     "22:05  Suma bien.", "22:40  Tarjeta atascada.", "23:15  Relevo. Sin novedad."),
    ("", "", "00:20  Muere la 5D1.", "00:31  Cambiada. Quedan 9.", "01:45  Huele a caliente.",
     "01:50  Era la cena.", "02:30  Resultado: 74589.", "02:58  Se repite, y da igual."),
)  # fmt: skip
# The one that has blown, at the height of the eyes and among all the others, the
# one that is going, and the one that isn't sure: rack, row, line and place.
BLOWN, GOING, UNSURE = (3, 3, 0, 4), (4, 2, 0, 2), (1, 4, 0, 5)
# And the ones that blow one after another, so many seconds after the machine starts:
# `mishaps.rs` has the same ones, for their sparks and their smoke. After the last, the
# rest of their shelf goes out.
BLOWS, GOES_OUT = 8, 10
POPS = {(4, 3, 1, 1 + k): when for k, when in enumerate((3.6, 4.05, 4.45, 4.8, 5.15, 5.5))}
SHELF, SHELF_OUT = (4, 3), 5.65


def lit(name, colour, power, card=None):
    """What `museum_to_engine` switches on with the machine. `card`, the colour of
    what is printed under the light: it is seen by the torch too."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    out, old = nodes["Material Output"], nodes["Principled BSDF"]
    glow, about, times = (
        nodes.new(f"ShaderNode{kind}") for kind in ("Emission", "ObjectInfo", "Math")
    )
    glow.inputs["Color"].default_value = (*colour, 1)
    split = nodes.new("ShaderNodeSeparateColor")
    links.new(about.outputs["Color"], split.inputs[0])
    times.operation, times.inputs[1].default_value = "MULTIPLY", power
    links.new(split.outputs[0], times.inputs[0])
    links.new(times.outputs[0], glow.inputs["Strength"])
    if card is None:
        nodes.remove(old)
        links.new(glow.outputs[0], out.inputs["Surface"])
        return mat
    old.inputs["Base Color"].default_value = (*card, 1)
    old.inputs["Roughness"].default_value = 0.7
    both = nodes.new("ShaderNodeAddShader")
    links.new(old.outputs[0], both.inputs[0])
    links.new(glow.outputs[0], both.inputs[1])
    links.new(both.outputs[0], out.inputs["Surface"])
    return mat


def enamel(name, colour, rough=0.45, dust=0.25):
    """Paint on sheet steel seen from where the rope lets one stand: clouds of it
    darker, and dust on what looks up. Nothing finer than its corners are apart."""
    g = surfaces.Graph(name)
    cloud = g.between(g.noise(0.30, 3.0), 0.30, 0.75)
    tone = g.blend(cloud, tuple(c * 0.78 for c in colour), tuple(c * 1.15 for c in colour))
    shader = g.principled(base_color=tone, roughness=g.plus(rough - 0.08, g.times(cloud, 0.14)))
    return g.done(g.dusted(shader, dust))


def materials():
    return {
        "black": enamel("machine black", (0.017, 0.018, 0.019), 0.50),
        "deck": enamel("machine deck", (0.120, 0.126, 0.122), 0.46, 0.35),
        "inside": material("machine inside", (0.022, 0.022, 0.024), 0.60),
        "steel": surfaces.valve_metal("machine steel", (0.50, 0.50, 0.50), 1.0, 0.28),
        "chrome": surfaces.brushed_aluminium("machine chrome", 0.15),
        "brass": surfaces.brass("machine brass", 0.20),
        "rubber": material("machine rubber", (0.013, 0.013, 0.014), 0.55),
        "ink": material("machine ink", (0.014, 0.012, 0.010), 0.55),
        "red": material("machine red", (0.420, 0.030, 0.015), 0.35),
        "card": material("machine card", (0.62, 0.57, 0.46), 0.75),
        "jack": material("machine jack", (0.0060, 0.0060, 0.0064), 0.30),
        "cloth": material("machine cable", (0.048, 0.038, 0.027), 0.85),
        "cloth red": material("machine red cable", (0.150, 0.020, 0.016), 0.85),
        "cloth pale": material("machine pale cable", (0.250, 0.205, 0.130), 0.85),
        "bakelite": material("machine bakelite", (0.020, 0.0105, 0.0070), 0.24),
        "plate": material("machine plate", (0.170, 0.165, 0.160), 0.46, 0.4),
        "silver": material("machine silver", (0.66, 0.64, 0.60), 0.13, 1.0),
        "milk": material("machine milk", (0.60, 0.59, 0.55), 0.35),
        "glass": surfaces.valve_glass("machine glass", None, 0.0),
        "fire": lit("tube", ORANGE, 46.0),
        "disc": lit("tube disc", ORANGE, 2.2),
        "neon": lit("tube neon", (1.0, 0.33, 0.070), 7.0),
        "lens": material("machine lens", (0.110, 0.030, 0.010), 0.15),
        "dial": lit("tube dial", (1.0, 0.80, 0.50), 0.50, (0.62, 0.56, 0.42)),
        "lino": enamel("machine lino", (0.020, 0.052, 0.038), 0.55, 0.30),
        "leather": enamel("machine leather", (0.030, 0.046, 0.034), 0.42, 0.20),
        "wood": material("machine pine", (0.235, 0.140, 0.066), 0.55),
        "worn": material("machine tread", (0.350, 0.235, 0.130), 0.60),
        "box": material("machine carton", (0.300, 0.215, 0.120), 0.85),
    }  # fmt: skip


class Stamp:
    """A shape repeated many times in one mesh: hundreds of valves as objects
    take Blender longer than all the rest of the museum."""

    def __init__(self, name, mesh, mat):
        self.name, self.mat = name, mat
        self.verts = np.array([v.co for v in mesh.vertices])
        self.faces = [tuple(p.vertices) for p in mesh.polygons]
        self.places, self.told = [], []

    def put(self, at, turn=None, size=1.0, told=(0.0, 0.0, 0.0)):
        self.places.append((np.array(at), np.array(turn or Matrix.Identity(3)) * size))
        self.told.append(told)

    def done(self):
        if not self.places:
            return None
        verts = np.concatenate([self.verts @ turn.T + at for at, turn in self.places])
        count, faces = len(self.verts), []
        for k in range(len(self.places)):
            faces += [tuple(v + k * count for v in face) for face in self.faces]
        mesh = _mesh(self.name, verts.tolist(), faces)
        made = add(self.name, smooth(mesh, 42), self.mat)
        if any(any(told) for told in self.told):
            tell(made, np.repeat(np.array(self.told, dtype=np.float32), count, axis=0))
        return made


def tell(obj, told):
    """Writes at the corners of what is alight how it comes on: after how many
    seconds, in which of the ways above, and a number of its own."""
    told = np.broadcast_to(np.asarray(told, dtype=np.float32), (len(obj.data.vertices), 3))
    layer = obj.data.attributes.new("told", "FLOAT_VECTOR", "POINT")
    layer.data.foreach_set("vector", told.ravel())


def around():
    """A room to photograph it in."""
    from pieces.great_sketches import around as room

    room()


class Machine:
    """What it is made of, by parts. Everything is measured from the middle of its
    foot."""

    def __init__(self, at):
        self.at, self.mats = Vector(at), materials()
        self.rng = np.random.default_rng(1950)
        self.lamps, self.stamps = [], {}
        self.left = -RACKS * WIDE / 2
        self._stamps()
        self.frame()
        for n in range(RACKS):
            middle = self.left + (n + 0.5) * WIDE
            if n == PANEL:
                self.panel(middle)
            elif n == BOARD:
                self.board(middle)
            else:
                self.rack(n, middle)
            self.meters(n, middle)
        self.cables()
        self.desk(-2.06, -0.63)
        self.chair(-1.86, -0.99)
        self.ladder(2.16)
        self.spares(3.12, -0.56)
        for stamp in self.stamps.values():
            stamp.done()

    def on(self, x, y, z):
        return self.at + Vector((x, y, z))

    def put(self, name, size, x, y, z, mat, bevel=0.003, rot=(0, 0, 0)):
        return box(name, size, self.on(x, y, z), self.mats[mat], bevel, rot)

    def glow(self, name, where, to, size, watts, rack):
        """What many small lights give together, as one lamp: off until whoever
        builds it says, and how strong it is meant to be."""
        light = lamp("AREA", name, 0.0, (1.0, 0.36, 0.09), self.on(*where), size=size[0], size_y=size[1],
                     shape="RECTANGLE")  # fmt: skip
        aim(light, self.on(*to))
        self.lamps.append((light, watts, rack))

    # -- the valves -----------------------------------------------------------

    def _stamps(self):
        def stamp(name, profile, steps, mat):
            self.stamps[name] = Stamp(
                name, lathe_mesh(name, profile, None, steps), self.mats[mat or name]
            )

        # Blown: straight, round over the top, and with the tip where it was sealed.
        begins, dome = H * 0.765, H * 0.185
        curve = [math.radians(a) for a in (0, 18, 36, 54, 68, 80)]
        round_ = [(R * math.cos(a), begins + dome * math.sin(a)) for a in curve]
        tip = [(R * 0.150, H * 0.957), (R * 0.105, H * 0.985), (0, H)]
        glass = [(R * 0.82, 0.0), (R * 0.95, 0.005), (R, 0.012), *round_, *tip]
        stamp("glass", glass, 18, "glass")
        top = [(r * 0.965, z - 0.0007) for r, z in round_[1:]] + [(R * 0.10, H * 0.955), (0, H * 0.968)]  # fmt: skip
        stamp("silver", top, 18, "silver")
        stamp("milk", top, 18, "milk")
        base = [(R * 0.92, -0.022), (R * 0.99, -0.018), (R * 0.99, 0.004), (R * 0.80, 0.006), (0, 0.006)]  # fmt: skip
        stamp("base", base, 14, "bakelite")
        # The plate, cut open at its front for the fire to be seen through it.
        verts, faces, sides = [], [], 12
        for k in range(sides + 1):
            # Folded along its back and its two sides, that is what cools it.
            a, far = math.radians(-55 + 290 * k / sides), 0.72 if k % 4 == 0 else 0.57
            for up in (0.245, 0.590):
                verts.append((R * far * math.cos(a), R * far * math.sin(a), H * up))
        for k in range(sides):
            faces.append((2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1))

        def ringed(outer, inner, up, around=14):
            """A disc of mica with its hole, as thin as it is."""
            first = len(verts)
            for k in range(around):
                a = 2 * math.pi * k / around
                for r in (outer, inner):
                    verts.append((R * r * math.cos(a), R * r * math.sin(a), H * up))
            for k in range(around):
                a, b = first + 2 * k, first + 2 * ((k + 1) % around)
                faces.append((a, b, b + 1, a + 1))

        def post(x, y, low, high, r=0.00075):
            """One of the wires that hold it all up."""
            first = len(verts)
            for z in (low, high):
                verts.extend((x + r * c, y + r * s, H * z) for c, s in ((1, 0), (0, 1), (-1, 0), (0, -1)))  # fmt: skip
            for k in range(4):
                a, b = first + k, first + (k + 1) % 4
                faces.append((a, b, b + 4, a + 4))

        ringed(0.88, 0.22, 0.215)
        ringed(0.84, 0.22, 0.612)
        for a in (-55, 55, 180):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            post(R * 0.76 * c, R * 0.76 * s, 0.05, 0.655)
        self.stamps["plate"] = Stamp("plate", _mesh("plate", verts, faces), self.mats["plate"])
        # As thick as it is seen, not as it is: thinner, from across the room it
        # would come and go.
        stamp("fire", [(0.0034, H * 0.12), (0.0034, H * 0.71)], 6, "fire")
        ring = [(R * 0.86, H * 0.640), (R * 0.86, H * 0.652), (R * 0.20, H * 0.652)]
        stamp("disc", ring, 12, "disc")
        stamp("lens", [(0.0098, 0), (0.0092, 0.005), (0.0052, 0.009), (0, 0.0102)], 12, "lens")
        stamp("neon", [(0.0098, 0), (0.0092, 0.005), (0.0052, 0.009), (0, 0.0102)], 12, "neon")
        rim = [(0.0098, 0.0), (0.0145, 0.0), (0.0138, 0.0036), (0.0098, 0.0040)]
        stamp("rim", rim, 16, "chrome")
        stamp("jack", [(0.0076, 0.0006), (0.0, 0.0006)], 10, "jack")
        stamp("jack rim", [(0.0076, 0.0), (0.0112, 0.0), (0.0104, 0.0026), (0.0076, 0.0030)], 12, "brass")  # fmt: skip
        stamp("plug", [(0.0070, -0.002), (0.0105, 0.004), (0.0105, 0.034), (0.0060, 0.046)], 12, "bakelite")  # fmt: skip
        stamp("bolt", [(0.0070, 0), (0.0070, 0.0036), (0.0050, 0.0048), (0, 0.0048)], 10, "steel")
        stamp("knob", [(0.021, 0.0), (0.021, 0.006), (0.0165, 0.010), (0.0150, 0.024), (0, 0.025)], 20, "rubber")  # fmt: skip
        lever = [(0.0050, 0.0), (0.0050, 0.004), (0.0024, 0.005), (0.0036, 0.022), (0, 0.024)]
        stamp("lever", lever, 10, "steel")

    def valve(self, at, turn, size=1.0, told=(0.0, 0.0, 0.0), dead=False):
        """One of them. One that has blown is white where it was silver: it is
        what the air does to it."""
        s = self.stamps
        s["glass"].put(at, turn, size)
        s["base"].put(at, turn, size)
        s["plate"].put(at, turn, size)
        s["milk" if dead else "silver"].put(at, turn, size)
        if not dead:
            s["fire"].put(at, turn, size, told)
            s["disc"].put(at, turn, size, told)

    def facing(self, stamp, x, y, z, told=(0.0, 0.0, 0.0), turn=None):
        """On an upright panel, looking out of it."""
        out = turn or Matrix.Rotation(math.pi / 2, 3, "X")
        self.stamps[stamp].put(self.on(x, y, z), out, 1.0, told)

    def pilot(self, x, y, z, told=None, turn=None):
        """A little lamp in its ring: with `told`, one that lights."""
        self.facing("rim", x, y, z, turn=turn)
        if told is None:
            self.facing("lens", x, y, z, turn=turn)
        else:
            self.facing("neon", x, y, z, told, turn)

    # -- the racks ------------------------------------------------------------

    def frame(self):
        middle, long = 0.0, RACKS * WIDE
        back = FRONT + DEEP
        self.put("back", (long, 0.05, TALL - 0.10), middle, back - 0.03, 0.09, "inside", 0.0)
        self.put(
            "foot", (long + 0.10, DEEP + 0.06, 0.10), middle, FRONT + DEEP / 2, 0, "rubber", 0.004
        )
        self.put(
            "head", (long + 0.10, DEEP + 0.08, 0.07), middle, FRONT + DEEP / 2, 2.63, "black", 0.010
        )
        for n in range(RACKS + 1):
            x = self.left + n * WIDE
            self.put("upright", (0.062, 0.10, 2.55), x, FRONT + 0.05, 0.09, "black", 0.004)
            self.put("upright", (0.044, DEEP - 0.10, 2.55), x, FRONT + 0.34, 0.09, "black", 0.0)
            for k in range(13):
                self.facing("bolt", x, FRONT, 0.18 + k * 0.198)
        # The rail its ladder slides on, over all of it.
        rod("rail", 0.0125, long, self.on(middle, FRONT - 0.055, 2.585), self.mats["steel"], "X", 0.003, 16)  # fmt: skip
        for n in range(RACKS + 1):
            x = self.left + n * WIDE + (0.05 if n == 0 else -0.05 if n == RACKS else 0)
            self.put("rail arm", (0.018, 0.058, 0.018), x, FRONT - 0.028, 2.576, "steel", 0.002)
        # And its name, a letter to each hand's breadth.
        words = f"{MAKER}   CALCULADORA ELECTRÓNICA   ·   ELECTRONIC COMPUTER"
        text("name", words, 0.072, self.mats["brass"], self.on(0, FRONT - 0.0412, 2.6665), UPRIGHT, 0.0012)  # fmt: skip

    def rack(self, n, x):
        """Six shelves that slope to whoever changes a valve."""
        self.louvres(x)
        slope = Matrix.Rotation(SLOPE, 3, "X")
        for row in range(ROWS):
            middle = self.on(x, FRONT + 0.225, FIRST + row * APART)

            def there(dx, dy, dz, middle=middle):
                return middle + slope @ Vector((dx, dy, dz))

            rot = slope.to_euler()
            wide = WIDE - 0.066
            box("shelf", (wide, 0.30, 0.036), there(0, 0, -0.036), self.mats["deck"], 0.003, rot)
            box("lip", (wide, 0.010, 0.050), there(0, -0.151, -0.045), self.mats["deck"], 0.002, rot)  # fmt: skip
            for line in range(2):
                for k in range(LINE):
                    where = (n, row, line, k)
                    if self.rng.random() < 0.02 and where not in (BLOWN, GOING, UNSURE, *POPS):
                        # One that has been taken out: only its socket.
                        continue
                    spot = there(-0.374 + k * 0.104 + line * 0.024, -0.078 + line * 0.135, 0.022)
                    lean = slope @ Matrix.Rotation(self.rng.normal(0, 0.018), 3, "Y")
                    lean = lean @ Matrix.Rotation(self.rng.normal(0, 0.25), 3, "Z")
                    # From one end of the machine to the other, and from the top down.
                    wait = 0.35 + n * 0.34 + (ROWS - row) * 0.10 + self.rng.exponential(0.16)
                    told = (wait, STEADY, self.rng.random())
                    if where == GOING:
                        told = (wait, DIES, 0.0)
                    elif where == UNSURE:
                        told = (wait, TREMBLES, 0.3)
                    elif where in POPS:
                        told = (wait, BLOWS, POPS[where])
                    elif (n, row) == SHELF:
                        told = (wait, GOES_OUT, SHELF_OUT)
                    self.valve(spot, lean, self.rng.uniform(0.97, 1.03), told, where == BLOWN)
                    if where == BLOWN:
                        self.ticket(spot)
            for k in range(3):
                spot = there(-0.30 + k * 0.30, -0.1566, -0.030)
                box("label", (0.080, 0.0010, 0.020), spot, self.mats["card"], 0.0, rot)
                out = (slope @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
                text("mark", f"{n + 1}{'FEDCBA'[row]}{k + 1}", 0.015, self.mats["ink"],
                     there(-0.30 + k * 0.30, -0.1574, -0.020), out)  # fmt: skip
            # What they give together, to the shelf they are on.
            up = middle - self.at + Vector((0, -0.02, 0.150))
            self.glow("row light", up, up - Vector((0, 0, 1)), (0.80, 0.12), 1.05, n)

    def ticket(self, spot):
        """The tag whoever found it left on it, to come back with a new one."""
        ring = [
            spot + Vector((R * 1.05 * math.cos(a), R * 1.05 * math.sin(a) - 0.004, 0.052))
            for a in np.linspace(math.radians(-60), math.radians(240), 12)
        ]
        tie = spot + Vector((0.004, -0.044, 0.044))
        tube("string", [*ring, tie], 0.0009, self.mats["cloth pale"], 2)
        lean = Euler((0.22, 0.10, 0.12))
        turn = lean.to_matrix()
        top = tie + Vector((0, -0.002, 0.004))
        card = turn @ Vector((0, 0, -0.074))
        box("tag", (0.052, 0.0010, 0.074), top + card, self.mats["card"], 0.0, lean)
        flat = (turn @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
        for words, size, down in (("FUNDIDA", 0.0115, 0.030), ("BLOWN", 0.0115, 0.050)):
            text("tag words", words, size, self.mats["red"], top + turn @ Vector((0, -0.0011, -down)), flat, 0.0002)  # fmt: skip

    def louvres(self, x):
        """Under them, the air it breathes."""
        self.put("low panel", (WIDE - 0.066, 0.05, 0.44), x, FRONT + 0.035, 0.10, "black", 0.004)
        for k in range(12):
            self.put("louvre", (WIDE - 0.24, 0.022, 0.0120), x, FRONT + 0.002, 0.160 + k * 0.030, "black", 0.0,
                     (0.62, 0, 0))  # fmt: skip

    def meters(self, n, x):
        """Over each, its three needles and a row of lamps."""
        self.put("top panel", (WIDE - 0.066, 0.05, 0.40), x, FRONT + 0.035, 2.225, "black", 0.004)
        for k, word in enumerate(("VOLTIOS", "AMPERIOS", "CICLOS")):
            self.dial(x - 0.275 + k * 0.275, FRONT + 0.010, 2.455, 0.092, word, self.rng.uniform(0.35, 0.80))  # fmt: skip
        for k in range(10):
            told = None
            if self.rng.random() < 0.62:
                how = BLINKS if self.rng.random() < 0.35 else STEADY
                told = (0.2 + n * 0.30 + k * 0.05, how, self.rng.random())
            self.pilot(x - 0.36 + k * 0.080, FRONT + 0.009, 2.285, told)
        outline_plate("rack plate", rounded(0.200, 0.036, 0.004), [], 0.0016, self.mats["brass"],
                      self.on(x, FRONT + 0.009, 2.247), UPRIGHT, 0.0004)  # fmt: skip
        word = {PANEL: "MANDO", BOARD: "PROGRAMA"}.get(n, "ACUMULADOR")
        text("rack word", f"{n + 1} · {word}", 0.019, self.mats["ink"],
             self.on(x, FRONT + 0.0070, 2.247), UPRIGHT, 0.0002)  # fmt: skip

    def dial(self, x, y, z, r, word, share):
        """A round meter with its needle, facing -Y."""
        mats, spot = self.mats, self.on(x, y, z)
        rim = [(r, 0.0), (r * 1.08, 0.004), (r * 1.08, 0.018), (r * 0.96, 0.026), (r * 0.94, 0.012)]
        add("dial rim", lathe_mesh("dial rim", rim, mats["chrome"], 40), None, spot, UPRIGHT)
        face = add("tube dial", lathe_mesh("dial face", [(r * 0.95, 0.011), (0, 0.011)], None, 32), mats["dial"], spot, UPRIGHT)  # fmt: skip
        tell(face, (0.15 + self.rng.random() * 0.5, STEADY, 0.0))
        for k in range(11):
            a = math.radians(140 - k * 10)
            mark = spot + Vector((r * 0.80 * math.cos(a), -0.0116, r * 0.80 * math.sin(a) - r * 0.30))  # fmt: skip
            long, thick = (0.20, 0.034) if k % 5 == 0 else (0.11, 0.022)
            box("dial mark", (r * long, 0.0006, r * thick), mark, mats["ink"], 0.0, (0, -a, 0))
        # Its foot is where it turns: see `needles`.
        a = math.radians(140 - 100 * share)
        foot = spot + Vector((0, -0.0130, -r * 0.30))
        needle = add("needle", _mesh("needle", *_needle(r)), mats["red"], foot, (0, -a, 0))
        needle["swing"] = [float(share), float(word == "CICLOS")]
        cap = [(r * 0.085, 0.0118), (r * 0.085, 0.0165), (0, 0.0170)]
        add("dial cap", lathe_mesh("dial cap", cap, mats["rubber"], 16), None, spot + Vector((0, 0, -r * 0.30)), UPRIGHT)  # fmt: skip
        text("dial word", word, r * 0.22, mats["ink"], spot + Vector((0, -0.0116, -r * 0.64)), UPRIGHT)  # fmt: skip

    # -- what it is doing -----------------------------------------------------

    def panel(self, x):
        """What it has in each of its registers, in lamps, and what one can do
        about it."""
        front = FRONT + 0.010
        self.put("sheet", (WIDE - 0.066, 0.05, 1.66), x, front + 0.025, 0.555, "deck", 0.004)
        self.louvres(x)
        for block in range(5):
            low = 1.985 - block * 0.180
            self.put("bezel", (0.800, 0.008, 0.150), x, front - 0.004, low - 0.075, "black", 0.003)
            for line in range(3):
                for k in range(16):
                    spot = (
                        x - 0.330 + k * 0.0405 + (k // 4) * 0.018,
                        front - 0.008,
                        low + 0.040 - line * 0.042,
                    )
                    told = None
                    if self.rng.random() < 0.52:
                        quick = BLINKS if self.rng.random() < 0.45 else STEADY
                        told = (0.6 + block * 0.22 + k * 0.03, quick, self.rng.random())
                    self.pilot(*spot, told)
            word = ("ACUMULADOR", "MULTIPLICADOR", "CONTADOR", "ORDEN", "RESULTADO")[block]
            text("register", word, 0.0135, self.mats["card"], self.on(x + 0.0, front - 0.0085, low + 0.0665), UPRIGHT)  # fmt: skip
        for row, z in enumerate((1.050, 0.930)):
            for k in range(12):
                px = x - 0.352 + k * 0.064
                self.put("switch plate", (0.026, 0.004, 0.050), px, front - 0.002, z - 0.025, "chrome", 0.001)  # fmt: skip
                up = self.rng.random() < 0.5
                turn = Matrix.Rotation(math.pi / 2 + (0.42 if up else -0.42), 3, "X")
                self.stamps["lever"].put(self.on(px, front - 0.004, z), turn, 1.25)
                if row == 0:
                    text("switch word", str(k + 1), 0.014, self.mats["ink"], self.on(px, front - 0.0006, z + 0.040), UPRIGHT)  # fmt: skip
        for k in range(5):
            px = x - 0.300 + k * 0.150
            ring = [(0.0, 0.0008), (0.040, 0.0008), (0.040, 0.0)]
            add("knob dial", lathe_mesh("knob dial", ring, self.mats["card"], 28), None, self.on(px, front, 0.780), UPRIGHT)  # fmt: skip
            self.stamps["knob"].put(self.on(px, front, 0.780), Matrix.Rotation(math.pi / 2, 3, "X"))
            a = self.rng.uniform(-2.0, 2.0)
            self.put("knob mark", (0.0026, 0.0010, 0.018), px, front - 0.0255, 0.780, "card", 0.0, (0, a, 0))  # fmt: skip
        # The two that count: what starts it, and what stops it.
        for px, mat, word in ((-0.17, "card", "MARCHA · RUN"), (0.17, "red", "PARO · STOP")):
            button = [(0.034, 0.0), (0.034, 0.010), (0.027, 0.014), (0.025, 0.024), (0, 0.027)]
            add("button", lathe_mesh("button", button, self.mats[mat], 28), None, self.on(x + px, front, 0.655), UPRIGHT)  # fmt: skip
            text("button word", word, 0.016, self.mats["ink"], self.on(x + px, front - 0.0006, 0.600), UPRIGHT)  # fmt: skip
        self.glow("panel light", (x, front - 0.12, 1.62), (x, front, 1.60), (0.7, 0.7), 0.55, PANEL)

    # -- what it is told ------------------------------------------------------

    def board(self, x):
        """Holes and cables: this is what a program was."""
        front = FRONT + 0.020
        self.put("sheet", (WIDE - 0.066, 0.05, 1.66), x, front + 0.025, 0.555, "deck", 0.004)
        self.louvres(x)
        holes = []
        for block in range(4):
            low = 1.880 - block * 0.300
            self.put("plug field", (0.840, 0.010, 0.250), x, front - 0.005, low - 0.125, "black", 0.003)  # fmt: skip
            word = ("ENTRADA · IN", "SUMAR · ADD", "REPETIR · LOOP", "SALIDA · OUT")[block]
            text("field word", word, 0.016, self.mats["card"], self.on(x, front - 0.0106, low + 0.100), UPRIGHT)  # fmt: skip
            for line in range(5):
                for k in range(18):
                    px = x - 0.374 + k * 0.044
                    pz = low + 0.068 - line * 0.042
                    self.facing("jack", px, front - 0.010, pz)
                    self.facing("jack rim", px, front - 0.010, pz)
                    holes.append((px, pz))
        self.glow("board light", (x, FRONT - 0.10, 2.20), (x, front, 1.40), (0.8, 0.05), 1.8, BOARD)
        order = self.rng.permutation(len(holes))
        for k in range(30):
            a, b = holes[order[2 * k]], holes[order[2 * k + 1]]
            if math.hypot(a[0] - b[0], a[1] - b[1]) < 0.14:
                continue
            kind = ("cloth", "cloth", "cloth pale", "cloth red")[int(self.rng.integers(4))]
            self.patch(a, b, front - 0.010, kind)

    def patch(self, a, b, y, kind, thick=None):
        """A cable from a hole to another, which comes out before it hangs."""
        out = Matrix.Rotation(math.pi / 2, 3, "X")
        for px, pz in (a, b):
            self.stamps["plug"].put(self.on(px, y, pz), out)
        (ax, az), (bx, bz) = a, b
        far = math.hypot(ax - bx, az - bz)
        ahead, sag = self.rng.uniform(0.030, 0.085), 0.050 + far * self.rng.uniform(0.18, 0.42)
        line = [self.on(ax, y - 0.040, az)]
        for t in np.linspace(0.06, 0.94, 11):
            drop = sag * 4 * t * (1 - t)
            depth = 0.050 + ahead * math.sin(math.pi * t)
            line.append(self.on(ax + (bx - ax) * t, y - depth, az + (bz - az) * t - drop))
        line.append(self.on(bx, y - 0.040, bz))
        tube("patch", line, thick or self.rng.uniform(0.0042, 0.0056), self.mats[kind], 5)

    def cables(self):
        """From the program to the racks beside it, hanging as cables do, and what
        goes up from all of them together."""
        x = self.left + (BOARD + 0.5) * WIDE
        for k in range(16):
            side = -1 if k % 2 else 1
            a = x + side * self.rng.uniform(0.05, 0.40)
            b = x + side * self.rng.uniform(0.62, 1.75)
            z0, z1 = self.rng.uniform(1.20, 1.95), self.rng.uniform(2.205, 2.215)
            kind = ("cloth", "cloth", "cloth red", "cloth pale")[int(self.rng.integers(4))]
            line, sag = [], 0.16 + 0.22 * abs(b - a) * self.rng.uniform(0.6, 1.2)
            for t in np.linspace(0, 1, 13):
                drop = sag * 4 * t * (1 - t)
                line.append(self.on(a + (b - a) * t, FRONT - 0.030 - 0.055 * math.sin(math.pi * t),
                                    z0 + (z1 - z0) * t - drop))  # fmt: skip
            tube("patch", line, self.rng.uniform(0.0048, 0.0072), self.mats[kind], 5)
            out = Matrix.Rotation(math.pi / 2, 3, "X")
            for end, y in ((line[0], FRONT + 0.010), (line[-1], FRONT + 0.010)):
                self.stamps["plug"].put(Vector((end.x, self.at.y + y, end.z)), out)
        for k in range(7):
            y = FRONT + 0.20 + k * 0.045
            line = [self.on(self.left + 0.2 + k * 0.05, y, 2.735)]
            for px in np.linspace(self.left + 0.8, -self.left - 0.5, 11):
                line.append(self.on(px, y + self.rng.normal(0, 0.012), 2.722 + abs(self.rng.normal(0, 0.012))))  # fmt: skip
            line += [self.on(-self.left - 0.2, 0.44, 2.76), self.on(-self.left - 0.06 + k * 0.035, 0.60, 3.10),
                     self.on(-self.left + 0.0 + k * 0.035, 0.62, 4.40)]  # fmt: skip
            tube("trunk", line, 0.0140, self.mats["cloth"], 6)
        # And what feeds the desk, along the floor.
        for k in range(3):
            line = [self.on(-2.5 + k * 0.06, -0.38, 0.40), self.on(-2.5 + k * 0.06, -0.34, 0.03),
                    self.on(-2.42 + k * 0.05, -0.22, 0.014), self.on(-2.40 + k * 0.05, FRONT, 0.06)]  # fmt: skip
            tube("trunk", line, 0.0110, self.mats["cloth"], 6)

    # -- who ran it -----------------------------------------------------------

    def desk(self, x, y):
        """A steel desk, and on it the slope where its keys are, before the eyes
        of whoever looks over it at the valves."""
        wide, deep, top = 1.52, 0.58, 0.745
        self.put("desk top", (wide, deep, 0.034), x, y, top - 0.034, "black", 0.006)
        self.put("desk lino", (wide - 0.05, deep - 0.05, 0.003), x, y, top - 0.001, "lino", 0.001)
        for side in (-1, 1):
            px = x + side * (wide / 2 - 0.22)
            self.put("desk drawers", (0.40, deep - 0.05, 0.600), px, y, 0.105, "deck", 0.006)
            self.put("desk plinth", (0.36, deep - 0.11, 0.105), px, y, 0, "rubber", 0.0)
            for k in range(3):
                z = 0.125 + k * 0.192
                self.put("drawer", (0.372, 0.012, 0.180), px, y - deep / 2 + 0.022, z, "deck", 0.004)  # fmt: skip
                self.put("drawer pull", (0.120, 0.016, 0.014), px, y - deep / 2 + 0.010, z + 0.128, "chrome", 0.003)  # fmt: skip
        self.put("desk modesty", (wide - 0.8, 0.014, 0.46), x, y + deep / 2 - 0.05, 0.24, "deck", 0.002)  # fmt: skip
        # The slope: its sides, and a panel that leans back.
        foot = self.on(x + 0.10, y + 0.02, top)
        outline = [(-0.020, 0.0), (0.225, 0.0), (0.225, 0.268), (0.150, 0.268), (-0.020, 0.040)]
        for side in (-1, 1):
            verts = [(side * 0.560 + d, py, pz) for d in (-0.006, 0.006) for py, pz in outline]
            n = len(outline)
            faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
            faces += [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
            add("slope side", _mesh("slope side", verts, faces), self.mats["black"], foot)
        self.put("slope back", (1.110, 0.010, 0.266), x + 0.10, y + 0.240, top, "black", 0.0)
        self.put("slope top", (1.110, 0.076, 0.010), x + 0.10, y + 0.207, top + 0.258, "black", 0.0)
        long = math.hypot(0.170, 0.228)
        tilt = math.atan2(0.170, 0.228)
        face = Matrix.Rotation(-tilt, 3, "X")
        low = foot + Vector((0, -0.020, 0.040))
        box("slope face", (1.112, 0.010, long), low + face @ Vector((0, 0.005, 0)), self.mats["deck"], 0.0,
            face.to_euler())  # fmt: skip
        out = face @ Matrix.Rotation(math.pi / 2, 3, "X")

        def there(px, up, off=0.0):
            return low + face @ Vector((px, -off, up)) - self.at

        for k in range(18):
            told = None
            if self.rng.random() < 0.5:
                told = (
                    0.1 + k * 0.05,
                    BLINKS if self.rng.random() < 0.5 else STEADY,
                    self.rng.random(),
                )
            spot = there(-0.500 + k * 0.0425 + (k // 6) * 0.020, 0.240)
            self.pilot(*spot, told, out)
        for row in range(2):
            for k in range(20):
                spot = there(-0.500 + k * 0.0385 + (k // 5) * 0.014, 0.176 - row * 0.062)
                up = self.rng.random() < 0.5
                push = out @ Matrix.Rotation(0.42 if up else -0.42, 3, "X")
                self.stamps["lever"].put(self.on(*spot), push, 1.35)
        for k in range(3):
            self.stamps["knob"].put(self.on(*there(0.400 + k * 0.058, 0.070)), out, 0.95)
        dial_at = there(0.445, 0.178, 0.001)
        rim = [(0.050, 0.0), (0.054, 0.004), (0.054, 0.012), (0.047, 0.016)]
        add("desk dial", lathe_mesh("desk dial", rim, self.mats["chrome"], 36), None, self.on(*dial_at), out.to_euler())  # fmt: skip
        clock = add("tube dial", lathe_mesh("desk dial face", [(0.049, 0.004), (0, 0.004)], None, 32),
                    self.mats["dial"], self.on(*dial_at), out.to_euler())  # fmt: skip
        tell(clock, (0.1, STEADY, 0.0))
        hand = self.on(*there(0.445, 0.178, 0.0065))
        box("desk needle", (0.0016, 0.0008, 0.038), hand, self.mats["red"], 0.0, (face @ Matrix.Rotation(0.5, 3, "Y")).to_euler())  # fmt: skip
        plate = self.on(*there(0.0, 0.021, 0.0004))
        text("slope word", f"{MAKER} · PUPITRE DE MANDO · CONTROL DESK", 0.0145, self.mats["ink"], plate, out.to_euler())  # fmt: skip
        self.on_the_desk(x, y, top + 0.002)

    def on_the_desk(self, x, y, top):
        """What was left there: the log, open, with its pencil; the valve that came
        out, and a telephone nobody answers."""
        bx, by = x - 0.05, y - 0.165
        for side in (-1, 1):
            tilt = Matrix.Rotation(0.12, 3, "Z") @ Matrix.Rotation(side * -0.05, 3, "Y")
            page = self.on(bx, by, top + 0.004) + tilt @ Vector((side * 0.103, 0, 0))
            box("log", (0.204, 0.200, 0.010), page, self.mats["card"], 0.002, tilt.to_euler())
            for k, line in enumerate(LOG[side > 0]):
                off = Vector((side * 0.103 - 0.086, 0.074 - k * 0.0172, 0.0104))
                says = text("log line", line, 0.0118, self.mats["ink"], self.on(bx, by, top + 0.004) + tilt @ off,
                            tilt.to_euler(), 0.0001)  # fmt: skip
                says.data.align_x, says.data.resolution_u = "LEFT", 3
        self.put("log cover", (0.424, 0.212, 0.004), bx, by, top, "red", 0.001, (0, 0, 0.12))
        pencil = rod("pencil", 0.0036, 0.165, self.on(bx + 0.13, by - 0.02, top + 0.021), self.mats["red"], "X", 0.001, 6)  # fmt: skip
        pencil.rotation_euler = (0, math.pi / 2, 0.75)
        lying = Matrix.Rotation(-0.5, 3, "Z") @ Matrix.Rotation(math.pi / 2, 3, "Y")
        self.valve(self.on(x + 0.40, y - 0.185, top + R), lying, 1.0, dead=True)
        # The telephone, with its dial and its fork.
        px, py = x - 0.59, y + 0.02
        body = [(-0.085, 0.0), (0.085, 0.0), (0.080, 0.030), (0.045, 0.090), (0.040, 0.112), (-0.040, 0.112),
                (-0.045, 0.090), (-0.080, 0.030)]  # fmt: skip
        verts = [(a, d * s, b) for d in (-1, 1) for a, b in body for s in (0.085 - b * 0.28,)]
        n = len(body)
        faces = [tuple(range(n)), tuple(range(n, 2 * n))[::-1]]
        faces += [(k, n + k, n + (k + 1) % n, (k + 1) % n) for k in range(n)]
        phone = add("telephone", _mesh("telephone", verts, faces), self.mats["rubber"], self.on(px, py, top), (0, 0, 0.25), 0.008)  # fmt: skip
        phone.data.update()
        turn = Matrix.Rotation(0.25, 3, "Z")

        def about(dx, dy, dz):
            return self.on(px, py, top) + turn @ Vector((dx, dy, dz))

        grip = [about(a, -0.005 * math.cos(a * 14), 0.142 + 0.012 * math.cos(a * 14)) for a in np.linspace(-0.082, 0.082, 9)]  # fmt: skip
        tube("handset", grip, 0.0125, self.mats["rubber"], 10)
        for side in (-1, 1):
            cup = [(0.026, 0.0), (0.029, 0.006), (0.024, 0.026), (0.010, 0.034), (0, 0.034)]
            lathe("handset cup", cup, self.mats["rubber"], about(side * 0.090, -0.004, 0.114), steps=20)  # fmt: skip
        wheel = turn @ Matrix.Rotation(math.radians(62), 3, "X")
        ring = [(0.036, 0.0), (0.038, 0.003), (0.034, 0.006), (0.014, 0.006), (0.013, 0.004), (0, 0.004)]  # fmt: skip
        lathe("telephone dial", ring, self.mats["steel"], about(0, -0.070, 0.050), wheel.to_euler(), 36)  # fmt: skip
        coil, a = [], about(-0.088, 0.0, 0.112)
        for k in range(120):
            share, spin = k / 119, 2 * math.pi * k / 6
            drop = 0.090 * math.sin(math.pi * min(share * 1.15, 1.0))
            way = a.lerp(about(-0.030, 0.095, 0.012), share)
            coil.append(way + Vector((0.006 * math.cos(spin) - 0.03 * math.sin(math.pi * share), 0.006 * math.sin(spin), -drop * (1 - share))))  # fmt: skip
        tube("telephone cord", coil, 0.0018, self.mats["rubber"], 3)

    def chair(self, x, y):
        """Steel and green leather, turned as it was left."""
        a = math.radians(152)
        turn = Matrix.Rotation(a, 3, "Z")

        def there(dx, dy, dz):
            return self.on(x, y, 0) + turn @ Vector((dx, dy, dz))

        for k in range(5):
            spread = 2 * math.pi * k / 5 + 0.2
            c, s = math.cos(spread), math.sin(spread)
            tube("chair foot", [there(0.02 * c, 0.02 * s, 0.105), there(0.12 * c, 0.12 * s, 0.085), there(0.225 * c, 0.225 * s, 0.052)],
                 0.0125, self.mats["steel"], 8)  # fmt: skip
            wheel = rod("castor", 0.024, 0.020, there(0.228 * c, 0.228 * s, 0.024), self.mats["rubber"], "X", 0.004, 18)  # fmt: skip
            wheel.rotation_euler = (0, math.pi / 2, a + spread + 0.6 * k)
        rod("chair post", 0.0190, 0.33, there(0, 0, 0.265), self.mats["steel"], "Z", 0.002, 20)
        seat = [(0.0, 0.400), (0.150, 0.402), (0.190, 0.412), (0.202, 0.436), (0.196, 0.458), (0.170, 0.468), (0.0, 0.460)]  # fmt: skip
        lathe("chair seat", seat, self.mats["leather"], there(0, 0, 0), steps=40)
        lathe("chair band", [(0.199, 0.424), (0.206, 0.428), (0.206, 0.440), (0.199, 0.444)], self.mats["steel"], there(0, 0, 0), steps=40)  # fmt: skip
        tube("chair spring", [there(0, 0.05, 0.392), there(0, 0.215, 0.385), there(0, 0.268, 0.450), there(0, 0.262, 0.640), there(0, 0.236, 0.750)],
             0.0105, self.mats["steel"], 8)  # fmt: skip
        # A back that curves round whoever sat there.
        verts, faces, across, up = [], [], 14, 6
        for layer in (0.0, 0.034):
            for j in range(up + 1):
                for i in range(across + 1):
                    u, v = 2 * i / across - 1, 2 * j / up - 1
                    round_off = (1 - abs(u) ** 5) * (1 - abs(v) ** 5)
                    fat = (layer - 0.017) * (0.30 + 0.70 * round_off)
                    b = u * 0.62
                    r = 0.300 + fat
                    verts.append((r * math.sin(b) * 0.98, 0.236 - 0.300 + r * math.cos(b), 0.735 + v * 0.082 * (1 - 0.10 * abs(u) ** 3)))  # fmt: skip
        row = across + 1
        half = row * (up + 1)
        for j in range(up):
            for i in range(across):
                k = j * row + i
                faces.append((k, k + row, k + row + 1, k + 1))
                faces.append((half + k, half + k + 1, half + k + row + 1, half + k + row))
        edge = [*range(row), *(j * row + across for j in range(1, up + 1))]
        edge += [up * row + i for i in range(across - 1, -1, -1)] + [
            j * row for j in range(up - 1, 0, -1)
        ]
        for k, one in enumerate(edge):
            other = edge[(k + 1) % len(edge)]
            faces.append((one, other, half + other, half + one))
        add("chair back", smooth(_mesh("chair back", verts, faces), 60), self.mats["leather"], there(0, 0, 0), (0, 0, a))  # fmt: skip

    # -- who looked after it --------------------------------------------------

    def ladder(self, x):
        """Of pine, worn where the feet go, hanging from its rail."""
        foot, head = Vector((0, FRONT - 0.70, 0.02)), Vector((0, FRONT - 0.075, 2.60))
        way = (head - foot).normalized()
        lean = math.asin(way.y)
        rot = (-lean, 0, 0)
        long = (head - foot).length
        for side in (-1, 1):
            at = self.on(x + side * 0.205, foot.y, foot.z)
            box("ladder side", (0.030, 0.072, long), at, self.mats["wood"], 0.004, rot)
            self.put("ladder shoe", (0.040, 0.090, 0.030), x + side * 0.205, foot.y, 0.0, "rubber", 0.004)  # fmt: skip
            hook = [head + Vector((x + side * 0.205, dy, dz)) for dy, dz in ((-0.030, -0.09), (-0.030, 0.000), (0.004, 0.018), (0.030, 0.006), (0.030, -0.018))]  # fmt: skip
            tube("ladder hook", [self.at + p for p in hook], 0.0070, self.mats["steel"], 8)
        for k in range(9):
            spot = foot + way * (0.27 + k * 0.262)
            self.put("rung", (0.384, 0.082, 0.024), x, spot.y, spot.z - 0.012, "wood", 0.003)
            self.put("tread", (0.250, 0.058, 0.0016), x, spot.y - 0.008, spot.z + 0.0118, "worn", 0.0)  # fmt: skip
        # A cloth forgotten over one of them.
        spot = foot + way * (0.27 + 3 * 0.262)
        verts, faces, n = [], [], 13
        path = [(-0.050, -0.135), (-0.050, -0.06), (-0.047, 0.004), (-0.030, 0.0165), (0.030, 0.0165), (0.046, 0.004), (0.050, -0.10)]  # fmt: skip
        for i in range(n):
            u = i / (n - 1)
            for j, (py, pz) in enumerate(path):
                wave = 0.007 * math.sin(u * 19 + j) * (1 if j in (0, 1, 6) else 0.12)
                verts.append((x - 0.09 + u * 0.17 + 0.006 * math.sin(j * 1.7), spot.y + py + wave, spot.z + pz + 0.010 * math.sin(u * 7) * (j == 0)))  # fmt: skip
        m = len(path)
        for i in range(n - 1):
            for j in range(m - 1):
                k = i * m + j
                faces.append((k, k + m, k + m + 1, k + 1))
        rag = add("rag", smooth(_mesh("rag", verts, faces), 80), self.mats["card"], self.at)
        solid = rag.modifiers.new("Solidify", "SOLIDIFY")
        solid.thickness = 0.0022

    def spares(self, x, y):
        """The box of new valves, each in its carton, with some already gone."""
        wide, deep, tall, thick = 0.66, 0.44, 0.27, 0.016
        for side in (-1, 1):
            for k in range(2):
                z = 0.012 + k * 0.130
                self.put("crate", (wide, thick, 0.120), x, y + side * (deep - thick) / 2, z, "wood", 0.002)  # fmt: skip
                self.put("crate", (thick, deep - 2 * thick, 0.120), x + side * (wide - thick) / 2, y, z, "wood", 0.002)  # fmt: skip
                self.put("crate post", (0.030, 0.030, tall), x + side * (wide / 2 - thick - 0.015), y + (2 * k - 1) * (deep / 2 - thick - 0.015),
                         0.0, "wood", 0.0)  # fmt: skip
        self.put("crate floor", (wide - 0.03, deep - 0.03, 0.012), x, y, 0.012, "wood", 0.0)
        front = y - deep / 2 - 0.0012
        for words, size, z in (("VÁLVULAS · VALVES", 0.046, 0.202), ("RECAMBIO · SPARES · FRÁGIL", 0.029, 0.072)):  # fmt: skip
            text("crate words", words, size, self.mats["ink"], self.on(x, front, z), UPRIGHT, 0.0006)  # fmt: skip
        for i in range(6):
            for j in range(4):
                px, py = x - 0.245 + i * 0.098, y - 0.144 + j * 0.096
                chance = self.rng.random()
                if chance < 0.22:
                    continue
                high = 0.205 + self.rng.uniform(-0.006, 0.006)
                turn = (0, 0, float(self.rng.normal(0, 0.03)))
                if chance < 0.55:
                    # Open: its four flaps and the glass that shows.
                    for a in range(4):
                        b = a * math.pi / 2
                        c, s = math.cos(b), math.sin(b)
                        self.put("carton", (0.076, 0.0016, high), px + 0.038 * s, py - 0.038 * c, 0.024, "box", 0.0, (0, 0, b))  # fmt: skip
                    self.valve(self.on(px, py, 0.140), Matrix.Rotation(float(self.rng.normal(0, 0.05)), 3, "X"), 1.0, dead=False)  # fmt: skip
                    # Not one that is on.
                    for name in ("fire", "disc"):
                        self.stamps[name].places.pop()
                        self.stamps[name].told.pop()
                    continue
                self.put("carton", (0.078, 0.078, high), px, py, 0.024, "box", 0.002, turn)
                self.put("carton label", (0.044, 0.044, 0.0008), px, py, 0.024 + high, "card", 0.0, turn)  # fmt: skip
        # Its lid, against the machine.
        lid = Matrix.Rotation(math.radians(-15), 3, "X")
        for k in range(3):
            spot = self.on(x + 0.03, FRONT - 0.17, 0.004) + lid @ Vector((0, 0, k * 0.150))
            box("crate lid", (wide, 0.014, 0.144), spot, self.mats["wood"], 0.002, lid.to_euler())
        for side in (-1, 1):
            spot = self.on(x + 0.03 + side * 0.24, FRONT - 0.184, 0.012) + lid @ Vector((0, 0, 0.0))
            box("crate lid", (0.050, 0.014, 0.430), spot, self.mats["wood"], 0.002, lid.to_euler())


def _needle(r):
    """From where it turns to near the marks, along X, and a tail behind."""
    long, wide = r * 0.98, r * 0.030
    verts = [(-r * 0.20, 0, -wide * 1.6), (long, 0, -wide * 0.35), (long, 0, wide * 0.35), (-r * 0.20, 0, wide * 1.6)]  # fmt: skip
    verts += [(px, -0.0010, pz) for px, _, pz in verts]
    faces = [(4, 5, 6, 7), (3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return verts, faces


def build(at):
    """For its picture, with everything on."""
    made = Machine(at)
    for light, watts, _rack in made.lamps:
        light.data.energy = watts
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.material_slots and obj.material_slots[0].material.name.startswith("tube"):  # fmt: skip
            obj.color = (1, 1, 1, 1)
    for n in range(RACKS):
        x = -RACKS * WIDE / 2 + (n + 0.5) * WIDE
        light = lamp("AREA", "machine light", 9.0, (1.0, 0.36, 0.09), made.on(x, FRONT - 0.06, 1.45), size=0.8,
                     size_y=1.9, shape="RECTANGLE")  # fmt: skip
        aim(light, made.on(x, -4.0, 1.2))
    return made
