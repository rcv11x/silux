"""Whose each limit of an APU is, and which telemetry tables Silux reads.

An APU's firmware gives in one field the limits of its processor, of its
graphics and of the chip they share. A Ryzen 9 9950X3D at full load had only
its processor's (EDC_CPU) and Silux said its graphics were held back.
"""

import dataclasses
import pathlib
import struct
import unittest

from silux import gpumetrics, render
from silux.i18n import _
from silux.model import SensorKind
from tests.test_equipos import EQUIPOS, shared_snapshot

# THROTTLER_STATUS_BIT_*, in their order: smu12_driver_if.h,
# smu13_driver_if_yellow_carp.h, _v13_0_4.h and _v13_0_5.h of Linux 7.0.
APU_STATUS = ("SPL", "FPPT", "SPPT", "SPPT_APU", "THM_CORE", "THM_GFX", "THM_SOC", "TDC_VDD", "TDC_SOC",
              "PROCHOT_CPU", "PROCHOT_GFX", "EDC_CPU", "EDC_GFX")
# smu11_driver_if_vangogh.h.
VAN_GOGH_STATUS = APU_STATUS[:9] + ("TDC_GFX", "TDC_CVIP")
# SMU_THROTTLER_*_BIT, amdgpu_smu.h.
INDEPENDENT = {"SPL": 4, "FPPT": 5, "SPPT": 6, "SPPT_APU": 7, "TDC_GFX": 16, "TDC_SOC": 17, "TDC_VDD": 19,
               "TDC_CVIP": 20, "EDC_CPU": 21, "EDC_GFX": 22, "THM_GFX": 32, "THM_CORE": 33, "THM_SOC": 37,
               "PROCHOT_CPU": 46, "PROCHOT_GFX": 47}
GRAPHICS = {"THM_GFX": "tgpu", "TDC_GFX": "tdcgfx", "EDC_GFX": "edcgfx", "PROCHOT_GFX": "prochotgfx"}
CHIP = {"SPL": "spl", "FPPT": "fppt", "SPPT": "sppt", "SPPT_APU": "sppt", "THM_SOC": "tsoc",
        "TDC_SOC": "tdcsoc", "TDC_VDD": "tdcvdd"}

