"""Machines with more than one processor: what is each one's, and what is all's.

The first that came, a server with two Xeon E5-2640, showed the second one's
temperatures on the first one's cores, both processors' power against one's
limit, and the letter of a slot, which there is the processor, as a channel.

What only a dump of two Intel processors can't show is made on a copy of it:
its topology, its sensors and its counters changed, never the snapshot.
"""

import contextlib
import json
import pathlib
import unittest

from silux import render, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import to_jsonable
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


RAPL = "sys/devices/virtual/powercap/intel-rapl/intel-rapl:{}"
# What each processor's counters go up between the two readings, in joules: as
# much as in the report, 33 W in all with 7.5 of the cores and 20 of the DRAM.
JOULES = {0: {"": 18.0, ":0": 4.5, ":1": 10.0}, 1: {"": 15.0, ":0": 3.0, ":1": 10.0}}


def with_power(root: pathlib.Path, joules=JOULES, limits=((95, 114), (95, 114))) -> None:
    """The dump with what only its permissions gave: the energy counters, the
    second reading a second after the first, and both processors' limits."""
    recording = json.loads((root / "grabado.json").read_text())
    for number, own in joules.items():
        zone = RAPL.format(number)
        for child, watts in own.items():
            folder = zone + (f"/intel-rapl:{number}{child}" if child else "")
            path = root / folder / "energy_uj"
            if path.exists():
                path.chmod(0o600)
            path.write_text("1000000\n")
            recording["segunda_lectura"][f"/{folder}/energy_uj"] = f"{int(1e6 + watts * 1e6)}\n"
    for number, own in enumerate(limits):
        for index, (name, watts) in enumerate(zip(("long_term", "short_term"), own)):
            constraint = root / RAPL.format(number) / f"constraint_{index}_"
            for file, value in (("name", name), ("power_limit_uw", watts and watts * 1_000_000),
                                ("time_window_us", (9994240, 7808)[index])):
                path = constraint.with_name(constraint.name + file)
                if watts is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_text(f"{value}\n")
    (root / "grabado.json").write_text(json.dumps(recording))


class TestPower(unittest.TestCase):

    def power(self, **how):
        with changed() as (root, taken):
            with_power(root, **how)
            return taken().cpu.power

    def test_both_ones_watts_against_both_ones_limits(self):
        """33 W read «34 % of 95 W», and at full load it would have said 153."""
        power = self.power()
        self.assertAlmostEqual(power.package_w, 33.0, delta=0.4)
        self.assertEqual(power.sustained_limit_w, 190.0)
        self.assertAlmostEqual(power.load_percent, 17.4, delta=0.3)
        self.assertEqual([p.number for p in power.processors], [1, 2])
        for processor, watts in zip(power.processors, (18.0, 15.0)):
            self.assertAlmostEqual(processor.package_w, watts, delta=0.3)
        self.assertRegex(render.power_headline(power), r"^17 % \w+ 190 W · 2 ")

    def test_the_limits_are_said_to_be_each_ones(self):
        power = self.power()
        self.assertEqual(render.cpu_power_limit(power, "long", with_window=False),
                         _("cpu.limit.each").format(limit="95 W"))
        self.assertEqual(render.cpu_power_limit(self.power(limits=((95, 114), (115, 138))), "short"),
                         " · ".join(_("cpu.processor.value").format(n=n, value=value)
                                    for n, value in ((1, "114 W"), (2, "138 W"))))

    def test_without_one_ones_limit_nothing_is_compared(self):
        """As the dump came: Silux only read the first one's."""
        power = self.power(limits=((95, 114), (None, None)))
        self.assertIsNone(power.load_percent)
        self.assertEqual(render.power_headline(power), _("cpu.power.together").format(n=2))
        self.assertEqual(render.cpu_power_limit(power, "long"),
                         _("cpu.processor.value").format(n=1, value="95 W"))

    def test_without_one_ones_counters_it_says_whose_it_is(self):
        with changed() as (root, taken):
            with_power(root)
            (root / "sys/class/powercap/intel-rapl:1").unlink()
            power = taken().cpu.power
        self.assertAlmostEqual(power.package_w, 18.0, delta=0.3)
        self.assertIsNone(power.load_percent)
        self.assertEqual(render.power_headline(power), _("cpu.power.partial").format(n=1))

    def test_a_stuck_counter_is_no_sum_of_the_other(self):
        self.assertIsNone(self.power(joules={0: JOULES[0], 1: {"": 0, ":0": 0, ":1": 0}}).package_w)

    def test_the_dies_of_one_processor_are_its_own(self):
        """Two of two dies each, which have a domain a die."""
        from silux.providers import rapl
        from silux.providers.base import Draft
        with changed() as (root, _taken):
            with_power(root)
            for number in (0, 1):
                (root / RAPL.format(number) / "name").write_text(f"package-0-die-{number}\n")
            draft = Draft(sockets=2, dies={0: (0, 0), 1: (0, 1), 2: (1, 0), 3: (1, 1)})
            rapl.PowerLimits().collect(draft)
        self.assertEqual([p.limit_long_w for p in draft.cpu_extra["power"].processors], [190.0, None])

    def test_one_processor_keeps_its_own_words(self):
        power = shared_snapshot(EQUIPOS / "i5-10400-rapl").cpu.power
        self.assertEqual((power.processors, power.sustained_limit_w), ((), power.limit_long_w))
        self.assertNotIn("processors", to_jsonable(power))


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
