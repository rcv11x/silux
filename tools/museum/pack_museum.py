"""Puts what `museum_to_engine.py` took out of Blender in the file the engine
reads beside the first case's. Like `pack_engine.py`, it needs numpy:

    ../museo/blender/blender-5.2.6-linux-x64/5.2/python/bin/python3.13 \\
        tools/museum/pack_museum.py ../museo/salas [../museo/calle ...]
        tools/museum/pack_museum.py --apart ../museo/banos [...] ../museo/salas

After the museum's own folder, those of what was worked out by itself and is part of it, as
the street: see `room_to_engine.py`. With `--apart`, the rooms only whoever walks free goes
into, each in a file of its own in the museum's folder: see `apart.py`.
"""

import json
import pathlib
import struct
import sys

import apart
import blocks
import cut
import logo
import made_of
import numpy as np
import plan
import under_ink
from blocks import shared
from finishes import ELSEWHERE, FINISHES, LINEN, OF_LINEN, OF_WALNUT, SHEETS, WALNUT
from pack_engine import bytes_of, calmed, curved, evened, settled
from plan import at

MAGIC = b"SILUX ROOMS 6\0\0\0"
# Which of the scenes this is, the first of those there may be, and which version of it.
# Any change to what there is in it takes the next number: results of two scenes, or of two
# versions, are never compared. While it is 0.x it is still being tested, and there is no
# official score; 1 will be the one that is closed and never touched again.
SCENE, VERSION = "museum", "0.4"
# How what goes in many pieces is told: see `scene.rs`.
FLOCK = 3
# How many numbers each lamp that changes has: see `lamps.rs`.
LAMP = 16
# As `common.glsl` has them.
OF_THE_ROOM, OF_THE_MUSEUM, GLOWS, PANE, WATER = 128, 1024, 4096, 32, 8192
# A door of smoked glass, that is dark.
SMOKED = 16
FINISHED, SPLITS, PIECE, HANDLED, VELVET = 16384, 32768, 65536, 131072, 262144
LEATHER, CARD, WOOL, MARBLE = 1048576, 8388608, 268435456, 536870912
PAGE, PILOT = 1073741824, 2147483648
# The pilots of the servers: which come and go as they have work, 1, and which don't, 2.
PILOTS = {"server green pilot": 1, "server amber pilot": 1, "server white pilot": 1}
PILOTS |= {"server blue pilot": 2, "server status pilot": 2}
# Whose grain is finer than its corners are apart: `case.frag` draws it.
OF_LEATHER, OF_WOOL = ("desk leather",), ("jacket navy", "jacket elbow")
# The middle of every sheet, as `sheets_to_engine.py` leaves them.
MIDDLE = 0.36
# What writes itself: letters a second, when it begins, for the guard to see it
# on coming into the courtyard, and how long until it begins again: a round. And
# how many corners each letter has: see `pieces/first_message.DOTS_EACH`.
WRITTEN, EACH = (3.2, 62.0, 120.0), 24 * 6
# The glass it is written on, that was lit by all of it: any light of its own
# would tell what isn't there yet.
WRITTEN_ON = "amber phosphor"
# With a grain finer than its corners are apart: as one colour, it doesn't come
# out in streaks. What hands left on it, the engine puts back.
GRAINED = ("suitcase hide", " brass")
# With stains smaller than that, which come out as creases: each corner takes
# some of its neighbours'. Not what has a mark that tells something, as the disk.
PAINTED = (" panel", " paint", " shell")
# Under a paint, what shines more than this is its bare steel, and what has so much more or
# less of red in its colour, its primer: that is brown, and a paint may be blue or red. And
# how far a corner of anything else may be from the next one, in metres, to keep its own.
BARE, PRIMER, CHIP = 0.1, 0.06, 0.006
# These were worn on purpose, by hands that played with them, and have corners enough.
TOYS = ("tin ",)
# More light than this on a corner is a stray sample, but inside a lampshade.
MOST_LIGHT, BESIDE_A_BULB = 40.0, {"lamp inside": 400.0}
# How bright each colour is to an eye.
SEEN = np.array((0.2126, 0.7152, 0.0722), dtype=np.float32)
# The bulb of a lantern: how far up its glass it is, how much brighter than the whole it
# makes what is right before it, and how much of the light only goes round inside.
BULB_UP, BULB_SHOWS, GLASS_ROUND = 0.46, 1.65, 0.13
# Where no finger leaves a mark, nor a cloth; nor on stone with water always on it.
# Nor is a mirror: with the hairlines of a table on it, all that is in it would be a blur.
UNTOUCHED = ("cushion velvet", "fan fluff", "fountain marble", "bath mirror")
# Two cheeks, each with its grain from front to back.
ACROSS = ("modem wood",)
# Newsprint hardly shines: a hand away from a bulb, the little that any varnish does is a
# veil that turns its black grey and its red pink.
PRINTED = ("news", "puzzle", "moon print")
# Only for what Blender draws: the engine throws its own sparks (`mishaps.rs`).
NOT_FOR_THE_ENGINE = ("flying embers",)
# What is of solid glass and alight inside, the big one and the shop's, and which kind of
# thing that is: `amber.glsl`.
OF_GLASS, OF_AMBER = ("the S", "hall amber s"), 3
# How high the banners hang from, and how far from the last case its cables leave the
# balcony, more or less (`courtyard.py`, `cables.py`).
BANNERS_FROM, CABLES, CABLES_TO = 4.62, ("balcony cable", "balcony flex"), 7.2
# Where the engine looks from, all round, for what is reflected in the rooms.
MIRRORS = [
    at(*place)
    for place in (
        (5.0, 4.6, 1.5),
        (5.0, 11.6, 1.7),
        (6.2, 17.0, 1.9),
        (5.4, 24.0, 1.7),
        (4.6, 32.4, 1.8),
        (11.0, 32.6, 1.8),
        (17.6, 32.6, 1.8),
        (24.4, 32.8, 1.8),
        (20.2, 27.0, 1.5),
        (13.4, 18.0, 1.8),
        (20.0, 11.8, 1.8),
        (26.4, 18.6, 1.8),
        (20.0, 24.6, 1.8),
        (20.0, 15.2, 2.4),
    )
]
LAYOUT = np.dtype(
    [
        ("point", "<f4", 3),
        ("normal", "<i2", 4),
        ("later", "<u4"),
        ("diffuse", "u1", 4),
        ("shine", "u1", 4),
        ("still", "<f2", 4),
    ]
)


