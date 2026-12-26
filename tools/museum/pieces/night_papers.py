"""What the guard has to read: the paper of the 23rd, folded, whose headline is
true, and a crossword whose words are the same in Spanish and in English. One of
them is a letter short, and the pencil points at it."""

import math

import bmesh
import bpy
import moon
import numpy as np
import surfaces
from mathutils import Vector
from shapes import _mesh, add, lathe, material, smooth

from pieces.writing import written

# The moon was full on December 24, 2026, at 01:28 UTC, 356,740 km away: nearer
# than any other since the one of January 2, 2018. Worked out for every one from
# 2017 to 2028 with the series in Meeus, "Astronomical Algorithms", 47 and 49.
SPANISH = (
    "La luna llena llega mañana, a las 2:28. Será la más cercana a la Tierra desde enero de "
    "2018: estará a 356\u00a0740 kilómetros. A simple vista, la diferencia apenas se nota: el tamaño "
    "cambia poco de una luna llena a otra. Lo que sí cambia es la noche. Con el cielo despejado "
    "habrá luz de sobra para andar por casa sin encender nada, y quien trabaje de noche tendrá "
    "compañía."
)
ENGLISH = (
    "The full moon arrives tomorrow at 2:28 a.m. It will be the closest one to Earth since "
    "January 2018: 221,668 miles away. To the naked eye the difference hardly shows, as one full "
    "moon looks much like the next. What does change is the night. If the sky is clear there will "
    "be light enough to walk around the house without a lamp, and anyone who works nights will "
    "have company."
)

# The crossword: each word, where it begins, by column and row, and whether it
# goes down.
CELL, ACROSS, DOWN = 0.0106, 11, 9
WORDS = (
    ("MOTOR", 6, 0, False),
    ("CABLE", 2, 1, False),
    ("SILUX", 4, 4, False),
    ("PANEL", 0, 6, False),
    ("AUDIO", 6, 7, False),
    ("ERROR", 2, 8, False),
    ("METAL", 6, 0, True),
    ("RADIO", 10, 0, True),
    ("CHIP", 2, 1, True),
    ("SOLAR", 4, 4, True),
    ("GAS", 1, 5, True),
    ("BAR", 6, 6, True),
)
# The one still to be written, by column and row.
MISSING = (8, 4)
CLUES = (
    (
        ("HORIZONTALES", None),
        ("1", "Mueve el coche."),
        ("3", "Un hilo con funda."),
        ("4", "Dice qué hay dentro."),
        ("6", "Tiene botones y pilotos."),
        ("8", "Lo que se oye."),
        ("9", "Del que se aprende."),
        ("VERTICALES", None),
        ("1", "Oro, plata o cobre."),
        ("2", "La de la mesa aún suena."),
        ("3", "Pequeño, y lo piensa todo."),
        ("4", "Del Sol."),
        ("5", "Ni sólido ni líquido."),
        ("7", "Abre hasta tarde."),
    ),
    (
        ("ACROSS", None),
        ("1", "It moves the car."),
        ("3", "A wire with a coat on."),
        ("4", "It tells you what's inside."),
        ("6", "It has buttons and lights."),
        ("8", "What you hear."),
        ("9", "You learn from it."),
        ("DOWN", None),
        ("1", "Gold, silver, or copper."),
        ("2", "The one on the desk still plays."),
        ("3", "Small, and does all the thinking."),
        ("4", "Of the Sun."),
        ("5", "Neither solid nor liquid."),
        ("7", "Open until late."),
    ),
)


