"""Closing Silux while a reading takes long: nothing is lost and nothing crashes.

The window waits three seconds for the sampling thread and then cuts it with
`Collector.abort`, which asked every provider's `client`. NVIDIA's, there on
every machine, is a library's and has no `abort`: the error left `closeEvent`
half way. The window's size, the last minutes of the history and the CSV
weren't saved, and the process died with the thread still running. Closed
right after opening it on a busy machine, the first reading is enough.
"""

import dataclasses
import json
import os
import tempfile
import threading
import time
import unittest
from unittest import mock

from silux import collector as collector_module
from silux import settings
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestAbort(unittest.TestCase):

    def test_with_the_providers_there_are(self):
        """`test_close_during_password` cuts a collector of its own, with
        none of them."""
        collector = collector_module.Collector()
        self.addCleanup(collector.close)
        clients = {type(p.client).__name__ for p in collector.providers
                   if getattr(p, "client", None) is not None}
        self.assertLessEqual({"PrivilegedClient", "Nvml"}, clients)
        with mock.patch.object(type(collector._helper_client()), "abort") as cut:
            collector.abort()
        cut.assert_called_once_with()


class TestClosingDuringALongReading(unittest.TestCase):

    def test_everything_is_saved(self):
        from silux.history_store import HistoryStore
        from silux.registro import SensorLog
        from silux.ui import theme
        from silux.ui.app import MainWindow

        app = qt.app()
        self.addCleanup(qt.reset_theme)
        reading = threading.Event()
        snapshot = shared_snapshot(EQUIPOS / "i5-10400")

        def slow(_collector, *_args, **_kwargs):
            reading.set()
            time.sleep(4)
            return snapshot

        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": folder}), \
                mock.patch.object(collector_module.Collector, "snapshot", slow):
            theme.apply(app, "dark", "normal")
            window = MainWindow(dataclasses.replace(
                settings.Preferences(), window_width=900, window_height=680).normalized())
            self.addCleanup(window.deleteLater)
            store = HistoryStore(folder)
            window.keep_history(store)
            log = SensorLog(os.path.join(folder, "session.csv"))
            window.monitor_page._registro = log
            window.monitor_page._pendiente_abrir = True
            window.show()
            window._on_sample(snapshot)
            window.resize(1010, 720)
            window.sampler.start()
            self.assertTrue(reading.wait(10))
            with mock.patch.object(store, "close", wraps=store.close) as history_closed:
                window.close()
            self.assertFalse(window.isVisible())
            self.assertFalse(window.sampler.isRunning())
            history_closed.assert_called_once_with()
            self.assertFalse(log.active)
            with open(os.path.join(folder, "session.csv"), encoding="utf-8") as file:
                lines = file.read()
            self.assertEqual(len(lines.splitlines()), 2)
            self.assertTrue(lines.endswith("\n"))
            with open(settings.config_path(), encoding="utf-8") as file:
                saved = json.load(file)
            self.assertEqual((saved["window_width"], saved["window_height"]), (1010, 720))


if __name__ == "__main__":
    unittest.main()
