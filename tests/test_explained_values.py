"""Over a «—» whose tooltip says why, the pointer is the one that asks (the
author's decision).

With the notices that only said a datum can't be read moved to the «—»'s
tooltip, the why is no longer on the page: nothing said it was there. A
dotted underline did for a while, and read as a mistake. A figure whose
tooltip says where it comes from keeps its pointer: asked everywhere, it no
longer said «something is missing here».

Not reached with Tab yet: a label that takes focus gets a whole text
document from QLabel (with every page open there would be hundreds), and
the first one took a window's initial focus. It stays without focus.

The cases: a dash with its why (the pointer, no focus, no document); one
without it; a figure with an explanation; one that is copied with a click,
which gets its hand back; a cut value whose tooltip is only its whole text;
a value that changes (its explanation went with the old one); a row's
tooltip, which says nothing of the cell's dash; every dash of the pages.
"""

import unittest

from tests import qt

try:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTextDocument
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestExplainedValues(unittest.TestCase):

    def setUp(self):
        from silux.ui.widgets import ElidingLabel
        qt.app()
        self.label = ElidingLabel("x")
        self.addCleanup(qt.close_and_delete, self.label)
        self.label.set_full_text("100 MHz")
        self.label.resize(240, 30)
        self.label.show()

    def asks(self) -> bool:
        return self.label.cursor().shape() == Qt.CursorShape.WhatsThisCursor

    def test_over_a_dash_with_its_why_the_pointer_asks(self):
        self.label.set_full_text("—")
        self.assertFalse(self.asks())
        plain = self.label.grab().toImage()
        self.label.setToolTip("El firmware no lo publica.")
        self.assertTrue(self.label.explained())
        self.assertTrue(self.asks())
        # And nothing is drawn for it.
        self.assertEqual(self.label.grab().toImage(), plain)

    def test_a_figure_with_a_tooltip_doesnt(self):
        self.label.setToolTip("Lo publica el firmware (CPPC).")
        self.assertTrue(self.label.explained())
        self.assertFalse(self.asks())

    def test_one_that_is_copied_gets_its_hand_back(self):
        self.label.hacer_copiable()
        self.label.set_full_text("—")
        self.label.setToolTip("El firmware no lo publica.")
        self.assertTrue(self.asks())
        # The same again, as each sample does.
        self.label.setToolTip("El firmware no lo publica.")
        self.label.set_full_text("200 MHz")
        self.assertEqual(self.label.cursor().shape(), Qt.CursorShape.PointingHandCursor)

    def test_with_an_explanation_it_takes_no_focus(self):
        self.label.set_full_text("—")
        self.label.setToolTip("El firmware no lo publica.")
        # No focus, and so no text document of its own.
        qt.app().processEvents()
        self.assertEqual(self.label.focusPolicy(), Qt.FocusPolicy.NoFocus)
        self.assertEqual(self.label.findChildren(QTextDocument), [])

    def test_a_cut_value_whose_tooltip_is_its_text_isnt_explained(self):
        self.label.set_full_text("100 MHz " * 20)
        self.label.resize(80, 30)
        self.assertTrue(self.label.toolTip())          # the whole text
        self.assertFalse(self.label.explained())

    def test_a_new_value_takes_the_old_explanation_away(self):
        self.label.set_full_text("—")
        self.label.setToolTip("El firmware no lo publica.")
        self.label.set_full_text("200 MHz")
        self.assertFalse(self.label.explained())
        self.assertEqual(self.label.cursor().shape(), Qt.CursorShape.ArrowCursor)

    def test_a_rows_tooltip_says_nothing_of_a_dash(self):
        self.label.set_full_text("—")
        self.label.set_row_tooltip("PCI 0000:02:00.0")
        self.assertFalse(self.asks())

    def test_every_dash_of_the_pages(self):
        """Whatever built it, and in whatever order: with its why, it asks;
        without one, or with a figure, it doesn't."""
        from silux import render
        from silux.ui.widgets import ElidingLabel
        from tests import pantalla
        from tests.test_equipos import EQUIPOS, shared_snapshot

        dashes = 0
        for dump in ("fx-8150", "i5-10400", "5800x3d"):
            with pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
                for section in ("CPU", "Placa base", "Memoria", "Gráficos", "Almacenamiento",
                                "Red", "Dispositivos", "Sistema"):
                    window.select_section(section)
                    qt.app().processEvents()
                    for label in window.stack.currentWidget().findChildren(ElidingLabel):
                        wanted = label.explained() and label.full_text().strip() == render.DASH
                        dashes += wanted
                        with self.subTest(dump=dump, section=section, text=label.full_text()):
                            self.assertEqual(label.cursor().shape()
                                             == Qt.CursorShape.WhatsThisCursor, wanted)
        self.assertGreater(dashes, 3)


if __name__ == "__main__":
    unittest.main()
