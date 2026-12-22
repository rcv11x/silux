"""A folded line, a link on a line of its own and a hybrid's kinds of core
start where the text by them does.

Network's «5 interfaces virtuales» began 15 px to its left, Memory's
«Medirla en Rendimiento ›» 8 px to its right, and CPU's «Núcleos P» 16 px to
its left.
"""

import unittest

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QLabel, QPushButton

from silux.settings import Preferences
from silux.ui import theme
from silux.ui.app import SECTIONS, MainWindow
from tests import geometry, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

# What the style sheet leaves before each kind's text.
PADDING = {"fold": 0, "flush": 0, "small": 6}
# Rounding, and the arrow's own side.
CLOSE = 3


def _left(widget, page) -> int:
    return widget.mapTo(page, QPoint(0, 0)).x()


class TestTheyStartTogether(unittest.TestCase):

    def _off(self, page) -> list[str]:
        """Each such line that starts where no other text of the page does."""
        labels = [label for label in page.findChildren(QLabel)
                  if label.isVisible() and label.text()]
        off = []
        for button in page.findChildren(QPushButton):
            if not button.isVisible() or button.objectName() != "TextButton":
                continue
            top = button.mapTo(page, QPoint(0, 0)).y()
            kind = next((k for k in PADDING if button.property(k)), None)
            start = _left(button, page) + (8 if kind is None else PADDING[kind])
            rows = [(label.mapTo(page, QPoint(0, 0)).y(), _left(label, page)) for label in labels]
            if any(abs(y - top) < button.height() and x < start - CLOSE for y, x in rows):
                continue                           # beside a text, not under it
            if rows and min(abs(x - start) for _y, x in rows) > CLOSE:
                off.append(f"{button.text()[:40]} at {start}")
        return off

    def test_on_every_page(self):
        app = qt.app()
        self.addCleanup(qt.reset_theme)
        for density in ("compact", "normal", "spacious"):
            theme.apply(app, "dark", density, "normal")
            for name in ("5800x3d", "i7-3517u"):
                window = MainWindow(Preferences(density=density).normalized())
                window.resize(1200, 2400)
                window.show()
                for _turn in range(2):
                    window._on_sample(shared_snapshot(EQUIPOS / name))
                for section, _active in SECTIONS:
                    window.select_section(section)
                    geometry.settle(app)
                    with self.subTest(density=density, dump=name, section=section):
                        self.assertEqual(self._off(window.stack.currentWidget()), [])
                qt.close_and_delete(window)

    def test_the_kinds_of_core(self):
        """Their name and the rule under it, with what they are the title of."""
        from silux.ui.pages.cpu import TypeSection
        from silux.ui.widgets import Divider

        app = qt.app()
        self.addCleanup(qt.reset_theme)
        for density in ("compact", "normal", "spacious"):
            theme.apply(app, "dark", density, "normal")
            window = MainWindow(Preferences(density=density).normalized())
            window.resize(1366, 768)
            window.show()
            window._on_sample(shared_snapshot(EQUIPOS / "i5-12450h"))
            window.select_section("nav.cpu")
            geometry.settle(app)
            page = window.cpu_page
            sections = page.findChildren(TypeSection)
            self.assertEqual(len(sections), 2)
            for section in sections:
                title = section.report_title_label
                rule = min(section.findChildren(Divider), key=lambda d: d.mapTo(section, QPoint(0, 0)).y())
                field = section.processor.findChildren(QLabel)[0]
                with self.subTest(density=density, title=title.text()):
                    self.assertEqual({_left(title, page), _left(rule, page)}, {_left(field, page)})
            qt.close_and_delete(window)


if __name__ == "__main__":
    unittest.main()
