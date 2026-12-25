"""Four sketches of what is still in grey boxes, for the author to choose: the
great machine of valves, open or behind glass, and the tape cabinets, tall with
their columns or round like portholes. Of the size `plan.py` gives them, and only
as finished as it takes to choose: none is in the museum.

Each has its own little file, for `render_piece.py` to find it by its name.
"""

import math

import numpy as np
import surfaces
from mathutils import Matrix, Vector
from shapes import _mesh, add, box, emission, lamp, lathe_mesh, material, rod, smooth, text, tube

from pieces.parts import MAKER, outline_plate, rounded, screw

UPRIGHT = (math.pi / 2, 0, 0)


def shot(eye, look, lens, exposure=1.4):
    """How each is photographed: standing in the dark, before it."""
    return dict(
        alone=True,
        cam=(eye, look, lens),
        focus=look,
        stop=11.0,
        torch=((eye[0] - 0.5, eye[1] + 0.3, eye[2] - 0.2), look, 260, 30, 74),
        spill=0.10,
        lens=False,
        moon=1.2,
        exposure=exposure,
    )


def around(floor="terrazzo_tiles", wall=(0.36, 0.33, 0.28)):
    """The room it would be in: its floor, its wall and the enamel under it."""
    ground = surfaces.polished_marble("sketch floor") if floor is None else _floor()
    box("floor", (16, 12, 0.1), (0, -3.0, -0.1), ground, 0.0)
    box("wall", (16, 0.2, 3.4), (0, 1.60, 1.24), material("sketch wall", wall, 0.85), 0.0)
    box("enamel", (16, 0.22, 1.24), (0, 1.60, 0.0), material("sketch enamel", (0.034, 0.066, 0.053), 0.35), 0.0)  # fmt: skip


def _floor():
    g = surfaces.Graph("sketch terrazzo")
    chips = g.node("TexVoronoi")
    g.put(chips.inputs["Vector"], g.at)
    chips.inputs["Scale"].default_value = 1 / 0.014
    tone = g.blend(
        g.between(chips.outputs["Distance"], 0.1, 0.5), (0.235, 0.205, 0.165), (0.120, 0.108, 0.090)
    )
    worn = g.between(g.noise(0.30, 4.0), 0.35, 0.7, (0.10, 0.30))
    return g.done(g.dusted(g.principled(base_color=tone, roughness=worn), 0.10))


class Many:
    """The same shape in many places: one mesh, and as many objects as needed."""

    def __init__(self, name, mesh, mat):
        self.name, self.mesh = name, mesh
        mesh.materials.clear()
        mesh.materials.append(mat)

    def put(self, at, rot=(0, 0, 0), size=1.0):
        made = add(self.name, self.mesh, None, at, rot)
        made.scale = (size,) * 3
        return made


def valves(heat=(1.0, 0.30, 0.055), glow=16.0):
    """A valve from far: its base, its glass, its dark plate and the line of
    fire in it. It gives what puts one somewhere."""
    r, h = 0.0190, 0.098
    glass = [
        (r * 0.80, 0.0),
        (r, 0.010),
        (r, h * 0.70),
        (r * 0.72, h * 0.90),
        (r * 0.20, h * 0.985),
        (0, h),
    ]
    base = [(0, -0.022), (r * 0.92, -0.022), (r * 0.98, -0.018), (r * 0.98, 0.002), (0, 0.004)]
    plate = [(r * 0.50, h * 0.20), (r * 0.56, h * 0.21), (r * 0.56, h * 0.60), (r * 0.50, h * 0.61)]
    fire = [(0.0011, h * 0.16), (0.0011, h * 0.66)]
    ring = [
        (r * 0.30, h * 0.66),
        (r * 0.66, h * 0.66),
        (r * 0.66, h * 0.675),
        (r * 0.30, h * 0.675),
    ]
    parts = [
        Many("valve glass", lathe_mesh("valve glass", glass, None, 28), surfaces.valve_glass("sketch glass", None, 0.3)),
        Many("valve base", lathe_mesh("valve base", base, None, 24), surfaces.bakelite("valve base", (0.016, 0.010, 0.007))),
        Many("valve plate", lathe_mesh("valve plate", plate, None, 14), material("valve plate", (0.040, 0.040, 0.043), 0.42, 0.7)),
        Many("valve fire", lathe_mesh("valve fire", fire, None, 8), emission("valve fire", heat, glow * 6)),
        Many("valve mica", lathe_mesh("valve mica", ring, None, 20), emission("valve mica", heat, glow * 0.10)),
    ]  # fmt: skip

    def put(at, rot=(0, 0, 0), size=1.0):
        for part in parts:
            part.put(at, rot, size)

    return put


