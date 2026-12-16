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

    def test_it_is_on_by_default_and_off_is_kept(self):
        """Decided by the author on 16 December: a switch to turn the
        history off altogether, on by default."""
        self.assertTrue(Preferences().normalized().history_on)
        self.assertTrue(Preferences(history_on="no").normalized().history_on)
        folder = _folder(self, "silux-prefs-on-")
        with mock.patch.object(settings, "config_path", return_value=folder / "settings.json"):
            self.assertTrue(settings.save(Preferences(history_on=False).normalized()))
            self.assertIs(json.loads((folder / "settings.json").read_text())["history_on"],
                          False)
            self.assertFalse(settings.load().history_on)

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

    def test_the_switch_turns_it_off_and_its_spans_with_it(self):
        page = self.page()
        self.assertTrue(page.history_on.isChecked())
        self.assertTrue(page.history_hours.isEnabled())
        sent = []
        page.changed.connect(sent.append)
        page.history_on.setChecked(False)
        self.assertFalse(sent[-1].history_on)
        self.assertFalse(any(box.isEnabled() for box in (
            page.history_seconds, page.history_minutes, page.history_hours)))
        with mock.patch("silux.ui.dialogs.confirm", return_value=True):
            page._reset()
        self.assertTrue(page.history_on.isChecked())
        self.assertTrue(page.history_hours.isEnabled())

    def test_off_it_opens_with_its_spans_off(self):
        page = self.page(history_on=False)
        self.assertFalse(page.history_on.isChecked())
        self.assertFalse(page.history_seconds.isEnabled())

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


class TestTurnedOff(unittest.TestCase):
    """Off, nothing is written to disk and the charts keep only their minute
    and a half, as before the history; on again, it opens where it was."""

    def test_off_it_writes_nothing_and_on_it_opens_again(self):
        import dataclasses

        folder = _folder(self, "silux-history-off-")
        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            off = dataclasses.replace(window.prefs, history_on=False)
            window._on_preferences(off)
            window.history_in(folder)
            self.assertIsNone(window.history_store)
            self.assertEqual(list(folder.iterdir()), [])
            window._on_preferences(dataclasses.replace(off, history_on=True))
            store = window.history_store
            self.assertEqual(store.mode, "write")
            store.record("cpu/usage", "%", 50.0)
            window._on_preferences(off)
            self.assertIsNone(window.history_store)
            self.assertIsNone(window._charts._sink)
            # What it held went to its file on closing, and nothing after:
            # the charts hand nothing over.
            self.assertTrue((folder / history_store.FILE_NAME).exists())
            self.assertEqual(store.read("cpu/usage", "%", 0, 4e9, 10).buckets[0].mean, 50.0)

    def test_off_after_a_view_was_closed(self):
        """A view closed before deletes itself: turning the history off
        closed it again, a C++ object already gone, and the store went on
        writing (the review of 16 December 2026)."""
        import dataclasses

        from PySide6.QtCore import QCoreApplication, QEvent

        folder = _folder(self, "silux-history-off-view-")
        app = qt.app()
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        with pantalla.Ventana(snapshot) as window:
            window.history_in(folder)
            window._on_sample(snapshot)
            window.open_history(window.cpu_page.live.tile_usage.chart)
            self.assertIsNotNone(window._history_view)
            window._history_view.close()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app.processEvents()
            window._on_preferences(dataclasses.replace(window.prefs, history_on=False))
            self.assertIsNone(window.history_store)

    def test_off_it_still_says_what_it_takes_and_clears_it(self):
        """With the history off, Settings said there was none and «Borrar»
        was greyed out, while its file was still there (the review of 16
        December 2026)."""
        import dataclasses

        folder = _folder(self, "silux-history-off-clear-")
        kept = HistoryStore(folder)
        kept.record("cpu/usage", "%", 50.0)
        kept.close()
        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            window._on_preferences(dataclasses.replace(window.prefs, history_on=False))
            window.history_in(folder)
            window.select_section(_("nav.settings"))
            page = window.settings_page
            self.assertNotEqual(page.history_size.text(), _("settings.history.size.none"))
            self.assertTrue(page.history_clear.isEnabled())
            window._clear_history()
            self.assertIsNone(window.history_store)
        with mock.patch.object(HistoryStore, "_write_loop"):
            reopened = HistoryStore(folder)
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.read("cpu/usage", "%", 0, 4e9, 10).buckets, [])


