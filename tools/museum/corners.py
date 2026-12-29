"""What there is on the walls that were bare, and what says that people work there: by the
card punch, the clock where one checks in and a shelf with boxes; by the neon, the poster of
the room to come, half peeled, and the ladder of whoever is painting it; by the first Linux,
a low case on the wall; by the first door, the coat stand; on every stand, its little door and
its number; and on the floor of the tapes, the yellow lines a trolley has worn away.

`grey_museum.py` calls it after `details.py`, whose tools it borrows. Everything is in the
metres of the plan.
"""

import math

import numpy as np
import worn
from finishes import ENAMEL
from plan import CASE, CASES, THICK, THINGS, at, thing

HALF = THICK / 2
# Whose card is which, and whether it is where one leaves it on going home.
STAFF = ("Nico", "Marga", "Lucio", "Pilar", "Óscar", "Inés", "Tomás", "Rosa", "Julián", "Vera", "Andrés", "Sole")  # fmt: skip
BOXES = (("ENERO–MARZO", 0.0), ("ABRIL–JUNIO", 0.02), ("SIN CLASIFICAR", -0.05), ("NO TIRAR", 0.09))
# Where the poster is, how big it is, and how much of its upper corner has come off.
POSTER, SIZE, PEELED = (28.0 - HALF, 29.02), (0.72, 1.02), 0.46
# What the discs of the low case say.
DISCS = ("núcleo 0.11", "raíz", "fuentes 1/2", "fuentes 2/2", "copia · no tocar")
# The way of the trolley: from its cabinets to where it is left. And how wide the line is.
WAY = ((4.2, 35.45), (13.0, 35.45), (13.0, 34.25), (19.6, 34.25))
LINE = 0.050


def materials():
    from shapes import material, thin_glass

    return {
        "poster": material("poster night", (0.016, 0.012, 0.060), 0.55),
        "poster sun": material("poster sun", (0.620, 0.170, 0.060), 0.55),
        "poster pink": material("poster pink", (0.560, 0.050, 0.240), 0.55),
        "poster back": material("poster back", (0.480, 0.460, 0.400), 0.85),
        "poster word": material("poster word", (0.640, 0.600, 0.480), 0.60),
        "paint blue": material("paint blue", (0.020, 0.090, 0.260), 0.20),
        "paint pink": material("paint pink", (0.520, 0.060, 0.220), 0.20),
        "ladder": material("ladder pine", (0.300, 0.190, 0.095), 0.60),
        "drill": material("cloth drill", (0.360, 0.340, 0.290), 0.95),
        "umbrella": material("umbrella cloth", (0.010, 0.012, 0.018), 0.75),
        "cap": material("cap cloth", (0.0062, 0.0180, 0.0400), 0.90),
        "disc blue": material("small disc", (0.018, 0.050, 0.180), 0.38),
        "disc grey": material("grey small disc", (0.130, 0.132, 0.136), 0.40),
        "clip": material("clipping paper", (0.560, 0.520, 0.410), 0.90),
        "pane": thin_glass("corner pane"),
        # As thin as what is printed, and named as such: `before.py` doesn't work out again the
        # light of all that is in a case for what is new on the foot of it.
        "worn tape": material("worn yellow print", (0.330, 0.250, 0.040), 0.60),
        "stand gap": material("stand gap ink", (0.012, 0.012, 0.012), 0.60),
        "stand brass": material("stand brass accent", (0.560, 0.385, 0.160), 0.30, 1.0),
    }