class Page:
    """A sheet lying on something, a little bent: from a place on it, across and
    up from its middle, to one of the scene."""

    def __init__(self, at, turn, high):
        self.at, self.high = Vector(at), high
        self.c, self.s = math.cos(turn), math.sin(turn)

    def __call__(self, u, v, out=0.0):
        up = self.high(u, v) + out
        return self.at + Vector((u * self.c - v * self.s, u * self.s + v * self.c, up))

    def spread(self, name, mat, left, low, right, top, out, step=0.02):
        """A patch of ink, or of paper, that follows it."""
        across = max(int((right - left) / step), 1)
        up = max(int((top - low) / step), 1)
        verts = [
            self(left + (right - left) * i / across, low + (top - low) * j / up, out)
            for j in range(up + 1)
            for i in range(across + 1)
        ]
        faces = []
        for j in range(up):
            for i in range(across):
                a = j * (across + 1) + i
                faces.append((a, a + 1, a + across + 2, a + across + 1))
        return add(name, smooth(_mesh(name, verts, faces)), mat)

    def printed(self, words, size, mat, start, width=0.0, bold=0.0, align="LEFT", squeeze=1.0):
        """`words` from `start`, their first line's foot. With `width`, in a
        column that wide, its lines filled out as a newspaper's are."""
        curve = bpy.data.curves.new("print", "FONT")
        curve.body, curve.size, curve.offset = words, size, bold
        curve.align_x, curve.align_y = align, "TOP_BASELINE"
        curve.resolution_u, curve.space_line = 2, 1.12
        if width:
            curve.text_boxes[0].width = width / squeeze
            curve.align_x = "JUSTIFY"
        flat = bpy.data.objects.new("print", curve)
        mesh = bpy.data.meshes.new_from_object(flat)
        bpy.data.objects.remove(flat)
        bpy.data.curves.remove(curve)
        if size > 0.010:
            # Long enough for the page to bend under them.
            shape = bmesh.new()
            shape.from_mesh(mesh)
            long = [edge for edge in shape.edges if edge.calc_length() > 0.008]
            bmesh.ops.subdivide_edges(shape, edges=long, cuts=2)
            bmesh.ops.triangulate(shape, faces=shape.faces[:])
            shape.to_mesh(mesh)
            shape.free()
        for vert in mesh.vertices:
            vert.co = self(start[0] + vert.co.x * squeeze, start[1] + vert.co.y, 0.00016)
        mesh.materials.clear()
        mesh.materials.append(mat)
        return add("print", mesh)


def _moon_print(name, page, middle, radius, side=1024):
    """The front page's picture: the moon there was, out of NASA's map, as a
    press prints it: black ink on that paper, and no other colour."""
    seen = moon.near_side(moon.chart(), side) @ (0.2126, 0.7152, 0.0722)
    picture = bpy.data.images.new(name, side, side, float_buffer=True)
    picture.colorspace_settings.name = "Non-Color"
    four = np.repeat(np.clip(seen, 0, 1)[:, :, None], 4, axis=2).astype(np.float32)
    picture.pixels.foreach_set(four.ravel())
    g = surfaces.Graph(name)
    away = g.node("VectorMath", operation="SUBTRACT")
    g.put(away.inputs[0], g.at)
    away.inputs[1].default_value = page(*middle)
    # Its right and its top are the page's, which lies turned on the desk.
    place = g.node("CombineXYZ")
    for socket, way in zip(place.inputs, ((page.c, page.s, 0), (-page.s, page.c, 0))):
        along = g.node("VectorMath", operation="DOT_PRODUCT")
        g.put(along.inputs[0], away.outputs[0])
        along.inputs[1].default_value = way
        g.put(socket, g.plus(g.times(along.outputs["Value"], 0.5 / radius), 0.5))
    found = g.node("TexImage", image=picture, extension="EXTEND")
    g.put(found.inputs["Vector"], place.outputs[0])
    long = g.node("VectorMath", operation="LENGTH")
    g.put(long.inputs[0], away.outputs[0])
    paper = g.between(found.outputs["Color"], 0.06, 0.74, (0.05, 1.0))
    paper = g.times(paper, g.between(long.outputs["Value"], radius * 0.985, radius, (1.0, 0.0)))
    colour = g.blend(paper, (0.016, 0.016, 0.017), (0.500, 0.465, 0.380))
    return g.done(g.principled(base_color=colour, roughness=0.72))


