"""«About Silux», the sidebar's last entry: what it says, its links, and that
it says nothing of the machine. Also the bar's foot, which it made room in:
«New version», this version's report and the coffee.

The cases: both themes and languages, the narrowest window and a laptop's; an
AppImage and the code; with and without a new version, and with no network; a
build with no commit; somebody who donated.
"""

import contextlib
import dataclasses
import json
import pathlib
import re
import tempfile
import unittest
from unittest import mock

from PySide6.QtCore import QPoint, Qt, QUrl
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QMessageBox

from silux import __version__, db, i18n, system_env, updates
from silux.i18n import _
from silux.model import to_jsonable
from silux.settings import Preferences
from silux.ui import full_report, theme
from silux.ui.pages import about
from silux.ui.widgets import Card, Plegable
from tests import geometry, qt
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_interface_language import visible_texts

ROOT = pathlib.Path(__file__).resolve().parent.parent
# One line with three links.
OF_THE_PROJECT = (about.LICENCE_URL, about.CODE_URL, about.BUG_URL)


def _place(widget) -> tuple:
    """Where the keyboard is: which widget, and in a label, on which link."""
    return widget, widget.selectedText() if isinstance(widget, QLabel) else ""


NEWER = updates.Release(version=(2099, 1, 1), tag="2099.1.1", url="https://example.invalid")


@contextlib.contextmanager
def _window(width=1400, height=900, tone="dark", language="es", **prefs):
    from silux.ui.app import MainWindow

    app = qt.app()
    before = i18n.current()
    i18n.set_language(language)
    preferences = Preferences(theme=tone, window_width=width, window_height=height,
                              **prefs).normalized()
    theme.apply(app, tone, preferences.density, preferences.font_scale)
    window = MainWindow(preferences)
    try:
        window.resize(width, height)
        window.show()
        window._on_sample(shared_snapshot(EQUIPOS / "i5-10400"))
        window.select_section("nav.about")
        geometry.settle(app)
        yield window
    finally:
        qt.close_and_delete(window)
        i18n.set_language(before)
        qt.reset_theme()


