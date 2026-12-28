"""An idle thread shows the last clock measured on it, in grey, everywhere.

Its reading went from «4450 MHz» to «— en reposo» and back, wider than any
clock: the first thread to rest widened Sensors' column and everything after
it moved. Now it keeps the figure it had, greyed, and says on hover that it
is the last one measured: never a 0, never counted in the minimum, maximum
or mean, and never where a program would take it for a reading of now (the
JSON, `--get`, the CSV, the report).
"""

import csv
import dataclasses
import io
import math
import os
import pathlib
import re
import tempfile
import unittest
from unittest import mock

from silux import cli, i18n, model, registro, render
from silux.i18n import _
from silux.model import SensorKind
from silux.providers import derived, sysfs_cpu
from silux.providers.base import Draft
from silux.settings import Preferences
from silux.tracking import Tracker
from tests.arbol import arbol
from tests.test_clock_at_rest import CPU, RYZEN_FLOOR, _ryzen_files
from tests.test_equipos import EQUIPOS, shared_snapshot
from tools.dump_fingerprint import without_clock

PLAIN = cli.Style(enabled=False)
REST = RYZEN_FLOOR


class Machine:
    """The Ryzen of `test_clock_at_rest`, read sample after sample by the
    same providers, as the collector keeps them."""

    def __init__(self):
        self.topology, self.clocks = sysfs_cpu.SysfsTopology(), sysfs_cpu.SysfsClocks()

    def sample(self, *khz, gone=(), changes=None):
        """A snapshot with each thread at `khz`; `gone`, switched off."""
        files = _ryzen_files()
        for cpu, value in enumerate(khz):
            for name in ("cpuinfo_avg_freq", "scaling_cur_freq"):
                files[f"{CPU}/cpu{cpu}/cpufreq/{name}"] = f"{value}\n"
        files |= changes or {}
        files = {path: text for path, text in files.items()
                 if not any(f"/cpu{cpu}/cpufreq/" in path for cpu in gone)}
        with arbol(files):
            draft = Draft()
            self.topology.collect(draft)
            self.clocks.collect(draft)
        draft.sensors.extend(derived.DerivedSensors._clocks(draft, "CPU"))
        return draft.freeze()


BUSY = 4400000


class TestTheLastOneMeasured(unittest.TestCase):

    def test_the_first_reading_has_none(self):
        thread = Machine().sample(BUSY, BUSY, BUSY, REST).cpu.logical[3]
        self.assertTrue(thread.clock_at_rest)
        self.assertIsNone(thread.last_clock_hz)

    def test_its_own_while_the_others_work(self):
        machine = Machine()
        machine.sample(BUSY, BUSY, BUSY, 4312345)
        for _again in range(3):
            logical = machine.sample(4500000, 4500000, 4500000, REST).cpu.logical
            self.assertIsNone(logical[3].freq_hz)
            self.assertEqual(logical[3].last_clock_hz, 4312345000)
            # A working thread's clock is the one it has.
            self.assertIsNone(logical[0].last_clock_hz)

    def test_a_thread_whose_twin_works(self):
        # Threads 2 and 3 of one core: each has its own sample in the kernel.
        twins = {f"{CPU}/cpu{cpu}/topology/{name}": "2-3\n"
                 for cpu in (2, 3) for name in ("thread_siblings_list", "core_cpus_list")}
        twins[f"{CPU}/cpu3/topology/core_id"] = "2\n"
        machine = Machine()
        machine.sample(BUSY, BUSY, 4100000, 4000000, changes=twins)
        logical = machine.sample(BUSY, BUSY, 4550000, REST, changes=twins).cpu.logical
        self.assertEqual(logical[2].freq_hz, 4550000000)
        self.assertEqual(logical[3].last_clock_hz, 4000000000)

    def test_the_whole_processor_keeps_its_last_mean(self):
        machine = Machine()
        machine.sample(4000000, 4200000, REST, REST)
        clocks = machine.sample(REST, REST, REST, REST).cpu.types[0].clocks
        self.assertTrue(clocks.at_rest)
        self.assertIsNone(clocks.current_hz)
        self.assertEqual(clocks.last_hz, 4100000000)
        self.assertIsNone(machine.sample(BUSY, REST, REST, REST).cpu.types[0].clocks.last_hz)

    def test_a_core_switched_off_comes_back_without_it(self):
        machine = Machine()
        machine.sample(BUSY, BUSY, BUSY, BUSY)
        off = machine.sample(BUSY, BUSY, BUSY, BUSY, gone=(3,))
        self.assertNotIn("clock/cpu3", {s.key for s in off.sensors})
        self.assertFalse(off.cpu.logical[3].clock_at_rest)
        self.assertIsNone(machine.sample(BUSY, BUSY, BUSY, REST).cpu.logical[3].last_clock_hz)

    def test_a_hybrid_each_kind_of_core_its_own(self):
        """A 225H, whose dump has its two LP E-cores at rest from the first
        reading: no last clock for them, whatever the others run at."""
        snapshot = shared_snapshot(EQUIPOS / "core-ultra5-225h")
        resting = [t for t in snapshot.cpu.types if t.clocks.at_rest]
        self.assertTrue(resting)
        self.assertTrue(all(t.clocks.last_hz is None for t in resting))
        self.assertTrue(any(t.clocks.current_hz for t in snapshot.cpu.types))

    def test_no_driver_nor_a_virtual_machine_has_any(self):
        for name in ("qemu-kvm", "celeron-560"):
            for logical in shared_snapshot(EQUIPOS / name).cpu.logical:
                self.assertFalse(logical.clock_at_rest, name)
                self.assertIsNone(logical.last_clock_hz, name)


