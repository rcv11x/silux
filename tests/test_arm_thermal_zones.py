"""A board's thermal zones: no board without a temperature its kernel gives,
with its limits and whether the heat is slowing the processor down.

The boards are MADE UP, from the kernel's device trees and drivers (Linux 7.4:
arch/arm64/boot/dts, drivers/thermal); nothing of this has been seen on a real
one. The x86 machines are dumps of real ones, and there nothing changes.

The cases, each with its test:
- a zone that is also a hwmon chip (a Raspberry Pi 3) and one that isn't (a
  Le Potato);
- several zones of the processor's, big cores and little ones (an RK3588);
- one zone for the whole chip (an RK3328), tied to the processor's clock;
- a zone of another part that slows the processor down: not its temperature;
- dozens of zones, with gaps, and power chips that answer without a probe (a
  Snapdragon);
- a trip point nothing is tied to: no limit;
- a zone that can't be read, a board with no hwmon at all, and none of this
  on a machine ACPI describes, an x86 or an ARM server.
"""

import pathlib
import tempfile
import unittest

from silux import cli, thermal, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import DeviceKind, HeatBrake, to_jsonable
from silux.providers import thermal_zones
from silux.settings import Preferences
from tests import made_up_arm as made_up
from tests.made_up_arm import cooler, zone
from tests.test_equipos import EQUIPOS, shared_snapshot

THROTTLES = (("passive", 75), ("passive", 85), ("critical", 115))


def board(*parts: dict, hwmon: bool = True) -> dict:
    """An ARM board with these zones and nothing else that reads heat."""
    files = {name: text for name, text in made_up.le_potato().items()
             if "/thermal/" not in name and "/hwmon/" not in name}
    if hwmon:
        files |= {"sys/class/hwmon/hwmon5/name": "tcpm_source\n"}
    for part in parts:
        files |= part
    return files


def rk3588() -> dict:
    """Its seven zones (rk3588-base.dtsi), each a hwmon chip too
    (drivers/thermal/rockchip_thermal.c)."""
    zones = (("package-thermal", 60.0, (("critical", 115),), ()),
             ("bigcore0-thermal", 63.5, THROTTLES, ((1, 1),)),
             ("bigcore2-thermal", 66.25, THROTTLES, ((1, 2),)),
             ("littlecore-thermal", 61.0, THROTTLES, ((1, 0),)),
             ("center-thermal", 59.0, (("critical", 115),), ()),
             ("gpu-thermal", 58.0, THROTTLES, ((1, 3),)),
             ("npu-thermal", 57.0, (("critical", 115),), ()))
    files = {}
    for number, (kind, celsius, trips, brakes) in enumerate(zones):
        files |= zone(number, kind, celsius, trips, brakes)
        files |= {f"sys/class/hwmon/hwmon{number}/name": kind.replace("-", "_") + "\n",
                  f"sys/class/hwmon/hwmon{number}/temp1_input": f"{celsius * 1000:.0f}\n"}
    return board(files, cooler(0, "cpufreq-cpu0"), cooler(1, "cpufreq-cpu4"),
                 cooler(2, "cpufreq-cpu6"), cooler(3, "devfreq-fb000000.gpu"), hwmon=False)


def _temperatures(snapshot) -> dict:
    return {sensor.key: sensor for sensor in snapshot.sensors if sensor.unit == "°C"}


