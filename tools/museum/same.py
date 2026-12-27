"""Whether the round is always the same: it draws it twice at once, each time with the
engine started anew, and compares them picture by picture and point by point. Like
`pack_engine.py`, it needs numpy:

    ../museo/blender/blender-5.2.6-linux-x64/5.2/python/bin/python3.13 \\
        tools/museum/same.py ENGINE CASE.bin MUSEUM.bin [FROM TO] [--rays] [--ending]

`--views=FILE FROM TO` compares another way through the museum: see `tour.py`.

Without rays there can't be any difference. With them, a driver may sort what they can
meet in another order each time it starts, unless it is asked for the plain one, as
`building` does in `rays.rs`; and whatever depends on which of two things is met first
changes from one round to another. It only shows in some of the rounds, and in a few
points: one that comes out right proves little, so with rays run it half a dozen times.
"""

import subprocess
import sys

import numpy as np
from walk import LENGTH

SIZE, FPS = (1280, 720), 30
# How many of the pictures that differ are told one by one.
TOLD = 8


def pictures(run):
    """The pictures of an engine that is drawing, as they come."""
    wide, high = SIZE
    while len(raw := run.stdout.read(wide * high * 4)) == wide * high * 4:
        yield raw


def differs(one, other):
    """How many points of two pictures aren't the same, and by how many of the 255 steps."""
    seen = [np.frombuffer(raw, dtype=np.uint8).reshape(-1, 4).astype(np.int16) for raw in (one, other)]  # fmt: skip
    much = np.abs(seen[0] - seen[1]).max(axis=1)
    return int(np.count_nonzero(much)), int(much.max())


def compared(first, second):
    """How many pictures there are, and which ones differ. Neither may be shorter."""
    many, found = 0, []
    for one, other in zip(first, second, strict=True):
        if one != other:
            found.append((many, *differs(one, other)))
        many += 1
    return many, found


def main():
    flags = [word for word in sys.argv[1:] if word.startswith("--")]
    # A flag of the engine with its value, as `--views=FILE`.
    flags = [part for word in flags for part in word.split("=", 1)]
    words = [word for word in sys.argv[1:] if not word.startswith("--")]
    engine, case, museum = words[:3]
    start, end = (float(word) for word in words[3:5]) if len(words) > 4 else (0.0, LENGTH)
    order = [engine, "--case", case, "--museum", museum, "--size", "{}x{}".format(*SIZE)]
    order += ["--round", f"{start:g}:{end:g}:{FPS}", "--out", "/dev/stdout", *flags]
    runs = [
        subprocess.Popen(order, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) for _ in range(2)
    ]
    many, found = compared(*(pictures(run) for run in runs))
    if any(run.wait() for run in runs) or not many:
        sys.exit("the engine gave no pictures, or not all of them")
    print(f"{many} pictures seen twice; {len(found)} differ")
    for n, points, much in found[:TOLD]:
        print(f"  at {start + n / FPS:.2f} s: {points} points, by {much} of 255 at most")
    sys.exit(1 if found else 0)


def check():
    """One point that changes by one step in one picture is caught, and where; two rounds
    that are the same are the same; and one that ends before the other isn't let go."""
    wide, high = SIZE
    plain = np.full(wide * high * 4, 90, dtype=np.uint8)
    other = plain.copy()
    other[4 * 1234 + 1] += 1
    plain, other = plain.tobytes(), other.tobytes()
    assert compared([plain] * 3, [plain] * 3) == (3, [])
    assert compared([plain] * 3, [plain, plain, other]) == (3, [(2, 1, 1)])
    try:
        compared([plain] * 3, [plain] * 2)
    except ValueError:
        print("it catches what it should")
    else:
        raise AssertionError("a round that ends before the other one went by")


if __name__ == "__main__":
    check() if sys.argv[1:] == ["--check"] else main()
