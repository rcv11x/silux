"""The museum's materials as they are after seventy years: paint gone from the
edges hands touch, dust on what looks up, grime in the corners and fingers on
the glass.

Everything is measured in metres of the scene, so a fingerprint is the size
of a finger on whatever it falls. The scanned maps are the ones
`fetch_materials.py` brings; without them, `Missing` says so.
"""

import math
import pathlib

import bpy

TEXTURES = pathlib.Path(__file__).resolve().parents[3] / "museo" / "texturas"

# How wide each scan is in the world, from the size of what is in it.
WIDTH = {
    "Fingerprints002": 0.26,
    "Fingerprints006": 0.22,
    "Smear003": 0.55,
    "SurfaceImperfections013": 0.055,
    "SurfaceImperfections015": 0.45,
    "Scratches003": 0.22,
    "Scratches005": 0.22,
    "Marble012": 1.30,
    "black_walnut_veneer_02": 1.00,
    "terrazzo_tiles": 2.00,
    "grey_plaster_02": 1.00,
    "rough_linen": 0.27,
    "herringbone_parquet": 3.40,
    "painted_plaster_wall": 2.00,
}
DUST = (0.30, 0.27, 0.23)
# From one ridge of a fingerprint to the next. A real finger's are half as far
# apart, and from a metre away no screen of 1440 lines can show them.
RIDGE = 0.00115


class Missing(FileNotFoundError):
    """A scan that hasn't been downloaded."""


