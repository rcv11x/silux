"""«Super I/O: sudo sensors-detect» only where the board's fans are missing.

A Framework Desktop's embedded controller (cros_ec) gives its fans and
temperatures, and Silux still offered a Super I/O driver «for fans, board
voltages and chipset temperatures». Where the board's own firmware or EC
already reads its fans, the hint isn't given.
"""

import unittest

from silux.providers import hwmon
from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot


def _hinted(dump: str) -> bool:
    return any(h.module == hwmon.SUPERIO for h in shared_snapshot(EQUIPOS / dump).driver_hints)


class TestTheBoardsFans(unittest.TestCase):

    def test_an_ec_with_fans_needs_no_super_io(self):
        self.assertFalse(_hinted("ryzen-ai-max-395"))
        self.assertNotIn("sensors-detect", screens.screen("ryzen-ai-max-395"))

    def test_a_board_without_its_fans_still_gets_it(self):
        """gigabyte_wmi gives temperatures and no fans; an ASUS board's EC
        (asusec) one fan beside its Super I/O's."""
        for dump in ("ryzen5-5600g-rx5500xt", "ryzen9-7950x"):
            with self.subTest(dump=dump):
                self.assertTrue(_hinted(dump))
                self.assertIn("sudo sensors-detect", screens.screen(dump))

    def test_an_oem_s_firmware_with_fans_needs_none_either(self):
        """An HP desktop's fans come from hp-wmi-sensors."""
        self.assertFalse(_hinted("i9-12900k"))


if __name__ == "__main__":
    unittest.main()