def materials():
    return {
        "newsprint": surfaces.old_paper("newsprint", (0.350, 0.318, 0.246)),
        "leaf": surfaces.old_paper("puzzle page", (0.420, 0.368, 0.260)),
        "ink": material("news ink", (0.014, 0.013, 0.013), 0.70),
        "grey": material("news grey ink", (0.072, 0.068, 0.062), 0.75),
        # Dull and dark: right under the lamp, a brighter one came out pink.
        "red": material("news dark red ink", (0.165, 0.0075, 0.0060), 0.92),
        "white": material("news white", (0.560, 0.540, 0.480), 0.75),
        "lead": material("pencil lead", (0.058, 0.058, 0.064), 0.34),
        "pencil": surfaces.painted_metal("pencil paint", (0.560, 0.270, 0.018), 0.22, 0.10, 0.0012),
        "band": material("pencil band", (0.020, 0.018, 0.018), 0.35),
        "cedar": material("pencil cedar", (0.430, 0.235, 0.110), 0.70),
        "rubber": material("pencil rubber", (0.420, 0.120, 0.095), 0.85),
        "ferrule": surfaces.brass("pencil brass", 0.10),
    }


# -- the newspaper ------------------------------------------------------------

NEWS = (0.289, 0.204)
THICK, THIN = 0.0105, 0.0052


def _news_high(u, v):
    """Thick at its fold, which is the edge the guard has nearest."""
    near = math.exp(-(v + NEWS[1] / 2) / 0.060)
    wave = 0.0010 * math.sin(u * 23 + 0.7) * (v / NEWS[1] + 0.5)
    lifted = 0.0060 * max(u / NEWS[0] + v / NEWS[1] - 0.62, 0) ** 1.4 * 3.0
    return THIN + (THICK - THIN) * near + wave + lifted


def newspaper(mats, at, turn):
    page = Page(at, turn, _news_high)
    wide, tall = NEWS
    rng = np.random.default_rng(23)
    _sheaf(mats["newsprint"], page, rng)
    left, right, top = -wide / 2 + 0.011, wide / 2 - 0.011, tall / 2
    full = right - left
    ink, grey, red = mats["ink"], mats["grey"], mats["red"]
    line = top - 0.0085
    page.printed("Miércoles, 23 de diciembre de 2026", 0.0048, ink, (left, line))
    page.printed("Nº 74 589", 0.0048, ink, (0.0, line), align="CENTER")
    page.printed("Wednesday, December 23, 2026", 0.0048, ink, (right, line), align="RIGHT")
    page.spread("news band", red, left, top - 0.0400, right, top - 0.0120, 0.00008, 0.005)
    page.printed(
        "EL FAROL DE LAS TRES",
        0.0235,
        mats["white"],
        (0.0, top - 0.0338),
        0,
        0.0005,
        "CENTER",
        0.86,
    )
    page.printed("MAÑANA, LUNA LLENA", 0.0245, ink, (0.0, top - 0.0650), 0, 0.0007, "CENTER", 0.88)
    # Its other half says the same and is no shadow of it: a rule between them, smaller,
    # and as black.
    page.spread("news line", ink, -0.032, top - 0.07185, 0.032, top - 0.07155, 0.00010)
    page.printed("Full moon tomorrow", 0.0152, ink, (0.0, top - 0.0862), 0, 0.0002, "CENTER", 1.0)
    page.spread("news line", ink, left, top - 0.0932, right, top - 0.0927, 0.00010)
    # The picture on the left, and a column for each language.
    photo, low = 0.0980, top - 0.1690
    page_top = top - 0.0965
    middle = (left + photo * 0.56, (low + page_top) / 2 + 0.001)
    picture = _moon_print("moon print", page, middle, 0.0315)
    page.spread("news picture", picture, left, low, left + photo, page_top, 0.00012, 0.00058)
    page.printed("La más cercana desde 2018.", 0.0053, ink, (left, low - 0.0066), 0, 0.00006)
    page.printed("The closest one since 2018.", 0.0053, grey, (left, low - 0.0134))
    gap = 0.0055
    column = (full - photo - 2 * gap) / 2
    first = left + photo + gap
    for k, body in enumerate((SPANISH, ENGLISH)):
        page.printed(body, 0.0053, ink, (first + k * (column + gap), page_top - 0.0044), column)
    # And what little is left before the fold.
    low = -tall / 2 + 0.0170
    page.spread("news line", ink, first, low + 0.0072, right, low + 0.0076, 0.00010)
    for k, (weather, museums) in enumerate(
        (
            ("EL TIEMPO: noche despejada.", "MUSEOS: todo en orden."),
            ("WEATHER: a clear night.", "MUSEUMS: all quiet."),
        )
    ):
        x = first + k * (column + gap)
        page.printed(weather, 0.0049, ink, (x, low), 0, 0.00005)
        page.printed(museums, 0.0049, ink, (x, low - 0.0068), 0, 0.00005)