class Graph:
    """A material's nodes, written as sums instead of as boxes and wires."""

    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.tree.nodes.clear()
        self.geometry = self.node("NewGeometry")
        self.at = self.geometry.outputs["Position"]

    def node(self, kind, **settings):
        made = self.tree.nodes.new(f"ShaderNode{kind}")
        for key, value in settings.items():
            setattr(made, key, value)
        return made

    def put(self, socket, value):
        """A number, a colour or another node's output."""
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        elif isinstance(value, tuple) and len(value) == 3 and socket.type == "RGBA":
            socket.default_value = (*value, 1.0)
        else:
            socket.default_value = value

    # -- sums ---------------------------------------------------------------

    def math(self, operation, a, b=None):
        made = self.node("Math", operation=operation)
        self.put(made.inputs[0], a)
        if b is not None:
            self.put(made.inputs[1], b)
        return made.outputs[0]

    def times(self, a, b):
        return self.math("MULTIPLY", a, b)

    def plus(self, a, b):
        return self.math("ADD", a, b)

    def less(self, a, b):
        return self.math("SUBTRACT", a, b)

    def most(self, a, b):
        return self.math("MAXIMUM", a, b)

    def between(self, value, low, high, to=(0.0, 1.0)):
        """Softly from `to`'s first under `low` to its second over `high`."""
        made = self.node("MapRange", interpolation_type="SMOOTHSTEP")
        self.put(made.inputs["Value"], value)
        made.inputs["From Min"].default_value, made.inputs["From Max"].default_value = low, high
        made.inputs["To Min"].default_value, made.inputs["To Max"].default_value = to
        return made.outputs["Result"]

    def blend(self, share, a, b):
        """Two colours, or two numbers, by `share`."""
        coloured = any(isinstance(v, tuple) or getattr(v, "type", "") == "RGBA" for v in (a, b))
        made = self.node("Mix", data_type="RGBA" if coloured else "FLOAT")
        first, second, out = (6, 7, 2) if coloured else (2, 3, 0)
        self.put(made.inputs[0], share)
        self.put(made.inputs[first], a)
        self.put(made.inputs[second], b)
        return made.outputs[out]

    # -- what there is at a point -------------------------------------------

    def moved(self, scale=(1, 1, 1), offset=(0, 0, 0), turn=(0, 0, 0), at=None):
        made = self.node("Mapping")
        self.put(made.inputs["Vector"], at or self.at)
        made.inputs["Scale"].default_value = scale
        made.inputs["Location"].default_value = offset
        made.inputs["Rotation"].default_value = turn
        return made.outputs[0]

    def noise(self, size, detail=3.0, rough=0.55, at=None):
        """Lumps about `size` metres wide, from 0 to 1."""
        made = self.node("TexNoise")
        self.put(made.inputs["Vector"], at or self.at)
        made.inputs["Scale"].default_value = 1.0 / size
        made.inputs["Detail"].default_value = detail
        made.inputs["Roughness"].default_value = rough
        return made.outputs[0]

    def scan(self, name, part, colour=False, turn=(0, 0, 0), offset=(0, 0, 0), wide=None):
        """One of the downloaded maps, laid on from the three axes."""
        found = sorted((TEXTURES / name).glob(f"*{part}*.jpg"))
        if not found:
            raise Missing(f"no {part} of {name} in {TEXTURES}: run fetch_materials.py")
        made = self.node("TexImage", projection="BOX", projection_blend=0.15)
        made.image = bpy.data.images.load(str(found[0]), check_existing=True)
        if not colour:
            made.image.colorspace_settings.name = "Non-Color"
        step = 1.0 / (wide or WIDTH[name])
        self.put(made.inputs["Vector"], self.moved((step,) * 3, offset, turn))
        return made.outputs["Color"]

    def normals_of(self, name, part, strength=1.0):
        made = self.node("NormalMap")
        made.inputs["Strength"].default_value = strength
        self.put(made.inputs["Color"], self.scan(name, part))
        return made.outputs[0]

    def bump(self, height, depth, normal=None, strength=1.0):
        made = self.node("Bump")
        made.inputs["Strength"].default_value = strength
        made.inputs["Distance"].default_value = depth
        self.put(made.inputs["Height"], height)
        if normal is not None:
            self.put(made.inputs["Normal"], normal)
        return made.outputs[0]

    def edges(self, reach):
        """Where the shape turns, from 0 on a flat to 1 on an edge. Seen from
        inside the piece, where another of its faces is within `reach`:
        comparing normals finds nothing on an edge already modelled round.
        `reach` has to be some three times that rounding."""
        near = self.node("AmbientOcclusion", samples=8, inside=True, only_local=True)
        near.inputs["Distance"].default_value = reach
        return self.between(near.outputs["AO"], 0.50, 0.90, (1.0, 0.0))

    def corners(self, reach=0.012):
        """Where something else is near, from 0 in the open to 1 in a corner."""
        near = self.node("AmbientOcclusion", samples=6)
        near.inputs["Distance"].default_value = reach
        return self.between(near.outputs["AO"], 0.35, 0.95, (1.0, 0.0))

    def specks(self, hairs=True):
        """Dust that has settled: specks of every size, most of them tiny, and
        a hair here and there. The specks are worked out, not scanned, so they
        never repeat; the scan is only for the hairs, in few places."""
        found = None
        for cell, biggest in ((0.0016, 0.20), (0.0050, 0.13)):
            spread = self.node("TexVoronoi")
            self.put(spread.inputs["Vector"], self.at)
            spread.inputs["Scale"].default_value = 1.0 / cell
            chance = self.node("SeparateColor")
            self.put(chance.inputs[0], spread.outputs["Color"])
            radius = self.times(self.math("POWER", chance.outputs[0], 5.0), biggest)
            speck = self.between(self.less(radius, spread.outputs["Distance"]), 0.0, 0.035)
            speck = self.times(speck, self.plus(0.35, self.times(chance.outputs[1], 0.65)))
            found = speck if found is None else self.most(found, speck)
        if not hairs:
            return found
        fluff = self.scan("SurfaceImperfections013", "Opacity", turn=(1.1, 2.0, 2.3))
        few = self.between(self.noise(0.050, 2.0), 0.58, 0.72, (0.0, 0.7))
        return self.most(found, self.times(fluff, few))

    def prints(self, placed, plane):
        """Single fingerprints on an upright pane, each where a finger was:
        (x, z, half its width, half its length, turn, how greasy, how far it
        was dragged down). `plane`, the pane's y. A few that are recognised,
        instead of a whole scan, which looks like smoke."""
        axes = self.node("SeparateXYZ")
        self.put(axes.inputs[0], self.at)
        total = None
        for x, z, wide, long, turn, grease, drag in placed:
            dx, dz = self.less(axes.outputs["X"], x), self.less(axes.outputs["Z"], z)
            fade = None
            if drag:
                # Dragged down and a little aside: under its lower third the
                # ridges run on as streaks, thinner the further they go.
                past = self.math("MINIMUM", self.plus(dz, 0.0050), 0.0)
                dx = self.less(dx, self.times(past, -0.30))
                dz = self.most(dz, -0.0050)
                fade = self.between(past, -drag, 0.0, (0.0, 1.0))
            c, s = math.cos(turn), math.sin(turn)
            across = self.plus(self.times(dx, c), self.times(dz, s))
            along = self.less(self.times(dz, c), self.times(dx, s))
            # A long oval, worn at its rim.
            a, b = self.times(across, 1 / wide), self.times(along, 1 / long)
            far = self.math("SQRT", self.plus(self.times(a, a), self.times(b, b)))
            far = self.plus(far, self.times(self.less(self.noise(0.0045, 4.0), 0.5), 0.45))
            inside = self.between(far, 0.72, 1.0, (1.0, 0.0))
            # The ridges, in loops round a point under its middle, none of
            # them quite round.
            bent = self.times(self.less(self.noise(0.0085, 1.0, 0.4), 0.5), 0.0075)
            u = self.times(across, 1.30)
            v = self.times(self.plus(along, long * 0.22), 0.78)
            loop = self.math("SQRT", self.plus(self.times(u, u), self.times(v, v)))
            wave = self.math("SINE", self.times(self.plus(loop, bent), 2 * math.pi / RIDGE))
            ridges = self.between(wave, -0.25, 0.55)
            # Pressed harder on one side than on the other, with bare spots.
            pressed = self.between(self.noise(0.013, 2.0, 0.5), 0.34, 0.62, (0.25, 1.0))
            spots = self.between(self.noise(0.0016, 2.0), 0.34, 0.46)
            mark = self.times(self.times(ridges, inside), self.times(pressed, spots))
            mark = self.times(mark, grease * 0.26)
            if fade is not None:
                mark = self.times(mark, fade)
            total = mark if total is None else self.most(total, mark)
        near = self.math("ABSOLUTE", self.less(axes.outputs["Y"], plane))
        return self.times(total, self.math("LESS_THAN", near, 0.012))

    def upward(self):
        axes = self.node("SeparateXYZ")
        self.put(axes.inputs[0], self.geometry.outputs["Normal"])
        return axes.outputs["Z"]

    # -- the end ------------------------------------------------------------

    def principled(self, **inputs):
        made = self.node("BsdfPrincipled")
        for key, value in inputs.items():
            self.put(made.inputs[key.replace("_", " ").title().replace("Ior", "IOR")], value)
        return made.outputs[0]

    def layer(self, share, under, over):
        made = self.node("MixShader")
        self.put(made.inputs[0], share)
        self.put(made.inputs[1], under)
        self.put(made.inputs[2], over)
        return made.outputs[0]

    def dusted(self, shader, amount=0.5):
        """Dust: on what looks up, in patches, thicker in the corners, with a
        few specks and hairs."""
        up = self.between(self.upward(), 0.45, 0.98)
        patchy = self.between(self.noise(0.030, 5.0, 0.65), 0.30, 0.75, (0.35, 1.0))
        corner = self.between(self.corners(0.020), 0.1, 0.8, (0.6, 1.6))
        film = self.times(self.times(up, patchy), self.times(corner, amount * 0.42))
        # And in the grooves whichever way they look: no cloth gets in there.
        groove = self.times(self.between(self.corners(0.0045), 0.35, 0.95), patchy)
        film = self.most(film, self.times(groove, amount * 0.62))
        specks = self.times(self.specks(), self.times(up, amount * 1.3))
        soft = self.node("BsdfDiffuse")
        self.put(soft.inputs["Color"], DUST)
        share = self.math("MINIMUM", self.plus(film, specks), 0.85)
        return self.layer(share, shader, soft.outputs[0])

    def done(self, shader):
        out = self.node("OutputMaterial")
        self.put(out.inputs["Surface"], shader)
        return self.mat


