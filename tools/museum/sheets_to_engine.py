"""Makes the sheets the museum's floors, walls and ceilings repeat, for the
engine: `sheets.npz`, which `pack_museum.py` reads.

    tools/museum/blender.sh tools/museum/sheets_to_engine.py --out ../museo/salas

Half are scans, as they come. The slabs of marble, the terrazzo, the floor of
the computer room and its ceiling are put together here, for their joints to be
where those of the real ones are. Blender is only here to open the pictures.
"""

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bpy  # noqa: E402
import moon  # noqa: E402
import numpy as np  # noqa: E402
from finishes import SHEETS  # noqa: E402

# How many points to a side of a sheet: one of two metres has two to a millimetre. The joints
# and the frames below are told in points of one half as big, whatever this is.
SIDE = 4096
POINT = SIDE / 2048
SCANS = HERE.parents[2] / "museo" / "texturas"
LISTED = json.loads((HERE / "materials.json").read_text(encoding="utf-8"))["materials"]


def opened(path, side=SIDE):
    """A picture's numbers as they are written, its first row the lowest."""
    image = bpy.data.images.load(str(path))
    image.colorspace_settings.name = "Non-Color"
    if image.size[0] != image.size[1]:
        # Some are a few rows from being square.
        image.scale(side, side)
    wide, high = image.size
    values = np.empty(wide * high * 4, dtype=np.float32)
    image.pixels.foreach_get(values)
    bpy.data.images.remove(image)
    values = values.reshape(high, wide, 4)[:, :, :3]
    while values.shape[0] > side:
        values = (values[::2, ::2] + values[1::2, ::2] + values[::2, 1::2] + values[1::2, 1::2]) / 4
    return values


def linear(values):
    return np.where(values <= 0.04045, values / 12.92, ((values + 0.055) / 1.055) ** 2.4)


def scan(name, side=SIDE):
    # The ones in the list, that others of another size may be beside them.
    files = [file["name"] for file in LISTED[name]["files"]]
    (diffuse,), (bumps,), (rough,) = (
        [file for file in files if end in file] for end in ("_diff_", "_nor_gl_", "_rough_")
    )
    colour, lean, dull = (opened(SCANS / name / file, side) for file in (diffuse, bumps, rough))
    colour = linear(colour)
    if name == "painted_plaster_wall":
        colour = less_pitted(colour, side)
    return colour, lean[:, :, :2] * 2 - 1, dull[:, :, 0]


def less_pitted(colour, side, wide=0.005, metres=2.0, left=0.30):
    """A plaster whose pores, that somebody has painted over, are hardly darker than what is
    round them: its bumps already say that they are there, and with a cold light on them they
    were black spots. What is wider than a finger stays."""
    far = np.fft.fftfreq(side, metres / side)
    keeps = np.exp(-2 * (np.pi * wide) ** 2 * (far[None, :] ** 2 + far[:, None] ** 2))
    round_it = np.stack(
        [np.fft.ifft2(np.fft.fft2(colour[:, :, k]) * keeps).real for k in range(3)], axis=2
    )
    share = colour / np.maximum(round_it, 1e-4)
    return (round_it * np.where(share < 1, 1 - (1 - share) * left, share)).astype(np.float32)


def noise(rng, low, high, slope=1.0, stretch=1.0):
    """Clouds that join at the edges: the waves between `low` and `high` to a
    side, the fine ones fainter. From 0 to 1, more or less."""
    across = np.fft.fftfreq(SIDE, 1 / SIDE)
    # What goes on to the finest there was goes on to the finest there is.
    high = high * POINT if high >= 400 else high
    far = np.hypot(across[None, :] * stretch, across[:, None])
    kept = np.where((far >= low) & (far <= high), 1 / np.maximum(far, 1) ** slope, 0.0)
    waves = np.fft.ifft2(np.fft.fft2(rng.normal(size=(SIDE, SIDE))) * kept).real
    return np.clip(0.5 + waves / (4 * waves.std()), 0, 1).astype(np.float32)


def leaning(height, metres):
    """Which way a surface leans, out of how high it is, in metres."""
    step = 2 * metres / SIDE
    x = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / step
    y = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / step
    long = np.sqrt(x * x + y * y + 1)
    return np.stack([-x / long, -y / long], axis=2)


