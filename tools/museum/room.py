"""The display case and the room around it, at night.

Two parts never share a plane: where they do, the renderer can't tell which
one is in front and leaves black notches at the joints. So what crosses
another is always a little thinner, or stops against it.
"""

import math

import bpy
import surfaces
from shapes import aim, box, emission, haze, lamp, lathe, material, rod, text, thin_glass

CASE_W, CASE_D = 0.92, 0.66
CABINET_H, GLASS_H, BOARD_H = 0.84, 0.50, 0.022
# Where the feet of what is shown stand.
SHELF = CABINET_H + BOARD_H

LEFT, RIGHT, BACK, FRONT, CEILING = -4.6, 5.0, 8.0, -4.0, 3.6
DOOR = 1.45
WINDOWS = (-2.2, -0.4, 1.4, 3.2, 5.0, 6.8)
NIGHT = (0.50, 0.66, 1.0)
# Who has leant on the front pane: a hand by the valves, somebody pointing at
# the figures and a child, lower down. (x, z, which print, turn, how greasy)
FINGERS = (
    (-0.292, 1.196, "index", 0.30, 0.95),
    (-0.268, 1.216, "middle", 0.12, 1.00),
    (-0.242, 1.214, "ring", -0.08, 0.85),
    (-0.219, 1.193, "little", -0.32, 0.70),
    (-0.262, 1.128, "thumb", 0.85, 0.80),
    (0.118, 1.236, "leaning", -0.55, 0.75),
    (0.330, 1.020, "sideways", 0.20, 0.70),
    (0.352, 1.034, "ring", -0.10, 0.60),
)


def materials(aged=False):
    """In grey; `aged`, with the real ones over it."""
    grey = _in_grey()
    return {**grey, **_aged()} if aged else grey


def _aged():
    return {
        "wood": surfaces.varnished_wood("wood", dark=0.62),
        "plinth": surfaces.varnished_wood("plinth", dark=0.20),
        "edge": surfaces.brass("edge"),
        "board": surfaces.lining("board", (0.062, 0.013, 0.015)),
        "card": surfaces.old_paper("card", (0.74, 0.69, 0.57)),
        "pane": surfaces.used_glass(
            "pane", dust=0.28, wiped=0.03, placed=FINGERS, plane=-(CASE_D - 0.030) / 2
        ),
        "wall": surfaces.scanned("wall", "grey_plaster_02", 0.85),
        "floor": surfaces.scanned("floor", "terrazzo_tiles", 0.55, -0.12),
    }


def _in_grey():
    return {
        "wood": material("wood", 0.115, 0.38),
        "plinth": material("plinth", 0.040, 0.45),
        "edge": material("edge", 0.060, 0.32, 0.6),
        "board": material("board", 0.13, 0.92),
        "card": material("card", 0.70, 0.75),
        "pane": thin_glass("pane", dusty=0.006),
        "wall": material("wall", 0.40, 0.88),
        "floor": material("floor", 0.17, 0.24),
        "door": material("door", 0.05, 0.42),
        "frame": material("door frame", 0.62, 0.45),
        "unit": material("unit", 0.26, 0.42),
        "unit door": material("unit door", 0.030, 0.16),
        "reel": material("reel", 0.42, 0.30, 0.6),
        "tape": material("tape", 0.045, 0.35),
        "sign box": material("sign box", 0.05, 0.4),
        "exit": emission("exit", (0.01, 0.62, 0.17), 1.1),
        "exit mark": emission("exit mark", (0.62, 1.0, 0.74), 2.2),
        "stairs": emission("stairs", (1.0, 0.74, 0.44), 0.045),
        "ink": material("card ink", 0.02, 0.6),
        "sky": emission("sky", NIGHT, 0.16),
        "roof": emission("roof", NIGHT, 0.55),
        "standby": emission("standby", (1.0, 0.42, 0.07), 7.0),
    }


