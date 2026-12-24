"""The colours of what has lines closer together than a hair: a disc's tracks, a
wafer's circuits. No renderer works them out by itself; here they come out of
where each light is, where the eye is and how far apart the lines are, which is
all they depend on.
"""

import math
from typing import NamedTuple

from mathutils import Vector


class Lit(NamedTuple):
    """A light seen in the lines: where it is or, if it is `far`, which way.
    `wide`, how much of the piece it takes up, from its own size: the sine of
    half its angle. `cone`, for a torch, what it points at and the degrees of
    its spot."""

    place: tuple
    colour: tuple
    much: float
    wide: float = 0.03
    far: bool = False
    cone: tuple | None = None


def _vector(g, operation, a, b=None):
    made = g.node("VectorMath", operation=operation)
    g.put(made.inputs[0], a)
    if b is not None:
        g.put(made.inputs[1], b)
    return made


def _in_the_world(g, vector):
    made = g.node(
        "VectorTransform", vector_type="VECTOR", convert_from="OBJECT", convert_to="WORLD"
    )
    g.put(made.inputs[0], vector)
    return _vector(g, "NORMALIZE", made.outputs[0]).outputs[0]


def outwards(g):
    """Across the tracks of a disc turned round its own Z."""
    own = g.node("TexCoord").outputs["Object"]
    return _in_the_world(g, _vector(g, "MULTIPLY", own, (1.0, 1.0, 0.0)).outputs[0])


def along(g, way):
    """Across lines that are straight: the way they repeat, in the object."""
    return _in_the_world(g, way)


def split_light(g, lights, across, spacing, orders=(1.0, 0.45, 0.20), falloff=1.0):
    """The light each of `lights` leaves on the way to the eye, split by lines
    `spacing` nanometres apart that repeat `across`: a colour and how much of
    it, one to add to another. A light and the eye pick, between the two, the
    wavelength for which every line sends its wave in step. `spacing` can be
    another node's output, for what isn't the same all over."""
    normal = g.geometry.outputs["Normal"]
    towards = g.geometry.outputs["Incoming"]
    beside = _vector(g, "NORMALIZE", _vector(g, "CROSS_PRODUCT", normal, across).outputs[0])
    total = None
    for lit in lights:
        if lit.far:
            way = tuple(Vector(lit.place).normalized())
        else:
            made = _vector(g, "SUBTRACT", lit.place, g.at)
            way = _vector(g, "NORMALIZE", made.outputs[0]).outputs[0]
        half = _vector(g, "ADD", towards, way).outputs[0]
        steps = g.math("ABSOLUTE", _vector(g, "DOT_PRODUCT", half, across).outputs["Value"])
        aside = _vector(g, "DOT_PRODUCT", half, beside.outputs[0]).outputs["Value"]
        aside = g.times(aside, 1.0 / (lit.wide * falloff))
        kept = g.math("EXPONENT", g.times(g.times(aside, aside), -1.0))
        # A little gets everywhere: no pit is exactly where it should be.
        kept = g.plus(kept, g.math("DIVIDE", 0.05, g.plus(1.0, g.times(aside, aside))))
        facing = _vector(g, "DOT_PRODUCT", way, normal).outputs["Value"]
        kept = g.times(kept, g.between(facing, 0.0, 0.15))
        if lit.cone:
            target, degrees = lit.cone
            axis = (Vector(lit.place) - Vector(target)).normalized()
            inside = _vector(g, "DOT_PRODUCT", way, tuple(axis)).outputs["Value"]
            edge = math.cos(math.radians(degrees / 2))
            kept = g.times(kept, g.between(inside, edge, edge + (1 - edge) * 0.2))
        for order, share in enumerate(orders, 1):
            wave = g.node("Wavelength")
            g.put(wave.inputs[0], g.times(g.times(steps, spacing), 1.0 / order))
            tint = _vector(g, "MULTIPLY", wave.outputs[0], tuple(lit.colour)).outputs[0]
            much = _vector(g, "SCALE", tint)
            g.put(much.inputs["Scale"], g.times(kept, lit.much * share))
            found = much.outputs[0]
            total = found if total is None else _vector(g, "ADD", total, found).outputs[0]
    return total


def with_light(g, shader, colour):
    """A surface that also sends `colour`, as it comes."""
    glow, both = g.node("Emission"), g.node("AddShader")
    g.put(glow.inputs["Color"], colour)
    glow.inputs["Strength"].default_value = 1.0
    g.put(both.inputs[0], shader)
    g.put(both.inputs[1], glow.outputs[0])
    return both.outputs[0]
