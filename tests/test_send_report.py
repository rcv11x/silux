"""«Enviar mi informe»: saved in the data folder, copied and Discord opened,
for the person to paste it there. Nothing is sent by itself. After an update
the sidebar asks once for that version's report, under a new version's
notice and above «Comunidad»; the welcome explains it with the same button."""

import os
import pathlib
import tempfile
import time
import unittest
from unittest import mock

from silux import __version__
from silux.i18n import _
from tests import qt
from tests.test_equipos import EQUIPOS, foto

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "no PySide6")
class TestSendReport(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.snapshot = foto(EQUIPOS / "5800x3d")[0]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.tmp / "config"),
                                             "XDG_DATA_HOME": str(self.tmp / "data")})
        patch.start()
        self.addCleanup(patch.stop)
        opened = mock.patch("silux.system_env.open_path", return_value=True)
        self.open_path = opened.start()
        self.addCleanup(opened.stop)

    def window(self, **prefs):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow
        window = MainWindow(Preferences(**prefs).normalized())
        self.addCleanup(window.deleteLater)
        window.show()
        window._on_sample(self.snapshot)
        self.app.processEvents()
        return window

    def preview(self, window):
        dialog = window._report_preview
        self.addCleanup(dialog.close)
        # Before the window goes: a QThread destroyed while it runs aborts.
        self.addCleanup(dialog.cancel_annex)
        return dialog

    def wait_for_the_annex(self, dialog):
        deadline = time.monotonic() + 90
        while dialog.annex_pending() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.02)
        self.assertFalse(dialog.annex_pending())

    # -- the button and what it does ------------------------------------------

    def test_saved_copied_and_discord_opened(self):
        from silux import history
        from silux.ui.pages.settings import COMMUNITY_URL
        window = self.window(welcome_shown=True, last_run_version="2026.11.20")
        window._note_this_version()
        window.settings_page.send_report_requested.emit()
        self.app.processEvents()
        dialog = self.preview(window)
        self.assertTrue(dialog.isVisible())
        # Seen first; Enter presses «Enviar», and Discord is the link beside
        # the line that says where the report goes.
        self.assertFalse(dialog.send_button.isEnabled())
        self.wait_for_the_annex(dialog)
        self.assertTrue(dialog.upload_button.isDefault())
        self.assertEqual(dialog.send_button.objectName(), "LinkAction")
        with mock.patch("PySide6.QtWidgets.QMessageBox.information") as told:
            dialog.send_button.click()
        saved = list(history.reports_dir().glob("informe-silux-*.md"))
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].read_text(encoding="utf-8"), dialog.report())
        self.assertEqual(saved[0].name, window._report_file_name())
        self.assertRegex(saved[0].name, r"^informe-silux-\d{4}-\d\d-\d\d-[a-z0-9-]+\.md$")
        self.assertEqual(QApplication.clipboard().text(), dialog.report())
        self.open_path.assert_called_once_with(COMMUNITY_URL)
        self.assertIn("#silux-app-chat", told.call_args.args[2])
        # Sent, the sidebar stops asking.
        self.assertEqual(window.prefs.report_pending, "")
        self.assertFalse(window.report_notice.isVisibleTo(window.nav_panel))
        # Sent again the same day, the first one stays.
        with mock.patch("PySide6.QtWidgets.QMessageBox.information"):
            dialog.send_button.click()
        self.assertEqual(len(list(history.reports_dir().glob("informe-silux-*.md"))), 2)

    def test_seeing_it_isnt_sending_it(self):
        window = self.window()
        window.settings_page.report_requested.emit()
        self.app.processEvents()
        dialog = self.preview(window)
        self.assertFalse(dialog.sending)
        self.open_path.assert_not_called()

    def test_the_two_data_folders(self):
        from silux import history, settings
        from silux.ui.widgets import Button
        window = self.window()
        buttons = {b.text(): b for b in window.settings_page.findChildren(Button)}
        buttons[_("settings.data.button")].click()
        buttons[_("settings.data.config")].click()
        self.assertEqual([c.args[0] for c in self.open_path.call_args_list],
                         [str(history.data_dir()), str(settings.config_path().parent)])

    # -- the sidebar ----------------------------------------------------------

    def asks(self, window) -> bool:
        return window.report_notice.isVisibleTo(window.nav_panel)

    def test_after_an_update_it_asks_once(self):
        from silux import settings
        window = self.window(welcome_shown=True, last_run_version="2026.11.20")
        window._note_this_version()
        self.assertTrue(self.asks(window))
        window.report_dismiss.click()
        self.assertFalse(self.asks(window))
        # Opened again, the same version doesn't ask.
        again = self.window(**{f: getattr(settings.load(), f)
                               for f in ("welcome_shown", "last_run_version", "report_pending")})
        again._note_this_version()
        self.assertFalse(self.asks(again))
        self.assertEqual(again.prefs.last_run_version, __version__)

    def test_settings_from_before_it_was_kept_are_an_update(self):
        window = self.window(welcome_shown=True)
        window._note_this_version()
        self.assertTrue(self.asks(window))

    def test_the_first_run_doesnt_ask(self):
        window = self.window()
        window._note_this_version()
        self.assertFalse(self.asks(window))

    def test_a_new_version_comes_first(self):
        from silux import updates
        window = self.window(welcome_shown=True)
        window._note_this_version()
        window._version_nueva = updates.Release(
            version=(2099, 1, 1), tag="2099.1.1", url="https://example.invalid")
        window._pintar_version_nueva()
        self.assertTrue(window.update_button.isVisibleTo(window.nav_panel))
        self.assertFalse(self.asks(window))

    def test_community_opens_discord(self):
        from silux.ui.pages.settings import COMMUNITY_URL
        window = self.window()
        self.assertEqual(window.community_button.text(), _("sidebar.community"))
        window.community_button.click()
        self.open_path.assert_called_once_with(COMMUNITY_URL)

    def test_the_coffee_opens_ko_fi_and_nothing_else(self):
        from silux.ui.pages.settings import COFFEE_URL
        window = self.window()
        self.assertEqual(window.coffee_button.text(), _("sidebar.coffee"))
        self.assertTrue(window.coffee_button.isVisibleTo(window.nav_panel))
        window.coffee_button.click()
        self.open_path.assert_called_once_with(COFFEE_URL)

    def test_the_foot_in_order_and_apart_open_and_folded(self):
        window = self.window(welcome_shown=True)
        window._note_this_version()
        for folded in (False, True):
            with self.subTest(folded=folded):
                window.set_nav_folded(folded)
                self.app.processEvents()
                window.nav_panel.layout().activate()
                foot = [window.coffee_button, window.report_notice, window.community_button,
                        window.version_label]
                shown = [w for w in foot if w.isVisibleTo(window.nav_panel)]
                self.assertEqual(shown[:3], [window.coffee_button, window.report_notice,
                                             window.community_button])
                tops = [w.geometry().top() for w in shown]
                self.assertEqual(tops, sorted(tops))
                for upper, lower in zip(shown, shown[1:]):
                    self.assertLessEqual(upper.geometry().bottom(), lower.geometry().top())
                for widget in shown:
                    self.assertLessEqual(widget.geometry().right(), window.nav_panel.width())
                    self.assertGreaterEqual(widget.geometry().left(), 0)
                self.assertEqual(window.report_icon.isVisibleTo(window.nav_panel), folded)
                self.assertEqual(window.report_ask.isVisibleTo(window.nav_panel), not folded)
                for button in (window.community_button, window.coffee_button):
                    self.assertEqual(button.toolButtonStyle(),
                                     Qt.ToolButtonStyle.ToolButtonIconOnly if folded
                                     else Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                    self.assertTrue(button.toolTip())

    # -- the welcome ----------------------------------------------------------

    def test_from_the_welcome_over_it_and_then_over_the_window(self):
        window = self.window()
        welcome = window.show_welcome(page=1)
        self.app.processEvents()
        welcome.report_button.click()
        self.app.processEvents()
        dialog = self.preview(window)
        # A dialog of the window would wait for the welcome to close.
        self.assertIs(dialog.parentWidget(), welcome)
        self.assertTrue(dialog.isVisible())
        self.assertTrue(dialog.sending)
        welcome.start_button.click()
        self.app.processEvents()
        self.assertIs(dialog.parentWidget(), window)
        self.assertTrue(dialog.isVisible())

    def test_the_welcome_picks_the_accent_and_updates(self):
        window = self.window()
        welcome = window.show_welcome()
        self.app.processEvents()
        welcome.accent_box.setCurrentIndex(welcome.accent_box.findData("green"))
        self.app.processEvents()
        self.assertEqual(window.prefs.accent, "green")
        welcome = window._welcome
        self.assertTrue(welcome.updates_switch.isChecked())
        welcome.updates_switch.setChecked(False)
        self.app.processEvents()
        self.assertFalse(window.prefs.check_updates)
        window._welcome.reject()
        self.app.processEvents()


@unittest.skipIf(QApplication is None, "no PySide6")
class TestEnviar(unittest.TestCase):
    """«Enviar»: the report the dialog shows, uploaded out of the window's
    thread, and then its number, or why not and the file as the way left.
    The upload is replaced: no test goes on the network."""

    setUpClass = classmethod(TestSendReport.setUpClass.__func__)
    setUp = TestSendReport.setUp
    window = TestSendReport.window
    preview = TestSendReport.preview
    wait_for_the_annex = TestSendReport.wait_for_the_annex

    def opened(self, answer, cleanup=True):
        """The report dialog, opened to send, with the upload replaced by
        `answer(text)`; what it was given, in `self.sent`."""
        window = self.window(welcome_shown=True, last_run_version="2026.11.20")
        window._note_this_version()
        self.sent = []

        def upload(text):
            self.sent.append(text)
            return answer(text)

        window._upload_report_text = upload
        window.settings_page.send_report_requested.emit()
        self.app.processEvents()
        dialog = self.preview(window) if cleanup else window._report_preview
        self.wait_for_the_annex(dialog)
        # The dump has data that need permissions: sent without them, unless
        # a test says otherwise (`TestSendingWithoutPermissions`).
        choice = mock.patch.object(dialog, "_choose_permissions", return_value=1)
        self.choose = choice.start()
        self.addCleanup(choice.stop)
        return window, dialog

    def wait_until(self, condition):
        deadline = time.monotonic() + 10
        while not condition() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(condition())

    def test_what_is_sent_is_what_the_window_knows_now(self):
        # The preview is rebuilt when what needs permissions changes; the
        # power the helper reads arrives a sample later, and a report sent
        # then said «Power: —» while every page showed it (a Steam Deck,
        # December 2026). Here, a later sample with the same notices.
        import dataclasses

        window, dialog = self.opened(lambda text: "7F3K")
        later = dataclasses.replace(self.snapshot, system=dataclasses.replace(
            self.snapshot.system, kernel="7.3.99-silux-later"))
        window._on_sample(later)
        self.app.processEvents()
        dialog.upload_button.click()
        self.wait_until(lambda: self.sent)
        self.assertIn("7.3.99-silux-later", self.sent[0])
        # And it is what the preview shows.
        self.assertEqual(self.sent[0], dialog.report())

    def test_before_it_says_where_it_goes(self):
        _window, dialog = self.opened(lambda text: "7F3K")
        self.assertEqual(dialog.upload_line.text(), _("report.upload.privacy"))
        self.assertIn("Discord", dialog.upload_line.text())
        self.assertEqual(dialog.upload_button.text(), _("report.upload.button"))
        # The main button, in the accent's colour, and the one Enter presses.
        self.assertEqual(dialog.upload_button.objectName(), "Primary")
        self.assertTrue(dialog.upload_button.isDefault())
        self.assertEqual(dialog.save_button.text(), _("report.preview.save"))
        self.assertNotEqual(dialog.save_button.objectName(), "Primary")
        self.assertEqual(self.sent, [])

    def test_sent_with_its_number(self):
        window, dialog = self.opened(lambda text: "7F3K")
        dialog.upload_button.click()
        self.wait_until(lambda: dialog.upload_state == "sent")
        self.assertEqual(self.sent, [dialog.report()])
        self.assertEqual(dialog.upload_line.text(),
                         _("report.upload.sent").format(id="7F3K"))
        self.assertEqual(dialog.upload_button.text(), _("report.upload.sent.button"))
        self.assertFalse(dialog.upload_button.isEnabled())
        # Sent, the sidebar stops asking.
        self.assertEqual(window.prefs.report_pending, "")
        # Once: pressed again, nothing more goes.
        dialog.upload_button.click()
        self.app.processEvents()
        self.assertEqual(len(self.sent), 1)

    def test_while_it_goes(self):
        import threading

        release = threading.Event()
        _window, dialog = self.opened(lambda text: release.wait(10) and "7F3K")
        dialog.upload_button.click()
        self.app.processEvents()
        self.assertEqual(dialog.upload_button.text(), _("report.upload.sending"))
        self.assertFalse(dialog.upload_button.isEnabled())
        release.set()
        self.wait_until(lambda: dialog.upload_state == "sent")

    def test_failed_says_why_and_offers_the_file(self):
        from silux import render
        from silux.updates import UpdateError

        answers = [UpdateError("timeout", "timed out"), "7F3K"]

        def answer(text):
            given = answers.pop(0)
            if isinstance(given, Exception):
                raise given
            return given

        window, dialog = self.opened(answer)
        dialog.upload_button.click()
        self.wait_until(lambda: dialog.upload_state == "failed")
        self.assertEqual(dialog.upload_line.text(), render.upload_reason("timeout"))
        self.assertEqual(dialog.upload_button.text(), _("report.upload.retry"))
        self.assertTrue(dialog.upload_button.isEnabled())
        # The file is the way left: the main button now.
        self.assertTrue(dialog.save_button.isDefault())
        self.assertEqual(dialog.save_button.objectName(), "Primary")
        self.assertNotEqual(dialog.upload_button.objectName(), "Primary")
        self.assertNotEqual(window.prefs.report_pending, "")
        # Tried again, it goes.
        dialog.upload_button.click()
        self.wait_until(lambda: dialog.upload_state == "sent")
        self.assertEqual(dialog.upload_button.objectName(), "Primary")

    def test_too_many_says_from_when_and_waits_till_then(self):
        """«a partir de las 01:37» and a «Reintentar» that works now said
        two things: it stays off until the time it says."""
        from silux import render
        from silux.updates import UpdateError

        resets = []

        def answer(text):
            # From when it is refused: opening it waits for the annex.
            resets.append(time.time() + 2.0)
            raise UpdateError("ratelimit", "429", reset_at=resets[0], status=429)

        _window, dialog = self.opened(answer)
        dialog.upload_button.click()
        self.wait_until(lambda: dialog.upload_state == "failed")
        reset = resets[0]
        self.assertEqual(dialog.upload_line.text(),
                         render.upload_reason("ratelimit", reset_at=reset))
        self.assertIn(render.time_of_day(reset), dialog.upload_line.text())
        self.assertNotIn(_("report.upload.failed.retry"), dialog.upload_line.text())
        self.assertEqual(dialog.upload_button.text(), _("report.upload.retry"))
        self.assertFalse(dialog.upload_button.isEnabled())
        self.assertTrue(dialog.save_button.isDefault())
        self.wait_until(dialog.upload_button.isEnabled)

    def test_what_would_fail_again_offers_no_retry(self):
        """The server said it isn't a report, or too big: the same text
        sent again gets the same answer. The file and Discord are left."""
        from silux import render
        from silux.updates import UpdateError

        for code, status in (("rejected", 400), ("toolarge", 413), ("badreply", None)):
            with self.subTest(code=code):
                def answer(text):
                    raise UpdateError(code, "x", status=status)

                _window, dialog = self.opened(answer)
                dialog.upload_button.click()
                self.wait_until(lambda: dialog.upload_state == "failed")
                self.assertEqual(dialog.upload_line.text(),
                                 render.upload_reason(code, status=status))
                self.assertNotIn(_("report.upload.failed.retry"), dialog.upload_line.text())
                self.assertFalse(dialog.upload_button.isVisibleTo(dialog))
                self.assertTrue(dialog.save_button.isDefault())
                self.assertEqual(dialog.save_button.objectName(), "Primary")
                self.assertTrue(dialog.send_button.isVisibleTo(dialog))

    def test_what_may_go_next_time_offers_it(self):
        from silux.updates import UpdateError

        def answer(text):
            raise UpdateError("timeout", "x")

        _window, dialog = self.opened(answer)
        dialog.upload_button.click()
        self.wait_until(lambda: dialog.upload_state == "failed")
        self.assertIn(_("report.upload.failed.retry"), dialog.upload_line.text())
        self.assertTrue(dialog.upload_button.isEnabled())

    def test_closed_while_it_goes_the_answer_goes_nowhere(self):
        import threading

        release = threading.Event()
        # Closed here, and deleted with it: no cleanup of its own.
        window, dialog = self.opened(lambda text: release.wait(10) and "7F3K", cleanup=False)
        dialog.upload_button.click()
        self.app.processEvents()
        dialog.close()
        self.app.processEvents()
        release.set()
        self.wait_until(lambda: window._upload is None)
        self.assertIsNone(window._report_preview)


class TestSendingWithoutPermissions(unittest.TestCase):
    """Most reports came without permissions. «Enviar» with data missing
    asks: add them and send, or send without them. Added, it goes once the
    helper answers; refused, nothing goes and the dialog says so."""

    setUpClass = classmethod(TestSendReport.setUpClass.__func__)
    window = TestSendReport.window
    preview = TestSendReport.preview
    wait_for_the_annex = TestSendReport.wait_for_the_annex
    opened = TestEnviar.opened
    wait_until = TestEnviar.wait_until

    def setUp(self):
        TestSendReport.setUp(self)
        # The password window is the sampler's; here only the request counts.
        asked = mock.patch("silux.ui.app.MainWindow._on_elevation_requested")
        self.asked = asked.start()
        self.addCleanup(asked.stop)

    def _sample(self, window, connected: bool) -> None:
        import dataclasses

        privileged = dataclasses.replace(self.snapshot.privileged, connected=connected)
        window._on_sample(dataclasses.replace(self.snapshot, privileged=privileged))
        self.app.processEvents()

    def test_the_dump_misses_some(self):
        self.assertTrue(self.snapshot.permission_notes)

    def test_cancelled_nothing_goes(self):
        _window, dialog = self.opened(lambda text: "7F3K")
        self.choose.return_value = None
        dialog.upload_button.click()
        self.app.processEvents()
        self.assertEqual(self.sent, [])
        self.assertEqual(dialog.upload_state, "ready")
        self.assertFalse(self.asked.called)

    def test_without_them_it_goes_as_it_is(self):
        _window, dialog = self.opened(lambda text: "7F3K")
        dialog.upload_button.click()
        self.wait_until(lambda: dialog.upload_state == "sent")
        self.assertEqual(len(self.sent), 1)
        self.assertFalse(self.asked.called)

    def test_added_it_goes_when_the_helper_answers(self):
        window, dialog = self.opened(lambda text: "7F3K")
        self.choose.return_value = 0
        dialog.upload_button.click()
        self.app.processEvents()
        self.assertTrue(self.asked.called)
        self.assertEqual(self.sent, [])
        self.assertEqual(dialog.upload_line.text(), _("report.upload.permissions.waiting"))
        self._sample(window, connected=True)
        self.wait_until(lambda: dialog.upload_state == "sent")
        self.assertEqual(self.sent, [dialog.report()])

    def test_refused_nothing_goes_and_it_says_so(self):
        window, dialog = self.opened(lambda text: "7F3K")
        self.choose.return_value = 0
        dialog.upload_button.click()
        self.app.processEvents()
        self._sample(window, connected=False)
        self.assertEqual(self.sent, [])
        self.assertEqual(dialog.upload_line.text(), _("report.upload.permissions.not_added"))
        self.assertTrue(dialog.upload_button.isEnabled())
        # And «Enviar» asks again.
        self.choose.return_value = 1
        dialog.upload_button.click()
        self.wait_until(lambda: dialog.upload_state == "sent")
        self.assertEqual(self.choose.call_count, 2)

    def test_without_them_what_goes_says_so(self):
        """Its tester can't be asked why: the report sent says it."""
        _window, dialog = self.opened(lambda text: "7F3K")
        dialog.upload_button.click()
        self.wait_until(lambda: dialog.upload_state == "sent")
        line = f"- **{_('report.head.asked')}:** {_('report.head.asked.without')}"
        self.assertIn(line, self.sent[0])

    def test_refused_and_then_without_them_says_the_last(self):
        """Added and refused, then sent without them: what was chosen last."""
        window, dialog = self.opened(lambda text: "7F3K")
        self.choose.return_value = 0
        dialog.upload_button.click()
        self.app.processEvents()
        self._sample(window, connected=False)
        self.choose.return_value = 1
        dialog.upload_button.click()
        self.wait_until(lambda: dialog.upload_state == "sent")
        self.assertIn(_("report.head.asked.without"), self.sent[0])

    def test_added_it_doesnt_say_without_them(self):
        window, dialog = self.opened(lambda text: "7F3K")
        self.choose.return_value = 0
        dialog.upload_button.click()
        self.app.processEvents()
        self._sample(window, connected=True)
        self.wait_until(lambda: dialog.upload_state == "sent")
        self.assertNotIn(_("report.head.asked"), self.sent[0])

    def test_with_the_helper_connected_it_doesnt_ask(self):
        window, dialog = self.opened(lambda text: "7F3K")
        self._sample(window, connected=True)
        dialog.upload_button.click()
        self.wait_until(lambda: dialog.upload_state == "sent")
        self.assertFalse(self.choose.called)


if __name__ == "__main__":
    unittest.main()