# -- the materials ------------------------------------------------------------


def painted_metal(
    name="painted metal",
    paint=(0.33, 0.36, 0.30),
    wear=0.5,
    dust=0.5,
    reach=0.0080,
    rubbed=(),
    told=None,
):
    """Stoved enamel on sheet steel: the faint orange peel of the spray,
    chipped to primer and bare steel along its edges, with dirt in its
    joints. `reach`, how far an edge counts: less on a thin part, which is
    all edge. `rubbed`, where hands rest: ((x, y, z), (half sizes)) of the
    scene; there the paint is polished and thinner. `told`, the attribute where
    a sheet with no thickness says itself how near its edge each point is."""
    g = Graph(name)
    rest = None
    for at, half in rubbed:
        near = g.node("VectorMath", operation="LENGTH")
        scale = tuple(1 / size for size in half)
        g.put(near.inputs[0], g.moved(scale, tuple(-a * b for a, b in zip(at, scale))))
        ragged_edge = g.plus(near.outputs["Value"], g.times(g.less(g.noise(0.030, 4.0), 0.5), 1.1))
        spot = g.between(ragged_edge, 0.35, 1.10, (1.0, 0.0))
        rest = spot if rest is None else g.most(rest, spot)
    grime = g.scan("SurfaceImperfections015", "Opacity")
    handled = g.scan("Fingerprints002", "Opacity", offset=(0.3, 0.1, 0.7))
    marks = g.between(g.scan("Scratches003", "Opacity"), 0.10, 0.55)
    tone = g.blend(
        g.noise(0.12, 4.0), tuple(c * 0.90 for c in paint), tuple(c * 1.08 for c in paint)
    )
    tone = g.blend(g.times(grime, 0.46), tone, tuple(c * 0.42 for c in paint))
    tone = g.blend(g.times(handled, 0.15), tone, (0.10, 0.085, 0.055))
    # Dirt no cloth reaches: a line round whatever is fixed to the sheet.
    near = g.node("AmbientOcclusion", samples=8)
    near.inputs["Distance"].default_value = 0.0060
    joint = g.between(near.outputs["AO"], 0.48, 0.97, (1.0, 0.0))
    joint = g.times(joint, g.between(g.noise(0.009, 4.0), 0.25, 0.70, (0.45, 1.0)))
    tone = g.blend(g.times(joint, 0.85), tone, (0.045, 0.036, 0.026))
    # Scuffs: short, light, where things were put down on it.
    scuffs = g.between(
        g.noise(0.0032, 5.0, 0.7, g.moved((0.16, 1.0, 1.0), turn=(0, 0, 0.5))), 0.63, 0.72
    )
    scuffs = g.times(scuffs, g.between(g.noise(0.055, 2.0), 0.54, 0.70))
    tone = g.blend(g.times(scuffs, 0.42), tone, tuple(min(c * 1.55, 0.8) for c in paint))
    tone = g.blend(g.times(marks, 0.30), tone, tuple(min(c * 1.5, 0.8) for c in paint))
    if rest is not None:
        # Hands leave the flat only a little darker and shinier. What they
        # wear away is the edge they lean on: see the chips below.
        tone = g.blend(g.times(rest, 0.14), tone, tuple(c * 0.40 for c in paint))
        leant_on = g.times(rest, g.edges(0.0125))
        tone = g.blend(g.times(leant_on, 0.40), tone, tuple(min(c * 2.1, 0.8) for c in paint))
    # Chips: an edge, and noise that decides which stretches of it; big ones
    # in a few places, and the odd one on a flat.
    big = g.between(g.noise(0.034, 3.0), 0.50, 0.72, (0.0, 0.16))
    edge = g.edges(reach)
    if told:
        edge = g.most(edge, g.node("Attribute", attribute_name=told).outputs["Fac"])
    ragged = g.plus(g.times(edge, 0.62), g.times(g.noise(0.0055, 7.0, 0.72), 0.75))
    ragged = g.plus(ragged, big)
    if rest is not None:
        ragged = g.plus(ragged, g.times(leant_on, 0.30))
    limit = 1.10 - wear * 0.26
    primer = g.between(ragged, limit - 0.035, limit - 0.015)
    bare = g.between(ragged, limit, limit + 0.02)
    colour = g.blend(bare, g.blend(primer, tone, (0.085, 0.040, 0.028)), (0.42, 0.40, 0.37))
    gloss = g.plus(g.plus(0.27, g.times(grime, 0.20)), g.times(handled, 0.16))
    gloss = g.plus(gloss, g.times(scuffs, 0.22))
    if rest is not None:
        gloss = g.most(g.less(gloss, g.times(rest, 0.19)), 0.13)
    rough = g.blend(bare, g.blend(primer, gloss, 0.75), 0.38)
    peel = g.bump(g.noise(0.0022, 2.0, 0.5), 0.000095)
    # Sheet steel is never quite flat: its long shines bend a little.
    peel = g.bump(g.noise(0.070, 1.0, 0.4), 0.0011, peel)
    step = g.bump(g.less(1.0, primer), 0.00010, peel)
    shader = g.principled(base_color=colour, metallic=bare, roughness=rough, normal=step)
    return g.done(g.dusted(shader, dust))


def brass(name="brass", dust=0.35):
    """Once polished: brown in the corners, brighter where it is rubbed."""
    g = Graph(name)
    handled = g.scan("Fingerprints002", "Opacity")
    marks = g.scan("Scratches005", "Opacity")
    dull = g.between(g.plus(g.noise(0.018, 5.0, 0.62), g.times(g.corners(0.010), 0.55)), 0.48, 0.92)
    dull = g.math("MAXIMUM", g.less(dull, g.times(g.edges(0.0050), 0.7)), 0.0)
    colour = g.blend(dull, (0.78, 0.53, 0.22), (0.24, 0.13, 0.050))
    rough = g.plus(
        g.plus(0.15, g.times(dull, 0.30)), g.plus(g.times(handled, 0.20), g.times(marks, 0.25))
    )
    normal = g.bump(marks, 0.000025)
    normal = g.bump(g.noise(0.012, 2.0), 0.00012, normal)
    shader = g.principled(base_color=colour, metallic=1.0, roughness=rough, normal=normal)
    return g.done(g.dusted(shader, dust))


