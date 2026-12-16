"""The charts' history in Settings: how long each tier keeps, what it takes,
and clearing it (decided by the author on 13 December).

The spans are saved with the preferences: what settings.json holds changes,
which AGENTS.md has reviewed by a fresh Opus agent before its commit. Its
review is why only the spans that fit under the cap are offered, a shorter
span is asked first, the wheel moves a list only with the focus, and
«Restablecer» sets the lists too.
"""

import json
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication

from silux import history_store, render, settings
from silux.history_store import HistoryStore
from silux.i18n import _
from silux.settings import Preferences
from tests import pantalla, qt
from tests.test_ajustes import _pagina
from tests.test_equipos import EQUIPOS, shared_snapshot


def _folder(test: unittest.TestCase, prefix: str) -> pathlib.Path:
    folder = pathlib.Path(tempfile.mkdtemp(prefix=prefix))
    test.addCleanup(shutil.rmtree, folder, ignore_errors=True)
    return folder


class TestThePreferences(unittest.TestCase):

    def test_the_decided_spans_by_default(self):
        prefs = Preferences().normalized()
        self.assertEqual(prefs.history_keeps, {"seconds": 6 * 3600, "minutes": 7 * 86400,
                                               "hours": 365 * 86400})

    def test_a_span_not_offered_goes_to_the_next_one_up(self):
        # A hand-edited 12 hours, or a later Silux's 14 days, isn't
        # shortened into deleting what it kept.
        prefs = Preferences(history_seconds_hours=12, history_minutes_days="3",
                            history_hours_days=400).normalized()
        self.assertEqual((prefs.history_seconds_hours, prefs.history_minutes_days,
                          prefs.history_hours_days), (6, 7, 365))
        # What isn't a number, the default.
        self.assertEqual(Preferences(history_hours_days="un año").normalized()
                         .history_hours_days, 365)
        self.assertEqual(Preferences(history_hours_days=True).normalized()
                         .history_hours_days, 365)
        self.assertEqual(Preferences(history_hours_days=0).normalized().history_keeps["hours"], 0)

    def test_a_damaged_span_below_zero_is_the_default(self):
        """A hand-edited or damaged -1 was taken for «none», and the next
        sweep deleted a year of hours."""
        prefs = Preferences(history_seconds_hours=-6, history_minutes_days="-1",
                            history_hours_days=-365).normalized()
        self.assertEqual((prefs.history_seconds_hours, prefs.history_minutes_days,
                          prefs.history_hours_days), (6, 7, 365))

    def test_none_offered_overflows_the_cap_alone(self):
        # 29 series (this machine's): 24 h of seconds took 107 MB, 30 days
        # of minutes 54, against a cap of 64 (the reviewer's measure).
        self.assertLessEqual(max(settings.HISTORY_SECONDS_HOURS), 6)
        self.assertLessEqual(max(settings.HISTORY_MINUTES_DAYS), 7)

    def test_they_are_saved_and_read_back(self):
        folder = _folder(self, "silux-prefs-")
        with mock.patch.object(settings, "config_path", return_value=folder / "settings.json"):
            self.assertTrue(settings.save(Preferences(history_seconds_hours=1,
                                                      history_hours_days=0).normalized()))
            saved = json.loads((folder / "settings.json").read_text())
            self.assertEqual((saved["history_seconds_hours"], saved["history_hours_days"]),
                             (1, 0))
            loaded = settings.load()
        self.assertEqual((loaded.history_seconds_hours, loaded.history_hours_days), (1, 0))


