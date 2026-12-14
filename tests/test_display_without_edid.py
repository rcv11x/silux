"""An output the kernel calls connected, with no EDID, says what is missing (M4).

A B560M desktop's DP-1 read «sin identificar · 640 × 480»: the board's
converter to VGA, which the kernel sees as connected, with nothing plugged in
and no monitor data. What is missing is the monitor's data (EDID), and a
tooltip says, in general, why such an output has a resolution: without an
EDID the kernel offers its fallback modes, up to 1024 × 768, and on
DisplayPort prefers 640 × 480 (`drm_helper_probe_single_connector_modes`,
drivers/gpu/drm/drm_probe_helper.c, Linux 7.3).
"""

import unittest

from silux.i18n import _
from silux.ui.pages.graphics import GpuSection
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheTexts(unittest.TestCase):

    def test_the_author_s_words(self):
        # Approved by the author on 14 December.
        from silux import i18n

        self.addCleanup(i18n.set_language, i18n.current())
        for language, cell, tip in (
                ("es", "sin datos del monitor (EDID)",
                 "El kernel da esta salida por conectada, pero no ha podido leer los datos del "
                 "monitor (EDID). Sin ellos, ofrece unas resoluciones de reserva, hasta "
                 "1024 × 768, y en DisplayPort elige 640 × 480. Pasa con conversores a VGA "
                 "(algunas placas llevan uno), adaptadores y KVM."),
                ("en", "no monitor data (EDID)",
                 "The kernel considers this output connected, but couldn't read the monitor's "
                 "data (EDID). Without it, it offers fallback resolutions up to 1024 × 768, and "
                 "on DisplayPort it picks 640 × 480. This happens with VGA converters (some "
                 "motherboards have one), adapters and KVM switches.")):
            i18n.set_language(language)
            self.assertEqual(_("gpu.display.unknown"), cell)
            self.assertEqual(_("gpu.tip.noedid"), tip)


class TestOnThePage(unittest.TestCase):

    def test_the_b560m_s_dp1(self):
        from silux.ui.pages.graphics import DISPLAY_HEADERS

        qt.app()
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "i5-10400-b560m")) as window:
            window.select_section("Gráficos")
            table = window.graphics_page.findChildren(GpuSection)[0].displays
            column = DISPLAY_HEADERS.index("gpu.display.monitor")
            cells = {row[0].full_text(): row[column] for row in table._cells}
            self.assertEqual(cells["DP-1"].full_text(), _("gpu.display.unknown"))
            self.assertEqual(cells["DP-1"].toolTip(), _("gpu.tip.noedid"))
            # The monitor with its EDID keeps no such tip.
            self.assertNotEqual(cells["HDMI-A-2"].toolTip(), _("gpu.tip.noedid"))


if __name__ == "__main__":
    unittest.main()
