"""The labels that elide hold no text document.

A label selectable with the mouse keeps a whole `QTextDocument` to select in:
with every page open there were 954, most of them the names and values of the
fields. Copying doesn't need it: a click copies a value, and the right button
offers «Copiar» on any of them, names included.
"""

import unittest

from silux.i18n import _
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtGui import QTextDocument
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "no PySide6")
class TestNoDocumentInTheFields(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def test_with_every_page_open(self):
        from silux.ui.widgets import ElidingLabel

        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            for _key, _page in pantalla.recorrer(window):
                pass
            owners = []
            for document in window.findChildren(QTextDocument):
                owner = document.parent()
                while owner is not None and not owner.isWidgetType():
                    owner = owner.parent()
                if isinstance(owner, ElidingLabel):
                    owners.append(owner.full_text())
        self.assertEqual(owners, [])


@unittest.skipIf(QApplication is None, "no PySide6")
class TestCopyWithTheRightButton(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def _label(self, text):
        from silux.ui.widgets import ElidingLabel

        label = ElidingLabel(text)
        label.resize(40, 20)
        label.show()
        self.addCleanup(label.deleteLater)
        return label

    def test_it_copies_the_whole_text_not_the_elided_one(self):
        label = self._label("AMD Ryzen 7 5800X3D 8-Core Processor")
        self.assertNotEqual(label.text(), label.full_text())
        menu = label.copy_menu()
        self.addCleanup(menu.deleteLater)
        self.assertEqual([a.text() for a in menu.actions()], [_("app.copy")])
        menu.actions()[0].trigger()
        self.assertEqual(QApplication.clipboard().text(),
                         "AMD Ryzen 7 5800X3D 8-Core Processor")

    def test_a_missing_value_has_nothing_to_copy(self):
        for text in ("", "—"):
            with self.subTest(text=text):
                self.assertIsNone(self._label(text).copy_menu())


if __name__ == "__main__":
    unittest.main()
