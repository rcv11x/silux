"""An AMD's «Maximum (silicon)» is the boost its sheet gives.

The kernel works an AMD's ceiling out from the firmware's CPPC figures
(amd-pstate's `amd_pstate_max_freq`), and on every dump with one it comes
out 1 to 2 % above the boost AMD gives (December 2026): 4.55 GHz for a
5800X3D AMD sells at 4.5. The row shows AMD's, from amd.com, and the
tooltip the kernel's, saying the kernel works it out.
"""

import unittest

from silux import render
from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot


def _type(dump):
    return shared_snapshot(EQUIPOS / dump).cpu.types[0]


class TestTheSheets(unittest.TestCase):

    def test_an_amd_with_a_sheet_shows_its_boost(self):
        value, tip = render.silicon_ceiling(_type("5800x3d"))
        self.assertEqual(value, _("cpu.clock.maxsilicon.sheet").format(
            clock=render.hz(4_500_000_000)))
        self.assertEqual(tip, _("cpu.tip.maxsilicon.kernel").format(
            clock=render.hz(_type("5800x3d").clocks.max_turbo_hz)))

    def test_on_the_cpu_page(self):
        self.assertIn(f"- {_('cpu.clock.maxsilicon')}: "
                      + _("cpu.clock.maxsilicon.sheet").format(clock=render.hz(4_500_000_000)),
                      section("5800x3d", "CPU"))

    def test_without_a_sheet_as_it_is_read(self):
        """A Steam Deck's APU isn't on amd.com."""
        cpu_type = _type("custom-apu-0405")
        self.assertEqual(render.silicon_ceiling(cpu_type), (render.clock_and_multiplier(
            cpu_type.clocks.max_turbo_hz, cpu_type.clocks.max_turbo_multiplier), ""))

    def test_an_intel_as_it_is_read(self):
        cpu_type = _type("i5-10400")
        self.assertEqual(render.silicon_ceiling(cpu_type)[1], "")


if __name__ == "__main__":
    unittest.main()
