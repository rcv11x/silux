"""Puts what `museum_to_engine.py` took out of Blender in the file the engine
reads beside the first case's. Like `pack_engine.py`, it needs numpy:

    ../museo/blender/blender-5.2.6-linux-x64/5.2/python/bin/python3.13 \\
        tools/museum/pack_museum.py ../museo/salas
"""

import json
import pathlib
import struct
import sys

import blocks
import numpy as np
import under_ink
from blocks import shared
from finishes import FINISHES, LINEN, OF_LINEN, OF_WALNUT, SHEETS, WALNUT
from pack_engine import bytes_of, curved, evened, settled
from plan import at

MAGIC = b"SILUX ROOMS 5\0\0\0"
# Which of the scenes this is, the first of those there may be, and which version of it.
# Any change to what there is in it takes the next number: results of two scenes, or of two
# versions, are never compared. While it is 0.x it is still being tested, and there is no
# official score; 1 will be the one that is closed and never touched again.
SCENE, VERSION = "museum", "0.2"
# How what goes in many pieces is told: see `scene.rs`.
FLOCK = 3
# How many numbers each lamp that changes has: see `lamps.rs`.
LAMP = 16
# As `common.glsl` has them.
OF_THE_ROOM, OF_THE_MUSEUM, GLOWS, PANE, WATER = 128, 1024, 4096, 32, 8192
FINISHED, SPLITS, PIECE, HANDLED, VELVET = 16384, 32768, 65536, 131072, 262144
LEATHER, CARD = 1048576, 8388608
# Whose grain is finer than its corners are apart: `case.frag` draws it.
OF_LEATHER = ("desk leather",)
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
# More light than this on a corner is a stray sample, but inside a lampshade.
MOST_LIGHT, BESIDE_A_BULB = 40.0, {"lamp inside": 400.0}
# Where no finger leaves a mark, nor a cloth.
UNTOUCHED = ("cushion velvet", "fan fluff")
# Two cheeks, each with its grain from front to back.
ACROSS = ("modem wood",)
# Newsprint hardly shines: a hand away from a bulb, the little that any varnish does is a
# veil that turns its black grey and its red pink.
PRINTED = ("news", "puzzle", "moon print")
# Only for what Blender draws: the engine throws its own sparks (`mishaps.rs`).
NOT_FOR_THE_ENGINE = ("flying embers",)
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


def corners(shapes, about):
    vertices, indices, table, first, base = [], [], [], 0, 0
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
        if shape["name"] == WRITTEN_ON:
            steady, later = (
                np.tile(np.percentile(a, 10, axis=0), (len(a), 1)) for a in (steady, later)
            )
        if shape["name"] == "newsprint":
            steady, later = under_ink.cleared(points, normals, steady, later)
        # What is one corner was lit once for each of its faces.
        most = BESIDE_A_BULB.get(shape["name"], MOST_LIGHT)
        same = np.concatenate([points.round(4), made["normal"][:, :3] // 256], axis=1)
        _, group = np.unique(same, axis=0, return_inverse=True)
        group = group.ravel()
        steady, later = (
            settled(evened(np.minimum(light, most), group), group, points, order, 2)
            for light in (steady, later)
        )
        flags = OF_THE_ROOM | OF_THE_MUSEUM | (PIECE if shape["piece"] else 0)
        flags |= CARD if shape["name"] in ("card enamel", "card print", "card accent") else 0
        kind, cloudy, split = 1, shape.get("cloudy"), shape.get("split", 0)
        if shape["glow"]:
            flags |= GLOWS
            # Not a light, but how it comes on.
            later = shapes[f"{n}-later"].astype(np.float32)
            steady = np.tile(np.array(shape["glow"], dtype=np.float32), (len(points), 1))
        elif shape["name"] == "grey pane":
            flags, kind = flags | PANE, 2
        elif cloudy is not None:
            kind = 2
        elif shape["name"] == "water":
            flags |= WATER
        # A sheet stays where it is in the room: what turns would slide under it.
        finish = None if shape["moves"] else FINISHES.get(shape["name"])
        sheet, told = 0, [0.0] * 9
        walnut = shape["name"] in OF_WALNUT
        if shape["piece"]:
            finish = WALNUT if walnut else LINEN if shape["name"] in OF_LINEN else None
        if "typed" in shape:
            split, told[:5] = shape["typed"], (*WRITTEN, EACH, letters)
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
        elif shape["name"] in UNTOUCHED:
            flags |= VELVET if shape["name"].endswith("velvet") else 0
        elif shape["piece"] and not shape["glow"] and not shape["moves"]:
            # On what turns it would stay behind.
            flags, sheet = flags | HANDLED, SHEETS.index("handled")
            flags |= LEATHER if shape["name"] in OF_LEATHER else 0
        made["later"] = shared(later)
        diffuse, shine, rough = (np.array(shape[what]) for what in ("diffuse", "shine", "rough"))
        if f"{n}-diffuse" in shapes:
            like = group * 0 if shape["name"].endswith(GRAINED) else group
            diffuse, shine, rough = (
                evened(shapes[f"{n}-{what}"].astype(np.float32), like)
                for what in ("diffuse", "shine", "rough")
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
        made["still"][:, :3], made["still"][:, 3] = steady, 1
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


def main():
    folder = pathlib.Path(sys.argv[1])
    told = json.loads((folder / "museum.json").read_text(encoding="utf-8"))
    ground = told["ground"]
    with np.load(folder / "museum.npz") as shapes:
        vertices, indices, table, made, used = corners(shapes, told["shapes"])
        tracks, poses = shapes["tracks"], shapes["poses"]
    lamps = [[*lamp, *[0.0] * (LAMP - len(lamp))] for lamp in told["lamps"]]

    def numbers(values):
        return np.array(values, dtype="<f4").tobytes()

    with (folder / "museum.part").open("wb") as file:
        file.write(MAGIC)
        going = sum(shape["name"] not in NOT_FOR_THE_ENGINE for shape in told["shapes"])
        counts = (made, used, going, len(MIRRORS), len(told["round"]))
        more = (len(ground["solid"]), len(ground["dry"]), len(SHEETS))
        file.write(struct.pack("<8I", *counts, *more))
        file.write(struct.pack("<4I", len(tracks), len(poses), len(lamps), len(told["sparks"])))
        file.write(numbers([*told["moon"], told["moment"], told["fps"]]))
        file.write(numbers(told["switches"]))
        file.write(numbers(ground["rooms"]))
        for part in (ground["water"], MIRRORS, told["round"], ground["solid"], ground["dry"]):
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


if __name__ == "__main__":
    main()
