"""Machines with more than one processor: what is each one's, and what is all's.

The first that came, a server with two Xeon E5-2640, showed the second one's
temperatures on the first one's cores, both processors' power against one's
limit, and the letter of a slot, which there is the processor, as a channel.

What only a dump of two Intel processors can't show is made on a copy of it:
its topology, its sensors and its counters changed, never the snapshot.
"""

import contextlib
import dataclasses
import json
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import annex, cli, cputest, db, render, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import (
    CpuInfo,
    CpuType,
    MemoryArray,
    MemoryModule,
    MemoryTraffic,
    Power,
    ProcessorPower,
    SensorKind,
    to_jsonable,
)
from silux.privileged.client import HelperError
from silux.processors import dies_in_order
from silux.providers import base, dmi, imc, msr_voltage, rapl
from silux.providers.base import Draft
from tests import qt
from tests.interval import second_snapshot
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_imc import ClienteFalso, _lectura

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
        self.assertEqual(render.power_headline(power), _("cpu.processor.only").format(n=1))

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


def modules(*locators: str, bank: str = "") -> list[MemoryModule]:
    return [MemoryModule(locator=locator, bank=bank or None, populated=True, size_bytes=8 << 30,
                         type="DDR3", configured_mts=1333, data_width=64) for locator in locators]


# As a Dell server names its 24: A is the first processor's and B the second's.
DELL = [f"DIMM_{letter}{number}" for letter in "AB" for number in range(1, 13)]


class TestMemory(unittest.TestCase):

    def test_a_slots_letter_is_no_channel(self):
        """24 modules on eight channels read «dual channel» and 21 GB/s."""
        slots = modules(*DELL)
        self.assertIsNone(render.memory_channels(slots, 2))
        self.assertIsNone(render.memory_channel_label(slots, 2))
        self.assertIsNone(render.memory_theoretical_bandwidth(slots, 2))
        self.assertIsNone(render.memory_channel_warning(modules(*DELL[:12]), 2))
        self.assertEqual(render.slot_names([(m.locator, m.bank) for m in slots], 2), DELL)

    def test_a_slot_that_says_its_processor_has_a_channel(self):
        for name, slots in (
                ("in the locator", modules(*(f"P{p}-DIMM{c}1" for p in (1, 2) for c in "ABCD"))),
                ("with underscores", modules(*(f"CPU{p}_DIMM_{c}1" for p in (1, 2) for c in "ABCD"))),
                ("in the bank, numbered", [modules(f"DIMM{c}", bank=f"P{p}_Node{p}_Channel{c}_Dimm0")[0]
                                           for p in (0, 1) for c in range(4)])):
            with self.subTest(name):
                self.assertEqual(render.memory_channels(slots, 2), 8)
                self.assertEqual(render.memory_theoretical_bandwidth(slots, 2), 1333 * 1_000_000 * 8 * 8)
                self.assertTrue(render.memory_channel_label(slots, 2).startswith("8 "))

    def test_what_is_between_the_processor_and_the_channel_counts(self):
        """Two boards' names gave 2 channels of 16 and 4: Gigabyte's P was
        taken for the channel, and Supermicro's node left out. The first are
        its MZ72-HB0's manual's, and the second a machine's with two Xeon Gold
        6338, seen published; the others are made up."""
        def both(names, bank=()):
            return [modules(name, bank=b)[0] for name, b in zip(names, bank or [""] * len(names))]

        nodes = [(p, n, c) for p in (0, 1) for n in range(4) for c in (0, 1)]
        for name, slots, count in (
                ("Gigabyte", both([f"DIMM_P0_{c}0" for c in "ABCDEFGH"]
                                  + [f"DIMM_P1_{c}0" for c in "IJKLMNOP"]), 16),
                ("Supermicro", both([f"P{p + 1}-DIMM{'ABCDEFGH'[2 * n + c]}1" for p, n, c in nodes],
                                    [f"P{p}_Node{n}_Channel{c}_Dimm0" for p, n, c in nodes]), 16),
                ("two modules a channel", both([f"P{p}-DIMM{c}{n}" for p in (1, 2) for c in "AB"
                                                for n in (1, 2)]), 4),
                ("risers", both([f"P{p}M{m}-DIMM{c}1" for p in (1, 2) for m in (1, 2)
                                 for c in "ABCD"]), 16),
                ("controllers", both([f"CPU{p}-Controller{m}-Channel{c}-DIMM0" for p in (0, 1)
                                      for m in (0, 1) for c in "AB"]), 8)):
            with self.subTest(name):
                self.assertEqual(render.memory_channels(slots, 2), count)
                self.assertEqual(render.memory_theoretical_bandwidth(slots, 2),
                                 1333 * 1_000_000 * 8 * count)

    def test_a_piece_that_isnt_understood_or_two_that_disagree_count_none(self):
        slots = modules("Slot 1 CPU1 Channel A", "Slot 2 CPU1 Channel A", "Slot 3 CPU2 Channel A")
        self.assertIsNone(render.memory_channels(slots, 2))
        slots = [modules(f"P{p}-DIMM{c}1", bank=f"P{p}_Node0_Channel0_Dimm0")[0]
                 for p in (1, 2) for c in "AB"]
        self.assertIsNone(render.memory_channels(slots, 2))

    def test_one_module_that_doesnt_say_is_enough_not_to_count(self):
        self.assertIsNone(render.memory_channels(modules("P1-DIMMA1", "P2-DIMMA1", "DIMM 3"), 2))

    def test_one_processor_counts_as_it_did(self):
        slots = modules("DIMM_A1", "DIMM_B1")
        self.assertEqual((render.memory_channels(slots), render.memory_channels(slots, 1)), (2, 2))

    def test_a_virtual_machines_sockets_are_not_processors(self):
        guest = CpuInfo(sockets=4, types=(CpuType(key="general", label="g", in_virtual_machine=True),))
        self.assertEqual((guest.processors, two_xeons().cpu.processors), (1, 2))