def bakelite(name="bakelite", colour=(0.016, 0.0095, 0.0065), dust=0.45, touched=1.0):
    """Pressed resin: nearly black, with a brown cloud in it, polished by
    fingers and scratched by rings; `touched`, how much: little, where no hand
    gets to."""
    g = Graph(name)
    handled = g.times(g.scan("Fingerprints002", "Opacity"), touched)
    grime = g.scan("SurfaceImperfections015", "Opacity")
    marks = g.times(g.scan("Scratches003", "Opacity"), touched)
    cloud = g.between(g.noise(0.022, 5.0, 0.6, g.moved((1, 1, 0.45))), 0.42, 0.78)
    base = g.blend(g.times(cloud, 0.8), colour, tuple(c * 2.1 for c in colour))
    base = g.blend(g.times(g.between(marks, 0.20, 0.7), 0.18), base, (0.10, 0.085, 0.070))
    rough = g.plus(
        g.plus(0.085, g.times(handled, 0.17)), g.plus(g.times(grime, 0.05), g.times(marks, 0.22))
    )
    rough = g.plus(rough, g.times(g.edges(0.0030), 0.10))
    normal = g.bump(marks, 0.00002, g.bump(g.noise(0.0045, 2.0), 0.000018))
    shader = g.principled(base_color=base, roughness=rough, normal=normal, ior=1.58)
    return g.done(g.dusted(shader, dust))


def worn_key(name, colour, half):
    """A key, `half` its width, as used as its object says: the red of its
    colour, from 0, hardly touched, to 1. Use polishes the middle and yellows
    it; dirt stays round the rim."""
    g = Graph(name)
    about, own = g.node("ObjectInfo"), g.node("TexCoord")
    split = g.node("SeparateColor")
    g.put(split.inputs[0], about.outputs["Color"])
    use = split.outputs[0]
    far = g.node("VectorMath", operation="LENGTH")
    g.put(far.inputs[0], g.moved((1 / half, 1 / half, 0.0), at=own.outputs["Object"]))
    uneven = g.times(g.less(g.noise(0.0045, 3.0), 0.5), 0.45)
    out = g.plus(far.outputs["Value"], uneven)
    middle = g.times(g.between(out, 0.15, 0.80, (1.0, 0.0)), use)
    rim = g.times(g.between(out, 0.62, 1.05), g.plus(0.18, g.times(use, 0.62)))
    # No two came out of the press in quite the same colour.
    tone = g.blend(
        about.outputs["Random"], tuple(c * 0.84 for c in colour), tuple(c * 1.12 for c in colour)
    )
    dark = sum(colour) < 0.3
    tone = g.blend(
        g.times(middle, 0.75), tone, (0.060, 0.044, 0.034) if dark else (0.58, 0.46, 0.27)
    )
    tone = g.blend(rim, tone, (0.050, 0.042, 0.033) if dark else (0.17, 0.115, 0.060))
    marks = g.scan("Scratches003", "Opacity", wide=0.11)
    handled = g.scan("Fingerprints002", "Opacity")
    rough = g.plus(g.plus(0.30, g.times(handled, 0.16)), g.times(marks, 0.20))
    rough = g.most(g.less(rough, g.times(middle, 0.26)), 0.07)
    # A finger's worth of hollow, on the ones that were pressed the most.
    normal = g.bump(middle, 0.00022, g.bump(marks, 0.00002))
    shader = g.principled(base_color=tone, roughness=rough, normal=normal, ior=1.55)
    return g.done(g.dusted(shader, 0.30))


def worn_figure(name, tone):
    """What is printed on a key: it goes as the key is used."""
    g = Graph(name)
    about = g.node("ObjectInfo")
    split = g.node("SeparateColor")
    g.put(split.inputs[0], about.outputs["Color"])
    ragged = g.plus(g.noise(0.00085, 4.0, 0.7), g.times(g.noise(0.0040, 2.0), 0.6))
    gone = g.between(g.plus(ragged, g.times(split.outputs[0], 0.40)), 0.98, 1.16, (0.0, 0.82))
    ink = g.principled(base_color=tone, roughness=0.6)
    return g.done(g.layer(gone, ink, g.node("BsdfTransparent").outputs[0]))


def varnished_wood(name="wood", dark=0.42, dust=0.35, along="X"):
    """Walnut under old varnish: the grain is under a skin that shines on its
    own, thinner on the edges."""
    g = Graph(name)
    turn = {"X": (0, 0, 0), "Z": (0, math.pi / 2, 0), "Y": (0, 0, math.pi / 2)}[along]
    grain = g.scan("black_walnut_veneer_02", "diff", colour=True, turn=turn)
    deep = g.node("Gamma")
    g.put(deep.inputs[0], grain)
    deep.inputs[1].default_value = 1.55
    shade = g.blend(
        g.noise(0.25, 3.0),
        (dark * 0.80, dark * 0.62, dark * 0.48),
        (dark * 1.25, dark, dark * 0.80),
    )
    tone = g.node("Mix", data_type="RGBA", blend_type="MULTIPLY")
    tone.inputs[0].default_value = 1.0
    g.put(tone.inputs[6], deep.outputs[0])
    g.put(tone.inputs[7], shade)
    colour = g.blend(g.times(g.edges(0.0080), 0.55), tone.outputs[2], (0.20, 0.110, 0.055))
    colour = g.blend(g.times(g.corners(0.016), 0.75), colour, (0.012, 0.007, 0.004))
    handled = g.scan("Fingerprints002", "Opacity", offset=(0.5, 0.2, 0.1))
    wiped = g.scan("Smear003", "Roughness")
    marks = g.scan("Scratches003", "Opacity", wide=0.40)
    skin = g.plus(
        g.plus(0.09, g.times(handled, 0.16)), g.plus(g.times(wiped, 0.14), g.times(marks, 0.22))
    )
    shader = g.principled(
        base_color=colour,
        roughness=0.55,
        normal=g.normals_of("black_walnut_veneer_02", "nor_gl", 0.5),
        coat_weight=0.85,
        coat_roughness=skin,
        coat_ior=1.52,
        coat_normal=g.bump(g.plus(marks, g.times(g.noise(0.006, 2.0), 0.5)), 0.00003),
    )
    return g.done(g.dusted(shader, dust))


