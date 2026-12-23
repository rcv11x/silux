"""The display case and the room around it, at night.

Two parts never share a plane: where they do, the renderer can't tell which
one is in front and leaves black notches at the joints. So what crosses
another is always a little thinner, or stops against it.
"""

import math

import bpy
import surfaces
from shapes import (
    add,
    aim,
    box,
    emission,
    haze,
    lamp,
    lathe,
    material,
    rod,
    smooth,
    text,
    thin_glass,
)

CASE_W, CASE_D = 0.92, 0.66
CABINET_H, GLASS_H, BOARD_H = 0.84, 0.50, 0.022
# Where the feet of what is shown stand.
SHELF = CABINET_H + BOARD_H

LEFT, RIGHT, BACK, FRONT, CEILING = -4.6, 5.0, 8.0, -4.0, 3.6
DOOR = 1.45
WINDOWS = (-2.2, -0.4, 1.4, 3.2, 5.0, 6.8)
NIGHT = (0.50, 0.66, 1.0)
# Who has touched the front pane: a finger that pointed at the valves, pressed
# hard; a thumb, fainter; and one that slid down. Three and no more: many
# alike look like lights. (x, z, half its width and its length, turn, how
# greasy, how far dragged)
FINGERS = (
    (-0.232, 1.186, 0.0105, 0.0185, -0.24, 1.00, 0.0),
    (-0.292, 1.112, 0.0135, 0.0205, 0.52, 0.50, 0.0),
    (-0.262, 1.258, 0.0095, 0.0145, 0.10, 0.72, 0.046),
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
        "board": surfaces.lining("board", (0.080, 0.009, 0.015)),
        "card": surfaces.old_paper("card", (0.74, 0.69, 0.57)),
        "pane": surfaces.used_glass(
            "pane", dust=0.28, wiped=0.03, placed=FINGERS, plane=-(CASE_D - 0.030) / 2
        ),
        "wall": surfaces.scanned("wall", "grey_plaster_02", 0.85),
        "floor": surfaces.scanned("floor", "terrazzo_tiles", 0.55, -0.12),
        "reel": surfaces.spun_metal("reel"),
        "smoked": surfaces.smoked_glass("smoked"),
        "door": surfaces.painted_metal("door", (0.050, 0.054, 0.052), wear=0.40, dust=0.15),
        "stairs": surfaces.lit_stairs("stairs", DOOR, 1.33),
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
        "unit back": material("unit back", 0.060, 0.45),
        "smoked": thin_glass("smoked", (0.62, 0.64, 0.66)),
        "reel": material("reel", 0.42, 0.30, 0.6),
        "tape": material("tape", 0.045, 0.35),
        "sign box": material("sign box", 0.05, 0.4),
        "exit": emission("exit", (0.01, 0.62, 0.17), 1.1),
        "exit mark": emission("exit mark", (0.62, 1.0, 0.74), 2.2),
        "stairs": emission("stairs", (1.0, 0.74, 0.44), 0.045),
        "ink": material("card ink", 0.02, 0.6),
        "sky": emission("sky", NIGHT, 0.16),
        "roof": emission("roof", NIGHT, 0.55),
        "high": emission("high window", NIGHT, 1.5),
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


def _reel(mat):
    """A reel's front flange: a ring and a hub joined by three arms, with the
    tape seen through the windows between them. Every reel shares it."""
    mesh = bpy.data.meshes.get("reel")
    if mesh:
        return mesh
    rings, steps = (0.020, 0.044, 0.052, 0.101, 0.108, 0.126), 96
    thick, verts, faces = 0.003, [], []
    for z in (0.0, thick):
        for r in rings:
            for k in range(steps):
                a = 2 * math.pi * k / steps
                verts.append((r * math.cos(a), r * math.sin(a), z))

    def solid(ring, k):
        """Whether the flange is there: not in the three windows."""
        inside = 0 <= ring < len(rings) - 1
        return inside and (ring not in (1, 2, 3) or k % (steps // 3) < 9)

    layer = len(rings) * steps
    for ring in range(len(rings) - 1):
        for k in range(steps):
            if not solid(ring, k):
                continue
            j = (k + 1) % steps
            a, b = ring * steps + k, ring * steps + j
            c, e = (ring + 1) * steps + j, (ring + 1) * steps + k
            faces += [(a, b, c, e)[::-1], tuple(v + layer for v in (a, b, c, e))]
            # A wall wherever the next piece is missing.
            for missing, (p, q) in (
                (not solid(ring - 1, k), (a, b)),
                (not solid(ring + 1, k), (c, e)),
                (not solid(ring, (k + 1) % steps), (b, c)),
                (not solid(ring, k - 1 if k else steps - 1), (e, a)),
            ):
                if missing:
                    faces.append((p, q, q + layer, p + layer))
    mesh = bpy.data.meshes.new("reel")
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    mesh.materials.append(mat)
    return smooth(mesh, 30)


def tape_unit(mats, x, y, turns):
    """A tall cabinet: two reels in a lit hollow, over the two columns where
    the tape hangs in a loop, behind a door of smoked glass."""
    w, d, h, hollow = 0.66, 0.66, 1.82, 0.095
    low, high, side = 0.80, 1.70, 0.050
    front = y - d / 2
    box("unit", (w, d - hollow, h), (x, y + hollow / 2, 0.06), mats["unit"], 0.010)
    box("unit foot", (w - 0.08, d - 0.08, 0.058), (x, y, 0.0), mats["plinth"], 0.002)
    # What is round the hollow: the two sides, the sill and the head.
    deep = front + hollow / 2 + 0.0005
    for s in (-1, 1):
        at = (x + s * (w - side) / 2, deep, 0.06)
        box("unit side", (side, hollow, h), at, mats["unit"], 0.008)
    inner = w - 2 * side - 0.0006
    box("unit sill", (inner, hollow - 0.004, low - 0.06), (x, deep, 0.06), mats["unit"], 0.006)
    box("unit head", (inner, hollow - 0.004, 0.06 + h - high), (x, deep, high), mats["unit"], 0.006)
    back = front + hollow - 0.004
    box("unit back", (inner, 0.006, high - low), (x, back, low), mats["unit back"], 0.0)
    for s in (-1, 1):
        cx, cz = x + s * 0.137, 1.500
        full = 0.104 if s < 0 else 0.072
        facing = (math.pi / 2, 0, 0)
        rod("flange", 0.126, 0.003, (cx, back - 0.012, cz), mats["reel"], "Y", steps=72)
        rod("tape", full, 0.016, (cx, back - 0.022, cz), mats["tape"], "Y", steps=72)
        reel = add("reel", _reel(mats["reel"]), None, (cx, back - 0.034, cz), facing)
        reel.rotation_mode = "ZYX"
        reel.rotation_euler = (math.pi / 2, 0, turns + s)
        rod("hub", 0.027, 0.018, (cx, back - 0.042, cz), mats["tape"], "Y", 0.003, 32)
        # The columns, and the tape's loop, each at its own height.
        loop = 1.02 + 0.10 * math.sin(turns * 3 + s)
        box("column slot", (0.062, 0.010, 0.44), (cx, back - 0.006, 0.84), mats["tape"], 0.004)
        for edge in (-1, 1):
            at = (cx + edge * 0.024, back - 0.022, loop)
            box("loop", (0.0016, 0.012, 1.34 - loop), at, mats["reel"], 0.0)
            at = (cx + edge * 0.034, back - 0.014, 0.84)
            box("column rail", (0.007, 0.018, 0.44), at, mats["reel"], 0.002)
        rod("roller", 0.013, 0.030, (x + s * 0.052, back - 0.020, 1.335), mats["reel"], "Y")
    box("heads", (0.070, 0.034, 0.050), (x, back - 0.020, 1.270), mats["unit"], 0.006)
    # Its own small light, up in the head: brighter in the ones that work.
    awake = int(turns * 7) % 3 == 0
    glow = lamp(
        "AREA",
        "unit light",
        4.2 if awake else 1.5,
        (1.0, 0.84, 0.62),
        (x, front + 0.012, high - 0.010),
        shape="RECTANGLE",
        size=0.46,
        size_y=0.014,
    )
    aim(glow, (x, back - 0.030, 1.42))
    pane = (x, front - 0.002, low + 0.004)
    box("unit glass", (inner - 0.008, 0.005, high - low - 0.008), pane, mats["smoked"], 0.0)
    for s in (-1, 1):
        at = (x + s * (inner / 2 - 0.008), front - 0.006, low)
        box("door edge", (0.016, 0.014, high - low), at, mats["reel"], 0.003)
    for z in (low, high - 0.016):
        at = (x, front - 0.0055, z)
        box("door edge", (inner - 0.034, 0.013, 0.016), at, mats["reel"], 0.003)
    rod("door handle", 0.007, 0.16, (x + 0.235, front - 0.030, 1.16), mats["reel"], "Z", 0.002)
    box("unit panel", (w - 0.12, 0.012, 0.075), (x, front - 0.002, 1.735), mats["unit"], 0.004)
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


def _way_out(mats):
    """A fire door of two leaves, with what every one of them has: a bar to
    push, a plate where it is kicked, its hinges and the arm that shuts it."""

    def put(name, size, x, out, z, mat, bevel=0.003, turn=0.0):
        """`out`, how far its middle is from the wall."""
        return box(name, size, (DOOR + x, BACK - out, z), mats[mat], bevel, (0, turn, 0))

    for s in (-1, 1):
        middle = s * 0.236
        put("leaf", (0.468, 0.045, 2.06), middle, 0.020, 0.005, "door", 0.004)
        # The stairs' light, through a pane of wired glass in its frame.
        put("door window", (0.150, 0.004, 0.520), middle, 0.0435, 1.33, "stairs", 0.0)
        for side in (-1, 1):
            put("glazing", (0.018, 0.014, 0.556), middle + side * 0.084, 0.0465, 1.312, "reel")
        for z in (1.312, 1.850):
            put("glazing", (0.149, 0.013, 0.018), middle, 0.0465, z, "reel")
        put("kick plate", (0.410, 0.003, 0.240), middle, 0.0436, 0.030, "reel", 0.001)
        put("door bar", (0.330, 0.026, 0.040), middle, 0.084, 1.022, "reel", 0.010)
        for side in (-1, 1):
            put(
                "bar end", (0.046, 0.066, 0.064), middle + side * 0.180, 0.072, 1.010, "door", 0.006
            )
        for z in (0.22, 1.00, 1.78):
            rod("hinge", 0.0090, 0.105, (DOOR + s * 0.4735, BACK - 0.048, z), mats["reel"], "Z")
        put("closer", (0.230, 0.044, 0.056), s * 0.330, 0.064, 1.975, "reel", 0.006)
        put("closer arm", (0.200, 0.008, 0.016), s * 0.250, 0.094, 2.052, "reel", 0.002, s * 0.16)
        put("jamb", (0.085, 0.085, 2.170), s * 0.520, 0.030, 0, "frame", 0.006)
    put("meeting strip", (0.030, 0.007, 2.030), 0, 0.0455, 0.020, "door", 0.002)
    put("lintel", (0.953, 0.075, 0.095), 0, 0.028, 2.072, "frame", 0.006)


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
    # High windows behind the camera, for the cabinets' doors to reflect. So
    # high that the case's own front never shows them.
    for x in (-4.0, -2.6, -1.2, 0.2):
        pane = box("high window", (0.75, 0.02, 1.15), (x, FRONT + 0.06, 2.0), mats["high"], 0.0)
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
    _way_out(mats)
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
