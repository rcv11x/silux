"""«What's new»: the CHANGELOG inside Silux, in both languages, and the card
over the window after an update and from «About Silux»."""

import dataclasses
import pathlib
import re
import unittest
from unittest import mock

from silux import __version__, changelog, render

ROOT = pathlib.Path(__file__).resolve().parent.parent

TEXT = """# Cambios

Introducción.

---

## Sin publicar

### ✨ Mejoras

- Algo nuevo

## 2026.12.6.1 (2026-12-06)

### 🐛 Arreglos

- El segundo del día

## 2026.12.6 (2026-12-06)

### 🚀 Destacado

- **Algo gordo**

## 2026.12.5 (2026-12-04)

- Uno

## 2026.12.1

- Sin fecha en su título

## 0.4-prueba14 (27 de noviembre de 2026)

- Una prueba
"""


class TestTheChangelog(unittest.TestCase):
    def test_only_the_dated_versions_newest_first(self):
        entries = changelog.parse(TEXT)
        self.assertEqual([e.version for e in entries],
                         ["2026.12.6.1", "2026.12.6", "2026.12.5", "2026.12.1"])
        self.assertEqual(entries[0].body, "### 🐛 Arreglos\n\n- El segundo del día")

    def test_the_day_is_its_heading_s_or_its_number_s(self):
        days = {e.version: e.day.isoformat() for e in changelog.parse(TEXT)}
        # Published a day before its number says.
        self.assertEqual(days["2026.12.5"], "2026-12-04")
        self.assertEqual(days["2026.12.1"], "2026-12-01")

    def test_the_day_of_a_version_with_a_code_name(self):
        # Published a day before its number says: without reading past the
        # name, the day would be the number's.
        for heading in ("## 2026.12.5 «Thompson» (2026-12-04)",
                        '## 2026.12.5 "Torres Quevedo" (2026-12-04)'):
            with self.subTest(heading=heading):
                entry, = changelog.parse(f"{heading}\n\n- Uno\n")
                self.assertEqual((entry.version, entry.day.isoformat(), entry.body),
                                 ("2026.12.5", "2026-12-04", "- Uno"))

    def test_a_code_name_is_the_same_in_both_languages_and_never_used_twice(self):
        names = {language: re.findall(r'(?m)^## (\S+) [«"]([^«»"]+)[»"] \(',
                                      (ROOT / name).read_text(encoding="utf-8"))
                 for language, name in changelog.FILES.items()}
        self.assertEqual(names["es"], names["en"])
        used = [name for _version, name in names["es"]]
        self.assertEqual(len(used), len(set(used)), used)

    def test_a_version_s_notes_end_at_the_next_heading_of_any_kind(self):
        last = changelog.parse(TEXT)[-1]
        self.assertEqual(last.body, "- Sin fecha en su título")

    def test_what_an_update_skipped(self):
        entries = changelog.parse(TEXT)
        skipped = changelog.since(entries, "2026.12.5", "2026.12.6.1")
        self.assertEqual([e.version for e in skipped], ["2026.12.6.1", "2026.12.6"])
        self.assertEqual(changelog.since(entries, "2026.12.6.1", "2026.12.6.1"), [])
        self.assertEqual(changelog.since(entries, "0.4.0rc14", "2026.12.5")[0].version,
                         "2026.12.5")
        self.assertEqual(changelog.since(entries, "", "2026.12.5"), [])

    def test_this_version_and_those_before_it(self):
        entries = changelog.parse(TEXT)
        self.assertEqual([e.version for e in changelog.recent(entries, "2026.12.6", 2)],
                         ["2026.12.6", "2026.12.5"])

    def test_the_newest_entry_calls_this_window_by_its_name(self):
        """It said «Qué hay de nuevo» of a window called «Novedades»: whoever
        reads the entry looks for a name the program doesn't have."""
        text = (ROOT / changelog.FILES["es"]).read_text(encoding="utf-8")
        newest = re.split(r"(?m)^## ", text)[1]
        self.assertNotIn("Qué hay de nuevo", newest)

    def test_missing_or_unreadable_is_nothing(self):
        self.assertEqual(changelog.load("es", ROOT / "no-such-folder"), [])

    def test_both_languages_have_the_same_versions_and_days(self):
        spanish, english = changelog.load("es"), changelog.load("en")
        self.assertTrue(spanish)
        self.assertEqual([(e.version, e.day) for e in spanish],
                         [(e.version, e.day) for e in english])
        # Each with the day it came out written in its heading.
        for name in changelog.FILES.values():
            text = (ROOT / name).read_text(encoding="utf-8")
            for entry in changelog.parse(text):
                with self.subTest(file=name, version=entry.version):
                    self.assertRegex(text, rf"(?m)^## {re.escape(entry.version)}"
                                           rf'(?: [«"][^«»"]+[»"])? \({entry.day.isoformat()}\)$')
        # This version's own entry, once it is published.
        if f"## {__version__}" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"):
            self.assertEqual(spanish[0].version, __version__)

    def test_inside_the_package_they_are_the_repository_s(self):
        for name in changelog.FILES.values():
            with self.subTest(name=name):
                self.assertEqual((changelog.FOLDER / name).read_text(encoding="utf-8"),
                                 (ROOT / name).read_text(encoding="utf-8"))

    def test_sections_a_level_down_with_their_emoji(self):
        notes = "### 🚀 Destacado\n### ⚠️ Known issues\n### Mejoras\n- 🚀 stays in a line"
        self.assertEqual(render.changelog_markdown(notes),
                         "#### 🚀 Destacado\n#### ⚠️ Known issues\n#### Mejoras\n"
                         "- 🚀 stays in a line")

    def test_without_an_emoji_font_without_their_emoji(self):
        notes = "### 🚀 Destacado\n### ⚠️ Known issues\n### Mejoras\n- 🚀 stays in a line"
        self.assertEqual(render.changelog_markdown(notes, emoji=False),
                         "#### Destacado\n#### Known issues\n#### Mejoras\n"
                         "- 🚀 stays in a line")