def _resting():
    """Thread 3 at rest, last seen at 4312 MHz."""
    machine = Machine()
    machine.sample(BUSY, BUSY, BUSY, 4312345)
    return machine.sample(BUSY, BUSY, BUSY, REST)


class TestWhereAProgramReads(unittest.TestCase):
    """An old figure never passes for one of now."""

    def test_the_json_is_as_it_was(self):
        data = model.to_jsonable(_resting())
        thread = data["cpu"]["logical"][3]
        self.assertEqual((thread["freq_hz"], thread["clock_at_rest"]), (None, True))
        sensor = next(s for s in data["sensors"] if s["key"] == "clock/cpu3")
        self.assertEqual((sensor["value"], sensor["at_rest"]), (0.0, True))
        # Without the clocks of the moment: a run's `monotonic_ns` can hold
        # any four figures.
        self.assertNotIn("4312", str(without_clock(data)))
        for names in (thread, sensor, data["cpu"]["types"][0]["clocks"]):
            self.assertFalse([name for name in names if name.startswith("last")])

    def test_get_gives_nothing(self):
        path = "cpu.logical.3."
        self.assertEqual(cli.got(_resting(), [f"{path}freq_hz", f"{path}clock_at_rest"], False),
                         (["", "true"], ""))
        self.assertEqual(cli.got(_resting(), [f"{path}last_clock_hz"], False)[0], [])

    def test_the_csv_leaves_the_cell_empty(self):
        snapshot = _resting()
        with tempfile.TemporaryDirectory() as folder:
            log = registro.SensorLog(pathlib.Path(folder) / "log.csv")
            log.open(snapshot)
            log.write(snapshot)
            log.close()
            header, row = csv.reader(io.StringIO(log.path.read_text(encoding="utf-8")))
        column = next(n for n, name in enumerate(header) if "CPU 3" in name)
        self.assertEqual(row[column], "")

    def test_the_report_is_a_photo(self):
        """It says the thread rests, and not a figure of before."""
        from silux.ui import full_report
        from tests import qt
        qt.app()
        report = full_report.build(_resting(), sections=["cpu", "sensors", "home"])
        self.assertIn("- CPU 3: — en reposo", report)
        self.assertIn("- CPU 3 · — en reposo", report)
        self.assertNotIn("4312", report)
        self.assertNotIn("4.31 GHz", report)

    def test_the_report_of_a_processor_all_at_rest(self):
        from silux.ui import full_report
        from tests import qt
        qt.app()
        machine = Machine()
        machine.sample(4310000, 4310000, 4310000, 4310000)
        report = full_report.build(machine.sample(REST, REST, REST, REST),
                                   sections=["cpu", "home"])
        self.assertIn(f"- {_('cpu.clock.current')}: — en reposo ({_('cpu.clock.at_rest.why')})",
                      report)
        self.assertNotIn("4.31 GHz", report)