class TestTraffic(unittest.TestCase):
    """The helper counts on CPU 0: the figure is its processor's."""

    def traffic(self, **draft):
        client = ClienteFalso([_lectura(0, 0, 0), _lectura(1_000_000_000, 1 << 30, 1 << 29)])
        with mock.patch.object(imc, "has_controller", return_value=True):
            provider = imc.ImcTraffic(client)
            for _pass in range(2):
                found = Draft(**draft)
                provider.collect(found)
        return found

    def test_it_says_whose_it_is(self):
        found = self.traffic(sockets=2, dies={0: (0, 0), 1: (1, 0)})
        self.assertEqual(found.memory_traffic.processor, 1)
        self.assertEqual([s.key for s in found.sensors], ["imc/read", "imc/write"])
        for sensor, name in zip(found.sensors, ("sensor.imc.read", "sensor.imc.write")):
            self.assertEqual(sensor.label, _("sensor.of_processor").format(label=_(name), n=1))
        self.assertEqual(self.traffic(sockets=2, dies={0: (1, 0), 1: (0, 0)}).memory_traffic.processor, 2)

    def test_one_processors_is_all_there_is(self):
        found = self.traffic(dies={0: (0, 0), 1: (0, 0)})
        self.assertIsNone(found.memory_traffic.processor)
        self.assertNotIn("processor", to_jsonable(found.memory_traffic))
        self.assertEqual([s.label for s in found.sensors], [_("sensor.imc.read"), _("sensor.imc.write")])

    def test_the_page_compares_it_with_nothing(self):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.memory import MemoryPage
        app = qt.app()
        page = MemoryPage(theme.palette_for(app, "dark"), Preferences())
        self.addCleanup(page.deleteLater)
        page.apply(dataclasses.replace(
            two_xeons(), modules=tuple(modules("P1-DIMMA1", "P2-DIMMA1")),
            memory_traffic=MemoryTraffic(10**9, 10**9, processor=1)))
        now = page.traffic_grid._values[_("memory.traffic.now")].text()
        self.assertNotIn("%", now)
        self.assertIn(_("cpu.processor.only").format(n=1), now)
        self.assertEqual(page.traffic_note.text(), _("memory.traffic.note.one").format(n=1))