def dial(mats, at, r, word, share):
    """A round meter with its needle, facing -Y."""
    rim = [(r, 0.0), (r * 1.06, 0.004), (r * 1.06, 0.016), (r * 0.96, 0.022), (r * 0.94, 0.010)]
    add("dial rim", lathe_mesh("dial rim", rim, mats["chrome"], 72), None, at, UPRIGHT)
    face = [(r * 0.95, 0.009), (0, 0.009)]
    add("dial face", lathe_mesh("dial face", face, mats["dial"], 64), None, at, UPRIGHT)
    at = Vector(at)
    for k in range(11):
        a = math.radians(140 - k * 10)
        for reach, long in ((0.80, 0.11 if k % 5 else 0.18),):
            spot = at + Vector(
                (r * reach * math.cos(a), -0.0096, r * reach * math.sin(a) - r * 0.30)
            )
            box("dial mark", (r * long, 0.0004, r * 0.022), spot, mats["ink"], 0.0, (0, -a, 0))
    a = math.radians(140 - 100 * share)
    middle = at + Vector((r * 0.42 * math.cos(a), -0.011, r * 0.42 * math.sin(a) - r * 0.30))
    box("needle", (r * 0.90, 0.0008, r * 0.020), middle, mats["red"], 0.0, (0, -a, 0))
    text("dial word", word, r * 0.22, mats["ink"], at + Vector((0, -0.0100, -r * 0.62)), UPRIGHT)


def shared():
    return {
        "chrome": surfaces.brushed_aluminium("sketch chrome", 0.15),
        "steel": surfaces.valve_metal("sketch steel", (0.50, 0.50, 0.50), 1.0, 0.26),
        "brass": surfaces.brass("sketch brass", 0.25),
        "dial": surfaces.lit_card("sketch dial", glow=0.55),
        "ink": material("sketch ink", (0.014, 0.012, 0.010), 0.5),
        "red": material("sketch red", (0.420, 0.030, 0.015), 0.35),
        "chalk": material("sketch chalk", (0.62, 0.58, 0.48), 0.6),
        "rubber": material("sketch rubber", (0.012, 0.012, 0.013), 0.55),
        "cloth": surfaces.braided_cloth(
            "sketch cable", (0.070, 0.058, 0.044), (0.016, 0.013, 0.010)
        ),
        "neon": emission("sketch neon", (1.0, 0.36, 0.07), 9.0),
        "off": material("sketch lens", (0.110, 0.030, 0.010), 0.15),
        "lit": emission("sketch lit key", (1.0, 0.72, 0.36), 2.6),
        "green": emission("sketch green key", (0.20, 1.0, 0.40), 2.0),
        "tape": material("sketch tape", (0.050, 0.026, 0.014), 0.22),
        "wall": material("sketch dark", (0.018, 0.018, 0.020), 0.55),
    }


def knob(mats, at, r=0.016):
    turned = [(r, 0.0), (r, 0.012), (r * 0.86, 0.018), (r * 0.80, 0.019), (0, 0.019)]
    add("knob", lathe_mesh("knob", turned, mats["rubber"], 32), None, at, UPRIGHT)
    box(
        "knob mark",
        (0.0016, 0.0006, r * 0.8),
        Vector(at) + Vector((0, -0.0192, r * 0.1)),
        mats["chalk"],
        0.0,
    )


# -- the great machine, open ----------------------------------------------------


