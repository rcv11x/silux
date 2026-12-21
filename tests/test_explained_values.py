"""A «—» whose tooltip says why is underlined with dots (the author's
decision).

With the notices that only said a datum can't be read moved to the «—»'s
tooltip, the why is no longer on the page: nothing said it was there. Now a
«—» with its why has a dotted underline. A figure whose tooltip says where
it comes from keeps the tooltip without the dots: underlined everywhere,
they no longer said «something is missing here».

Not reached with Tab yet: a label that takes focus gets a whole text
document from QLabel (with every page open there would be hundreds), and
the first one took a window's initial focus. It stays without focus.

The cases: a value with an explanation (underlined, no focus, no
document); the same value without one (not underlined); a cut value whose
tooltip is only its whole text (not explained); a value that changes (its
explanation went with the old one); a dash with its why (the CPU page's).
"""

import unittest

from tests import qt

try:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTextDocument
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


def _ink_below_text(label) -> int:
    """How many pixels have ink in the rows under the baseline, where the
    underline goes and the letters (but descenders) don't."""
    image = label.grab().toImage()
    metrics = label.fontMetrics()
    rect = label.contentsRect()
    baseline = rect.top() + (rect.height() - metrics.height()) / 2 + metrics.ascent()
    rows = range(int(baseline + 1), min(image.height(), int(baseline + metrics.descent() + 2)))
    background = image.pixelColor(image.width() - 1, 0)
    width = metrics.horizontalAdvance(label.text())
    return sum(1 for y in rows for x in range(rect.left(), rect.left() + width)
               if image.pixelColor(x, y) != background)


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestExplainedValues(unittest.TestCase):

    def setUp(self):
        from silux.ui.widgets import ElidingLabel
        qt.app()
        self.label = ElidingLabel("x")
        self.addCleanup(qt.close_and_delete, self.label)
        # A text with no descenders: only an underline paints below it.
        self.label.set_full_text("100 MHz")
        self.label.resize(240, 30)
        self.label.show()

    def test_a_dash_with_its_why_is_underlined(self):
        self.label.set_full_text("—")
        plain = _ink_below_text(self.label)
        self.label.setToolTip("El firmware no lo publica.")
        self.assertTrue(self.label.explained())
        self.assertGreater(_ink_below_text(self.label), plain)

    def test_a_figure_with_a_tooltip_isnt(self):
        # Only a «—»: a figure saying where it comes from on hover keeps its
        # tooltip and has no dots (the author's review).
        self.label.setToolTip("Lo publica el firmware (CPPC).")
        self.assertTrue(self.label.explained())
        self.assertEqual(_ink_below_text(self.label), 0)

    def test_with_an_explanation_it_takes_no_focus(self):
        self.label.set_full_text("—")
        self.label.setToolTip("El firmware no lo publica.")
        # No focus, and so no text document of its own.
        qt.app().processEvents()
        self.assertEqual(self.label.focusPolicy(), Qt.FocusPolicy.NoFocus)
        self.assertEqual(self.label.findChildren(QTextDocument), [])

    def test_without_one_it_isnt(self):
        self.assertFalse(self.label.explained())
        self.assertEqual(_ink_below_text(self.label), 0)

    def test_a_cut_value_whose_tooltip_is_its_text_isnt_explained(self):
        self.label.set_full_text("100 MHz " * 20)
        self.label.resize(80, 30)
        self.assertTrue(self.label.toolTip())          # the whole text
        self.assertFalse(self.label.explained())

    def test_a_new_value_takes_the_old_explanation_away(self):
        self.label.setToolTip("Lo publica el firmware (CPPC).")
        self.label.set_full_text("200 MHz")
        self.assertFalse(self.label.explained())
        self.assertEqual(_ink_below_text(self.label), 0)

    def test_the_cpu_pages_dash_with_its_why(self):
        from silux.i18n import _
        from tests import pantalla
        from tests.test_equipos import EQUIPOS, shared_snapshot

        with pantalla.Ventana(shared_snapshot(EQUIPOS / "fx-8150")) as window:
            window.select_section("CPU")
            qt.app().processEvents()
            section = next(iter(window.cpu_page._sections.values()))
            self.assertTrue(section.clocks.value_label(_("cpu.clock.base")).explained())


if __name__ == "__main__":
    unittest.main()
