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

import numpy as np

MAGIC = b"SILUX CASE 1\0\0\0\0"
KINDS = {"tiny": 1, "glass": 2}
MAPS = ("still", "diffuse", "shine", "normal")
# Drawn over the rest, though its light comes in its corners.
LIT_GLASS = ("valve glass", "valve inside", "foot glass", "big glass", "mica")
# Where the engine looks from, all round, for what the polished things near
# there reflect: in the air, never inside anything. Twelve at most.
MIRRORS = (
    # Between the two rows of valves, and in front of them.
    (-0.165, 0.107, 1.066), (-0.040, 0.107, 1.066), (0.085, 0.107, 1.066), (-0.110, 0.030, 1.075),
    # Over the keys, the switches and beside the paper.
    (-0.160, -0.110, 1.020), (0.050, -0.110, 1.020), (0.210, -0.100, 1.040), (0.270, 0.100, 1.150),
    # The rest of the case, and outside it.
    (0.0, -0.040, 1.270), (0.0, -0.700, 1.150), (0.0, 1.300, 1.500), (-1.5, 5.6, 1.500),
)  # fmt: skip
# Those whose normals were worked out leaning with their object.
LEANING = {
    "round light", "wide dark", "wide light", "accent key", "key ink", "key chalk", "cloth cable",
    "dark cable",
}  # fmt: skip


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


def corners(folder, about, sheets):
    shapes = np.load(folder / "shapes.npz")
    tiny = np.load(folder / "tiny.npz") if (folder / "tiny.npz").exists() else None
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
        if shape["sheet"] == "tiny" and tiny is not None:
            diffuse, shine = tiny[f"{small}-diffuse"], tiny[f"{small}-shine"]
            still, rough = tiny[f"{small}-still"], tiny[f"{small}-rough"][:, 0]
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
        sheet = sheets.index(shape["sheet"]) if kind == 0 else 0
        silver = shape.get("silver", (0.0, 0.0))
        inner = shape["name"].startswith("valve inside")
        flags = int(shape["name"] in LEANING) | 2 * ("silver" in shape) | 4 * inner
        flags |= 8 * (shape["name"] == "mica") | 16 * (shape["name"] == "smoked")
        flags |= 32 * (shape["name"] == "pane")
        table.append(struct.pack("<5I3f", first, len(used), kind, sheet, flags, *silver, 0.0))
        first, base = first + len(used), base + len(kept)
    return b"".join(vertices), b"".join(indices), b"".join(table), base, first


def painted(folder, sheet):
    """The four maps of a sheet: how big each one is, nothing if it isn't there
    yet, and their bytes."""
    found, sides = [], [0, 0, 0, 0]

    def load(name):
        path = folder / f"{sheet}-{name}.npy"
        return np.load(path) if path.exists() else None

    still, diffuse = load("still"), load("diffuse")
    shine, rough, normal = load("shine"), load("rough"), load("normal")
    if still is not None:
        sides[0] = still.shape[0]
        found.append(cleaned(still, diffuse).astype("<f2").tobytes())
    if diffuse is not None:
        sides[1] = diffuse.shape[0]
        found.append(bytes_of(curved(diffuse.astype(np.float32))).tobytes())
    if shine is not None and rough is not None:
        sides[2] = shine.shape[0]
        both = curved(shine.astype(np.float32))
        both[:, :, 3] = rough[:, :, 0]
        found.append(bytes_of(both).tobytes())
    if normal is not None:
        sides[3] = normal.shape[0]
        way = normal.astype(np.float32) * 2 - 1
        found.append(way.astype("<f2").tobytes())
    return sides, b"".join(found)


def main():
    folder = pathlib.Path(sys.argv[1])
    about = json.loads((folder / "shapes.json").read_text(encoding="utf-8"))
    shots = json.loads((folder / "shots.json").read_text(encoding="utf-8"))
    sheets = ["front", "machine", "case", "room"]
    vertices, indices, table, corners_made, corners_used = corners(folder, about, sheets)
    tones = np.load(folder / "tones.npy")
    with (folder / "case.part").open("wb") as file:
        file.write(MAGIC)
        head = (corners_made, corners_used, len(about), len(sheets), tones.shape[0], len(shots))
        file.write(struct.pack("<8I", *head, len(MIRRORS), 0))
        for shot in shots:
            file.write(struct.pack("<28f", *shot, *([0.0] * (28 - len(shot)))))
        for place in MIRRORS:
            file.write(struct.pack("<3f", *place))
        for part in (table, vertices, indices, tones.astype("<u2").tobytes()):
            file.write(part)
        for sheet in sheets:
            sides, pixels = painted(folder, sheet)
            file.write(struct.pack("<4I", *sides))
            file.write(pixels)
            print(f"{sheet}: {dict(zip(MAPS, sides))}, {len(pixels) / 1e6:.0f} MB")
    (folder / "case.part").replace(folder / "case.bin")
    size = (folder / "case.bin").stat().st_size / 1e6
    print(f"{corners_used // 3} triangles, {corners_made} corners, {size:.0f} MB")


if __name__ == "__main__":
    main()