class Window(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tests import qt
        from tests.test_equipos import EQUIPOS, shared_snapshot

        cls.app = qt.app()
        cls.snapshot = shared_snapshot(EQUIPOS / "5800x3d")

    def window(self, **prefs):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow
        from tests import qt

        prefs.setdefault("welcome_shown", True)
        prefs = dataclasses.replace(Preferences(), **prefs).normalized()
        window = MainWindow(prefs)
        # Deleted now and only if it still lives: `TestItsSize` deletes its
        # windows before each theme, and `deleteLater` alone left them alive.
        self.addCleanup(qt.close_and_delete, window)
        window.resize(1280, 800)
        window.show()
        window._on_sample(self.snapshot)
        self.app.processEvents()
        return window

    def card(self, window):
        from silux.ui.whatsnew import WhatsNew

        self.app.processEvents()
        cards = [card for card in window.findChildren(WhatsNew) if card.isVisible()]
        return cards[0] if cards else None


ENTRIES = changelog.parse(TEXT)

# Fixed notes for the card's size, not the CHANGELOG's: retouching an old
# entry or its format must not change what these tests look at.
SHORT = {
    "es": "## 2026.12.5 (2026-12-04)\n\n### 🐛 Arreglos\n\n"
          "- La prueba de CPU no empezaba en la AppImage\n",
    "en": "## 2026.12.5 (2026-12-04)\n\n### 🐛 Fixed\n\n"
          "- The CPU test didn't start in the AppImage\n",
}
LONG = {
    "es": "## 2026.12.6 (2026-12-05)\n\n### 🚀 Destacado\n\n"
          "- **Algo gordo**: con una frase larga que explica qué cambia\n\n### ✨ Mejoras\n\n"
          + "".join(f"- La mejora número {n}, contada en una línea que ocupa casi dos\n"
                    for n in range(1, 31)),
    "en": "## 2026.12.6 (2026-12-05)\n\n### 🚀 Highlights\n\n"
          "- **Something big**: with a long sentence saying what changes\n\n### ✨ Improved\n\n"
          + "".join(f"- Improvement number {n}, told in a line that takes almost two\n"
                    for n in range(1, 31)),
}


class TestItsBackground(Window):
    def test_the_page_under_it_never_shows_through(self):
        """The pages' cards lost their box, and this one with them: its title
        and buttons were written over the page's own text."""
        from PySide6.QtCore import QPoint

        from silux.ui import theme

        from tests import qt

        self.addCleanup(qt.reset_theme)
        for tone in ("dark", "light"):
            theme.apply(self.app, tone, "normal", "normal")
            window = self.window(theme=tone)
            window.select_section("nav.about")
            card = window.show_whats_new(ENTRIES[:2]).card
            self.app.processEvents()
            picture = window.grab().toImage()
            surface = theme.palette_for(self.app, tone).q("surface").rgb()
            corner = card.mapTo(window, QPoint(0, 0))
            # Its margin, all around: nothing of its own is written there.
            inside = [(x, y) for x in range(12, card.width() - 12, 7)
                      for y in (3, card.height() - 4)]
            inside += [(x, y) for y in range(12, card.height() - 12, 7)
                       for x in (3, card.width() - 4)]
            other = [(x, y) for x, y in inside
                     if picture.pixel(corner.x() + x, corner.y() + y) != surface]
            with self.subTest(theme=tone):
                self.assertEqual(other, [])


class TestAfterAnUpdate(Window):
    def test_every_version_it_skipped_over_the_window(self):
        window = self.window(last_run_version="2026.12.5")
        with mock.patch.object(changelog, "load", return_value=ENTRIES), \
                mock.patch("silux.ui.app.__version__", "2026.12.6.1"):
            window._note_this_version()
        window._show_skipped()
        card = self.card(window)
        self.assertIsNotNone(card)
        self.assertEqual([e.version for e in card.entries], ["2026.12.6.1", "2026.12.6"])
        self.assertEqual(card.title.text(), _t("whatsnew.title.many"))
        text = card.text.toPlainText()
        for seen in ("2026.12.6.1", "2026.12.6", "El segundo del día", "Algo gordo",
                     render.day(ENTRIES[1].day)):
            self.assertIn(seen, text)
        self.assertEqual(card.geometry(), window.rect())

    def test_each_version_under_the_title_and_each_section_under_it(self):
        from silux.ui import whatsnew

        window = self.window()
        with mock.patch.object(whatsnew, "has_emoji_font", return_value=True):
            card = window.show_whats_new(ENTRIES[:2])
        levels = {}
        block = card.text.document().begin()
        while block.isValid():
            levels[block.text()] = block.blockFormat().headingLevel()
            block = block.next()
        self.assertEqual(levels["2026.12.6"], 3)
        self.assertEqual(levels["🚀 Destacado"], 4)

    def test_without_an_emoji_font_the_sections_go_without(self):
        from silux.ui import whatsnew

        window = self.window()
        with mock.patch.object(whatsnew, "has_emoji_font", return_value=False):
            card = window.show_whats_new(ENTRIES[:2])
        text = card.text.toPlainText()
        self.assertIn("Destacado", text)
        self.assertNotIn("🚀", text)

    def test_one_version_with_its_day_under_the_title(self):
        window = self.window()
        card = window.show_whats_new(ENTRIES[1:2])
        self.assertEqual(card.title.text(), _t("whatsnew.title").format(version="2026.12.6"))
        self.assertEqual(card.date.text(), render.day(ENTRIES[1].day))
        self.assertTrue(card.date.isVisibleTo(card))

    def test_never_the_first_time(self):
        window = self.window(last_run_version="", welcome_shown=False)
        with mock.patch.object(window, "show_whats_new") as shown:
            window._note_this_version()
            self.app.processEvents()
        shown.assert_not_called()

    def test_nothing_without_its_notes(self):
        window = self.window()
        self.assertIsNone(window.show_whats_new([]))


class TestItsSize(Window):
    """As tall as its notes, with a floor, and a scroll bar only for what
    doesn't fit: one version in English took a bar for a line."""

    def shown(self, entries):
        window = self.window()
        self._shown = getattr(self, "_shown", []) + [window]
        card = window.show_whats_new(entries)
        for _turn in range(5):
            self.app.processEvents()
        return window, card

    def each_language_and_letter(self):
        from silux import i18n
        from silux.ui import theme
        from tests import qt

        before = i18n.current()
        self.addCleanup(i18n.set_language, before)
        self.addCleanup(theme.apply, self.app, "dark", "normal")
        # Run before the theme is put back: cleanups go last first.
        self.addCleanup(lambda: [qt.close_and_delete(w) for w in getattr(self, "_shown", [])])
        for scale in ("normal", "grande"):
            # The windows checked already, deleted before the theme changes:
            # it repolished every window left alive (`qt.close_and_delete`).
            for window in getattr(self, "_shown", []):
                qt.close_and_delete(window)
            self._shown = []
            theme.apply(self.app, "dark", "normal", scale)
            for language in ("es", "en"):
                i18n.set_language(language)
                yield scale, language

    def test_a_version_that_fits_has_no_scroll_bar(self):
        for scale, language in self.each_language_and_letter():
            window, card = self.shown(changelog.parse(SHORT[language]))
            with self.subTest(scale=scale, language=language):
                self.assertEqual(card.text.verticalScrollBar().maximum(), 0)
                self.assertLess(card.card.height(), window.height() * 0.82)
            card.close()

    def test_a_version_that_does_not_fit_scrolls_from_its_beginning(self):
        # Only once the card is as tall as it may be, with the bar in sight,
        # and what shows first is the start of the version, not its middle.
        from PySide6.QtCore import QPoint

        for scale, language in self.each_language_and_letter():
            window, card = self.shown(changelog.parse(LONG[language]))
            bar = card.text.verticalScrollBar()
            with self.subTest(scale=scale, language=language):
                self.assertGreater(bar.maximum(), 0)
                self.assertTrue(bar.isVisible())
                self.assertAlmostEqual(card.card.height(), round(window.height() * 0.82),
                                       delta=2)
                self.assertEqual(bar.value(), 0)
                self.assertTrue(card.title.isVisible())
                self.assertIn("2026.12.6", card.title.text())
                top = card.text.cursorForPosition(QPoint(0, 0)).block()
                self.assertEqual(top, card.text.document().firstBlock())
                self.assertIn("Destacado" if language == "es" else "Highlights", top.text())
            card.close()

    def test_short_notes_keep_a_floor(self):
        from PySide6.QtGui import QFontMetrics

        from silux.ui import theme, whatsnew
        window, card = self.shown(ENTRIES[-1:])
        line = QFontMetrics(theme.ui_font(theme.METRICS.base_pt)).height()
        self.assertGreaterEqual(card.text.viewport().height(), whatsnew.MIN_LINES * line - 2)

    def test_every_version_scrolls_at_its_share_of_the_window(self):
        window, card = self.shown(changelog.load("es"))
        self.assertGreater(card.text.verticalScrollBar().maximum(), 0)
        self.assertAlmostEqual(card.card.height(), round(window.height() * 0.82), delta=2)


class TestClosing(Window):
    def test_the_cross_close_esc_and_the_veil(self):
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest

        window = self.window()
        for how in ("cross", "close", "escape", "veil"):
            with self.subTest(how=how):
                card = window.show_whats_new(ENTRIES)
                self.assertIs(self.card(window), card)
                if how == "cross":
                    card.close_button.click()
                elif how == "close":
                    card.close_text.click()
                elif how == "escape":
                    QTest.keyClick(card, Qt.Key.Key_Escape)
                else:
                    QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=QPoint(2, 2))
                self.assertIsNone(self.card(window))
                self.assertIsNone(window._whats_new)

    def test_a_click_on_the_card_leaves_it(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        window = self.window()
        card = window.show_whats_new(ENTRIES)
        QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=card.card.geometry().center())
        self.assertIs(self.card(window), card)


class TestOnGitHub(Window):
    def test_it_opens_the_release_with_the_system_s_environment(self):
        from silux import system_env, updates

        window = self.window()
        card = window.show_whats_new(ENTRIES)
        with mock.patch.object(system_env, "open_path") as opened:
            card.github.click()
        opened.assert_called_once_with(f"{updates.RELEASES_URL}/tag/2026.12.6.1")


class TestFromAbout(Window):
    def test_its_button_opens_this_version_and_the_five_before(self):
        window = self.window()
        button = window.about_page.whats_new_button
        self.assertEqual(button.text(), _t("sidebar.version.tip"))
        button.click()
        card = self.card(window)
        self.assertIsNotNone(card)
        expected = changelog.recent(changelog.load("es"), __version__)
        self.assertEqual([e.version for e in card.entries], [e.version for e in expected])
        self.assertLessEqual(len(card.entries), changelog.RECENT)


def _t(key: str) -> str:
    from silux.i18n import _

    return _(key)


if __name__ == "__main__":
    unittest.main()
