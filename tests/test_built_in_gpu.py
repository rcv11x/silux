"""Where an integrated GPU is: in the processor or in the chipset.

An APU's Vega 3 said «PCIe 3.0 × 16» in its header, in Clocks and link and
on the board's list: that link is the processor's own wiring, not a slot.
Its Resizable BAR said «activo»: the processor sees all of its memory. Home
named its temperature «Gráfica», though its driver reads the whole chip's.
And an old Intel's graphics in the GM965 chipset was said to be in the
processor.
"""

import unittest

from silux.i18n import _
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def _report(dump: str, sections) -> str:
    from silux.ui import full_report

    qt.app()
    return full_report.build(shared_snapshot(EQUIPOS / dump), sections=sections)


class TestWhereItIs(unittest.TestCase):

    def test_by_maker_and_generation(self):
        for dump, where in (("athlon-3000g", "cpu"), ("celeron-n4000", "cpu"),
                            ("i5-10400", "cpu"), ("celeron-560", "chipset"),
                            ("5800x3d", None), ("ryzen3-4100", None)):
            with self.subTest(dump=dump):
                gpu = shared_snapshot(EQUIPOS / dump).gpus[0]
                self.assertEqual(gpu.built_in, where)

    def test_radeon_by_its_pci_table(self):
        # radeon has no ioctl that says it: a Beema's R5 showed as a card.
        gpu = shared_snapshot(EQUIPOS / "a8-6410").gpus[0]
        self.assertEqual((gpu.driver, gpu.device_id), ("radeon", 0x9851))
        self.assertTrue(gpu.integrated)
        self.assertEqual(gpu.built_in, "cpu")

    def test_radeon_in_the_chipset(self):
        from silux.model import Gpu
        from silux.providers.drm import _is_integrated

        rs780 = dict(driver="radeon", vendor="AMD", vendor_id=0x1002, device_id=0x9610)
        self.assertTrue(_is_integrated(rs780))
        self.assertEqual(Gpu(integrated=True, vendor_id=0x1002, device_id=0x9610).built_in,
                         "chipset")
        hd7570m = dict(driver="radeon", vendor="AMD", vendor_id=0x1002, device_id=0x6841)
        self.assertFalse(_is_integrated(hd7570m))


class TestAnApu(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.graphics = _report("athlon-3000g", ["graficos"])
        cls.home = _report("athlon-3000g", ["inicio"])
        cls.board = _report("athlon-3000g", ["placa"])

    def test_no_slot_link(self):
        for text in (self.graphics, self.home, self.board):
            self.assertNotIn("PCIe 3.0 × 16", text)
        # Where it is, in the header's whole line, in the processor it is in
        # (the author's review); its codename, in its table.
        self.assertIn("\n" + " · ".join((
            _("gpu.header.in").format(processor="Athlon 3000G"),
            f"3 {_('gpu.units.cu')}", _("gpu.header.system_ram"))) + "\n", self.graphics)
        self.assertIn("Picasso/Raven 2", self.graphics)
        self.assertIn(_("gpu.na.apu.link"), self.graphics)
        self.assertIn(f"| AMD Radeon Vega 3 Graphics | {_('board.pci.oncpu')} |", self.board)

    def test_no_resizable_bar(self):
        self.assertNotIn(f"- {_('gpu.vram.rebar')}:", self.graphics)
        self.assertIn(_("gpu.na.apu.rebar"), self.graphics)

    def test_its_temperature_is_the_chips(self):
        # Home's Temperatures card names it so when it heads the card; below
        # it never goes, as the graphics card's own card shows it.
        from PySide6.QtWidgets import QApplication

        from silux.settings import Preferences
        from silux.ui.pages.home import HomePage
        from silux.ui.theme import palette_for

        qt.app()
        home = HomePage(palette_for(QApplication.instance(), "dark"), Preferences())
        self.addCleanup(home.deleteLater)
        readings = home._temperature_readings(shared_snapshot(EQUIPOS / "athlon-3000g"))
        self.assertIn(("gpu", _("home.temp.gpu.shared")), [r[:2] for r in readings])


class TestWhoseTemperature(unittest.TestCase):
    """Only some APUs' drivers give the chip's register as the GPU's
    temperature. From Renoir on it is the GPU's own sensor, and «the CPU's»
    was wrong: a Radeon 890M said 35 °C «(la de la CPU)» with the CPU at 46."""

    def test_by_driver_and_chip(self):
        from silux.model import Gpu

        apu = dict(integrated=True, vendor_id=0x1002, temp_c=40.0)
        for gpu, chips in (
                (Gpu(driver="amdgpu", amd_family=142, device_id=0x15D8, **apu), True),
                (Gpu(driver="amdgpu", amd_family=142, device_id=0x1636, **apu), False),
                (Gpu(driver="amdgpu", amd_family=135, device_id=0x9874, **apu), True),
                (Gpu(driver="amdgpu", amd_family=150, device_id=0x150E, **apu), False),
                (Gpu(driver="radeon", device_id=0x9851, **apu), True),
                (Gpu(driver="radeon", device_id=0x9900, **apu), False),
                (Gpu(driver="amdgpu", amd_family=142, device_id=0x15D8, integrated=True,
                     vendor_id=0x1002), False)):
            with self.subTest(driver=gpu.driver, device=hex(gpu.device_id)):
                self.assertIs(gpu.temp_is_the_chips, chips)

    def test_in_the_dumps(self):
        for dump, chips in (("athlon-3000g", True), ("ryzen-ai9-hx370", False),
                            ("ryzen9-7900", False)):
            with self.subTest(dump=dump):
                gpu = next(g for g in shared_snapshot(EQUIPOS / dump).gpus if g.built_in)
                self.assertIs(gpu.temp_is_the_chips, chips)

    def test_graphics_and_home_say_whose(self):
        from PySide6.QtWidgets import QApplication

        from silux.settings import Preferences
        from silux.ui.pages.home import HomePage
        from silux.ui.theme import palette_for

        for dump, chips in (("athlon-3000g", True), ("ryzen-ai9-hx370", False)):
            with self.subTest(dump=dump):
                graphics = _report(dump, ["graficos"])
                self.assertIs(_("gpu.tile.package") in graphics, chips)
                home = HomePage(palette_for(QApplication.instance(), "dark"), Preferences())
                self.addCleanup(home.deleteLater)
                names = dict(r[:2] for r in home._temperature_readings(
                    shared_snapshot(EQUIPOS / dump)))
                self.assertEqual(names["gpu"], _("home.temp.gpu.shared" if chips
                                                 else "home.temp.gpu"))


class TestChipsetGraphics(unittest.TestCase):

    def test_both_functions_in_the_chipset(self):
        board = _report("celeron-560", ["placa"])
        rows = [line for line in board.splitlines() if "| Mobile GM965" in line]
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(f"| {_('board.pci.onchipset')} |" in row for row in rows), rows)


if __name__ == "__main__":
    unittest.main()
