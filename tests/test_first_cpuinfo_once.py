"""The first block of /proc/cpuinfo, read once.

`first_cpuinfo` read /proc/cpuinfo whole (one block per thread, the kernel
working out each one's MHz on reading) to keep the first, twice a second:
ImcTraffic asks on an AMD why it isn't there, and MsrVoltage whether an
Intel can give its voltage. What they look at (vendor, family, model)
doesn't change. Kept by the file and its stat, so a dump mounted after
another, even at the same path, is read anew.
"""

import unittest

from silux import volcado
from silux.providers import base
from tests.opened import opened_paths
from tests.test_equipos import EQUIPOS


class TestOnce(unittest.TestCase):

    def test_twice_one_read(self):
        with volcado.mounted(EQUIPOS / "5800x3d"):
            first = base.first_cpuinfo()
            with opened_paths() as paths:
                again = base.first_cpuinfo()
        self.assertEqual(again, first)
        self.assertEqual([p for p in paths if p.endswith("/proc/cpuinfo")], [])
        self.assertEqual(first.get("vendor_id"), "AuthenticAMD")

    def test_another_dump_is_read(self):
        with volcado.mounted(EQUIPOS / "5800x3d"):
            amd = base.first_cpuinfo().get("vendor_id")
        with volcado.mounted(EQUIPOS / "i5-10400"):
            intel = base.first_cpuinfo().get("vendor_id")
        self.assertEqual((amd, intel), ("AuthenticAMD", "GenuineIntel"))


if __name__ == "__main__":
    unittest.main()