class TestVoltage(unittest.TestCase):

    def read(self, answers: dict, **draft):
        """What the provider makes of each CPU's register, in volts or an error."""
        asked = []

        def read_msr(cpu, _registers):
            asked.append(cpu)
            if isinstance(answers[cpu], Exception):
                raise answers[cpu]
            return {msr_voltage.INTEL_PERF_STATUS: int(answers[cpu] * 8192) << 32}

        client = mock.Mock()
        client.connected.return_value = True
        client.read_msr.side_effect = read_msr
        found = Draft(types={"general": {"key": "general", "vendor": "Intel"}}, **draft)
        with mock.patch.object(msr_voltage, "intel_without_voltage", return_value=False), \
                mock.patch.object(msr_voltage, "is_virtual_machine", return_value=False):
            msr_voltage.MsrVoltage(client).collect(found)
        return found.types["general"], asked

    DIES = {0: (0, 0), 1: (1, 0), 2: (0, 0), 3: (1, 0)}

    def shown(self, entry) -> str:
        return render.cpu_voltage(CpuType(key="g", label="g", voltage_v=entry["voltage_v"],
                                          voltages_v=entry["voltages_v"]))

    def test_each_processor_has_its_own(self):
        """0.816 V was the first one's and said as the machine's."""
        entry, asked = self.read({0: 0.816, 1: 0.9}, sockets=2, dies=self.DIES)
        self.assertEqual((entry["voltages_v"], sorted(set(asked))), ((0.816, 0.9), [0, 1]))
        self.assertEqual(self.shown(entry), " · ".join(
            _("cpu.processor.value").format(n=n, value=v) for n, v in ((1, "0.816 V"), (2, "0.900 V"))))

    def test_one_that_cant_be_read_isnt_the_others(self):
        entry, _asked = self.read({0: 0.816, 1: HelperError("no")}, sockets=2, dies=self.DIES)
        self.assertEqual(entry["voltages_v"], (0.816, None))
        self.assertEqual(self.shown(entry), _("cpu.processor.value").format(n=1, value="0.816 V"))

    def test_one_processor_is_asked_once_and_says_it_as_it_did(self):
        entry, asked = self.read({0: 0.866}, dies={0: (0, 0), 1: (0, 0)})
        self.assertEqual((asked, entry["voltages_v"], self.shown(entry)), ([0], (), "0.866 V"))


class TestTheName(unittest.TestCase):

    def test_it_says_how_many_there_are(self):
        """12 cores of one processor, it read as."""
        cpu = two_xeons().cpu
        self.assertEqual(render.processors_name(cpu), "2 × Intel Xeon E5-2640")
        self.assertTrue(render.cpu_test_machine(cpu).startswith("2 × Intel Xeon E5-2640 · 12 "))
        self.assertIn("2 × Intel Xeon E5-2640 · 12 ", section(DUMP, "Inicio"))
        self.assertEqual(render.processors_name(shared_snapshot(EQUIPOS / "i5-10400").cpu),
                         "Intel Core i5-10400")

    def test_a_virtual_machines_are_one(self):
        cpu = two_xeons().cpu
        guest = dataclasses.replace(cpu, types=tuple(
            dataclasses.replace(t, in_virtual_machine=True) for t in cpu.types))
        self.assertEqual(render.processors_name(guest), "Intel Xeon E5-2640")

    def test_two_that_arent_alike_are_both_named(self):
        with changed() as (root, taken):
            blocks = (root / "proc/cpuinfo").read_text().split("\n\n")
            (root / "proc/cpuinfo").write_text("\n\n".join(
                block.replace("E5-2640 0 @ 2.50GHz", "E5-2650 0 @ 2.00GHz")
                if "physical id\t: 1" in block else block for block in blocks))
            cpu = taken().cpu
        self.assertEqual(render.processors_name(cpu), "Intel Xeon E5-2640 + Intel Xeon E5-2650")
        self.assertNotIn("brands", to_jsonable(two_xeons().cpu))

    def test_the_processor_test_keeps_how_many(self):
        self.assertEqual(cputest.Watch(two_xeons()).conditions()["processors"], 2)
        self.assertIsNone(cputest.Watch(None).conditions()["processors"])


