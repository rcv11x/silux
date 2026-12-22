"""«Reiniciar ahora», after an update, keeps what closing Silux keeps.

The new copy takes the process's place (`execve`), and nothing of the old one
runs after it: the window's size, the folded bar and the history still in
memory, up to ten minutes on battery, were lost.
"""

import dataclasses
import json
import os
import tempfile
import time
import unittest
from unittest import mock

from silux import settings, updates
from silux.charts import Series
from silux.history_store import HistoryStore
from silux.registro import SensorLog
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

RELEASE = updates.Release((2026, 12, 24), "2026.12.24", "https://example.org", {})


class TestRestartNow(unittest.TestCase):

    def _updated(self, clicked: str, look):
        """Updates and answers the dialog with that button. `look(window)`
        runs in place of the new copy, or once the dialog is answered."""
        from silux.ui import app as app_module
        from silux.ui.dialogs import UpdatedDialog

        def answered(dialog):
            dialog.clickedButton = lambda: getattr(dialog, clicked)
            return 0

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        seen = []
        photo = shared_snapshot(EQUIPOS / "5800x3d")
        with pantalla.Ventana(photo) as window:
            window.history_in(folder.name)
            window.resize(1111, 777)
            window.set_nav_folded(True)
            qt.app().processEvents()
            window._charts.record(Series("test/restart", "%"), 42.0)
            window.monitor_page._registro = SensorLog(os.path.join(folder.name, "session.csv"))
            window.monitor_page._pendiente_abrir = True
            window._on_sample(dataclasses.replace(photo))
            window._version_nueva = RELEASE
            window._instalar_version = lambda _release, path: path
            with mock.patch.object(UpdatedDialog, "exec", answered), \
                    mock.patch.object(updates, "replaceable_path",
                                      return_value="/tmp/silux.AppImage"), \
                    mock.patch.object(app_module.os, "execve",
                                      side_effect=lambda *_a: seen.append(look(window))) as execve:
                window._actualizar()
                window._tarea_de_red.wait(5000)
                qt.app().processEvents()
            if not execve.called:
                seen.append(look(window))
        self.assertEqual(len(seen), 1)
        return seen[0], execve.called, folder.name

    @staticmethod
    def _kept(window) -> dict:
        saved = {}
        if settings.config_path().is_file():
            saved = json.loads(settings.config_path().read_text(encoding="utf-8"))
        return {"size": (saved.get("window_width"), saved.get("window_height")),
                "folded": saved.get("nav_folded"), "visible": window.isVisible(),
                "recording": window.monitor_page._registro.active,
                "history": window._history_store is not None}

    def test_everything_is_kept_before_the_new_copy_starts(self):
        kept, started, folder = self._updated("restart", self._kept)
        self.assertTrue(started)
        self.assertEqual(kept, {"size": (1111, 777), "folded": True, "visible": False,
                                "recording": False, "history": False})
        # The point only the memory had is in the file.
        store = HistoryStore(folder)
        self.addCleanup(store.close)
        now = time.time()
        read = store.read("test/restart", "%", now - 60, now + 1, 1)
        self.assertEqual(read.buckets[0].mean, 42.0)

    def test_later_goes_on_as_it_was(self):
        kept, started, _folder = self._updated("later", self._kept)
        self.assertFalse(started)
        self.assertEqual((kept["visible"], kept["recording"], kept["history"]),
                         (True, True, True))


if __name__ == "__main__":
    unittest.main()