def straight(shine):
    """What each corner sends back seen straight on: Blender counts all of what
    a varnish does, whichever way it is seen. That never gets to a tenth, and a
    metal, dust and all, is hardly ever under a fifth."""
    metal = np.clip((shine.max(axis=1, keepdims=True) - 0.1) / 0.1, 0, 1)
    return np.minimum(shine, 0.05) * (1 - metal) + shine * metal


def of_the_moon(steady, night):
    """How much of the light that is always on each corner is the moon's, from nought to
    one: a cloud takes that much away."""
    if night is None:
        return np.zeros((len(steady), 1), dtype=np.float32)
    all_, its = (each.astype(np.float32) @ SEEN for each in (steady, night))
    return np.clip(its / np.maximum(all_, 1e-6), 0, 1)[:, None]


def behind_glass(points):
    """How bright each place of the milky glass of a lantern is, against what all of it is
    in the middle: the bulb inside lights most what it is nearest to, and is guessed there."""
    spots = np.array([at(x, y, plan.LANTERN_LOW) for x, y in plan.LANTERNS])
    away = np.linalg.norm(points[:, None, :2] - spots[None, :, :2], axis=2)
    bulb = spots[away.argmin(axis=1)] + (0.0, 0.0, plan.LANTERN_SIZE[2] * BULB_UP)
    way = np.abs(points - bulb)
    half = plan.LANTERN_SIZE[0] / 2
    # As a wall is lit by a lamp before it: by how far it is, and how aslant. What the glass
    # sends round inside lights the rest.
    apart = np.linalg.norm(way, axis=1)
    lit = (half / np.maximum(apart, half)) ** 3
    bright = GLASS_ROUND + (1 - GLASS_ROUND) * BULB_SHOWS * lit
    # The little lights on the wall of the chips are of the same, and have no glass.
    return np.where(away.min(axis=1) < 2 * half, bright, 1.0)


def without_doubles(points, order, light):
    """The triangles, but for those that are where another one is, whichever way they look:
    the card would draw now one and now the other, and a card or a letter that has two faces
    would blink, for only one of them has light. That is the one that stays."""
    three = order.reshape(-1, 3)
    at = np.round(points.astype(np.float64) * 1e4).astype(np.int64)
    whole = np.unique(at, axis=0, return_inverse=True)[1].ravel()
    key = np.sort(whole[three], axis=1)
    bright = light.sum(axis=1)[three].sum(axis=1)
    first = np.argsort(-bright, kind="stable")
    _, kept = np.unique(key[first], axis=0, return_index=True)
    return three[np.sort(first[kept])].ravel()