def polished_marble(name="marble", dust=0.15):
    """White, with light that goes a little way in and comes out softer. The
    scan gives the cloud of the stone; the long veins, which would repeat,
    are worked out: where a slow noise crosses its middle."""
    g = Graph(name)
    grey = g.node("RGBToBW")
    g.put(grey.inputs[0], g.scan("Marble012", "Color", colour=True, wide=0.70))
    cloud = g.between(grey.outputs[0], 0.12, 0.52)
    stone = g.blend(cloud, (0.50, 0.51, 0.53), (0.86, 0.855, 0.84))
    veins = None
    for size, thin, strong, turn in ((0.115, 0.016, 0.85, 0.5), (0.048, 0.013, 0.45, 1.7)):
        slanted = g.moved((1.0, 0.45, 1.6), (turn, turn * 2, 0.3), (0.5, 0.3, turn))
        slow = g.noise(size, 6.0, 0.56, slanted)
        near = g.math("ABSOLUTE", g.less(slow, 0.5))
        some = g.between(g.noise(size * 1.6, 2.0), 0.35, 0.68, (0.1, 1.0))
        vein = g.times(g.between(near, 0.0, thin, (1.0, 0.0)), g.times(some, strong))
        veins = vein if veins is None else g.most(veins, vein)
    warm = g.blend(veins, stone, (0.155, 0.160, 0.175))
    wiped = g.scan("Smear003", "Roughness")
    marks = g.scan("Scratches003", "Opacity", wide=0.50)
    rough = g.plus(g.plus(0.055, g.times(wiped, 0.12)), g.times(marks, 0.18))
    shader = g.principled(
        base_color=warm,
        roughness=rough,
        subsurface_weight=0.35,
        subsurface_radius=(1.0, 0.9, 0.8),
        subsurface_scale=0.006,
        normal=g.bump(marks, 0.00002),
    )
    return g.done(g.dusted(shader, dust))


def fountain_marble(name="fountain marble", level=0.24):
    """The same stone after a hundred years of water: greyer, so that what stands on it is
    brighter than it, with wide veins, and stained where the water runs down it and up to a
    hand over where it stands, that is `level`."""
    g = Graph(name)
    grey = g.node("RGBToBW")
    g.put(grey.inputs[0], g.scan("Marble012", "Color", colour=True, wide=0.70))
    stone = g.blend(
        g.between(grey.outputs[0], 0.12, 0.52), (0.150, 0.144, 0.134), (0.310, 0.294, 0.268)
    )
    veins = None
    for size, thin, strong, turn in ((0.30, 0.030, 0.80, 0.5), (0.12, 0.024, 0.45, 1.7)):
        slow = g.noise(size, 5.0, 0.56, g.moved((1.0, 0.45, 1.6), (turn, turn * 2, 0.3), (0.5, 0.3, turn)))  # fmt: skip
        near = g.math("ABSOLUTE", g.less(slow, 0.5))
        some = g.between(g.noise(size * 1.6, 2.0), 0.35, 0.68, (0.1, 1.0))
        vein = g.times(g.between(near, 0.0, thin, (1.0, 0.0)), g.times(some, strong))
        veins = vein if veins is None else g.most(veins, vein)
    colour = g.blend(veins, stone, (0.062, 0.060, 0.062))
    # What runs down: long stains, more where it was always wet.
    runs = g.between(g.noise(0.10, 4.0, 0.6, g.moved((1.0, 1.0, 0.10))), 0.50, 0.72)
    colour = g.blend(g.times(runs, 0.45), colour, (0.105, 0.100, 0.072))
    up = g.node("SeparateXYZ")
    g.put(up.inputs[0], g.at)
    wet = g.between(up.outputs["Z"], level + 0.02, level + 0.10, (1.0, 0.0))
    colour = g.blend(g.times(wet, 0.75), colour, (0.052, 0.058, 0.040))
    rough = g.plus(0.16, g.times(runs, 0.20))
    return g.done(g.principled(base_color=colour, roughness=rough))


def used_glass(
    name="used glass",
    prints=0.6,
    dust=0.5,
    wiped=0.35,
    tint=(0.965, 0.99, 0.978),
    placed=(),
    plane=0.0,
):
    """A pane people lean on. Clean to look through; against the light, the
    fingers, the cloth's wipes and the dust that settled since. `placed`,
    prints put one by one instead of all over: see `Graph.prints`."""
    g = Graph(name)
    # Both faces are air to glass here: see `shapes.thin_glass`.
    index = g.between(g.geometry.outputs["Backfacing"], 0.0, 1.0, (1.5, 1 / 1.5))
    angle = g.node("Fresnel")
    g.put(angle.inputs["IOR"], index)
    if placed:
        touched = g.prints(placed, plane)
    else:
        # The same prints twice, turned: people lean where others leant.
        fingers = g.between(g.scan("Fingerprints006", "Opacity"), 0.015, 0.24)
        more = g.scan("Fingerprints006", "Opacity", turn=(0.0, 0.7, 0.4), offset=(0.45, 0.2, 0.3))
        fingers = g.most(fingers, g.times(g.between(more, 0.015, 0.24), 0.7))
        palms = g.times(
            g.scan("Fingerprints002", "Opacity", offset=(0.2, 0.0, 0.4)),
            g.between(g.noise(0.16, 2.0), 0.55, 0.72),
        )
        touched = g.math(
            "MINIMUM", g.plus(g.times(fingers, prints), g.times(palms, prints * 0.55)), 1.0
        )
    streaks = g.times(g.scan("Smear003", "Roughness"), g.between(g.noise(0.22, 2.0), 0.40, 0.70))
    # Next to single prints, a hair is taken for a smear.
    specks = g.specks(hairs=not placed)
    clear = g.node("BsdfTransparent")
    g.put(clear.inputs["Color"], tint)
    shine = g.node("BsdfGlossy")
    g.put(
        shine.inputs["Roughness"],
        g.plus(0.004, g.plus(g.times(touched, 0.22), g.times(streaks, 0.07))),
    )
    pane = g.layer(angle.outputs[0], clear.outputs[0], shine.outputs[0])
    # What stays on the glass sends light back and on.
    back, on = g.node("BsdfDiffuse"), g.node("BsdfTranslucent")
    g.put(back.inputs["Color"], (0.62, 0.60, 0.57))
    g.put(on.inputs["Color"], (0.62, 0.60, 0.57))
    film = g.layer(0.5, back.outputs[0], on.outputs[0])
    amount = g.plus(g.times(touched, 0.300), g.times(streaks, wiped * 0.050))
    # The even film every pane has: what shows a torch's round edge on it.
    amount = g.plus(amount, g.plus(g.times(specks, dust * 0.60), 0.0070))
    return g.done(g.layer(amount, pane, film))


