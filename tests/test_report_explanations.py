"""The report says the why the window gives on hover (interfaz 1.6).

What only says a datum can't be read moved from the page to the tooltip of
its «—», and what a card doesn't have to its title's tooltip. The report
has no hover: a «—» with its why is written «— (why)», and a card title's
tooltip goes under the title, so a tester's report still says why each
datum is missing.

The cases: a CPU row at «—» with its why (fx-8150's base); a graphics row at
«—» with its driver's why (fx-8150's card); a card title's tooltip (an
Intel iGPU's «Relojes y enlace», i5-10400). Not said: a value's tooltip
that isn't a «—» (an AMD's unpublished power limits on its TDP's).
"""

import unittest

from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheReportSaysWhy(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from silux.ui import full_report

        cls.snapshot = shared_snapshot(EQUIPOS / "fx-8150")
        cls.report = full_report.build(cls.snapshot, sections=["cpu", "graficos"],
                                       anonymous=True)

    def test_a_cpu_dash_with_its_why(self):
        note = next(n for n in self.snapshot.notes if n.path == "cpu.clocks.base_hz")
        self.assertIn(f"- {_('cpu.clock.base')}: — ({note.message}", self.report)

    def test_a_card_titles_tooltip_under_it(self):
        # An Intel iGPU's «Relojes y enlace»: no SoC, profile nor PCIe link.
        from silux.ui import full_report

        report = full_report.build(shared_snapshot(EQUIPOS / "i5-10400"),
                                   sections=["graficos"], anonymous=True)
        lines = report.splitlines()
        title = lines.index(f"#### {_('gpu.card.clocks')}")
        self.assertEqual(lines[title + 1], "")
        self.assertIn(_("gpu.na.intel.clocks"), lines[title + 2])

    def test_no_bare_dash_where_the_window_gives_a_why(self):
        # Every «—» line of Graphics says why, or is one of the rows that
        # say nothing more on purpose (none in this card).
        graphics = self.report.split("## Gráficos", 1)[1]
        bare = [line for line in graphics.splitlines() if line.rstrip().endswith(": —")]
        self.assertEqual(bare, [])


if __name__ == "__main__":
    unittest.main()