class TestTheProcessorsTemperature(unittest.TestCase):

    def test_a_raspberry_pi_keeps_its_own(self):
        """Its zone is a hwmon chip already: the same sensor, with the limit
        the zone declares."""
        snapshot = made_up.snapshot({**made_up.raspberry_pi(),
                                     **zone(0, "cpu-thermal", 48.312, (("critical", 110),))})
        sensor = _temperatures(snapshot)["cpu_thermal/temp1"]
        self.assertEqual((sensor.value, sensor.critical, sensor.high), (48.312, 110.0, None))
        self.assertEqual((sensor.label, sensor.device_kind), (_("sensor.cpu"), DeviceKind.CPU))
        self.assertEqual(len(_temperatures(snapshot)), 1)
        self.assertEqual(snapshot.cpu.temperature_c, 48.3)
        self.assertEqual(snapshot.cpu.temp_critical_c, 110.0)
        # Its firmware slows it down, not the kernel: nothing is said.
        self.assertIsNone(snapshot.cpu.heat_brake)

    def test_a_le_potatos_comes_from_its_zone(self):
        """Its hwmon chip has another name, and Silux didn't know whose
        temperature it was."""
        cpu = made_up.snapshot(made_up.le_potato()).cpu
        self.assertEqual(cpu.temperature_c, 51.0)
        self.assertEqual((cpu.temp_high_c, cpu.temp_critical_c), (80.0, 110.0))
        self.assertEqual(cpu.temp_zones, ("cpu-thermal",))
        self.assertEqual(cpu.heat_brake, HeatBrake(now=False, seen=False))

    def test_big_and_little_cores_the_hottest(self):
        snapshot = made_up.snapshot(rk3588())
        self.assertEqual(snapshot.cpu.temperature_c, 66.2)
        self.assertEqual((snapshot.cpu.temp_high_c, snapshot.cpu.temp_critical_c), (85.0, 115.0))
        self.assertEqual(snapshot.cpu.temp_zones,
                         ("bigcore0-thermal", "bigcore2-thermal", "littlecore-thermal"))
        kinds = {sensor.label: sensor.device_kind for sensor in _temperatures(snapshot).values()}
        self.assertEqual(kinds, {
            "bigcore0": DeviceKind.CPU, "bigcore2": DeviceKind.CPU, "littlecore": DeviceKind.CPU,
            _("sensor.zone.chip"): DeviceKind.BOARD, "center": DeviceKind.BOARD,
            # Under its graphics' name (`soc_gpu`).
            _("gpu.tile.temp"): DeviceKind.GPU, _("sensor.zone.npu"): DeviceKind.BOARD})

    def test_the_whole_chips_where_the_cores_have_none(self):
        cpu = made_up.snapshot(board(
            zone(0, "soc-thermal", 55.0, (("passive", 70), ("critical", 95)), ((0, 0),)),
            cooler(0, "thermal-cpufreq-0"))).cpu       # as Linux 5.11 names it
        self.assertEqual((cpu.temperature_c, cpu.temp_high_c), (55.0, 70.0))
        self.assertEqual(cpu.temp_zones, ("soc-thermal",))

    def test_another_parts_is_never_the_processors(self):
        """The charger's, though it slows the processor down."""
        snapshot = made_up.snapshot(board(
            zone(0, "battery-thermal", 38.0, (("passive", 45),), ((0, 0),)),
            cooler(0, "cpufreq-cpu0")))
        self.assertIsNone(snapshot.cpu.temperature_c)
        self.assertEqual(snapshot.cpu.temp_zones, ())
        self.assertEqual(_temperatures(snapshot)["battery_thermal/temp1"].value, 38.0)

    def test_a_snapdragons_dozens(self):
        """Numbers with gaps, and power chips with no probe, which answer
        37 °C: said to be nobody's measurement, and with no limit."""
        parts = [zone(number, f"cpu{number}-top-thermal", 40.0 + number,
                      (("critical", 110),)) for number in range(8)]
        parts += [zone(20, "gpuss-0-thermal", 39.0), zone(31, "pm8550b-thermal", 37.0,
                                                          (("critical", 145),)),
                  zone(32, "pm8550vs-c-thermal", 41.0, (("critical", 145),))]
        snapshot = made_up.snapshot(board(*parts))
        temperatures = _temperatures(snapshot)
        self.assertEqual(len(temperatures), 11)
        self.assertEqual(snapshot.cpu.temperature_c, 47.0)
        unmeasured = temperatures["pm8550b_thermal/temp1"]
        self.assertTrue(unmeasured.placeholder)
        self.assertIsNone(unmeasured.critical)
        self.assertFalse(temperatures["pm8550vs_c_thermal/temp1"].placeholder)

    def test_the_parts_in_words_and_the_rest_as_the_board_says(self):
        """Names of Linux 7.4's boards. Their numbers stay, and so do the names
        that aren't sure to be one thing."""
        words = {"npu": _("sensor.zone.npu"), "nsp0": _("sensor.zone.npu") + " 0",
                 "camera-1": _("sensor.zone.camera") + " 1", "camera": _("sensor.zone.camera"),
                 "video": _("sensor.zone.video"), "mem": _("sensor.zone.memory"),
                 "ddr": _("sensor.zone.memory")}
        same = ("aoss0", "pm8550ve-2", "nsp-0-1-2", "nsphvx-0", "ddrss-0", "camss-1", "videocc", "center")
        snapshot = made_up.snapshot(board(*(zone(number, f"{name}-thermal", 40.0)
                                            for number, name in enumerate((*words, *same)))))
        self.assertEqual({sensor.chip_label.removesuffix("-thermal"): sensor.label
                          for sensor in _temperatures(snapshot).values()},
                         words | {name: name for name in same})

    def test_a_real_snapdragons(self):
        """`tests/fixtures/equipos/snapdragon-x1p-64-100`: its parts, and its two
        speakers' amplifiers, whose driver's name headed them."""
        sensors = shared_snapshot(EQUIPOS / "snapdragon-x1p-64-100").sensors
        labels = {sensor.label for sensor in sensors}
        self.assertLessEqual({f"{_('sensor.zone.npu')} {n}" for n in range(4)}
                             | {_("sensor.zone.memory"), _("sensor.zone.video"), "aoss0"}, labels)
        amplifiers = {sensor.device for sensor in sensors if sensor.chip == "wsa884x"}
        self.assertEqual(amplifiers, {f"{_('sensor.dev.speaker_amp')} {n}" for n in (1, 2)})

    def test_what_a_regulator_reads_isnt_a_core(self):
        """«bigcpu-reg-thermal»: the big cores' regulator, on a MediaTek."""
        cpu = made_up.snapshot(board(zone(0, "bigcpu-reg-thermal", 70.0),
                                     zone(1, "cpu-thermal", 50.0))).cpu
        self.assertEqual(cpu.temperature_c, 50.0)

    def test_a_zone_that_cant_be_read_gives_nothing(self):
        snapshot = made_up.snapshot(board(zone(0, "cpu-thermal", None, (("critical", 95),))))
        self.assertIsNone(snapshot.cpu.temperature_c)
        self.assertEqual((_temperatures(snapshot), snapshot.cpu.temp_zones), ({}, ()))

    def test_with_no_hwmon_at_all(self):
        snapshot = made_up.snapshot(board(zone(0, "cpu-thermal", 50.0), hwmon=False))
        self.assertEqual(snapshot.cpu.temperature_c, 50.0)
        self.assertFalse([n for n in snapshot.notes if n.path in ("sensors", "cpu.temp_c")])


