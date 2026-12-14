"""The native module the suite loads is built from this tree's code.

On the night of 13 December the suite of one branch loaded another
branch's module through a shared .venv, and nothing said so: its tests
passed against code that wasn't the branch's. Now the module carries a sum
of `native/silux_bench/src/`, made when it is compiled (`build.rs`), and
this test makes the same sum of the tree that runs it (decided by the
author on 14 December).
"""

import pathlib
import unittest

SRC = pathlib.Path(__file__).resolve().parent.parent / "native" / "silux_bench" / "src"

FNV_OFFSET = 0xCBF29CE484222325
FNV_PRIME = 0x100000001B3


def source_sum(src: pathlib.Path) -> str:
    """FNV-1a, 64 bits, over each file's path (from `src`, with «/») and
    contents, in the paths' order, each followed by a zero byte: what
    build.rs computes."""
    value = FNV_OFFSET
    for path in sorted((p for p in src.rglob("*") if p.is_file()),
                       key=lambda p: p.relative_to(src).as_posix()):
        for chunk in (path.relative_to(src).as_posix().encode(), b"\0",
                      path.read_bytes(), b"\0"):
            for byte in chunk:
                value = ((value ^ byte) * FNV_PRIME) & 0xFFFFFFFFFFFFFFFF
    return f"{value:016x}"


class TestTheModule(unittest.TestCase):

    def test_it_is_built_from_this_tree(self):
        try:
            import silux_bench
        except ImportError:
            self.skipTest("silux_bench is not installed: the suite runs without it")
        self.assertEqual(silux_bench.SOURCE, source_sum(SRC),
                         "the installed silux_bench isn't built from this tree's "
                         "native/silux_bench/src: uv pip install ./native/silux_bench")

    def test_the_sum_changes_with_a_byte(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp)
            (src / "a").mkdir()
            (src / "a" / "lib.rs").write_text("fn main() {}\n")
            before = source_sum(src)
            (src / "a" / "lib.rs").write_text("fn main() { }\n")
            self.assertNotEqual(source_sum(src), before)


if __name__ == "__main__":
    unittest.main()