class TestThePage(unittest.TestCase):

    def test_the_last_entry_of_the_bar(self):
        with _window() as window:
            last = window.nav.item(window.nav.count() - 1)
            self.assertEqual(last.text(), _("nav.about"))
            self.assertFalse(last.icon().isNull())
            self.assertIs(window.stack.currentWidget(), window.about_page)
            texts = visible_texts(window.about_page)
            self.assertIn(f"Silux {__version__}", texts)
            # And Settings keeps only what is a setting.
            window.select_section("nav.settings")
            geometry.settle(qt.app())
            titles = [c._title_label.text() for c in window.settings_page.findChildren(Card)
                      if c._title_label is not None]
            self.assertEqual(titles[-2:], [_("settings.reset.do"), _("uninstall.group")])
            self.assertNotIn(_("about.credits"), visible_texts(window.settings_page))

    def test_it_stays_in_sight_when_a_battery_comes_up(self):
        """A dock or a UPS, with the window low: one more row, above it."""
        with _window(900, 480) as window:
            nav = window.nav
            window.resize(900, window.minimumHeight())
            geometry.settle(qt.app())
            self.assertGreater(nav.closest_height(), nav.viewport().height(), "the list scrolls")
            batteries = shared_snapshot(EQUIPOS / "celeron-n4000").batteries
            self.assertTrue(batteries)
            window._on_sample(dataclasses.replace(
                shared_snapshot(EQUIPOS / "i5-10400"), batteries=batteries))
            geometry.settle(qt.app())
            self.assertLessEqual(nav.visualItemRect(nav.currentItem()).bottom(),
                                 nav.viewport().height())

    def test_the_third_party_list_comes_folded(self):
        with _window() as window:
            page = window.about_page
            fold = page.third_party
            self.assertIsInstance(fold, Plegable)
            self.assertFalse(fold.abierto())
            self.assertNotIn("libcpuid", visible_texts(page))
            fold.boton.click()
            geometry.settle(qt.app())
            self.assertIn("libcpuid", visible_texts(page))

    def test_ai_is_said_and_no_maker_of_it_named(self):
        """The author's decision, in either language and unfolded."""
        for language in ("es", "en"):
            with self.subTest(language), _window(language=language) as window:
                page = window.about_page
                page.third_party.set_abierto(True)
                geometry.settle(qt.app())
                texts = [label.text() for label in page.findChildren(QLabel)]
                self.assertIn(_("about.ai.name"), texts)
                self.assertIn(_("about.ai"), texts)
                self.assertNotRegex(" ".join(texts), r"(?i)claude|anthropic")

    def test_the_columns_dont_read_as_one_line(self):
        """At 1280 px, «…reviso cada cambio.» ended against «Las pruebas de
        rendimiento.», in the column beside."""
        for width in (900, 1280, 1920):
            with self.subTest(width=width), _window(width, 900) as window:
                page = window.about_page
                labels = [label for label in page.findChildren(QLabel)
                          if label.isVisibleTo(page) and label.text()]
                left = next(label for label in labels if label.text() == _("about.ai"))
                right = next(label for label in labels if label.text() == _("about.rust"))
                ends = left.mapTo(page.widget(), QPoint(left.width(), 0)).x()
                starts = right.mapTo(page.widget(), QPoint(0, 0)).x()
                self.assertGreater(starts - ends, 2 * left.fontMetrics().height())

    def test_the_licences_button_as_the_others(self):
        """In grey it looked switched off."""
        with _window() as window:
            page = window.about_page
            self.assertEqual(page.notices_button.objectName(), page.whats_new_button.objectName())

    def test_the_licence_the_code_and_where_to_report_a_bug_in_sight(self):
        """The licence was only in Qt's line, and neither link was anywhere."""
        with _window(900, 680) as window:
            label = window.about_page.project_links
            self.assertTrue(label.isVisibleTo(window.about_page))
            self.assertFalse(label.visibleRegion().isEmpty())
            self.assertIn("GPL-3.0", label.text())
            for url in (about.LICENCE_URL, about.CODE_URL, about.BUG_URL):
                self.assertIn(f'href="{url}"', label.text())
        self.assertTrue((ROOT / about.LICENCE_URL.rpartition("/")[2]).is_file())
        self.assertTrue(list((ROOT / ".github" / "ISSUE_TEMPLATE").glob("*bug*")))

    def test_who_is_thanked_as_plain_text(self):
        """Badges made the names look like tags."""
        self.assertTrue(db.thanks())
        with _window() as window:
            page = window.about_page
            self.assertEqual(page.thanks_names.text(), ", ".join(db.thanks()))
            self.assertEqual([label for label in page.findChildren(QLabel)
                              if label.objectName() == "Badge"], [])

    def test_which_copy_it_is_can_be_copied(self):
        for build in ("20261222.abc1234", ""):
            with self.subTest(build=build), mock.patch.object(about, "build_id",
                                                              return_value=build):
                page = about.AboutPage(theme.palette_for(qt.app(), "dark"))
                self.addCleanup(page.deleteLater)
                self.assertEqual(page.build_label.text(), build)
                self.assertEqual(page.build_label.isVisibleTo(page), bool(build))
                self.assertTrue(page.build_label.textInteractionFlags()
                                & Qt.TextInteractionFlag.TextSelectableByMouse)

    def test_it_is_built_anew_with_the_theme(self):
        with _window() as window:
            before = window.about_page
            window._on_preferences(Preferences(theme="light").normalized())
            geometry.settle(qt.app())
            self.assertIsNot(window.about_page, before)
            self.assertIs(window.stack.currentWidget(), window.about_page)

    def _nothing_cut(self, language: str, tone: str):
        for width, height in ((505, 480), (640, 480), (900, 680), (1366, 768)):
            with self.subTest(width=width), _window(width, height, tone, language) as window:
                page = window.about_page
                page.third_party.set_abierto(True)
                geometry.settle(qt.app(), 12)
                self.assertEqual(page.horizontalScrollBar().maximum(), 0)
                room = page.viewport().width()
                for label in page.findChildren(QLabel):
                    if not label.isVisibleTo(page) or not label.text():
                        continue
                    left = label.mapTo(page.widget(), QPoint(0, 0)).x()
                    self.assertGreaterEqual(left, 0)
                    self.assertLessEqual(left + label.width(), room, label.text())
                    self.assertGreaterEqual(label.height(), label.heightForWidth(label.width()),
                                            label.text())

    def test_nothing_cut_in_spanish_on_the_dark_theme(self):
        self._nothing_cut("es", "dark")

    def test_nothing_cut_in_english_on_the_light_theme(self):
        self._nothing_cut("en", "light")