class TestTheTracker(unittest.TestCase):

    def test_the_rest_counts_for_nothing_and_the_curve_goes_on(self):
        machine, tracker = Machine(), Tracker()
        # At rest before anything is measured: nothing to keep.
        for khz in (REST, 4400000, REST, REST, 4300000, REST):
            tracker.update_sensors(machine.sample(BUSY, BUSY, BUSY, khz).sensors)
        kept = tracker.get("clock/cpu3")
        self.assertEqual((kept.minimum, kept.maximum, kept.average, kept.samples),
                         (4300, 4400, 4350, 2))
        self.assertEqual(list(kept.history), [4400, 4400, 4400, 4300, 4300])
        self.assertEqual(list(kept.rested), [False, True, True, False, True])

    def test_an_hour_of_rest_holds_the_last_one(self):
        machine, tracker = Machine(), Tracker()
        tracker.update_sensors(machine.sample(BUSY, BUSY, BUSY, 4400000).sensors)
        resting = machine.sample(BUSY, BUSY, BUSY, REST).sensors
        for _second in range(200):
            tracker.update_sensors(resting)
        kept = tracker.get("clock/cpu3")
        self.assertEqual((set(kept.history), set(kept.rested)), ({4400}, {True}))
        self.assertEqual(len(kept.rested), len(kept.history))
        self.assertEqual((kept.samples, kept.last), (1, 4400))


class OnAPage(unittest.TestCase):

    def setUp(self):
        from silux.ui import theme
        from tests import qt
        self.app = qt.app()
        self.palette = theme.palette_for(self.app, "dark")
        self.addCleanup(theme.apply, self.app, "dark", "normal")

    def sensors_page(self, **prefs):
        from silux.ui.pages.monitor import MonitorPage
        from tests import qt
        page = MonitorPage(self.palette, Preferences(**prefs).normalized(), Tracker())
        self.addCleanup(qt.close_and_delete, page)
        return page


