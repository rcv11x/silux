"""A battery whose voltage and charge both read zero says so, without a
«0 %» and a card of dashes: the pack isn't answering, and the kernel's
percentage is that zero divided by its capacity.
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

        self.assertIn("- Tensión y carga: a cero, sin porcentaje",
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
            texts = visible_texts(window.stack.currentWidget())
        self.assertIn(_("bat.nodata.title"), texts)
        self.assertIn(_("bat.nodata.zeroed"), texts)
        self.assertNotIn(render.DASH, texts)


if __name__ == "__main__":
    unittest.main()
