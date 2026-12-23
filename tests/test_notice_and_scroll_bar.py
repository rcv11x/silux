"""A page's texts and its scroll bar don't take turns without end.

A text's room sets how many lines it takes; those, whether the page needs
its scroll bar; and the bar took from the text's room. Where the two
disagreed, the page was laid out ten thousand times until the stack was
full: Memory on ryzen9-7950x, in English, spacious, 505 px wide, and the
board on ryzen5-4600h with the window as tall as the page. The bar's room is
now always kept.
"""

import dataclasses
import unittest
from unittest import mock

from PySide6.QtCore import QEvent, QObject, Qt

from silux.ui import theme, widgets
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

# A page settles in a dozen or so; this is far from both.
MOST = 200


class TestTheyDontTakeTurns(unittest.TestCase):

    def setUp(self):
        self.app = qt.app()
        self.times = 0
        original = widgets.FoldingNotice._keep_buttons_whole

        def counted(notice):
            self.times += 1
            # Stopped here, not by the stack: past it Python can't go on.
            if self.times <= MOST:
                original(notice)

        patch = mock.patch.object(widgets.FoldingNotice, "_keep_buttons_whole", counted)
        patch.start()
        self.addCleanup(patch.stop)

    def settle(self):
        for _turn in range(4):
            self.app.processEvents()

    def test_the_memory_page_that_did(self):
        snapshot = shared_snapshot(EQUIPOS / "ryzen9-7950x")
        with pantalla.Ventana(snapshot) as window:
            window._on_preferences(dataclasses.replace(
                window.prefs, language="en", density="spacious"))
            window._on_sample(snapshot)
            window.resize(505, 768)
            window.select_section("nav.board")
            self.settle()
            self.times = 0
            # The first time it is opened, with nothing laid out yet.
            window.select_section("nav.memory")
            self.settle()
            self.assertLess(self.times, MOST)

    def test_the_line_grows_with_the_window(self):
        """What it gives up is the scroll bar's room, not the window's."""
        page = widgets.ScrollPage()
        self.addCleanup(page.deleteLater)
        page.setWidgetResizable(True)
        notice = widgets.FoldingNotice("a line " * 30)
        notice.add_button(widgets.Button("Read with permissions"))
        page.setWidget(notice)
        page.show()
        rooms = []
        for width in (500, 505, 512, 700, 900):
            self.times = 0
            page.resize(width, 400)
            self.settle()
            rooms.append(notice.line.maximumWidth())
        self.assertEqual([b - a for a, b in zip(rooms, rooms[1:])], [5, 7, 188, 200])


class _Turns(QObject):
    """How many times a page's content changes size."""

    def __init__(self, page):
        super().__init__()
        self.page, self.times = page, 0
        page.widget().installEventFilter(self)

    def eventFilter(self, _content, event):  # noqa: N802
        if event.type() == QEvent.Type.Resize:
            self.times += 1
            if self.times > MOST:
                # Stopped here, not by the stack: past it Python can't go on.
                self.page.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        return False


class TestTheBarsRoom(unittest.TestCase):

    def setUp(self):
        self.app = qt.app()

    def settle(self):
        for _turn in range(4):
            self.app.processEvents()

    def test_a_window_as_tall_as_its_page(self):
        snapshot = shared_snapshot(EQUIPOS / "ryzen5-4600h")
        with pantalla.Ventana(snapshot) as window:
            window._on_preferences(dataclasses.replace(
                window.prefs, language="en", density="spacious", font_scale="máximo"))
            window._on_sample(snapshot)
            window.select_section("nav.board")
            window.resize(871, 3000)
            self.settle()
            page = window.stack.currentWidget()
            around = window.height() - page.viewport().height()
            bar = page.verticalScrollBar().sizeHint().width()
            content = page.widget().layout()
            width = page.widget().width()
            fits = {content.totalHeightForWidth(width + more) + around for more in (-bar, 0, bar)}
            for height in range(min(fits) - 2, max(fits) + 3):
                turns = _Turns(page)
                window.resize(871, height)
                self.settle()
                page.widget().removeEventFilter(turns)
                self.assertLess(turns.times, 20, height)

    def test_it_is_kept_and_empty_while_nothing_scrolls(self):
        # With Silux's theme, as it always is: Qt's own bar draws its edges.
        self.addCleanup(qt.reset_theme)
        theme.apply(self.app, "dark", "normal")
        page = widgets.ScrollPage()
        self.addCleanup(page.deleteLater)
        page.setWidgetResizable(True)
        page.setWidget(widgets.QWidget())
        page.resize(400, 300)
        page.show()
        widths = []
        for tall, scrolls in ((100, False), (900, True), (100, False)):
            page.widget().setMinimumHeight(tall)
            self.settle()
            widths.append(page.viewport().width())
            bar = page.verticalScrollBar()
            self.assertEqual((bar.isVisible(), bar.isEnabled()), (True, scrolls), tall)
            image = bar.grab().toImage()
            colours = {image.pixel(x, y) for x in range(image.width()) for y in range(image.height())}
            self.assertEqual(len(colours) > 1, scrolls, "the handle, only when there is somewhere to go")
        self.assertEqual(len(set(widths)), 1, widths)


if __name__ == "__main__":
    unittest.main()