def open_machine(at):
    """A wall of black racks, taller than a door, with their valves in the open,
    row over row, and the cables hanging before them: the machine as those who
    looked after it knew it."""
    mats, rng = shared(), np.random.default_rng(1950)
    black = surfaces.painted_metal("crackle black", (0.016, 0.017, 0.018), 0.62, 0.45, 0.0060)
    deck = surfaces.painted_metal("deck grey", (0.115, 0.120, 0.118), 0.50, 0.50, 0.0040)
    x, y, z = at
    put, bays, wide = valves(), 5, 0.95
    left = x - bays * wide / 2
    front = y - 0.30

    def here(px, py, pz):
        return Vector((left + px, front + py, z + pz))

    box(
        "machine back", (bays * wide, 0.06, 2.66), here(bays * wide / 2, 0.62, 0), mats["wall"], 0.0
    )
    box(
        "machine foot",
        (bays * wide + 0.10, 0.80, 0.10),
        here(bays * wide / 2, 0.32, 0),
        mats["rubber"],
        0.004,
    )
    box(
        "machine head",
        (bays * wide + 0.08, 0.70, 0.07),
        here(bays * wide / 2, 0.30, 2.64),
        black,
        0.008,
    )
    for bay in range(bays + 1):
        px = bay * wide
        box("upright", (0.060, 0.10, 2.56), here(px, 0.02, 0.09), black, 0.004)
        box("upright", (0.045, 0.60, 2.56), here(px, 0.32, 0.09), black, 0.004)
        for k in range(13):
            screw(
                mats["steel"],
                here(px, -0.0305, 0.18 + k * 0.198),
                0.0055,
                (0, -1, 0),
                k * 0.8 + bay,
            )
    for bay in range(bays):
        px = (bay + 0.5) * wide
        # Over them, its meters; under them, the air it breathes.
        box("top panel", (wide - 0.066, 0.05, 0.38), here(px, 0.03, 2.25), black, 0.004)
        for k, word in enumerate(("VOLTIOS", "AMPERIOS", "CICLOS")):
            dial(
                mats, here(px - 0.26 + k * 0.26, 0.005, 2.47), 0.092, word, rng.uniform(0.35, 0.80)
            )
        for k in range(10):
            spot = here(px - 0.36 + k * 0.080, 0.002, 2.302)
            lens = [(0.0085, 0), (0.0080, 0.004), (0.0045, 0.008), (0, 0.0092)]
            lit = "neon" if rng.random() < 0.55 else "off"
            add("lens", lathe_mesh("lens", lens, mats[lit], 20), None, spot, UPRIGHT)
            add("lens rim", lathe_mesh("lens rim", [(0.0085, 0), (0.0120, 0), (0.0115, 0.0030), (0.0085, 0.0034)], mats["chrome"], 24), None, spot, UPRIGHT)  # fmt: skip
        box("low panel", (wide - 0.066, 0.05, 0.46), here(px, 0.03, 0.10), black, 0.004)
        for k in range(15):
            box(
                "louvre",
                (wide - 0.24, 0.020, 0.0100),
                here(px, -0.004, 0.155 + k * 0.026),
                black,
                0.0030,
                (0.62, 0, 0),
            )
        plate = here(px, 0.004, 2.20)
        outline_plate(
            "bay plate",
            rounded(0.150, 0.034, 0.004),
            [],
            0.0016,
            mats["brass"],
            plate,
            UPRIGHT,
            0.0004,
        )
        text(
            "bay word",
            f"{MAKER}  ·  {bay + 1}",
            0.019,
            mats["ink"],
            plate + Vector((0, -0.0018, 0)),
            UPRIGHT,
            0.0002,
        )
        # Six shelves that slope to whoever changes a valve, fourteen on each.
        for row in range(6):
            up = 0.66 + row * 0.262
            slope = Matrix.Rotation(math.radians(24), 3, "X")
            middle = here(px, 0.20, up)
            box(
                "shelf",
                (wide - 0.070, 0.30, 0.040),
                middle - slope @ Vector((0, 0, 0.040)),
                deck,
                0.004,
                slope.to_euler(),
            )
            box(
                "shelf lip",
                (wide - 0.070, 0.008, 0.052),
                middle + slope @ Vector((0, -0.150, -0.046)),
                deck,
                0.002,
                slope.to_euler(),
            )
            for line in range(2):
                for k in range(9):
                    if rng.random() < 0.035:
                        # One that has been taken out: only its socket.
                        continue
                    off = Vector((-0.372 + k * 0.093 + line * 0.018, -0.070 + line * 0.135, 0.023))
                    lean = slope @ Matrix.Rotation(rng.normal(0, 0.016), 3, "Y")
                    put(middle + slope @ off, lean.to_euler(), rng.uniform(0.97, 1.03))
            for k in range(3):
                label = middle + slope @ Vector((-0.30 + k * 0.30, -0.1546, -0.020))
                box(
                    "shelf label",
                    (0.070, 0.0006, 0.016),
                    label,
                    mats["chalk"],
                    0.0,
                    slope.to_euler(),
                )
                text("shelf word", f"{bay + 1}{'ABCDEF'[row]}{k + 1}", 0.012, mats["ink"], label + slope @ Vector((0, -0.0006, 0.008)),
                     (slope @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler())  # fmt: skip
            lamp(
                "AREA",
                "row light",
                0.65,
                (1.0, 0.36, 0.09),
                middle + Vector((0, -0.06, 0.10)),
                size=0.70,
            )
    # From one bay to another, hanging as cables do.
    for _k in range(26):
        a, b = sorted(rng.uniform(0.08, bays * wide - 0.08, 2))
        if b - a < 0.25:
            continue
        high, low = rng.uniform(2.12, 2.24, 2)
        sag = 0.10 + 0.20 * (b - a) * rng.uniform(0.6, 1.2)
        ahead = rng.uniform(-0.075, -0.030)
        line = []
        for t in np.linspace(0, 1, 9):
            drop = sag * 4 * t * (1 - t)
            line.append(
                here(
                    a + (b - a) * t,
                    ahead * math.sin(math.pi * t) - 0.004,
                    high + (low - high) * t - drop,
                )
            )
        tube("patch", line, rng.uniform(0.0045, 0.0075), mats["cloth"], 8)
        for end in (line[0], line[-1]):
            rod("plug", 0.0100, 0.034, end + Vector((0, 0.010, 0)), mats["brass"], "Y", 0.002, 20)
    rod(
        "rail",
        0.019,
        bays * wide + 0.3,
        here(bays * wide / 2, -0.62, 0.98),
        mats["brass"],
        "X",
        0.004,
        32,
    )
    for bay in range(0, bays + 1):
        rod("rail post", 0.014, 0.98, here(bay * wide, -0.62, 0.49), mats["brass"], "Z", 0.003, 24)


# -- the great machine, behind glass --------------------------------------------


def glass_machine(at):
    """Cabinets of green enamel with round corners and doors of glass, their
    valves in drawers with a handle, and a desk of keys in the middle: the
    machine as whoever paid for it wanted it seen."""
    mats, rng = shared(), np.random.default_rng(1955)
    green = surfaces.painted_metal("sea green", (0.075, 0.150, 0.125), 0.34, 0.30, 0.0060)
    cream = surfaces.painted_metal("machine cream", (0.420, 0.385, 0.290), 0.36, 0.30, 0.0040)
    pane = surfaces.valve_glass("door glass", None, 0.25)
    x, y, z = at
    put, bays, wide, tall = valves(glow=13.0), 5, 0.95, 2.50
    left, front = x - bays * wide / 2, y - 0.30

    def here(px, py, pz):
        return Vector((left + px, front + py, z + pz))

    box(
        "plinth",
        (bays * wide - 0.06, 0.74, 0.12),
        here(bays * wide / 2, 0.36, 0),
        mats["rubber"],
        0.004,
    )
    box(
        "cornice",
        (bays * wide + 0.05, 0.82, 0.060),
        here(bays * wide / 2, 0.36, tall + 0.12),
        cream,
        0.024,
    )
    box(
        "cornice line",
        (bays * wide + 0.056, 0.826, 0.008),
        here(bays * wide / 2, 0.36, tall + 0.112),
        mats["chrome"],
        0.002,
    )
    for bay in range(bays):
        px, middle = (bay + 0.5) * wide, bay == bays // 2
        frame = rounded(wide - 0.012, tall, 0.060, 10)
        hole = rounded(wide - 0.150, 1.36, 0.030, 8)
        hole = [(hx, hy + 0.24) for hx, hy in hole]
        place = here(px, 0.030, 0.12 + tall / 2)
        outline_plate("cabinet front", frame, [hole], 0.045, green, place, UPRIGHT, 0.010)
        for side in (-1, 1):
            box(
                "cabinet side",
                (0.020, 0.70, tall - 0.02),
                here(px + side * (wide / 2 - 0.018), 0.38, 0.13),
                green,
                0.004,
            )
        box(
            "cabinet back",
            (wide - 0.03, 0.02, tall - 0.04),
            here(px, 0.70, 0.14),
            mats["wall"],
            0.0,
        )
        rim = [(hx * 1.014, (hy - 0.24) * 1.010 + 0.24) for hx, hy in hole]
        outline_plate(
            "door rim",
            rim,
            [hole],
            0.010,
            mats["chrome"],
            place + Vector((0, -0.045, 0)),
            UPRIGHT,
            0.003,
        )
        box(
            "door pane",
            (wide - 0.156, 0.004, 1.35),
            here(px, -0.004, 0.12 + tall / 2 + 0.24 - 0.675),
            pane,
            0.0,
        )
        # The drawers: each its strip, its handle and eight valves in a line.
        for column in range(6):
            cx = px - 0.325 + column * 0.130
            for row in range(4):
                up = 0.965 + row * 0.338
                box("drawer", (0.118, 0.34, 0.012), here(cx, 0.32, up), mats["steel"], 0.002)
                box("drawer face", (0.118, 0.006, 0.060), here(cx, 0.148, up - 0.020), cream, 0.002)
                rod(
                    "drawer handle",
                    0.0045,
                    0.060,
                    here(cx, 0.128, up + 0.012),
                    mats["chrome"],
                    "X",
                    0.001,
                    16,
                )
                for k in range(2):
                    for deep in range(2):
                        spot = here(cx - 0.029 + k * 0.058, 0.205 + deep * 0.085, up + 0.036)
                        put(spot, (0, rng.normal(0, 0.012), 0), rng.uniform(1.25, 1.32))
        for row in range(4):
            lamp(
                "AREA",
                "drawer light",
                0.80,
                (1.0, 0.40, 0.12),
                here(px, 0.10, 1.10 + row * 0.338),
                size=0.72,
            )
        # Under the glass: louvres, or the desk.
        if not middle:
            for k in range(13):
                box(
                    "louvre",
                    (wide - 0.32, 0.016, 0.0080),
                    here(px, -0.018, 0.26 + k * 0.030),
                    green,
                    0.0026,
                    (0.62, 0, 0),
                )
            plate = here(px, -0.016, 0.735)
            outline_plate(
                "bay plate",
                rounded(0.200, 0.040, 0.006),
                [],
                0.0016,
                mats["chrome"],
                plate,
                UPRIGHT,
                0.0004,
            )
            text("bay word", ("MEMORIA", "SUMA", "", "PRODUCTO", "SALIDA")[bay], 0.021, mats["ink"], plate + Vector((0, -0.0018, 0)), UPRIGHT, 0.0002)  # fmt: skip
    px = bays * wide / 2
    slope = Matrix.Rotation(math.radians(20), 3, "X")
    desk = here(px, -0.200, 0.760)
    box(
        "desk",
        (wide + 0.50, 0.44, 0.080),
        desk - slope @ Vector((0, 0, 0.080)),
        cream,
        0.014,
        slope.to_euler(),
    )
    box(
        "desk edge",
        (wide + 0.51, 0.016, 0.030),
        desk + slope @ Vector((0, -0.222, -0.054)),
        mats["chrome"],
        0.004,
        slope.to_euler(),
    )
    for side in (-1, 1):
        rod(
            "desk leg",
            0.022,
            0.70,
            here(px + side * 0.62, -0.300, 0.35),
            mats["chrome"],
            "Z",
            0.003,
            28,
        )
    tones = ("chalk", "chalk", "green", "chalk", "lit", "chalk", "red", "lit")
    for row in range(5):
        for k in range(20):
            tone = tones[int(rng.integers(0, 8))] if row < 4 else "chalk"
            key = desk + slope @ Vector((-0.560 + k * 0.059, -0.150 + row * 0.056, 0.0))
            box("key", (0.036, 0.034, 0.014), key, mats[tone], 0.004, slope.to_euler())
    for k in range(3):
        dial(
            mats,
            here(px - 0.28 + k * 0.28, -0.014, 2.455),
            0.078,
            ("TENSIÓN", "HORA", "CARGA")[k],
            rng.uniform(0.3, 0.8),
        )
    for row in range(4):
        for k in range(16):
            spot = here(px - 0.30 + k * 0.040, -0.016, 0.940 + row * 0.0)
            if row == 0:
                lens = [(0.0085, 0), (0.0080, 0.004), (0.0045, 0.008), (0, 0.0092)]
                add(
                    "lens",
                    lathe_mesh("lens", lens, mats["neon" if rng.random() < 0.5 else "off"], 20),
                    None,
                    spot,
                    UPRIGHT,
                )


# -- the tape cabinets ----------------------------------------------------------


def reel(mats, at, r, wound, turn, flange):
    """A reel full to `wound`, facing -Y, with three windows in its flange."""
    holes = [(0, 0, r * 0.20)]
    for k in range(3):
        a, points = turn + 2 * math.pi * k / 3, []
        for s in np.linspace(-0.78, 0.78, 14):
            points.append((r * 0.86 * math.cos(a + s), r * 0.86 * math.sin(a + s)))
        for s in np.linspace(0.52, -0.52, 10):
            points.append((r * 0.36 * math.cos(a + s), r * 0.36 * math.sin(a + s)))
        holes.append(points)
    outline = [
        (r * math.cos(2 * math.pi * k / 96), r * math.sin(2 * math.pi * k / 96)) for k in range(96)
    ]
    at = Vector(at)
    outline_plate(
        "reel", outline, holes, 0.0026, flange, at + Vector((0, -0.0160, 0)), UPRIGHT, 0.0006
    )
    outline_plate("reel", outline, [], 0.0026, flange, at, UPRIGHT, 0.0006)
    pack = [(r * 0.30, 0.0030), (wound, 0.0030), (wound, 0.0150), (r * 0.30, 0.0150)]
    add("tape pack", lathe_mesh("tape pack", pack, mats["tape"], 96), None, at, UPRIGHT)
    hub = [
        (r * 0.30, 0.004),
        (r * 0.30, 0.0200),
        (r * 0.24, 0.0240),
        (r * 0.10, 0.0250),
        (r * 0.10, 0.0340),
        (0, 0.0350),
    ]
    add("reel hub", lathe_mesh("reel hub", hub, mats["chrome"], 48), None, at, UPRIGHT)


def tall_tapes(at):
    """Cream and bottle green, as tall as a person: two reels over the two
    columns where the tape hangs in its loops, the thing their card tells."""
    mats, rng = shared(), np.random.default_rng(1960)
    cream = surfaces.painted_metal("tape cream", (0.440, 0.405, 0.310), 0.40, 0.30, 0.0060)
    green = surfaces.painted_metal("bottle green", (0.020, 0.062, 0.046), 0.40, 0.25, 0.0050)
    flange = surfaces.valve_glass("reel flange", None, 0.4)
    pane = surfaces.valve_glass("tape door", None, 0.2)
    x, y, z = at
    for n in range(4):
        px, front = x + (n - 1.5) * 0.95, y - 0.33

        def here(dx, dy, dz, px=px, front=front):
            return Vector((px + dx, front + dy, z + dz))

        box("tape foot", (0.88, 0.58, 0.09), here(0, 0.33, 0), mats["rubber"], 0.004)
        box("tape cabinet", (0.94, 0.62, 1.79), here(0, 0.345, 0.09), cream, 0.016)
        hole = rounded(0.800, 1.330, 0.030, 8)
        face = here(0, 0.034, 1.150)
        outline_plate(
            "tape front",
            rounded(0.930, 1.460, 0.040, 10),
            [hole],
            0.030,
            cream,
            face,
            UPRIGHT,
            0.008,
        )
        box("tape panel", (0.80, 0.010, 1.33), here(0, 0.030, 0.485), green, 0.0)
        outline_plate("tape rim", [(a * 1.016, b * 1.010) for a, b in hole], [hole], 0.012, mats["chrome"], face + Vector((0, -0.028, 0)), UPRIGHT, 0.003)  # fmt: skip
        full = rng.uniform(0.45, 0.92)
        for side, wound in ((-1, full), (1, 1.32 - full)):
            reel(
                mats,
                here(side * 0.198, 0.012, 1.560),
                0.166,
                0.166 * min(max(wound, 0.42), 0.93),
                rng.uniform(0, 2),
                flange,
            )
            # Its column: a slot with its glass, and the loop, never twice as low.
            cx, low = side * 0.265, rng.uniform(0.62, 0.86)
            box("column", (0.110, 0.012, 0.78), here(cx, 0.024, 0.530), mats["wall"], 0.002)
            for edge in (-1, 1):
                box(
                    "column edge",
                    (0.008, 0.022, 0.80),
                    here(cx + edge * 0.058, 0.018, 0.520),
                    mats["chrome"],
                    0.002,
                )
            loop = [here(cx - 0.050, 0.010, 1.330), here(cx - 0.050, 0.010, low + 0.12)]
            loop += [
                here(cx - 0.050 * math.cos(a), 0.010, low + 0.05 - 0.050 * math.sin(a))
                for a in np.linspace(0, math.pi, 13)
            ]
            loop += [here(cx + 0.050, 0.010, low + 0.12), here(cx + 0.050, 0.010, 1.330)]
            _strip(mats, loop, 0.0125)
            for k in range(6):
                spot = here(cx + side * 0.078, 0.022, 0.62 + k * 0.11)
                add(
                    "column hole",
                    lathe_mesh("column hole", [(0.006, 0), (0, 0.0004)], mats["ink"], 16),
                    None,
                    spot,
                    UPRIGHT,
                )
        # Where it is read, between both.
        box("tape head", (0.150, 0.060, 0.120), here(0, 0.008, 1.250), mats["steel"], 0.008)
        box("head cover", (0.090, 0.070, 0.060), here(0, 0.000, 1.310), mats["chrome"], 0.010)
        for side in (-1, 1):
            for up, r in ((1.372, 0.016), (1.300, 0.012)):
                rod(
                    "roller", r, 0.034, here(side * 0.115, 0.010, up), mats["steel"], "Y", 0.002, 32
                )
            path = [
                here(side * 0.215, 0.006, 1.345),
                here(side * 0.130, 0.006, 1.388),
                here(side * 0.098, 0.006, 1.340),
                here(side * 0.040, 0.006, 1.292),
            ]
            _strip(mats, path, 0.0125)
        box("tape pane", (0.80, 0.004, 1.33), here(0, -0.012, 0.485), pane, 0.0)
        rod(
            "door handle", 0.0075, 0.200, here(0.432, -0.036, 1.150), mats["chrome"], "Z", 0.002, 24
        )
        # Over it, its number and its keys; one of them always lit.
        box("key strip", (0.780, 0.012, 0.060), here(0, 0.028, 1.808 - 0.012), green, 0.003)
        for k, tone in enumerate(
            ("lit", "chalk", "green" if n != 2 else "chalk", "chalk", "red", "chalk")
        ):
            box(
                "tape key",
                (0.070, 0.012, 0.030),
                here(-0.130 + k * 0.084, 0.018, 1.811),
                mats[tone],
                0.004,
            )
        text(
            "tape number",
            str(n + 1),
            0.050,
            mats["chalk"],
            here(-0.330, 0.0210, 1.826),
            UPRIGHT,
            0.0006,
        )
        for k in range(11):
            box(
                "tape louvre",
                (0.70, 0.014, 0.0070),
                here(0, 0.022, 0.150 + k * 0.022),
                cream,
                0.0022,
                (0.62, 0, 0),
            )
        lamp(
            "AREA",
            "tape light",
            1.5,
            (1.0, 0.84, 0.62),
            here(0, -0.004, 1.770),
            size=0.55,
            shape="RECTANGLE",
            size_y=0.03,
        )


def _strip(mats, path, wide):
    """Tape seen from its edge: a ribbon along a path, `wide` from front to back."""
    verts, faces = [], []
    for spot in path:
        verts += [spot + Vector((0, -wide / 2, 0)), spot + Vector((0, wide / 2, 0))]
    faces = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(path) - 1)]
    made = add("tape", smooth(_mesh("tape", verts, faces), 60), mats["tape"])
    solid = made.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness, solid.offset = 0.0008, 0.0