# Every sensor key of the dump before each processor had a group of its own:
# charts, history and recordings go by them.
KEYS = (["usage/total"] + [f"{kind}/cpu{n}" for kind in ("usage", "clock") for n in range(24)]
        + [f"coretemp-coretemp.{zone}/temp{n}" for zone in (0, 1) for n in range(1, 8)])


class TestEachOnesGroup(unittest.TestCase):

    def groups(self, snapshot) -> dict[str, list]:
        found: dict[str, list] = {}
        for sensor in snapshot.sensors:
            if sensor.device_key.split(":")[0] == "cpu":
                found.setdefault(sensor.device_key, []).append(sensor)
        return found

    def test_the_keys_are_the_ones_there_were(self):
        found = self.groups(two_xeons())
        self.assertEqual(sorted(s.key for own in found.values() for s in own), sorted(KEYS))

    def test_each_has_its_own_and_the_total_is_the_machines(self):
        found = self.groups(two_xeons())
        self.assertEqual([s.key for s in found.pop("cpu")], ["usage/total"])
        self.assertEqual(sorted(found), ["cpu:1", "cpu:2"])
        for number, own in ((0, found["cpu:1"]), (1, found["cpu:2"])):
            self.assertEqual({s.device for s in own}, {_("sensor.of_processor").format(
                label="Intel Xeon E5-2640", n=number + 1)})
            threads = {int(s.key.split("cpu")[1]) for s in own if "/cpu" in s.key}
            self.assertEqual(threads, set(range(number, 24, 2)))
            self.assertEqual({s.key.split("/")[0] for s in own if s.chip == "coretemp"},
                             {f"coretemp-coretemp.{number}"})
            # No «Package 1» nor «Core 0 2»: whose it is, the group says.
            names = [render.sensor_label(s) for s in own if s.chip == "coretemp"]
            self.assertEqual(len(set(names)), 7)
            self.assertIn(_("sensor.package"), names)

    def test_each_ones_power_is_beside_the_sum(self):
        with changed() as (root, taken):
            with_power(root)
            found = self.groups(taken())
        power = {key: {s.key: round(s.value) for s in own if s.kind is SensorKind.POWER}
                 for key, own in found.items()}
        self.assertEqual(power["cpu"]["rapl/package_w"], 33)
        self.assertEqual(power["cpu:1"]["rapl-1/package_w"], 18)
        self.assertEqual(power["cpu:2"]["rapl-2/package_w"], 15)

    def test_one_of_two_dies_is_one_group(self):
        with changed() as (root, taken):
            for cpu in range(24):
                topology(root, cpu, "physical_package_id", 0)
                topology(root, cpu, "die_id", cpu % 2)
            self.assertEqual(list(self.groups(taken())), ["cpu"])

    def test_what_isnt_known_whose_it_is_stays_with_the_machines(self):
        with changed() as (root, taken):
            for cpu in range(24):
                topology(root, cpu, "physical_package_id", 1 - cpu % 2)
            found = self.groups(taken())
        self.assertEqual({s.chip for s in found["cpu"]}, {"procfs", "coretemp"})
        self.assertNotIn("coretemp", {s.chip for s in found["cpu:1"]})

    def test_the_grid_is_one_for_each(self):
        cpu = section(DUMP, "CPU")
        first, second = (cpu.index(_("cpu.processor.n").format(n=n)) for n in (1, 2))
        self.assertLess(first, cpu.index("- CPU 22:"))
        self.assertLess(cpu.index("- CPU 22:"), second)
        self.assertLess(second, cpu.index("- CPU 1:"))
        self.assertNotIn(_("cpu.processor.n").format(n=1), section("i5-10400", "CPU"))

    def test_four_processors_are_four_groups(self):
        with changed() as (root, taken):
            for cpu in range(24):
                topology(root, cpu, "physical_package_id", cpu % 4)
            snapshot = taken()
        self.assertEqual(render.processors_name(snapshot.cpu), "4 × Intel Xeon E5-2640")
        self.assertEqual(sorted(self.groups(snapshot)), ["cpu", "cpu:1", "cpu:2", "cpu:3", "cpu:4"])


