"""What a short line explains on hover is in the report too.

Three lines were shortened, their whole moved to the tooltip: the clock
Graphics' figures are worked out with, the sensors an integrated GPU
doesn't have or publish, and the CPU's deepest idle state with its share.
The report has no hover: it lost them. Each goes under its line, marked by
its page (`report_tooltip`); a line without it keeps its tooltip to itself.
"""

import dataclasses
import unittest

from silux import volcado
from silux.providers.cpuidle import CpuIdle
from silux.ui import full_report
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def _with_idle(snapshot, dump: str):
    """The snapshot with its dump's own idle states, through the provider's
    residency over two readings, as a live machine makes them (a dump keeps
    one reading): 10 % in the first, 80 % in the deepest."""
    with volcado.mounted(EQUIPOS / dump):
        states = CpuIdle()._enumerate()
    before = {(cpu, name): 0 for cpu, listed in states.items() for _b, name, _d in listed}
    after = {}
    for cpu, listed in states.items():
        names = [name for _b, name, _d in listed]
        for name in names:
            after[(cpu, name)] = (800_000 if name == names[-1]
                                  else 100_000 if name == names[0] else 0)
    idle = CpuIdle.residency(before, after, 1.0, states)
    return dataclasses.replace(snapshot, cpu=dataclasses.replace(snapshot.cpu,
                                                                 idle_states=tuple(idle)))


def _tips(snapshot):
    from silux.ui.pages.graphics import GpuSection

    qt.app()
    with pantalla.Ventana(snapshot) as window:
        window.select_section("Gráficos")
        qt.app().processEvents()
        card = next(s for s in window.stack.currentWidget().findChildren(GpuSection)
                    if not s.isHidden())
        window.select_section("CPU")
        qt.app().processEvents()
        return {"figures": card.card_pie.toolTip(),
                "sensors": card.sensors_outside.toolTip(),
                "idle": window.cpu_page.idle_note.toolTip()}


class TestTheReportSaysWhatHoverSays(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # The UHD 630: worked-out figures, no sensors of its own, and the
        # processor's idle states.
        cls.snapshot = _with_idle(shared_snapshot(EQUIPOS / "i5-10400"), "i5-10400")
        cls.tips = _tips(cls.snapshot)
        qt.app()
        cls.report = " ".join(full_report.build(cls.snapshot).split())

    def test_each_whole_is_under_its_line(self):
        for name, tip in self.tips.items():
            with self.subTest(name):
                self.assertTrue(tip.strip())
                self.assertIn(" ".join(tip.split()), self.report)

    def test_the_figures_clock_is_in_it(self):
        self.assertRegex(self.tips["figures"], r"\d\.\d+ GHz")


if __name__ == "__main__":
    unittest.main()
