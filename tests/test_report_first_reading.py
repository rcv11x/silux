"""The report carries figures, never the screen's «Calculando…».

A report made right after Silux opened read «Calculando… 3.94 GHz» in Home:
on the first reading the pages put that word where a figure made of two
readings is coming, the report is the pages' text, and the preview was only
rebuilt when the permissions changed.
"""

import os
import tempfile
import unittest
from unittest import mock

from silux import render
from silux.i18n import _
from tests import qt
from tests.test_equipos import EQUIPOS
from tests.test_first_reading import _first_and_second

try:
    import shiboken6
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

DUMP = "5800x3d"


def home_lines(report: str) -> list[str]:
    section = report.split(f"\n## {_('nav.home')}\n", 1)[1]
    return section.split("\n## ", 1)[0].splitlines()


@unittest.skipIf(QApplication is None, "no PySide6")
class TestAReportFromTheFirstReading(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.first, cls.second = _first_and_second(EQUIPOS / DUMP)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp.name})
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_report_never_says_calculating(self):
        from silux.ui import full_report

        self.assertTrue(self.first.first_reading)
        text = full_report.build(self.first, sections=[_("nav.home"), _("nav.cpu")])
        self.assertNotIn(_("value.calculating"), text)

    def test_the_preview_takes_the_second_reading(self):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        window = MainWindow(Preferences().normalized())
        self.addCleanup(window.deleteLater)
        window.show()
        window._on_sample(self.first)
        window.settings_page.report_requested.emit()
        self.app.processEvents()
        dialog = window._report_preview
        self.addCleanup(lambda: shiboken6.isValid(dialog) and dialog.close())
        self.addCleanup(dialog.cancel_annex)

        window._on_sample(self.second)
        self.app.processEvents()
        usage = render.percent(self.second.cpu.usage_percent)
        self.assertTrue(any(line.startswith(usage) for line in home_lines(dialog.report())),
                        home_lines(dialog.report()))


if __name__ == "__main__":
    unittest.main()
