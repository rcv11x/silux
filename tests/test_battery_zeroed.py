"""A battery whose voltage and charge both read zero says so, without a
«0 %»: the pack isn't answering, and the kernel's percentage is that zero
divided by its capacity. Its figures are «—», each with why on hover and in
the report (docs/convenciones.md).
"""

import unittest

from silux import render
from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

DUMP = EQUIPOS / "i7-3517u"


class TestTheZeroedBattery(unittest.TestCase):

    def test_it_has_no_percentage(self):
        battery, = shared_snapshot(DUMP).batteries
        self.assertTrue(battery.zeroed)
        self.assertIsNone(battery.percent)
        self.assertTrue(battery.without_data)

    def test_the_report_says_so(self):
        from silux import report

        self.assertIn("- Voltaje y carga: a cero, sin porcentaje",
                      report.build(shared_snapshot(DUMP)))

    def test_a_battery_that_answers_is_not_zeroed(self):
        battery, = shared_snapshot(EQUIPOS / "i5-8350u").batteries
        self.assertFalse(battery.zeroed)
        self.assertIsNotNone(battery.percent)

    @unittest.skipIf(QApplication is None, "no PySide6")
    def test_on_the_page(self):
        from tests.test_interface_language import visible_texts

        app = qt.app()
        with pantalla.Ventana(shared_snapshot(DUMP)) as window:
            self.assertTrue(window.select_section("Batería"))
            for _turn in range(3):
                app.processEvents()
            page = window.stack.currentWidget()
            texts = visible_texts(page)
            view = next(w for w in page.findChildren(object) if hasattr(w, "carga"))
            # The battery is there and gives nothing: its figures are «—»,
            # why on hover, not «Batería sin datos» (docs/convenciones.md).
            self.assertEqual(view.carga.value.text(), render.DASH)
            self.assertEqual(view.carga.toolTip(), _("bat.nodata.zeroed"))
        self.assertNotIn(_("bat.nodata.zeroed"), texts)

    @unittest.skipIf(QApplication is None, "no PySide6")
    def test_a_why_goes_when_the_battery_answers(self):
        # The zeroed pack, then one that answers in the same window: no dump
        # records a pack coming back, so it's i5-8350u's, as a battery swapped
        # while running. A row with its figure keeps no why of the empty one.
        import dataclasses

        app = qt.app()
        zeroed = shared_snapshot(DUMP)
        answering = dataclasses.replace(
            zeroed, batteries=shared_snapshot(EQUIPOS / "i5-8350u").batteries)
        with pantalla.Ventana(zeroed) as window:
            self.assertTrue(window.select_section("Batería"))
            app.processEvents()
            page = window.stack.currentWidget()
            view = next(w for w in page.findChildren(object) if hasattr(w, "celda"))
            stale = {name for name, label in view.celda._values.items()
                     if label.full_text() == render.DASH and label.explanation()}
            self.assertTrue(stale)
            window._on_sample(answering)
            app.processEvents()
            for name in stale:
                label = view.celda._values[name]
                with self.subTest(name):
                    if label.full_text() != render.DASH:
                        self.assertEqual(label.explanation(), "")

    def test_no_charge_is_not_held_at_the_top(self):
        # celeron-560's pack says «Not charging» with no charge to read: «at
        # the top» would be said of nothing. Plugged in, not charging.
        battery = shared_snapshot(EQUIPOS / "celeron-560").batteries[0]
        self.assertIsNone(battery.percent)
        self.assertEqual(battery.status, "bat.status.notcharging")

    def test_the_terminal_says_why_too(self):
        # The rule is the terminal's too: where its figures would be, why.
        from silux import cli

        text = cli.dump(shared_snapshot(DUMP), cli.Style(enabled=False), ["battery"])
        self.assertIn(" ".join(_("bat.nodata.zeroed").split()[:6]), " ".join(text.split()))

    @unittest.skipIf(QApplication is None, "no PySide6")
    def test_the_report_says_why_each_dash(self):
        # No hover in a report: the why after the «—», once per card, not
        # after each of its seven dashes.
        from silux.ui import full_report

        qt.app()
        report = full_report.build(shared_snapshot(DUMP), anonymous=True)
        why = _("bat.nodata.zeroed")
        self.assertIn(f"- {_('bat.health')}: {render.DASH} ({why})", report)
        self.assertIn(f"- {_('bat.voltage')}: {render.DASH} ({why})", report)
        self.assertIn(f"- {_('bat.capacity')}: {render.DASH}\n", report + "\n")
        # Once per card, the tiles' and the cell's: the power's bracket keeps
        # only its state.
        self.assertEqual(report.count(why), 2)
        self.assertIn(f"- {_('bat.power')}: {render.DASH} ({_('bat.status.notcharging')}.)",
                      report)


if __name__ == "__main__":
    unittest.main()
