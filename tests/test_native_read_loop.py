"""The L1 read reaches its peak on Intel only if each load's address is one
register: Skylake's cores split an AVX XOR whose load adds two, and the loop
stays short of what the L1 gives. The compiler may write it either way from
the same Rust, and no test of speed can tell on the CI's machines, so the
machine code of the installed module is read.
"""

import pathlib
import platform
import re
import shutil
import subprocess
import unittest

# The dispatched read loops, as `native/silux_bench/src/memory/kernels.rs`
# names them. SSE2's comes from the same macro, but goes inside its caller
# and has no name of its own.
LOOPS = ("read_avx2", "read_avx512")
# An XOR of vectors that loads from memory, and its address: AT&T syntax,
# «vpxor 0x20(%rdi,%rax,1),%ymm1,%ymm1».
XOR_OF_A_LOAD = re.compile(r"\bv?p?xor\w*\s+[-0-9a-fx]*\((?P<address>[^)]*)\),\s*%[xyz]mm")


def loads(disassembly: str) -> dict[str, list[str]]:
    """The address of every XOR that loads, by the read loop it is in."""
    found: dict[str, list[str]] = {}
    inside = None
    for line in disassembly.splitlines():
        if line.endswith(">:"):
            inside = next((loop for loop in LOOPS if loop in line), None)
            if inside is not None:
                found[inside] = []
        elif inside is not None and (match := XOR_OF_A_LOAD.search(line)):
            found[inside].append(match["address"])
    return found


class TestTheReadLoop(unittest.TestCase):

    @unittest.skipUnless(platform.machine() == "x86_64", "the loops are x86-64's")
    def test_no_load_has_two_registers_in_its_address(self):
        try:
            import silux_bench
        except ImportError:
            self.skipTest("silux_bench is not installed: the suite runs without it")
        if shutil.which("objdump") is None:
            self.skipTest("needs objdump (binutils)")
        package = pathlib.Path(silux_bench.__file__)
        module = package if package.suffix == ".so" else next(package.parent.glob("*.so"))
        code = subprocess.run(["objdump", "-d", "--no-show-raw-insn", str(module)],
                              capture_output=True, text=True, check=True, timeout=120).stdout
        found = loads(code)
        for loop in LOOPS:
            with self.subTest(loop=loop):
                # 256 bytes a trip: eight loads of 32, or four of 64.
                self.assertGreaterEqual(
                    len(found.get(loop, ())), 4,
                    f"{loop}'s loads aren't in {module}: without its symbols, or "
                    "inside another function, this test can't see them")
                self.assertEqual([a for a in found[loop] if "," in a], [])

    def test_it_tells_the_two_apart(self):
        before = ("00000000000e8890 <_ZN11silux_bench6memory7kernels3x869read_avx217hE>:\n"
                  "   e88b5:\tvpxor  0x20(%rdi,%rax,1),%ymm1,%ymm1\n"
                  "   e88f6:\tvpxor  %ymm3,%ymm2,%ymm2\n")
        after = before.replace("(%rdi,%rax,1)", "(%rdi)")
        self.assertEqual(loads(before), {"read_avx2": ["%rdi,%rax,1"]})
        self.assertEqual(loads(after), {"read_avx2": ["%rdi"]})


if __name__ == "__main__":
    unittest.main()