def valve_glass(name, silver, dust=0.5, milky=0.0):
    """A valve's skin: clear, a little darker where it is seen edge on.
    `silver`, the two heights of the scene between which the getter's mirror
    begins: brown where it is thin, then silver."""
    g = Graph(name)
    index = g.between(g.geometry.outputs["Backfacing"], 0.0, 1.0, (1.5, 1 / 1.5))
    angle = g.node("Fresnel")
    g.put(angle.inputs["IOR"], index)
    aside = g.node("LayerWeight")
    aside.inputs["Blend"].default_value = 0.5
    edge = g.math("POWER", aside.outputs["Facing"], 5.0)
    clear = g.node("BsdfTransparent")
    g.put(clear.inputs["Color"], g.blend(edge, (0.985, 0.99, 0.985), (0.52, 0.60, 0.57)))
    shine = g.node("BsdfGlossy")
    shine.inputs["Roughness"].default_value = 0.012
    pane = g.layer(angle.outputs[0], clear.outputs[0], shine.outputs[0])
    if dust or milky:
        back, on = g.node("BsdfDiffuse"), g.node("BsdfTranslucent")
        g.put(back.inputs["Color"], (0.60, 0.57, 0.53))
        g.put(on.inputs["Color"], (0.60, 0.57, 0.53))
        film = g.layer(0.5, back.outputs[0], on.outputs[0])
        amount = milky
        if dust:
            prints = g.between(
                g.scan("Fingerprints006", "Opacity", offset=(0.3, 0.6, 0.1)), 0.02, 0.35
            )
            settled = g.between(g.upward(), 0.05, 0.90, (0.45, 1.0))
            amount = g.plus(
                g.times(g.specks(), g.times(settled, dust * 1.8)), g.times(prints, dust * 0.42)
            )
            amount = g.plus(amount, g.times(settled, dust * 0.040))
        pane = g.layer(amount, pane, film)
    if silver is None:
        return g.done(pane)
    axes = g.node("SeparateXYZ")
    g.put(axes.inputs[0], g.at)
    ragged = g.times(g.less(g.noise(0.009, 4.0, 0.6), 0.5), (silver[1] - silver[0]) * 0.55)
    height = g.plus(axes.outputs["Z"], ragged)
    thin = g.between(height, silver[0], silver[0] + (silver[1] - silver[0]) * 0.60)
    thick = g.between(height, silver[0] + (silver[1] - silver[0]) * 0.40, silver[1])
    mirror = g.node("BsdfGlossy")
    g.put(mirror.inputs["Color"], g.blend(thick, (0.24, 0.140, 0.075), (0.80, 0.775, 0.74)))
    g.put(mirror.inputs["Roughness"], g.plus(0.10, g.times(g.noise(0.004, 4.0), 0.16)))
    stain = g.node("BsdfTransparent")
    g.put(stain.inputs["Color"], (0.36, 0.21, 0.11))
    coat = g.layer(thick, g.layer(0.45, stain.outputs[0], mirror.outputs[0]), mirror.outputs[0])
    # The glass is still over it.
    over = g.layer(g.times(angle.outputs[0], 0.6), coat, shine.outputs[0])
    return g.done(g.layer(thin, pane, over))


def carbon_plate(name="carbon plate"):
    """Nickel sheet blackened with carbon, to throw its heat off: a dull,
    grainy skin that rubbed off a little where the press held it."""
    g = Graph(name)
    grain = g.noise(0.00028, 4.0, 0.75)
    drawn = g.noise(0.0011, 3.0, 0.6, g.moved((1.0, 1.0, 0.06)))
    cloud = g.between(g.noise(0.0075, 5.0, 0.65), 0.32, 0.72)
    tone = g.blend(cloud, (0.030, 0.029, 0.030), (0.088, 0.084, 0.081))
    tone = g.blend(g.times(g.between(grain, 0.45, 0.75), 0.45), tone, (0.150, 0.143, 0.136))
    rubbed = g.between(g.plus(g.times(g.edges(0.0014), 0.5), g.times(drawn, 0.75)), 0.66, 0.86)
    shader = g.principled(
        base_color=g.blend(g.times(rubbed, 0.55), tone, (0.34, 0.32, 0.29)),
        metallic=g.times(rubbed, 0.6),
        roughness=g.blend(rubbed, g.plus(0.58, g.times(grain, 0.25)), 0.36),
        normal=g.bump(grain, 0.000030, g.bump(drawn, 0.000022)),
    )
    return g.done(shader)


def valve_metal(name, colour, metallic, rough):
    """The sheet and wire inside: never touched again, only heated."""
    g = Graph(name)
    fine = g.noise(0.0006, 3.0, 0.6)
    burnt = g.between(g.noise(0.008, 3.0), 0.40, 0.75)
    tone = g.blend(g.times(burnt, 0.55), colour, tuple(c * 0.55 for c in colour))
    tone = g.blend(g.times(g.edges(0.0012), 0.35), tone, tuple(min(c * 1.9, 0.75) for c in colour))
    shader = g.principled(
        base_color=tone,
        metallic=metallic,
        roughness=g.plus(rough - 0.06, g.times(fine, 0.14)),
        normal=g.bump(fine, 0.000012),
    )
    return g.done(shader)


