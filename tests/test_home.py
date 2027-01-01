"""Home: which machine this is, whether something is wrong, and what it is
doing, over every dump and the cases that change what it says.

The cases: every kind of machine there is a dump of; hybrid laptops, no
graphics at all, a driver without figures (nouveau), an Intel without
permissions; a virtual machine; a machine whose firmware gives no name; no
swap; no disks, one, several, with and without temperature, with their rates
not read yet or never; something wrong (a sensor, a disk, a service),
nothing wrong, and nothing that could be asked.
"""

import dataclasses
import re
import unittest

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QTextDocument
from PySide6.QtTest import QTest

from silux import i18n, render, thermal, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import DiskHealth, SensorKind
from tests import geometry, pantalla, qt
from tests.interval import later
from tests.per_dump import per_dump
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

NBSP = "\u00a0"

# The dumps none of whose temperatures declares a limit, or that have no
# temperature: nothing can be said of them.
NO_LIMITS = {"a8-6410", "athlon-3000g", "athlon-ii-x2-250u", "qemu-kvm", "qemu-kvm-virtio",
             "ryzen5-2500u"}


def _home(test, snapshot, **preferences):
    """The page alone, with the snapshot applied."""
    from silux.settings import Preferences
    from silux.ui import theme
    from silux.ui.pages.home import HomePage

    page = HomePage(theme.palette_for(qt.app(), "dark"), Preferences(**preferences).normalized())
    test.addCleanup(qt.close_and_delete, page)
    page.apply(snapshot)
    return page


def _window(test, snapshot, width: int = 1280, height: int = 720):
    """The real window, open on Home, with the snapshot twice."""
    # Not `enterContext`: the floor is Python 3.10.
    context = pantalla.Ventana(snapshot)
    window = context.__enter__()
    test.addCleanup(context.__exit__, None, None, None)
    window.resize(width, height)
    window.select_section("nav.home")
    window._on_sample(later(snapshot))
    geometry.settle(qt.app())
    return window


def _row(home, key: str) -> str:
    """What a row at the top says, with plain spaces."""
    return home.facts[key][1].text().replace(NBSP, " ")


def _plain(label) -> str:
    """A label as it is read, without its markup."""
    document = QTextDocument()
    document.setHtml(label.text())
    return document.toPlainText()


def _links(home) -> list[str]:
    return re.findall(r'href="([^"]+)"', home.status.text())


def _gpu(snapshot, index: int = 0, **fields):
    gpus = list(snapshot.gpus)
    gpus[index] = dataclasses.replace(gpus[index], **fields)
    return dataclasses.replace(snapshot, gpus=tuple(gpus))


def _io(snapshot, **fields):
    return dataclasses.replace(snapshot, disks=tuple(
        dataclasses.replace(d, io=dataclasses.replace(d.io, **fields)) for d in snapshot.disks))


def _failed(snapshot, *units):
    return dataclasses.replace(snapshot, system=dataclasses.replace(
        snapshot.system, failed_units=units))


def _failing_disks(snapshot, count: int):
    """The first `count` disks with what the helper reads of an NVMe drive
    that couldn't give some data back."""
    health = DiskHealth(power_on_hours=1200, critical_warning=0, media_errors=3)
    return dataclasses.replace(snapshot, disks=tuple(
        dataclasses.replace(d, health=health if n < count else d.health)
        for n, d in enumerate(snapshot.disks)))


class TestEveryDump(unittest.TestCase):
    pass


def _the_four_rows(self, folder):
    """The machine's data, whole, and «—» only where there is none."""
    snapshot = shared_snapshot(folder)
    home = _home(self, snapshot)
    cpu, system = snapshot.cpu, snapshot.system
    # A board's chip has a name of its own, before its processor's.
    chip = render.soc(snapshot.board)
    self.assertEqual(chip is not None, bool(snapshot.board.device_tree))
    self.assertEqual(_row(home, "home.card.cpu"), " · ".join((
        *([chip] if chip else []), render.processors_name(cpu),
        render.cores_by_type(cpu), render.threads(cpu.total_threads))))
    graphics = _row(home, "home.card.gpu").split(" · ")
    # What only puts a chip's picture out isn't one of them.
    drawing = render.cards_that_draw(snapshot.gpus)
    self.assertEqual(len(graphics), len(drawing))
    for gpu, said in zip(drawing, graphics):
        self.assertTrue(said.startswith(render.gpu_name(gpu)), said)
        # Once, whether its name says it or not.
        self.assertEqual(said.count(_("gpu.chip.integrated")), int(bool(gpu.integrated)), said)
    self.assertTrue(_row(home, "nav.memory").startswith(render.size(system.memory.total_bytes)))
    machine = _row(home, "nav.system").split(" · ")
    self.assertIn(system.distribution, machine)
    self.assertEqual(machine.count(system.hostname), int(bool(snapshot.board.display_name)))
    for text in (home.title.text(), *(_row(home, key) for key in home.facts)):
        self.assertTrue(text)
        self.assertNotIn("None", text)
        self.assertNotIn(render.DASH, text)
    for label in (home.nombre for home in (home.cpu, home.gpu, home.memoria,
                                           home.discos, home.red)):
        self.assertNotIn("None", label.text())


