"""A dedicated Intel card's power, power limit and core voltage.

An Arc A770 on i915 (December 2026) showed «Consumo: —»: i915 gives a
dedicated card's energy as a counter (`energy1_input`, microjoules) and no
power, and Silux only read `power1_average` or `power1_input`. Its limit,
`power1_max` (190 W), didn't show either, and its one voltage, `in0`, was
«Voltaje 0» with a note saying the driver doesn't say what it measures.

The power is what the counter grew between two samples over the time
between them; xe names its limits as i915 does, and its `power1_cap` is the
burst limit, never taken for the sustained one.
"""

import pathlib
import tempfile
import unittest

from silux.i18n import _
from silux.model import SensorKind
from silux.providers import drm
from tests.screens import section
from tests.test_equipos import EQUIPOS
from tests.test_volcar_equipo import _herramienta

ARC = "ryzen7-5800x-arc-a770"
HWMON = ("sys/devices/pci0000:00/0000:00:03.1/0000:08:00.0/0000:09:01.0/"
         "0000:0a:00.0/hwmon/hwmon0")
# 44.5 J a second apart: an A770 at rest draws about that.
SPENT_UJ = 44_500_000


def _snapshots(energies):
    """The Arc's dump sampled once per energy reading, an interval apart,
    with its counter at each of `energies` (microjoules)."""
    from silux.collector import Collector
    from tests.interval import fake_clock, next_snapshot

    shots = []
    with _herramienta().mounted(EQUIPOS / ARC) as root, fake_clock() as clock:
        counter = root / HWMON / "energy1_input"
        collector = Collector()
        try:
            for n, microjoules in enumerate(energies):
                counter.write_text(f"{microjoules}\n")
                shots.append(collector.snapshot() if n == 0 else next_snapshot(collector, clock))
                # The dump's own second reading is written after the first
                # snapshot: the next value is written over it.
        finally:
            collector.close()
    return shots


def _arc(snapshot):
    return next(gpu for gpu in snapshot.gpus if gpu.driver == "i915")


class TestItsPower(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        start = 144_983_269_836
        cls.first, cls.moving, cls.still = _snapshots(
            [start, start + SPENT_UJ, start + SPENT_UJ])

    def test_from_what_its_counter_grew(self):
        self.assertEqual(_arc(self.moving).power_w, 44.5)

    def test_nothing_on_the_first_sample(self):
        self.assertIsNone(_arc(self.first).power_w)

    def test_a_counter_that_stands_still_is_not_zero_watts(self):
        self.assertIsNone(_arc(self.still).power_w)

    def test_its_limit_is_power1_max(self):
        arc = _arc(self.moving)
        self.assertEqual(arc.power_cap_w, 190.0)
        # `power1_rated_max` reads 0: the card doesn't say its default.
        self.assertIsNone(arc.power_cap_default_w)

    def test_its_core_voltage_is_named(self):
        arc = _arc(self.moving)
        self.assertEqual(arc.voltage_v, 0.68)
        voltage = next(s for s in self.moving.sensors
                       if s.chip == "i915" and s.kind is SensorKind.VOLTAGE)
        self.assertEqual(voltage.key, "i915/in0")
        self.assertEqual(voltage.label, _("sensor.gpucore"))
        self.assertFalse(voltage.unnamed)


class TestOnItsPage(unittest.TestCase):

    def test_graphics_says_its_power_and_limit(self):
        page = section(ARC, "Gráficos")
        self.assertIn("- Consumo: 44 W (de 190 W)", page)
        self.assertIn("- Voltaje: 0.680 V", page)

    def test_sensors_name_its_voltage(self):
        page = section(ARC, "Sensores")
        self.assertIn(f"- {_('sensor.gpucore')} · 0.680 V", page)
        self.assertNotIn("i915: el driver no dice qué mide cada voltaje", page)


class TestTheLimitsByDriver(unittest.TestCase):
    """Which file is the limit, by driver, on a card's hwmon folder."""

    def _hwmon(self, files: dict) -> pathlib.Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = pathlib.Path(tmp.name)
        for name, value in files.items():
            (folder / name).write_text(f"{value}\n")
        return folder

    def test_xe_s_cap_is_its_burst_limit_and_is_left_out(self):
        hwmon = self._hwmon({"power1_max": 150_000_000, "power1_cap": 250_000_000,
                             "power1_rated_max": 150_000_000})
        caps = drm._caps(hwmon, None, "xe")
        self.assertEqual(caps["power_cap_w"], 150.0)
        self.assertEqual(caps["power_cap_default_w"], 150.0)

    def test_amdgpu_keeps_its_cap_and_a_minimum_of_zero(self):
        hwmon = self._hwmon({"power1_cap": 300_000_000, "power1_cap_default": 304_000_000,
                             "power1_cap_min": 0, "power1_cap_max": 350_000_000,
                             "power1_max": 999_000_000})
        caps = drm._caps(hwmon, None, "amdgpu")
        self.assertEqual((caps["power_cap_w"], caps["power_cap_default_w"],
                          caps["power_cap_min_w"], caps["power_cap_max_w"]),
                         (300.0, 304.0, 0.0, 350.0))


if __name__ == "__main__":
    unittest.main()
