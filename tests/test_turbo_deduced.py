"""Turbo deduced from the clock, where no driver has a switch to read.

An X570's Ryzen 9 3900X ran without a frequency driver (December 2026), and
said «Turbo: —»: no `cpufreq/boost` nor `no_turbo` to read. Its threads
worked at 4.22 GHz, above the 3.80 GHz base AMD gives it: only turbo goes
there. Said as deduced, and from what.
"""

import dataclasses
import unittest

from silux import render
from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "ryzen9-3900x"


def _type(dump):
    snapshot = shared_snapshot(EQUIPOS / dump)
    return snapshot.cpu.types[0]


class TestFromTheClock(unittest.TestCase):

    def test_above_the_sheets_base_it_is_on(self):
        cpu_type = _type(DUMP)
        tip = render.turbo_deduction(cpu_type.clocks, cpu_type.brand,
                                     cpu_type.clocks.current_hz)
        self.assertEqual(tip, _("cpu.tip.turbo.deduced").format(
            clock=render.hz(cpu_type.clocks.current_hz), base=render.hz(3_800_000_000)))

    def test_at_the_base_nothing_is_deduced(self):
        cpu_type = _type(DUMP)
        self.assertIsNone(render.turbo_deduction(cpu_type.clocks, cpu_type.brand,
                                                 3_800_000_000))

    def test_with_a_switch_to_read_it_is_read(self):
        cpu_type = _type("5800x3d")
        self.assertIsNotNone(cpu_type.clocks.turbo_enabled)
        self.assertIsNone(render.turbo_deduction(cpu_type.clocks, cpu_type.brand,
                                                 5_000_000_000))

    def test_a_part_without_turbo_has_none(self):
        cpu_type = _type(DUMP)
        clocks = dataclasses.replace(cpu_type.clocks, turbo_supported=False)
        self.assertIsNone(render.turbo_deduction(clocks, cpu_type.brand, 4_500_000_000))

    def test_on_the_cpu_page(self):
        self.assertIn(f"- {_('cpu.clock.turbo')}: {_('cpu.turbo.deduced')}",
                      section(DUMP, "CPU"))


if __name__ == "__main__":
    unittest.main()