class TestSensors(OnAPage):

    def test_the_figure_stays_greyed_and_says_so(self):
        page, machine = self.sensors_page(), Machine()
        page.apply(machine.sample(BUSY, BUSY, BUSY, 4312345))
        row = page.tree._rows["clock/cpu3"]
        ink = row.foreground(1).color()
        self.assertEqual(row.text(1), "4312 MHz")
        self.assertNotIn(_("cpu.clock.at_rest.last"), row.toolTip(1))
        page.apply(machine.sample(BUSY, BUSY, BUSY, REST))
        self.assertEqual(row.text(1), "4312 MHz")
        self.assertEqual(row.foreground(1).color(), self.palette.q("muted"))
        self.assertIn(_("cpu.clock.at_rest.last"), row.toolTip(1))
        # Not by the colour alone.
        self.assertIn(_("cpu.clock.at_rest.last"),
                      row.data(1, page.tree.ACCESSIBLE_DESCRIPTION))
        # Awake again, as any other.
        page.apply(machine.sample(BUSY, BUSY, BUSY, 4400000))
        self.assertEqual((row.text(1), row.foreground(1).color()), ("4400 MHz", ink))
        self.assertNotIn(_("cpu.clock.at_rest.last"), row.toolTip(1))
        self.assertFalse(row.data(1, page.tree.ACCESSIBLE_DESCRIPTION))

    def test_none_measured_yet_is_a_dash_with_its_why(self):
        page = self.sensors_page()
        page.apply(Machine().sample(BUSY, BUSY, BUSY, REST))
        row = page.tree._rows["clock/cpu3"]
        self.assertEqual(row.text(1), "—")
        self.assertIn(_("cpu.clock.at_rest.never"), row.toolTip(1))

    def test_after_a_reset_the_figure_is_still_the_last_one(self):
        page, machine = self.sensors_page(), Machine()
        page.apply(machine.sample(BUSY, BUSY, BUSY, 4312345))
        page._reset_extremes()
        page.apply(machine.sample(BUSY, BUSY, BUSY, REST))
        row = page.tree._rows["clock/cpu3"]
        self.assertEqual([row.text(c) for c in range(1, 5)], ["4312 MHz", "—", "—", "—"])

    def test_a_resting_one_goes_last_when_sorted(self):
        """The grey figure isn't the highest clock of now."""
        page, machine = self.sensors_page(), Machine()
        page.apply(machine.sample(4000000, 4100000, 4200000, 4900000))
        page.apply(machine.sample(4000000, 4100000, 4200000, REST))
        page.tree._ordenar_por(1)
        clocks = page.tree._rows["clock/cpu3"].parent()
        self.assertEqual([clocks.child(n).text(1) for n in range(4)],
                         ["4200 MHz", "4100 MHz", "4000 MHz", "4900 MHz"])

    def test_the_columns_never_move(self):
        """Whatever the threads do, in both languages, with every density and
        letter, in a wide window and in the narrowest."""
        from silux.ui import theme
        from tests import qt
        self.addCleanup(i18n.set_language, i18n.current())
        steps = ((REST,) * 4, (800000, REST, REST, REST), (BUSY, 4550000, REST, 800000),
                 (REST,) * 4, (5250000, REST, 5700000, BUSY), (BUSY, REST, REST, REST))
        for language in ("es", "en"):
            i18n.set_language(language)
            for density in ("compact", "normal", "spacious"):
                for letter in ("normal", "máximo"):
                    theme.apply(self.app, "dark", density, letter)
                    for width in (860, 1500):
                        with self.subTest(language=language, density=density,
                                          letter=letter, width=width):
                            page, machine = self.sensors_page(density=density), Machine()
                            page.resize(width, 700)
                            page.show()
                            seen = set()
                            for step in steps:
                                page.apply(machine.sample(*step))
                                self.app.processEvents()
                                seen.add(tuple(page.tree.columnWidth(c) for c in range(6)))
                            self.assertEqual(len(seen), 1, seen)
                            qt.close_and_delete(page)

    def test_nor_with_what_the_other_sensors_say(self):
        """A 5800X3D with its graphics card's core going to rest, its fans
        starting and its network moving."""
        from tests.test_equipos import foto
        snapshot = foto(EQUIPOS / "5800x3d")[0]
        page = self.sensors_page()
        page.resize(1500, 900)
        page.show()

        def at(clock, fan, rate):
            changed = {SensorKind.CLOCK: clock, SensorKind.FAN: fan, SensorKind.NETWORK: rate}
            return dataclasses.replace(snapshot, sensors=tuple(
                dataclasses.replace(s, value=float(changed[s.kind]))
                if s.kind in changed and not s.at_rest else s for s in snapshot.sensors))

        seen = set()
        for clock, fan, rate in ((800, 900, 0.1), (0, 900, 0.1), (3100, 2400, 118000.5),
                                 (4450, 900, 12.0)):
            page.apply(at(clock, fan, rate))
            self.app.processEvents()
            seen.add(tuple(page.tree.columnWidth(c) for c in range(6)))
        self.assertEqual(len(seen), 1, seen)

    def test_nor_with_a_download_in_the_window_it_opens_with(self):
        """At 900×680 the columns stand close, and the first download pushed
        them."""
        for name in ("5800x3d", "i5-10400", "core-ultra5-225h"):
            self._download(name, (900, 680), 1000)

    def test_nor_with_one_at_ten_gigabits(self):
        """A figure more than any other link's, in a wide window too."""
        for size in ((900, 680), (1600, 900)):
            self._download("i5-10400", size, 10_000)

    def _download(self, name, size, speed_mbps):
        from silux.ui.app import MainWindow
        from tests import qt
        from tests.test_equipos import foto
        snapshot = foto(EQUIPOS / name)[0]
        snapshot = dataclasses.replace(snapshot, network=tuple(
            dataclasses.replace(i, speed_mbps=speed_mbps) for i in snapshot.network))

        def at(rate):
            return dataclasses.replace(snapshot, sensors=tuple(
                dataclasses.replace(s, value=rate) if s.kind is SensorKind.NETWORK else s
                for s in snapshot.sensors))

        with self.subTest(dump=name, size=size):
            window = MainWindow(Preferences(fluid_charts=False).normalized())
            self.addCleanup(qt.close_and_delete, window)
            window.resize(*size)
            window.show()
            window.select_section("Sensores")
            tree, seen = window.monitor_page.tree, set()
            # Up to what the link carries, but for the frames' own bytes.
            for rate in (0.1, 950.3, 11800.5, 118.0005 * speed_mbps, 0.1):
                for _again in range(2):
                    window._on_sample(at(rate))
                    self.app.processEvents()
                seen.add(tuple(tree.columnWidth(c) for c in range(5)))
            self.assertEqual(len(seen), 1, seen)
            self.assertEqual(tree.horizontalScrollBar().maximum(), 0)

    def test_nor_from_the_first_reading_to_the_second(self):
        """The rates (network, watts) come with the second reading, and the
        table is built again with them."""
        from silux.collector import Collector
        from tests.interval import fake_clock, next_snapshot
        from tests.test_volcar_equipo import _herramienta
        for name in ("5800x3d", "core-ultra5-225h", "i5-10400", "n100"):
            with self.subTest(dump=name):
                with _herramienta().mounted(EQUIPOS / name), fake_clock() as clock:
                    collector = Collector()
                    try:
                        snapshots = [next_snapshot(collector, clock) for _reading in range(3)]
                    finally:
                        collector.close()
                page = self.sensors_page()
                page.resize(1500, 900)
                page.show()
                seen = set()
                for snapshot in snapshots:
                    page.apply(snapshot)
                    self.app.processEvents()
                    seen.add(tuple(page.tree.columnWidth(c) for c in range(1, 5)))
                self.assertEqual(len(seen), 1, seen)

    @staticmethod
    def _painted(palette, series, rested):
        """A row's curve in a cell of 300 pixels, column by column: the
        colour of its most marked pixel, None where there is no line."""
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QPainter, QPixmap
        from silux.ui.sensortree import SparklineDelegate
        curves, ground = SparklineDelegate(palette), palette.q("surface")
        image = QPixmap(300, 30)
        image.fill(ground)
        painter = QPainter(image)
        curves.paint_row(painter, 0, series, curves.placing(QRect(0, 0, 300, 30), 1.0), rested)
        painter.end()
        picture = image.toImage()

        def far(one, other):
            return sum(abs(a - b) for a, b in zip(one.getRgb()[:3], other.getRgb()[:3]))
        found = []
        for x in range(300):
            marked = max((picture.pixelColor(x, y) for y in range(30)),
                         key=lambda colour: far(colour, ground))
            found.append(marked if far(marked, ground) > 30 else None)

        def like(one, other):
            """How much a pixel over the ground is of a colour, from 0 to 1,
            however thin the line left it."""
            one, other = ([a - b for a, b in zip(c.getRgb()[:3], ground.getRgb()[:3])]
                          for c in (one, other))
            return sum(a * b for a, b in zip(one, other)) / (
                math.hypot(*one) * math.hypot(*other))
        return found, like

    def test_the_curve_is_one_line_with_rests_in_between(self):
        """A processor with little to do rests every other second: broken at
        each rest, sixteen clocks were rows of loose dots nobody could read."""
        from silux.ui.sensortree import ROL_SERIE, ROLE_RESTED
        page, machine = self.sensors_page(), Machine()
        for n in range(140):
            page.apply(machine.sample(BUSY, BUSY, BUSY, REST if n % 2 else 4000000 + n * 1000))
        tree = page.tree
        row = tree._rows["clock/cpu3"]
        # At rest now: greyed, and its curve still there.
        self.assertEqual(row.foreground(1).color(), self.palette.q("muted"))
        series, rested = (row.data(tree.TREND_COLUMN, role) for role in (ROL_SERIE, ROLE_RESTED))
        self.assertEqual(series[-3:], (4136.0, 4138.0, 4138.0))
        self.assertEqual(rested[-3:], (True, False, True))
        found, _like = self._painted(self.palette, series, rested)
        self.assertEqual([x for x in range(12, 298) if found[x] is None], [])
        # A sensor that never rests carries nothing more.
        busy = tree._rows["clock/cpu0"]
        self.assertIsNone(busy.data(tree.TREND_COLUMN, ROLE_RESTED))

    def test_grey_where_it_rested_and_its_colour_where_it_worked(self):
        """In both themes and with every accent, told apart at a glance."""
        from silux.ui import theme
        work = [4000.0 + 40 * (n % 5) for n in range(20)]
        series = (*work, *[work[-1]] * 20, *work)
        rested = (*[False] * 20, *[True] * 20, *[False] * 20)
        for side in ("dark", "light"):
            for accent in theme.ACCENTS:
                palette = theme.palette_for(self.app, side, accent)
                grey, colour = palette.q("muted"), palette.q("accent")
                with self.subTest(theme=side, accent=accent):
                    found, like = self._painted(palette, series, rested)
                    self.assertNotIn(None, found[12:298])
                    # Away from where one ends and the other starts.
                    for x in (*range(20, 95), *range(215, 290)):
                        self.assertGreater(like(found[x], colour), like(found[x], grey), x)
                    for x in range(115, 195):
                        self.assertGreater(like(found[x], grey), like(found[x], colour), x)
                    # Resting now, the dot at the end is grey too.
                    found, like = self._painted(palette, series[:40], rested[:40])
                    self.assertGreater(like(found[297], grey), like(found[297], colour))

    def test_a_reset_takes_a_resting_ones_curve_with_the_rest(self):
        from silux.ui.sensortree import ROL_SERIE, ROLE_RESTED
        page, machine = self.sensors_page(), Machine()
        for khz in (4400000, 4300000, REST):
            page.apply(machine.sample(BUSY, BUSY, BUSY, khz))
        page._reset_extremes()
        page.apply(machine.sample(BUSY, BUSY, BUSY, REST))
        row = page.tree._rows["clock/cpu3"]
        self.assertFalse(row.data(page.tree.TREND_COLUMN, ROL_SERIE))
        self.assertIsNone(row.data(page.tree.TREND_COLUMN, ROLE_RESTED))


