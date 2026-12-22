"""A still fan's counter read just short of its end isn't a fan turning.

Three of the author's fans, still or with nothing plugged in, had a maximum of
10 RPM (22 December): the least an it87 chip can say (`FAN16_FROM_REG`), once
in some minutes. The lone readings' rule (`silux/lone_readings.py`) didn't see
it, being less than a fan's own jitter away from 0.

The cases: that least one, on each channel; a slow fan that does turn, down to
11 RPM; the same 10 from a driver whose arithmetic hasn't been looked at; and
in the figure, the maximum and the chart, which take the sensor's value.
"""

import unittest

from silux import volcado
from silux.collector import Collector
from silux.model import SensorKind
from silux.providers.hwmon import IT87_SLOWEST_RPM
from silux.tracking import Tracker
from tests.test_equipos import EQUIPOS


def _fans(readings: dict[str, int], chip: str = "") -> tuple[dict[str, float], dict[str, float]]:
    """What the board's fans say on 5800x3d with those files, and the maximum
    each has kept."""
    with volcado.mounted(EQUIPOS / "5800x3d") as root:
        [folder] = [name.parent for name in root.glob("sys/class/hwmon/hwmon*/name")
                    if name.read_text().startswith("it8")]
        if chip:
            (folder / "name").write_text(f"{chip}\n")
        for name, rpm in readings.items():
            (folder / f"{name}_input").write_text(f"{rpm}\n")
        collector = Collector()
        try:
            # The first: the dump's second reading would write over these.
            snapshot = collector.snapshot()
        finally:
            collector.close()
    tracker = Tracker()
    tracker.update_sensors(snapshot.sensors)
    fans = {sensor.key.split("/", 1)[1]: sensor for sensor in snapshot.sensors
            if sensor.kind is SensorKind.FAN and sensor.key.partition("/")[2] in readings}
    return ({name: sensor.value for name, sensor in fans.items()},
            {name: tracker.get(sensor.key).maximum for name, sensor in fans.items()})


class TestAStillFansCounter(unittest.TestCase):

    def test_the_least_the_driver_can_say(self):
        """`FAN16_FROM_REG` of the counter one short of its end."""
        self.assertEqual(IT87_SLOWEST_RPM, 10)
        self.assertEqual(1350000 // (0xffff * 2), IT87_SLOWEST_RPM)

    def test_it_counts_as_still_in_the_figure_and_the_maximum(self):
        values, highest = _fans({"fan3": 10, "fan4": 0, "fan5": 10})
        self.assertEqual(values, {"fan3": 0.0, "fan4": 0.0, "fan5": 0.0})
        self.assertEqual(highest, values)

    def test_a_fan_that_turns_slowly_is_told_as_it_is(self):
        values, _highest = _fans({"fan3": 11, "fan4": 87, "fan5": 100})
        self.assertEqual(values, {"fan3": 11.0, "fan4": 87.0, "fan5": 100.0})

    def test_only_the_driver_whose_arithmetic_is_known(self):
        values, _highest = _fans({"fan3": 10}, chip="nct6798")
        self.assertEqual(values, {"fan3": 10.0})


if __name__ == "__main__":
    unittest.main()
