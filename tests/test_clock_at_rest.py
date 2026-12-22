"""An idle thread's clock is the kernel's fill-in, not a measurement.

On x86, for a thread idle for over 20 ms, `cpuinfo_avg_freq` and
`scaling_cur_freq` give `policy->cur`: amd-pstate-epp's policy minimum, or
active intel_pstate's processor minimum. Shown as a clock, a Ryzen's idle
threads all read 1755.4 MHz, and that was their minimum in Sensors and
pulled the average down.
"""

import unittest

from silux.i18n import _
from silux.providers import derived, sysfs_cpu
from silux.providers.base import Draft
from tests.arbol import arbol
from tests.test_equipos import EQUIPOS, foto

CPU = "/sys/devices/system/cpu"

# A Ryzen 7 5800X3D with amd-pstate-epp, as its cpufreq read: three busy
# threads, and the fourth idle at the policy's minimum, to the kHz.
RYZEN = {0: 4451270, 1: 4447299, 2: 4449781, 3: 1755355}
RYZEN_FLOOR = 1755355


def _ryzen_files(scaling_min_freq: int = RYZEN_FLOOR) -> dict:
    files = {f"{CPU}/online": "0-3\n", f"{CPU}/possible": "0-3\n"}
    for cpu, khz in RYZEN.items():
        base = f"{CPU}/cpu{cpu}"
        files |= {
            f"{base}/topology/core_id": f"{cpu}\n",
            f"{base}/topology/physical_package_id": "0\n",
            f"{base}/topology/die_id": "0\n",
            f"{base}/topology/thread_siblings_list": f"{cpu}\n",
            f"{base}/topology/core_cpus_list": f"{cpu}\n",
            f"{base}/cpufreq/scaling_driver": "amd-pstate-epp\n",
            f"{base}/cpufreq/cpuinfo_avg_freq": f"{khz}\n",
            f"{base}/cpufreq/scaling_cur_freq": f"{khz}\n",
            f"{base}/cpufreq/scaling_min_freq": f"{scaling_min_freq}\n",
            f"{base}/cpufreq/cpuinfo_min_freq": "575976\n",
            f"{base}/cpufreq/scaling_max_freq": "4552952\n",
            f"{base}/cpufreq/cpuinfo_max_freq": "4552952\n",
        }
    return files


def _collect(clocks=None) -> Draft:
    """A sample; `clocks`, the provider that took the ones before."""
    draft = Draft()
    sysfs_cpu.SysfsTopology().collect(draft)
    (clocks or sysfs_cpu.SysfsClocks()).collect(draft)
    return draft


class TestAnAmdPstateEppThread(unittest.TestCase):

    def test_at_the_policys_floor_it_is_at_rest(self):
        with arbol(_ryzen_files()):
            draft = _collect()
        self.assertTrue(draft.logical[3]["clock_at_rest"])
        self.assertIsNone(draft.logical[3]["freq_hz"])
        for cpu in (0, 1, 2):
            with self.subTest(cpu=cpu):
                self.assertFalse(draft.logical[cpu]["clock_at_rest"])
                self.assertEqual(draft.logical[cpu]["freq_hz"], RYZEN[cpu] * 1000)

    def test_the_mean_is_of_the_working_threads(self):
        with arbol(_ryzen_files()):
            clocks = _collect().freeze().cpu.types[0].clocks
        self.assertEqual(clocks.current_hz, int(sum(RYZEN[c] for c in (0, 1, 2)) / 3 * 1000))
        self.assertFalse(clocks.at_rest)

    def test_its_sensor_says_at_rest(self):
        with arbol(_ryzen_files()):
            draft = _collect()
        sensors = {s.key: s for s in derived.DerivedSensors._clocks(draft, "CPU")}
        self.assertTrue(sensors["clock/cpu3"].at_rest)
        self.assertFalse(sensors["clock/cpu0"].at_rest)
        self.assertAlmostEqual(sensors["clock/cpu0"].value, 4451.3)

    def test_another_floor_is_a_measurement(self):
        # A power profile that lowers the policy's floor: 1755355 is then
        # what the thread measured.
        with arbol(_ryzen_files(scaling_min_freq=575976)):
            draft = _collect()
        self.assertFalse(draft.logical[3]["clock_at_rest"])
        self.assertEqual(draft.logical[3]["freq_hz"], 1755355000)

    def test_a_passive_driver_keeps_its_figure(self):
        # amd-pstate passive (and acpi-cpufreq) leave the last request there,
        # which has no fixed value.
        files = {path: ("amd-pstate\n" if path.endswith("scaling_driver") else text)
                 for path, text in _ryzen_files().items()}
        with arbol(files):
            draft = _collect()
        self.assertFalse(draft.logical[3]["clock_at_rest"])

    def test_all_at_rest_has_no_mean_and_says_so(self):
        files = _ryzen_files()
        for cpu in RYZEN:
            for name in ("cpuinfo_avg_freq", "scaling_cur_freq"):
                files[f"{CPU}/cpu{cpu}/cpufreq/{name}"] = f"{RYZEN_FLOOR}\n"
        with arbol(files):
            clocks = _collect().freeze().cpu.types[0].clocks
        self.assertIsNone(clocks.current_hz)
        self.assertTrue(clocks.at_rest)


