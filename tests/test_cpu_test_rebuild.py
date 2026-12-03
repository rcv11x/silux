"""F-M5: the window rebuilds its pages when the theme or the language
changes. The processor test ran in a thread owned by the page, which went:
its signals went to a page that no longer existed, the new one showed
«Start» enabled and nothing was saved. Now the test belongs to the window
(`ClassicCpuTestRun`), as the memory and disk ones do, and the new page picks it
up."""

import dataclasses
import threading
import time
import unittest
from unittest import mock

from silux import benchmark, history
from tests import pantalla
from tests.qt import app
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheCpuTestOutlivesTheRebuild(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = app()
        cls.snapshot = shared_snapshot(EQUIPOS / "5800x3d")

    def setUp(self):
        history.clear()
        self.addCleanup(history.clear)

    def test_changing_the_theme_or_the_language_half_way(self):
        from silux import i18n
        from silux.ui import theme

        self.addCleanup(i18n.set_language, i18n.current())
        self.addCleanup(theme.apply, self.app, "dark", "normal")
        real_run = benchmark.run
        for change in (dict(theme="light"), dict(language="en")):
            with self.subTest(**change), pantalla.Ventana(self.snapshot) as window:
                history.clear()
                old = window.benchmarks_page.cpu_tab
                # The real benchmark, one short workload, held until the new
                # page has been looked at.
                release = threading.Event()
                self.addCleanup(release.set)

                def held(**kwargs):
                    release.wait(60)
                    return real_run(quick=True, seconds=0.2, loads=("verificacion",),
                                    stop=kwargs.get("stop"),
                                    on_progress=kwargs.get("on_progress"))

                with mock.patch.object(benchmark, "run", held):
                    old.quick_button.click()
                    self.assertTrue(old.running)
                    window._on_preferences(dataclasses.replace(window.prefs, **change))
                    new = window.benchmarks_page.cpu_tab
                    self.assertIsNot(new, old)
                    self.assertTrue(new.running)
                    self.assertTrue(new.cancel_button.isVisibleTo(new))
                    self.assertFalse(new.run_button.isEnabled())
                    self.assertFalse(window.benchmarks_page.memory_tab.run_button.isEnabled())
                    release.set()
                    deadline = time.monotonic() + 60
                    while new.running and time.monotonic() < deadline:
                        self.app.processEvents()
                        time.sleep(0.01)
                    self.app.processEvents()
                self.assertFalse(new.running)
                self.assertEqual(len(history.load()), 1)
                self.assertTrue(new.run_button.isEnabled())
                self.assertTrue(window.benchmarks_page.memory_tab.run_button.isEnabled())


if __name__ == "__main__":
    unittest.main()
