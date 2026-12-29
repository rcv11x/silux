"""The building the museum is in, finished: its walls with their enamel and what
runs along the floor, its floors and ceilings, windows, doors and radiators, and
the night outside. `grey_museum.py` has the same one in grey boxes, to judge the
walk; this one stands on the same plan, opening by opening.
"""

import math

import bpy
import numpy as np
import ordinary
import plan
from finishes import ENAMEL, FINISHES, ROOMS
from mathutils import Matrix, Vector
from plan import THICK, at
from shapes import _mesh, add, emission, lathe, material, rod, smooth, tube

# Between a window and the next, for a beam never to end over the glass.
BEAMS = (10.45, 12.45, 15.05, 17.65, 20.50, 23.80, 26.80)
# The stairwell behind the way out, a box on the tapes' side of the wall: its left, the wall,
# its right and its back.
WELL = (8.00, 28.0, 9.70, 29.32)
# Where a tile of the tapes' floor is up: see `tapes_things.tile`.
_X, _Y = plan.thing(14)[2]
HOLE = (_X - 0.300, _Y - 0.300, _X + 0.300, _Y + 0.300)
# And how the tile lies beside it: how far, and how it is turned.
LIES = (0.75, 0.12, 0.35)
# How far open the leaf that somebody left is.
AJAR = math.radians(-34)
# Under which windows there is something to keep one's hands warm: middle and
# length, all of them along the wall the moon comes through.
RADIATORS = ((9.5, 1.08), (11.4, 1.08), (21.8, 1.08), (25.8, 1.08), (29.5, 1.20), (34.5, 1.20))


def materials():
    """The finishes, as plain as they are seen from far: what light they send on
    is right, and the engine has the sheets."""
    made = {name: material(name, f.colour, f.rough) for name, f in FINISHES.items()}
    return made | {
        "rubber": material("rubber", (0.016, 0.016, 0.017), 0.55),
        "rail": material("rail", (0.016, 0.026, 0.022), 0.30),
        "frame": material("frame", (0.022, 0.027, 0.027), 0.42),
        "brass": material("brass", (0.62, 0.42, 0.17), 0.34, 1.0),
        "loose tile": material("loose tile", (0.200, 0.202, 0.188), 0.34),
        "iron": material("iron", (0.235, 0.225, 0.195), 0.46),
        "red": material("red", (0.30, 0.012, 0.010), 0.28),
        "bark": material("bark", (0.020, 0.018, 0.016), 0.95),
        "houses": material("houses", (0.026, 0.026, 0.030), 0.95),
        "lit window": emission("lit window", (1.0, 0.60, 0.26), 0.55),
    }


def room_beside(x, y):
    for name, (left, bottom, right, top, _high) in plan.ROOMS.items():
        if left <= x <= right and bottom <= y <= top:
            return name
    return None


def ceiling_beside(x, y):
    """How high what is over that place is; nothing, where there is only the sky."""
    room = room_beside(x, y)
    if room:
        return plan.ROOMS[room][4]
    between = any(a <= x <= c and b <= y <= d for a, b, c, d in plan.BETWEEN)
    return plan.BETWEEN_HIGH if between else None