def _the_temperatures_claim(self, folder):
    """«No temperature past its limit» only where one with a limit was read,
    and none is past it."""
    snapshot = shared_snapshot(folder)
    home = _home(self, snapshot)
    limited = [s for s in snapshot.sensors
               if s.kind is SensorKind.TEMPERATURE and not s.placeholder and s.plausible
               and any(limit is not None for limit in (s.high, s.critical, s.sheet_high))]
    self.assertEqual(bool(limited), folder.name not in NO_LIMITS)
    alarms = [s for s in snapshot.sensors if s.alarm_level != thermal.OK]
    said = _("home.status.temps.ok") in home.status.text()
    self.assertEqual("nav.sensors" in _links(home), bool(alarms))
    if not limited or alarms:
        self.assertFalse(said)
    elif not _links(home):
        self.assertTrue(said)


def _a_chart_only_with_points(self, folder):
    """A chart is there with its line, or neither is."""
    home = _home(self, shared_snapshot(folder))
    for card in (home.cpu, home.gpu, home.discos, home.red):
        with self.subTest(card=card._section):
            has_points = card.grafica.series is not None
            self.assertEqual(card.grafica.isVisibleTo(card), has_points)
            self.assertEqual(card.chart_label.isVisibleTo(card),
                             has_points and bool(card._measure))


def _a_dash_with_its_why(self, folder):
    """A graphics card with no figure says why under it."""
    home = _home(self, shared_snapshot(folder))
    if home.gpu.isVisibleTo(home) and home.gpu.nombre.text() == render.DASH:
        self.assertTrue(home.gpu.pie.text() or home.gpu.nombre.toolTip())


def _in_the_report(self, folder):
    """No markup, no line about a curve the report doesn't have, and plain
    spaces."""
    home = section(folder, "Inicio")
    self.assertNotRegex(home, r"<\w|&nbsp;|href")
    self.assertNotIn("últimos", home)
    self.assertNotIn(NBSP, home)
    self.assertIn(f"- {_('home.card.cpu')}: ", home)


per_dump(TestEveryDump, "the_four_rows", _the_four_rows)
per_dump(TestEveryDump, "the_temperatures_claim", _the_temperatures_claim)
per_dump(TestEveryDump, "a_chart_only_with_points", _a_chart_only_with_points)
per_dump(TestEveryDump, "a_dash_with_its_why", _a_dash_with_its_why)
per_dump(TestEveryDump, "in_the_report", _in_the_report)