def to_joint(count):
    """How far each point is from the nearest joint of `count` tiles to a side,
    in points of a sheet of 2048, and which tile it is in."""
    tile = SIDE // count
    across = np.arange(SIDE) + 0.5
    near = np.minimum(across % tile, tile - across % tile) / POINT
    which = (across // tile).astype(int)
    return np.minimum(near[None, :], near[:, None]), which[:, None], which[None, :]


def slabs():
    """Four slabs of marble, each cut from another place of the scan."""
    rng = np.random.default_rng(20)
    folder = SCANS / "Marble012"
    marble = linear(opened(folder / "Marble012_4K-JPG_Color.jpg"))
    rough = opened(folder / "Marble012_4K-JPG_Roughness.jpg")[:, :, 0]
    half, colour, dull = SIDE // 2, np.empty((SIDE, SIDE, 3)), np.empty((SIDE, SIDE))
    for row in range(2):
        for column in range(2):
            y, x = rng.integers(0, SIDE, 2)
            place = np.s_[row * half : (row + 1) * half, column * half : (column + 1) * half]
            for whole, into in ((marble, colour), (rough, dull)):
                cut = np.roll(whole, (-y, -x), (0, 1))[:half, :half]
                into[place] = np.rot90(cut, row * 2 + column) * (0.92 + 0.05 * (row + 2 * column))
    away, *_ = to_joint(2)
    joint = 1 - np.clip((away - 1.5) / 1.5, 0, 1)
    colour *= 1 - 0.72 * joint[:, :, None]
    height = -0.0012 * (1 - np.clip(away / 5, 0, 1)) ** 2
    return colour, leaning(height, 2.4), np.clip(dull + 0.5 * joint, 0, 1)


def chips(rng, across):
    """Broken stone, `across` pieces to a side: how far each point is from the
    edge of the piece it is in, in parts of a piece, and which piece it is."""
    seeds = rng.uniform(0.08, 0.92, (across, across, 2))
    place = (np.arange(SIDE, dtype=np.float32) + 0.5) / SIDE * across
    cell = place.astype(int)
    inside = place - cell
    near, next_one = np.full((SIDE, SIDE), 9.0, np.float32), np.full((SIDE, SIDE), 9.0, np.float32)
    which = np.zeros((SIDE, SIDE), dtype=np.int32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            row, column = (cell[:, None] + dy) % across, (cell[None, :] + dx) % across
            seed = seeds[row, column]
            away = np.hypot(
                dy + seed[:, :, 0] - inside[:, None], dx + seed[:, :, 1] - inside[None, :]
            ).astype(np.float32)
            closer = away < near
            next_one = np.where(closer, near, np.minimum(next_one, away))
            which = np.where(closer, row * across + column, which)
            near = np.where(closer, away, near)
    return (next_one - near) / 2, which


def terrazzo():
    """Chips of marble of three sizes in cement, ground flat and waxed, with a
    strip of brass every metre."""
    rng = np.random.default_rng(1932)
    tones = np.array(
        [[0.62, 0.55, 0.43], [0.52, 0.50, 0.46], [0.30, 0.31, 0.28], [0.42, 0.28, 0.17],
         [0.70, 0.66, 0.58], [0.10, 0.10, 0.09], [0.36, 0.22, 0.16]]
    )  # fmt: skip
    colour = np.empty((SIDE, SIDE, 3), dtype=np.float32)
    colour[:] = (0.40, 0.36, 0.29)
    colour *= (0.85 + 0.30 * noise(rng, 20, 900, 0.4))[:, :, None]
    # The smallest first: the big ones are set over them.
    for across, kept, gap in ((420, 0.55, 0.10), (190, 0.50, 0.10), (84, 0.42, 0.07)):
        edge, which = chips(rng, across)
        there = rng.random(across * across) < kept
        shares = (0.24, 0.24, 0.14, 0.12, 0.16, 0.05, 0.05)
        own = tones[rng.choice(len(tones), across * across, p=shares)]
        own = own * rng.uniform(0.80, 1.15, (across * across, 1))
        sharp = np.clip((edge - gap) * SIDE / across / 1.2, 0, 1) * there[which]
        colour += (own[which] - colour) * sharp[:, :, None]
    away, *_ = to_joint(2)
    brass = np.clip(3.2 - away, 0, 1)
    colour += (np.array([0.50, 0.36, 0.15]) - colour) * brass[:, :, None]
    worn = noise(rng, 2, 60, 1.3)
    height = -0.0004 * np.clip(1 - np.abs(away - 3.4) / 1.2, 0, 1)
    return colour, leaning(height, 2.0), 0.20 + 0.16 * worn - 0.05 * brass


def computer_floor():
    """Tiles of 60 cm that lift out, with their dark edge. Their grain goes one
    way in one and the other way in the next."""
    rng = np.random.default_rng(60)
    away, row, column = to_joint(4)
    grain = noise(rng, 6, 500, 0.7, 5.0)
    grain = np.where((row + column) % 2 == 0, grain, grain.T)
    flecks = noise(rng, 60, 700, 0.1)
    tone = rng.uniform(0.90, 1.06, (4, 4))[row, column]
    grey = (0.80 + 0.40 * grain) * tone * (1 - 0.45 * (flecks > 0.86)) * (1 + 0.25 * (flecks < 0.1))
    colour = grey[:, :, None] * np.array([1.0, 1.0, 0.95])
    edge = np.clip((away - 2.0) / 1.2, 0, 1)
    colour *= 0.10 + 0.90 * edge[:, :, None]
    # Where feet and wheels have dulled the wax.
    worn = noise(rng, 2, 40, 1.2)
    rough = 0.22 + 0.22 * worn + 0.10 * grain
    # None is quite level with the ones beside it.
    lean = rng.normal(0, 0.0016, (4, 4, 2))[row, column]
    height = -0.0010 * (1 - np.clip(away / 3.5, 0, 1))
    return colour, leaning(height, 2.4) + lean, np.where(edge < 0.5, 0.6, rough)


def acoustic_tiles():
    """Tiles of pressed fibre with their little holes, in a white frame."""
    rng = np.random.default_rng(4)
    away, row, column = to_joint(4)
    frame, tile, reach = 10, SIDE // 4, int(5 * POINT)
    height = 0.0005 * noise(rng, 40, 600, 0.6)
    dark = np.ones((SIDE, SIDE))
    ys, xs = np.mgrid[-reach : reach + 1, -reach : reach + 1]
    one = np.zeros((tile, tile))
    inside = int((frame + 8) * POINT)
    for _ in range(1500):
        y, x, r = *rng.integers(inside, tile - inside, 2), rng.uniform(1.0, 3.2) * POINT
        # Punched in a hurry: none is quite round.
        far = np.hypot(ys * rng.uniform(0.85, 1.15), xs)
        hole = np.clip(r + 0.5 - far, 0, 1)
        place = np.s_[y - reach : y + reach + 1, x - reach : x + reach + 1]
        one[place] = np.maximum(one[place], hole)
    for r in range(4):
        for c in range(4):
            part = np.rot90(one, rng.integers(4))
            dark[r * tile : (r + 1) * tile, c * tile : (c + 1) * tile] = 1 - 0.80 * part
    on_frame = away < frame
    tone = rng.uniform(0.90, 1.05, (4, 4))[row, column] * (0.94 + 0.12 * noise(rng, 2, 20, 1.0))
    grey = np.where(on_frame, 1.12, tone * dark)
    grey *= 1 - 0.65 * np.clip(1 - np.abs(away - frame) / 1.5, 0, 1)
    height -= 0.0030 * (1 - dark) + np.where(on_frame, 0.0, 0.0040)
    colour = grey[:, :, None] * np.array([1.0, 0.99, 0.95])
    return colour, leaning(height, 2.4), np.where(on_frame, 0.45, 0.95)


def linen():
    """The threads of a dyed cloth: the scan is of a raw one, and the dye takes
    more in some threads than in others, as in `surfaces.lining`."""
    colour, lean, rough = scan("rough_linen", 2048)
    grey = np.clip((colour @ (0.2126, 0.7152, 0.0722) - 0.15) / 0.65, 0, 1)
    return np.repeat((0.35 + 1.85 * grey)[:, :, None], 3, axis=2), lean, np.full_like(rough, 0.95)


MADE = {
    "linen": linen,
    "slabs": slabs,
    "terrazzo": terrazzo,
    "computer floor": computer_floor,
    "acoustic tiles": acoustic_tiles,
}


def wafer(side=1024):
    """The processor `pieces/wafer.py` draws, as it is: what colour each part
    has, and how far apart its lines are, across and up, with how much light
    they send."""
    from pieces.wafer import _plan

    lines, colour = _plan()
    found = []
    for image, curved in ((colour, True), (lines, False)):
        wide, high = image.size
        values = np.empty(wide * high * 4, dtype=np.float32)
        image.pixels.foreach_get(values)
        values = values.reshape(high, wide, 4)[:, :, :3]
        # The nearest, never one between two kinds.
        rows = ((np.arange(side) + 0.5) * high / side).astype(int)
        columns = ((np.arange(side) + 0.5) * wide / side).astype(int)
        values = np.clip(values[rows][:, columns], 0, 1)
        if curved:
            low = values * 12.92
            values = np.where(values <= 0.0031308, low, 1.055 * values ** (1 / 2.4) - 0.055)
        found.append(np.round(values * 255).astype(np.uint8))
    return found


def handled(metres=0.24, side=2048):
    """What is on every piece and too fine for its corners to carry: hairlines
    and the grease of fingers, as much more or less than usual, and dust. The
    same scans and the same dust as `surfaces.py`, `metres` to a side."""
    marks = opened(SCANS / "Scratches005" / "Scratches005_2K-JPG_Opacity.jpg", side)[:, :, 0]
    grease = SCANS / "Fingerprints002" / "Fingerprints002_4K-JPG_Opacity.jpg"
    grease = opened(grease, side)[:, :, 0]
    rng = np.random.default_rng(24)
    dust = np.zeros((side, side), dtype=np.float32)
    point = metres / side

    def speck(x, y, radius, much):
        reach = int(radius + 2)
        rows, columns = (int(c) + np.arange(-reach, reach + 1) for c in (y, x))
        far = np.hypot(columns[None, :] - x, rows[:, None] - y)
        there = np.ix_(rows % side, columns % side)
        dust[there] = np.maximum(dust[there], much * np.clip(radius + 0.5 - far, 0, 1))

    for cell, biggest in ((0.0016, 0.20), (0.0050, 0.13)):
        for _ in range(int((metres / cell) ** 2)):
            radius = rng.uniform() ** 5 * biggest * cell / point
            if radius > 0.25:
                speck(*rng.uniform(0, side, 2), radius, rng.uniform(0.35, 1.0))
    # A few hairs, none of them straight.
    for _ in range(16):
        x, y, way = *rng.uniform(0, side, 2), rng.uniform(0, 2 * np.pi)
        turn = rng.normal(0, 0.02)
        for _ in range(int(rng.uniform(0.003, 0.009) / point)):
            speck(x, y, 0.6, 0.45)
            way, turn = way + turn, turn + rng.normal(0, 0.004)
            x, y = x + np.cos(way), y + np.sin(way)
    told = np.dstack([0.5 + (marks - marks.mean()) / 2, 0.5 + (grease - grease.mean()) / 2, dust])
    # Of colour it has none.
    return np.full((4, 4, 3), 128, np.uint8), np.round(np.clip(told, 0, 1) * 255).astype(np.uint8)


def moon_sheet(side=512):
    """The moon of the round's night. Of how it leans it has nothing to say."""
    seen = np.clip(moon.near_side(moon.chart(), side, moon.BEFORE, moon.LEANS), 0, 1)
    curved = np.where(seen <= 0.0031308, seen * 12.92, 1.055 * seen ** (1 / 2.4) - 0.055)
    return np.round(curved * 255).astype(np.uint8), np.full((4, 4, 3), 128, np.uint8)


# Those that aren't a finish keep the colours they have.
AS_THEY_ARE = {"wafer": wafer, "handled": handled, "moon": moon_sheet}


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("--only", choices=SHEETS, help="and leave the others as they are")
    args = parser.parse_args(argv)
    folder = pathlib.Path(args.out).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    found = {}
    if args.only:
        with np.load(folder / "sheets.npz") as before:
            found = dict(before)
    for name in [args.only] if args.only else SHEETS:
        if name in AS_THEY_ARE:
            made = AS_THEY_ARE[name]()
            found[f"{name}-colour"], found[f"{name}-touch"] = made
            continue
        colour, lean, rough = MADE[name]() if name in MADE else scan(name)
        # Its middle comes out: each finish has its own.
        middle = colour.mean(axis=(0, 1))
        colour = np.clip(colour / middle * 0.36, 0, 1)
        curved = np.where(colour <= 0.0031308, colour * 12.92, 1.055 * colour ** (1 / 2.4) - 0.055)
        found[f"{name}-colour"] = np.round(curved * 255).astype(np.uint8)
        # Half of what it changes: what shines too much here and there, seen
        # from afar, is only noise.
        dull = np.clip(np.sqrt(rough / rough.mean()) * 0.5, 0, 1)
        told = np.dstack([lean * 0.5 + 0.5, dull])
        found[f"{name}-touch"] = np.round(np.clip(told, 0, 1) * 255).astype(np.uint8)
        print(f"{name}: {middle.round(3)}, rough {rough.mean():.2f}", flush=True)
    np.savez(folder / "sheets.npz", **found)


if __name__ == "__main__":
    main()