class Building:
    def __init__(self, museum):
        self.put, self.light, self.mats = museum.put, museum.light, museum.mats
        self.walls()
        self.floors()
        self.ceilings()
        self.shut_doors()
        self.way_out()
        for y, long in RADIATORS:
            self.radiator(THICK / 2 + 0.115, y, long)
        mats = ordinary.materials()
        for x, y, turn in ((7.95, 28 - THICK / 2, 0.0), (7.1, 28 + THICK / 2, math.pi)):
            ordinary.extinguisher(x, y, turn, mats)
        homely = ordinary.homely()
        ordinary.coffee(9.05, 8 - THICK / 2, 0.0, homely)
        ordinary.plant(0.62, 24.72, 1.35, homely, 7)
        ordinary.plant(22.40, 25.40, 1.55, homely, 11)
        ordinary.plant(27.35, 10.75, 1.40, homely, 19)
        ordinary.litter(9.42, 25.36, homely)
        ordinary.crate(23.60, 36.84, 0.22, homely)
        self.outside()

    def along(self, axis, a, b, across, thick, low, top, mat, bevel=0.0):
        """A box from `a` to `b` of a wall's axis, `across` being its middle."""
        size = (b - a, thick) if axis == "x" else (thick, b - a)
        x, y = ((a + b) / 2, across) if axis == "x" else (across, (a + b) / 2)
        return self.put((*size, top - low), x, y, low, mat, bevel)

    # -- walls ----------------------------------------------------------------

    def walls(self):
        for axis, across, start, end, high, holes in plan.WALLS:
            pieces, here = [], start
            for low, far, sill, head in sorted(holes):
                pieces += [(here, low, 0.0, high), (low, far, 0.0, sill), (low, far, head, high)]
                here = far
                if (low, far, sill, head) == plan.PEEP:
                    # Behind a door: its panes have their own frames.
                    continue
                if sill > 0:
                    self.window(axis, across, low, far, sill, head)
                else:
                    self.doorway(axis, across, low, far, head)
            pieces.append((here, end, 0.0, high))
            for side in (-1, 1):
                for piece in pieces:
                    self.face(axis, across, side, piece, high)

    def face(self, axis, across, side, piece, high):
        """Half the thickness of a piece of wall, as the room on that side has
        it: a wall can have one room after another beside it."""
        a, b, low, top = piece
        if b - a < 0.01 or top - low < 0.01:
            return
        edges = {a, b}
        for left, bottom, right, up, _high in plan.ROOMS.values():
            edges |= {v for v in ((left, right) if axis == "x" else (bottom, up)) if a < v < b}
        # The stairwell of the way out is against this one: see `slab`.
        beside_it = axis == "x" and across == WELL[1] and side > 0
        if beside_it:
            edges |= {v for v in (WELL[0], WELL[2]) if a < v < b}
        edges = sorted(edges)
        middle, front = across + side * THICK / 4, across + side * THICK / 2
        for p, q in zip(edges, edges[1:]):
            mid, off = (p + q) / 2, across + side * 0.3
            room = room_beside(*((mid, off) if axis == "x" else (off, mid)))
            plaster, enamel, skirting, *_ = ROOMS.get(room, ("other plaster", None, None))
            if beside_it and WELL[0] < mid < WELL[2]:
                plaster, enamel, skirting = "other plaster", "green enamel", None
            if room in ("guard", "valves") and top == high:
                ceiling = plan.ROOMS[room][4]
                for deep, tall in ((0.05, 0.15), (0.11, 0.07)):
                    here = front + side * deep / 2
                    self.along(axis, p, q, here, deep, ceiling - tall, ceiling, "ceiling", 0.006)
            # A wall can go on over the ceiling, for a taller room behind it. What is up there
            # is another piece: in one with what is seen, the night's light over the roof would
            # come down with it, under the ceiling.
            roof = ceiling_beside(*((mid, off) if axis == "x" else (off, mid)))
            if roof and top > roof + 0.1:
                self.along(
                    axis, p, q, middle, THICK / 2, max(roof + 0.1, low), top, "other plaster"
                )
                top = roof + 0.05
                if top <= low:
                    continue
            split = min(max(ENAMEL, low), top) if enamel else low
            if split > low:
                self.along(axis, p, q, middle, THICK / 2, low, split, enamel)
            if top > split:
                self.along(axis, p, q, middle, THICK / 2, split, top, plaster)
            if enamel and low < ENAMEL < top:
                strip = front + side * 0.006
                self.along(axis, p, q, strip, 0.014, ENAMEL - 0.02, ENAMEL + 0.015, "rail", 0.003)
            if skirting and low == 0 and top > 0.4:
                tall = 0.10 if skirting == "rubber" else 0.17
                self.along(axis, p, q, front + side * 0.010, 0.022, 0, tall, skirting, 0.005)

    def window(self, axis, across, a, b, sill, head):
        """A steel frame, its bars, its pane and a sill. As many bars as in the
        grey one: they are what the moon draws on the floor."""
        for low, far in ((a, a + 0.055), (b - 0.055, b)):
            self.along(axis, low, far, across, 0.085, sill, head, "frame", 0.004)
        for low, top in ((sill, sill + 0.055), (head - 0.055, head)):
            self.along(axis, a, b, across, 0.085, low, top, "frame", 0.004)
        count = max(round((b - a) / (0.62 if b - a < 3 else 1.6)), 1)
        for k in range(1, count):
            on = a + (b - a) * k / count
            self.along(axis, on - 0.022, on + 0.022, across, 0.060, sill, head, "frame", 0.005)
        rows = max(round((head - sill) / 0.9), 1)
        for k in range(1, rows):
            on = sill + (head - sill) * k / rows
            self.along(axis, a, b, across, 0.052, on - 0.018, on + 0.018, "frame", 0.005)
        pane = self.along(axis, a, b, across, 0.006, sill, head, "pane")
        pane.visible_shadow = False
        for side in (-1, 1):
            mid, off = (a + b) / 2, across + side * 0.4
            if room_beside(*((mid, off) if axis == "x" else (off, mid))):
                deep = THICK / 2 + 0.05
                on = across + side * deep / 2
                self.along(axis, a - 0.05, b + 0.05, on, deep, sill - 0.012, sill + 0.022,
                           "sill", 0.006)  # fmt: skip

    def doorway(self, axis, across, a, b, head):
        deep = THICK + 0.03
        for low, far in ((a, a + 0.022), (b - 0.022, b)):
            self.along(axis, low, far, across, deep, 0, head, "door", 0.002)
        self.along(axis, a + 0.022, b - 0.022, across, deep, head - 0.022, head, "walnut", 0.002)
        for side in (-1, 1):
            on = across + side * (THICK / 2 + 0.014)
            for low, far in ((a - 0.10, a + 0.012), (b - 0.012, b + 0.10)):
                self.along(axis, low, far, on, 0.030, 0, head + 0.10, "door", 0.007)
            self.along(axis, a + 0.012, b - 0.012, on, 0.030, head - 0.012, head + 0.10,
                       "walnut", 0.007)  # fmt: skip

    # -- floors and ceilings --------------------------------------------------

    def slab(self, name, z, mat, inside=None):
        """What a room has under it or over it: see `plan.reach`. With `inside`, all but what is
        in the stairwell of the way out, that is made of that: in one piece, the light of its
        lamp would come out along with the ceiling."""
        left, bottom, right, top = plan.reach(name)
        size = (right - left, top - bottom, 0.1)
        if not inside:
            self.put(size, (left + right) / 2, (bottom + top) / 2, z, mat, 0.0)
            return
        a, _b, c, d = WELL
        self.put((c - a, d - bottom, 0.1), (a + c) / 2, (bottom + d) / 2, z, inside, 0.0)
        # Its parts share their corners, for no line to be seen between them. In the floor, the
        # tile that is up leaves its hole too.
        up = z > 1.0
        gone = [(a, bottom, c, d)] + ([] if up else [HOLE])
        xs = sorted({left, right, *(x for hole in gone for x in hole[::2])})
        ys = sorted({bottom, top, *(y for hole in gone for y in hole[1::2])})
        face, wide = z if up else z + 0.1, len(xs)
        verts = [at(x, y, face) for y in ys for x in xs]
        faces = []
        for j in range(len(ys) - 1):
            for k in range(wide - 1):
                x, y = (xs[k] + xs[k + 1]) / 2, (ys[j] + ys[j + 1]) / 2
                if not any(p < x < r and q < y < s for p, q, r, s in gone):
                    n = k + wide * j
                    faces.append((n, n + 1, n + wide + 1, n + wide)[:: -1 if up else 1])
        add("grey", _mesh("slab", verts, faces), self.mats[mat])
        # And as thick as the rest, a hair behind it: the walls end inside of it, and without
        # it their tops would see the night.
        behind = z + 0.004 if up else z
        parts = [(left, bottom, right, top)]
        if not up:
            p, q, r, s = HOLE
            parts = [(left, bottom, right, q), (left, s, right, top), (left, q, p, s), (r, q, right, s)]  # fmt: skip
        for p, q, r, s in parts:
            self.put((r - p, s - q, 0.096), (p + r) / 2, (q + s) / 2, behind, "other plaster", 0.0)

    def floors(self):
        for name in ("guard", "valves", "tapes"):
            self.slab(name, -0.1, ROOMS[name][4], "terrazzo" if name == "tapes" else None)
        # Between the rooms: the way to the courtyard, and what is behind glass.
        for n in range(len(plan.BETWEEN)):
            self.slab(n, -0.1, "marble")
        # Where one floor ends and another starts, a strip of brass.
        for x, y, long in ((5.2, 8.0, 2.4), (5.2, 28.0, 2.4), (20.2, 28.0, 2.8)):
            self.put((long, 0.045, 0.004), x, y, 0.0, "brass", 0.0015)

    def ceilings(self):
        for name in ("guard", "valves", "tapes"):
            inside = "other plaster" if name == "tapes" else None
            self.slab(name, plan.ROOMS[name][4], ROOMS[name][3], inside)
        for n in range(len(plan.BETWEEN)):
            self.slab(n, plan.BETWEEN_HIGH, "ceiling")
        for y in BEAMS:
            self.put((10.0, 0.26, 0.34), 5.0, y, 4.6 - 0.34, "concrete", 0.012)

    # -- doors ----------------------------------------------------------------

    def leaf(self, x, y, wide, tall, z, facing):
        """A door's leaf standing along y, its panels on the side that `facing`
        says: -1, towards x getting smaller."""
        self.put((0.045, wide, tall), x, y, z, "door", 0.003)
        on = x + facing * 0.028
        for side in (-1, 1):
            self.put((0.022, 0.125, tall), on, y + side * (wide / 2 - 0.0625), z, "door", 0.006)
        inner = wide - 0.25
        for low, high in ((0.0, 0.24), (0.98, 1.12), (tall - 0.14, tall)):
            self.put((0.022, inner, high - low), on, y, z + low, "walnut", 0.006)
        for low, high in ((0.24, 0.98), (1.12, tall - 0.14)):
            size = (0.014, inner - 0.09, high - low - 0.09)
            self.put(size, x + facing * 0.026, y, z + low + 0.045, "door", 0.006)
        self.put((0.003, wide - 0.03, 0.19), on + facing * 0.012, y, z + 0.015, "brass", 0.001)

    def shut_doors(self):
        """The two that wait for the next museum, with light under them. One of the
        eighties' leaves has been left ajar."""
        self.mats["under neon"] = emission("door glow", (1.0, 0.10, 0.62), 1.6)
        self.mats["under blue"] = emission("door blue", (0.12, 0.42, 1.0), 2.2)
        for y, mat, colour, watts in (
            (32.8, "neon", (1.0, 0.10, 0.62), 4.0),
            (14.4, "blue", (0.12, 0.42, 1.0), 7.0),
        ):
            for side in (-1, 1):
                before = set(bpy.data.objects)
                self.leaf(27.98, y + side * 0.592, 1.17, 2.33, 0.03, -1)
                pull = y + side * 0.075
                self.put((0.005, 0.055, 0.42), 27.94, pull, 0.92, "brass", 0.002)
                rod("pull", 0.011, 0.30, at(27.885, pull, 1.13), self.mats["brass"], "Z", steps=16)
                for z in (1.00, 1.26):
                    where = at(27.912, pull, z)
                    rod("pull", 0.008, 0.055, where, self.mats["brass"], "X", steps=12)
                if mat == "neon" and side < 0:
                    self._ajar(set(bpy.data.objects) - before, at(28.0, y - 1.177), AJAR)
            self.put((0.02, 2.36, 0.022), 28.02, y, 0.002, f"under {mat}", 0.0)
            self.light(
                "AREA", watts, colour, 27.80, y, 0.05, (26.0, y, 0.0),
                shape="RECTANGLE", size=2.3, size_y=0.05,
            )  # fmt: skip
        ordinary.eighties(32.8, None, self)
        # What its sign gives, and what comes out through the gap.
        for watts, x, z, to, long, high in (
            (9.0, 27.76, 2.93, (24.0, 32.8, 1.6), 1.7, 0.30),
            (9.0, 28.20, 1.20, (24.0, 32.9, 0.6), 0.30, 1.9),
            # And on the wall it hangs from, that is where one sees it comes from it.
            (3.2, 27.62, 2.84, (28.0, 32.8, 2.84), 1.9, 0.50),
        ):
            self.light(
                "AREA", watts, (1.0, 0.16, 0.60), x, 32.8, z, to,
                shape="RECTANGLE", size=long, size_y=high,
            )  # fmt: skip

    @staticmethod
    def _ajar(parts, hinge, angle):
        """Those parts, turned round a hinge."""
        bpy.context.view_layer.update()
        hinge = Vector(hinge)
        turn = (
            Matrix.Translation(hinge) @ Matrix.Rotation(angle, 4, "Z") @ Matrix.Translation(-hinge)
        )
        for part in parts:
            part.matrix_world = turn @ part.matrix_world

    def way_out(self):
        """The one with the green sign, where the first case has it: two long
        panes with light behind and a bar to push."""
        x, y = 8.85, 28.0 - THICK / 2
        low, high, half, off_middle = 1.33, 1.85, 0.075, 0.236
        # The leaf, with the holes for its two panes.
        self.put((0.96, 0.05, low), x, y - 0.02, 0, "door", 0.004)
        self.put((0.96, 0.05, 2.06 - high), x, y - 0.02, high, "door", 0.004)
        inner, outer = off_middle - half, off_middle + half
        self.put((2 * inner, 0.05, high - low), x, y - 0.02, low, "door", 0.0)
        for side in (-1, 1):
            middle, wide = (outer + 0.48) / 2, 0.48 - outer
            self.put((wide, 0.05, high - low), x + side * middle, y - 0.02, low, "door", 0.0)
        self._landing()
        for side in (-1, 1):
            on = x + side * off_middle
            pane = self.put((2 * half, 0.005, high - low), on, y - 0.025, low, "pane", 0.0)
            pane.visible_shadow = False
            for off in (-1, 1):
                self.put((0.020, 0.022, 0.56), on + off * 0.085, y - 0.052, 1.31, "brass", 0.003)
                self.put((0.15, 0.022, 0.020), on, y - 0.052, 1.59 + off * 0.27, "brass", 0.003)
            self.put((0.11, 0.030, 2.17), x + side * 0.535, y - 0.015, 0, "door", 0.007)
            self.put((0.035, 0.060, 0.07), x + side * 0.40, y - 0.07, 0.965, "brass", 0.006)
        self.put((0.96, 0.030, 0.11), x, y - 0.015, 2.06, "walnut", 0.007)
        self.put((0.90, 0.003, 0.20), x, y - 0.047, 0.015, "brass", 0.001)
        rod("bar", 0.013, 0.82, at(x, y - 0.105, 1.0), self.mats["brass"], "X", steps=20)
        self.put((0.38, 0.045, 0.17), x, y - 0.035, 2.30, "frame", 0.008)
        self.put((0.34, 0.012, 0.13), x, y - 0.062, 2.32, "exit", 0.0)
        self.light("AREA", 9, (0.03, 1.0, 0.30), x, y - 0.45, 2.40, (x, y, 1.2), size=0.3)

    def _landing(self):
        """The stairs behind the way out, that are seen through its panes: a flight that
        climbs along the wall at the back, its handrail on iron balusters, and the lamp of
        the landing. All of it in a box of its own, on the tapes' side of the wall."""
        (left, wall, right, back), tall = WELL, plan.ROOMS["tapes"][4]
        front = wall + THICK / 2
        thick = 0.06
        middle, deep = (left + right) / 2, back - front
        for x in (left + thick / 2, right - thick / 2):
            # Up to the one at the back: with the corner in both, it was seen now of one and
            # now of the other.
            self.put((thick, deep - thick, tall), x, (front + back - thick) / 2, 0, "tapes plaster", 0.0)  # fmt: skip
        self.put((right - left, thick, tall), middle, back - thick / 2, 0, "tapes plaster", 0.0)
        # Outside, it is one more wall of the tapes: with their enamel, their rail and what runs
        # along their floor.
        _plaster, enamel, skirting, *_ = ROOMS["tapes"]
        for axis, a, b, face, side in (
            ("y", front, back, left, -1), ("y", front, back, right, 1), ("x", left - 0.008, right + 0.008, back, 1),
        ):  # fmt: skip
            self.along(axis, a, b, face + side * 0.004, 0.008, 0.0, ENAMEL, enamel)
            self.along(axis, a, b, face + side * 0.013, 0.018, ENAMEL - 0.02, ENAMEL + 0.015, "rail", 0.003)  # fmt: skip
            self.along(axis, a, b, face + side * 0.016, 0.022, 0.0, 0.10, skirting, 0.005)
        # Painted up to one's shoulder, as in any stairwell, with a line where it ends.
        inside, painted = back - thick, 1.90
        # A little into the wall, for its back not to be where the back of the steps is.
        self.put((right - left - 0.12, 0.010, painted), middle, inside - 0.001, 0, "green enamel", 0.0)  # fmt: skip
        self.put((right - left - 0.12, 0.014, 0.022), middle, inside - 0.003, painted, "rail", 0.002)  # fmt: skip
        # It is its second flight: the first one wouldn't get as high as the panes are.
        foot, start, tread, rise, wide = 0.80, 8.10, 0.215, 0.185, 0.62
        steps = int((right - thick - start) / tread) + 1
        for k in range(steps):
            begins, up = start + k * tread - 0.01, foot + (k + 1) * rise
            # The last one ends at the wall, and not on its other side.
            ends = min(begins + tread + 0.02, right - thick)
            x = start + (k + 0.5) * tread
            self.put((ends - begins, wide, up), (begins + ends) / 2, inside - wide / 2, 0, "terrazzo", 0.004)  # fmt: skip
            if ends - begins < tread / 2:
                continue
            # The strip each step has at its edge, for nobody to slip.
            self.put((0.035, wide - 0.02, 0.003), x - tread / 2 + 0.018, inside - wide / 2, up, "brass", 0.0)  # fmt: skip
            rod("baluster", 0.0065, 0.86, at(x, inside - wide + 0.04, up + 0.43), self.mats["frame"], "Z", steps=10)  # fmt: skip
        slope = rise / tread
        low = foot + 0.86 + rise * 0.5
        ends = [(start - 0.02, low), (right - thick, low + slope * (right - thick - start + 0.02))]
        tube("handrail", [at(x, inside - wide + 0.04, z) for x, z in ends], 0.021, self.mats["walnut"], 2)  # fmt: skip
        # Its lamp: a globe on the wall, over the first steps.
        lamp_at = (8.40, inside - 0.10, 2.12)
        self.mats["landing lamp"] = emission("landing lamp", (1.0, 0.74, 0.44), 2.6)
        globe = [(0.075 * math.sin(a), -0.075 * math.cos(a)) for a in np.linspace(0, math.pi, 15)]
        lathe("landing lamp", globe, self.mats["landing lamp"], at(*lamp_at), steps=28)
        rod("landing arm", 0.020, 0.060, at(lamp_at[0], inside - 0.02, lamp_at[2]), self.mats["brass"], "Y", steps=16)  # fmt: skip
        # Beside the green of the sign, any less wouldn't show there is something behind; and
        # some of it gets out by the panes, to the floor before the door.
        self.light("POINT", 60, (1.0, 0.74, 0.44), lamp_at[0], lamp_at[1] - 0.10, lamp_at[2], shadow_soft_size=0.075)  # fmt: skip

    # -- what every old building has ------------------------------------------

    def radiator(self, x, y, long):
        """Cast iron, one hollow section after another."""
        each = 0.060
        count = round(long / each)
        for k in range(count):
            on = y + (k - (count - 1) / 2) * each
            # Two columns that join over and under, cast in one, and the nipple between it
            # and the next one. Half a turn each, and as round as iron comes out of its mould.
            half, low, high = 0.031, 0.150, 0.636
            turns = np.linspace(0, math.pi, 11)
            # From the middle of the one behind and back to it, where its ends aren't seen.
            loop = [(-half, 0.40), (-half, 0.25)]
            loop += [(-half * math.cos(a), low - half * math.sin(a)) for a in turns]
            loop += [(half, 0.25), (half, 0.40), (half, 0.55)]
            loop += [(half * math.cos(a), high + half * math.sin(a)) for a in turns]
            loop += [(-half, 0.55), loop[0]]
            tube("radiator", [at(x + px, on, z) for px, z in loop], 0.0205, self.mats["iron"], 3)
            for z in (0.140, 0.638):
                if k < count - 1:
                    rod("radiator", 0.0215, each, at(x, on + each / 2, z), self.mats["iron"], "Y", 0.002, 20)  # fmt: skip
                self.put((0.050, 0.030, 0.050), x, on, z - 0.025, "iron", 0.012)
            if k in (0, count - 1):
                self.put((0.060, 0.034, 0.11), x, on, 0.0, "iron", 0.010)
                for px in (-0.031, 0.031):
                    self.put((0.026, 0.026, 0.13), x + px, on, 0.0, "iron", 0.008)
        end = y + count * each / 2
        rod("pipe", 0.011, 0.10, at(x, end + 0.04, 0.147), self.mats["iron"], "Y", steps=16)
        rod("pipe", 0.011, 0.16, at(x, end + 0.085, 0.075), self.mats["iron"], "Z", steps=16)
        rod("valve", 0.021, 0.045, at(x, end + 0.085, 0.175), self.mats["rubber"], "Z", steps=20)

    # -- the night ------------------------------------------------------------

    def outside(self):
        """Bare trees near the windows and, behind them, roofs with somebody
        still up. The sky is the engine's."""
        rng = np.random.default_rng(1224)
        for x, y, tall in ((5.0, 43.5, 10.0), (14.5, 42.0, 9.0), (23.0, 44.5, 11.0)):
            self.tree(rng, x, y, tall)
        # To the west there is a street, that is worked out by itself: see `street.py`.
        for k in range(8, 17):
            # Round the west and the north, where the windows look.
            angle = math.radians(205 - k * 8.2)
            far = rng.uniform(50, 64)
            self.house(rng, 6 + far * math.cos(angle), 20 + far * math.sin(angle), angle)

    def tree(self, rng, x, y, tall):
        """Each branch parts in two or three, thinner and more to the sides."""
        verts, faces, sides = [], [], 5

        def ring(where, way, r):
            turned = way.to_track_quat("Z", "Y").to_matrix()
            base = len(verts)
            for k in range(sides):
                a = 2 * math.pi * k / sides
                verts.append(where + turned @ Vector((r * math.cos(a), r * math.sin(a), 0)))
            return base

        def grow(where, way, long, r, depth):
            before = ring(where, way, r)
            for _ in range(3):
                bend = Vector(rng.normal(0, 0.10 + 0.03 * depth, 3)) + Vector((0, 0, 0.05))
                way = (way + bend).normalized()
                where, r = where + way * long / 3, r * 0.90
                after = ring(where, way, r)
                for k in range(sides):
                    n = (k + 1) % sides
                    faces.append((before + k, before + n, after + n, after + k))
                before = after
            if depth >= 6 or r < 0.004:
                return
            for k in range(3 if depth in (1, 2) else 2):
                turn = Matrix.Rotation(rng.uniform(0, 2 * math.pi), 3, way)
                side = turn @ way.orthogonal().normalized()
                lean = rng.uniform(0.35, 0.80)
                grow(where, (way + side * lean).normalized(), long * rng.uniform(0.62, 0.82),
                     r * rng.uniform(0.58, 0.74), depth + 1)  # fmt: skip

        grow(Vector(at(x, y, -1.0)), Vector((0, 0, 1)), tall * 0.30, tall * 0.016, 0)
        add("tree", smooth(_mesh("tree", verts, faces), 80), self.mats["bark"])

    def house(self, rng, x, y, angle):
        """A gable and its chimney, with a window lit here and there."""
        wide, deep, tall = rng.uniform(9, 15), rng.uniform(8, 11), rng.uniform(5.0, 10.5)
        peak, half, back = tall + rng.uniform(1.8, 3.4), wide / 2, deep / 2
        turn = angle + math.pi / 2 + rng.normal(0, 0.10)
        ends = [(-half, 0.0), (half, 0.0), (half, tall), (0.0, peak), (-half, tall)]
        if rng.random() < 0.6:
            # Seen by its long side.
            verts = [(px, py, z) for py in (-back, back) for px, z in ends]
        else:
            verts = [
                (py * wide / deep, px * deep / wide, z) for py in (-back, back) for px, z in ends
            ]
        faces = [(4, 3, 2, 1, 0), (5, 6, 7, 8, 9)]
        faces += [(k, (k + 1) % 5, (k + 1) % 5 + 5, k + 5) for k in range(5)]
        add("house", _mesh("house", verts, faces), self.mats["houses"], at(x, y, -1), (0, 0, turn))
        c, s = math.cos(turn), math.sin(turn)
        px = rng.uniform(-0.3, 0.3) * wide
        self.put((0.7, 0.9, 1.9), x + px * c, y + px * s, peak - 2.4, "houses", 0.0, turn)
        # On whichever long wall looks at the museum.
        front = -1 if (-s * (6 - x) + c * (20 - y)) < 0 else 1
        for row in range(int((tall - 1.5) // 2.8)):
            for column in range(int(wide // 2.2)):
                if rng.random() > 0.10:
                    continue
                px, py = (column + 0.5) * 2.2 - half, front * (back + 0.03)
                size = (rng.uniform(0.7, 0.95), 0.02, rng.uniform(1.0, 1.35))
                where = (x + px * c - py * s, y + px * s + py * c, 1.0 + row * 2.8)
                self.put(size, *where, "lit window", 0.0, turn)
