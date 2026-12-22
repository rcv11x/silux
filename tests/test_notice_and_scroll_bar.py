"""A notice's line and its page's scroll bar don't take turns without end.

The line's room sets how many lines it takes; those, whether the page needs
its scroll bar; and the bar takes from the line's room. Where the two
disagreed, Memory was laid out ten thousand times until the stack was full:
ryzen9-7950x, in English, spacious, 505 px wide.
"""

import dataclasses
import unittest
from unittest import mock

from silux.ui import widgets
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


if __name__ == "__main__":
    unittest.main()
