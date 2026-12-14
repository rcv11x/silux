"""A processor without turbo, held below its base by the system, says so.

A Dell Inspiron 1525's Core 2 Duo T5550 ran at 1.00 GHz: its policies'
`scaling_max_freq` were at 1 000 000 while `cpuinfo_max_freq` and
`bios_limit` said 1 833 000. Something in the system (TLP, cpupower, a
power profile) held it there. Silux has said «El kernel limita a X de los Y
del silicio» since 2026.12.8, measured against the silicon's turbo: a
processor without turbo had nothing to measure against, and said nothing.
Without turbo, the silicon's ceiling is its base.
"""

import unittest

from silux import render
from silux.model import Clocks
from tests.screens import section

DUMP = "core2-t5550"


class TestTheRule(unittest.TestCase):

    def test_without_turbo_the_base_is_the_silicons_ceiling(self):
        clocks = Clocks(base_hz=1_833_000_000, max_hz=1_000_000_000, turbo_supported=False)
        self.assertEqual(clocks.turbo_headroom_hz, 833_000_000)
        self.assertEqual(render.turbo_note(clocks),
                         render._("clock.turbo.capped").format(actual="1.00 GHz", max="1.83 GHz"))

    def test_at_its_base_nothing_is_said(self):
        clocks = Clocks(base_hz=1_833_000_000, max_hz=1_833_000_000, turbo_supported=False)
        self.assertIsNone(render.turbo_note(clocks))

    def test_the_names_rounding_is_no_cap(self):
        # A Core 2 Duo E7400: «@ 2.80GHz» in its name, 2 793 MHz its top
        # ACPI state. Not held back by anything.
        clocks = Clocks(base_hz=2_800_000_000, max_hz=2_793_000_000, turbo_supported=False)
        self.assertIsNone(clocks.turbo_headroom_hz)
        self.assertNotIn("El kernel limita", section("core2-e7400", "CPU"))

    def test_whether_it_has_turbo_unknown_says_nothing(self):
        # A base without knowing about turbo is no ceiling: the turbo may be
        # above it.
        clocks = Clocks(base_hz=1_833_000_000, max_hz=1_000_000_000)
        self.assertIsNone(render.turbo_note(clocks))


class TestTheInspiron(unittest.TestCase):

    def test_its_cpu_page_says_it(self):
        self.assertIn(render._("clock.turbo.capped").format(actual="1.00 GHz", max="1.83 GHz"),
                      section(DUMP, "CPU"))


if __name__ == "__main__":
    unittest.main()
