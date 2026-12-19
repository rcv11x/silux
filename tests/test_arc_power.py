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


def _snapshots(energies, asleep=(), suspended_before=None, late_before=None, files=None):
    """The Arc's dump sampled once per energy reading, an interval apart,
    with its counter at each of `energies` (microjoules), and the card
    suspended on the samples whose index is in `asleep`. `suspended_before`:
    the machine suspended 8 h before that sample (its boot clock goes on,
    the monotonic one doesn't); `late_before`: that sample 5 s late;
    `files`: hwmon files written first."""
    from silux.collector import Collector
    from tests.interval import fake_clock

    shots = []
    with _herramienta().mounted(EQUIPOS / ARC) as root, fake_clock() as clock:
        counter = root / HWMON / "energy1_input"
        status = root / HWMON / ".." / ".." / "power" / "runtime_status"
        status.parent.mkdir(exist_ok=True)
        for name, value in (files or {}).items():
            (root / HWMON / name).write_text(f"{value}\n")
        collector = Collector()
        try:
            for n, microjoules in enumerate(energies):
                status.write_text("suspended\n" if n in asleep else "active\n")
                counter.write_text(f"{microjoules}\n")
                if n:
                    clock.advance(collector.interval_s + (5 if n == late_before else 0))
                    if n == suspended_before:
                        clock.suspend(8 * 3600)
                shots.append(collector.snapshot())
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

    def test_a_jump_no_card_draws_is_not_shown(self):
        # i915 takes a counter reset for a wrap: some 2³² units at once.
        start = 144_983_269_836
        _first, jumped, after = _snapshots([start, start + 2**32 * 61,
                                            start + 2**32 * 61 + SPENT_UJ])
        self.assertIsNone(_arc(jumped).power_w)
        self.assertEqual(_arc(after).power_w, 44.5)

    def test_after_a_sleep_the_first_sample_is_not_the_sleep_s_mean(self):
        # 30 J a second over the two intervals around the sleep would read as
        # 30 W «now»; the card is just waking.
        start = 144_983_269_836
        shots = _snapshots([start, start + 30_000_000, start + 60_000_000,
                            start + 60_000_000 + SPENT_UJ], asleep={1})
        self.assertIsNone(_arc(shots[1]).power_w)
        self.assertIsNone(_arc(shots[2]).power_w)
        self.assertEqual(_arc(shots[3]).power_w, 44.5)

    def test_the_machine_suspended_between_two_samples(self):
        # Its counter reset on resuming and taken by i915 for a wrap: a jump
        # that, with the monotonic clock stopped meanwhile, read as one
        # second's. Under twice the limit here, to be sure it is the
        # suspension that drops it.
        start = 144_983_269_836
        shots = _snapshots([start, start + SPENT_UJ, start + 300_000_000,
                            start + 300_000_000 + SPENT_UJ], suspended_before=2)
        self.assertEqual([_arc(s).power_w for s in shots[1:]], [44.5, None, 44.5])

    def test_a_sample_held_up_is_dropped(self):
        start = 144_983_269_836
        shots = _snapshots([start, start + SPENT_UJ, start + 6 * 300_000_000,
                            start + 6 * 300_000_000 + SPENT_UJ], late_before=2)
        self.assertEqual([_arc(s).power_w for s in shots[1:]], [44.5, None, 44.5])

    def test_with_pl1_off_its_default_limit_checks(self):
        # power1_max reads 0 with PL1 turned off: its rated one is the bound.
        start = 144_983_269_836
        off = {"power1_max": 0, "power1_rated_max": 200_000_000}
        shots = _snapshots([start, start + 500_000_000, start + 500_000_000 + SPENT_UJ],
                           files=off)
        self.assertEqual([_arc(s).power_w for s in shots[1:]], [None, 44.5])

    def test_with_no_limit_at_all_a_wrap_s_jump(self):
        # Neither limit: a jump of 2³² µJ or more in one interval is dropped.
        start = 144_983_269_836
        none = {"power1_max": 0, "power1_rated_max": 0}
        shots = _snapshots([start, start + SPENT_UJ, start + SPENT_UJ + 262_144_000_000,
                            start + 2 * SPENT_UJ + 262_144_000_000], files=none)
        self.assertEqual([_arc(s).power_w for s in shots[1:]], [44.5, None, 44.5])

    def test_with_no_limit_a_long_real_sample_counts(self):
        # A 10 s interval, a sample 20 s after the last, at 225 W: 4.5 kJ,
        # over 2³² µJ, and no wrap.
        from unittest import mock

        from tests.interval import fake_clock

        state = drm.GpuState()
        device = pathlib.Path("/nonexistent/card1")
        with fake_clock() as clock, \
                mock.patch.object(drm, "_hwmon", return_value="/nonexistent/hwmon3"):
            reads = {"hwmon3/energy1_input": 144_983_269_836}
            self.assertIsNone(state._energy_power(device, reads, None, 10.0))
            clock.advance(20)
            reads = {"hwmon3/energy1_input": 144_983_269_836 + 225 * 20 * 1_000_000}
            self.assertEqual(state._energy_power(device, reads, None, 10.0), 225.0)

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


class TestWhatItCounts(unittest.TestCase):
    """i915's counter is the GPU package's, xe's the whole card's: the same
    figure counts different things, and its tooltip says which."""

    def test_by_driver(self):
        from silux import render
        from silux.model import Gpu

        cases = (("i915", False, 44.5, _("gpu.tip.power.i915")),
                 ("xe", False, 44.5, _("gpu.tip.power.xe")),
                 ("i915", True, 9.0, ""),           # an integrated one: the processor's plane
                 ("i915", False, None, ""),         # no figure, nothing to explain
                 ("amdgpu", False, 200.0, ""))
        for driver, integrated, watts, tip in cases:
            with self.subTest(driver=driver, integrated=integrated, watts=watts):
                gpu = Gpu(name="GPU", vendor="Intel", driver=driver,
                          integrated=integrated, power_w=watts)
                self.assertEqual(render.gpu_power_tip(gpu), tip)

    def test_on_the_arc_s_page(self):
        from tests import geometry, pantalla, qt

        snapshot = _snapshots([144_983_269_836, 144_983_269_836 + SPENT_UJ])[1]
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Gráficos")
            geometry.settle(qt.app())
            section = window.graphics_page._sections[0]
            self.assertEqual(section.tile_power.toolTip(), _("gpu.tip.power.i915"))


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

    def test_a_limit_turned_off_is_no_limit_of_zero_watts(self):
        # «0 means disabled» (the i915 and xe hwmon ABI): «0.0 W» was shown.
        from silux import render
        from silux.model import Gpu

        for driver in ("i915", "xe"):
            with self.subTest(driver=driver):
                caps = drm._caps(self._hwmon({"power1_max": 0, "power1_rated_max": 0}),
                                 None, driver)
                self.assertIsNone(caps["power_cap_w"])
                gpu = Gpu(name="Arc", vendor="Intel", driver=driver,
                          power_cap_w=caps["power_cap_w"])
                self.assertNotIn("0.0", render.gpu_factory_power_limit(gpu) or "")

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
