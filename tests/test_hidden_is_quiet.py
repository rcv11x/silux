"""Hidden, the window wakes for nothing: no timer or animation under it runs.

Hidden (or in a tray) it only takes its samples, which the sampler's thread
does. A beat left running hidden is thirty wake-ups a second for nobody: the
charts' beat once cost 1.8 points of a core on a page without charts.

Today three guards keep the beat still when hidden (`_latir_si_hace_falta`
and `_avanzar_graficas` ask whether the window is exposed, and `_graficas`
finds nothing to move in a hidden window), so the same look with the window
shown is what shows this test can see a beat.
"""

import unittest

from tests import pantalla, qt
from tests.interval import later
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtCore import QAbstractAnimation, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "no PySide6")
class TestHiddenIsQuiet(unittest.TestCase):

    def setUp(self):
        qt.app()
        self.f = shared_snapshot(EQUIPOS / "5800x3d")

    def _running(self, hidden: bool = True) -> tuple[list, list]:
        """The timers and animations still running under the window once it
        is hidden (or not) and a sample comes, with smooth motion on."""
        with pantalla.Ventana(self.f) as window:
            self.assertTrue(window.prefs.fluid_charts)
            window.show()
            for second, name in enumerate(("CPU", "Gráficos", "Inicio")):
                window.select_section(name)
                window._on_sample(later(self.f, second + 1.0))
                QApplication.processEvents()
            if hidden:
                window.hide()
            window._on_sample(later(self.f, 5.0))
            # Hidden, what was already moving (a bar, the open section's pill)
            # ends within its 180 ms. Shown, the charts glide toward the next
            # sample, which these samples given in a row bring close.
            QTest.qWait(400 if hidden else 30)
            # Giving the freed memory back once, a second after hiding.
            allowed = {window._give_back_soon}
            timers = [timer for timer in window.findChildren(QTimer)
                      if timer.isActive() and timer not in allowed]
            animations = [animation for animation in window.findChildren(QAbstractAnimation)
                          if animation.state() == QAbstractAnimation.State.Running]
            return (["beat" if t is window._latido else type(t.parent()).__name__
                     for t in timers],
                    [type(a.parent()).__name__ for a in animations])

    def test_nothing_runs(self):
        self.assertEqual(self._running(), ([], []))

    def test_shown_the_beat_is_seen(self):
        """With the window shown the charts glide: the beat this test looks
        for is found."""
        timers, _animations = self._running(hidden=False)
        self.assertIn("beat", timers)


if __name__ == "__main__":
    unittest.main()