class TestWhatElseAServerSays(unittest.TestCase):

    def test_a_sku_nobody_filled_isnt_one(self):
        self.assertIsNone(two_xeons().board.system_sku)
        for written, sku in (("SKU=05CC;ModelName=PowerEdge R7525", "05CC"),
                             ("SKU=NotProvided;ModelName=X", None), ("SKU=;ModelName=X", None),
                             ("405F6UA#ABA", "405F6UA#ABA"), ("To be filled by O.E.M.", None)):
            with self.subTest(written), mock.patch.object(dmi, "read_text", return_value=written):
                self.assertEqual(dmi._system_sku(), sku)

    def test_the_error_correction_is_said_once(self):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.memory import MemoryPage
        page = MemoryPage(theme.palette_for(qt.app(), "dark"), Preferences())
        self.addCleanup(page.deleteLater)
        snapshot = dataclasses.replace(two_xeons(), modules=tuple(modules(*DELL)))
        for code, said in ((6, _("smbios.ecc.multi")), (3, f'ECC: {_("smbios.ecc.none").lower()}')):
            array = MemoryArray(slots=24, error_correction=code)
            line = page._subtitle(dataclasses.replace(snapshot, memory_array=array))
            self.assertTrue(line.endswith(said), line)
            self.assertEqual(line.upper().count("ECC"), 1)

    def test_intels_name_for_it(self):
        """«Products formerly Sandy Bridge EP», on its sheet. Only the series
        seen there; a desktop's Core i7 of the same model keeps its own."""
        self.assertEqual(two_xeons().cpu.types[0].codename, "Xeon E5 (Sandy Bridge-EP)")
        known = dict(vendor_id="GenuineIntel", family=6, model=13, stepping=7, ext_family=6,
                     ext_model=45, cores=6)
        for brand, name in (("Intel(R) Core(TM) i7-3930K CPU @ 3.20GHz", "(Sandy Bridge-E)"),
                            ("Intel(R) Xeon(R) CPU E5-2407 0 @ 2.20GHz", "(Sandy Bridge-E)"),
                            ("Intel(R) Xeon(R) CPU E5-2670 0 @ 2.60GHz", "(Sandy Bridge-EP)")):
            with self.subTest(brand):
                self.assertTrue(db.identify_x86(brand=brand, **known).codename.endswith(name))


