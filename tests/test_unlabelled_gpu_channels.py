"""What a GPU driver publishes is shown, labelled or not.

radeon publishes the engine clock and the core voltage without a label
(`freq1`, `in0` in radeon_pm.c): Gráficos said «Frecuencia: —» and «radeon no
da más relojes» with 300 MHz published, and Sensores named it «freq 1».
nouveau labels its core voltage «GPU core» (nouveau_hwmon.c), and Gráficos
hid it while Sensores showed it.
"""

import pathlib
import tempfile
import unittest

from silux.i18n import _
from silux.model import DeviceKind, SensorKind
from tests.test_equipos import EQUIPOS, shared_snapshot


def _graphics(dump: str) -> str:
    from silux.ui import full_report
    from tests import qt

    qt.app()
    return full_report.build(shared_snapshot(EQUIPOS / dump), sections=["graficos"])


class TestTheNames(unittest.TestCase):

    def test_by_the_drivers_source(self):
        from silux.providers.base import hwmon_label

        folder = pathlib.Path(tempfile.mkdtemp())
        for name in ("freq1_input", "in0_input", "temp1_input"):
            (folder / name).write_text("1\n")
        self.assertEqual(hwmon_label(folder / "freq1_input", "radeon"), "sclk")
        self.assertEqual(hwmon_label(folder / "in0_input", "radeon"), "vddgfx")
        self.assertIsNone(hwmon_label(folder / "temp1_input", "radeon"))
        self.assertIsNone(hwmon_label(folder / "freq1_input", "amdgpu"))
        (folder / "in0_label").write_text("GPU core\n")
        self.assertEqual(hwmon_label(folder / "in0_input", "nouveau"), "GPU core")


class TestRadeon(unittest.TestCase):

    def test_its_clock(self):
        snapshot = shared_snapshot(EQUIPOS / "a8-6410")
        self.assertEqual(snapshot.gpus[0].clocks.core_hz, 300_000_000)
        self.assertIn(f"- {_('gpu.tile.clock')}: 300 MHz", _graphics("a8-6410"))
        clocks = [s.label for s in snapshot.sensors
                  if s.device_kind == DeviceKind.GPU and s.kind is SensorKind.CLOCK]
        self.assertNotIn("freq 1", clocks)


class TestNouveau(unittest.TestCase):

    def test_its_voltage(self):
        for dump in ("fx-8150", "core2-p8400"):
            with self.subTest(dump=dump):
                self.assertEqual(shared_snapshot(EQUIPOS / dump).gpus[0].voltage_v, 0.9)
                self.assertIn(f"- {_('gpu.sensor.voltage')}: 0.900 V", _graphics(dump))


if __name__ == "__main__":
    unittest.main()
