"""The balcony of the courtyard, in Blender: the spiral stairs up to it, its gate and what
there is under its sheets. What it is like is in `gallery.py`; `room_to_engine.py` takes it
to the engine and `room_picture.py` draws it.

It is lit by the courtyard, that isn't there: `around` puts walls as big in its place, and its
lamps, once all that is its own has been taken note of.
"""

import math

import bpy
import covered
import gallery
import plan
from heap import Heap
from mathutils import Vector
from pieces.spiral import Spiral
from placed import Placed
from shapes import box, lamp, material, thin_glass

MOONLIT = True
# As `grey_museum.py` has them: a lantern, and what the valve with its S gives.
LANTERN, WARM = 3.0, (1.0, 0.80, 0.56)
HEART, ORANGE = 38.0, (1.0, 0.40, 0.12)
# The moon draws the skylight on what is covered.
FINE = {
    "cover sheet": 0.028,
    "cover walnut": 0.050,
    "cover plank": 0.050,
    "cover leather": 0.040,
    "cover paper": 0.030,
}
VIEWS = {
    "stairs": ((17.9, 20.9, 1.62), (14.5, 23.6, 2.30), 24),
    "gate": ((15.6, 25.45, 6.10), (14.75, 24.1, 4.60), 24),
    "above": ((17.2, 25.2, 6.15), (20.6, 17.4, 0.60), 20),
    "plotter": ((12.85, 24.2, 6.10), (12.66, 21.7, 5.25), 30),
    "writer": ((27.2, 20.3, 6.05), (27.34, 18.5, 5.20), 34),
    "hand": ((27.0, 19.55, 5.75), (27.36, 18.75, 5.35), 60),
}


def materials():
    plain = lambda name, colour, rough, metal=0.0: material(name, colour, rough, metal)  # noqa: E731
    cover = lambda name, *how: plain(f"cover {name}", *how)  # noqa: E731
    made = [
        plain("stair iron", (0.018, 0.050, 0.038), 0.36),
        plain("stair rail", (0.085, 0.036, 0.016), 0.26),
        plain("stair brass", (0.62, 0.42, 0.17), 0.24, 1.0),
        cover("sheet", (0.360, 0.345, 0.300), 0.95),
        cover("brass", (0.58, 0.39, 0.15), 0.26, 1.0),
        cover("steel", (0.46, 0.47, 0.48), 0.28, 1.0),
        cover("dark", (0.012, 0.012, 0.014), 0.45),
        cover("walnut", (0.110, 0.048, 0.019), 0.28),
        cover("plank", (0.110, 0.048, 0.019), 0.28),
        cover("drum", (0.520, 0.510, 0.470), 0.30),
        cover("paper", (0.640, 0.610, 0.520), 0.90),
        cover("ink", (0.012, 0.014, 0.050), 0.55),
        cover("faint ink", (0.220, 0.225, 0.260), 0.80),
        cover("red ink", (0.330, 0.020, 0.016), 0.55),
        cover("glass", (0.020, 0.024, 0.028), 0.06),
        cover("red glass", (0.300, 0.010, 0.008), 0.10),
        cover("grey", (0.250, 0.255, 0.250), 0.42),
        cover("cream", (0.480, 0.440, 0.340), 0.40),
        cover("blue", (0.022, 0.060, 0.230), 0.36),
        cover("red", (0.360, 0.018, 0.014), 0.22),
        cover("yellow", (0.560, 0.330, 0.020), 0.26),
        cover("panel", (0.034, 0.030, 0.052), 0.38),
        cover("name", (0.420, 0.290, 0.100), 0.40),
        cover("leather", (0.085, 0.034, 0.016), 0.48),
        cover("linen", (0.500, 0.480, 0.420), 0.95),
        cover("lining", (0.150, 0.020, 0.024), 0.85),
        cover("porcelain", (0.560, 0.500, 0.430), 0.16),
        cover("quill", (0.580, 0.560, 0.510), 0.75),
        cover("velvet", (0.026, 0.040, 0.110), 0.90),
        thin_glass("cover pane"),
    ]
    return {mat.name: mat for mat in made}


def build():
    mats = materials()
    _x, _y, near, far, begins, goes, rises = plan.SPIRAL
    spiral = plan.at(*plan.SPIRAL[:2])
    Spiral(spiral, near, far, math.radians(begins), math.radians(goes), rises, math.radians(gallery.OFF))  # fmt: skip
    Placed().put(gallery.made(), mats, 34)
    for name, (where, turn) in gallery.THINGS.items():
        heap = Heap()
        covered.EVERY[name](heap)
        Placed(where, turn, gallery.UP).put(heap, mats, 38)
    # A sheet has as many faces where it hangs flat as in its folds, and all of them are drawn
    # from the other side of the courtyard: here only its folds keep them.
    for obj in bpy.context.collection.objects:
        if obj.name.startswith("cover sheet"):
            fewer = obj.modifiers.new("Fewer", "DECIMATE")
            fewer.ratio = 0.38


def around():
    """The courtyard as it is to the light, that isn't taken anywhere: its walls, the slab of
    the balcony, the roof round the skylight, the fountain and all its lamps."""
    wall = material("around wall", (0.30, 0.27, 0.22), 0.9)
    floor = material("around floor", (0.20, 0.19, 0.17), 0.5)
    left, bottom, right, top, high = plan.ROOMS["courtyard"]
    a, b, c, d, under = plan.BALCONY
    e, f, g, h = plan.SKYLIGHT

    def put(mat, low, up):
        size = [q - p for p, q in zip(low, up)]
        # Where a box is, is the middle of its base: half as high up, the walls left four metres
        # under them for the moon to come in by.
        made = box("around", size, plan.at((low[0] + up[0]) / 2, (low[1] + up[1]) / 2, low[2]), mat)
        foot = min((made.matrix_basis @ Vector(corner)).z for corner in made.bound_box)
        assert abs(foot - low[2]) < 1e-3, f"it stands {foot:.2f} m high, and not {low[2]:.2f}"

    put(floor, (left, bottom, -0.3), (right, top, -0.002))
    half = plan.THICK / 2
    for low, up in (
        ((left - 0.5, bottom, 0.0), (left + half, top, high)),
        ((right - half, bottom, 0.0), (right + 0.5, top, high)),
        ((left, bottom - 0.5, 0.0), (right, bottom + half, high)),
        ((left, top - half, 0.0), (right, top + 0.5, high)),
        # Four stretches of slab, and four of roof.
        ((left, bottom, under), (right, b, gallery.UP - 0.002)),
        ((left, d, under), (right, top, gallery.UP - 0.002)),
        ((left, b, under), (a, d, gallery.UP - 0.002)),
        ((c, b, under), (right, d, gallery.UP - 0.002)),
        ((left, bottom, high), (right, f, high + 0.3)),
        ((left, h, high), (right, top, high + 0.3)),
        ((left, f, high), (e, h, high + 0.3)),
        ((g, f, high), (right, h, high + 0.3)),
    ):
        put(wall, low, up)
    x, y = plan.LAST_CASE
    put(floor, (x - 0.9, y - 0.9, 0.0), (x + 0.9, y + 0.9, plan.LAST_CASE_FOOT))
    for px, py in plan.LANTERNS:
        where = plan.at(px, py, plan.LANTERN_LOW + plan.LANTERN_SIZE[2] / 2)
        lamp("POINT", "lantern", LANTERN, WARM, where, shadow_soft_size=0.065)
    lamp("POINT", "heart", HEART, ORANGE, plan.at(x, y, 2.6), shadow_soft_size=0.30)