def round_tapes(at):
    """Slate blue with a top of teak: each reel behind its own porthole, one over
    the other, and between them the head with its lit dial."""
    mats, rng = shared(), np.random.default_rng(1964)
    slate = surfaces.painted_metal("tape slate", (0.062, 0.088, 0.112), 0.38, 0.28, 0.0060)
    pale = surfaces.painted_metal("tape ivory", (0.470, 0.440, 0.360), 0.30, 0.25, 0.0040)
    teak = surfaces.varnished_wood("tape teak", 0.85, 0.18)
    flange = surfaces.brushed_aluminium("reel aluminium", 0.2)
    pane = surfaces.valve_glass("porthole", None, 0.2)
    x, y, z = at
    for n in range(4):
        px, front = x + (n - 1.5) * 0.95, y - 0.33

        def here(dx, dy, dz, px=px, front=front):
            return Vector((px + dx, front + dy, z + dz))

        for side in (-1, 1):
            box("tape leg", (0.050, 0.56, 0.13), here(side * 0.40, 0.34, 0), mats["rubber"], 0.006)
        box("tape cabinet", (0.938, 0.60, 1.68), here(0, 0.36, 0.13), slate, 0.020)
        box("tape top", (0.946, 0.66, 0.050), here(0, 0.33, 1.812), teak, 0.010)
        spots = ((-0.155, 1.440), (0.155, 0.940))
        front_holes = [(cx, up - 0.97, 0.226) for cx, up in spots]
        place = here(0, 0.058, 0.97)
        outline_plate(
            "tape front",
            rounded(0.930, 1.660, 0.050, 10),
            front_holes,
            0.040,
            slate,
            place,
            UPRIGHT,
            0.008,
        )
        full = rng.uniform(0.40, 0.95)
        for (cx, up), wound in zip(spots, (full, 1.35 - full)):
            rim = [
                (0.226, 0.0),
                (0.262, 0.004),
                (0.262, 0.014),
                (0.248, 0.026),
                (0.232, 0.028),
                (0.226, 0.020),
            ]
            add(
                "porthole rim",
                lathe_mesh("porthole rim", rim, mats["chrome"], 120),
                None,
                here(cx, 0.018, up),
                UPRIGHT,
            )
            add(
                "porthole pane",
                lathe_mesh("porthole pane", [(0.228, 0.010), (0.12, 0.016), (0, 0.018)], pane, 96),
                None,
                here(cx, 0.018, up),
                UPRIGHT,
            )
            box(
                "porthole back", (0.47, 0.004, 0.47), here(cx, 0.062, up - 0.235), mats["wall"], 0.0
            )
            reel(
                mats,
                here(cx, 0.052, up),
                0.196,
                0.196 * min(max(wound, 0.40), 0.93),
                rng.uniform(0, 2),
                flange,
            )
            for k in range(8):
                a = 2 * math.pi * (k + 0.5) / 8
                screw(
                    mats["steel"],
                    here(cx + 0.255 * math.cos(a), 0.0050, up + 0.255 * math.sin(a)),
                    0.0050,
                    (0, -1, 0),
                    k,
                )
        # The head, aslant from one to the other, under its own cover.
        slant = math.atan2(spots[1][1] - spots[0][1], spots[1][0] - spots[0][0])
        dial(mats, here(0.262, 0.012, 1.560), 0.074, "NIVEL", rng.uniform(0.3, 0.8))
        for k, tone in enumerate(("lit" if n != 1 else "chalk", "chalk", "chalk", "red")):
            knob_at = here(-0.350 + k * 0.074, 0.012, 0.905)
            box("tape key", (0.056, 0.016, 0.034), knob_at, mats[tone], 0.004)
        for k in range(2):
            knob(mats, here(-0.310 + k * 0.105, 0.018, 0.800), 0.024)
        box(
            "head cover",
            (0.170, 0.050, 0.070),
            here(0, 0.012, 1.155),
            pale,
            0.012,
            (0, -slant - math.pi / 2 + 1.2, 0),
        )
        box("tape drawer", (0.800, 0.020, 0.340), here(0, 0.014, 0.245), pale, 0.010)
        rod("drawer handle", 0.0080, 0.300, here(0, -0.020, 0.500), mats["chrome"], "X", 0.002, 24)
        plate = here(0, 0.0030, 0.400)
        text("tape number", f"{MAKER} {n + 1}", 0.040, mats["ink"], plate, UPRIGHT, 0.0006)
        lamp("AREA", "tape light", 1.1, (1.0, 0.80, 0.55), here(0, -0.10, 1.70), size=0.7)