class TestAnActiveIntelPstateThread(unittest.TestCase):
    """An i7-12700 with intel_pstate: its first thread idle at the
    processor's minimum, 800000 kHz. The dump has that minimum for the first
    thread only, so the others can't be told and keep their figure."""

    @classmethod
    def setUpClass(cls):
        cls.snapshot = foto(EQUIPOS / "i7-12700")[0]

    def test_its_first_thread_is_at_rest(self):
        first = self.snapshot.cpu.logical[0]
        self.assertTrue(first.clock_at_rest)
        self.assertIsNone(first.freq_hz)

    def test_a_working_thread_keeps_its_clock(self):
        working = [cpu for cpu in self.snapshot.cpu.logical if cpu.freq_hz
                   and cpu.freq_hz != 800_000_000]
        self.assertTrue(working)
        self.assertFalse(any(cpu.clock_at_rest for cpu in working))


class TestOnTheSensorsPage(unittest.TestCase):
    """Over a series: the fourth thread rests, works at 4.4 GHz, rests,
    works at 4.3 GHz and rests again. Its row keeps the last clock measured
    (`test_last_measured_clock`), and its minimum and maximum are of what it
    measured."""

    def test_the_rests_stay_out_of_the_extremes(self):
        from silux.settings import Preferences
        from silux.tracking import Tracker
        from silux.ui import theme
        from silux.ui.pages.monitor import MonitorPage
        from tests import qt

        app = qt.app()
        page = MonitorPage(theme.palette_for(app, "dark"), Preferences().normalized(),
                           Tracker())
        self.addCleanup(page.deleteLater)
        clocks = sysfs_cpu.SysfsClocks()
        for khz in (RYZEN_FLOOR, 4400000, RYZEN_FLOOR, 4300000, RYZEN_FLOOR):
            files = _ryzen_files()
            for name in ("cpuinfo_avg_freq", "scaling_cur_freq"):
                files[f"{CPU}/cpu3/cpufreq/{name}"] = f"{khz}\n"
            with arbol(files):
                draft = _collect(clocks)
            draft.sensors.extend(derived.DerivedSensors._clocks(draft, "CPU"))
            page.apply(draft.freeze())
        row = page.tree._rows["clock/cpu3"]
        self.assertEqual(row.text(1), "4300 MHz")
        self.assertEqual((row.text(2), row.text(3)), ("4300", "4400"))