class TestTheMachine(unittest.TestCase):

    def test_without_a_boards_name_its_own_and_not_twice(self):
        home = _home(self, shared_snapshot(EQUIPOS / "n100"))
        self.assertEqual(home.title.text(), "silux-pc")
        self.assertTrue(_row(home, "nav.system").startswith("Debian GNU/Linux 13 (trixie) · "))

    def test_with_no_name_at_all(self):
        snapshot = shared_snapshot(EQUIPOS / "n100")
        snapshot = dataclasses.replace(snapshot, system=dataclasses.replace(
            snapshot.system, hostname=None))
        self.assertEqual(_home(self, snapshot).title.text(), _("home.thispc"))

    def test_a_virtual_machine_says_so(self):
        for dump, badge in (("qemu-kvm", _("cpu.vm.named").format(nombre="KVM")),
                            ("5800x3d", None)):
            with self.subTest(dump=dump):
                home = _home(self, shared_snapshot(EQUIPOS / dump))
                self.assertEqual(home.badges.isVisibleTo(home), badge is not None)
                self.assertEqual(home._chips, (badge,) if badge else ())

    def test_the_uptime_goes_on_with_the_next_sample(self):
        snapshot = shared_snapshot(EQUIPOS / "i5-12450h")
        home = _home(self, snapshot)
        self.assertTrue(_row(home, "nav.system").endswith("encendido 21 h 43 min"))
        home.apply(dataclasses.replace(later(snapshot, 60), system=dataclasses.replace(
            snapshot.system, uptime_seconds=snapshot.system.uptime_seconds + 60)))
        self.assertTrue(_row(home, "nav.system").endswith("encendido 21 h 44 min"))

    def test_the_uptime_is_never_split_on_screen(self):
        # «encendido 21 h 43 / min» at 1280×720.
        for dump in ("i5-12450h", "atom-n470"):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                window = _window(self, snapshot)
                value = window.home_page.facts["nav.system"][1]
                uptime = _("sys.header.uptime").format(
                    tiempo=render.uptime(snapshot.system.uptime_seconds))
                self.assertIn(" ", uptime)
                self.assertEqual(value.text().split(" · ")[-1], uptime.replace(" ", NBSP))
                # What is copied keeps plain spaces.
                copied = window.page_as_text()
                self.assertIn(uptime, copied)
                self.assertNotIn(NBSP, copied)

    def test_it_pushes_no_narrow_window_out(self):
        # The longest uptimes with the largest letter, the narrowest window
        # and back: there it may break, and it asks for no more than its
        # longest word (every page and dump, in test_anchura).
        from silux.ui import theme

        for dump in ("core-ultra9-285k", "ryzen9-7950x", "i5-12450h"):
            with self.subTest(dump=dump):
                theme.apply(qt.app(), "dark", "normal", "grande")
                window = _window(self, shared_snapshot(EQUIPOS / dump), 720, 720)
                home = window.home_page
                value = home.facts["nav.system"][1]
                self.assertLessEqual(home.widget().width(), home.viewport().width())
                self.assertGreaterEqual(value.height(), value.heightForWidth(value.width()))
                window.resize(1600, 900)
                geometry.settle(qt.app())
                self.assertIn(NBSP, value.text())
                self.assertGreaterEqual(value.height(), value.heightForWidth(value.width()))

    def test_the_logo_and_without_one_the_title_at_the_margin(self):
        from tests.test_distro_logo import _with_icons

        def left(home) -> int:
            return home.title.mapTo(home.widget(), QPoint(0, 0)).x()

        def card_left(home) -> int:
            """Where what a card says begins."""
            return home.cpu.nombre.mapTo(home.widget(), QPoint(0, 0)).x()

        from silux.ui import theme

        theme.apply(qt.app(), "dark", "normal", "normal")
        without = _window(self, shared_snapshot(EQUIPOS / "5800x3d")).home_page
        self.assertFalse(without.brand.isVisibleTo(without))
        # The header has no card under the theme, so no border: a pixel.
        self.assertAlmostEqual(left(without), card_left(without), delta=1)
        with _with_icons("5800x3d", {"cachyos.png": "#00aa88"}) as snapshot:
            home = _window(self, snapshot).home_page
            self.assertTrue(home.brand.isVisibleTo(home))
            self.assertGreaterEqual(left(home), card_left(home) + home.brand.width())