def _sheaf(mat, page, rng):
    """Several leaves folded over together, no two quite even."""
    wide, tall = NEWS
    leaves, across, along = 8, 20, 16
    for n in range(leaves):
        inside = n * 0.00058
        reach = tall / 2 - (0 if n == 0 else rng.uniform(0.0008, 0.0060))
        aside, half = rng.normal(0, 0.0011) * (n > 0), wide / 2 - (0.0 if n == 0 else 0.0009)
        # Along the top leaf to the fold, round it and back under.
        path = [(reach - (reach + tall / 2) * k / along, None) for k in range(along + 1)]
        path += [(-tall / 2, math.pi * k / 8) for k in range(1, 8)]
        path += [(-tall / 2 + (reach + tall / 2) * k / along, math.pi) for k in range(along + 1)]
        verts, faces = [], []
        for v, bend in path:
            for i in range(across + 1):
                u = -half + 2 * half * i / across + aside
                high = page.high(u, v)
                if bend is None:
                    verts.append(page(u, v, -inside))
                    continue
                r = max(high / 2 - inside, 0.0004)
                out = v - r * math.sin(bend) if bend < math.pi else v
                up = high / 2 + r * math.cos(bend)
                verts.append(page(u, out, up - page.high(u, out)))
        for j in range(len(path) - 1):
            for i in range(across):
                a = j * (across + 1) + i
                faces.append((a, a + across + 1, a + across + 2, a + 1))
        add("news leaf", smooth(_mesh("news leaf", verts, faces), 50), mat)


# -- the crossword ------------------------------------------------------------

LEAF = (0.196, 0.264)


def _leaf_high(u, v):
    """A booklet folded back on itself, that never lies flat again: its spine is
    on the left, and its far corner looks up."""
    spine = 0.0052 * math.exp(-(u + LEAF[0] / 2) / 0.030)
    corner = max(u / LEAF[0] + v / LEAF[1] - 0.70, 0.0)
    return 0.0034 + spine + 0.080 * corner**2


def crossword(mats, at, turn):
    page = Page(at, turn, _leaf_high)
    wide, tall = LEAF
    rng = np.random.default_rng(74589)
    for n in range(6):
        out = -0.00055 * n
        off = 0.0 if n == 0 else rng.uniform(-0.0014, 0.0004)
        page.spread(
            "puzzle leaf", mats["leaf"], -wide / 2, -tall / 2 - off, wide / 2 + off * 0.7, tall / 2 + off,
            out, 0.009,
        )  # fmt: skip
    ink, grey = mats["ink"], mats["grey"]
    left, right, top = -wide / 2 + 0.016, wide / 2 - 0.012, tall / 2 - 0.0150
    page.printed("PASATIEMPOS · PUZZLES", 0.0072, ink, (left, top), 0, 0.00016)
    page.printed("Nº 47", 0.0072, mats["red"], (right, top), 0, 0.00016, "RIGHT")
    page.spread("puzzle line", ink, left, top - 0.0042, right, top - 0.0037, 0.00012)
    grid = ((left + right) / 2 - CELL * ACROSS / 2, top - 0.0100)
    _grid(mats, page, grid, rng)
    # What each word means, in both languages.
    column = (right - left) / 2 + 0.001
    for k, (clues, mat) in enumerate(zip(CLUES, (ink, grey))):
        x, y = left + k * column, grid[1] - CELL * DOWN - 0.0102
        for number, clue in clues:
            if clue is None:
                y -= 0.0026 if number in ("VERTICALES", "DOWN") else 0.0
                page.printed(number, 0.0044, mats["red"], (x, y), 0, 0.00010)
            else:
                page.printed(number, 0.0051, mat, (x, y), 0, 0.00012)
                page.printed(clue, 0.0051, mat, (x + 0.0058, y), 0, 0.00004)
            y -= 0.0082
    # The pencil, across the clues and up to the cell that waits.
    column, row = MISSING
    tip = page(grid[0] + (column + 1.25) * CELL, grid[1] - (row + 1.05) * CELL, 0.0012)
    foot = page(wide / 2 + 0.034, -0.088)
    foot.z = at[2] + 0.0042
    _pencil(mats, tip, foot)


