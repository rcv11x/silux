"""Machines with more than one processor: what is each one's, and what is all's.

The first that came, a server with two Xeon E5-2640, showed the second one's
temperatures on the first one's cores, both processors' power against one's
limit, and the letter of a slot, which there is the processor, as a channel.

What only a dump of two Intel processors can't show is made on a copy of it:
its topology, its sensors and its counters changed, never the snapshot.
"""

import contextlib
import pathlib
import unittest

from silux import volcado
from silux.collector import Collector
from silux.processors import dies_in_order
from tests.interval import second_snapshot
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "xeon-e5-2640-x2"
CPUS = "sys/devices/system/cpu"
CORETEMP = "sys/devices/platform/coretemp.{}/hwmon/hwmon{}"


def two_xeons():
    return shared_snapshot(EQUIPOS / DUMP)


@contextlib.contextmanager
def changed():
    """A copy of the dump to change, and the snapshot it then gives."""
    with volcado.mounted(EQUIPOS / DUMP) as root:
        def taken():
            collector = Collector()
            try:
                return second_snapshot(collector)
            finally:
                collector.close()
        yield pathlib.Path(root), taken


def topology(root: pathlib.Path, cpu: int, name: str, value: int) -> None:
    (root / CPUS / f"cpu{cpu}" / "topology" / name).write_text(f"{value}\n")


def by_core(cpu) -> dict:
    return {(t.package_id, t.core_id): t.temp_c for t in cpu.logical}


class TestTemperatures(unittest.TestCase):

    def test_each_processors_cores_have_their_own(self):
        """CPU 6 is the first processor's core 3, at 47 °C, and CPU 7 the
        second one's, at 53: both said 53."""
        snapshot = two_xeons()
        measured = {}
        for sensor in snapshot.sensors:
            if sensor.chip == "coretemp" and (sensor.chip_label or "").startswith("Core "):
                zone = int(sensor.key.split("coretemp.")[1].split("/")[0])
                measured[(zone, int(sensor.chip_label.split()[1]))] = sensor.value
        self.assertEqual(len(measured), 12)
        self.assertEqual(by_core(snapshot.cpu), measured)
        self.assertNotEqual(measured[(0, 3)], measured[(1, 3)])

    def test_the_cores_mean_is_of_all_of_them(self):
        cpu = two_xeons().cpu
        cores = by_core(cpu)
        self.assertAlmostEqual(cpu.cores_temp_c, sum(cores.values()) / len(cores), delta=0.05)

    def test_the_temperature_and_its_limits_are_the_hottest_ones(self):
        with changed() as (root, taken):
            for zone, degrees, critical in ((0, 40, 91), (1, 70, 95)):
                chip = root / CORETEMP.format(zone, zone)
                (chip / "temp1_input").write_text(f"{degrees * 1000}\n")
                (chip / "temp1_crit").write_text(f"{critical * 1000}\n")
            recording = root / "grabado.json"
            recording.write_text(recording.read_text().replace("temp1_input", "temp1_not_read"))
            cpu = taken().cpu
        self.assertEqual((cpu.temperature_c, cpu.temp_critical_c), (70.0, 95.0))

    def test_without_one_ones_sensor_only_the_others_cores_say(self):
        with changed() as (root, taken):
            (root / "sys/class/hwmon/hwmon0").unlink()
            cores = by_core(taken().cpu)
        self.assertEqual({package for (package, _core), degrees in cores.items()
                          if degrees is not None}, {1})
        self.assertEqual({package for (package, _core), degrees in cores.items()
                          if degrees is None}, {0})

    def test_processors_with_no_sensor_of_the_package(self):
        """Two of before Sandy Bridge: coretemp gives their cores and no more."""
        with changed() as (root, taken):
            for zone in (0, 1):
                chip = root / CORETEMP.format(zone, zone)
                for name in ("input", "label", "max", "crit"):
                    (chip / f"temp1_{name}").unlink(missing_ok=True)
            cores = by_core(taken().cpu)
        self.assertEqual(cores, by_core(two_xeons().cpu))

    def test_two_dies_of_one_processor_repeat_their_cores_too(self):
        with changed() as (root, taken):
            for cpu in range(24):
                topology(root, cpu, "physical_package_id", 0)
                topology(root, cpu, "die_id", cpu % 2)
            snapshot = taken()
        self.assertEqual((snapshot.cpu.sockets, snapshot.cpu.total_cores), (1, 12))
        threads = {t.index: t.temp_c for t in snapshot.cpu.logical}
        self.assertNotEqual(threads[6], threads[7])

    def test_started_on_the_second_processor_none_is_said(self):
        """Which of the two numbers is whose changed with the kernel."""
        with changed() as (root, taken):
            for cpu in range(24):
                topology(root, cpu, "physical_package_id", 1 - cpu % 2)
            cpu = taken().cpu
        self.assertTrue(all(t.temp_c is None for t in cpu.logical))
        self.assertIsNotNone(cpu.temperature_c)


class TestDiesInOrder(unittest.TestCase):

    def test_as_the_kernel_numbers_them(self):
        for name, dies, expected in (
                ("one", {0: (0, 0), 1: (0, 0)}, [(0, 0)]),
                ("two, interleaved", {0: (0, 0), 1: (1, 0), 2: (0, 0)}, [(0, 0), (1, 0)]),
                ("packages that skip a number", {0: (0, 0), 1: (2, 0)}, [(0, 0), (2, 0)]),
                ("four", {n: (n // 2, 0) for n in range(8)}, [(n, 0) for n in range(4)]),
                ("two of two dies", {n: (n // 2, n % 2) for n in range(4)},
                 [(0, 0), (0, 1), (1, 0), (1, 1)]),
                ("CPU 0 on the second", {0: (1, 0), 1: (0, 0)}, None)):
            with self.subTest(name):
                self.assertEqual(dies_in_order(dies), expected)


if __name__ == "__main__":
    unittest.main()