class TestItsLimits(unittest.TestCase):

    def test_a_trip_point_nothing_is_tied_to_is_no_warning(self):
        """Nor one that only turns a fan on."""
        cpu = made_up.snapshot(board(
            zone(0, "cpu-thermal", 82.0, (("passive", 70), ("active", 60), ("critical", 95)),
                 ((1, 0),)), cooler(0, "pwm-fan"))).cpu
        self.assertEqual((cpu.temp_high_c, cpu.temp_critical_c), (None, 95.0))
        self.assertEqual(cpu.temp_level, thermal.OK)
        self.assertIsNone(cpu.heat_brake)

    def test_from_the_first_one_that_slows_it_down(self):
        cpu = made_up.snapshot(board(
            zone(0, "cpu-thermal", 82.0, THROTTLES, ((1, 0), (0, 0))),
            cooler(0, "cpufreq-cpu0", 2))).cpu
        self.assertEqual(cpu.temp_high_c, 75.0)
        self.assertEqual(cpu.temp_level, thermal.HIGH)


class TestBeingSlowedDown(unittest.TestCase):

    def test_now_and_since_silux_was_opened(self):
        with made_up.mounted(made_up.le_potato()) as root:
            state = root / made_up.THERMAL / "cooling_device0" / "cur_state"
            collector = Collector()
            self.addCleanup(collector.close)
            said = []
            for figure in ("0", "3", "0"):
                state.write_text(figure + "\n")
                said.append(collector.snapshot().cpu.heat_brake)
        self.assertEqual(said, [HeatBrake(False, False), HeatBrake(True, True),
                                HeatBrake(False, True)])

    def test_the_graphics_being_slowed_down_isnt_the_processor(self):
        files = rk3588()
        files[f"{made_up.THERMAL}/cooling_device3/cur_state"] = "4\n"
        self.assertEqual(made_up.snapshot(files).cpu.heat_brake, HeatBrake(False, False))