class TestTheGraphics(unittest.TestCase):

    def test_a_hybrid_laptop_with_one_asleep(self):
        # Both in the header; the card is the one that works, and says which.
        home = _home(self, shared_snapshot(EQUIPOS / "i7-3517u"))
        self.assertEqual(_row(home, "home.card.gpu"),
                         "HD Graphics 4000 (integrada) · Radeon HD 7570M (dormida)")
        self.assertEqual(home.gpu.detalle.text(), "HD Graphics 4000")
        self.assertEqual(home.gpu.nombre.text(), "1.15 GHz   de 1.15 GHz")

    def test_one_card_isnt_named_twice(self):
        home = _home(self, shared_snapshot(EQUIPOS / "5800x3d"))
        self.assertFalse(home.gpu.detalle.isVisibleTo(home.gpu))

    def test_integrated_is_said_once(self):
        # ryzen9-7900's has no name in pci.ids: «AMD, gráfica integrada
        # (integrada)».
        home = _home(self, shared_snapshot(EQUIPOS / "ryzen9-7900"))
        self.assertEqual(_row(home, "home.card.gpu"), "Radeon RX 550 · AMD, gráfica integrada")

    def test_none_no_row_and_no_card(self):
        # A server with no display device; the machines it comes from are in
        # test_home_no_graphics.
        snapshot = dataclasses.replace(shared_snapshot(EQUIPOS / "qemu-kvm-virtio"), gpus=())
        home = _home(self, snapshot)
        for widget in (home.gpu, *home.facts["home.card.gpu"]):
            self.assertFalse(widget.isVisibleTo(home))
        self.assertTrue(home.cpu.isVisibleTo(home))

    def test_an_intel_without_permissions(self):
        home = _home(self, shared_snapshot(EQUIPOS / "i3-1115g4"))
        self.assertEqual(home.gpu.nombre.text(), "600 MHz   de 1.25 GHz")
        self.assertEqual(home.gpu.pie.text(), _("home.gpu.locked"))
        self.assertTrue(home.gpu.pie.isVisibleTo(home.gpu))
        self.assertEqual(home.gpu.chart_label.text(), "reloj · últimos 90 s")

    def test_an_intel_that_stops_and_starts_keeps_its_chart(self):
        # «0 MHz en reposo» gave no point: the chart went and came back.
        snapshot = shared_snapshot(EQUIPOS / "i3-1115g4")
        window = _window(self, snapshot)
        card = window.home_page.gpu
        clocks = snapshot.gpus[0].clocks
        for second, hz in ((2, 0), (4, 600_000_000), (6, 0)):
            window._on_sample(later(_gpu(
                snapshot, clocks=dataclasses.replace(clocks, core_hz=hz)), second))
            geometry.settle(qt.app())
            self.assertTrue(card.grafica.isVisible())
            self.assertEqual(card.chart_label.text(), "reloj · últimos 90 s")
            self.assertEqual(list(card.grafica._values)[-1], hz)

    def test_an_intel_whose_power_is_read_and_its_usage_isnt(self):
        """RAPL readable without permissions: with 0.3 W alone, the card was
        as tall as the processor's and empty."""
        for dump, said in (("i5-10400-rapl", "0.3 W"), ("ryzen7-5800x-arc-a770", "44 W")):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                window = _window(self, snapshot)
                card = window.home_page.gpu
                window._on_sample(later(snapshot, 2))
                geometry.settle(qt.app())
                self.assertTrue(card.grafica.isVisible())
                self.assertEqual(card.chart_label.text(), "consumo · últimos 90 s")
                self.assertEqual(card.grafica.series.unit, "W")
                chart = card.grafica
                self.assertEqual(chart._values[-1], snapshot.gpus[snapshot.working_gpu].power_w)
                self.assertIn(said, chart._hover_text(chart._values[-1], 0))
                # With permissions, its usage, and its name under it.
                window._on_sample(later(_gpu(snapshot, busy_percent=4.2), 4))
                geometry.settle(qt.app())
                self.assertEqual(card.chart_label.text(), "uso · últimos 90 s")
                self.assertEqual(list(card.grafica._values)[-1], 4.2)

    def test_one_that_gives_its_usage_draws_it_and_not_its_power(self):
        card = _window(self, shared_snapshot(EQUIPOS / "core-ultra9-285k")).home_page.gpu
        self.assertEqual(card.chart_label.text(), "uso · últimos 90 s")

    def test_whole_points_where_the_driver_counts_them(self):
        for dump, usage, said in (("5800x3d", 83.0, "83 %"), ("i9-12900k", 11.0, "11 %"),
                                  # With permissions, worked out from the
                                  # kernel's counters.
                                  ("i5-10400", 12.34, "12.3 %")):
            with self.subTest(dump=dump):
                home = _home(self, _gpu(shared_snapshot(EQUIPOS / dump), busy_percent=usage))
                self.assertEqual(home.gpu.nombre.text().split("   ")[0], said)
                chart = home.gpu.grafica
                self.assertIn(said, chart._hover_text(chart._values[-1], 0))


class TestNoEmptyChart(unittest.TestCase):
    """A driver that gives no figure left a tall empty box in its card."""

    # nouveau's 3070, an emulated card, an old Intel without permissions or
    # a clock, a Radeon without either.
    DUMPS = ("ryzen7-5800x-nouveau", "qemu-kvm-virtio", "atom-n470", "athlon-ii-x2-250u")

    def test_gone_and_nothing_jumps(self):
        from tests.test_nada_se_mueve import Visibilidad, diferencias, geometria

        for dump in self.DUMPS:
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                window = _window(self, snapshot)
                home = window.home_page
                self.assertFalse(home.gpu.grafica.isVisible())
                self.assertFalse(home.gpu.chart_label.isVisible())
                before = geometria(home)
                with Visibilidad(home) as changes:
                    for second in (2, 3):
                        window._on_sample(later(snapshot, second))
                        geometry.settle(qt.app())
                self.assertEqual(changes.cambios, [])
                self.assertEqual(diferencias(before, geometria(home)), [])

    def test_what_is_left_stays_at_the_top_of_the_card(self):
        home = _window(self, shared_snapshot(EQUIPOS / "ryzen7-5800x-nouveau")).home_page
        # The processor's, beside it, has its chart and is as tall.
        self.assertEqual(home.gpu.height(), home.cpu.height())
        self.assertEqual(home.gpu.nombre.y(), home.cpu.nombre.y())
        below = home.gpu.pie.y() - (home.gpu.nombre.y() + home.gpu.nombre.height())
        self.assertLess(below, home.gpu.nombre.height())

    def test_the_card_still_leads_to_its_section(self):
        window = _window(self, shared_snapshot(EQUIPOS / "ryzen7-5800x-nouveau"))
        card = window.home_page.gpu
        QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=QPoint(card.width() // 2,
                                                                     card.height() - 8))
        self.assertIs(window.stack.currentWidget(), window.graphics_page)

    def test_back_with_the_first_point(self):
        # Permissions given: i915's usage arrives.
        snapshot = shared_snapshot(EQUIPOS / "atom-n470")
        window = _window(self, snapshot)
        window._on_sample(later(_gpu(snapshot, busy_percent=4.2), 2))
        geometry.settle(qt.app())
        card = window.home_page.gpu
        self.assertTrue(card.grafica.isVisible())
        self.assertEqual(card.chart_label.text(), "uso · últimos 90 s")
        self.assertTrue(card.chart_label.isVisible())

    def test_its_room_is_kept_on_the_first_reading(self):
        # Its rates come with the second: the charts would push the page.
        with volcado.mounted(EQUIPOS / "5800x3d"):
            collector = Collector()
            try:
                first = collector.snapshot()
            finally:
                collector.close()
        self.assertTrue(first.first_reading)
        home = _home(self, first)
        for card in (home.cpu, home.gpu, home.discos, home.red):
            with self.subTest(card=card._section):
                self.assertTrue(card.grafica.isVisibleTo(card))


