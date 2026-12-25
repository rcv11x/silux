"""The passes of the light, kept as each one is done: an hour and a half of it isn't
worked out again because something stops it halfway.

    python3 tools/museum/passes.py      checks that it keeps them, and when it doesn't
"""

import pathlib
import sys
import tempfile
import zlib

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent


def made_by():
    """What the scripts that made the museum say, as a number: with another
    script, another museum."""
    files = {getattr(module, "__file__", None) for module in list(sys.modules.values())}
    mine = sorted(name for name in files if name and pathlib.Path(name).is_relative_to(HERE))
    found = 0
    for name in mine:
        found = zlib.crc32(pathlib.Path(name).read_bytes(), found)
    return found


class Passes:
    """In the museum's own folder, one file to each, until all of it is done."""

    def __init__(self, folder):
        self.folder, self.of, self.files = pathlib.Path(folder), made_by(), []

    def get(self, name, told, sizes, work):
        """What `work` gives, a list of arrays of three numbers as long as `sizes`
        says; or what it gave the last time, if what is `told` is still the same."""
        file = self.folder / f"pass-{name}.npz"
        self.files.append(file)
        mark = np.array([self.of, *told], dtype=np.int64)
        if file.exists():
            with np.load(file) as kept:
                if np.array_equal(kept["mark"], mark):
                    print(f"{name}: it was done", flush=True)
                    return np.split(kept["values"], np.cumsum(sizes)[:-1])
        found = work()
        # Whole or not at all: it can be stopped while it writes, too.
        half = file.with_name(f"half-{file.name}")
        np.savez(half, mark=mark, values=np.concatenate(found))
        half.replace(file)
        return found

    def over(self):
        """All of it is in the museum: they are no longer needed."""
        for file in self.files:
            file.unlink(missing_ok=True)


def check():
    sizes, worked = [2, 0, 3], []

    def work():
        worked.append(1)
        return [np.full((size, 3), k + 0.5, dtype=np.float32) for k, size in enumerate(sizes)]

    with tempfile.TemporaryDirectory() as folder:
        first = Passes(folder).get("lamps", (7, 768), sizes, work)
        passes = Passes(folder)
        again = passes.get("lamps", (7, 768), sizes, work)
        assert len(worked) == 1, "a pass that was done is worked out again"
        assert [len(a) for a in again] == sizes
        assert all(np.array_equal(a, b) for a, b in zip(first, again, strict=True))
        passes.get("lamps", (8, 768), sizes, work)
        assert len(worked) == 2, "other corners get the light of the ones before"
        passes.of += 1
        passes.get("lamps", (8, 768), sizes, work)
        assert len(worked) == 3, "another script gets the light of the one before"
        passes.over()
        assert not list(pathlib.Path(folder).iterdir()), "something is left behind"
    print("the passes are kept, and only while they are good")


if __name__ == "__main__":
    check()
