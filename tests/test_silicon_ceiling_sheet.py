"""An AMD's «Maximum (silicon)» is the boost its sheet gives.

The kernel works an AMD's ceiling out from the firmware's CPPC figures
(amd-pstate's `amd_pstate_max_freq`), and it rarely matches the boost AMD
gives: 4.55 GHz for a 5800X3D AMD sells at 4.5, 3.41 for a 5700X3D at 4.1. The row shows AMD's, from amd.com, and the
tooltip the kernel's, saying the kernel works it out.
"""

import dataclasses
import json
import pathlib
import unittest

from silux import cli, db, render, report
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

    def test_held_back_with_the_turbo_on_says_the_row_s_too(self):
        """A Ryzen 3 4100 held at 3.80 GHz: 4.00 GHz in the row, and «of the
        4.11 GHz the silicon can do» below it."""
        dump = "ryzen3-4100"
        clocks = _type(dump).clocks
        self.assertGreater(clocks.max_turbo_hz, 4_000_000_000)
        note = _("clock.turbo.capped").format(actual=render.hz(clocks.max_hz),
                                              max=render.hz(4_000_000_000))
        self.assertIn(note, section(dump, "CPU"))
        self.assertIn(note, " ".join(cli.dump(shared_snapshot(EQUIPOS / dump),
                                              cli.Style(False)).split()))
        # At AMD's own boost nothing is held back, whatever CPPC's sum gives.
        at_boost = dataclasses.replace(clocks, max_hz=4_000_000_000)
        self.assertIsNotNone(at_boost.turbo_headroom_hz)
        self.assertIsNone(render.turbo_note(at_boost, 4_000_000_000))

    def test_the_short_report_says_it_too(self):
        # The kernel gives the last one none, and the row has AMD's.
        for dump, boost in (("ryzen7-5700x3d", 4_100_000_000), ("ryzen3-4100", 4_000_000_000),
                            ("ryzen7-5700u", 4_300_000_000)):
            with self.subTest(dump=dump):
                self.assertIn(f"máx silicio {render.hz(boost)} · según AMD · bus",
                              report.build(shared_snapshot(EQUIPOS / dump), anonymous=True))

    def test_the_short_report_says_whose_it_is_only_when_it_is_amds(self):
        """Without it, a 5800X3D's kernel goes past «the silicon» on the same
        line, and so does a Ryzen 3 3100's base, set by hand."""
        for dump in ("5800x3d", "ryzen3-3100"):
            with self.subTest(dump=dump):
                self.assertIn(" · según AMD · bus",
                              report.build(shared_snapshot(EQUIPOS / dump), anonymous=True))
        for dump in ("i5-10400", "custom-apu-0405"):
            with self.subTest(dump=dump):
                self.assertIn(f"máx silicio {render.hz(_type(dump).clocks.max_turbo_hz)} · bus",
                              report.build(shared_snapshot(EQUIPOS / dump), anonymous=True))

    def test_the_tooltip_doesnt_say_which_way_the_sum_misses(self):
        """3.41 GHz was «a little above» AMD's 4.10."""
        self.assertLess(_type("ryzen7-5700x3d").clocks.max_turbo_hz, 4_100_000_000)
        for language in ("es", "en"):
            words = json.loads((pathlib.Path(db.__file__).parent / "lang" / f"{language}.json")
                               .read_text(encoding="utf-8"))
            for source in ("kernel", "cppc"):
                self.assertNotRegex(words[f"cpu.tip.maxsilicon.{source}"], "por encima|above")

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