class TestWhatTheAnnexKeeps(unittest.TestCase):
    """Which memory is by which processor, the errors corrected and the
    counters' CPUs: Silux doesn't show them yet, and the next report has them."""

    NODE, EDAC = "sys/devices/system/node", "sys/devices/system/edac/mc"
    KEPT = {
        f"{NODE}/online": "0-1", f"{NODE}/node1/cpulist": "1,3,5",
        f"{NODE}/node1/distance": "20 10", f"{NODE}/node1/meminfo": "Node 1 MemTotal: 67108864 kB",
        f"{EDAC}/mc1/mc_name": "Sandy Bridge SrcID#1_Ha#0", f"{EDAC}/mc1/ce_count": "3",
        f"{EDAC}/mc1/ue_count": "0", f"{EDAC}/mc1/dimm0/dimm_ce_count": "3",
        f"{EDAC}/mc1/dimm0/dimm_location": "channel 0 slot 0", f"{EDAC}/mc0/rank2/size": "8192",
        # A Ryzen X3D's, which of its two chiplets goes first.
        "sys/devices/platform/AMDI0101:00/amd_x3d_mode": "frequency",
    }
    # Which PMU's folder is a link, as the kernel has it.
    CPUMASK = "sys/bus/event_source/devices/uncore_imc_0/cpumask"
    LEFT = {f"{EDAC}/mc1/dimm0/dimm_label": "the shelf by the window",
            f"{EDAC}/mc1/reset_counters": "", f"{EDAC}/mc1/sdram_scrub_rate": "0",
            f"{NODE}/node1/vmstat": "nr_free_pages 1", f"{NODE}/node1/numastat": "numa_hit 1",
            "sys/bus/event_source/devices/uncore_cbox_0/cpumask": "0-1"}

    def dumped(self, folder: pathlib.Path) -> pathlib.Path:
        with changed() as (root, _taken):
            for path, text in {**self.KEPT, **self.LEFT, self.CPUMASK: "0-1"}.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(text + "\n")
            return volcado.dump("made", folder)

    def test_those_files_and_no_others(self):
        with tempfile.TemporaryDirectory() as folder:
            made = self.dumped(pathlib.Path(folder))
            for path, text in {**self.KEPT, self.CPUMASK: "0-1"}.items():
                with self.subTest(path):
                    self.assertEqual((made / path).read_text().strip(), text)
            for path in self.LEFT:
                with self.subTest(path):
                    self.assertFalse((made / path).exists())

    def test_the_report_carries_them_and_comes_back_the_same(self):
        with tempfile.TemporaryDirectory() as folder:
            made = self.dumped(pathlib.Path(folder))
            back = pathlib.Path(folder) / "back"
            annex.to_folder(annex.to_text(made), back)
            for path in (*self.KEPT, self.CPUMASK):
                self.assertEqual((back / path).read_text(), (made / path).read_text())
            self.assertEqual(volcado.snapshot_of(back).cpu.sockets, 2)

    def test_a_report_of_before_has_none_and_still_comes_in(self):
        """This dump is one's annex."""
        for path in (*self.KEPT, self.CPUMASK):
            self.assertFalse((EQUIPOS / DUMP / path).exists(), path)
        self.assertEqual(two_xeons().cpu.sockets, 2)

    def test_it_only_reads(self):
        """No pattern reaches a file made for writing."""
        for pattern in volcado.MEMORY_LAYOUT:
            self.assertNotRegex(pattern, r"reset_|scrub|label|compact|inject|\*$")


