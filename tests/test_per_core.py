"""The terminal's «Per core»: no column none of the threads has, and a
thread at rest said where the clocks start.

Each thread ended in «—»: its temperature, which most processors only give
per core or per package. And «at rest» was pushed right, to where a clock's
unit ends, so it didn't read as the same column as «3.60 GHz».
"""

import dataclasses
import re
import unittest

from silux import cli, i18n
from tests.test_equipos import EQUIPOS, shared_snapshot

PLAIN = cli.Style(enabled=False)


def _per_core(snapshot) -> list[str]:
    lines = cli.dump(snapshot, PLAIN).splitlines()
    # What a mark there means goes on its line, after it.
    start = next(n for n, line in enumerate(lines)
                 if line.startswith(f"├─ {i18n._('cli.dump.percore')}"))
    block = []
    for line in lines[start + 1:]:
        if not line.strip():
            break
        block.append(line)
    return block


class TestPerCore(unittest.TestCase):

    def setUp(self):
        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language(i18n.TERMINAL)
        self.snapshot = shared_snapshot(EQUIPOS / "5800x3d-noviembre")

    def _with(self, **changes):
        cpu = self.snapshot.cpu
        first = dataclasses.replace(cpu.logical[0], **changes)
        return dataclasses.replace(self.snapshot, cpu=dataclasses.replace(
            cpu, logical=(first, *cpu.logical[1:])))

    def test_no_temperature_column_when_no_thread_has_one(self):
        self.assertTrue(all(t.temp_c is None for t in self.snapshot.cpu.logical))
        block = _per_core(self.snapshot)
        self.assertTrue(block)
        self.assertNotIn("—", "".join(block))

    def test_the_column_when_one_has_it(self):
        block = _per_core(self._with(temp_c=61.0))
        self.assertIn("61", block[0])
        self.assertIn("—", "".join(block))

    def test_at_rest_starts_where_the_clocks_start(self):
        block = _per_core(self._with(clock_at_rest=True, freq_hz=None,
                                     last_clock_hz=4_310_000_000))
        first = block[0]
        rest_at = first.index("4.31 GHz*")
        # The next cell of the same line, a clock, starts at the same place
        # within its cell.
        clocks = [m.start() for m in re.finditer(r"\d\.\d\d GHz ", first)]
        self.assertTrue(clocks)
        cell = len(first) // len(re.findall(r"CPU\d+", first))
        self.assertEqual(rest_at % cell, clocks[0] % cell)


if __name__ == "__main__":
    unittest.main()
