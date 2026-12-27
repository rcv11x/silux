"""Whether anything in the round flashes as it shouldn't: it draws it small, sixty
pictures a second, and counts how many times each area goes from dark to light and
back within a second. None may do so more than three times. Like `pack_engine.py`, it
needs numpy:

    ../museo/blender/blender-5.2.6-linux-x64/5.2/python/bin/python3.13 \\
        tools/museum/flashes.py ENGINE CASE.bin MUSEUM.bin [FROM TO] [--ending]

`--views=FILE FROM TO` looks at another way through the museum: see `tour.py`.

What counts as a flash is what WCAG 2.2 says (2.3.1, "general flash"): two changes of
a tenth of the most light there can be, one against the other, where the darker one is
under 0.80. An area is a sixth of the picture each way, about a quarter of what one
looks at, and changes all at once: whatever goes by as one turns the head lights some
of it as it darkens the rest.
"""

import os
import subprocess
import sys
import tempfile

import numpy as np
from walk import LENGTH

# Any smaller, and what is thinner than a point would come and go by itself.
SIZE, CELL, FPS = (1024, 576), 32, 60
CHANGE, DARK, MOST = 0.10, 0.80, 3
# In cells: how many of them the picture has, and an area.
CELLS, AREA = (SIZE[1] // CELL, SIZE[0] // CELL), (3, 5)
# How much light each of the 256 steps of a screen is, and what each colour adds.
STEPS = np.arange(256) / 255
LINEAR = np.where(STEPS > 0.04045, ((STEPS + 0.055) / 1.055) ** 2.4, STEPS / 12.92)
OF_EACH = [(LINEAR * share).astype(np.float32) for share in (0.2126, 0.7152, 0.0722)]


def areas(light):
    """The light of every area there is, out of that of the points."""
    cells = light.reshape(CELLS[0], CELL, CELLS[1], CELL).mean(axis=(1, 3))
    total = np.pad(cells.cumsum(axis=0).cumsum(axis=1), ((1, 0), (1, 0)))
    h, w = AREA
    return (total[h:, w:] - total[:-h, w:] - total[h:, :-w] + total[:-h, :-w]) / (w * h)


def pictures(engine, case, museum, start, end, flags=()):
    """How much light each area has, from nought to one, picture by picture."""
    wide, high = SIZE
    with tempfile.TemporaryDirectory() as folder:
        pipe = os.path.join(folder, "pictures")
        os.mkfifo(pipe)
        order = [engine, "--case", case, "--museum", museum, "--size", f"{wide}x{high}"]
        order += ["--round", f"{start:g}:{end:g}:{FPS}", "--out", pipe, *flags]
        with subprocess.Popen(order, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as run:
            with open(pipe, "rb") as frames:
                while len(raw := frames.read(wide * high * 4)) == wide * high * 4:
                    seen = np.frombuffer(raw, dtype=np.uint8).reshape(high, wide, 4)
                    yield areas(sum(OF_EACH[k][seen[..., k]] for k in range(3)))
            run.wait()


class Counted:
    """The changes of each area. One begins where the last one ended, and only
    counts if it goes against it."""

    def __init__(self, first):
        self.low = self.high = first
        self.way = np.zeros(first.shape, dtype=np.int8)
        self.turns = []

    def add(self, now):
        self.low, self.high = np.minimum(self.low, now), np.maximum(self.high, now)
        up = (now - self.low >= CHANGE) & (self.low < DARK) & (self.way != 1)
        down = (self.high - now >= CHANGE) & (now < DARK) & (self.way != -1)
        turned = up | down
        self.way = np.where(up, 1, np.where(down, -1, self.way)).astype(np.int8)
        # What comes next is measured from here.
        self.low, self.high = np.where(turned, now, self.low), np.where(turned, now, self.high)
        self.turns = [*self.turns[-(FPS - 1) :], turned]
        # Two changes are a flash.
        return float(np.sum(self.turns, axis=0).max()) / 2


def main():
    flags = [word for word in sys.argv[1:] if word.startswith("--")]
    # A flag of the engine with its value, as `--views=FILE`.
    flags = [part for word in flags for part in word.split("=", 1)]
    words = [word for word in sys.argv[1:] if not word.startswith("--")]
    engine, case, museum = words[:3]
    start, end = (float(v) for v in words[3:5]) if len(words) > 4 else (0.0, LENGTH)
    counted, seen = None, []
    for light in pictures(engine, case, museum, start, end, flags):
        if counted is None:
            counted = Counted(light)
        seen.append(counted.add(light))
    if not seen:
        sys.exit("the engine gave no pictures")
    worst = int(np.argmax(seen))
    print(f"{len(seen) / FPS:.1f} s seen; at most, {seen[worst]:g} flashes in a second, at {start + worst / FPS:.1f} s")  # fmt: skip
    if seen[worst] > MOST:
        bad = sorted({round(start + n / FPS) for n, much in enumerate(seen) if much > MOST})
        sys.exit(f"too much flashing, by second: {bad}")


def check():
    """A lamp that blinks four times a second is caught; one that does it twice, one
    that goes on slowly, and columns one walks by, aren't."""
    wide, high = SIZE
    across = np.arange(wide)[None] + np.zeros((high, 1))
    lamps = {
        "four": lambda t: np.full((high, wide), 0.6 * ((t * 4) % 1 < 0.5)),
        "two": lambda t: np.full((high, wide), 0.6 * ((t * 2) % 1 < 0.5)),
        "slow": lambda t: np.full((high, wide), t / 3),
        "columns": lambda t: 0.4 * ((across / 48 + t * 6) % 1 < 0.5),
    }
    found = {}
    for name, wave in lamps.items():
        counted = Counted(areas(wave(0.0)))
        found[name] = max(counted.add(areas(wave(n / FPS))) for n in range(1, 150))
    assert found["four"] > MOST, found
    assert all(found[name] <= MOST for name in ("two", "slow", "columns")), found
    print("it catches what it should")


if __name__ == "__main__":
    check() if sys.argv[1:] == ["--check"] else main()
