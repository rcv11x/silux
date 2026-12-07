"""OverDrive's table in force, read without the helper.

An RX 7900 XTX had its core raised to 2990 MHz, its memory to 1300 and its
core voltage down 20 mV, and the page said only «OverDrive: on». The
tables are the cards' `pp_od_clk_voltage`, as their dumps keep them.
"""

import pathlib
import tempfile
import unittest

from silux import render
from silux.i18n import _
from silux.providers import drm
from tests.test_equipos import EQUIPOS, shared_snapshot

# A Polaris's table: each state with its voltage, as amdgpu prints it.
POLARIS = """OD_SCLK:
0:        300MHz        750mV
1:        600MHz        769mV
7:       1340MHz       1150mV
OD_MCLK:
0:        300MHz        750mV
1:       2000MHz        950mV
OD_RANGE:
SCLK:     300MHz       2000MHz
MCLK:     300MHz       2250MHz
"""


class TestTheTable(unittest.TestCase):

    def test_the_7900_xtx(self):
        gpu = next(g for g in shared_snapshot(EQUIPOS / "7800x3d").gpus if g.driver == "amdgpu")
        self.assertEqual(gpu.clocks.od_core_hz, (500_000_000, 2_990_000_000))
        self.assertEqual(gpu.clocks.od_memory_hz, (97_000_000, 1_300_000_000))
        self.assertEqual(gpu.clocks.od_voltage_offset_mv, -20)
        self.assertEqual(render.overdrive_settings(gpu.clocks), " · ".join((
            _("gpu.od.core").format(low="500", high="2990"),
            _("gpu.od.memory").format(low="97", high="1300"),
            _("gpu.od.offset").format(mv="−20"))))

    def test_states_with_their_voltage(self):
        with tempfile.TemporaryDirectory() as folder:
            (pathlib.Path(folder) / "pp_od_clk_voltage").write_text(POLARIS)
            table = drm._overdrive_table(pathlib.Path(folder))
        self.assertEqual(table, {"od_core_hz": (300_000_000, 1_340_000_000),
                                 "od_memory_hz": (300_000_000, 2_000_000_000),
                                 "od_voltage_offset_mv": None})

    def test_no_table_says_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(drm._overdrive_table(pathlib.Path(folder)),
                             {"od_core_hz": None, "od_memory_hz": None,
                              "od_voltage_offset_mv": None})


class TestOnThePage(unittest.TestCase):

    def test_under_for_experts(self):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.graphics import GraphicsPage
        from tests import qt

        app = qt.app()
        snapshot = shared_snapshot(EQUIPOS / "7800x3d")
        page = GraphicsPage(theme.palette_for(app, "dark"), Preferences().normalized())
        self.addCleanup(page.deleteLater)
        page.apply(snapshot)
        app.processEvents()
        gpu = next(g for g in snapshot.gpus if g.driver == "amdgpu")
        section = page._sections[0]
        value = section.expert._values[_("gpu.expert.odset")]
        self.assertFalse(value.isHidden())
        self.assertEqual(value.full_text(),
                         render.overdrive_settings(gpu.clocks, gpu.memory_clock_scale))


if __name__ == "__main__":
    unittest.main()
