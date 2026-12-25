"""A module's voltage is only the BIOS's word when the SPD declares it for
another speed.

Four CMK16GX4M2B3200C16 at 3200 MT/s said «1.20 V» as if their SPD confirmed
it. The SPD declares 1.20 V for its JEDEC speed, 2133, and 1.35 V for the XMP
profile at 3200. Many BIOSes write 1.20 V whatever the module gets, so which
one it has isn't known: the figure stays, and says who gives it.
"""

import dataclasses
import unittest

from silux import render
from silux.i18n import _
from silux.model import MemoryModule
from tests.test_equipos import EQUIPOS, shared_snapshot


def corsair() -> MemoryModule:
    """That machine's first module: its SPD from its dump, and what its BIOS
    says, which a dump doesn't carry, from its report."""
    spd = shared_snapshot(EQUIPOS / "ryzen7-5800x").spd[0]
    return MemoryModule(type="DDR4", populated=True, speed_mts=3200, configured_mts=3200,
                        voltage_configured_mv=1200, spd=spd)


class TestWhoSaysTheVoltage(unittest.TestCase):
    def test_xmp_at_the_jedec_voltage_isnt_confirmed(self):
        module = corsair()
        self.assertEqual((module.spd.jedec.speed_mts, module.spd.jedec.voltage_v), (2133, 1.2))
        self.assertTrue(module.voltage_from_firmware)
        said = render.memory_voltage(module)
        self.assertEqual(said, f"1.20 V · {_('memory.source.bios')}")
        # Nor the profile's in its place: nobody has measured it.
        self.assertNotIn("1.35", said)

    def test_at_its_jedec_speed_the_spd_does_confirm_it(self):
        for running in (2133, 1866, 2134):
            with self.subTest(running=running):
                module = dataclasses.replace(corsair(), configured_mts=running)
                self.assertFalse(module.voltage_from_firmware)
                self.assertEqual(render.memory_voltage(module), "1.20 V")

    def test_another_voltage_than_the_spd_s_was_already_the_bios_s(self):
        module = dataclasses.replace(corsair(), voltage_configured_mv=1350)
        self.assertEqual(render.memory_voltage(module), f"1.35 V · {_('memory.source.bios')}")

    def test_without_the_speed_nothing_contradicts_the_spd(self):
        module = dataclasses.replace(corsair(), speed_mts=None, configured_mts=None)
        self.assertFalse(module.voltage_from_firmware)

    def test_ddr3_s_two_voltages_are_its_jedec_speed_s_too(self):
        module = corsair()
        spd = dataclasses.replace(
            module.spd, dram_type="DDR3", voltages_v=(1.5, 1.35),
            jedec=dataclasses.replace(module.spd.jedec, speed_mts=1600, voltage_v=1.5))
        for running, told in ((1600, False), (2133, True)):
            with self.subTest(running=running):
                ddr3 = dataclasses.replace(module, type="DDR3", spd=spd, configured_mts=running,
                                           voltage_configured_mv=1500)
                self.assertEqual(ddr3.voltage_from_firmware, told)


if __name__ == "__main__":
    unittest.main()
