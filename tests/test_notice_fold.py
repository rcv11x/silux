"""A notice in one line: what is happening and its button, in sight; why,
the command to copy, «Not now» and «Don't show again», under «More
information». Three paragraphs and four buttons per notice took more of a
page than its data.

The cases:
- a note with an explanation: its sentence in sight, the kind and the why
  folded;
- a note with nothing to explain: no «More information», its kind in the
  line's tooltip;
- a permission note: «Read with permissions» beside the line, «Not now» and
  «Don't show again» folded;
- a test's result (`fold=False`): told in full, title first, nothing folded;
- a kernel module: «Load now» in sight, the command folded, a failure to load
  in sight;
- Memory and Storage without permissions: one line and the button;
- the report: says what is folded, as nothing is clicked there.
"""

import unittest
from unittest import mock

from silux.i18n import _
from tests import qt
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


def shown(notice) -> list[str]:
    """What a notice shows, in reading order: by line, then left to right."""
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QLabel, QPushButton, QWidget

    app = qt.app()
    if notice.parentWidget() is None:
        notice.resize(900, notice.heightForWidth(900))
        notice.show()
    for _turn in range(3):
        app.processEvents()
    pieces = [w for w in notice.findChildren(QWidget)
              if isinstance(w, (QLabel, QPushButton)) and w.isVisibleTo(notice) and w.text()]
    where = {w: w.mapTo(notice, QPoint(0, 0)) for w in pieces}
    # The same line: within half a line's height.
    return [w.text() for w in sorted(pieces, key=lambda w: (where[w].y() // 12, where[w].x()))]


@unittest.skipIf(QApplication is None, "without PySide6")
class TestANote(unittest.TestCase):
    def setUp(self):
        qt.app()

    def test_its_sentence_in_sight_and_the_why_folded(self):
        from silux.ui.widgets import Notice

        notice = Notice("Kind", "What is happening.", "Why, and what to do.")
        self.addCleanup(notice.deleteLater)
        self.assertEqual(shown(notice), ["What is happening.", _("notice.more")])
        notice.more.click()
        self.assertEqual(shown(notice), ["What is happening.", _("notice.less"),
                                         "Kind", "Why, and what to do."])
        notice.more.click()
        self.assertEqual(shown(notice), ["What is happening.", _("notice.more")])

    def test_with_nothing_to_explain_its_kind_is_the_tooltip(self):
        from silux.ui.widgets import Notice

        notice = Notice("Kind", "What is happening.")
        self.addCleanup(notice.deleteLater)
        self.assertEqual(shown(notice), ["What is happening."])
        self.assertEqual(notice.line.toolTip(), "Kind")

    def test_a_permission_s_button_beside_and_how_to_put_it_away_folded(self):
        from silux.ui.widgets import Notice

        notice = Notice("Kind", "Read with permissions.", action="Read",
                        tone="action", dismissible=True)
        self.addCleanup(notice.deleteLater)
        self.assertEqual(shown(notice), ["Read with permissions.", "Read", _("notice.more")])
        notice.more.click()
        self.assertIn(_("perm.notice.later"), shown(notice))
        self.assertIn(_("perm.notice.never"), shown(notice))

    def test_a_result_is_told_in_full(self):
        from silux.ui.widgets import Notice

        notice = Notice("The headline", "The detail.", "More.", action="Retry", fold=False)
        self.addCleanup(notice.deleteLater)
        self.assertEqual(shown(notice), ["The headline", "The detail.", "More.", "Retry"])
        self.assertNotIn(_("notice.more"), shown(notice))


@unittest.skipIf(QApplication is None, "without PySide6")
class TestAModule(unittest.TestCase):
    def setUp(self):
        qt.app()

    def _notice(self):
        from silux.model import DriverHint
        from silux.ui.widgets import ModuleNotice

        hint = DriverHint(module="drivetemp", provides="the SATA drives' temperature",
                          command="sudo modprobe drivetemp")
        notice = ModuleNotice(hint, _("sensors.driver.title"), "Loading drivetemp…", True)
        self.addCleanup(notice.deleteLater)
        return notice

    def test_load_now_in_sight_and_the_command_folded(self):
        notice = self._notice()
        self.assertEqual(shown(notice), ["Loading drivetemp…", _("module.load.now"),
                                         _("notice.more")])
        notice.more.click()
        self.assertTrue(notice.command.isVisible())
        self.assertIn(_("module.load.until_boot"), shown(notice))

    def test_a_failure_to_load_stays_in_sight(self):
        notice = self._notice()
        notice.finished("permission denied")
        self.assertIn(_("module.load.failed").format(error="permission denied"), shown(notice))


@unittest.skipIf(QApplication is None, "without PySide6")
class TestOnThePages(unittest.TestCase):
    """The 5800X3D's dump, read without permissions: Memory with its SPD
    behind a reserved bus, Storage with its diagnosis behind permissions."""

    @classmethod
    def setUpClass(cls):
        qt.app()
        cls.snapshot = shared_snapshot(EQUIPOS / "5800x3d")

    def _page(self, window, section):
        from tests import geometry

        window.select_section(section)
        geometry.settle(qt.app())
        return window.stack.currentWidget()

    def test_storage_asks_in_one_line(self):
        from tests import pantalla

        with pantalla.Ventana(self.snapshot) as window:
            page = window.storage_page
            notice = page.elevation_card
            self._page(window, "Almacenamiento")
            self.assertEqual(shown(notice), [_("storage.health.line"), _("perm.read.button"),
                                             _("notice.more")])
            self.assertFalse(page.elevation_text.isVisible())
            notice.more.click()
            self.assertTrue(page.elevation_text.isVisible())
            self.assertTrue(page.explain_button.isVisible())

    def test_memory_asks_in_its_header_s_line(self):
        # «The detail per module needs administrator permissions [Read with
        # permissions]»: the line that says it, with its button.
        from tests import pantalla

        with pantalla.Ventana(self.snapshot) as window:
            page = window.memory_page
            self._page(window, "Memoria")
            self.assertEqual(shown(page.elevation), [_("memory.detail.needsroot"),
                                                     _("perm.read.button"), _("notice.more")])
            page.elevation.more.click()
            self.assertTrue(page.elevation_text.isVisible())
            self.assertTrue(page.explain_button.isVisible())

    def test_put_away_for_good_memory_and_board_still_ask(self):
        """With «Don't show again» the notices go, and a page whose datum
        needs permissions kept no way to ask: Memory, with no module read,
        said «needs permissions» with nothing to press."""
        import dataclasses

        from silux.settings import Preferences
        from silux.ui.app import MainWindow
        from tests import geometry

        prefs = dataclasses.replace(Preferences(), permission_notice_dismissed=True)
        window = MainWindow(prefs.normalized())
        self.addCleanup(window.close)
        window.show()
        window._on_sample(self.snapshot)
        geometry.settle(qt.app())
        self.assertFalse(window.home_page.permission_notice.isVisible())
        for section, button in (("Memoria", window.memory_page.elevation_button),
                                ("Placa base", window.board_page.elevation_button)):
            with self.subTest(section=section):
                self._page(window, section)
                self.assertTrue(button.isVisibleTo(window))
                # It warns first, as every way of asking does
                # (test_permission_entries), and asks nothing yet.
                with mock.patch.object(window.sampler, "request_elevation") as ask:
                    before = getattr(window, "_dialogo_permisos", None)
                    button.click()
                    dialog = getattr(window, "_dialogo_permisos", None)
                    self.assertIsNot(dialog, before)
                    self.assertTrue(dialog.isVisible())
                    dialog.close()
                ask.assert_not_called()

    def test_the_spd_reason_is_one_short_line(self):
        # With permissions on this board (the SMBIOS table read), the SPD
        # behind a bus nobody took: a line crossing the whole screen.
        from silux.ui.widgets import Notice
        from tests import pantalla
        from tests.test_nombres_de_zocalos import PLACAS, _con_la_tabla

        snapshot = _con_la_tabla(self.snapshot, PLACAS["Gigabyte X570 (AM4)"][0], {1, 3})
        with pantalla.Ventana(snapshot) as window:
            self._page(window, "Memoria")
            [notice] = window.memory_page.spd_reason.findChildren(Notice)
            self.assertEqual(shown(notice), [_("memory.na.nospd.short"), _("notice.more")])

    def test_the_report_says_what_is_folded(self):
        from silux.ui import full_report
        from silux.ui.widgets import Notice
        from tests import pantalla

        with pantalla.Ventana(self.snapshot) as window:
            page = self._page(window, "Memoria")
            hints = [n.hint for n in page.findChildren(Notice)
                     if n.isVisibleTo(page) and n.hint.text()]
            self.assertTrue(hints)
            self.assertFalse(any(h.isVisible() for h in hints))
            report = full_report.page_text(page)
        for hint in hints:
            with self.subTest(hint=hint.text()[:40]):
                self.assertIn(" ".join(hint.text().split()), report)
        self.assertIn(window.memory_page.elevation_text.text(), report)


@unittest.skipIf(QApplication is None, "without PySide6")
class TestItsButtonsBeside(unittest.TestCase):
    """Home's notice showed «Give permissions» over «More information»:
    folded into a column once while narrow, its buttons asked for one
    button's width, and the row never gave them more."""

    def test_narrow_then_wide_they_go_back_beside_each_other(self):
        from silux.ui.widgets import Notice

        qt.app()
        notice = Notice("Kind", "Read with permissions.", "Why.", action="Read",
                        tone="action", dismissible=True)
        self.addCleanup(notice.deleteLater)
        for width in (220, 1600):
            notice.resize(width, notice.heightForWidth(width))
            notice.show()
            for _turn in range(4):
                qt.app().processEvents()
        self.assertFalse(notice._top.folded)
        self.assertEqual(notice.action_button.y(), notice.more.y())


class TestEveryLineIsShort(unittest.TestCase):
    """A notice's line is what is happening, in one short line; the rest
    unfolds. Every note of every dump, which is what a notice's line says."""

    LONGEST = 90

    def _every_dump(self, folder):
        for note in shared_snapshot(folder).notes:
            with self.subTest(dump=folder.name, path=note.path):
                self.assertLessEqual(len(note.message), self.LONGEST, note.message)


per_dump(TestEveryLineIsShort, "every_dump", TestEveryLineIsShort._every_dump)


class TestEveryNoticeInOneLine(unittest.TestCase):
    """On every page of every dump, at 1280 × 800, a notice in sight is one
    line: folded, and its line not wrapped. Storage's «Un disco pide
    atención» took two, its title and a line per drive. A test's result,
    told in full, only comes after running one, and no dump has it."""

    def _every_dump(self, folder):
        from silux.ui.widgets import FoldingNotice
        from tests import geometry, pantalla, qt

        with pantalla.Ventana(shared_snapshot(folder)) as window:
            window.resize(1280, 800)
            for key, page in pantalla.recorrer(window):
                geometry.settle(qt.app())
                for notice in page.findChildren(FoldingNotice):
                    if not notice.isVisibleTo(page):
                        continue
                    line = notice.line
                    with self.subTest(dump=folder.name, page=key, line=line.text()):
                        self.assertFalse(notice.details.isVisibleTo(page), "unfolded")
                        # Its text's lines at its width, not its height: the
                        # row's button may make it taller.
                        self.assertLess(line.heightForWidth(line.width()),
                                        2 * line.fontMetrics().lineSpacing())


per_dump(TestEveryNoticeInOneLine, "every_dump", TestEveryNoticeInOneLine._every_dump)


if __name__ == "__main__":
    unittest.main()
