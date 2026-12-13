"""A SATA disk's temperature is named as an NVMe's: «Del disco».

drivetemp publishes one temperature, «temp1_input: Current drive
temperature» (Documentation/hwmon/drivetemp.rst), which Sensors called
«Temperatura 1» under a KIOXIA SSD (December 2026), while an NVMe's is
«Del disco». Only the name on the screen changes: its key stays.
"""

import unittest

from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "i5-10400-b560m"


class TestASataDisksTemperature(unittest.TestCase):

    def test_sensors_names_it_as_the_disk_s(self):
        sensors = section(DUMP, "Sensores")
        block = sensors.split("- KIOXIA-EXCERIA SATA SSD", 1)[1].split("\n- ", 1)[0]
        self.assertIn(f"- {_('sensor.nvme.composite')} ·", block)
        self.assertNotIn(f"{_('sensor.temp')} 1", block)

    def test_its_key_stays(self):
        sensors = [s for s in shared_snapshot(EQUIPOS / DUMP).sensors if s.chip == "drivetemp"]
        self.assertTrue(sensors)
        self.assertTrue(all(s.key.endswith("/temp1") for s in sensors))


if __name__ == "__main__":
    unittest.main()
