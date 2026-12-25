"""An AMD's «Maximum (silicon)» is the boost its sheet gives.

The kernel works an AMD's ceiling out from the firmware's CPPC figures
(amd-pstate's `amd_pstate_max_freq`), and on every dump with one it comes
out 1 to 2 % above the boost AMD gives (December 2026): 4.55 GHz for a
5800X3D AMD sells at 4.5. The row shows AMD's, from amd.com, and the
tooltip the kernel's, saying the kernel works it out.
"""

import unittest

from silux import cli, render
from silux.i18n import _
from silux.ui import tarjeta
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

    def test_the_note_and_the_range_say_the_same_as_the_row(self):
        """A 5700X3D with turbo off gave three: 4.10 GHz in the row, «the
        silicon would reach 3.41 GHz» below it and «555 MHz – 3.41 GHz» under
        the clock."""
        dump, boost = "ryzen7-5700x3d", render.hz(4_100_000_000)
        cpu_type = _type(dump)
        self.assertLess(cpu_type.clocks.max_turbo_hz, 3_500_000_000)
        page = section(dump, "CPU")
        self.assertIn(_("clock.turbo.off").format(max=boost), page)
        self.assertIn(f"{render.hz(cpu_type.clocks.min_hz)} – {boost}", page)
        self.assertNotIn(render.hz(cpu_type.clocks.max_turbo_hz), page)
        terminal = " ".join(cli.dump(shared_snapshot(EQUIPOS / dump), cli.Style(False)).split())
        self.assertIn(_("clock.turbo.off").format(max=boost), terminal)
        card = " ".join(" ".join(row) for row in tarjeta._fila(shared_snapshot(EQUIPOS / dump)))
        self.assertIn(boost, card)

    def test_the_range_never_ends_below_what_the_kernel_allows(self):
        """A 5800X3D goes to 4.55 GHz, past the 4.50 AMD gives; and a base
        set by hand can be past the boost."""
        for dump in ("5800x3d", "ryzen3-3100"):
            with self.subTest(dump=dump):
                cpu_type = _type(dump)
                self.assertGreaterEqual(render.highest_clock_hz(cpu_type) or 0,
                                        cpu_type.clocks.max_hz or 0)
        self.assertEqual(render.highest_clock_hz(_type("5800x3d")), _type("5800x3d").clocks.max_hz)

    def test_without_a_sheet_the_one_read_stays(self):
        clocks = _type("i5-10400").clocks
        self.assertEqual(render.silicon_hz(_type("i5-10400")), clocks.max_turbo_hz)
        self.assertEqual(render.turbo_note(clocks, render.silicon_hz(_type("i5-10400"))),
                         render.turbo_note(clocks))

    def test_an_intel_as_it_is_read(self):
        cpu_type = _type("i5-10400")
        self.assertEqual(render.silicon_ceiling(cpu_type)[1], "")


if __name__ == "__main__":
    unittest.main()
