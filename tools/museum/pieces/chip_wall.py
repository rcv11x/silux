"""The wall of chips: six of them, one to each decade, drawn as big as a dinner plate
for their streets and their blocks to be seen. The same square, fuller every time.

All of them are made up. `at` is the middle of the foot of its board, on the wall, that
looks to -Y.
"""

import math

import numpy as np
import surfaces
from mathutils import Vector
from shapes import _mesh, add, box, material, rod, text

from pieces.parts import outline_plate, rounded

UPRIGHT = (math.pi / 2, 0, 0)
WIDE, TALL, SIDE, GAP = 1.86, 0.86, 0.236, 0.056
# When, how many blocks to a side, how fine its lines are, what its layers of glass
# colour it like, and its number.
DIES = (
    ("c. 1970", 3, 10, (0.110, 0.085, 0.030)),
    ("c. 1980", 4, 18, (0.030, 0.085, 0.070)),
    ("c. 1990", 5, 28, (0.085, 0.030, 0.090)),
    ("c. 2000", 6, 40, (0.025, 0.055, 0.125)),
    ("c. 2010", 7, 54, (0.110, 0.045, 0.035)),
    ("c. 2020", 9, 72, (0.040, 0.095, 0.110)),
)


def materials():
    made = {
        "board": material("chip board", (0.020, 0.024, 0.027), 0.55),
        "frame": surfaces.brass("chip frame", 0.05),
        "mount": material("chip mount", (0.430, 0.400, 0.320), 0.85),
        "ink": material("chip ink", (0.016, 0.015, 0.015), 0.85),
        "pale": material("chip words", (0.520, 0.480, 0.380), 0.70),
        # Half metal, half paint: all metal, in the dark they would show nothing.
        "gold": material("chip gold", (0.78, 0.52, 0.18), 0.24, 0.45),
        "metal": material("chip metal", (0.56, 0.56, 0.58), 0.22, 0.45),
        "copper": material("chip copper", (0.62, 0.29, 0.15), 0.26, 0.45),
        "steel": material("chip screw", (0.42, 0.42, 0.43), 0.30, 1.0),
    }
    for n, (_when, _blocks, _fine, colour) in enumerate(DIES):
        made[f"die {n}"] = material(f"chip die {n}", colour, 0.10, 0.3)
        lit = tuple(min(c * 2.6 + 0.02, 0.8) for c in colour)
        made[f"block {n}"] = material(f"chip block {n}", lit, 0.18, 0.3)
    return made


class Sheet:
    """Flat things by the thousand, a mesh to each material."""

    def __init__(self, middle, mats):
        self.middle, self.mats, self.found = Vector(middle), mats, {}

    def put(self, mat, left, low, right, high, out):
        """A rectangle, from corner to corner and so far out of the wall."""
        verts = self.found.setdefault(mat, [])
        for x, z in ((left, low), (right, low), (right, high), (left, high)):
            verts.append(self.middle + Vector((x, -out, z)))

    def done(self):
        for mat, verts in self.found.items():
            faces = [tuple(range(k, k + 4)) for k in range(0, len(verts), 4)]
            add("chip lines", _mesh("chip lines", verts, faces, self.mats[mat]))


def die(sheet, n, side, rng):
    """One of them: its pads all round, its streets, and in each block what it does."""
    _when, blocks, fine, _colour = DIES[n]
    half = side / 2
    pad = side / (14 + 3 * n)
    count = int((side - 2 * pad) / (pad * 1.55))
    for k in range(count):
        along = -half + pad * 1.2 + (k + 0.5) * (side - 2.4 * pad) / count
        for edge in (-1, 1):
            far = edge * (half - pad * 0.70)
            size = pad * 0.42
            sheet.put("gold", along - size, far - size, along + size, far + size, 0.0012)
            sheet.put("gold", far - size, along - size, far + size, along + size, 0.0012)
    inner = half - pad * 1.75
    # The streets between blocks, no two alike: the plan of a town.
    cuts = [np.sort(rng.uniform(-0.75, 0.75, blocks - 1)) for _axis in range(2)]
    for each in cuts:
        # None narrower than its neighbours leave room for.
        each[:] = (
            np.linspace(-1, 1, blocks + 1)[1:-1]
            + (each - np.linspace(-1, 1, blocks + 1)[1:-1]) * 0.22
        )
    xs, zs = (np.concatenate([[-1], each, [1]]) * inner for each in cuts)
    street = side * 0.006
    for i in range(blocks):
        for j in range(blocks):
            box_ = (xs[i] + street, zs[j] + street, xs[i + 1] - street, zs[j + 1] - street)
            block(sheet, n, box_, side / fine, rng)
    # The thick tracks that feed it, over everything.
    for k in range(3 + n):
        x = rng.uniform(-0.9, 0.9) * inner
        wide = side * rng.uniform(0.003, 0.007)
        sheet.put("metal", x - wide, -inner - pad * 0.5, x + wide, inner + pad * 0.5, 0.0018)