def without_stray_chips(points, normals, group, order, sheets, painted=True):
    """`sheets`, the colour, the shine and the rest of what isn't a metal, without the chips on
    its flat faces: the bare steel of one corner, or its primer, goes all over its triangles,
    and comes out as a pale star, or as scratches where they are long and thin. The engine
    draws the chips of a paint itself; of what isn't `painted`, a corner that shines as steel
    is the varnish of an edge, and only goes where it would be stretched. What is round, as an
    edge is, keeps its own."""
    steel = sheets[1].max(axis=1) > BARE
    if steel.mean() > 0.5:
        return sheets
    three, many = order.reshape(-1, 3), group.max() + 1
    a, b, c = (points[three[:, k]] for k in range(3))
    faces = np.cross(b - a, c - a)
    faces /= np.maximum(np.linalg.norm(faces, axis=1, keepdims=True), 1e-12)
    level = np.stack([(normals[three[:, k]] * faces).sum(axis=1) for k in range(3)])
    # Or nearly so, as a lampshade: on an edge, each face looks well away from the next one.
    flat = (np.abs(level) > 0.99).all(axis=0)
    chipped, stray = np.zeros(many, dtype=bool), np.zeros(many, dtype=bool)
    chipped[group[steel]] = True
    if painted:
        red = sheets[0][:, 0] / np.maximum(sheets[0].sum(axis=1), 1e-6)
        chipped[group[np.abs(red - np.median(red[~steel])) > PRIMER]] = True
    else:
        flat &= np.linalg.norm([b - a, c - b, a - c], axis=2).max(axis=0) > CHIP
    stray[group[three[flat].ravel()]] = True
    stray &= chipped
    # As the painted ones round it; with none, as most of the paint is.
    one, other = three[:, [0, 1, 2]].ravel(), three[:, [1, 2, 0]].ravel()
    one, other = np.concatenate([one, other]), np.concatenate([other, one])
    beside = stray[group[one]] & ~chipped[group[other]]
    one, other = group[one[beside]], other[beside]
    times = np.bincount(one, minlength=many)[:, None]
    whole, out = ~chipped[group], []
    for sheet in sheets:
        kept = sheet.reshape(len(sheet), -1)
        most = np.median(kept[whole], axis=0) if whole.any() else kept.mean(axis=0)
        near = np.stack([np.bincount(one, column[other], many) for column in kept.T], axis=1)
        near = np.where(times > 0, near / np.maximum(times, 1), most)
        now = np.where(stray[group][:, None], near[group], kept)
        out.append(now.reshape(sheet.shape).astype(sheet.dtype))
    return out


def told_to_pilots(kind, points, order):
    """What each corner of the servers' pilots says of its own, for `pilots.glsl`: whether it
    has work to do; a number, the same for all of its corners, and always the same one; and
    which of its corners it is, for it to be drawn no smaller than a point. In steps of one in
    512, that are all that fit."""
    piece, many = pieces(points, order)
    low, high = np.full((many, 3), np.inf), np.full((many, 3), -np.inf)
    np.minimum.at(low, piece, points)
    np.maximum.at(high, piece, points)
    corner = (points > ((low + high) / 2)[piece]) @ (1, 2, 4)
    own = np.random.default_rng(7).integers(1, 440, many)[piece]
    return np.stack([np.full(len(points), 200 * kind), own, 1 + corner], axis=1) / 512


def pieces(points, order):
    """Which piece each corner is of, by the triangles that join them, and how many there are."""
    _, place = np.unique(points.round(5), axis=0, return_inverse=True)
    place = place.ravel()
    three, least = place[order].reshape(-1, 3), np.arange(place.max() + 1)
    while True:
        # Each triangle gives all its corners the least of theirs, until none changes.
        before = least.copy()
        np.minimum.at(least, three.ravel(), np.repeat(least[three].min(axis=1), 3))
        if (least == before).all():
            break
    _, piece = np.unique(least, return_inverse=True)
    return piece.ravel()[place], piece.max() + 1