class TestItsLinks(unittest.TestCase):

    def test_each_opens_with_the_systems_environment(self):
        """Not through Qt, which in an AppImage hands its own libraries to
        the browser."""
        with tempfile.TemporaryDirectory() as folder:
            donors = pathlib.Path(folder) / "donors.json"
            donors.write_text(json.dumps(["Alba"]), encoding="utf-8")
            db.donors.cache_clear()
            self.addCleanup(db.donors.cache_clear)
            with mock.patch.object(db, "DONORS", donors), \
                    mock.patch.object(system_env, "open_path") as opened, _window() as window:
                page = window.about_page
                self.assertEqual(page.donor_names.text(), "Alba")
                rich = [label for label in page.findChildren(QLabel) if "<a href" in label.text()]
                self.assertEqual(len(rich), 3)
                for label in rich:
                    self.assertFalse(label.openExternalLinks())
                    for url in re.findall(r'href="([^"]+)"', label.text()):
                        label.linkActivated.emit(url)
                window.coffee_button.click()
                page.show_notices()
                self.assertFalse(page.notices.text.openExternalLinks())
                page.notices.text.anchorClicked.emit(QUrl("https://example.invalid/licence"))
                page.notices.text.anchorClicked.emit(QUrl("file:///etc/passwd"))
                page.notices.close()
        ko_fi = "https://ko-fi.com/rcv11x"
        self.assertEqual(sorted(call.args[0] for call in opened.call_args_list),
                         sorted(["https://discord.gg/YEctcwHZCQ", ko_fi, ko_fi, *OF_THE_PROJECT,
                                 "https://example.invalid/licence"]))

    def test_each_is_reached_with_tab_and_opened_with_enter(self):
        """Tab went past them, from button to button. In a normal window and
        in the narrowest, where the page scrolls to them; and nowhere without
        a link does it stop."""
        app = qt.app()
        for size in ((900, 680), (505, 480)):
            with self.subTest(size=size), mock.patch.object(db, "donors", lambda: ("Alba",)), \
                    mock.patch.object(system_env, "open_path") as opened, _window(*size) as window:
                window.activateWindow()
                QTest.qWaitForWindowActive(window)
                page = window.about_page
                page.whats_new_button.setFocus(Qt.FocusReason.TabFocusReason)
                stops, seen = [], set()
                while (stop := app.focusWidget()) is not None and _place(stop) not in seen:
                    seen.add(_place(stop))
                    stops.append(stop)
                    if isinstance(stop, QLabel):
                        self.assertFalse(stop.visibleRegion().isEmpty())
                        QTest.keyClick(stop, Qt.Key.Key_Return)
                    QTest.keyClick(stop, Qt.Key.Key_Tab)
                    geometry.settle(app)
                self.assertIn(page.notices_button, stops)
                self.assertEqual(sorted(call.args[0] for call in opened.call_args_list),
                                 sorted(["https://discord.gg/YEctcwHZCQ", "https://ko-fi.com/rcv11x",
                                         *OF_THE_PROJECT]))
                self.assertEqual([stop.text() for stop in stops if isinstance(stop, QLabel)
                                  and "<a href" not in stop.text()], [])

    def test_shift_tab_goes_past_them_too(self):
        """It stayed for good on a link its label begins with (Discord's)."""
        app = qt.app()
        with mock.patch.object(db, "donors", lambda: ("Alba",)), _window(900, 680) as window:
            window.activateWindow()
            QTest.qWaitForWindowActive(window)
            page = window.about_page
            page.notices_button.setFocus(Qt.FocusReason.BacktabFocusReason)
            stops = []
            while (stop := app.focusWidget()) is not page.whats_new_button and len(stops) < 40:
                stops.append(stop)
                QTest.keyClick(stop, Qt.Key.Key_Backtab)
                geometry.settle(app)
            self.assertIs(app.focusWidget(), page.whats_new_button)
            links = [stop for stop in stops if isinstance(stop, QLabel)]
            self.assertEqual(len(links), 2 + len(OF_THE_PROJECT), "each link, once")

    def test_whats_new(self):
        with _window() as window:
            QTest.mouseClick(window.about_page.whats_new_button, Qt.MouseButton.LeftButton)
            card = window._whats_new
            self.assertIsNotNone(card)
            self.assertTrue(card.entries)


