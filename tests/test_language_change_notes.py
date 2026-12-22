"""Changing the language changes the notices too.

What is read once (the board, the modules, the graphics libraries) keeps the
notes it was read with, written in the language of then: the interface in
English went on saying «Los módulos de memoria están en la tabla SMBIOS…»
until Silux was closed.
"""

import dataclasses
import os
import tempfile
import time
import unittest
from unittest import mock

from silux import i18n, settings, volcado
from silux.collector import Collector
from tests import qt
from tests.test_equipos import EQUIPOS


def _said(snapshot) -> set:
    """Its notes, but the energy counter's: written every sample, and a
    dump's stands still from the third one on."""
    return {(note.path, note.message, note.hint) for note in snapshot.notes
            if not note.path.startswith("cpu.power")}


def _fresh(language: str) -> set:
    """What a Silux opened in that language says."""
    with i18n.speaking(language):
        collector = Collector()
        try:
            return _said(collector.sample(0.05))
        finally:
            collector.close()


class TestTheNoticesFollowTheLanguage(unittest.TestCase):

    def _wait(self, window, wanted: set) -> set:
        """What the window's own samples say, as soon as it is `wanted`."""
        limit = time.monotonic() + 20
        while time.monotonic() < limit:
            qt.app().processEvents()
            snapshot = window._last_snapshot
            if snapshot is not None and _said(snapshot) == wanted:
                break
            time.sleep(0.02)
        return _said(window._last_snapshot)

    def test_there_and_back(self):
        from silux.ui.app import MainWindow

        self.addCleanup(i18n.set_language, i18n.current())
        self.addCleanup(qt.reset_theme)
        qt.app()
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": folder}), \
                volcado.mounted(EQUIPOS / "5800x3d"):
            spanish, english = _fresh("es"), _fresh("en")
            self.assertNotEqual(spanish, english)
            window = MainWindow(settings.Preferences(language="es").normalized())
            self.addCleanup(window.deleteLater)
            window.sampler.start()
            try:
                self.assertEqual(self._wait(window, spanish), spanish)
                for language, wanted in (("en", english), ("es", spanish)):
                    with self.subTest(language=language):
                        window._on_preferences(dataclasses.replace(window.prefs,
                                                                   language=language))
                        self.assertEqual(self._wait(window, wanted), wanted)
            finally:
                window.close()

    def test_nothing_else_reads_it_again(self):
        """The theme or the interval don't: it runs the graphics drivers."""
        from silux.ui.app import MainWindow

        self.addCleanup(i18n.set_language, i18n.current())
        self.addCleanup(qt.reset_theme)
        qt.app()
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": folder}):
            window = MainWindow(settings.Preferences(language="es").normalized())
            self.addCleanup(qt.close_and_delete, window)
            with mock.patch.object(window.sampler, "refresh_static") as again:
                window._on_preferences(dataclasses.replace(window.prefs, theme="light",
                                                           interval_s=2.0))
                again.assert_not_called()
                window._on_preferences(dataclasses.replace(window.prefs, language="en"))
                again.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