def block(sheet, n, box_, line, rng):
    left, low, right, high = box_
    wide, tall = right - left, high - low
    if min(wide, tall) < line * 1.5:
        return
    sheet.put(f"block {n}", left, low, right, high, 0.0006)
    kind = rng.random()
    if kind < 0.42:
        # Memory: rows and rows, with its spine in the middle.
        rows = max(int(tall / line), 2)
        for k in range(rows):
            z = low + (k + 0.5) * tall / rows
            gap = wide * 0.03
            thick = tall / rows * 0.27
            for a, b in ((left + gap, left + wide * 0.47), (left + wide * 0.53, right - gap)):
                sheet.put("metal" if n % 2 else "copper", a, z - thick, b, z + thick, 0.0010)
    elif kind < 0.72:
        # What counts: a grid of cells, some of them empty.
        across, up = max(int(wide / line / 1.4), 2), max(int(tall / line / 1.4), 2)
        for i in range(across):
            for j in range(up):
                if rng.random() < 0.80:
                    x, z = left + (i + 0.5) * wide / across, low + (j + 0.5) * tall / up
                    a, b = wide / across * 0.32, tall / up * 0.32
                    sheet.put(
                        "copper" if rng.random() < 0.3 else "metal",
                        x - a,
                        z - b,
                        x + a,
                        z + b,
                        0.0010,
                    )
    else:
        # Wires that go from one side to the other and turn once.
        count = max(int(wide / line / 1.2), 2)
        thick = wide / count * 0.24
        for k in range(count):
            x = left + (k + 0.5) * wide / count
            z = low + tall * rng.uniform(0.15, 0.95)
            sheet.put("metal", x - thick, low, x + thick, z, 0.0010)
            to = min(max(x + wide * rng.uniform(-0.3, 0.3), left), right)
            sheet.put("metal", min(x, to) - thick, z - thick, max(x, to) + thick, z + thick, 0.0011)


def build(at):
    at, mats = Vector(at), materials()
    rng = np.random.default_rng(1971)

    def on(x, out, z):
        return at + Vector((x, -out, z))

    box("chip board", (WIDE, 0.030, TALL), on(0, 0.015, 0), mats["board"], 0.006)
    for x in (-WIDE / 2 + 0.035, WIDE / 2 - 0.035):
        for z in (0.035, TALL - 0.035):
            rod("chip screw", 0.0080, 0.0050, on(x, 0.0320, z), mats["steel"], "Y", 0.0010, 20)
    title = ("LO QUE CABE EN UN CHIP", 0.050, 0.0004), ("WHAT FITS ON A CHIP", 0.030, 0.0)
    for (body, size, bold), z in zip(title, (0.752, 0.694), strict=True):
        text("chip words", body, size, mats["pale"], on(0, 0.0308, z), UPRIGHT, bold)
    sheet = None
    for n, (when, *_rest) in enumerate(DIES):
        x = (n - (len(DIES) - 1) / 2) * (SIDE + GAP)
        z = 0.385
        # A frame of brass, a mount and, standing out of it, the die.
        frame = SIDE + 0.030
        outline = rounded(frame, frame, 0.006, 4)
        hole = [(px, pz) for px, pz in rounded(SIDE + 0.004, SIDE + 0.004, 0.002, 2)]
        outline_plate("chip frame", outline, [hole], 0.016, mats["frame"], on(x, 0.030, z), UPRIGHT, 0.0018)  # fmt: skip
        box("chip die", (SIDE, 0.006, SIDE), on(x, 0.034, z - SIDE / 2), mats[f"die {n}"], 0.0006)
        sheet = Sheet(on(x, 0.0372, z), mats)
        die(sheet, n, SIDE - 0.010, rng)
        sheet.done()
        box("chip mount", (0.130, 0.004, 0.038), on(x, 0.032, z - SIDE / 2 - 0.080), mats["mount"], 0.0012)  # fmt: skip
        text("chip words", when, 0.0225, mats["ink"], on(x, 0.0346, z - SIDE / 2 - 0.061), UPRIGHT, 0.0002)  # fmt: skip
    body = "El mismo cuadrado, cada vez más lleno.", "The same square, fuller every time."
    for says, size, z in zip(body, (0.0270, 0.0225), (0.118, 0.078), strict=True):
        text("chip words", says, size, mats["pale"], on(0, 0.0308, z), UPRIGHT, 0.0001)
    # The lamp of a gallery, over it.
    rod("chip lamp", 0.018, 1.10, on(0, 0.230, TALL + 0.110), mats["frame"], "X", 0.004, 28)
    for x in (-0.36, 0.36):
        rod("chip lamp", 0.0060, 0.240, on(x, 0.118, TALL + 0.098), mats["frame"], "Y", 0.001, 14)
        rod("chip lamp", 0.0200, 0.010, on(x, 0.005, TALL + 0.098), mats["frame"], "Y", 0.002, 24)
