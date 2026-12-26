"""How bright each moment of the round is seen, as an eye gets used to it: the
engine draws the round small, this looks at how much light there is in each
picture, and writes `exposures.json`, which `walk.brightness` reads.

    ../museo/blender/blender-5.2.6-linux-x64/5.2/python/bin/python3.13 \\
        tools/museum/exposure.py ENGINE CASE.bin MUSEUM.bin

An eye opens slowly and shuts sooner, it never makes a dark room as bright as a
lit one, and it is always a little late. Worked out once and kept with the
round, it is the same in every pass, whatever the card takes to draw it.
"""

import json
import math
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile

import numpy as np
from pack_museum import MAGIC, fountain
from walk import LENGTH

HERE = pathlib.Path(__file__).resolve().parent
SIZE, FPS = (384, 216), 4
# Of each picture of the round, how many numbers there are and which one this is.
TOLD, WHICH = 17, 14
# What the file begins with: which one it is and its twelve counts.
HEAD = 16 + 48
# How much of what is missing an eye makes up for; how bright it sees the usual
# picture; and how far it goes either way.
SHARE, USUAL, LEAST, MOST = 0.55, 2.15, 0.9, 3.3
# In seconds: how long it takes to open, and to shut.
OPENS, SHUTS = 2.6, 1.1
# What a stop more of exposure does to a picture's middle, in stops: the curve
# of the film is steeper than the light itself.
STEEP = 1.3


def where(file):
    """Where the round starts in the file, and how many pictures it has: see
    `pack_museum.main`."""
    file.seek(0)
    if file.read(16) != MAGIC:
        raise SystemExit("this museum was packed in another way: see `pack_museum.py`")
    counts = struct.unpack("<8I", file.read(32))
    mirrors, pictures = counts[3], counts[4]
    # The moon and its two, the switches, the rooms, the fountain and the mirrors.
    return HEAD + 4 * (8 + 6 + 16 + len(fountain()) + 3 * mirrors), pictures


def put(museum, stops):
    """The round in the file, seen as bright as `stops` says."""
    with museum.open("r+b") as file:
        start, count = where(file)
        # After the counts, the moon, the moment and the pictures a second.
        file.seek(HEAD + 4 * 7)
        fps = struct.unpack("<f", file.read(4))[0]
        file.seek(start)
        told = np.frombuffer(file.read(count * TOLD * 4), dtype="<f4").reshape(count, TOLD).copy()
        now = np.arange(count) / fps
        told[:, WHICH] = np.interp(now, np.arange(len(stops)) / FPS, stops)
        file.seek(start)
        file.write(told.tobytes())


def pictures(engine, case, museum):
    """The middle of each picture's light, in stops, as it is drawn now: what is
    in the middle counts more."""
    wide, high = SIZE
    x, y = np.meshgrid(np.linspace(-1, 1, wide), np.linspace(-1, 1, high))
    weight = np.exp(-(x**2 + y**2) * 0.9)
    weight /= weight.sum()
    found = []
    with tempfile.TemporaryDirectory() as folder:
        pipe = os.path.join(folder, "pictures")
        os.mkfifo(pipe)
        order = [engine, "--case", case, "--museum", str(museum), "--size", f"{wide}x{high}"]
        order += ["--round", f"0:{LENGTH:g}:{FPS}", "--out", pipe]
        with subprocess.Popen(order, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as run:
            with open(pipe, "rb") as frames:
                while len(raw := frames.read(wide * high * 4)) == wide * high * 4:
                    seen = np.frombuffer(raw, dtype=np.uint8).reshape(high, wide, 4)[..., :3] / 255
                    light = np.where(seen > 0.04045, ((seen + 0.055) / 1.055) ** 2.4, seen / 12.92)
                    grey = light @ np.array((0.2126, 0.7152, 0.0722))
                    found.append(float((np.log2(grey + 0.002) * weight).sum()))
            run.wait()
    return np.array(found)


def opened(wanted):
    """What an eye that is always behind sees with, wanting that."""
    now, found = wanted[0], []
    for each in wanted:
        slow = OPENS if each > now else SHUTS
        now += (each - now) * (1 - math.exp(-1 / FPS / slow))
        found.append(now)
    # Nothing in an eye starts or stops at once.
    reach = np.exp(-0.5 * (np.arange(-6, 7) / 2.4) ** 2)
    edged = np.pad(found, 6, mode="edge")
    return np.convolve(edged, reach / reach.sum(), mode="valid")


def main():
    engine, case, museum = sys.argv[1:4]
    into = HERE / "exposures.json"
    with tempfile.TemporaryDirectory(dir=pathlib.Path(museum).parent) as folder:
        copy = pathlib.Path(folder) / "museum.bin"
        shutil.copyfile(museum, copy)
        stops = np.full(int(LENGTH * FPS) + 1, USUAL)
        for turn in range(3):
            put(copy, stops)
            seen = pictures(engine, case, copy)
            stops = stops[: len(seen)]
            light = seen - STEEP * stops
            wanted = USUAL + SHARE * (np.median(light) - light) / STEEP
            fresh = opened(np.clip(wanted, LEAST, MOST))
            print(f"{turn + 1}: moved {np.abs(fresh - stops).max():.2f} stops at most", flush=True)
            stops = fresh
    told = {"a second": FPS, "stops": [round(float(v), 3) for v in stops]}
    into.write_text(json.dumps(told) + "\n", encoding="utf-8")
    for second in range(0, int(LENGTH), 6):
        k = second * FPS
        print(f"{second:4d} s: light {light[k]:6.2f}, seen at {stops[k]:.2f}")
    if len(sys.argv) > 4:
        put(pathlib.Path(sys.argv[4]), stops)


if __name__ == "__main__":
    main()
