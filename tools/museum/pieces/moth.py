"""A moth under a strip of tape, in the log of whoever runs the great machine: a wink at the
one that was found in a relay of the Harvard Mark II on 9 September 1947 and taped into its
log. That one was in a machine of relays, and not of valves as this one is: here it isn't
told as if it were the same, and its own case has the story.

The one that flies round the lamp is the engine's: see `moth.rs`, that has its wings from the
same sums.
"""

import math

from mathutils import Vector
from shapes import _mesh, add, material, tube

from pieces import hand

# Its wings, from the body out, in metres: as `moth.rs`.
WING = 0.036 * 0.62
# Whoever found it, in a hurry; and what is said, in the two pages.
WHO = hand.Hand(0.0044, 0.38, 1.02, shakes=0.030, climbs=0.03, pen=0.00042)
SAYS = (("3:12 Another bug.", "A real one, too."), ("3:12 Otro bicho.", "Este, de verdad."))


def materials():
    return {
        "wing": material("moth wing", (0.150, 0.092, 0.046), 0.90),
        "band": material("moth band", (0.052, 0.030, 0.016), 0.90),
        "eye": material("moth eye", (0.420, 0.250, 0.075), 0.90),
        "body": material("moth fur", (0.110, 0.070, 0.038), 0.95),
        "tape": material("moth tape", (0.300, 0.225, 0.110), 0.22),
        "pen": material("moth pen ink", (0.012, 0.022, 0.110), 0.90),
    }


def _place(out, back, side):
    """On a wing that is open and flat: from the body out, and from its front edge back."""
    scale = WING / 0.036
    front = 0.011 - 0.010 * out * out
    long = 0.031 * (1.0 - 0.38 * out) * math.sqrt(max(1.0 - out**6, 0.0))
    meets = 1.0 - 0.20 * math.exp(-(((out - 0.62) / 0.10) ** 2))
    return (front - long * meets * back) * scale, side * (0.0018 + WING * out)


def _kind(out, back):
    eye = math.hypot((out - 0.56) * 1.3, back - 0.40)
    if eye < 0.075:
        return "band"
    if eye < 0.140:
        return "eye"
    waves = math.sin(out * 21.0 + math.sin(back * 9.0) * 1.6)
    return "band" if waves < -0.45 else "wing"


def stuck(place, mats):
    """There, with `place` from across, up and out of the page to the room."""
    outs, backs = 26, 14
    for side in (-1, 1):
        found = {}
        for i in range(outs):
            for j in range(backs):
                kind = _kind((i + 0.5) / outs, (j + 0.5) / backs)
                four = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                verts = []
                for a, b in four if side > 0 else four[::-1]:
                    x, y = _place(a / outs, b / backs, side)
                    # Dry, it isn't flat any more: its tips stand up a little.
                    verts.append(tuple(place(y, x, 0.0006 + 0.0024 * (a / outs) ** 2)))
                found.setdefault(kind, []).extend(verts)
        for kind, verts in found.items():
            faces = [tuple(range(k, k + 4)) for k in range(0, len(verts), 4)]
            obj = add("moth", _mesh("moth", verts, faces), mats[kind])
            solid = obj.modifiers.new("Solidify", "SOLIDIFY")
            solid.thickness, solid.offset = 0.0002, 0.0
    body = [place(0, y, 0.0022) for y in (0.0085, 0.004, -0.002, -0.0095)]
    tube("moth body", body, 0.0021, mats["body"], 6)
    for side in (-1, 1):
        feeler = [
            place(side * (0.001 + 0.006 * t**1.4), 0.0085 + 0.007 * t, 0.0018) for t in (0, 0.5, 1)
        ]
        tube("moth feeler", feeler, 0.00022, mats["body"], 3)
    # The tape, a little aslant, over its middle: yellow by now, and one sees through it only
    # where it isn't, so it is two short bits that hold its wings.
    for side in (-1, 1):
        middle, wide, high = side * 0.0205, 0.0100, 0.0290
        corners = [(-wide, -high), (wide, -high), (wide, high), (-wide, high)]
        turned = [(a / 2 * math.cos(0.12) - b / 2 * math.sin(0.12), a / 2 * math.sin(0.12) + b / 2 * math.cos(0.12)) for a, b in corners]  # fmt: skip
        verts = [tuple(place(middle + a, b, 0.0034)) for a, b in turned]
        strip = add("moth tape", _mesh("moth tape", verts, [(0, 1, 2, 3)]), mats["tape"])
        solid = strip.modifiers.new("Solidify", "SOLIDIFY")
        solid.thickness, solid.offset = 0.0002, 0.0


def note(place, mats, side):
    """What was written beside it, from the left of that page."""
    for k, words in enumerate(SAYS[side > 0]):
        for line in hand.written(words, WHO, side):
            points = [Vector(place(x, y - 0.0165 * k, 0.0004)) for x, y in line]
            tube("moth words", points, WHO.pen, mats["pen"], 3)
