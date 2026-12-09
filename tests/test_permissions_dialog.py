"""«Al informe le faltan N datos»: adding them is the way the dialog leads.

The author asked (December 2026): «Añadir y enviar» was the default button
but looked like the other two. The first way of a choice is drawn as the
main one, as every other dialog's.
"""

import unittest

from silux.i18n import _
from tests import qt


class TestTheMainWay(unittest.TestCase):

    def test_add_and_send_is_the_main_button(self):
        from silux.ui.dialogs import ChoiceDialog

        qt.app()
        dialog = ChoiceDialog("t", "x", _("report.upload.permissions.add"),
                              _("report.upload.permissions.without"))
        self.addCleanup(dialog.deleteLater)
        self.assertEqual(dialog.first.text(), _("report.upload.permissions.add"))
        self.assertIs(dialog.defaultButton(), dialog.first)
        self.assertEqual(dialog.first.objectName(), "Primary")
        self.assertNotEqual(dialog.second.objectName(), "Primary")
        self.assertNotEqual(dialog.cancel.objectName(), "Primary")


if __name__ == "__main__":
    unittest.main()
