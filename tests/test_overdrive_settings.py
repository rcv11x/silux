"""OverDrive's table in force, read without the helper.

An RX 7900 XTX had its core raised to 2990 MHz, its memory to 1300 and its
core voltage down 20 mV, and the page said only «OverDrive: on». The
tables are the cards' `pp_od_clk_voltage`, as their dumps keep them.
"""

import pathlib
import tempfile
import unittest
from unittest import mock

from silux import render
from silux.i18n import _
from silux.model import GpuClocks
from silux.providers import drm
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados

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
                                 "od_voltage_offset_mv": None,
                                 "od_lets": ("core", "memory", "voltage")})

    def test_no_table_says_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(drm._overdrive_table(pathlib.Path(folder)),
                             {"od_core_hz": None, "od_memory_hz": None,
                              "od_voltage_offset_mv": None, "od_lets": ()})


class TestWhatItLetsChange(unittest.TestCase):
    """An integrated one's table has the core clock alone, and it said that
    the driver lets «clocks and voltages» be changed."""

    CLOCK, CLOCKS, BOTH = ("gpu.expert.on.core", "gpu.expert.on.clocks", "gpu.expert.on")

    def test_every_dump_s(self):
        expected = {
            self.CLOCK: {"athlon-3000g", "custom-apu-0405", "custom-apu-0405-steamos",
                         "custom-apu-0405-steamos-wifi", "ryzen-ai-max-395", "ryzen-ai5-430",
                         "ryzen-ai9-hx370", "ryzen5-2500u", "ryzen5-4600h",
                         "ryzen5-5600g-rx5500xt", "ryzen7-5700u", "ryzen7-5825u",
                         "ryzen7-8700g", "ryzen7-8745hs", "ryzen9-7900", "ryzen9-9950x3d",
                         "ryzen9-9950x3d-rtx5090"},
            # The Polaris's have each state's voltage; the Navi's, an offset.
            self.BOTH: {"7800x3d", "i5-8600k", "i7-4790-void", "ryzen3-3100", "ryzen3-3100-idle",
                        "ryzen7-5700x3d", "ryzen9-7950x"}}
        found = {}
        for folder in volcados():
            for gpu in shared_snapshot(folder).gpus:
                if gpu.clocks.overdrive:
                    found.setdefault(render.overdrive_key(gpu.clocks), set()).add(folder.name)
        self.assertEqual(found, expected)

    def test_each_table(self):
        for text, key in (
                ("OD_SCLK:\n0: 200Mhz\n1: 1100Mhz\n", self.CLOCK),
                # Renoir's and Cezanne's, without the colon.
                ("OD_SCLK\n0: 200Mhz\n1: 2000Mhz\nOD_RANGE\nSCLK: 200Mhz 2000Mhz\n", self.CLOCK),
                ("OD_SCLK:\n0: 200Mhz\nOD_MCLK:\n1: 875MHz\n", self.CLOCKS),
                (POLARIS, self.BOTH),
                ("OD_SCLK_OFFSET:\n0Mhz\nOD_MCLK:\n0: 97Mhz\nOD_VDDGFX_OFFSET:\n0mV\n", self.BOTH),
                # A Vega 20's or a Navi 10's curve.
                ("OD_SCLK:\n0: 800Mhz\nOD_MCLK:\n1: 875MHz\nOD_VDDC_CURVE:\n0: 800MHz 711mV\n",
                 self.BOTH),
                # Published and empty, or with nothing known: only that it is on.
                ("", "gpu.expert.on.alone"), ("OD_FAN_CURVE:\n0: 0C 0%\n", "gpu.expert.on.alone")):
            with self.subTest(text=text), tempfile.TemporaryDirectory() as folder:
                (pathlib.Path(folder) / "pp_od_clk_voltage").write_text(text)
                self.assertEqual(render.overdrive_key(GpuClocks(
                    overdrive=True, **drm._overdrive_table(pathlib.Path(folder)))), key)

    def test_the_table_is_read_once_a_sample(self):
        """The driver answers each reading of it."""
        read = []
        real = drm.read_text

        def counting(path, *args, **kwargs):
            read.append(str(path))
            return real(path, *args, **kwargs)

        with mock.patch.object(drm, "read_text", counting), \
                tempfile.TemporaryDirectory() as folder:
            (pathlib.Path(folder) / "pp_od_clk_voltage").write_text(POLARIS)
            drm._clocks(pathlib.Path(folder), pathlib.Path(folder))
        self.assertEqual(sum(path.endswith("pp_od_clk_voltage") for path in read), 1)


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