class TestTheFiguresOfTheTraffic(unittest.TestCase):
    """A tenth of a kB/s says nothing in «118000.5 kB/s», and took the room of
    a digit; what crossed the network and a card's memory are read whole, and
    their «.0» was never measured."""

    def test_as_written(self):
        for kind, value, said in (
                (SensorKind.NETWORK, 0.1, "0.1"), (SensorKind.NETWORK, 999.9, "999.9"),
                (SensorKind.NETWORK, 1000.0, "1000"), (SensorKind.NETWORK, 118000.5, "118000"),
                (SensorKind.BANDWIDTH, 48000.4, "48000"), (SensorKind.BANDWIDTH, 12.3, "12.3"),
                (SensorKind.DATA, 28.0, "28"), (SensorKind.DATA, 296387.0, "296387"),
                (SensorKind.MEMORY, 512.0, "512"),
                # Nothing else changes.
                (SensorKind.POWER, 1000.4, "1000.4"), (SensorKind.TEMPERATURE, 41.25, "41.2")):
            with self.subTest(kind=kind.value, value=value):
                self.assertEqual(render.sensor_value(value, kind), said)

    def test_the_same_in_the_window_the_terminal_and_the_report(self):
        from silux import report
        from silux.ui.pages.monitor import MonitorPage
        from silux.ui import theme
        from tests import qt
        app = qt.app()
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        sensor = next(s for s in snapshot.sensors
                      if s.kind is SensorKind.DATA and s.value >= 1000)
        said = f"{sensor.value:.0f} MB"
        page = MonitorPage(theme.palette_for(app, "dark"), Preferences().normalized(), Tracker())
        self.addCleanup(qt.close_and_delete, page)
        page.apply(snapshot)
        self.assertEqual(page.tree._rows[sensor.key].text(1), said)
        self.assertIn(f" {said}", cli.sensors_text(snapshot, PLAIN))
        self.assertIn(f"{sensor.label} {said}", report._sensors(snapshot))

    def test_a_faster_link_keeps_its_digits_room(self):
        fast = dataclasses.replace(shared_snapshot(EQUIPOS / "5800x3d").network[0],
                                   speed_mbps=10_000)
        self.assertEqual(render.network_widest(()), ("999999 kB/s", "999999"))
        self.assertEqual(render.network_widest((fast,)), ("1250000 kB/s", "1250000"))