class TestInTheCoreGrid(unittest.TestCase):
    """A ThinkPad 11e's first thread said «at rest · 26 %»: the clock is the
    instant's and the usage the interval's, both true and side by side a
    contradiction. A thread at rest says only that; its usage goes in the
    cell's tooltip."""

    @classmethod
    def setUpClass(cls):
        from collections import defaultdict, deque

        from silux.ui.pages.cpulive import core_cells
        from tests import qt
        from tests.test_equipos import shared_snapshot

        qt.app()
        cls.snapshot = shared_snapshot(EQUIPOS / "m3-8100y")
        cls.first = cls.snapshot.cpu.logical[0]
        cls.cells = core_cells(cls.snapshot, defaultdict(deque))

    def test_its_cell_has_no_usage_bar(self):
        self.assertTrue(self.first.clock_at_rest)
        self.assertIsNotNone(self.first.usage_percent)
        self.assertIsNone(self.cells[0]["usage"])
        # It worked in the dump's first reading and rests in the second: that
        # clock stays, in grey, with what it is on hover.
        self.assertEqual(self.cells[0]["detail_short"], "1.40 GHz")
        self.assertTrue(self.cells[0]["resting"])
        self.assertIn(_("cpu.clock.at_rest.last"), self.cells[0]["tooltip"])

    def test_its_usage_is_in_the_tooltip(self):
        from silux import render
        self.assertIn(render.percent(self.first.usage_percent), self.cells[0]["tooltip"])

    def test_a_working_thread_keeps_its_bar_and_says_what_its_fill_is(self):
        # Its tooltip says how busy it was and that the fill is that (the
        # author's review of the cores' colours), not the at-rest one.
        from silux import render
        working = [i for i, cpu in enumerate(self.snapshot.cpu.logical) if not cpu.clock_at_rest]
        self.assertTrue(working)
        logical = self.snapshot.cpu.logical[working[0]]
        self.assertEqual(self.cells[working[0]]["usage"], logical.usage_percent)
        self.assertEqual(self.cells[working[0]]["tooltip"], _("cpu.thread.busy.tip").format(
            usage=render.percent(logical.usage_percent)))

    def _grid(self):
        from silux.ui import theme
        from silux.ui.corematrix import CoreMatrix

        grid = CoreMatrix(theme.DARK)
        grid.resize(600, 200)
        grid.set_cores(self.cells)
        return grid

    def test_the_grid_shows_the_tooltip_over_that_cell(self):
        grid = self._grid()
        self.assertEqual(grid.tooltip_at(grid.cell_rect(0).center().toPoint()),
                         self.cells[0]["tooltip"])
        # The next one, its own.
        self.assertEqual(grid.tooltip_at(grid.cell_rect(1).center().toPoint()),
                         self.cells[1].get("tooltip"))

    def test_the_report_line_says_only_at_rest(self):
        line = self._grid().report_lines()[0]
        self.assertTrue(line.startswith("- CPU 0: — en reposo"), line)
        self.assertNotIn("%", line)


class TestAPassiveDriverUnderAFixedGovernor(unittest.TestCase):
    """A passive driver keeps the last request in `policy->cur`, and the
    performance governor always asks for the policy's maximum
    (cpufreq_performance.c; amd-pstate's `amd_pstate_update_freq` leaves the
    request there; Linux 7.3). A Ryzen 3 3100 with its base set to 4.08 GHz
    in the BIOS, amd-pstate passive and that governor (December 2026):
    an idle thread read 4.57 GHz, the kernel's maximum from that base,
    which it never runs at. Its dump's second reading has it, thread 6, in
    `scaling_cur_freq`; it was made by a Silux that read only that one.
    `cpuinfo_avg_freq`, read first now, comes from the same
    `arch_freq_get_on_cpu` (cpufreq.c), so it gave the same: copied there."""

    DUMP = "ryzen3-3100-idle"
    POLICY = "sys/devices/system/cpu/cpufreq/policy6"

    def test_its_idle_thread_is_at_rest(self):
        import json

        from silux.collector import Collector
        from tests.interval import fake_clock, next_snapshot
        from tests.test_volcar_equipo import _herramienta

        second = json.loads((EQUIPOS / self.DUMP / "grabado.json").read_text())[
            "segunda_lectura"][f"/{self.POLICY}/scaling_cur_freq"]
        with (_herramienta().mounted(EQUIPOS / self.DUMP) as root, fake_clock() as clock):
            collector = Collector()
            try:
                collector.snapshot()
                (root / self.POLICY / "cpuinfo_avg_freq").write_text(second)
                snapshot = next_snapshot(collector, clock)
            finally:
                collector.close()
        threads = {cpu.index: cpu for cpu in snapshot.cpu.logical}
        self.assertTrue(threads[6].clock_at_rest)
        self.assertIsNone(threads[6].freq_hz)
        for index in (0, 1, 2, 3, 4, 5, 7):
            with self.subTest(thread=index):
                self.assertFalse(threads[index].clock_at_rest)
                self.assertLess(threads[index].freq_hz, 4_200_000_000)


if __name__ == "__main__":
    unittest.main()