def corners(shapes, about, base=0, first=0):
    """The shapes as the engine wants them, after `base` corners and `first` places in the
    order they go in: those of what was put before."""
    vertices, indices, table = [], [], []
    # How many letters what writes itself has.
    typed = [n for n, shape in enumerate(about) if shape.get("typed") == 1]
    letters = sum(shapes[f"{n}-corner"].size for n in typed) / EACH
    for n, shape in enumerate(about):
        if shape["name"] in NOT_FOR_THE_ENGINE:
            continue
        points, normals = shapes[f"{n}-point"], shapes[f"{n}-normal"]
        order = shapes[f"{n}-corner"]
        made = np.zeros(len(points), dtype=LAYOUT)
        made["point"] = points
        made["normal"][:, :3] = np.round(normals * 32767)
        steady, later = (shapes[f"{n}-{what}"].astype(np.float32) for what in ("steady", "later"))
        if "typed" not in shape and (shape["moves"] or [0])[0] != FLOCK:
            order = without_doubles(points, order, steady + later)
        # What is one corner was lit once for each of its faces.
        same = np.concatenate([points.round(4), made["normal"][:, :3] // 256], axis=1)
        _, group = np.unique(same, axis=0, return_inverse=True)
        group = group.ravel()
        night = shapes.get(f"{n}-night")
        # On what is as big as a wall a stray sample is a stain, and there is nothing small
        # to lose: it is evened out more. What is in the cases has its light a hair apart.
        times = 2 if shape["piece"] else 4
        if not shape["piece"] and not shape["glow"]:
            steady, later = (calmed(light, group, order) for light in (steady, later))
            night = None if night is None else calmed(night.astype(np.float32), group, order)
        moonlit = of_the_moon(steady, night)
        if shape["name"] == WRITTEN_ON:
            steady, later = (
                np.tile(np.percentile(a, 10, axis=0), (len(a), 1)) for a in (steady, later)
            )
        if shape["name"] == "newsprint":
            steady, later = under_ink.cleared(points, normals, steady, later)
        most = BESIDE_A_BULB.get(shape["name"], MOST_LIGHT)
        steady, later = (
            settled(evened(np.minimum(light, most), group), group, points, order, times)
            for light in (steady, later)
        )
        moonlit = settled(evened(moonlit, group), group, points, order, times)[:, 0]
        flags = OF_THE_ROOM | OF_THE_MUSEUM | (PIECE if shape["piece"] else 0)
        flags |= CARD if shape["name"] in ("card enamel", "card print", "card accent") else 0
        kind, cloudy, split = 1, shape.get("cloudy"), shape.get("split", 0)
        if shape["glow"]:
            flags |= GLOWS
            # Not a light, but how it comes on.
            later = shapes[f"{n}-later"].astype(np.float32)
            steady = np.tile(np.array(shape["glow"], dtype=np.float32), (len(points), 1))
            if shape["name"] == "lantern":
                steady *= behind_glass(points)[:, None].astype(np.float32)
            if shape["name"] in PILOTS:
                flags |= PILOT
                later = told_to_pilots(PILOTS[shape["name"]], points, order).astype(np.float32)
        elif glazed := how_glazed(shape):
            flags, kind = flags | glazed, 2
        elif cloudy is not None:
            kind = 2
        elif shape["name"] == "water":
            flags |= WATER
        # A sheet stays where it is in the room: what turns would slide under it.
        finish = None if shape["moves"] else (FINISHES | ELSEWHERE).get(shape["name"])
        sheet, told = 0, [0.0] * 9
        walnut = shape["name"] in OF_WALNUT
        if shape["piece"]:
            finish = WALNUT if walnut else LINEN if shape["name"] in OF_LINEN else None
        if "typed" in shape:
            split, told[:5] = shape["typed"], (*WRITTEN, EACH, letters)
        elif shape["name"] in OF_GLASS:
            kind, told = OF_AMBER, stands(points)
        elif split:
            flags, sheet, told = flags | SPLITS, SHEETS.index("wafer"), shape["frame"]
        elif cloudy is not None:
            told[0] = cloudy
        elif finish:
            flags, sheet = flags | FINISHED, SHEETS.index(finish.sheet)
            told[:5] = (
                1 / finish.metres,
                finish.bump,
                finish.dirt,
                1 / MIDDLE,
                float(finish.upright),
            )
            if walnut:
                # Its grain goes along it, and there are hands on it too.
                wide, deep, _ = np.ptp(points, axis=0)
                along_y = (deep > wide) != (shape["name"] in ACROSS)
                told[4:6] = 2.0 if along_y else 0.0, SHEETS.index("handled")
                flags |= HANDLED
        elif shape["name"] in OF_WOOL:
            flags |= WOOL
        elif shape["name"] == "teletype page":
            flags |= PAGE
            told = page(points, normals)
        elif shape["name"] in UNTOUCHED:
            flags |= VELVET if shape["name"].endswith("velvet") else 0
            flags |= MARBLE if shape["name"] == "fountain marble" else 0
        elif shape["piece"] and not shape["glow"] and not shape["moves"]:
            # On what turns it would stay behind.
            flags, sheet = flags | HANDLED, SHEETS.index("handled")
            flags |= LEATHER if shape["name"] in OF_LEATHER else 0
        if kind == 1 and not (split or shape["glow"] or flags & PAGE):
            told[6:] = seen_from_near(shape)
        made["later"] = shared(later)
        diffuse, shine, rough = (np.array(shape[what]) for what in ("diffuse", "shine", "rough"))
        if f"{n}-diffuse" in shapes:
            like = group * 0 if shape["name"].endswith(GRAINED) else group
            diffuse, shine, rough = (
                evened(shapes[f"{n}-{what}"].astype(np.float32), like)
                for what in ("diffuse", "shine", "rough")
            )
            if not shape["name"].startswith(TOYS):
                painted, sheets = made_of.made_of(shape["name"]), (diffuse, shine, rough)
                diffuse, shine, rough = without_stray_chips(
                    points, normals, group, order, sheets, painted == made_of.PAINT
                )
            rough = rough[:, 0]
            if walnut:
                # Only where it is worn and where it is dirty: not its grain.
                diffuse = settled(diffuse, group, points, order, 12)
                rough = np.full_like(rough, WALNUT.rough)
            elif shape["name"].endswith(PAINTED):
                diffuse, shine = (
                    settled(values, group, points, order, 3) for values in (diffuse, shine)
                )
            shine = straight(shine)
            if shape["name"].startswith(PRINTED):
                shine = shine * 0.2
        made["diffuse"][:, :3] = bytes_of(curved(diffuse))
        made["shine"][:, :3] = bytes_of(curved(shine))
        made["shine"][:, 3] = bytes_of(rough)
        made["diffuse"][:, 3] = 255
        made["still"][:, :3], made["still"][:, 3] = steady, 0 if shape["glow"] else moonlit
        used = made[order]
        how, *way = shape["moves"] or [0, *[0.0] * 8]
        if how == FLOCK:
            # Each corner tells by its place which piece it is of: none is shared.
            begins = np.arange(len(used))
            rank, where = begins, begins
            told[1] = len(used) / way[1]
        else:
            _, begins, where = np.unique(
                used.view(np.dtype((np.void, LAYOUT.itemsize))).ravel(),
                return_index=True,
                return_inverse=True,
            )
            # In the order they are used: the card finds them sooner.
            rank = np.empty(len(begins), dtype=np.int64)
            rank[np.argsort(begins)] = np.arange(len(begins))
        vertices.append(used[np.sort(begins)].tobytes())
        indices.append((rank[where.ravel()] + base).astype("<u4").tobytes())
        # What is lit later has its room's number, and so does what gives that
        # light: see `museum_to_engine.SWITCHED`.
        switch = shape["switch"] if shape["glow"] else shape["room"]
        what = (first, len(used), kind, flags, switch, int(how), sheet, split)
        table.append(struct.pack("<8I8f9f", *what, *way, *told))
        first, base = first + len(used), base + len(begins)
    return b"".join(vertices), b"".join(indices), b"".join(table), base, first


def how_glazed(shape):
    """What of the flat glass of the rooms it is, or nought: a pane, or a door of smoked
    glass. What there is in the cases says by itself that it is glass."""
    if shape["name"].endswith(" pane"):
        return PANE
    if shape["name"] == "server glass":
        return SMOKED
    # Neither a colour, nor a shine, nor a light: glass, and it would be drawn as a black wall.
    nothing = not any(shape["diffuse"]) and not any(shape["shine"]) and shape["glow"] is None
    if nothing and not shape["piece"] and shape["name"] != "water":
        raise ValueError(f"{shape['name']}: nobody says what kind of glass it is")
    return 0


def seen_from_near(shape):
    """Three numbers no finish uses: what it is made of, for `grain.glsl`, that isn't for what
    moves, or it would slide over it; nothing; and what hangs and the blow of the end pushes,
    for `standing.glsl`: over a hundred, the cloth that hangs from as high as what is left,
    and over two hundred, a cable whose far end is that far from the last case."""
    hangs = 0.0
    if shape["name"].startswith("banner "):
        hangs = 100.0 + BANNERS_FROM
    elif shape["name"] in CABLES:
        hangs = 200.0 + CABLES_TO
    return [0.0 if shape["moves"] else float(made_of.made_of(shape["name"])), 0.0, hangs]


def stands(points):
    """Where the S of the fountain is, for `amber.glsl` to look into it: its middle, and its
    right and its up, each as long as there are units of `logo.py` to a metre."""
    low, high = points.min(axis=0), points.max(axis=0)
    middle, units = (low + high) / 2, 2 * logo.TALL / (high[2] - low[2])
    aside = points[:, :2] - middle[:2]
    _, ways = np.linalg.eigh(aside.T @ aside)
    right = ways[:, 1]
    # Of all that is as high as this there is only its upper ring, that is on the right.
    ring = (points[:, 2] - middle[2]) * units > logo.RINGS[0][1] + logo.HALF + 0.5
    right = right * np.sign((aside[ring] @ right).mean())
    return [float(v) for v in (*middle, *(right * units), 0.0, 0.0, 0.0, units)]


def page(points, normals):
    """Where the paper of the teletype is, for `case.frag` to write on it: its lower corner on
    the left of whoever reads it, and the two ways its lines and its letters go. It stands
    upright, and looks at them."""
    x, y, _z = normals.mean(axis=0)
    right = np.array((-y, x, 0.0)) / np.hypot(x, y)
    along, low = points @ right, points[:, 2].min()
    corner = points[along.argmin()]
    return [float(v) for v in (*corner[:2], low, *right, 0.0, 0.0, 1.0)]


def fountain():
    """Its middle, from how far to how far its water goes, how high it is, and its threads:
    see `museum.Fountain`."""
    x, y, _z = at(*plan.LAST_CASE)
    threads = [number for threads in plan.THREADS for number in threads]
    return [x, y, plan.STEPS, plan.POOL, plan.WATER_LEVEL, *threads]


def walls():
    """What hides a room from another, as `walls.rs` reads it: along which axis, where on
    the other one, from, to, how high, how many holes and, of each, from, to, sill and head."""
    dx, dy = plan.FIRST_CASE
    told = []
    for axis, across, start, end, high, holes in plan.WALLS:
        off, other = (dx, dy) if axis == "x" else (dy, dx)
        told += [axis == "y", across - other, start - off, end - off, high, len(holes)]
        for a, b, sill, head in holes:
            told += [a - off, b - off, sill, head]
    return [float(number) for number in told]


def numbers(values):
    return np.array(values, dtype="<f4").tobytes()


def round_the_doors(museum, ways, made, used):
    """What is left of the museum round the doors to a room, for its file to bring it: the
    engine leaves out all that touches them. After `made` corners and `used` places in the
    order, as `corners` gives them."""
    vertices, indices, table = [], [], []
    about = json.loads((museum / "museum.json").read_text(encoding="utf-8"))["shapes"]
    with np.load(museum / "museum.npz") as shapes:
        for n, shape in enumerate(about):
            if shape["moves"] or shape["name"] in NOT_FOR_THE_ENGINE or "typed" in shape:
                continue
            three = shapes[f"{n}-point"][shapes[f"{n}-corner"].reshape(-1, 3)]
            if not cut.touched(three, ways).any():
                continue
            # As the museum's file has it, for its light to be the same to the last bit.
            one = {name.split("-", 1)[1]: name for name in shapes.files if name.startswith(f"{n}-")}
            one = {f"0-{what}": shapes[name] for what, name in one.items()}
            points, order, row, _made, _used = corners(one, [shape])
            points = np.frombuffer(points, dtype=LAYOUT)
            left = cut.remains(points, np.frombuffer(order, dtype="<u4"), ways, shared)
            if left is None or not len(left[1]):
                continue
            vertices.append(left[0].tobytes())
            indices.append((left[1] + made).astype("<u4").tobytes())
            table.append(struct.pack("<2I", used, len(left[1])) + row[8:])
            made, used = made + len(left[0]), used + len(left[1])
    return b"".join(vertices), b"".join(indices), b"".join(table), made, used


def one_apart(folder, beside):
    """A room the round doesn't go into, in a file of its own beside the museum's: the test
    never reads it. See `apart.py`."""
    told = json.loads((folder / "museum.json").read_text(encoding="utf-8"))
    room = told["room"]
    many, ground = apart.ground(room)
    with np.load(folder / "museum.npz") as shapes:
        vertices, indices, table, made, used = corners(shapes, told["shapes"])
    if many[2]:
        ways = ground[-6 * many[2] :]
        *parts, made, used = round_the_doors(beside, ways, made, used)
        vertices, indices, table = (
            a + b for a, b in zip((vertices, indices, table), parts, strict=True)
        )
    going = len(table) // struct.calcsize("<8I8f9f")
    path = beside / f"{room}.room"
    with path.with_suffix(".part").open("wb") as file:
        file.write(apart.MAGIC)
        file.write(struct.pack("<8I", made, used, going, *many, 0, 0))
        for part in (numbers(ground), table, vertices, indices):
            file.write(part)
    path.with_suffix(".part").replace(path)
    print(f"{path.name}: {used // 3} triangles, {path.stat().st_size / 1e6:.0f} MB")


def main():
    if sys.argv[1] == "--apart":
        *rooms, museum = map(pathlib.Path, sys.argv[2:])
        for folder in rooms:
            one_apart(folder, museum)
        return
    folder = pathlib.Path(sys.argv[1])
    told = json.loads((folder / "museum.json").read_text(encoding="utf-8"))
    ground = told["ground"]
    with np.load(folder / "museum.npz") as shapes:
        vertices, indices, table, made, used = corners(shapes, told["shapes"])
        tracks, poses = shapes["tracks"], shapes["poses"]
    # The rooms that were worked out by themselves: see `room_to_engine.py`.
    every = list(told["shapes"])
    for more in map(pathlib.Path, sys.argv[2:]):
        room = json.loads((more / "museum.json").read_text(encoding="utf-8"))
        had = made, used, len(vertices) + len(indices) + len(table)
        with np.load(more / "museum.npz") as shapes:
            *parts, made, used = corners(shapes, room["shapes"], made, used)
        vertices, indices, table = (
            a + b for a, b in zip((vertices, indices, table), parts, strict=True)
        )
        every += room["shapes"]
        weighs = (len(vertices) + len(indices) + len(table) - had[2]) / 1e6
        print(f"{room['room']}: {(used - had[1]) // 3} triangles, {weighs:.0f} MB")
    lamps = [[*lamp, *[0.0] * (LAMP - len(lamp))] for lamp in told["lamps"]]

    with (folder / "museum.part").open("wb") as file:
        file.write(MAGIC)
        going = sum(shape["name"] not in NOT_FOR_THE_ENGINE for shape in every)
        counts = (made, used, going, len(MIRRORS), len(told["round"]))
        hidden = walls()
        more = (len(ground["solid"]), len(hidden), len(SHEETS))
        file.write(struct.pack("<8I", *counts, *more))
        file.write(struct.pack("<4I", len(tracks), len(poses), len(lamps), len(told["sparks"])))
        file.write(numbers([*told["moon"], told["moment"], told["fps"]]))
        file.write(numbers(told["switches"]))
        file.write(numbers(ground["rooms"]))
        for part in (fountain(), MIRRORS, told["round"], ground["solid"], hidden):
            file.write(numbers(part))
        for part in (tracks, poses, lamps, told["drip"], told["sparks"]):
            file.write(numbers(part))
        for part in (table, vertices, indices):
            file.write(part)
        with np.load(folder / "sheets.npz") as sheets:
            for name in SHEETS:
                for what in ("colour", "touch"):
                    three = sheets[f"{name}-{what}"]
                    four = np.dstack([three, np.full(three.shape[:2], 255, "u1")])
                    if name == "wafer":
                        # Not colours, but how far apart its lines are: exact.
                        file.write(blocks.plain(len(four), four.tobytes()))
                        continue
                    # Of a mark that hardly shows, nobody misses a part.
                    enough = 30.0 if name in ("handled", "linen") else blocks.ENOUGH
                    file.write(blocks.picture(four, 16, what == "colour", enough))
        # Which scene it is, for whoever compares two results: see `museum.rs`.
        file.write(f"SILUX SCENE {SCENE} {VERSION}".encode().ljust(64, b"\0"))
    (folder / "museum.part").replace(folder / "museum.bin")
    size = (folder / "museum.bin").stat().st_size / 1e6
    print(f"{used // 3} triangles, {made} corners, {size:.0f} MB")


def check():
    """That the glass of a lantern is brightest before its bulb, the same as a whole, and
    that nothing else that is of its light changes."""
    x, y = plan.LANTERNS[-1]
    half, tall = plan.LANTERN_SIZE[0] / 2, plan.LANTERN_SIZE[2]
    places = [(a, z) for a in np.linspace(-half, half, 9) for z in np.linspace(0, tall, 16)]
    face = np.array([at(x + half, y + a, plan.LANTERN_LOW + z) for a, z in places])
    bright = behind_glass(face)
    top = face[bright.argmax()]
    assert abs(top[2] - plan.LANTERN_LOW - tall * BULB_UP) < 0.02, top
    # Not as bright as a whole as in Blender: there it is all the same, and burns out.
    assert bright.max() > 5 * bright.min() and 0.4 < bright.mean() < 0.7, bright.mean()
    assert behind_glass(np.array([at(20.0, 10.2, 3.4)])) == 1.0
    # Of what is lit by both, the moon's part; and never more than there is.
    steady = np.array([[0.4, 0.4, 0.4], [0.1, 0.1, 0.1], [0, 0, 0]], dtype=np.float32)
    night = np.array([[0.1, 0.1, 0.1], [0.2, 0.2, 0.2], [0, 0, 0]], dtype=np.float32)
    assert np.allclose(of_the_moon(steady, night).ravel(), [0.25, 1, 0])
    assert not of_the_moon(steady, None).any()
    # A wall as bright as it is far along, half of it in a shadow, with a stray sample in
    # each half: they go, and the slope and the edge of the shadow stay where they were.
    side = 24
    y, x = np.mgrid[:side, :side]
    wall = np.where(x < 12, 0.02, 0.5 + 0.01 * x)
    light, group = np.repeat(wall.ravel()[:, None], 3, axis=1), np.arange(side * side)
    first = (y * side + x)[:-1, :-1].ravel()
    square = [first, first + 1, first + side + 1, first, first + side + 1, first + side]
    order = np.stack(square, axis=1).ravel()
    stray = light.copy()
    stray[[5 * side + 4, 9 * side + 18]] = 9.0
    kept = calmed(stray.astype(np.float32), group, order)
    inner = ((y > 1) & (y < side - 2) & (x > 1) & (x < side - 2)).ravel()
    assert np.abs(kept - light)[inner].max() < 0.021, np.abs(kept - light)[inner].max()
    # A painted panel with a round edge along it: of its chips, down to the steel or to the
    # primer, only those of the edge stay, and the rest is as the paint beside them.
    panel = np.stack([x.ravel(), y.ravel(), 0 * x.ravel()], axis=1) * 0.02
    edge, ways = y.ravel() < 2, np.tile((0.0, 0.0, 1.0), (side * side, 1))
    ways[edge] = (0.0, -0.6, 0.8)
    for paint in ((0.05, 0.07, 0.10), (0.30, 0.03, 0.02)):
        colour, shine = np.tile(paint, (side * side, 1)), np.full((side * side, 3), 0.04)
        shine[y.ravel() < 3] = shine[5 * side + 4] = 0.26
        colour[9 * side + 18] = (0.09, 0.04, 0.03)
        sheets = (colour, shine, shine)
        colour, shine, _ = without_stray_chips(panel, ways, group, order, sheets)
        assert np.allclose(shine[edge], 0.26) and np.allclose(shine[~edge], 0.04), shine.max()
        assert np.allclose(colour, paint), (paint, colour.max())
        # Of what isn't painted, its colours are its own, and so is what is small.
        for size, most in ((1.0, 0.04), (0.1, 0.26)):
            found = without_stray_chips(panel * size, ways, group, order, sheets, False)
            assert np.isclose(found[1][~edge].max(), most), (size, found[1].max())
            assert np.allclose(found[0][9 * side + 18], (0.09, 0.04, 0.03)), found[0].max()
    # A metal is one all over.
    assert without_stray_chips(panel, ways, group, order, (colour, shine + 0.5))[1].min() > 0.5
    # A card with its two faces in the same place, each with corners of its own, and only the
    # one that is looked at with light; and another one a hair behind it.
    face = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], dtype="f4") * 0.1
    card = np.concatenate([face, face[::-1], face - (0, 0, 0.0008)])
    order = np.array([0, 1, 2, 0, 2, 3, 5, 6, 7, 5, 7, 4, 8, 9, 10, 8, 10, 11])
    light = np.repeat([0.0, 0.5, 0.2], 4)[:, None].repeat(3, axis=1)
    kept = without_doubles(card, order, light)
    assert kept.tolist() == order[6:].tolist(), kept
    # The S, turned any way: a place of it is where it was before.
    for degrees in (0, 45, 130, 260):
        verts, _faces = logo.mesh()
        c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
        x, y, z = verts.T * 0.0124
        told = np.array(stands(np.stack([x * c + z * s + 3, x * s - z * c + 1, y + 2], 1)))
        assert np.allclose(told[:3], (3, 1, 2), atol=1e-3), told
        assert np.allclose(told[3:] * 0.0124, (c, s, 0, 0, 0, 1), atol=1e-3), (degrees, told)
    # A sheet that looks west: whoever reads it has the south on their right.
    sheet = np.array([(2.0, y, z) for y in (1.1, 0.9) for z in (0.9, 1.2)])
    told = page(sheet, np.tile((-1.0, 0.0, 0.0), (4, 1)))
    assert np.allclose(told, [2.0, 1.1, 0.9, 0, -1, 0, 0, 0, 1]), told
    # All the flat glass is seen through, wherever it is; and what isn't told of is said.
    glass = {"diffuse": (0, 0, 0), "shine": (0, 0, 0), "glow": None, "piece": 0}
    kinds = {name: how_glazed(glass | {"name": name}) for name in ("hall pane", "server glass")}
    assert kinds == {"hall pane": PANE, "server glass": SMOKED}
    assert how_glazed(glass | {"name": "hall walnut", "diffuse": (0.1, 0.1, 0.1)}) == 0
    try:
        how_glazed(glass | {"name": "new glass"})
        raise AssertionError("glass nobody told of went by")
    except ValueError:
        pass
    # Two squares that share nothing, the first in triangles that don't share their corners.
    square = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 0, 0), (1, 1, 0), (0, 1, 0)], "f4")
    for kind in (1, 2):
        told = told_to_pilots(kind, np.concatenate([square, square + (5, 0, 0)]), np.arange(12))
        own, corner = told[:, 1], told[:, 2] * 512 - 1
        assert len(set(own[:6])) == len(set(own[6:])) == 1 and own[0] != own[6], own
        assert corner.tolist() == [0, 1, 3, 0, 3, 2] * 2, corner
        # As the engine reads them, and which kind it is is told by which side of 0.6 it is on.
        assert (cut.light_of(shared(told.astype(np.float32))) == told).all()
        assert (told[:, 0] > 0.6).all() == (kind == 2), told
    print("the lanterns have their bulb inside, a cloud knows what is the moon's, and")
    print("the teletype, where its paper is")


if __name__ == "__main__":
    check() if sys.argv[1:] == ["--check"] else main()