def mica(name="mica"):
    """A cleaved leaf: lets light through, shines and has cloudy patches."""
    g = Graph(name)
    clear, on = g.node("BsdfTransparent"), g.node("BsdfTranslucent")
    g.put(clear.inputs["Color"], (0.88, 0.80, 0.66))
    g.put(on.inputs["Color"], (0.74, 0.66, 0.53))
    cloud = g.between(g.noise(0.0060, 5.0, 0.65), 0.35, 0.70)
    front = g.principled(
        base_color=g.blend(cloud, (0.50, 0.44, 0.35), (0.72, 0.67, 0.58)), roughness=0.16, ior=1.58
    )
    body = g.layer(0.45, front, on.outputs[0])
    return g.done(g.layer(g.plus(0.52, g.times(cloud, 0.33)), clear.outputs[0], body))


def spun_metal(name="spun metal", tone=(0.66, 0.65, 0.62)):
    """Aluminium turned on a lathe and lacquered: its fine rings gather the
    light in two bright wedges that stay put while the piece turns, and the
    lacquer keeps it from going black with nothing bright to reflect."""
    g = Graph(name)
    around = g.node("Tangent", direction_type="RADIAL", axis="Z")
    handled = g.scan("Fingerprints002", "Opacity")
    shader = g.principled(
        base_color=tone,
        metallic=0.40,
        roughness=g.plus(0.27, g.times(handled, 0.12)),
        anisotropic=0.85,
        tangent=around.outputs[0],
    )
    return g.done(shader)


def smoked_glass(name="smoked glass", tint=(0.60, 0.62, 0.64)):
    """A dark door: what is behind is still seen, under what it reflects."""
    g = Graph(name)
    aside = g.node("LayerWeight")
    aside.inputs["Blend"].default_value = 0.35
    clear, shine = g.node("BsdfTransparent"), g.node("BsdfGlossy")
    g.put(clear.inputs["Color"], tint)
    g.put(shine.inputs["Roughness"], g.plus(0.015, g.times(g.scan("Smear003", "Roughness"), 0.06)))
    share = g.plus(0.11, g.times(aside.outputs["Fresnel"], 0.8))
    return g.done(g.layer(share, clear.outputs[0], shine.outputs[0]))


def lit_card(name="dial", tone=(0.62, 0.56, 0.42), glow=0.16):
    """A dial's printed card, with its little lamp behind the rim: it takes
    the light of the room as any paper does, and gives some of its own."""
    g = Graph(name)
    stained = g.blend(g.noise(0.012, 4.0), tuple(c * 0.84 for c in tone), tone)
    paper = g.principled(base_color=stained, roughness=0.8)
    lamp = g.node("Emission")
    g.put(lamp.inputs["Color"], (1.0, 0.78, 0.47))
    lamp.inputs["Strength"].default_value = glow
    both = g.node("AddShader")
    g.put(both.inputs[0], paper)
    g.put(both.inputs[1], lamp.outputs[0])
    return g.done(both.outputs[0])


def lit_stairs(name, x, sill, warm=(1.0, 0.74, 0.44), glow=0.11):
    """What is seen through a door's wired glass: a lamp up on the landing and
    the dark side of the flight that climbs to it. `x`, the door's middle, and
    `sill`, the height the glass begins at. Even all over, it looked like a
    sticker."""
    g = Graph(name)
    axes = g.node("SeparateXYZ")
    g.put(axes.inputs[0], g.at)
    aside, up = g.less(axes.outputs["X"], x), g.less(axes.outputs["Z"], sill)
    light = g.between(g.plus(up, g.times(aside, 0.35)), 0.02, 0.62, (0.16, 1.0))
    # The flight, its handrail over it, and the glass's own cloudiness.
    over = g.less(up, g.plus(g.times(aside, 0.62), 0.17))
    flight = g.between(over, -0.010, 0.012, (0.30, 1.0))
    rail = g.between(g.math("ABSOLUTE", g.less(over, 0.135)), 0.008, 0.016, (0.42, 1.0))
    light = g.times(light, g.times(flight, rail))
    light = g.times(light, g.between(g.noise(0.060, 3.0), 0.25, 0.75, (0.80, 1.10)))
    for turn in (1.0, -1.0):
        slant = g.times(
            g.plus(axes.outputs["Z"], g.times(axes.outputs["X"], turn)), math.pi / 0.026
        )
        wire = g.between(g.math("ABSOLUTE", g.math("SINE", slant)), 0.03, 0.07, (0.45, 1.0))
        light = g.times(light, wire)
    lamp = g.node("Emission")
    g.put(lamp.inputs["Color"], warm)
    g.put(lamp.inputs["Strength"], g.times(light, glow))
    # The pane still shines like glass.
    shine = g.node("BsdfGlossy")
    shine.inputs["Roughness"].default_value = 0.08
    return g.done(g.layer(0.05, lamp.outputs[0], shine.outputs[0]))


def pilot_lens(name, lit):
    """A pilot's coloured glass: the lamp behind shows hot in the middle and
    the rim stays dark. Unlit, only its shine."""
    g = Graph(name)
    aside = g.node("LayerWeight")
    aside.inputs["Blend"].default_value = 0.5
    rim = g.between(aside.outputs["Facing"], 0.02, 0.62)
    glass = g.principled(
        base_color=(0.20, 0.050, 0.008),
        roughness=g.plus(0.06, g.times(g.scan("Fingerprints002", "Opacity"), 0.14)),
        ior=1.52,
        coat_weight=0.6,
    )
    if not lit:
        return g.done(g.dusted(glass, 0.4))
    glow = g.node("Emission")
    g.put(glow.inputs["Color"], g.blend(rim, (1.0, 0.34, 0.045), (0.75, 0.075, 0.004)))
    g.put(glow.inputs["Strength"], g.blend(rim, 1.15, 0.20))
    both = g.node("AddShader")
    g.put(both.inputs[0], glass)
    g.put(both.inputs[1], glow.outputs[0])
    return g.done(both.outputs[0])