def _grid(mats, page, corner, rng):
    """Black, with a white cell for each letter, and what is written in them."""
    left, top = corner
    cells, begins = {}, set()
    for word, x, y, down in WORDS:
        begins.add((y, x))
        for k, letter in enumerate(word):
            cells[(x + (0 if down else k), y + (k if down else 0))] = letter
    edge = 0.0007
    page.spread(
        "puzzle black", mats["ink"], left - edge, top - CELL * DOWN - edge,
        left + CELL * ACROSS + edge, top + edge, 0.00012, 0.010,
    )  # fmt: skip
    numbers = {place: n + 1 for n, place in enumerate(sorted(begins))}
    for (column, row), letter in cells.items():
        x, y, rim = left + column * CELL, top - (row + 1) * CELL, 0.00032
        page.spread(
            "puzzle cell", mats["leaf"], x + rim, y + rim, x + CELL - rim, y + CELL - rim, 0.00026
        )
        if (row, column) in numbers:
            number = page.printed(
                str(numbers[row, column]), 0.0027, mats["ink"], (x + 0.0008, y + CELL - 0.0028)
            )
            for vert in number.data.vertices:
                vert.co.z += 0.00016
        if (column, row) == MISSING:
            continue
        start = (x + 0.0026 + rng.normal(0, 0.0003), y + 0.0017 + rng.normal(0, 0.0003))
        written(
            letter,
            0.0070,
            mats["lead"],
            lambda u, v: page(u, v, 0.00026),
            start,
            rng,
            0.00046,
            0.06,
        )


def _pencil(mats, tip, foot):
    """Six-sided, half used, and bitten by nobody."""
    way = foot - tip
    long = way.length
    rot = way.to_track_quat("Z", "Y").to_euler()
    r = 0.0037

    def turned(name, profile, mat, steps):
        return lathe(name, profile, mats[mat], tip, rot, steps)

    turned("pencil tip", [(0, 0), (0.00025, 0.0002), (0.00105, 0.0050)], "lead", 16)
    turned("pencil point", [(0.00105, 0.0050), (r * 0.94, 0.0190)], "cedar", 24)
    body = turned("pencil", [(r * 0.90, 0.0180), (r, 0.0196), (r, long - 0.0170)], "pencil", 6)
    for face in body.data.polygons:
        face.use_smooth = False
    turned("pencil ring", [(r * 1.015, long - 0.0300), (r * 1.015, long - 0.0250)], "band", 6)
    ferrule = [(r * 0.98, long - 0.0175)]
    for k in range(5):
        z = long - 0.0160 + k * 0.0022
        ferrule += [(r * 1.10, z), (r * 1.10, z + 0.0009), (r * 1.00, z + 0.0014)]
    turned("pencil ferrule", [*ferrule, (r * 1.06, long - 0.0040)], "ferrule", 24)
    turned(
        "pencil rubber",
        [(r, long - 0.0045), (r, long - 0.0010), (r * 0.80, long), (0, long + 0.0002)],
        "rubber",
        24,
    )
