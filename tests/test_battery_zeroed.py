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

    def test_no_charge_is_not_held_at_the_top(self):
        # celeron-560's pack says «Not charging» with no charge to read: «at
        # the top» would be said of nothing. Plugged in, not charging.
        battery = shared_snapshot(EQUIPOS / "celeron-560").batteries[0]
        self.assertIsNone(battery.percent)
        self.assertEqual(battery.status, "bat.status.notcharging")

    @unittest.skipIf(QApplication is None, "no PySide6")
    def test_the_report_says_why_each_dash(self):
        # No hover in a report: each «—», a tile's or a cell row's, with why.
        from silux.ui import full_report

        qt.app()
        report = full_report.build(shared_snapshot(DUMP), anonymous=True)
        why = _("bat.nodata.zeroed")
        for key in ("bat.charge", "bat.voltage", "bat.capacity"):
            with self.subTest(key):
                self.assertIn(f"- {_(key)}: {render.DASH} ({why})", report)


if __name__ == "__main__":
    unittest.main()
