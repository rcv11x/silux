"""OpenCL's compute units are named as OpenCL's.

An RX 7800 XT's card said «60 unidades de cómputo» and its OpenCL row «30
unidades de cómputo»: with ROCm, on RDNA, each of OpenCL's is two CUs (a
WGP). Each driver counts in its own way (an Iris Xe's rusticl, 5 subslices
of its 80 execution units), so the row says whose count it is.
"""

import unittest

from silux.i18n import _
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def _opencl_cell(dump: str):
    """The OpenCL row's detail cell: its text and its tooltip."""
    from silux.settings import Preferences
    from silux.ui import theme
    from silux.ui.pages.graphics import GraphicsPage

    app = qt.app()
    snapshot = shared_snapshot(EQUIPOS / dump)
    page = GraphicsPage(theme.palette_for(app, "dark"), Preferences().normalized())
    try:
        page.apply(snapshot)
        app.processEvents()
        for gpu, section in zip(snapshot.gpus, page._sections):
            for row, api in enumerate(gpu.apis):
                if api.name == "OpenCL":
                    cell = section.apis._cells[row][3]
                    return cell.full_text(), cell.toolTip()
        raise AssertionError("no OpenCL row")
    finally:
        page.deleteLater()


class TestWhoseCount(unittest.TestCase):

    def test_the_rx_7800_xt(self):
        text, tip = _opencl_cell("ryzen7-5700x")
        self.assertEqual(text, _("gpu.units.count").format(n=30))
        self.assertIn(_("gpu.tip.opencl.units"), tip)

    def test_an_iris_xe_with_rusticl(self):
        text, tip = _opencl_cell("i5-1135g7")
        self.assertEqual(text, _("gpu.units.count").format(n=5))
        self.assertIn(_("gpu.tip.opencl.units"), tip)

    def test_the_words(self):
        self.assertEqual(_("gpu.units.count").format(n=30), "30 unidades de cómputo de OpenCL")


if __name__ == "__main__":
    unittest.main()