class TestWhatTheReviewFound(unittest.TestCase):

    def test_two_that_arent_alike_in_the_comparison(self):
        """«2 × Intel Xeon E5-2640 0 + Intel Xeon E5-2650», which is three."""
        brand = "Intel(R) Xeon(R) CPU E5-2640 0 @ 2.50GHz + Intel(R) Xeon(R) CPU E5-2650 0 @ 2.00GHz"
        self.assertEqual(render.tested_processor(brand, 2), "Intel Xeon E5-2640 + Intel Xeon E5-2650")
        self.assertEqual(render.tested_processor("Intel(R) Xeon(R) CPU E5-2640 0 @ 2.50GHz", 2),
                         "2 × Intel Xeon E5-2640")
        cpu = dataclasses.replace(two_xeons().cpu, brands=tuple(brand.split(" + ")))
        kept = cputest.Watch(dataclasses.replace(two_xeons(), cpu=cpu)).conditions()["brand"]
        self.assertEqual(kept, brand)

    def test_a_processor_that_is_off_shifts_nobodys_temperatures(self):
        """Packages 0, 2 and 3 with 1 off: the kernel's number 2 was the third
        there is, and its temperatures went to package 3's cores."""
        with changed() as (root, taken):
            for cpu in range(24):
                topology(root, cpu, "physical_package_id", (0, 2, 3)[cpu % 3])
                topology(root, cpu, "die_id", 0)
            for zone, number in ((0, 2), (1, 3)):
                label = root / CORETEMP.format(zone, zone) / "temp1_label"
                label.write_text(f"Package id {number}\n")
            snapshot = taken()
        self.assertTrue(all(t.temp_c is None for t in snapshot.cpu.logical))
        self.assertEqual({s.device_key for s in snapshot.sensors if s.chip == "coretemp"}, {"cpu"})
        self.assertIsNotNone(snapshot.cpu.temperature_c)

    def test_a_virtual_machine_with_counters_has_one_processor(self):
        with changed() as (root, taken):
            with_power(root)
            with mock.patch.object(base, "is_virtual_machine", return_value=True):
                snapshot = taken()
        self.assertEqual(snapshot.cpu.power.processors, ())
        self.assertEqual({s.device_key for s in snapshot.sensors if s.kind is SensorKind.POWER},
                         {"cpu"})
        self.assertFalse([s for s in snapshot.sensors if s.key.startswith("rapl-")])

    def test_a_limit_left_open_is_said(self):
        power = Power(limit_long_unlimited=True, limit_short_unlimited=True, processors=(
            ProcessorPower(1, limit_long_unlimited=True, limit_short_unlimited=True),
            ProcessorPower(2, limit_long_w=95.0, limit_short_w=114.0)))
        said = render.cpu_power_limit(power, "long")
        for number, value in ((1, _("cpu.limit.unlimited")), (2, "95 W")):
            self.assertIn(_("cpu.processor.value").format(n=number, value=value), said)
        self.assertIsNone(power.sustained_limit_w)

    def test_the_first_ones_unknown_hides_nobodys(self):
        power = Power(processors=(ProcessorPower(1), ProcessorPower(2, limit_long_w=95.0)))
        self.assertTrue(render.has_cpu_power_limit(power, "long"))
        self.assertEqual(render.cpu_power_limit(power, "long"),
                         _("cpu.processor.value").format(n=2, value="95 W"))
        self.assertIn(_("cpu.processor.value").format(n=2, value="95 W"),
                      render.cpu_power_limits_line(power))

    def test_the_terminal_says_how_many_and_its_limits_in_a_sentence(self):
        with changed() as (root, taken):
            with_power(root)
            snapshot = taken()
        text = cli.dump(snapshot, cli.Style(False))
        self.assertIn("2 × Intel Xeon E5-2640", text)
        both = _("cli.dump.limits.value").format(sustained="95 W", peak="114 W")
        self.assertIn(_("cpu.limit.each").format(limit=both), text)

    def test_one_that_never_gives_its_power_is_said(self):
        with changed() as (root, _taken):
            with_power(root)
            (root / RAPL.format(1) / "energy_uj").unlink()
            provider = rapl.RaplPower()
            for turn in range(5):
                draft = Draft(sockets=2, dies={0: (0, 0), 1: (1, 0)})
                (root / RAPL.format(0) / "energy_uj").write_text(f"{turn * 20_000_000}\n")
                with mock.patch.object(rapl.time, "monotonic", return_value=100.0 + turn):
                    self.assertTrue(provider.available())
                    provider.collect(draft)
                self.assertIsNone((draft.cpu_extra.get("power") or Power()).package_w)
        self.assertEqual([note.message for note in draft.notes], [_("prov.rapl.oneshort")])

    def test_the_hottest_core_when_whose_each_is_isnt_known(self):
        with changed() as (root, taken):
            for cpu in range(24):
                topology(root, cpu, "physical_package_id", 1 - cpu % 2)
            for zone in (0, 1):
                for name in ("input", "label", "max", "crit"):
                    (root / CORETEMP.format(zone, zone) / f"temp1_{name}").unlink(missing_ok=True)
            snapshot = taken()
        self.assertEqual(snapshot.cpu.temperature_c,
                         max(s.value for s in snapshot.sensors if s.chip == "coretemp"))

    def test_two_epyc_give_one_figure_each_and_no_cores(self):
        """No machine has been seen: two k10temp, as the kernel makes them."""
        with changed() as (root, taken):
            for zone, degrees in ((0, 41000), (1, 63000)):
                chip = root / CORETEMP.format(zone, zone)
                (chip / "name").write_text("k10temp\n")
                for file in chip.glob("temp*"):
                    file.unlink()
                (chip / "temp1_input").write_text(f"{degrees}\n")
                (chip / "temp1_label").write_text("Tctl\n")
            recording = root / "grabado.json"
            recording.write_text(recording.read_text().replace("temp1_input", "temp1_not_read"))
            snapshot = taken()
        self.assertEqual(snapshot.cpu.temperature_c, 63.0)
        self.assertTrue(all(t.temp_c is None for t in snapshot.cpu.logical))
        self.assertEqual({s.device_key for s in snapshot.sensors if s.chip == "k10temp"}, {"cpu"})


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