class TestItSaysNoLessThanThereIs(unittest.TestCase):
    """The logos were «the processors' and the graphics cards'» when most are
    of boards and computers; and the network, without the download."""

    def _says(self, key, words):
        self.addCleanup(i18n.set_language, i18n.current())
        for language, said in words.items():
            i18n.set_language(language)
            for word in said:
                with self.subTest(language=language, word=word):
                    self.assertIn(word, _(key))

    def test_whose_logos_it_carries(self):
        from silux.ui import brand

        for maker in ("intel", "nvidia", "gigabyte", "lenovo"):
            file, _tint = brand.logo_file(maker, dark=False)
            self.assertTrue((pathlib.Path(brand.__file__).parent / "assets" / file).is_file())
        self._says("about.logos", {
            "es": ("procesadores", "gráficas", "placas", "equipos"),
            "en": ("processors", "graphics cards", "motherboards", "computers")})

    def test_when_it_goes_on_the_network(self):
        self._says("about.network", {
            "es": ("buscar y bajar versiones", "Ajustes", "«Enviar»", "servidor", "Discord", "IP"),
            "en": ("check for and download new versions", "Settings", '"Send"', "server",
                   "Discord", "IP")})


class TestTheLog(unittest.TestCase):

    def test_its_button_opens_it_or_says_why_not(self):
        with _window() as window:
            page = window.about_page
            self.assertTrue(page.log_button.isVisibleTo(window))
            self.assertFalse(page.log_note.isVisibleTo(window))
            with mock.patch.object(about.logfile, "open_it", return_value="No hay registro"):
                QTest.mouseClick(page.log_button, Qt.MouseButton.LeftButton)
            self.assertTrue(page.log_note.isVisibleTo(window))
            self.assertEqual(page.log_note.text(), "No hay registro")
            with mock.patch.object(about.logfile, "open_it", return_value=None):
                QTest.mouseClick(page.log_button, Qt.MouseButton.LeftButton)
            self.assertFalse(page.log_note.isVisibleTo(window))

    def test_its_tip_does_not_promise_too_much(self):
        """A folder's name of the person's may be in it."""
        for language, look in (("es", "échale un vistazo antes de compartirlo"),
                               ("en", "take a look before you share it")):
            with self.subTest(language), _window(language=language) as window:
                self.assertIn(look, window.about_page.log_button.toolTip())

    def test_without_one_yet_nothing_breaks(self):
        """A window of the tests keeps no log, as one that couldn't."""
        with tempfile.TemporaryDirectory() as folder, _window() as window, \
                mock.patch.dict("os.environ", {"XDG_DATA_HOME": folder}), \
                mock.patch.object(system_env, "open_path") as opened:
            window.about_page.log_button.click()
            self.assertEqual(window.about_page.log_note.text(), _("log.open.none"))
        opened.assert_not_called()


