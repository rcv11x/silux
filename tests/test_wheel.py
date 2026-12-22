"""The wheel moves the page, never the value of a control under it.

Scrolling Settings over its lists changed the theme, the interval or how long
the history is kept, and the page stopped there. One rule for the whole
interface (`widgets.LeavesTheWheel`), with the focus or without; an open list
scrolls, and the large charts keep their zoom (`test_history_view`).
"""

import ast
import pathlib
import unittest

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractSlider, QAbstractSpinBox, QComboBox, QScrollArea, QScrollBar

import silux.ui
from silux.settings import Preferences
from silux.ui.widgets import ElidingComboBox, LeavesTheWheel
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot

# Qt's controls the wheel changes, by the class the interface would start from.
MOVED_BY_THE_WHEEL = {"QComboBox", "QFontComboBox", "QSpinBox", "QDoubleSpinBox", "QDateEdit",
                      "QTimeEdit", "QDateTimeEdit", "QSlider", "QDial", "QTabBar", "QTabWidget"}


def _name(node) -> str:
    return node.attr if isinstance(node, ast.Attribute) else getattr(node, "id", "")


class TestTheRule(unittest.TestCase):

    def test_no_control_of_the_interface_is_a_bare_one_of_qts(self):
        """Also one a future page builds only for some machine."""
        bare = []
        for path in sorted(pathlib.Path(silux.ui.__file__).parent.rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and _name(node.func) in MOVED_BY_THE_WHEEL:
                    bare.append(f"{path.name}:{node.lineno} {_name(node.func)}()")
                elif isinstance(node, ast.ClassDef):
                    bases = [_name(base) for base in node.bases]
                    if MOVED_BY_THE_WHEEL & set(bases) and bases[0] != LeavesTheWheel.__name__:
                        bare.append(f"{path.name}:{node.lineno} class {node.name}")
        self.assertEqual(bare, [])


class TestTheWindow(unittest.TestCase):

    def setUp(self):
        from silux.ui.app import MainWindow

        self.app = qt.app()
        self.window = MainWindow(Preferences(window_width=900, window_height=680).normalized())
        self.addCleanup(qt.close_and_delete, self.window)
        self.window.resize(900, 680)
        self.window.show()
        self.window._on_sample(shared_snapshot(EQUIPOS / "5800x3d"))
        self._settle()

    def _settle(self):
        for _turn in range(5):
            self.app.processEvents()

    def _controls(self, page):
        return [w for kind in (QComboBox, QAbstractSpinBox, QAbstractSlider)
                for w in page.findChildren(kind) if not isinstance(w, QScrollBar)]

    @staticmethod
    def _value(control):
        return control.currentIndex() if isinstance(control, QComboBox) else control.value()

    @staticmethod
    def _scroll_of(control):
        """The nearest area round it with somewhere to go."""
        widget = control.parentWidget()
        while widget is not None:
            if isinstance(widget, QScrollArea) and widget.verticalScrollBar().maximum() > 0:
                return widget
            widget = widget.parentWidget()
        return None

    def _turn_over(self, control, up: bool):
        window = control.window()
        centre = control.mapTo(window, control.rect().center())
        QTest.wheelEvent(window.windowHandle(), centre, QPoint(0, 120 if up else -120))
        self._settle()

    def test_it_changes_none_and_moves_the_page(self):
        moved = checked = 0
        for section in ("nav.settings", "nav.benchmark", "nav.storage"):
            self.assertTrue(self.window.select_section(section))
            self._settle()
            page = self.window.stack.currentWidget()
            for control in self._controls(page):
                self.assertIsInstance(control, LeavesTheWheel)
                if not control.isVisibleTo(page) or not control.isEnabled():
                    continue
                area = self._scroll_of(control)
                for focus in (False, True):
                    if area is not None:
                        area.ensureWidgetVisible(control)
                    if focus:
                        control.setFocus(Qt.FocusReason.MouseFocusReason)
                    else:
                        control.clearFocus()
                    self._settle()
                    for up in (True, False):
                        before = self._value(control)
                        bar = area.verticalScrollBar() if area is not None else None
                        at = bar.value() if bar else 0
                        room = bar and (at > bar.minimum() if up else at < bar.maximum())
                        self._turn_over(control, up)
                        with self.subTest(section=section, control=control, focus=focus, up=up):
                            self.assertEqual(self._value(control), before)
                            checked += 1
                            if room:
                                self.assertNotEqual(bar.value(), at)
                                moved += 1
                        if area is not None:
                            area.ensureWidgetVisible(control)
                            self._settle()
        self.assertGreater(checked, 30)
        self.assertGreater(moved, 10)

    def test_an_open_list_scrolls(self):
        box = ElidingComboBox()
        self.addCleanup(qt.close_and_delete, box)
        box.addItems([f"Unidad {n}" for n in range(200)])
        box.show()
        box.showPopup()
        self._settle()
        bar = box.view().verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        view = box.view()
        popup = view.window()
        centre = view.viewport().mapTo(popup, view.viewport().rect().center())
        QTest.wheelEvent(popup.windowHandle(), centre, QPoint(0, -120))
        self._settle()
        self.assertGreater(bar.value(), 0)
        self.assertEqual(box.currentIndex(), 0)
        box.hidePopup()


if __name__ == "__main__":
    unittest.main()