class Corners:
    def __init__(self, tools):
        """`tools`, a `details.Details`."""
        self.tools, self.rng = tools, np.random.default_rng(1961)
        tools.mats |= {f"detail {name}": mat for name, mat in materials().items()}
        self.clock()
        self.shelf()
        self.poster()
        self.ladder()
        self.low_case()
        self.coats()
        for number, _name, where, along in CASES:
            self.stand(number, where, along)
        self.lines()

    def put(self, size, spot, mat, bevel=0.003, rot=(0, 0, 0)):
        return self.tools.put(size, *spot, mat, bevel, rot)

    def sheet(self, mat, grid, thick=0.0):
        """A skin through rows of places, in the plan."""
        from shapes import _mesh, add, smooth

        rows, columns = len(grid), len(grid[0])
        verts = [at(*place) for row in grid for place in row]
        faces = [(j * columns + i, j * columns + i + 1, (j + 1) * columns + i + 1, (j + 1) * columns + i) for j in range(rows - 1) for i in range(columns - 1)]  # fmt: skip
        made = add("detail", smooth(_mesh("detail", verts, faces), 50), self.tools.mat(mat))
        if thick:
            solid = made.modifiers.new("Solidify", "SOLIDIFY")
            solid.thickness, solid.offset = thick, 0.0
        return made

    # -- the wall of the card punch -------------------------------------------------

    def clock(self):
        """Where one's card is stamped on coming in: its case of walnut, its dial, the slot
        and the lever; and beside it, the cards of everybody, each in its place."""
        t = self.tools
        on, a = t.frame((HALF, 33.42), "+x")
        flat = (math.pi / 2, 0, a)
        self.put((0.330, 0.150, 0.800), on(0, 0.075, 1.120), "walnut", 0.010, (0, 0, a))
        self.put((0.370, 0.175, 0.030), on(0, 0.0875, 1.918), "walnut", 0.008, (0, 0, a))
        self.put((0.350, 0.165, 0.024), on(0, 0.0825, 1.098), "walnut", 0.006, (0, 0, a))
        rim = [(0.118, 0.0), (0.134, 0.0), (0.134, 0.010), (0.126, 0.018), (0.118, 0.014)]
        t.turned(rim, *on(0, 0.150, 1.735), "brass", flat, 64)
        t.turned([(0.119, 0.004), (0.0, 0.004)], *on(0, 0.150, 1.735), "white", flat, 48)
        for k in range(60):
            b, big = 2 * math.pi * k / 60, k % 5 == 0
            r, long = 0.112, 0.016 if big else 0.007
            spot = on((r - long / 2) * math.sin(b), 0.1546, 1.735 + (r - long / 2) * math.cos(b) - long / 2)  # fmt: skip
            self.put((0.0030 if big else 0.0012, 0.0006, long), spot, "black", 0.0, (0, b, a))
        for hours in range(1, 13):
            b = 2 * math.pi * hours / 12
            t.words(str(hours), 0.0165, *on(0.083 * math.sin(b), 0.1548, 1.7345 + 0.083 * math.cos(b)), flat)  # fmt: skip
        # Ten past ten, as it stopped.
        for turns, long, wide in ((10.17 / 12, 0.056, 0.0050), (10 / 60, 0.088, 0.0034)):
            b = 2 * math.pi * turns
            spot = on(long / 2 * math.sin(b), 0.1560, 1.735 + long / 2 * math.cos(b) - long / 2)
            self.put((wide, 0.0010, long), spot, "black", 0.0004, (0, b, a))
        t.turned([(0.0065, 0.0), (0.0065, 0.004), (0.0, 0.005)], *on(0, 0.1555, 1.735), "brass", flat, 20)  # fmt: skip
        # The mouth, its lever and what it says.
        self.put((0.150, 0.016, 0.110), on(0, 0.157, 1.375), "tin", 0.006, (0, 0, a))
        self.put((0.098, 0.003, 0.0055), on(0, 0.1660, 1.430), "black", 0.0, (0, 0, a))
        self.put((0.092, 0.004, 0.026), on(0, 0.1672, 1.4080), "brass", 0.001, (0, 0, a))
        t.words("ENTRADA · IN", 0.0090, *on(0, 0.1694, 1.4210), flat)
        t.turned([(0.016, 0.0), (0.016, 0.014), (0.010, 0.020), (0.0, 0.020)], *on(0.120, 0.150, 1.400), "tin", flat, 28)  # fmt: skip
        t.line([on(0.120, 0.166, 1.400), on(0.124, 0.215, 1.392), on(0.126, 0.252, 1.352)], 0.0048, "tin")  # fmt: skip
        ball = [(0.0125 * math.sin(q), -0.0125 * math.cos(q)) for q in np.linspace(0, math.pi, 13)]
        t.turned(ball, *on(0.126, 0.254, 1.345), "red tin", steps=24)
        t.words("FICHAR AL ENTRAR Y AL SALIR", 0.0135, *on(0, 0.1512, 1.265), flat, "gilt")
        t.words("Clock in, clock out", 0.0120, *on(0, 0.1512, 1.235), flat, "gilt")
        # The cards: two columns of pockets, of bent tin, and nearly everybody has gone home.
        on, a = t.frame((HALF, 32.99), "+x")
        self.put((0.300, 0.012, 0.880), on(0, 0.006, 1.120), "iron", 0.003, (0, 0, a))
        for column, words in ((-1, "FUERA · OUT"), (1, "DENTRO · IN")):
            t.words(words, 0.0140, *on(column * 0.072, 0.0126, 1.972), flat, "white")
            for k in range(12):
                up = 1.130 + (11 - k) * 0.0655
                self.put((0.124, 0.020, 0.030), on(column * 0.072, 0.022, up), "iron", 0.002, (-0.12, 0, a))  # fmt: skip
                inside = k in (0, 4)
                if (column > 0) != inside:
                    continue
                lean, slip = self.rng.normal(0, 0.020), self.rng.normal(0, 0.0015)
                rot = (-0.12, lean, a)
                self.put((0.086, 0.0008, 0.082), on(column * 0.072 + slip, 0.0215, up + 0.004), "mount", 0.0, rot)  # fmt: skip
                t.words(STAFF[k], 0.0130, *on(column * 0.072 + slip, 0.0174, up + 0.049), (math.pi / 2 - 0.12, lean, a), "pen")  # fmt: skip

    def shelf(self):
        """A board on two brackets, with the boxes of all the cards there were, and what
        somebody wrote on each."""
        t = self.tools
        on, a = t.frame((HALF, 30.83), "+x")
        up = 1.660
        self.put((0.900, 0.250, 0.026), on(0, 0.125, up), "walnut", 0.005, (0, 0, a))
        for side in (-0.34, 0.34):
            self.put((0.026, 0.008, 0.200), on(side, 0.004, up - 0.200), "iron", 0.002, (0, 0, a))
            self.put((0.026, 0.215, 0.008), on(side, 0.110, up - 0.008), "iron", 0.002, (0, 0, a))
            t.line([on(side, 0.010, up - 0.185), on(side, 0.075, up - 0.120), on(side, 0.190, up - 0.010)], 0.0065, "iron")  # fmt: skip
            for z in (up - 0.050, up - 0.165):
                t.turned([(0.0065, 0.0), (0.0055, 0.002), (0.0, 0.003)], *on(side, 0.008, z), "tin", (math.pi / 2, 0, a), 16)  # fmt: skip
        spots = ((-0.300, 0.0), (-0.078, 0.0), (-0.190, 0.118), (0.150, 0.0))
        for (words, turn), (x, high) in zip(BOXES, spots):
            rot, low = (0, 0, a + turn), up + 0.026 + high
            self.put((0.205, 0.225, 0.116), on(x, 0.128, low), "grey card", 0.003, rot)
            self.put((0.211, 0.231, 0.034), on(x, 0.128, low + 0.083), "grey card", 0.003, rot)
            c, s = math.cos(turn), math.sin(turn)
            front = on(x + 0.1140 * s, 0.128 + 0.1140 * c, low + 0.018)
            self.put((0.128, 0.0008, 0.046), front, "mount", 0.0, rot)
            t.words(words, 0.0135, *on(x + 0.1148 * s, 0.128 + 0.1148 * c, low + 0.041), (math.pi / 2, 0, a + turn), "pen")  # fmt: skip
        # Three folders that lean on the last one, for want of another box.
        for k, (mat, lean) in enumerate((("red tin", 0.10), ("disc blue", 0.16), ("disc grey", 0.23))):  # fmt: skip
            self.put((0.034, 0.200, 0.225), on(0.292 + k * 0.040, 0.112, up + 0.027), mat, 0.004, (0, lean, a))  # fmt: skip

    # -- the wall of the neon -----------------------------------------------------------

    def _peeled(self, u, v, off=0.0):
        """Where a place of the poster is, `u` across and `v` up, both from nought to one: on
        the wall, but for its upper corner, that has come off and hangs in a roll."""
        wide, tall = SIZE
        x, y = (u - 0.5) * wide, v * tall
        # How far past the line it has come off by, towards the corner.
        way = np.array((0.62, 0.785))
        past = np.array((x - wide / 2, y - tall)) @ way + PEELED * 0.62
        lift, r = 0.0030 + off, 0.085
        if past > 0:
            turned = min(past / r, 3.9)
            # What is printed is on its face, whichever way it looks by then.
            gone = (r - off) * math.sin(turned) - past
            x, y = x + way[0] * gone, y + way[1] * gone
            lift = 0.0030 + r * (1 - math.cos(turned)) + off * math.cos(turned)
            # What hangs, hangs more the more of it there is.
            y -= 0.10 * past
        px, py = POSTER
        # Clear of the moulding over the enamel, that stands out more than paper does.
        return px - lift, py - x, ENAMEL + 0.045 + y

    def poster(self):
        """Of the room of the eighties: a sun in stripes over a sea of lines. The glue was
        cheap."""
        across, up = np.linspace(0, 1, 72), np.linspace(0, 1, 100)

        def band(mat, v0, v1, edges, off, many):
            """From `v0` up to `v1`, between the two `edges` it has at each height."""
            columns, rows = many
            vs = np.linspace(v0, v1, rows + 1)
            for low, high in zip(vs, vs[1:]):
                (a, b), (c, d) = edges(low), edges(high)
                for i in range(columns):
                    p, q = i / columns, (i + 1) / columns
                    corners = ((a + (b - a) * q, low), (a + (b - a) * p, low), (c + (d - c) * p, high), (c + (d - c) * q, high))  # fmt: skip
                    four.setdefault(mat, []).append([self._peeled(u, v, off) for u, v in corners])

        four = {}
        self.sheet("poster back", [[self._peeled(u, v) for u in across] for v in up])
        self.sheet("poster", [[self._peeled(u, v, 0.0016) for u in across[::-1]] for v in up])
        ratio, sun, middle = SIZE[1] / SIZE[0], 0.27, 0.52

        def round_it(v):
            half = math.sqrt(max(sun**2 - ((v - middle) * ratio) ** 2, 0.0))
            return 0.5 - half, 0.5 + half

        for k in range(7):
            low = 0.36 + k * 0.052
            high = min(low + 0.022 + 0.0042 * k, middle + sun / ratio)
            band("poster sun", low, high, round_it, 0.0022, (30, 8))
        # The sea: lines nearer and nearer to one another, and those that come from its middle.
        for k in range(6):
            v = 0.335 - 0.255 * (k / 5) ** 0.62
            band("poster pink", v, v + 0.0035, lambda _v: (0.05, 0.95), 0.0022, (40, 1))
        for k in range(-4, 5):

            def line(v, k=k):
                u = 0.5 + k * (0.055 + 0.10 * (0.335 - v) / 0.255)
                return u - 0.0022, u + 0.0022

            # As far as the edge of the picture.
            far = min((0.448 / max(abs(k), 1e-6) - 0.055) / 0.10, 1.0)
            band("poster pink", 0.335 - 0.255 * far, 0.335, line, 0.0024, (1, 14))
        for mat, faces in four.items():
            self._loose(mat, faces)
        self._said("LOS OCHENTA", 0.066, 0.875, 0.0026)
        self._said("THE EIGHTIES · 1980–1989", 0.027, 0.815, 0.0026)
        self._said("Sala en obras · Under construction", 0.0200, 0.040, 0.0026)

    def _loose(self, mat, fours):
        from shapes import _mesh, add

        verts = [at(*place) for four in fours for place in four]
        faces = [tuple(range(4 * k, 4 * k + 4)) for k in range(len(fours))]
        add("detail", _mesh("detail", verts, faces), self.tools.mat(mat))

    def _said(self, words, size, v, off):
        """Letters on the poster, bent with it: each of their corners goes where the paper
        does."""
        import bpy
        from shapes import _mesh, add, text

        flat = text("detail", words, size, self.tools.mat("poster word"), (0, 0, 0), (0, 0, 0))
        flat.data.resolution_u, flat.data.extrude = 6, 0.0
        bpy.context.view_layer.update()
        mesh = bpy.data.meshes.new_from_object(flat.evaluated_get(bpy.context.evaluated_depsgraph_get()))  # fmt: skip
        bpy.data.objects.remove(flat)
        wide, tall = SIZE
        verts = [at(*self._peeled(0.5 + p.co.x / wide, v + p.co.y / tall, off)) for p in mesh.vertices]  # fmt: skip
        faces = [tuple(face.vertices) for face in mesh.polygons if face.normal.z > 0]
        bpy.data.meshes.remove(mesh)
        add("detail", _mesh("detail", verts, faces), self.tools.mat("poster word"))

    def ladder(self):
        """Of pine, open, with a pot on its top step; two more on the floor, on a cloth that
        has seen many walls, and the roller left to dry."""
        t = self.tools
        x, y = next(where for _n, name, where, *_ in THINGS if name == "ladder and paint")
        lean = 0.27
        for side in (-1, 1):
            for back in (-1, 1):
                foot, top = (x + back * 0.300, y + side * 0.225, 0.0), (x + back * 0.022, y + side * 0.165, 1.080)  # fmt: skip
                t.line([foot, top], 0.0165, "ladder", 2)
            t.line([(x - 0.215, y + side * 0.208, 0.330), (x + 0.215, y + side * 0.208, 0.330)], 0.0022, "iron", 2)  # fmt: skip
        for k in range(4):
            up = 0.235 + k * 0.232
            share = up / 1.080
            self.put((0.090, 0.45 - 0.115 * share, 0.020), (x - 0.300 + 0.278 * share, y, up), "ladder", 0.003)  # fmt: skip
        for up in (0.40, 0.76):
            share = up / 1.080
            self.put((0.022, 0.45 - 0.115 * share, 0.030), (x + 0.300 - 0.278 * share, y, up), "ladder", 0.003, (0, -lean, 0))  # fmt: skip
        self.put((0.190, 0.385, 0.022), (x, y, 1.075), "ladder", 0.004)
        self._pot(x + 0.010, y - 0.055, 1.097, "paint pink", 0.082, 0.086, True)
        t.line([(x - 0.06, y + 0.135, 1.106), (x + 0.045, y + 0.100, 1.106)], 0.0075, "ladder", 3)
        self.put((0.062, 0.050, 0.016), (x + 0.085, y + 0.087, 1.097), "paint pink", 0.004, (0, 0, -0.32))  # fmt: skip
        # The cloth, that somebody spread with one foot, and what there is on it.
        rng, grid = self.rng, []
        waves = [(rng.uniform(3, 13), rng.uniform(3, 13), rng.uniform(0, 7)) for _ in range(7)]
        for v in np.linspace(-0.56, 0.56, 46):
            row = []
            for u in np.linspace(-0.40, 0.40, 34):
                fold = sum(math.sin(p * u + q * v + r) for p, q, r in waves) / 7
                edge = max(abs(u) / 0.40, abs(v) / 0.56)
                wide = 1 + 0.045 * math.sin(7 * v + 2) + 0.03 * math.sin(11 * u)
                row.append((x - 0.03 + u * wide, y + v * wide, 0.0035 + 0.013 * max(fold, 0) * (1.2 - edge)))  # fmt: skip
            grid.append(row)
        self.sheet("drill", grid)
        self._pot(x - 0.20, y - 0.40, 0.012, "paint blue", 0.105, 0.150, True)
        self._pot(x + 0.11, y - 0.44, 0.012, "paint pink", 0.105, 0.150, False)
        for _k in range(34):
            px, py, r = x - 0.03 + rng.normal(0, 0.17), y - 0.18 + rng.normal(0, 0.22), rng.uniform(0.003, 0.012)  # fmt: skip
            t.turned([(r, 0.0), (r * 0.7, 0.0012), (0.0, 0.0014)], px, py, 0.0165, "paint blue" if rng.random() < 0.5 else "paint pink", steps=12)  # fmt: skip
        # The roller, on its tray.
        self.put((0.235, 0.300, 0.012), (x - 0.10, y + 0.38, 0.014), "tin", 0.005, (0, 0, 0.2))
        t.turned([(0.0, 0.0), (0.027, 0.0), (0.029, 0.004), (0.029, 0.176), (0.027, 0.180), (0.0, 0.180)], x - 0.185, y + 0.355, 0.056, "paint blue", (0, math.pi / 2, 0.2), 28)  # fmt: skip
        t.line([(x - 0.010, y + 0.390, 0.056), (x + 0.030, y + 0.400, 0.056), (x + 0.035, y + 0.345, 0.062), (x - 0.070, y + 0.310, 0.080), (x - 0.055, y + 0.215, 0.096)], 0.0040, "iron", 6)  # fmt: skip
        t.line([(x - 0.055, y + 0.215, 0.096), (x - 0.035, y + 0.095, 0.116)], 0.0130, "ladder", 3)

    def _pot(self, x, y, z, paint, r, high, is_open):
        """Of tin, with what ran down its side, its handle, and its lid on or gone."""
        t = self.tools
        body = [(0.0, 0.0), (r - 0.002, 0.0), (r, 0.003), (r, 0.010), (r - 0.0015, 0.012), (r - 0.0015, high - 0.014), (r + 0.002, high - 0.010), (r + 0.002, high - 0.003), (r - 0.001, high)]  # fmt: skip
        if is_open:
            body += [(r - 0.006, high - 0.002), (r - 0.006, high - 0.040), (0.0, high - 0.040)]
            t.turned([(r - 0.0065, high - 0.038), (0.0, high - 0.0385)], x, y, z, paint, steps=40)
        else:
            body += [(r - 0.008, high), (r - 0.012, high - 0.004), (0.0, high - 0.004)]
        t.turned(body, x, y, z, "tin", steps=48)
        t.turned([(r - 0.0008, 0.030), (r + 0.0006, 0.031), (r + 0.0006, high - 0.040), (r - 0.0008, high - 0.039)], x, y, z, "mount", steps=48)  # fmt: skip
        for k in range(5):
            b = 0.6 + 0.16 * k + self.rng.normal(0, 0.03)
            long = high * self.rng.uniform(0.25, 0.85)
            c, s = math.cos(b), math.sin(b)
            line = [(x + (r + 0.0025) * c, y + (r + 0.0025) * s, z + high - 0.002 - long * q) for q in (0.0, 0.4, 0.8, 1.0)]  # fmt: skip
            t.line(line, 0.0036, paint, 4)
        turns = np.linspace(-0.12, math.pi + 0.12, 14)
        loop = [(x + (r + 0.004) * math.cos(q), y + 0.010 + 0.055 * math.sin(q), z + high * 0.80 - 0.045 * math.sin(q)) for q in turns]  # fmt: skip
        t.line(loop, 0.0016, "iron", 4)

    # -- the corner of the first Linux ----------------------------------------------------------------------

    def low_case(self):
        """On the wall between the shut door and the corner, that no banner hangs before: the
        discs it went round on, and what the papers began to say."""
        t = self.tools
        on, a = t.frame((28.0 - HALF, 12.02), "-x")
        flat = (math.pi / 2, 0, a)
        wide, tall, deep, low = 1.24, 0.56, 0.105, 1.040
        self.put((wide, 0.012, tall), on(0, 0.006, low), "cork", 0.0, (0, 0, a))
        for side in (-1, 1):
            self.put((0.026, deep, tall + 0.052), on(side * (wide / 2 + 0.013), deep / 2, low - 0.026), "walnut", 0.004, (0, 0, a))  # fmt: skip
            up = low + tall if side > 0 else low - 0.026
            self.put((wide, deep, 0.026), on(0, deep / 2, up), "walnut", 0.004, (0, 0, a))
        self.put((wide, 0.003, tall), on(0, deep - 0.012, low), "pane", 0.0, (0, 0, a))
        t.turned([(0.0105, 0.0), (0.0105, 0.003), (0.0065, 0.004), (0.0060, 0.002), (0.0, 0.002)], *on(wide / 2 + 0.013, deep, low + 0.27), "brass", flat, 24)  # fmt: skip
        # Five discs on two pins each, and the holder that says what they are.
        for k, words in enumerate(DISCS):
            lean = float(self.rng.normal(0, 0.045))
            x, z = -0.475 + k * 0.118, low + 0.075 + float(self.rng.normal(0, 0.006))
            rot = (0, lean, a)
            self.put((0.090, 0.0034, 0.094), on(x, 0.0150, z), "disc blue" if k < 4 else "disc grey", 0.0016, rot)  # fmt: skip
            self.put((0.042, 0.0044, 0.030), on(x + 0.006, 0.0152, z), "tin", 0.0006, rot)
            self.put((0.010, 0.0008, 0.022), on(x + 0.013, 0.0178, z + 0.004), "black", 0.0, rot)
            self.put((0.072, 0.0006, 0.050), on(x, 0.0171, z + 0.039), "mount", 0.0, rot)
            t.words(words, 0.0098, *on(x, 0.0178, z + 0.066), (math.pi / 2, lean, a), "pen")
            for up in (0.048, 0.057):
                self.put((0.060, 0.0003, 0.0005), on(x, 0.0175, z + up), "black", 0.0, rot)
        t.words("PASÁNDOLO DE MANO EN MANO · PASSED FROM HAND TO HAND", 0.0125, *on(-0.240, 0.0128, low + 0.036), flat, "typed")  # fmt: skip
        # Three clippings: no paper that there was, but what one might have said.
        for x, z, w, h, lean, head, under in (
            (-0.420, low + 0.255, 0.300, 0.245, 0.02, ("UN SISTEMA LIBRE,", "HECHO ENTRE MILES"), "Lo empezó un estudiante"),
            (-0.075, low + 0.235, 0.225, 0.280, -0.035, ("IT CAME IN", "THE POST"), "Twenty-four discs, no box"),
            (0.330, low + 0.060, 0.430, 0.420, 0.012, ("EL CÓDIGO SE COMPARTE", "Y FUNCIONA"), "Cualquiera puede leerlo, cambiarlo y devolverlo"),
        ):  # fmt: skip
            rot = (0, lean, a)
            self.put((w, 0.0008, h), on(x, 0.0145, z), "clip", 0.0, rot)
            size = 0.0225 if w < 0.35 else 0.0285
            for k, line in enumerate(head):
                t.words(line, size, *on(x, 0.0153, z + h - 0.034 - k * size * 1.25), (math.pi / 2, lean, a), "typed", 0.0002)  # fmt: skip
            t.words(under, size * 0.46, *on(x, 0.0153, z + h - 0.030 - 2 * size * 1.25), (math.pi / 2, lean, a), "typed")  # fmt: skip
            self._columns(on, a, x, z, w, h - 0.056 - 2 * size * 1.25, lean)
            for side in (-1, 1):
                self.put((0.009, 0.006, 0.009), on(x + side * (w / 2 - 0.012), 0.0180, z + h - 0.014), "pin", 0.003, (0, 0, a))  # fmt: skip

    def _columns(self, on, a, x, z, w, h, lean):
        """What nobody reads: lines of print, in columns, each as long as chance has it."""
        many = max(int(w / 0.085), 2)
        each = (w - 0.024) / many
        for c in range(many):
            for k in range(int(h / 0.0082)):
                last = k % 9 == 8
                long = (each - 0.008) * (self.rng.uniform(0.3, 0.7) if last else self.rng.uniform(0.94, 1.0))  # fmt: skip
                left = x - w / 2 + 0.012 + c * each
                self.put((long, 0.0003, 0.0030), on(left + long / 2, 0.0151, z + h - 0.004 - k * 0.0082), "typed", 0.0, (0, lean, a))  # fmt: skip

    # -- the first door --------------------------------------------------------------------------------------

    def coats(self):
        """Three hooks on a board: the cap of the one who isn't there, an umbrella, and a hook
        for a coat that is somewhere else."""
        t = self.tools
        on, a = t.frame((6.80, 8.0 - HALF), "-y")
        flat = (math.pi / 2, 0, a)
        self.put((0.420, 0.022, 0.090), on(0, 0.011, 1.760), "walnut", 0.006, (0, 0, a))
        for x in (-0.145, 0.0, 0.145):
            t.turned([(0.017, 0.0), (0.017, 0.003), (0.009, 0.006), (0.0, 0.006)], *on(x, 0.022, 1.805), "brass", flat, 28)  # fmt: skip
            t.line([on(x, 0.026, 1.808), on(x, 0.060, 1.800), on(x, 0.078, 1.822), on(x, 0.082, 1.846)], 0.0048, "brass", 8)  # fmt: skip
            t.line([on(x, 0.026, 1.800), on(x, 0.046, 1.778), on(x, 0.060, 1.770), on(x, 0.066, 1.786)], 0.0042, "brass", 8)  # fmt: skip
        # The umbrella, shut and tied, by its handle.
        x, out = 0.145, 0.066
        handle = [on(x, out + 0.040, 1.720), on(x, out + 0.040, 1.775), on(x, out + 0.022, 1.804), on(x, out - 0.004, 1.800), on(x, out - 0.010, 1.768)]  # fmt: skip
        t.line(handle, 0.0100, "walnut", 10)
        px, py, _ = on(x, out + 0.040, 0)
        folds = []
        for up, r in ((0.965, 0.006), (1.000, 0.016), (1.120, 0.030), (1.300, 0.038), (1.480, 0.036), (1.600, 0.028), (1.660, 0.016), (1.700, 0.010)):  # fmt: skip
            row = []
            for k in range(65):
                b = 2 * math.pi * k / 64
                far = r * (1 + 0.24 * abs(math.sin(4 * b + 3.5 * (up - 0.96))) ** 0.7)
                row.append((px + far * math.cos(b), py + far * math.sin(b), up))
            folds.append(row)
        self.sheet("umbrella", folds)
        t.line([(px, py, 0.900), (px, py, 0.975)], 0.0032, "tin", 2)
        t.turned([(0.0385, 0.0), (0.0400, 0.002), (0.0400, 0.012), (0.0385, 0.014)], px, py, 1.420, "umbrella", steps=36)  # fmt: skip
        # The cap: its crown, its band with the badge and its peak of patent leather.
        x, y, z = on(-0.145, 0.105, 1.795)
        crown = [(0.0, 0.074), (0.070, 0.073), (0.118, 0.066), (0.132, 0.054), (0.126, 0.044), (0.102, 0.034), (0.098, 0.030)]  # fmt: skip
        t.turned(crown[::-1], x, y, z, "cap", (0.42, 0.10, 0), 64)
        t.turned([(0.0985, 0.0), (0.0995, 0.002), (0.0995, 0.032), (0.0975, 0.034)], x, y, z, "black", (0.42, 0.10, 0), 64)  # fmt: skip
        from mathutils import Euler, Vector

        turn = Euler((0.42, 0.10, 0)).to_matrix()

        def on_cap(p):
            spot = turn @ Vector(p)
            return x + spot.x, y + spot.y, z + spot.z

        peak = []
        for q in np.linspace(0, 1, 9):
            row = []
            for b in np.linspace(math.radians(208), math.radians(332), 29):
                far = 0.099 + 0.060 * q * math.sin((b - math.radians(208)) / math.radians(124) * math.pi) ** 0.55  # fmt: skip
                row.append(on_cap((far * math.cos(b), far * math.sin(b), 0.004 - 0.026 * q - 0.10 * q * abs(far * math.cos(b)))))  # fmt: skip
            peak.append(row)
        self.sheet("black", peak, 0.0024)
        badge = on_cap((0.0, -0.1045, 0.026))
        t.turned([(0.0, 0.0), (0.0145, 0.0), (0.0130, 0.0030), (0.0, 0.0050)], *badge, "brass", (0.42 + math.pi / 2, 0.10, 0), 28)  # fmt: skip

    # -- what every stand has --------------------------------------------------------------------------------------

    def stand(self, number, where, along):
        """The door it is opened by, on the side nobody reads: the gap round it, its lock and
        its hinges; and at its foot, a plate with its number."""
        t, (x, y) = self.tools, where
        a = 0.0 if along == "x" else math.pi / 2
        c, s = math.cos(a), math.sin(a)
        deep = CASE[1] / 2

        def on(px, out, up, side=1):
            py = side * (deep + out)
            return x + side * px * c - py * s, y + side * px * s + py * c, up

        rot = (0, 0, a)
        wide, low, high = 0.560, 0.150, 0.740
        for side_x in (-1, 1):
            self.put((0.0024, 0.0008, high - low), on(side_x * wide / 2, 0.0003, low), "stand gap", 0.0, rot)  # fmt: skip
        for up in (low, high):
            self.put((wide, 0.0008, 0.0024), on(0, 0.0003, up - 0.0012), "stand gap", 0.0, rot)
        back = (math.pi / 2, 0, a + math.pi)
        t.turned([(0.0100, 0.0), (0.0100, 0.0020), (0.0085, 0.0034), (0.0060, 0.0036), (0.0056, 0.0024), (0.0, 0.0024)], *on(-wide / 2 + 0.034, 0.0, 0.470), "stand brass", back, 28)  # fmt: skip
        self.put((0.0016, 0.0008, 0.0070), on(-wide / 2 + 0.034, 0.0026, 0.4665), "stand gap", 0.0, rot)  # fmt: skip
        for up in (0.225, 0.625):
            self.put((0.012, 0.0070, 0.052), on(wide / 2 + 0.001, 0.0022, up), "stand brass", 0.0020, rot)  # fmt: skip
            for z in (0.014, 0.026, 0.038):
                self.put((0.0126, 0.0076, 0.0008), on(wide / 2 + 0.001, 0.0022, up + z), "stand gap", 0.0, rot)  # fmt: skip
        for side in (-1, 1):
            face = (math.pi / 2, 0, a + (math.pi if side > 0 else 0.0))
            self.put((0.064, 0.0020, 0.024), on(-0.385, 0.0010, 0.112, side), "stand brass", 0.0006, rot)  # fmt: skip
            t.words(f"N.º {number}", 0.0125, *on(-0.385, 0.0022, 0.1240, side), face, "stand gap")
            for px in (-0.411, -0.359):
                t.turned([(0.0020, 0.0), (0.0016, 0.0008), (0.0, 0.0010)], *on(px, 0.0020, 0.124, side), "stand gap", face, 10)  # fmt: skip

    # -- the floor of the tapes -----------------------------------------------------------------------------------------

    def lines(self):
        """Two yellow lines the trolley goes between, that years of its wheels and of shoes
        have taken off in bits. Where a tile is up there is no floor to have them."""
        from building import HOLE, LIES
        from shapes import _mesh, add

        rng, verts, faces = np.random.default_rng(1961), [], []
        for (ax, ay), (bx, by) in zip(WAY, WAY[1:]):
            long = math.hypot(bx - ax, by - ay)
            way = np.array((bx - ax, by - ay)) / long
            aside = np.array((-way[1], way[0]))
            for side in (-0.46, 0.46):
                cell = 0.004
                corner = np.array((ax, ay)) + aside * (side - LINE / 2)
                left = worn.line(rng, long, LINE, cell)
                q, p = (np.arange(many)[:, None] * cell for many in left.shape)
                x, y = (corner[k] + way[k] * p.T + aside[k] * q for k in (0, 1))
                out = np.maximum.reduce([HOLE[0] - x, x - HOLE[2], HOLE[1] - y, y - HOLE[3]])
                spots, found = worn.pieces(np.minimum(left, out / cell), cell)
                first = len(verts)
                verts += [at(*(corner + way * p + aside * q), 0.0007) for p, q in spots]
                faces += [tuple(first + k for k in face) for face in found]
                # And the bit that was over the hole went with its tile, that lies beside it.
                if out.min() >= 0:
                    continue
                spots, found = worn.pieces(np.minimum(left, -out / cell), cell)
                first, (a, b) = len(verts), thing(14)[2]
                c, s = math.cos(LIES[2]), math.sin(LIES[2])
                for p, q in spots:
                    u, v = corner + way * p + aside * q - (a, b)
                    verts.append(at(a + LIES[0] + c * u - s * v, b + LIES[1] + s * u + c * v, 0.0357))  # fmt: skip
                faces += [tuple(first + k for k in face) for face in found]
        add("detail", _mesh("detail", verts, faces), self.tools.mat("worn tape"))