def case(mats, at=(0.0, 0.0), card=True):
    """A cabinet of framed panels with a glass box on it."""
    ox, oy = at

    def put(name, size, x, y, z, mat, bevel=0.003, turn=0.0):
        return box(name, size, (ox + x, oy + y, z), mats[mat], bevel, (0, 0, turn))

    put("plinth", (CASE_W - 0.08, CASE_D - 0.08, 0.08), 0, 0, 0, "plinth")
    body_w, body_d, low, high = CASE_W - 0.034, CASE_D - 0.034, 0.08, CABINET_H - 0.030
    put("carcass", (body_w, body_d, high - low), 0, 0, low, "wood", 0.002)
    put("top", (CASE_W, CASE_D, 0.030), 0, 0, high, "wood", 0.006)
    # Each side, two stiles from top to bottom and two rails between them.
    for sx, sy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        wide = body_w if sy else body_d
        turn = 0.0 if sy else math.pi / 2
        x, y = sx * body_w / 2, sy * body_d / 2
        for s in (-1, 1):
            off = s * (wide / 2 - 0.036)
            put(
                "stile",
                (0.066, 0.018, high - low - 0.004),
                x + (off if sy else 0),
                y + (0 if sy else off),
                low + 0.002,
                "wood",
                0.0025,
                turn,
            )
        for z, tall in ((low + 0.004, 0.085), (high - 0.074, 0.070)):
            put("rail", (wide - 0.139, 0.015, tall), x, y, z, "wood", 0.0025, turn)
    put("board", (CASE_W - 0.09, CASE_D - 0.09, BOARD_H), 0, 0, CABINET_H, "board", 0.004)
    iw, idp, t, post = CASE_W - 0.030, CASE_D - 0.030, 0.006, 0.012
    for s in (-1, 1):
        put("pane", (iw - post, t, GLASS_H - 0.002), 0, s * idp / 2, CABINET_H, "pane", 0.0)
        put("pane", (t, idp - post, GLASS_H - 0.002), s * iw / 2, 0, CABINET_H, "pane", 0.0)
        for q in (-1, 1):
            put(
                "post",
                (post, post, GLASS_H + 0.004),
                s * iw / 2,
                q * idp / 2,
                CABINET_H,
                "edge",
                0.0015,
            )
        put(
            "rim",
            (iw - post - 0.0004, 0.0104, 0.0110),
            0,
            s * idp / 2,
            CABINET_H + GLASS_H - 0.0076,
            "edge",
            0.0014,
        )
        put(
            "rim",
            (0.0104, idp - post - 0.0004, 0.0110),
            s * iw / 2,
            0,
            CABINET_H + GLASS_H - 0.0076,
            "edge",
            0.0014,
        )
    put("pane", (iw - 0.014, idp - 0.014, t), 0, 0, CABINET_H + GLASS_H - 0.003, "pane", 0.0)
    if card:
        _card(mats, (ox - 0.349, oy - 0.270, SHELF + 0.004))


def _card(mats, at, lean=math.radians(40), turn=math.radians(9)):
    """What the piece is, leaning back on the shelf. In Spanish and in English
    at once, never in the one Silux is set to: the picture has to be the same
    for everybody. Few words and big: they are read from a metre away."""
    box("card", (0.146, 0.004, 0.100), at, mats["card"], 0.0008, (-lean, 0, turn))
    for up, size, line in (
        (0.0835, 0.0128, "Ordenador de mesa"),
        (0.0675, 0.0128, "Desk computer"),
        (0.0500, 0.0092, "c. 1954"),
        (0.0300, 0.0092, "Trece válvulas, diez cifras"),
        (0.0165, 0.0092, "Thirteen tubes, ten digits"),
    ):
        out = 0.0022
        back = up * math.sin(lean) - out * math.cos(lean)
        where = (
            at[0] - back * math.sin(turn),
            at[1] + back * math.cos(turn),
            at[2] + up * math.cos(lean) + out * math.sin(lean),
        )
        text("card line", line, size, mats["ink"], where, (math.pi / 2 - lean, 0, turn))


def tape_unit(mats, x, y, turns):
    """A tall cabinet with two reels behind a dark glass door."""
    w, d, h = 0.66, 0.66, 1.82
    box("unit", (w, d, h), (x, y, 0.06), mats["unit"], 0.012)
    box("unit foot", (w - 0.08, d - 0.08, 0.058), (x, y, 0.0), mats["plinth"], 0.002)
    front = y - d / 2
    box("unit door", (w - 0.10, 0.018, 1.00), (x, front, 0.80), mats["unit door"], 0.006)
    for s in (-1, 1):
        cx, cz, face = x + s * 0.135, 1.475, front - 0.016
        rod("reel", 0.122, 0.006, (cx, face, cz), mats["reel"], "Y", steps=64)
        rod(
            "tape",
            0.092 if s < 0 else 0.066,
            0.014,
            (cx, face - 0.001, cz),
            mats["tape"],
            "Y",
            steps=64,
        )
        rod("hub", 0.030, 0.022, (cx, face - 0.002, cz), mats["reel"], "Y", steps=32)
        for k in range(3):
            a = turns + s + k * 2 * math.pi / 3
            rod(
                "hole",
                0.017,
                0.0075,
                (cx + math.cos(a) * 0.082, face, cz + math.sin(a) * 0.082),
                mats["tape"],
                "Y",
                steps=20,
            )
    box("unit panel", (w - 0.10, 0.014, 0.085), (x, front, 1.715), mats["unit"], 0.004)
    for i in range(5):
        lit = (i + int(turns * 7)) % 3 == 0
        rod(
            "unit lamp",
            0.0055,
            0.010,
            (x - 0.12 + i * 0.030, front - 0.008, 1.758),
            mats["standby" if lit else "tape"],
            "Y",
            steps=16,
        )


