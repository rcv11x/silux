"""Puts what `to_engine.py` took out of Blender in the one file the engine
reads. It needs numpy, which Blender's own Python has:

    ../museo/blender/blender-5.2.6-linux-x64/5.2/python/bin/python3.13 \\
        tools/museum/pack_engine.py ../museo/motor

What isn't there yet is left out, and the engine does without it. This is the
workshop's format, for tonight: what is shipped will be glTF and KTX2.
"""

import ctypes
import json
import pathlib
import struct
import sys

import blocks
import numpy as np

MAGIC = b"SILUX CASE 2\0\0\0\0"
KINDS = {"tiny": 1, "glass": 2}
MAPS = ("still", "diffuse", "shine", "normal")
NOTHING = blocks.plain(0, b"")
# Drawn over the rest, though its light comes in its corners.
LIT_GLASS = ("valve glass", "valve inside", "foot glass", "big glass", "mica")
# What gives light of its own, brighter in some places than in others.
BURNS = ("heater", "cathode")
# How cloudy the glass foot of a valve is: `valve.materials`.
MILKY = 0.045
# Printed on something, and gone where it is worn: how much is left goes with
# its colour.
WORN = ("key ink", "key chalk")
# What only gives light, and the same all over: smaller than a point of the
# room's sheet, it goes in its corners.
LAMPS = ("exit", "exit mark", "standby")
# Where the engine looks from, all round, for what the polished things near
# there reflect: in the air, never inside anything. Sixteen at most.
MIRRORS = (
    # Between the two rows of valves, in front of them and by their tops.
    (-0.165, 0.107, 1.066), (-0.040, 0.107, 1.066), (0.085, 0.107, 1.066), (-0.110, 0.030, 1.075),
    (-0.120, 0.085, 1.185), (0.010, 0.085, 1.185),
    # Over the keys, the switches and beside the paper.
    (-0.160, -0.110, 1.020), (0.050, -0.110, 1.020), (0.210, -0.100, 1.040), (0.270, 0.100, 1.150),
    # The rest of the case, and before it.
    (0.0, -0.040, 1.270), (0.0, -0.700, 1.150),
)  # fmt: skip
# The same for the panes and the room, with the case taken away: what is so
# near a flat mirror would give away that it was drawn from somewhere else.
FAR_MIRRORS = ((0.0, 0.0, 1.100), (0.0, 1.300, 1.500), (-1.5, 5.6, 1.500))


def cleaned(light, diffuse=None):
    """Light without its grain, by the Open Image Denoise Blender carries. The
    colours it fell on tell it what is an edge and what is noise."""
    where = pathlib.Path(sys.executable).resolve().parents[3] / "lib" / "libOpenImageDenoise.so.2"
    lib = ctypes.CDLL(str(where))
    lib.oidnNewDevice.restype = lib.oidnNewFilter.restype = ctypes.c_void_p
    high, wide = light.shape[:2]
    noisy = np.ascontiguousarray(np.nan_to_num(light[:, :, :3]), dtype=np.float32)
    images = {b"color": noisy, b"output": np.empty_like(noisy)}
    if diffuse is not None:
        step = diffuse.shape[0] // high
        small = diffuse[:, :, :3].astype(np.float32)
        small = small.reshape(high, step, wide, step, 3).mean(axis=(1, 3))
        images[b"albedo"] = np.ascontiguousarray(np.clip(small, 0, 1), dtype=np.float32)
    device = ctypes.c_void_p(lib.oidnNewDevice(1))  # the processor
    lib.oidnCommitDevice(device)
    work = ctypes.c_void_p(lib.oidnNewFilter(device, b"RT"))
    for name, image in images.items():
        lib.oidnSetSharedFilterImage(
            work,
            name,
            image.ctypes.data_as(ctypes.c_void_p),
            3,  # three numbers to a point
            *(ctypes.c_size_t(n) for n in (wide, high, 0, 0, 0)),
        )
    lib.oidnSetFilterBool(work, b"hdr", ctypes.c_bool(True))
    lib.oidnCommitFilter(work)
    lib.oidnExecuteFilter(work)
    said = ctypes.c_char_p()
    if lib.oidnGetDeviceError(device, ctypes.byref(said)):
        raise RuntimeError(f"the light can't be cleaned: {said.value}")
    lib.oidnReleaseFilter(work)
    lib.oidnReleaseDevice(device)
    return np.concatenate([images[b"output"], np.ones((high, wide, 1), np.float32)], axis=2)


