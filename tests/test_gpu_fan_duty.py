"""A graphics card's fan at «0 %» while it turns.

Some amdgpu cards read the duty (`pwm1`) as 0 with the fan at 1315 RPM.
Graphics left that 0 out; Sensors and the terminal still said it.
"""

import unittest

from silux import cli, render
from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot

# Their card's fan turns with its duty at 0.
TURNING_AT_0 = ("ryzen3-3100", "ryzen3-3100-idle", "ryzen9-7900")


def fan_rows(snapshot) -> list:
    return [s for s in snapshot.sensors if s.key.endswith("/fan_pct")]


class TestADutyOfZero(unittest.TestCase):
    def test_with_the_fan_turning_it_is_no_reading(self):
        self.assertIsNone(render.fan_duty(1621, 0.0))

    def test_any_other_stays(self):
        for rpm, duty in ((0, 0.0), (None, 0.0), (1056, 19.2), (None, 45.0), (0, 30.0), (1200, None)):
            with self.subTest(rpm=rpm, duty=duty):
                self.assertEqual(render.fan_duty(rpm, duty), duty)


class TestWhereItIsSaid(unittest.TestCase):
    def test_sensors_leaves_it_out_as_graphics_does(self):
        for name in TURNING_AT_0:
            with self.subTest(dump=name):
                snapshot = shared_snapshot(EQUIPOS / name)
                gpu = next(g for g in snapshot.gpus if g.fan_rpm)
                self.assertEqual(gpu.fan_percent, 0.0)
                self.assertEqual(render.fan(gpu.fan_rpm, gpu.fan_percent), f"{gpu.fan_rpm} RPM")
                self.assertEqual([s.value for s in fan_rows(snapshot) if s.value == 0], [])
                # Its revolutions are still there.
                self.assertIn(gpu.fan_rpm, [s.value for s in snapshot.sensors])

    def test_a_real_duty_stays_in_sensors(self):
        rows = fan_rows(shared_snapshot(EQUIPOS / "ryzen3-4100"))
        self.assertEqual(len(rows), 1)
        self.assertGreater(rows[0].value, 0)

    def test_the_terminal_leaves_it_out_too(self):
        said = cli.dump(shared_snapshot(EQUIPOS / "ryzen3-3100"), cli.Style(enabled=False), ["graphics"])
        row = next(line for line in said.splitlines() if _("gpu.sensor.fan") in line)
        self.assertIn("RPM", row)
        self.assertNotIn("%", row)


if __name__ == "__main__":
    unittest.main()