class TestOnCpuAndHome(OnAPage):

    def section(self):
        from silux.ui.pages.cpulive import CpuLiveSection
        section = CpuLiveSection(self.palette, Preferences().normalized())
        self.addCleanup(section.deleteLater)
        return section

    def test_the_cell(self):
        section, machine = self.section(), Machine()
        section.apply(machine.sample(BUSY, BUSY, BUSY, REST))
        never = section.cores._cores[3]
        self.assertEqual(never["detail"], "—")
        self.assertIn(_("cpu.clock.at_rest.never"), never["tooltip"])
        section.apply(machine.sample(BUSY, BUSY, BUSY, 4312345))
        self.assertNotIn(_("cpu.clock.at_rest.last"), section.cores._cores[3].get("tooltip", ""))
        section.apply(machine.sample(BUSY, BUSY, BUSY, REST))
        cell = section.cores._cores[3]
        self.assertEqual((cell["detail"], cell["resting"]), ("4.31 GHz", True))
        self.assertTrue(cell["tooltip"].startswith(_("cpu.clock.at_rest.last")))

    def test_the_tile_with_the_whole_processor_at_rest(self):
        section, machine = self.section(), Machine()
        section.apply(machine.sample(4310000, 4310000, 4310000, 4310000))
        detail = section.tile_freq.detail.text()
        height = section.tile_freq.sizeHint()
        section.apply(machine.sample(REST, REST, REST, REST))
        tile = section.tile_freq
        self.assertEqual(tile.figure_text(), "4.31 GHz")
        self.assertEqual(tile.value.objectName(), "Muted")
        self.assertEqual(tile.toolTip(), _("cpu.clock.at_rest.last"))
        self.assertEqual((tile.detail.text(), tile.sizeHint()), (detail, height))
        section.apply(machine.sample(BUSY, REST, REST, REST))
        self.assertEqual((tile.value.objectName(), tile.toolTip()), ("TileValue", ""))

    def _at_rest(self):
        """The 5800X3D's snapshot with its processor all at rest after 4.31 GHz."""
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        kind = snapshot.cpu.types[0]
        clocks = dataclasses.replace(kind.clocks, current_hz=None, at_rest=True,
                                     last_hz=4_310_000_000)
        return dataclasses.replace(snapshot, cpu=dataclasses.replace(
            snapshot.cpu, types=(dataclasses.replace(kind, clocks=clocks),)))

    def test_the_clocks_row_and_home(self):
        from tests import pantalla
        with pantalla.Ventana(self._at_rest()) as window:
            home = window.home_page.cpu.nombre
            self.assertIn("4.31 GHz", home.text())
            clock = next(f for f in home._figures if f.kind == "clock")
            self.assertEqual(clock.colour, window.home_page._p.muted)
            self.assertIn(_("cpu.clock.at_rest.last"), home.toolTip())
            window.select_section("CPU")
            self.app.processEvents()
            grid = next(s.clocks for s in window.cpu_page._sections.values())
            label = grid.value_label(_("cpu.clock.current"))
            self.assertEqual((label.full_text(), label.property("resting")), ("4.31 GHz", True))
            self.assertIn(_("cpu.clock.at_rest.last"), label.toolTip())
            # Its multiplier stays with it: hidden, the rows under it moved.
            self.assertFalse(grid.value_label(_("cpu.clock.multiplier")).isHidden())