class TestWhatItTakesKeepsUp(unittest.TestCase):
    """Asked by the author on 16 December: «Lo que ocupa» kept the figure of
    when Settings opened. Said again after each batch the writer writes, and
    after «Borrar», while Settings is in sight; never every second, and
    nothing with the page out of sight."""

    def test_after_each_batch_and_only_in_sight(self):
        import time

        folder = _folder(self, "silux-history-keeps-up-")
        app = qt.app()

        def batch(store):
            now = time.time()
            for series in range(30):
                for back in range(600, 120, -1):
                    store.record(f"cpu{series}/usage", "%", float(back % 90), now - back)
            self.assertTrue(store.flush_now())

        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            store = HistoryStore(folder)
            window.keep_history(store)
            window.select_section(_("nav.settings"))
            app.processEvents()
            label = window.settings_page.history_size
            before = label.text()
            batch(store)
            # Told from the writer's thread: it arrives in the window's.
            deadline = time.monotonic() + 3
            while label.text() == before and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.02)
            self.assertNotEqual(label.text(), before)
            window.select_section("CPU")
            app.processEvents()
            with mock.patch.object(window.settings_page, "set_history_size") as said:
                batch(store)
                for _turn in range(20):
                    app.processEvents()
                    time.sleep(0.01)
                said.assert_not_called()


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

    def test_what_each_says_since_the_seconds_live_in_memory(self):
        """Asked by the author on 16 December: the switch says first what it
        does; the seconds, that they last while Silux is open; the cap no
        longer names them."""
        from silux import i18n

        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language("es")
        self.assertEqual(_("settings.history.on.help"),
                         "Guarda lo que enseñan las gráficas para poder mirar atrás, hasta un "
                         "año. Si lo apagas, solo verás lo que pasa en vivo; lo ya guardado se "
                         "queda hasta que lo borres.")
        self.assertEqual(_("settings.history.seconds.help"),
                         "Lo que ves en «En vivo» y en los tramos cortos. Solo mientras Silux "
                         "está abierto: al cerrarlo, lo de antes se ve minuto a minuto.")
        for language in ("es", "en"):
            i18n.set_language(language)
            with self.subTest(language=language):
                self.assertNotIn(_("settings.history.cut.seconds"),
                                 _("settings.history.size.help"))

    def test_each_tier_names_the_ranges_it_shows(self):
        """Asked by the author on 16 December: titles ending in «durante»
        read cut short, and «con la rueda» didn't say which wheel nor
        where. Each tier's help names the big view's ranges it shows, as
        their buttons read; English quotes them as the rest of the English
        texts do."""
        from silux import i18n

        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language("es")
        self.assertEqual([_(f"settings.history.{tier}") for tier in ("seconds", "minutes", "hours")],
                         ["Detalle por segundo", "Detalle por minuto", "Detalle por hora"])
        for language, (open_quote, close_quote) in (("es", "«»"), ("en", "“”")):
            i18n.set_language(language)
            with self.subTest(language=language):
                def quoted(key):
                    return f"{open_quote}{_(key)}{close_quote}"

                self.assertIn(quoted("history.span.live"), _("settings.history.seconds.help"))
                for span in ("history.span.24h", "history.span.7d"):
                    self.assertIn(quoted(span), _("settings.history.minutes.help"))
                if language == "en":
                    for tier in ("seconds", "minutes", "hours"):
                        self.assertNotIn("«", _(f"settings.history.{tier}.help"))


if __name__ == "__main__":
    unittest.main()