class TestItSaysNothingOfTheMachine(unittest.TestCase):

    def test_neither_in_the_report_nor_to_copy_nor_in_the_json(self):
        """The prototype went into every dump's report: a section is in it
        unless it is left out by name."""
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "i5-10400")
        self.assertNotIn("about", full_report.section_ids())
        report = full_report.build(snapshot, inside_app=True)
        for text in (_("nav.about"), _("about.card.people"), _("about.thanks"), db.thanks()[0]):
            self.assertNotIn(text, report)
        self.assertNotIn("about", to_jsonable(snapshot))
        with _window() as window:
            self.assertIsNone(window.page_as_text())
            self.assertFalse(window._copy_page_button.isVisibleTo(window))
            window.select_section("nav.cpu")
            self.assertTrue(window._copy_page_button.isVisibleTo(window))


class TestTheNewVersionsButton(unittest.TestCase):

    def _found(self, window, release, error=None):
        window._version_nueva = None
        window._buscada(release, error)
        geometry.settle(qt.app())

    def test_with_one_and_without(self):
        for language in ("es", "en"):
            for width, height in ((640, 480), (900, 680)):
                with self.subTest(language=language, width=width), \
                        _window(width, height, language=language) as window:
                    button = window.update_button
                    self.assertFalse(button.isVisibleTo(window.nav_panel))
                    self._found(window, NEWER)
                    self.assertTrue(button.isVisibleTo(window.nav_panel))
                    self.assertEqual(button.text(), _("updates.button.short"))
                    # Whole, on one line; which one, on hover.
                    self.assertGreaterEqual(button.width(), button.sizeHint().width())
                    self.assertIn("2099.1.1", button.toolTip())
                    button.click()
                    geometry.settle(qt.app())
                    self.assertIs(window.stack.currentWidget(), window.settings_page)
                    install = window.settings_page.update_install
                    self.assertFalse(install.visibleRegion().isEmpty())
                    self.assertIn("2099.1.1", install.text())
                    self._found(window, None)
                    self.assertFalse(button.isVisibleTo(window.nav_panel))
                    self.assertFalse(install.isVisibleTo(window.settings_page))

    def test_folded_an_arrow(self):
        with _window(nav_folded=True) as window:
            self._found(window, NEWER)
            self.assertEqual(window.update_button.text(), "↑")
            self.assertIn("2099.1.1", window.update_button.toolTip())

    def test_over_the_reports_ask_the_coffee_and_the_version_last(self):
        with _window(900, 680, report_pending=__version__) as window:
            self._found(window, NEWER)
            foot = (window.update_button, window.report_notice, window.coffee_button,
                    window.version_button)
            for widget in foot:
                self.assertTrue(widget.isVisibleTo(window.nav_panel))
            for upper, lower in zip(foot, foot[1:]):
                self.assertLess(upper.geometry().bottom(), lower.geometry().top())
            self.assertEqual([w for w in window.nav_panel.children()
                              if w.isWidgetType() and w.isVisibleTo(window.nav_panel)
                              and w.geometry().top() > window.version_button.geometry().top()], [])

    def test_with_no_network(self):
        with _window() as window:
            self._found(window, None, updates.UpdateError("connection"))
            self.assertFalse(window.update_button.isVisibleTo(window.nav_panel))
            self.assertTrue(window.settings_page.update_status.text())
            self.assertIn(f"Silux {__version__}", visible_texts(window.about_page))

    def test_an_appimage_installs_it_and_the_code_says_how(self):
        with _window() as window, mock.patch.object(window, "_lanzar") as run, \
                mock.patch.object(QMessageBox, "information") as said:
            self._found(window, NEWER)
            with mock.patch.object(updates, "replaceable_path", return_value=None), \
                    mock.patch.object(updates, "own_appimage", return_value=None):
                window._actualizar()
            run.assert_not_called()
            self.assertIn(NEWER.url, said.call_args.args[2])
            with mock.patch.object(updates, "replaceable_path",
                                   return_value=pathlib.Path("/x/Silux.AppImage")):
                window._actualizar()
            run.assert_called_once()
            self.assertIn("2099.1.1", window.update_button.text())
            self.assertFalse(window.update_button.isEnabled())


if __name__ == "__main__":
    unittest.main()
