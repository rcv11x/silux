"""«Reiniciar ahora», after an update, keeps what closing Silux keeps, and
leaves nobody without Silux.

The new copy takes the process's place (`execve`), and nothing of the old one
runs after it: the window's size, the folded bar and the history still in
memory, up to ten minutes on battery, were lost. And when the new one didn't
start, the window went and nothing said why.
"""

import dataclasses
import errno
import json
import os
import pathlib
import tempfile
import time
import unittest
from unittest import mock

from PySide6.QtWidgets import QMessageBox

from silux import __version__, settings, updates
from silux.charts import Series
from silux.history_store import HistoryStore
from silux.registro import SensorLog
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

RELEASE = updates.Release((2026, 12, 24), "2026.12.24", "https://example.org", {})


class TestRestartNow(unittest.TestCase):

    # A new copy that starts.
    STARTS = "#!/bin/sh\necho 'silux 2026.12.24 (20261224.1a2b3c4d)'\n"

    def _updated(self, clicked: str, look, new=STARTS, mode=0o755, close_meanwhile=False):
        """Updates to `new`, a script really run, and answers the dialog with
        that button. `look(window)` runs in place of the new copy, or once
        everything has been answered. What the warnings said, in `told`."""
        from silux.ui import app as app_module
        from silux.ui.dialogs import UpdatedDialog

        def answered(dialog):
            dialog.clickedButton = lambda: getattr(dialog, clicked)
            return 0

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        appimage = pathlib.Path(folder.name) / "silux.AppImage"
        if new is not None:
            appimage.write_text(new, encoding="utf-8")
            appimage.chmod(mode)
        self.told = []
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
                    mock.patch.object(updates, "replaceable_path", return_value=appimage), \
                    mock.patch.object(QMessageBox, "exec", lambda box: self.told.append(box.text())), \
                    mock.patch.object(app_module.os, "execve",
                                      side_effect=lambda *_a: seen.append(look(window))) as execve:
                window._actualizar()
                window._tarea_de_red.wait(5000)
                # The dialog's answer, which asks the new copy, and its own.
                qt.app().processEvents()
                if close_meanwhile:
                    window.close()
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
        self.assertEqual(self.told, [])

    def test_a_new_copy_that_doesnt_start_leaves_this_one_open(self):
        for case, new, mode, reason in (
                ("gone", None, 0, errno.ENOENT),
                ("not allowed to run", self.STARTS, 0o644, errno.EACCES),
                ("damaged", "\x7fELF", 0o755, errno.ENOEXEC),
                ("a library missing", "#!/bin/sh\necho 'libfuse.so.2: not found' >&2\nexit 127\n",
                 0o755, "libfuse.so.2: not found"),
                ("no FUSE", "#!/bin/sh\necho \"fuse: device not found, try 'modprobe fuse' first\" >&2\n"
                            "echo 'open dir error: No such file or directory' >&2\nexit 127\n",
                 0o755, "modprobe fuse"),
                ("dies in silence", "#!/bin/sh\nexit 3\n", 0o755, "3")):
            with self.subTest(case):
                kept, started, _folder = self._updated("restart", self._kept, new, mode)
                self.assertFalse(started)
                self.assertEqual((kept["visible"], kept["recording"], kept["history"]),
                                 (True, True, True))
                [said] = self.told
                if isinstance(reason, int):
                    # Now: the first window sets the system's language.
                    reason = os.strerror(reason)
                for part in ("2026.12.24", __version__, f"/tag/{__version__}", reason):
                    self.assertIn(part, said)

    def test_closed_while_it_is_asked_nothing_opens(self):
        for new in (self.STARTS, "#!/bin/sh\nexit 3\n"):
            with self.subTest(new=new):
                _kept, started, _folder = self._updated("restart", self._kept, new,
                                                        close_meanwhile=True)
                self.assertEqual((started, self.told), (False, []))

    def test_one_that_never_answers_doesnt_start(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(updates, "START_CHECK_S", 0.2):
            stuck = pathlib.Path(folder) / "silux.AppImage"
            stuck.write_text("#!/bin/sh\nexec sleep 5\n", encoding="utf-8")
            stuck.chmod(0o755)
            self.assertIn("0.2 s", updates.why_not_starting(stuck))


if __name__ == "__main__":
    unittest.main()