# Every version the kernel has given, and what Silux does with it. Read: the
# graphics cards' 1.x and the APUs' 2.x and 3.0. Not read, and why.
READ = {"1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "2.4", "3.0"}
NOT_READ = {
    "1.0": "Vega 12 and 20, and a Navi 10 before Linux 5.13: laid out otherwise, no dump to check it",
    "2.0": "an APU's before Linux 5.13: as long as a 2.1 with its fields elsewhere, no dump to check it",
    **dict.fromkeys(("1.4", "1.5", "1.6", "1.7", "1.8", "1.9"), "MI300: a server's accelerator"),
}


def table(version, status=None, independent=None) -> bytes:
    size = {"2.1": 120, "2.2": 128, "2.3": 152, "2.4": 168}[version]
    raw = bytearray(b"\xff" * size)
    struct.pack_into("<HBB", raw, 0, size, *map(int, version.split(".")))
    if status is not None:
        struct.pack_into("<I", raw, 108, status)
    if independent is not None:
        struct.pack_into("<Q", raw, 120, independent)
    return bytes(raw)


def tables():
    """Each dump's tables, with the folder they are in."""
    for path in sorted(EQUIPOS.rglob("gpu_metrics")):
        if len(raw := path.read_bytes()) >= 4:
            yield path.relative_to(EQUIPOS).parts[0], path.parent, raw


def integrated(dump):
    return next(g for g in shared_snapshot(EQUIPOS / dump).gpus if g.integrated)


class TestWhoseEachIs(unittest.TestCase):

    def _check(self, metrics, name):
        own = (f"gpu.throttle.amd.{GRAPHICS[name]}",) if name in GRAPHICS else ()
        chip = (f"gpu.throttle.amd.{CHIP[name]}",) if name in CHIP else ()
        self.assertEqual((metrics.throttled, metrics.throttle_reasons, metrics.chip_throttle_reasons),
                         (bool(own), own, chip))

    def test_each_bit_of_the_chip_s_own_list(self):
        for family, names in ((None, APU_STATUS), (gpumetrics.VAN_GOGH_FAMILY, VAN_GOGH_STATUS)):
            for place, name in enumerate(names):
                with self.subTest(family=family, name=name):
                    self._check(gpumetrics.parse(table("2.1", status=1 << place), family), name)

    def test_each_independent_bit(self):
        for version in ("2.2", "2.3", "2.4"):
            for name, bit in INDEPENDENT.items():
                with self.subTest(version=version, name=name):
                    self._check(gpumetrics.parse(table(version, independent=1 << bit)), name)

    def test_one_the_kernel_doesnt_define_could_be_anybody_s(self):
        for raw in (table("2.1", status=1 << 13), table("2.2", independent=1 << 50)):
            metrics = gpumetrics.parse(raw)
            self.assertIsNone(metrics.throttled)
            self.assertEqual(metrics.throttle_reasons + metrics.chip_throttle_reasons, ())

    def test_unfilled_says_nothing(self):
        # Cyan Skillfish gives a 2.2 without the independent status.
        self.assertIsNone(gpumetrics.parse(table("2.2", status=1)).throttled)
        self.assertIsNone(gpumetrics.parse(table("2.1")).throttled)


class TestOnTheDumps(unittest.TestCase):

    def test_the_processor_s_limit_isnt_the_graphics(self):
        gpu = integrated("ryzen9-9950x3d")
        self.assertIs(gpu.throttled, False)
        self.assertEqual(render.throttle_state(gpu), _("gpu.throttle.none"))

    def test_the_whole_chip_s_is_said_as_the_chip_s(self):
        # Bits 5 (FPPT) and 21 (EDC_CPU) of a Ryzen 7 5825U at 36 W.
        gpu = integrated("ryzen7-5825u")
        self.assertIs(gpu.throttled, False)
        self.assertEqual(gpu.chip_throttle_reasons, ("gpu.throttle.amd.fppt",))
        self.assertEqual(render.throttle_state(gpu),
                         "el chip entero está limitado: límite de potencia rápido (FPPT)")
        # On hover, first of all, that it is shared and normal.
        self.assertTrue(render.throttle_tip(gpu).startswith(_("gpu.tip.state.chip")))
        # Not of a temperature.
        hot = dataclasses.replace(gpu, chip_throttle_reasons=("gpu.throttle.amd.fppt",
                                                              "gpu.throttle.amd.tsoc"))
        self.assertTrue(render.throttle_tip(hot).startswith(_("gpu.tip.state.chip.hot")))
        self.assertNotIn(_("gpu.tip.state.chip"), render.throttle_tip(hot))

    def test_both_at_once(self):
        gpu = dataclasses.replace(integrated("ryzen7-5825u"), throttled=True,
                                  throttle_reasons=("gpu.throttle.amd.tgpu",))
        self.assertEqual(render.throttle_state(gpu),
                         "limitada: temperatura de la GPU · el chip entero está limitado: "
                         "límite de potencia rápido (FPPT)")

    def test_a_card_s_reasons_are_all_its_own(self):
        gpu = next(g for g in shared_snapshot(EQUIPOS / "7800x3d").gpus if not g.integrated)
        self.assertTrue(gpu.throttled)
        self.assertEqual(gpu.chip_throttle_reasons, ())

    def test_the_other_new_ones_say_they_arent_held_back(self):
        for dump in ("ryzen5-4600h", "ryzen5-5600g-rx5500xt", "ryzen7-5700u", "custom-apu-0405",
                     "custom-apu-0405-steamos"):
            with self.subTest(dump):
                gpu = integrated(dump)
                self.assertIs(gpu.throttled, False)
                self.assertIsNone(gpu.metrics_version)
                # Only that is read: the rest comes from where it came.
                self.assertIsNone(gpu.clocks.soc_hz)
                self.assertIsNone(gpu.voltage_soc_v)


class TestAPackagePowerThatCantBe(unittest.TestCase):

    @staticmethod
    def _ppt(dump):
        return [s.value for s in shared_snapshot(EQUIPOS / dump).sensors
                if s.chip == "amdgpu" and s.chip_label == "PPT" and s.kind is SensorKind.POWER
                and s.label == _("sensor.package.ppt")]

    def test_the_9950x3d_s_isnt_shown_and_is_said(self):
        # Its table has 87 where the kernel expects milliwatts, and its rails
        # add up to 71 W.
        self.assertEqual(self._ppt("ryzen9-9950x3d"), [])
        self.assertTrue(integrated("ryzen9-9950x3d").package_power_unbelievable)

    @staticmethod
    def _valid(package, *rails):
        raw = bytearray(table("2.1"))
        struct.pack_into("<4H", raw, 40, package, *rails)
        return gpumetrics.parse(bytes(raw)).package_power_valid

    def test_by_its_field_and_never_by_a_low_figure(self):
        unfilled = 0xFFFF
        # At rest: 0.1 W of 0.09 is a tenth of a watt, and shown.
        self.assertIs(self._valid(100, unfilled, 30, 60), True)
        self.assertIs(self._valid(11527, unfilled, 1056, 11199), True)
        # In watts, with much load and with almost none.
        self.assertIs(self._valid(87, unfilled, 17171, 54157), False)
        self.assertIs(self._valid(5, unfilled, 1500, 3200), False)
        self.assertIs(self._valid(0, unfilled, 1500, 3200), False)
        # Nothing to tell it by.
        self.assertIsNone(self._valid(87, unfilled, unfilled, unfilled))
        self.assertIsNone(self._valid(87, 0, 0, 0))
        self.assertIsNone(self._valid(unfilled, unfilled, 1500, 3200))
        self.assertIsNone(gpumetrics.parse(table("2.2", independent=0)).package_power_valid)

    def test_the_others_keep_theirs(self):
        # On the 8745HS the rails add up to more than the whole: 12.3 W of
        # 11.5, being averages.
        for dump in ("ryzen9-7900", "ryzen7-8745hs", "ryzen7-8700g", "ryzen7-5825u", "ryzen-ai9-hx370"):
            with self.subTest(dump):
                self.assertTrue(self._ppt(dump))
                self.assertFalse(integrated(dump).package_power_unbelievable)


class TestEveryVersion(unittest.TestCase):

    def test_what_is_read_is_what_this_list_says(self):
        self.assertEqual({f"{a}.{b}" for a, b in gpumetrics.VERSIONS}, READ)
        self.assertEqual(READ & set(NOT_READ), set())

    def test_no_dump_has_one_nobody_decided_on_or_that_could_be_read(self):
        # With a dump to check it against, there is no reason left not to.
        for dump, _folder, raw in tables():
            with self.subTest(dump):
                self.assertIn(gpumetrics.version_of(raw), READ)

    def test_an_apu_s_tables_are_where_we_think(self):
        """What each 2.x says of the time since boot and of its temperature,
        against the system's own: a field out of place wouldn't match."""
        seen = set()
        for dump, folder, raw in tables():
            if not (version := gpumetrics.version_of(raw)).startswith("2."):
                continue
            seen.add(version)
            with self.subTest(dump):
                since_boot = struct.unpack_from("<Q", raw, 32)[0] / 1e9
                uptime = float(pathlib.Path(EQUIPOS / dump / "proc" / "uptime").read_text().split()[0])
                self.assertAlmostEqual(since_boot, uptime, delta=2)
                degrees = struct.unpack_from("<H", raw, 4)[0] / 100
                read = int(next(folder.glob("hwmon/hwmon*/temp1_input")).read_text()) / 1000
                self.assertAlmostEqual(degrees, read, delta=2)
        self.assertEqual(seen, {"2.1", "2.2", "2.4"})


if __name__ == "__main__":
    unittest.main()
