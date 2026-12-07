"""The charts' beat never touches a chart that is gone.

A tester's report carried a trace: the beat asked a Sparkline that had been
deleted («Internal C++ object (Sparkline) already deleted»). The list of
what moves is made once per sample, and a widget can go between two
samples: a change that rebuilds the pages, a part that leaves, the full
report flushing the deletions pending. How it went on that machine wasn't
reproduced, so the beat skips what is gone, and a rebuild empties the list.
"""

import unittest

from tests import pantalla, qt
from tests.interval import later
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    import shiboken6
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheBeat(unittest.TestCase):

    def setUp(self):
        qt.app()
        self.snapshot = shared_snapshot(EQUIPOS / "5800x3d")

    def test_a_chart_gone_between_two_samples(self):
        from silux.ui.widgets import let_go

        with pantalla.Ventana(self.snapshot) as window:
            self.assertTrue(window.prefs.fluid_charts)
            window.show()
            window.select_section("CPU")
            window._on_sample(later(self.snapshot, 1.0))
            QApplication.processEvents()
            charts = list(window._animables)
            self.assertGreater(len(charts), 1)
            # Let go as the pages do, and deleted as the full report's flush
            # deletes what is pending.
            let_go(charts[0])
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            self.assertFalse(shiboken6.isValid(charts[0]))
            window._avanzar_graficas()
            self.assertTrue(all(shiboken6.isValid(chart) for chart in window._animables))

    def test_a_change_that_rebuilds_the_pages(self):
        from dataclasses import replace

        for field, value in (("accent", "raspberry"), ("theme", "light"),
                             ("font_scale", "large"), ("language", "en")):
            with self.subTest(change=field), pantalla.Ventana(self.snapshot) as window:
                window.show()
                window.select_section("CPU")
                window._on_sample(later(self.snapshot, 1.0))
                QApplication.processEvents()
                self.assertTrue(window._animables)
                window._on_preferences(replace(window.prefs, **{field: value}))
                QApplication.processEvents()
                self.assertTrue(all(shiboken6.isValid(chart) for chart in window._animables))
                window._avanzar_graficas()
        from silux import i18n
        i18n.set_language("es")


if __name__ == "__main__":
    unittest.main()