def curved(linear):
    """Eight bits spend themselves where the eye tells tones apart."""
    linear = np.clip(linear, 0, 1)
    return np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055)


def bytes_of(values):
    return np.clip(np.round(values * 255), 0, 255).astype(np.uint8)


def evened(values, group):
    """Each one, the mean of its group."""
    many = np.bincount(group)
    means = [np.bincount(group, column) / many for column in values.astype(np.float64).T]
    return np.stack(means, axis=1)[group]


def settled(values, group, points, triangles, times=3):
    """Light worked out corner by corner, without the grain that makes one
    differ from those beside it: each takes some of theirs, a few times. What
    faces another way is another corner, so no edge is crossed."""
    many = group.max() + 1
    each = np.stack([np.bincount(group, column, many) for column in values.T], axis=1)
    each /= np.bincount(group, minlength=many)[:, None]
    where = np.zeros((many, 3), np.float32)
    where[group] = points
    ends = group[triangles.reshape(-1, 3)]
    one, other = ends[:, [0, 1, 2]].ravel(), ends[:, [1, 2, 0]].ravel()
    one, other = np.concatenate([one, other]), np.concatenate([other, one])
    # The nearer, the more alike.
    near = 1 / (((where[one] - where[other]) ** 2).sum(axis=1) + 1e-10)
    beside = np.maximum(np.bincount(one, near, many), 1e-9)[:, None]
    for _ in range(times):
        around = [np.bincount(one, column[other] * near, many) for column in each.T]
        each = 0.5 * each + 0.5 * np.stack(around, axis=1) / beside
    return each[group]


