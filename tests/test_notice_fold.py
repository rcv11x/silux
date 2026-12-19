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

from silux.i18n import _
from tests import qt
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

    def test_memory_and_storage_ask_in_one_line(self):
        from tests import pantalla

        with pantalla.Ventana(self.snapshot) as window:
            for section, page, notice, line in (
                    ("Memoria", window.memory_page, window.memory_page.elevation,
                     _("memory.card.modules")),
                    ("Almacenamiento", window.storage_page,
                     window.storage_page.elevation_card, _("storage.health.line"))):
                with self.subTest(section=section):
                    self._page(window, section)
                    self.assertEqual(shown(notice), [line, _("perm.read.button"),
                                                     _("notice.more")])
                    self.assertFalse(page.elevation_text.isVisible())
                    notice.more.click()
                    self.assertTrue(page.elevation_text.isVisible())
                    self.assertTrue(page.explain_button.isVisible())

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


if __name__ == "__main__":
    unittest.main()