def room(mats):
    wide, deep = RIGHT - LEFT, BACK - FRONT
    cx, cy = (LEFT + RIGHT) / 2, (BACK + FRONT) / 2
    wall, plinth = mats["wall"], mats["plinth"]
    box("floor", (wide + 0.2, deep + 0.2, 0.1), (cx, cy, -0.1), mats["floor"], 0.0)
    box("ceiling", (wide + 0.2, deep + 0.2, 0.1), (cx, cy, CEILING), wall, 0.0)
    # The sky behind the windows: what a polished thing reflects of them.
    box("sky", (0.02, deep, 2.4), (LEFT - 0.35, cy, 0.7), mats["sky"], 0.0).visible_shadow = False
    # Panes in the roof over the case, only for what shines: without them the
    # silvered tops of the valves have nothing to look at and turn black.
    for x in (-1.10, 0.0, 1.10):
        pane = box("skylight", (0.86, 1.70, 0.02), (x, 0.55, CEILING - 0.06), mats["roof"], 0.0)
        pane.visible_camera = pane.visible_diffuse = pane.visible_shadow = (
            pane.visible_volume_scatter
        ) = False
    box("back wall", (wide, 0.2, CEILING), (cx, BACK + 0.1, 0), wall, 0.0)
    box("right wall", (0.2, deep, CEILING), (RIGHT + 0.1, cy, 0), wall, 0.0)
    box("front wall", (wide, 0.2, CEILING), (cx, FRONT - 0.1, 0), wall, 0.0)
    for a, b in ((LEFT, DOOR - 0.565), (DOOR + 0.565, RIGHT)):
        box("skirting", (b - a, 0.024, 0.13), ((a + b) / 2, BACK - 0.012, 0), plinth, 0.004)
    # The left wall, with tall windows for the moon.
    box("sill", (0.2, deep, 0.80), (LEFT, cy, 0), wall, 0.0)
    box("over", (0.2, deep, CEILING - 3.0), (LEFT, cy, 3.0), wall, 0.0)
    edges = [FRONT]
    for y in WINDOWS:
        edges += [y - 0.5, y + 0.5]
        box("mullion", (0.050, 0.035, 2.2), (LEFT, y, 0.80), plinth, 0.0)
        for z in (1.50, 2.25):
            box("mullion", (0.040, 1.0, 0.035), (LEFT, y, z), plinth, 0.0)
    edges.append(BACK)
    for a, b in zip(edges[::2], edges[1::2]):
        box("pier", (0.19, b - a, 2.2), (LEFT, (a + b) / 2, 0.80), wall, 0.0)
    for x, y in ((-2.75, 5.2), (3.6, 5.2)):
        box("column", (0.42, 0.42, CEILING), (x, y, 0), wall, 0.02)
        box("column base", (0.50, 0.50, 0.16), (x, y, 0), plinth, 0.008)
    # The way out: a door of two leaves with its bar, and the sign over it.
    for s in (-1, 1):
        box(
            "leaf",
            (0.468, 0.045, 2.06),
            (DOOR + s * 0.236, BACK - 0.020, 0.005),
            mats["door"],
            0.004,
        )
        # The stairs' light, through a pane of wired glass.
        box(
            "door window",
            (0.150, 0.004, 0.520),
            (DOOR + s * 0.236, BACK - 0.0435, 1.33),
            mats["stairs"],
            0.0,
        )
        box(
            "door bar",
            (0.36, 0.030, 0.045),
            (DOOR + s * 0.236, BACK - 0.066, 1.02),
            mats["reel"],
            0.008,
        )
        box(
            "jamb", (0.085, 0.085, 2.170), (DOOR + s * 0.520, BACK - 0.030, 0), mats["frame"], 0.006
        )
    box("lintel", (0.953, 0.075, 0.095), (DOOR, BACK - 0.028, 2.072), mats["frame"], 0.006)
    box("sign box", (0.36, 0.055, 0.155), (DOOR, BACK - 0.028, 2.285), mats["sign box"], 0.006)
    box("sign", (0.325, 0.004, 0.120), (DOOR, BACK - 0.0575, 2.3025), mats["exit"], 0.0)
    # An arrow to a doorway, in no language.
    front = BACK - 0.0610
    box("doorway", (0.052, 0.003, 0.086), (DOOR + 0.088, front, 2.3195), mats["exit mark"], 0.0)
    box("arrow", (0.120, 0.003, 0.018), (DOOR - 0.050, front, 2.3535), mats["exit mark"], 0.0)
    for s in (-1, 1):
        box(
            "arrow head",
            (0.052, 0.003, 0.018),
            (DOOR + 0.0005 - s * 0.0065, front - 0.0035, 2.3625 + s * 0.0165 - 0.009),
            mats["exit mark"],
            0.0,
            (0, s * math.radians(42), 0),
        )
    # Off the wall a little, so that the door under it catches some.
    glow = lamp(
        "AREA",
        "sign glow",
        2.6,
        (0.03, 1.0, 0.30),
        (DOOR, BACK - 0.42, 2.40),
        shape="RECTANGLE",
        size=0.32,
        size_y=0.12,
    )
    aim(glow, (DOOR, BACK, 1.2))
    for i, x in enumerate((-3.95, -3.24, -2.53, -1.82, -1.11, -0.40)):
        tape_unit(mats, x, BACK - 0.42, 0.4 + i * 1.7)