class TestWhatGoesAway(unittest.TestCase):
    """Unplugged, a part's old curve stayed under «Sin unidades»."""

    def test_no_curve_of_what_is_no_longer_there(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        home = _home(self, snapshot)
        for card, without in ((home.discos, {"disks": ()}), (home.red, {"network": ()})):
            with self.subTest(card=card._section):
                self.assertTrue(card.grafica.isVisibleTo(card))
                home.apply(later(dataclasses.replace(snapshot, **without), 2))
                self.assertFalse(card.grafica.isVisibleTo(card))
                self.assertFalse(card.chart_label.isVisibleTo(card))
                home.apply(later(snapshot, 3))
                self.assertTrue(card.grafica.isVisibleTo(card))


class TestTheChartsLine(unittest.TestCase):

    def test_how_far_back_with_each_interval(self):
        for interval, stretch in ((0.5, "45 s"), (1.0, "90 s"), (2.0, "3 min")):
            with self.subTest(interval=interval):
                home = _home(self, shared_snapshot(EQUIPOS / "5800x3d"), interval_s=interval)
                for card, measure in ((home.cpu, "uso"), (home.gpu, "uso"),
                                      (home.discos, "lectura y escritura sumadas"),
                                      (home.red, "bajada y subida sumadas")):
                    self.assertEqual(card.chart_label.text(), f"{measure} · últimos {stretch}")

    def test_with_the_wheels_stretch(self):
        import pathlib
        import tempfile

        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtWidgets import QApplication

        from silux.history_store import HistoryStore

        with tempfile.TemporaryDirectory() as folder:
            window = _window(self, shared_snapshot(EQUIPOS / "5800x3d"))
            window.keep_history(HistoryStore(pathlib.Path(folder)))
            card = window.home_page.cpu
            chart = card.grafica
            for stretch in ("5 min", "15 min", "30 min"):
                QApplication.sendEvent(chart, QWheelEvent(
                    QPointF(10, 10), chart.mapToGlobal(QPointF(10, 10)), QPoint(0, 0),
                    QPoint(0, -120), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                    Qt.ScrollPhase.NoScrollPhase, False))
                self.assertEqual(card.chart_label.text(), f"uso · últimos {stretch}")
            # With the pointer gone, live again.
            QApplication.sendEvent(chart, QEvent(QEvent.Type.Leave))
            self.assertEqual(card.chart_label.text(), "uso · últimos 90 s")
            window.close()


class TestMemoryAndDisks(unittest.TestCase):

    def test_the_swap_or_that_there_is_none(self):
        for dump, said in (("qemu-kvm", "Sin intercambio"),
                           ("5800x3d", "Intercambio: 2.3 GiB de 31.3 GiB")):
            with self.subTest(dump=dump):
                home = _home(self, shared_snapshot(EQUIPOS / dump))
                self.assertEqual(home.memoria.pie.text(), said)

    def test_the_disks_temperature(self):
        # None gives one; one does, of one; one of two; the hottest of five.
        for dump, said, tip in (
                ("i5-5200u", "", ""), ("i5-10400", "Disco 25.0 °C", ""),
                ("i5-10500t", "Disco 37.9 °C", ""),
                ("5800x3d", "Discos hasta 43.9 °C", "La más alta de 5 discos")):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                home = _home(self, snapshot)
                warm = [d.temp_c for d in snapshot.disks if d.temp_c is not None]
                self.assertEqual(len(warm) > 1, bool(tip))
                if warm:
                    self.assertIn(render.temperature(max(warm)), home.discos.cifras.text())
                self.assertEqual(home.discos.cifras.text(), said)
                self.assertEqual(home.discos.cifras.isVisibleTo(home), bool(said))
                self.assertEqual(home.discos.cifras.toolTip(), tip)

    def test_no_disks(self):
        # A machine that boots from the network.
        home = _home(self, dataclasses.replace(shared_snapshot(EQUIPOS / "n100"), disks=()))
        self.assertEqual(home.discos.nombre.text(), "Sin unidades")
        for widget in (home.discos.detalle, home.discos.cifras, home.discos.chart_label,
                       home.discos.grafica):
            self.assertFalse(widget.isVisibleTo(home))

    def test_rates_not_read_yet_and_never(self):
        snapshot = _io(shared_snapshot(EQUIPOS / "i5-10400"), read_rate_bps=None,
                       write_rate_bps=None)
        room = "115 GB libres · 240 GB en 1 unidad"
        home = _home(self, dataclasses.replace(snapshot, first_reading=True))
        self.assertEqual((home.discos.nombre.text(), home.discos.detalle.text()),
                         (render.calculating(), room))
        # Still none on the second: the space takes their place.
        home = _home(self, snapshot)
        self.assertEqual((home.discos.nombre.text(), home.discos.detalle.text()), (room, ""))
        self.assertFalse(home.discos.grafica.isVisibleTo(home))

    def test_the_chart_is_all_of_them_together(self):
        snapshot = _io(shared_snapshot(EQUIPOS / "5800x3d"), read_rate_bps=2e6,
                       write_rate_bps=1e6)
        home = _home(self, snapshot)
        self.assertEqual(home.discos.nombre.text(), "lectura 12.0 MB/s   escritura 6.0 MB/s")
        self.assertEqual(list(home.discos.grafica._values), [18e6])


class TestTheUnits(unittest.TestCase):

    def test_fahrenheit_and_bits(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d-noviembre")
        home = _home(self, snapshot, temperature_unit="f", network_unit="bits")
        for label, celsius in ((home.cpu.nombre, snapshot.cpu.temperature_c),
                               (home.gpu.nombre, snapshot.gpus[0].temp_c),
                               (home.discos.cifras, max(d.temp_c for d in snapshot.disks
                                                        if d.temp_c is not None))):
            self.assertIn(render.temperature(celsius, True), label.text())
            self.assertNotIn("°C", label.text())
        self.assertRegex(home.red.nombre.text(), r"^↓ [\d.]+ \wb/s   ↑ [\d.]+ \wb/s$")
        # A disk's rate stays in bytes, as on Storage.
        self.assertIn("B/s", home.discos.nombre.text())


class TestTheStatusLine(unittest.TestCase):

    def test_what_was_looked_at_and_nothing_else(self):
        for dump, said in (
                ("5800x3d", "✓ Todo en orden: ninguna temperatura pasa de su límite · "
                            "ningún servicio con fallos"),
                # Its failed services couldn't be asked.
                ("5800x3d-noviembre", "✓ Todo en orden: ninguna temperatura pasa de su límite"),
                # Without a temperature sensor, and with ones that declare no
                # limit.
                ("qemu-kvm-virtio", "✓ Todo en orden: ningún servicio con fallos"),
                ("athlon-ii-x2-250u", "✓ Todo en orden: ningún servicio con fallos")):
            with self.subTest(dump=dump):
                home = _home(self, shared_snapshot(EQUIPOS / dump))
                self.assertEqual(_plain(home.status), said)
                self.assertTrue(home.status.isVisibleTo(home))

    def test_nothing_could_be_asked_no_line(self):
        # No temperature with a limit and no systemd to ask.
        for dump in ("qemu-kvm", "a8-6410"):
            with self.subTest(dump=dump):
                home = _home(self, shared_snapshot(EQUIPOS / dump))
                self.assertEqual(home.status.text(), "")
                self.assertFalse(home.status.isVisibleTo(home))

    def test_each_thing_wrong_opens_its_page(self):
        cases = (
            (shared_snapshot(EQUIPOS / "i7-12700kf"), "2 sensores altos", "nav.sensors",
             "monitor_page"),
            (_failing_disks(shared_snapshot(EQUIPOS / "5800x3d"), 1), "1 disco pide atención",
             "nav.storage", "storage_page"),
            (shared_snapshot(EQUIPOS / "ryzen9-3900x"),
             "1 servicio con fallos: systemd-tmpfiles-clean.service", "nav.system", "system_page"))
        for snapshot, said, href, page in cases:
            with self.subTest(said=said):
                window = _window(self, snapshot)
                home = window.home_page
                self.assertEqual(_plain(home.status), f"⚠ {said}")
                self.assertEqual(_links(home), [href])
                self.assertIn(f"color:{window._palette.warn}", home.status.text())
                # A real click, on the link's first letters.
                QTest.mouseClick(home.status, Qt.MouseButton.LeftButton,
                                 pos=QPoint(home.status.fontMetrics().horizontalAdvance("⚠ xx"),
                                            home.status.height() // 2))
                self.assertIs(window.stack.currentWidget(), getattr(window, page))

    def test_a_hardware_error_in_the_kernels_log(self):
        """The kernel had written a machine check, «System Fatal error», and
        Home said all was in order."""
        home = _home(self, shared_snapshot(EQUIPOS / "ryzen7-5700x-7900gre"))
        self.assertEqual(_plain(home.status), "⚠ errores de hardware en el registro del kernel")
        self.assertEqual(_links(home), ["nav.system"])
        # However the kernel begins the line: who writes it first (mce), or
        # the firmware's own errors with their number (APEI).
        base = shared_snapshot(EQUIPOS / "5800x3d")
        for line in ("mce: [Hardware Error]: CPU 1: Machine Check: 0 Bank 5: bea0000000000108",
                     "{1}[Hardware Error]: Hardware error from APEI Generic Hardware Error"):
            with self.subTest(line=line):
                home.apply(dataclasses.replace(base, system=dataclasses.replace(
                    base.system, kernel_errors=((line, 1),))))
                self.assertEqual(_links(home), ["nav.system"])

    def test_the_kernels_other_errors_are_no_fault(self):
        # Nor a journal that couldn't be read.
        base = shared_snapshot(EQUIPOS / "5800x3d")
        for errors in ((("ACPI BIOS Error (bug): Could not resolve symbol", 4),), (), None):
            with self.subTest(errors=errors):
                home = _home(self, dataclasses.replace(base, system=dataclasses.replace(
                    base.system, kernel_errors=errors)))
                self.assertEqual(_links(home), [])

    def test_its_links_with_the_keyboard(self):
        window = _window(self, shared_snapshot(EQUIPOS / "i7-12700kf"))
        status = window.home_page.status
        # Not where the window starts: opening Silux, nothing is picked.
        self.assertFalse(status.hasFocus())
        # As Tab arrives, already on its first link.
        status.setFocus(Qt.FocusReason.TabFocusReason)
        QTest.keyClick(status, Qt.Key.Key_Return)
        self.assertIs(window.stack.currentWidget(), window.monitor_page)

    def test_nothing_to_open_nothing_to_stop_at(self):
        home = _home(self, shared_snapshot(EQUIPOS / "5800x3d"))
        self.assertEqual(_links(home), [])
        self.assertEqual(home.status.focusPolicy(), Qt.FocusPolicy.NoFocus)

    def test_a_card_that_says_it_throttles_is_no_fault(self):
        # A Radeon that touches its hot spot's limit says so too.
        snapshot = shared_snapshot(EQUIPOS / "7800x3d")
        self.assertTrue(any(g.throttled for g in snapshot.gpus))
        home = _home(self, snapshot)
        self.assertNotIn("nav.graphics", _links(home))
        self.assertNotIn("⚠", _plain(home.status))

    def test_several_at_once_and_none_said_to_be_fine(self):
        snapshot = _failing_disks(_failed(shared_snapshot(EQUIPOS / "i7-12700kf"), "a.service"), 2)
        home = _home(self, snapshot)
        self.assertEqual(_plain(home.status), "⚠ 2 sensores altos · 2 discos piden atención · "
                                              "1 servicio con fallos: a.service")
        self.assertEqual(_links(home), ["nav.sensors", "nav.storage", "nav.system"])

    def test_the_service_that_waits_for_the_network(self):
        """A mini PC on its cable, with NetworkManager-wait-online failed:
        no warning with a network, and nor is it said that none failed."""
        connected = shared_snapshot(EQUIPOS / "ryzen7-8745hs")
        self.assertEqual(connected.system.failed_units, ("NetworkManager-wait-online.service",))
        offline = dataclasses.replace(connected, network=tuple(
            dataclasses.replace(i, default_route=False) for i in connected.network))
        waits, other = "systemd-networkd-wait-online@" + "eth0.service", "NetworkManager.service"
        for snapshot, said in (
                (connected, "✓ Todo en orden: ninguna temperatura pasa de su límite"),
                (offline, "⚠ 1 servicio con fallos: NetworkManager-wait-online.service"),
                (dataclasses.replace(connected, network=()),
                 "⚠ 1 servicio con fallos: NetworkManager-wait-online.service"),
                (_failed(connected, waits, other), f"⚠ 1 servicio con fallos: {other}"),
                (_failed(offline, waits, other), "⚠ 2 servicios con fallos")):
            with self.subTest(said=said):
                self.assertEqual(_plain(_home(self, snapshot).status), said)

    def test_a_long_name_doesnt_make_the_page_wider(self):
        """What unlocks a second disk has its UUID in its name, 83 letters
        that no line breaks: the page got a horizontal scroll bar."""
        unit = r"systemd-cryptsetup@luks\x2d" + "0" * 8 + r"\x2d0000" * 3 + r"\x2d" + "0" * 12
        snapshot = _failed(shared_snapshot(EQUIPOS / "ryzen7-8745hs"), unit + ".service")
        home = _home(self, snapshot)
        self.assertEqual(_plain(home.status), "⚠ 1 servicio con fallos: "
                                              "systemd-cryptsetup@…000000000000.service")
        # A window of 640 px leaves it 414.
        self.assertLess(home.status.minimumSizeHint().width(), 400)
        # Whole on System, where it's looked for.
        self.assertIn(unit, render.failed_units(snapshot.system.failed_units))

    def test_on_system_it_stays_and_says_what_it_does(self):
        network = shared_snapshot(EQUIPOS / "ryzen7-8745hs").network
        units = ("NetworkManager-wait-online.service", "cups.service")
        self.assertEqual(render.failed_units(units, network),
                         "NetworkManager-wait-online.service (solo espera a que haya red al "
                         "arrancar, y ahora la hay), cups.service")
        self.assertEqual(render.failed_units(units),
                         "NetworkManager-wait-online.service (solo espera a que haya red al "
                         "arrancar), cups.service")
        self.assertEqual(render.failed_units((), network), "ninguno")
        self.assertIsNone(render.failed_units(None, network))

    def test_in_english(self):
        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language("en")
        base = shared_snapshot(EQUIPOS / "5800x3d")
        hot = "k10temp/temp1"
        self.assertIn(hot, {s.key for s in base.sensors})
        sensor = dataclasses.replace(base, sensors=tuple(
            dataclasses.replace(s, value=91.0) if s.key == hot else s for s in base.sensors))
        for snapshot, said in (
                (base, "✓ All good: no temperature past its limit · no failed services"),
                (_failed(base, "a.service"), "⚠ 1 failed service: a.service"),
                (_failed(base, "a.service", "b.service"), "⚠ 2 failed services"),
                (_failing_disks(base, 1), "⚠ 1 drive needs attention"),
                (_failing_disks(base, 2), "⚠ 2 drives need attention"),
                (sensor, "⚠ 1 sensor high"),
                (shared_snapshot(EQUIPOS / "i7-12700kf"), "⚠ 2 sensors high")):
            with self.subTest(said=said):
                self.assertEqual(_plain(_home(self, snapshot).status), said)


class TestNothingMoves(unittest.TestCase):

    def test_repainting_makes_no_widgets(self):
        # In turns with something wrong and a virtual machine's badge.
        snapshots = (shared_snapshot(EQUIPOS / "5800x3d"), shared_snapshot(EQUIPOS / "i7-12700kf"),
                     shared_snapshot(EQUIPOS / "ryzen7-5800x-nouveau"))
        home = _home(self, snapshots[0])
        for snapshot in snapshots:
            home.apply(snapshot)
        before = len(home.findChildren(object))
        for turn in range(12):
            home.apply(later(snapshots[turn % 3], turn))
        self.assertEqual(len(home.findChildren(object)), before)

    def test_the_graphics_and_the_disks_figures_at_their_ends(self):
        """The network's, the disks' rates and the processor's usage are in
        test_nada_se_mueve, on every dump."""
        from tests.test_nada_se_mueve import diferencias, geometria

        def at(snapshot, usage, celsius, watts):
            snapshot = _gpu(snapshot, busy_percent=usage, temp_c=celsius, power_w=watts)
            return dataclasses.replace(
                snapshot,
                cpu=dataclasses.replace(snapshot.cpu, package_temp_c=celsius),
                disks=tuple(dataclasses.replace(d, temp_c=celsius if d.temp_c is not None else None)
                            for d in snapshot.disks))

        base = shared_snapshot(EQUIPOS / "5800x3d")
        for width in (900, 1280, 1920):
            with self.subTest(width=width):
                window = _window(self, at(base, 0.0, 9.0, 2.0), width)
                before = geometria(window.home_page)
                window._on_sample(later(at(base, 100.0, 79.9, 304.0), 2))
                geometry.settle(qt.app())
                self.assertEqual(diferencias(before, geometria(window.home_page)), [])


if __name__ == "__main__":
    unittest.main()