def hot_cathode(heat, name="cathode"):
    """White oxide at red heat, cooler in patches and towards its ends."""
    g = Graph(name)
    glow = g.between(g.noise(0.004, 3.0), 0.25, 0.75, (0.75, 1.15))
    glows = g.node("Emission")
    g.put(glows.inputs["Color"], heat)
    g.put(glows.inputs["Strength"], g.times(glow, 1.7))
    oxide = g.principled(base_color=(0.72, 0.68, 0.62), roughness=0.9)
    both = g.node("AddShader")
    g.put(both.inputs[0], oxide)
    g.put(both.inputs[1], glows.outputs[0])
    return g.done(both.outputs[0])


def worn_print(name="print", tone=(0.72, 0.66, 0.50)):
    """Lettering fired on the glass, half rubbed off."""
    g = Graph(name)
    left = g.between(
        g.plus(g.noise(0.0016, 5.0, 0.7), g.times(g.noise(0.010, 2.0), 0.5)),
        0.78,
        0.98,
        (0.88, 0.10),
    )
    gone = g.node("BsdfTransparent")
    ink = g.principled(base_color=tone, roughness=0.7)
    return g.done(g.layer(left, gone.outputs[0], ink))


def old_paper(name="paper", tone=(0.66, 0.60, 0.47)):
    g = Graph(name)
    colour = g.blend(g.noise(0.03, 5.0), tuple(c * 0.90 for c in tone), tone)
    fibre = g.bump(g.noise(0.0007, 3.0), 0.00002)
    front = g.principled(base_color=colour, roughness=0.85, normal=fibre)
    through = g.node("BsdfTranslucent")
    g.put(through.inputs["Color"], tone)
    return g.done(g.layer(0.16, front, through.outputs[0]))


def brushed_aluminium(name="aluminium", dust=0.5):
    g = Graph(name)
    lines = g.noise(0.0009, 3.0, 0.7, g.moved((0.02, 1, 1)))
    handled = g.scan("Fingerprints002", "Opacity")
    rough = g.plus(g.plus(0.24, g.times(lines, 0.16)), g.times(handled, 0.14))
    shader = g.principled(
        base_color=g.blend(g.times(g.corners(), 0.7), (0.66, 0.65, 0.63), (0.10, 0.085, 0.07)),
        metallic=1.0,
        roughness=rough,
        anisotropic=0.55,
        normal=g.bump(lines, 0.00002),
    )
    return g.done(g.dusted(shader, dust))


def braided_cloth(name="cloth", light=(0.36, 0.24, 0.11), dark=(0.060, 0.034, 0.018), threads=14):
    """The cotton sleeve of an old cable: two sets of threads that cross.
    `shapes.tube` leaves each cable's length in its colour, to keep the
    weave the same size on all."""
    g = Graph(name)
    where, about = g.node("TexCoord"), g.node("ObjectInfo")
    axes = g.node("SeparateXYZ")
    g.put(axes.inputs[0], where.outputs["UV"])
    length = g.node("SeparateColor")
    g.put(length.inputs[0], about.outputs["Color"])
    along = g.times(g.times(axes.outputs["X"], length.outputs[0]), 330.0)
    around = g.times(axes.outputs["Y"], float(threads))
    one = g.math("ABSOLUTE", g.math("SINE", g.times(g.plus(along, around), math.pi / 2)))
    two = g.math("ABSOLUTE", g.math("SINE", g.times(g.less(along, around), math.pi / 2)))
    top = g.math("GREATER_THAN", one, two)
    height = g.most(one, two)
    tone = g.blend(g.times(top, 0.75), dark, light)
    tone = g.blend(g.between(height, 0.55, 0.95, (0.75, 0.0)), tone, (0.010, 0.007, 0.004))
    fluff = g.noise(0.0004, 3.0)
    normal = g.bump(g.plus(height, g.times(fluff, 0.25)), 0.00030)
    shader = g.principled(base_color=tone, roughness=0.92, normal=normal, sheen_weight=0.25)
    return g.done(g.dusted(shader, 0.35))


def lining(name="lining", tone=(0.022, 0.040, 0.034), dust=0.10):
    """The linen the case's board is covered with, dyed. Little `dust`: it is
    under glass, and on a dark cloth it is all that would be seen."""
    g = Graph(name)
    weave = g.scan("rough_linen", "diff", colour=True)
    grey = g.node("RGBToBW")
    g.put(grey.inputs[0], weave)
    colour = g.blend(
        g.between(grey.outputs[0], 0.15, 0.80),
        tuple(c * 0.35 for c in tone),
        tuple(c * 2.2 for c in tone),
    )
    shader = g.principled(
        base_color=colour,
        roughness=0.95,
        normal=g.normals_of("rough_linen", "nor_gl", 0.8),
        # The nap shines in the cloth's own colour: in white, seen from so
        # low, it was all there was.
        sheen_weight=0.25,
        sheen_tint=tuple(min(c * 7.0, 1.0) for c in tone),
        specular_ior_level=0.12,
    )
    return g.done(g.dusted(shader, dust))


def scanned(name, source, tone=1.0, rough=0.0, dust=0.0):
    """A scan as it comes: walls and floor."""
    g = Graph(name)
    colour = g.scan(source, "diff", colour=True)
    if tone != 1.0:
        dimmer = g.node("Mix", data_type="RGBA", blend_type="MULTIPLY")
        dimmer.inputs[0].default_value = 1.0
        g.put(dimmer.inputs[6], colour)
        g.put(dimmer.inputs[7], (tone,) * 3)
        colour = dimmer.outputs[2]
    shader = g.principled(
        base_color=colour,
        roughness=g.plus(g.scan(source, "rough"), rough),
        normal=g.normals_of(source, "nor_gl", 0.7),
    )
    return g.done(g.dusted(shader, dust) if dust else shader)
