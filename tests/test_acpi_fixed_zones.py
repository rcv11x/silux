"""An ACPI zone whose critical trip point is below 45 °C is no measurement,
whatever it reads: no running machine would shut down there. A Gigabyte
X570's three zones read 16.8 °C forever, below the room's temperature, with
their critical point at 20.8 °C and their hot one at 19.8. They are the
firmware's fixed values: no thresholds, never in Home's Temperatures card,
and in Sensores folded in a branch of their own. A zone that publishes no
critical point is left as it is.
"""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import sysroot
from silux.providers import hwmon
from silux.providers.base import Draft

HWMON = "sys/class/hwmon/hwmon0"


def _write(root: pathlib.Path, path: str, value) -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"{value}\n")


def _machine(test, zones: list[tuple[int, int | None]]):
    """An acpitz hwmon with one temperature per zone: (m°C, critical m°C or
    None), and its thermal zones as the kernel lays them out."""
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    root = pathlib.Path(tmp.name)
    environment = mock.patch.dict(os.environ, {sysroot.VARIABLE: tmp.name})
    environment.start()
    test.addCleanup(environment.stop)
    sysroot.forget()
    test.addCleanup(sysroot.forget)
    _write(root, f"{HWMON}/name", "acpitz")
    for index, (reading, critical) in enumerate(zones):
        _write(root, f"{HWMON}/temp{index + 1}_input", reading)
        zone = f"sys/class/thermal/thermal_zone{index}"
        _write(root, f"{zone}/type", "acpitz")
        _write(root, f"{zone}/temp", reading)
        if critical is not None:
            _write(root, f"{zone}/trip_point_0_type", "critical")
            _write(root, f"{zone}/trip_point_0_temp", critical)
            _write(root, f"{zone}/trip_point_1_type", "hot")
            _write(root, f"{zone}/trip_point_1_temp", critical - 1000)
    draft = Draft()
    hwmon.HwmonSensors().collect(draft)
    return {s.key.split("/")[1]: s for s in draft.sensors}


class TestTheZones(unittest.TestCase):
    def test_the_x570s_three_are_fixed_values(self):
        sensors = _machine(self, [(16800, 20800)] * 3)
        for name in ("temp1", "temp2", "temp3"):
            with self.subTest(name=name):
                self.assertTrue(sensors[name].placeholder)
                self.assertIsNone(sensors[name].critical)
                self.assertEqual(sensors[name].alarm_level, "ok")

    def test_by_the_critical_point_not_the_value(self):
        # 23.0 °C is in no table of fillers: the critical point says it.
        sensors = _machine(self, [(23000, 26000), (41000, 105000)])
        self.assertTrue(sensors["temp1"].placeholder)
        self.assertFalse(sensors["temp2"].placeholder)

    def test_a_zone_without_a_critical_point_is_left_as_it_is(self):
        sensors = _machine(self, [(23000, None)])
        self.assertFalse(sensors["temp1"].placeholder)


class TestOnTheDump(unittest.TestCase):
    def test_the_x570s_zones_by_their_critical_point(self):
        """The 5800X3D dump keeps its machine's three thermal zones, read on
        6 December 2026: acpitz, 16.8 °C, critical at 20.8."""
        from silux import volcado
        from tests.test_equipos import EQUIPOS

        with volcado.mounted(EQUIPOS / "5800x3d"):
            self.assertEqual(hwmon._zones_with_a_filler_critical("acpitz"),
                             {"temp1", "temp2", "temp3"})


class TestInSensores(unittest.TestCase):
    """The G3900's two ACPI zones, fixed at 27.8 and 29.8 °C, in their own
    folded branch."""

    def test_folded_apart(self):
        from silux.i18n import _
        from tests import pantalla, qt
        from tests.test_equipos import EQUIPOS, shared_snapshot

        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "celeron-g3900")
        fixed = [s for s in snapshot.sensors if s.placeholder and s.chip == "acpitz"]
        self.assertEqual(len(fixed), 2)
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Sensores")
            tree = window.monitor_page.tree
            titles = [tree.topLevelItem(i).child(j).text(0)
                      for i in range(tree.topLevelItemCount())
                      for j in range(tree.topLevelItem(i).childCount())]
        self.assertIn(_("sensors.temps.fixed").format(n=2), titles)


if __name__ == "__main__":
    unittest.main()