def calmed(light, group, triangles, times=3):
    """Light worked out corner by corner, without its stray samples: a corner that got one
    is many times as bright as all those beside it, and on a wall or a ceiling, where they
    are a hand apart, it is a stain. Each is left no brighter than most of those round it,
    nor darker; where light really ends it ends as it did, and what goes little by little
    from more to less doesn't change. Its colour stays."""
    many = group.max() + 1
    each = np.stack([np.bincount(group, column, many) for column in light.T], axis=1)
    each /= np.bincount(group, minlength=many)[:, None]
    ends = group[triangles.reshape(-1, 3)]
    one, other = ends[:, [0, 1, 2]].ravel(), ends[:, [1, 2, 0]].ravel()
    pairs = np.concatenate([one * many + other, other * many + one])
    one, other = np.divmod(np.unique(pairs), many)
    how_many = np.bincount(one, minlength=many)
    begins = np.concatenate([[0], np.cumsum(how_many)[:-1]])
    some = how_many > 2
    for _ in range(times):
        bright = each.mean(axis=1)
        order = np.lexsort((bright[other], one))
        beside = bright[other][order]
        # The one a fourth of the way up and the one three fourths of it.
        low = beside[begins[some] + (how_many[some] - 1) // 4]
        high = beside[begins[some] + (3 * (how_many[some] - 1) + 3) // 4]
        now = bright[some]
        each[some] *= (np.clip(now, low, high) / np.maximum(now, 1e-9))[:, None]
    return each[group]


def inside(shape, points, mica, ways, light):
    """What the glass of a valve sees inside it, for its reflections: how wide
    it is, where it stands and how tall it is, as `valve.py` has it, and the
    light of its upper leaves of mica, in their middle and at their rim."""
    low, high = shape["silver"]
    tall = (high - low) / 0.095
    bottom = low - tall * 0.770
    tops = np.unique(points[points[:, 2] > points[:, 2].max() - 1e-4][:, :2].round(3), axis=0)
    away = np.linalg.norm(points[:, None, :2] - tops[None], axis=2).min(axis=1)
    radius = float(away.max())
    found = [radius, bottom, tall]
    level = np.where(ways[:, 2] > 0.5, (mica[:, 2] - bottom) / tall, 0.0)
    away = np.linalg.norm(mica[:, None, :2] - tops[None], axis=2).min(axis=1) / radius
    # The small leaf is over the middle of the big one.
    for low, high, near, far in ((0.700, 0.720, 0.1, 0.55), (0.660, 0.680, 0.55, 1.0)):
        ring = (level > low) & (level < high) & (away >= near) & (away <= far)
        found += (np.median(light[ring], axis=0) if ring.any() else np.zeros(3)).tolist()
    return found


def corners(folder, about, sheets):
    shapes = np.load(folder / "shapes.npz")
    tiny = np.load(folder / "tiny.npz") if (folder / "tiny.npz").exists() else None
    leaves = next((n for n, shape in enumerate(about) if shape["name"] == "mica"), None)
    if tiny is not None and leaves is not None:
        order = [shape["name"] for shape in about if shape["sheet"] == "tiny"]
        light = tiny[f"{order.index('mica')}-still"]
        leaves = (shapes[f"{leaves}-point"], shapes[f"{leaves}-normal"], light)
    cornered, theirs = None, []
    if (folder / "cornered.npz").exists():
        cornered = np.load(folder / "cornered.npz")
        theirs = cornered["names"].tolist()
    colours = json.loads((folder / "colours.json").read_text(encoding="utf-8"))
    vertices, indices, table, first, base, small = [], [], [], 0, 0, 0
    layout = np.dtype(
        [
            ("point", "<f4", 3),
            ("normal", "<i2", 4),
            ("place", "<u2", 2),
            ("diffuse", "u1", 4),
            ("shine", "u1", 4),
            ("still", "<f2", 4),
        ]
    )
    for n, shape in enumerate(about):
        count = len(shapes[f"{n}-point"])
        made = np.zeros(count, dtype=layout)
        made["point"] = shapes[f"{n}-point"]
        made["normal"][:, :3] = np.round(shapes[f"{n}-normal"] * 32767)
        if f"{n}-place" in shapes:
            made["place"] = np.round(np.clip(shapes[f"{n}-place"], 0, 1) * 65535)
        plain = colours.get(shape["name"], {})
        diffuse = np.tile(np.array(plain.get("diffuse", (0.2, 0.2, 0.2))), (count, 1))
        shine = np.tile(np.array(plain.get("shine", (0.04, 0.04, 0.04))), (count, 1))
        rough = np.full(count, plain.get("rough", 0.5))
        still = np.tile(np.array(plain.get("glow", (0.0, 0.0, 0.0))), (count, 1))
        lit = (tiny, small) if shape["sheet"] == "tiny" and tiny is not None else None
        if shape["sheet"] == "room" and shape["name"] in theirs:
            lit = (cornered, theirs.index(shape["name"]))
            made["normal"][cornered[f"{lit[1]}-turned"]] *= -1
        if lit:
            # Corners that are the same one were lit apart: joined, less grain.
            # Nothing is brighter than a filament: a corner that is, is a stray
            # ray, and through the lens it would be a hole.
            same = np.concatenate([made["point"].round(6), made["normal"][:, :3] // 64], axis=1)
            _, group = np.unique(same, axis=0, return_inverse=True)
            diffuse, shine, still, rough = (
                evened(np.minimum(lit[0][f"{lit[1]}-{name}"], 20.0), group.ravel())
                for name in ("diffuse", "shine", "still", "rough")
            )
            rough = rough[:, 0]
            if shape["name"] not in BURNS:
                still = settled(still, group.ravel(), made["point"], shapes[f"{n}-corner"])
        small += shape["sheet"] == "tiny"
        made["diffuse"][:, :3], made["diffuse"][:, 3] = bytes_of(curved(diffuse)), 255
        made["shine"][:, :3], made["shine"][:, 3] = bytes_of(curved(shine)), bytes_of(rough)
        made["still"][:, :3], made["still"][:, 3] = still, 1
        used = made[shapes[f"{n}-corner"]]
        kept, where = np.unique(
            used.view(np.dtype((np.void, layout.itemsize))), return_inverse=True
        )
        vertices.append(kept.tobytes())
        indices.append((where.ravel() + base).astype("<u4").tobytes())
        glass = shape["name"].startswith(LIT_GLASS)
        kind = 2 if glass else KINDS.get(shape["sheet"], 0)
        lamp = shape["name"] in LAMPS
        kind = 1 if lamp or (lit and not glass) else kind
        sheet = sheets.index(shape["sheet"]) if kind == 0 else 0
        silver = shape.get("silver", (0.0, 0.0))
        inner = shape["name"].startswith("valve inside")
        flags = int(lamp or lit is not None)
        flags |= 2 * ("silver" in shape) | 4 * inner
        flags |= 8 * (shape["name"] == "mica") | 16 * (shape["name"] == "smoked")
        flags |= 32 * (shape["name"] == "pane") | 64 * (shape["name"] == "amber lens")
        flags |= 128 * (shape["sheet"] == "room") | 512 * (shape["name"] in WORN)
        turn = shape["turn"]
        if "silver" in shape and tiny is not None and leaves is not None:
            # Glass has no painted normals: its place goes to what it sees.
            turn = inside(shape, made["point"], *leaves)
        elif shape["name"] == "foot glass":
            silver = (MILKY, 0.0)
        what = (first, len(used), kind, sheet, flags, *silver, 0.0, *turn)
        table.append(struct.pack("<5I12f", *what))
        first, base = first + len(used), base + len(kept)
    return b"".join(vertices), b"".join(indices), b"".join(table), base, first


def painted(folder, sheet):
    """The four maps of a sheet, each as `blocks.py` keeps it, or nothing where
    one isn't there yet."""
    found = [NOTHING] * len(MAPS)

    def load(name):
        path = folder / f"{sheet}-{name}.npy"
        return np.load(path) if path.exists() else None

    still, diffuse = load("still"), load("diffuse")
    shine, rough, normal = load("shine"), load("rough"), load("normal")
    if still is not None:
        found[0] = blocks.glow(cleaned(still, diffuse), 3)
    if diffuse is not None:
        both, left = curved(diffuse.astype(np.float32)), load("left")
        both[:, :, 3] = 1.0 if left is None else left[:, :, 0]
        found[1] = blocks.picture(bytes_of(both), 4, colour=True)
    if shine is not None and rough is not None:
        both = curved(shine.astype(np.float32))
        both[:, :, 3] = rough[:, :, 0]
        found[2] = blocks.picture(bytes_of(both), 4, colour=True)
    if normal is not None:
        # Ten bits for each way: a tenth of a degree, less than paint has. In
        # blocks there would be eight, and what shines would show it.
        ten = np.round(np.clip(normal[:, :, :3].astype(np.float32), 0, 1) * 1023).astype("<u4")
        there = (ten.max(axis=2) > 0).astype("<u4") * 3
        whole = ten[:, :, 0] | ten[:, :, 1] << 10 | ten[:, :, 2] << 20 | there << 30
        found[3] = blocks.plain(len(normal), whole.tobytes())
    return found


def main():
    folder = pathlib.Path(sys.argv[1])
    about = json.loads((folder / "shapes.json").read_text(encoding="utf-8"))
    shots = json.loads((folder / "shots.json").read_text(encoding="utf-8"))
    sheets = ["front", "machine", "case", "room"]
    vertices, indices, table, corners_made, corners_used = corners(folder, about, sheets)
    tones = np.load(folder / "tones.npy")
    pictures = {}
    for sheet in sheets:
        pictures[sheet] = painted(folder, sheet)
        sizes = [f"{what} {len(each) / 1e6:.0f}" for what, each in zip(MAPS, pictures[sheet])]
        print(f"{sheet}: {', '.join(sizes)} MB", flush=True)
    print(f"{corners_used // 3} triangles, {corners_made} corners")
    # By itself, in the room it was lit in, and for the museum, which has rooms of
    # its own.
    for name, without in (("case", ()), ("case-museum", ("room",))):
        with (folder / f"{name}.part").open("wb") as file:
            file.write(MAGIC)
            head = (corners_made, corners_used, len(about), len(sheets), tones.shape[0], len(shots))
            file.write(struct.pack("<8I", *head, len(MIRRORS), len(FAR_MIRRORS)))
            for shot in shots:
                file.write(struct.pack("<28f", *shot, *([0.0] * (28 - len(shot)))))
            for place in (*MIRRORS, *FAR_MIRRORS):
                file.write(struct.pack("<3f", *place))
            for part in (table, vertices, indices, tones.astype("<u2").tobytes()):
                file.write(part)
            for sheet in sheets:
                for each in [NOTHING] * len(MAPS) if sheet in without else pictures[sheet]:
                    file.write(each)
        (folder / f"{name}.part").replace(folder / f"{name}.bin")
        print(f"{name}.bin: {(folder / f'{name}.bin').stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
