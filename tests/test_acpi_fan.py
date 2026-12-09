"""The firmware's fan goes apart, by what it is and not by its driver.

An LG gram's Sensors listed a device called «acpi_fan» (December 2026): the
driver's name for the fan the firmware describes (PNP0C0B,
`drivers/acpi/fan_hwmon.c`). Under the machine's name, as `acpitz` goes, a
ThinkPad was left with two «Fan 1»: the firmware's and `thinkpad`'s, which
may be the same fan. It goes in a group of its own, named for what it is.
"""

import unittest

from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheFirmwaresFan(unittest.TestCase):

    def test_its_group_is_named_for_what_it_is(self):
        for dump in ("i5-1340p", "core-ultra5-225u"):
            with self.subTest(dump=dump):
                sensors = section(dump, "Sensores")
                self.assertNotIn("- acpi_fan\n", sensors)
                self.assertIn(f"- {_('sensor.dev.acpi_fan')}\n", sensors)

    def test_it_is_a_group_of_its_own(self):
        fans = [s for s in shared_snapshot(EQUIPOS / "i5-1340p").sensors if s.chip == "acpi_fan"]
        self.assertTrue(fans)
        self.assertEqual({s.device for s in fans}, {_("sensor.dev.acpi_fan")})


if __name__ == "__main__":
    unittest.main()
