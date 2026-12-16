"""«Runs on its battery» said once (`Battery.discharging`), where the
processor test spelled the status out twice."""

import unittest

from silux import cputest
from silux.model import Battery, CpuInfo, Snapshot


class TestDischarging(unittest.TestCase):

    def test_only_discharging_is_running_on_it(self):
        self.assertTrue(Battery(name="BAT0", status="bat.status.discharging").discharging)
        for status in ("bat.status.charging", "bat.status.full", "bat.status.notcharging", ""):
            self.assertFalse(Battery(name="BAT0", status=status).discharging, status)

    def test_the_processor_test_warns_on_battery(self):
        def snapshot(status):
            return Snapshot(monotonic_ns=0, cpu=CpuInfo(),
                            batteries=(Battery(name="BAT0", status=status),))

        self.assertIn("battery", cputest.warnings_before(snapshot("bat.status.discharging")))
        self.assertNotIn("battery", cputest.warnings_before(snapshot("bat.status.full")))


if __name__ == "__main__":
    unittest.main()