class TestThePage(unittest.TestCase):

    def page(self, **prefs):
        page = _pagina(qt.app(), **prefs)
        self.addCleanup(lambda: qt.close_and_delete(page))
        return page

    def test_a_shorter_span_is_asked_first(self):
        page = self.page()
        sent = []
        page.changed.connect(sent.append)
        with mock.patch("silux.ui.dialogs.confirm", return_value=False):
            page.history_hours.setCurrentIndex(page.history_hours.findData(0))
        # Refused: nothing sent, and the list back where it was.
        self.assertEqual(sent, [])
        self.assertEqual(page.history_hours.currentData(), 365)
        with mock.patch("silux.ui.dialogs.confirm", return_value=True):
            page.history_hours.setCurrentIndex(page.history_hours.findData(0))
        self.assertEqual(sent[-1].history_hours_days, 0)

    def test_a_longer_one_is_not(self):
        page = self.page(history_seconds_hours=1)
        sent = []
        page.changed.connect(sent.append)
        with mock.patch("silux.ui.dialogs.confirm") as asked:
            page.history_seconds.setCurrentIndex(page.history_seconds.findData(6))
        asked.assert_not_called()
        self.assertEqual(sent[-1].history_seconds_hours, 6)

    def test_the_wheel_moves_a_list_only_with_its_focus(self):
        # Scrolling the page over the hours' list took it 365 → 0.
        page = self.page()
        box = page.history_hours
        event = QWheelEvent(QPointF(5, 5), box.mapToGlobal(QPointF(5, 5)), QPoint(0, 0),
                            QPoint(0, -120), Qt.MouseButton.NoButton,
                            Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(box, event)
        self.assertEqual(box.currentData(), 365)

    def test_reset_sets_the_lists_too(self):
        page = self.page(history_seconds_hours=1, history_hours_days=30)
        with mock.patch("silux.ui.dialogs.confirm", return_value=True):
            page._reset()
        self.assertEqual((page.history_seconds.currentData(), page.history_hours.currentData()),
                         (6, 365))
        self.assertEqual(page.current().history_seconds_hours, 6)

    def test_what_it_takes_its_cap_and_what_the_cap_cut(self):
        page = self.page()
        page.set_history_size(12 * 1024 * 1024, history_store.CAP_BYTES)
        value = _("settings.history.size.value").format(
            size=render.size(12 * 1024 * 1024), cap=render.size(history_store.CAP_BYTES))
        self.assertEqual(page.history_size.text(), value)
        self.assertTrue(page.history_clear.isEnabled())
        page.set_history_size(12 * 1024 * 1024, history_store.CAP_BYTES, cut=("hours",))
        self.assertIn(_("settings.history.cut").format(tiers=_("settings.history.cut.hours")),
                      page.history_size.text())
        # A Silux that only reads it says it, and can't clear it.
        page.set_history_size(1024, history_store.CAP_BYTES, can_clear=False)
        self.assertFalse(page.history_clear.isEnabled())
        page.set_history_size(None, history_store.CAP_BYTES)
        self.assertEqual(page.history_size.text(), _("settings.history.size.none"))

    def test_clearing_is_asked_first(self):
        page = self.page()
        asked = []
        page.history_clear_requested.connect(lambda: asked.append(True))
        with mock.patch("silux.ui.dialogs.confirm", return_value=False):
            page.history_clear.click()
        self.assertEqual(asked, [])
        with mock.patch("silux.ui.dialogs.confirm", return_value=True):
            page.history_clear.click()
        self.assertEqual(asked, [True])


class TestInTheWindow(unittest.TestCase):

    def test_the_spans_reach_the_store_and_clearing_clears_it(self):
        folder = _folder(self, "silux-history-")
        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            # Opened on Settings, as with --page: it says what it takes at once.
            window.select_section(_("nav.settings"))
            store = HistoryStore(folder)
            window.keep_history(store)
            self.assertNotEqual(window.settings_page.history_size.text(),
                                _("settings.history.size.none"))
            self.assertEqual(store.keeps(), window.prefs.history_keeps)
            window._on_preferences(Preferences(history_seconds_hours=1).normalized())
            self.assertEqual(store.keeps()["seconds"], 3600)
            store.record("cpu/usage", "%", 50.0)
            self.assertTrue(store.flush_now())
            window._clear_history()
            self.assertEqual(store.read("cpu/usage", "%", 0, 4e9, 10).buckets, [])


class TestOnBattery(unittest.TestCase):

    def test_the_window_tells_the_store(self):
        import dataclasses

        from silux.model import Battery

        folder = _folder(self, "silux-history-battery-")
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        with pantalla.Ventana(snapshot) as window:
            store = HistoryStore(folder)
            store._spinning = False
            window.keep_history(store)
            window._on_sample(dataclasses.replace(
                snapshot, batteries=(Battery(name="BAT0", status="bat.status.discharging"),)))
            self.assertEqual(store.flush_interval(), history_store.SLOW_FLUSH_S)
            window._on_sample(dataclasses.replace(
                snapshot, batteries=(Battery(name="BAT0", status="bat.status.charging"),)))
            self.assertEqual(store.flush_interval(), history_store.FLUSH_S)


class TestTheEnglishWords(unittest.TestCase):

    def test_chart_history_and_space_used(self):
        # Decided by the author on 14 December: «Chart history», not
        # «Charts' history»; «Space used», not «What it takes».
        from silux import i18n

        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language("en")
        self.assertEqual(_("settings.group.history"), "Chart history")
        self.assertEqual(_("settings.history.size"), "Space used")
        self.assertEqual(_("app.history.cleared"), "Chart history cleared.")


if __name__ == "__main__":
    unittest.main()