class TestWhereItIsSeen(unittest.TestCase):

    def _hot(self):
        files = made_up.le_potato()
        files[f"{made_up.THERMAL}/cooling_device0/cur_state"] = "1\n"
        return made_up.snapshot(files)

    def test_on_the_cpu_page(self):
        from silux.ui.pages.cpu import CpuPage
        from silux.ui.theme import DARK
        from tests import qt

        qt.app()
        page = CpuPage(DARK, Preferences())
        page.resize(900, 700)
        page.show()
        page.apply(self._hot())
        self.assertFalse(page.heat_card.isHidden())
        self.assertEqual(page.heat._values[_("cpu.heat.brake")].full_text(),
                         _("cpu.heat.brake.now"))
        self.assertIn("80 °C", page.heat._values[_("cpu.heat.limits")].full_text())
        self.assertIn("110 °C", page.heat._values[_("cpu.heat.limits")].full_text())
        page.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        self.assertTrue(page.heat_card.isHidden())
        qt.close_and_delete(page)

    def test_in_the_terminal_and_the_json(self):
        snapshot = self._hot()
        text = cli.dump(snapshot, cli.Style(False))
        self.assertIn(_("cpu.heat.brake.now"), text)
        self.assertIn(_("cpu.heat.limits"), text)
        cpu = to_jsonable(snapshot)["cpu"]
        self.assertEqual(cpu["heat_brake"], {"now": True, "seen": True})
        self.assertEqual(cpu["temp_zones"], ["cpu-thermal"])


class TestTheDump(unittest.TestCase):

    def test_it_takes_the_zones_with_it(self):
        """What a report brings has to be enough to read them again."""
        with made_up.mounted(rk3588()), tempfile.TemporaryDirectory() as tmp:
            folder = volcado.dump("made-up", pathlib.Path(tmp), own={})
            with volcado.mounted(folder):
                collector = Collector()
                self.addCleanup(collector.close)
                cpu = collector.snapshot().cpu
        self.assertEqual((cpu.temperature_c, cpu.temp_high_c, cpu.temp_critical_c),
                         (66.2, 85.0, 115.0))
        self.assertEqual(len(cpu.temp_zones), 3)
        self.assertEqual(cpu.heat_brake, HeatBrake(False, False))


class TestAMachineAcpiDescribes(unittest.TestCase):

    def test_an_x86_says_what_it_said(self):
        for dump in ("5800x3d", "i5-10400"):
            with self.subTest(dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                self.assertEqual((snapshot.cpu.temp_zones, snapshot.cpu.heat_brake), ((), None))
                self.assertNotIn(thermal_zones.ThermalZones.name, snapshot.capabilities)
                cpu = to_jsonable(snapshot)["cpu"]
                self.assertNotIn("temp_zones", cpu)
                self.assertNotIn("heat_brake", cpu)

    def test_nor_an_arm_server(self):
        """The same zones, and no device tree: they are ACPI's."""
        files = {name: text for name, text in rk3588().items() if "devicetree" not in name}
        cpu = made_up.snapshot(files).cpu
        self.assertEqual((cpu.temp_zones, cpu.heat_brake), ((), None))


if __name__ == "__main__":
    unittest.main()