def neighbours(mats):
    """Other cases, for their glass and their dark shapes."""
    for x, y in ((-2.05, 2.15), (2.35, 2.75), (0.15, 4.05)):
        case(mats, (x, y), card=False)
        box("shape", (0.42, 0.32, 0.16), (x - 0.05, y, SHELF), mats["unit"], 0.014)
        box("shape", (0.24, 0.22, 0.12), (x + 0.03, y + 0.02, SHELF + 0.16), mats["door"], 0.010)
        rod("shape", 0.055, 0.03, (x - 0.16, y - 0.05, SHELF + 0.235), mats["unit"], "Y", steps=40)


def moon(strength, height=24, heading=20):
    """Through the windows, from the left and a little behind."""
    down, side = math.radians(height), math.radians(heading)
    sun = lamp("SUN", "moon", strength, NIGHT, (0, 0, 0), angle=math.radians(0.6))
    aim(sun, (math.cos(down) * math.cos(side), math.cos(down) * math.sin(side), -math.sin(down)))


def torch(at, target, watts, spot, spill, share=0.028, lens=True):
    """A hand torch: a bright round spot with an edge, the faint ring of
    light any real one throws around it, `share` of the spot's, and its
    `lens`, which only the reflections see. Gives them all, the spot first,
    for whoever has to move them."""
    warm, made = (1.0, 0.80, 0.56), []
    for name, part, degrees, blend in (
        ("torch", 1.0, spot, 0.16),
        ("torch spill", share, spill, 0.30),
    ):
        light = lamp(
            "SPOT",
            name,
            watts * part,
            warm,
            at,
            seen=lens and name == "torch",
            spot_size=math.radians(degrees),
            spot_blend=blend,
            shadow_soft_size=0.020,
        )
        aim(light, target)
        made.append(light)
    if not lens:
        return made
    # A small hot bulb in a wide mirror, not an even disc.
    for name, radius, front, power in (
        ("mirror", 0.021, 0.0010, 0.030),
        ("bulb", 0.0055, 0.0016, 0.5),
    ):
        disc = lathe(
            name,
            [(radius, 0), (radius, front), (0, front)],
            emission(f"torch {name}", warm, watts * power),
            at,
        )
        aim(disc, target)
        disc.visible_camera = disc.visible_diffuse = disc.visible_shadow = (
            disc.visible_volume_scatter
        ) = False
        made.append(disc)
    return made


def air(density):
    """The haze a beam is seen in."""
    box(
        "air",
        (RIGHT - LEFT - 0.3, BACK - FRONT - 0.3, CEILING - 0.1),
        ((LEFT + RIGHT) / 2, (BACK + FRONT) / 2, 0.02),
        haze("air", density),
        0.0,
    )


def beam(at, target, degrees, density, reach):
    """A cone of thicker haze along the torch, to see its beam from a side."""
    wide = math.tan(math.radians(degrees / 2))
    cone = lathe(
        "beam",
        [(0, -reach), (0.03 + wide * reach, -reach), (0.03, -0.05), (0, -0.05)],
        haze("beam", density, 0.2),
        at,
    )
    aim(cone, target)


def night_sky(strength=0.35):
    world = bpy.data.worlds.new("night")
    world.use_nodes = True
    back = world.node_tree.nodes["Background"]
    back.inputs[0].default_value = (0.020, 0.030, 0.055, 1)
    back.inputs[1].default_value = strength
    bpy.context.scene.world = world