class TestAsTheCellsArePainted(OnAPage):
    """The grid is painted by hand: what it says is only in its pixels."""

    def colours(self, snapshot, width=600) -> list[set[str]]:
        """The colours each thread's cell is painted in."""
        from collections import defaultdict, deque

        from silux.ui.corematrix import CoreMatrix
        from silux.ui.pages.cpulive import core_cells
        grid = CoreMatrix(self.palette)
        self.addCleanup(grid.deleteLater)
        grid.resize(width, 200)
        grid.set_cores(core_cells(snapshot, defaultdict(deque)))
        image = grid.grab().toImage()
        found = []
        for index in range(len(snapshot.cpu.logical)):
            cell = grid.cell_rect(index).toRect().intersected(image.rect())
            found.append({image.pixelColor(x, y).name()
                          for x in range(cell.left(), cell.right())
                          for y in range(cell.top(), cell.bottom())})
        return found

    def hot(self, snapshot, degrees):
        """The same snapshot on a processor that gives each core's temperature."""
        return dataclasses.replace(snapshot, cpu=dataclasses.replace(
            snapshot.cpu, logical=tuple(dataclasses.replace(c, temp_c=degrees)
                                        for c in snapshot.cpu.logical)))

    def test_the_old_figure_in_grey_and_the_temperature_in_ink(self):
        from silux.ui.corematrix import CoreMatrix
        machine = Machine()
        machine.sample(4310000, 4310000, 4310000, 4310000)
        snapshot = machine.sample(4310000, 4310000, 4310000, REST)
        grid = CoreMatrix(self.palette)
        self.addCleanup(grid.deleteLater)
        grey, ink = grid._resting_ink().name(), self.palette.q("ink").name()
        cells = self.colours(snapshot)
        self.assertIn(ink, cells[0])
        self.assertNotIn(grey, cells[0])
        self.assertIn(grey, cells[3])
        self.assertNotIn(ink, cells[3])
        # Its temperature is of now.
        self.assertLessEqual({grey, ink}, self.colours(self.hot(snapshot, 48.0))[3])

    def test_a_dash_leaves_the_temperature_where_a_clock_would(self):
        """Behind a dash there was room for it where a clock leaves none, and
        it came and went as the thread woke."""
        machine = Machine()
        never = self.hot(machine.sample(REST, REST, REST, REST), 48.0)
        machine.sample(4310000, 4310000, 4310000, 4310000)
        last = self.hot(machine.sample(REST, REST, REST, REST), 48.0)
        ink, seen = self.palette.q("ink").name(), set()
        for width in range(120, 200, 4):
            with self.subTest(width=width):
                # At rest only the temperature is in ink.
                shown = [ink in self.colours(snapshot, width)[0] for snapshot in (never, last)]
                self.assertEqual(shown[0], shown[1])
                seen.add(shown[1])
        self.assertEqual(seen, {True, False}, "no width told them apart")


class TestCopiedFromTheClocksCard(OnAPage):
    """A click copies a value. The grey is lost there: «4.50 GHz» alone would
    be a clock of now."""

    ROWS = ("cpu.clock.current", "cpu.clock.multiplier")

    def section(self, clocks):
        from silux.ui import theme
        from silux.ui.pages.cpu import TypeSection
        theme.apply(self.app, "dark", "normal")
        kind = shared_snapshot(EQUIPOS / "5800x3d").cpu.types[0]
        self.kind = dataclasses.replace(kind, clocks=dataclasses.replace(
            kind.clocks, bus_hz=100_000_000, **clocks))
        section = TypeSection(self.palette, Preferences().normalized(), "")
        self.addCleanup(section.deleteLater)
        section.apply(self.kind)
        return section

    def copied(self, section, key) -> str:
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().clear()
        section.clocks.value_label(_(key)).copy()
        return QApplication.clipboard().text()

    def test_at_rest_it_says_so_and_working_it_doesnt(self):
        # The same clock before and after: only the state changes.
        section = self.section({"current_hz": None, "at_rest": True, "last_hz": 4_500_000_000})
        said = _("cli.at_rest.last")
        self.assertEqual([self.copied(section, key) for key in self.ROWS],
                         [f"4.50 GHz ({said})", f"× 45.0 ({said})"])
        for key in self.ROWS:
            label = section.clocks.value_label(_(key))
            self.assertIn(_("cpu.clock.at_rest.last"), label.toolTip())
            self.assertEqual(label.palette().color(label.foregroundRole()),
                             self.palette.q("muted"), key)

        section.apply(dataclasses.replace(self.kind, clocks=dataclasses.replace(
            self.kind.clocks, current_hz=4_500_000_000, at_rest=False, last_hz=None)))
        self.assertEqual([self.copied(section, key) for key in self.ROWS],
                         ["4.50 GHz", "× 45.0"])
        for key in self.ROWS:
            label = section.clocks.value_label(_(key))
            self.assertNotIn(_("cpu.clock.at_rest.last"), label.toolTip())
            self.assertNotEqual(label.palette().color(label.foregroundRole()),
                                self.palette.q("muted"), key)

    def test_none_measured_yet_copies_what_it_says(self):
        section = self.section({"current_hz": None, "at_rest": True, "last_hz": None})
        self.assertEqual(self.copied(section, self.ROWS[0]), "— en reposo")


class TestTheTerminal(unittest.TestCase):

    def lines(self, snapshot, text=cli.dump) -> list[str]:
        return text(snapshot, PLAIN).splitlines()

    def per_core(self, snapshot) -> list[str]:
        """The heading and the threads, one a line."""
        with mock.patch("shutil.get_terminal_size", return_value=os.terminal_size((40, 24))):
            lines = self.lines(snapshot)
        start = next(n for n, line in enumerate(lines) if i18n._("cli.dump.percore") in line)
        return lines[start:start + 5]

    def test_per_core_says_it_without_colour_and_without_moving(self):
        machine = Machine()
        busy = self.per_core(machine.sample(BUSY, BUSY, BUSY, 4312345))
        self.assertNotIn("*", "".join(busy))
        resting = self.per_core(machine.sample(BUSY, BUSY, BUSY, REST))
        self.assertIn("* ", resting[0])
        self.assertIn("4.31 GHz*", resting[4])
        self.assertEqual([len(line) for line in busy[1:]], [len(line) for line in resting[1:]])
        self.assertEqual(busy[4].index("4.31"), resting[4].index("4.31"))
        # None measured yet, a dash where the unit ends.
        never = self.per_core(Machine().sample(BUSY, BUSY, BUSY, REST))
        self.assertEqual(never[4].index("—*"), busy[4].index("z"))

    def test_the_sensors_too(self):
        machine = Machine()
        busy = self.lines(machine.sample(BUSY, BUSY, BUSY, 4312345), cli.sensors_text)
        resting = self.lines(machine.sample(BUSY, BUSY, BUSY, REST), cli.sensors_text)
        self.assertEqual(len(busy), len(resting))
        self.assertIn("4312.3 MHz*", resting[-1])
        self.assertIn("* ", next(line for line in resting if line.startswith("  R")
                                 or line.startswith("  C")))
        # The columns of `--watch` are as wide whoever rests.
        self.assertEqual(len(busy[-1]), len(resting[-1]))

    def test_the_processor_s_row(self):
        machine = Machine()
        machine.sample(4310000, 4310000, 4310000, 4310000)
        row = next(line for line in self.lines(machine.sample(REST, REST, REST, REST))
                   if i18n._("cpu.clock.current") in line)
        self.assertIn("4.31 GHz", row)
        self.assertIn(i18n._("cli.at_rest.last"), row)

    def test_nothing_writes_a_zero(self):
        for snapshot in (_resting(), Machine().sample(REST, REST, REST, REST)):
            for text in (cli.dump, cli.sensors_text):
                self.assertFalse(re.search(r"(?<![\d.])0(\.0+)? [GMk]Hz",
                                           "\n".join(self.lines(snapshot, text))))


if __name__ == "__main__":
    unittest.main()
