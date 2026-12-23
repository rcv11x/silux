"""Home's figures change every second and stay where they are.

Storage's and Network's rates are two columns with their name over each; the
processor's and the graphics card's figures have a place each. Whatever they
say, in whatever unit, nothing starts anywhere else, takes two lines or is
cut.

The cases: every unit and the longest of each, bytes and bits; a direction
that isn't read, and none; the first reading; a clock that rests now and then;
a graphics card that goes to sleep; a hot temperature, in its colour; 640,
900 and 1366 pixels, the largest letter, Noto Sans and DejaVu Sans, Spanish
and English; a font without tabular figures. The report and copying read the
line they always did.
"""

import dataclasses
import unittest
from unittest import mock

from PySide6.QtCore import QPointF
from PySide6.QtGui import QFont, QFontDatabase, QFontMetrics, QPainter, QPixmap

from silux import i18n, render
from silux.ui import theme
from silux.ui.pages.home import _rates
from silux.ui.steady_figures import _PIECES, Figure, Letter, SteadyFigures
from tests import geometry, pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_home_guides import Paints

# From nothing to more than any drive or card does.
RATES = (0.0, 7.0, 640.0, 999.4, 1e3, 9.94e3, 99.96e3, 999.94e3, 999.96e3, 1e6, 8.1e6, 63.5e6,
         999.96e6, 1e9, 1.23e9, 12.3e9)


def moving(snapshot, read, written, down=None, up=None, second=1):
    """The snapshot with those rates on its first drive and its network."""
    from silux.ui.pages.network import main_interface

    disks = tuple(dataclasses.replace(disk, io=dataclasses.replace(
        disk.io, read_rate_bps=read if n == 0 else None,
        write_rate_bps=written if n == 0 else None)) for n, disk in enumerate(snapshot.disks))
    main, _every = main_interface(snapshot.network)
    network = tuple(dataclasses.replace(card, traffic=dataclasses.replace(
        card.traffic, rx_rate_bps=down, tx_rate_bps=up)) if card is main else card
        for card in snapshot.network)
    return dataclasses.replace(snapshot, first_reading=False, disks=disks, network=network,
                               monotonic_ns=snapshot.monotonic_ns + second * 10**9)


def painted(label: SteadyFigures) -> list[tuple[str, float, float, float]]:
    """What it paints, a figure or a name each: its text, where it starts,
    where it ends and its baseline."""
    pieces = []
    draw = QPainter.drawText

    def noted(painter, at, text):
        assert isinstance(at, QPointF)
        advance = QFontMetrics(painter.font()).horizontalAdvance(text)
        pieces.append((text, at.x(), at.x() + advance, at.y(), painter.font().toString()))
        return draw(painter, at, text)

    with mock.patch.object(QPainter, "drawText", noted):
        label.render(QPixmap(label.size()))
    joined = []
    for text, start, end, foot, font in pieces:
        last = joined[-1] if joined else None
        # A figure's pieces follow each other; a place apart is another one.
        if last and last[4] == font and last[3] == foot and start - last[2] < 5:
            joined[-1] = (last[0] + text, last[1], end, foot, font)
        else:
            joined.append((text, start, end, foot, font))
    return [piece[:4] for piece in joined]


def _label(width=340, size=18) -> SteadyFigures:
    label = SteadyFigures(theme.palette_for(qt.app(), "dark"))
    label.setWordWrap(True)
    font = QFont()
    font.setPixelSize(size)
    label.setFont(font)
    label.resize(width, 60)
    return label


def _columns(first: str, second: str) -> list[Figure]:
    widest = tuple(_rates(False))
    return [Figure(first, widest, caption="Lectura"), Figure(second, widest, caption="Escritura")]


class TestTheWidget(unittest.TestCase):
    def setUp(self):
        qt.app()

    def test_every_rate_starts_where_the_others(self):
        label, starts = _label(), set()
        for first in RATES:
            for second in (0.0, 999.96e6):
                label.set_figures(_columns(render.rate(first), render.rate(second)))
                shown = painted(label)
                self.assertEqual([text for text, *_at in shown],
                                 ["Lectura", render.rate(first), "Escritura",
                                  render.rate(second)])
                # A digit narrower than its room starts in the middle of it.
                starts.add(tuple(round(start) // 3 for _t, start, _e, _f in shown))
        self.assertEqual(len(starts), 1, starts)

    def test_one_that_isnt_read_keeps_its_place(self):
        label = _label()
        label.set_figures(_columns("8.1 MB/s", "6.3 MB/s"))
        before = painted(label)
        label.set_figures(_columns(render.DASH, "6.3 MB/s"))
        after = painted(label)
        self.assertEqual(after[1][0], render.DASH)
        self.assertEqual(after[2:], before[2:])

    def test_every_digit_takes_the_same_room(self):
        """In a letter whose 1 is narrow, and with no tabular ones to ask."""
        class Narrow(QFontMetrics):
            def horizontalAdvance(self, text):  # noqa: N802
                return super().horizontalAdvance(text) - 3 * text.count("1")

        letter = Letter(QFont(), Narrow(QFont()))
        self.assertFalse(letter.even)
        self.assertLess(letter.metrics.horizontalAdvance("111.1"),
                        letter.metrics.horizontalAdvance("888.8"))
        self.assertEqual(letter.width("111.1 MB/s"), letter.width("888.8 MB/s"))
        units = []
        for text in ("111.1 MB/s", "888.8 MB/s"):
            painter = mock.Mock()
            letter.draw(painter, 10.0, 30.0, text)
            places = [(call.args[1], call.args[0].x()) for call in painter.drawText.mock_calls]
            self.assertEqual("".join(piece for piece, _x in places), text)
            units.append(places[-1])
        self.assertEqual(units[0], units[1])

    def test_split_in_digits_and_what_goes_between(self):
        self.assertEqual("".join(_PIECES.findall("1234.5 MB/s")), "1234.5 MB/s")

    def test_places_side_by_side_and_under_each_other(self):
        """By the width alone, and never a figure cut in two."""
        label = _label()
        label.set_figures(_columns("8.1 MB/s", "6.3 MB/s"))
        asked = label.sizeHint().width()
        for width, rows in ((asked + 40, 1), (asked, 1), (asked - 1, 2)):
            label.resize(width, label.heightForWidth(width))
            self.assertEqual(label.heightForWidth(width), rows * label._row_height())
            for _text, _start, end, foot in painted(label):
                self.assertLessEqual(end, width)
                self.assertLessEqual(foot, label.height())
        self.assertLess(label.minimumSizeHint().width(), asked)

    def test_a_missing_figure_doesnt_shrink_what_it_asks(self):
        label = _label()
        label.set_figures(_columns("8.1 MB/s", "6.3 MB/s"))
        asked = label.sizeHint().width()
        label.set_figures([Figure("en reposo", ("en reposo",))])
        self.assertEqual(label.sizeHint().width(), asked)

    def test_a_word_longer_than_its_place_pushes_what_follows(self):
        label = _label(500)
        label.set_figures([Figure("calculando…", ("99 %",)), Figure("4.5 GHz", ("4.5 GHz",))])
        (_word, _start, end, _foot), (_clock, start, *_rest) = painted(label)
        self.assertGreater(start, end)

    def test_repainted_only_when_one_changes(self):
        label = _label()
        label.set_figures(_columns("8.1 MB/s", "6.3 MB/s"))
        label.show()
        qt.app().processEvents()
        paints = Paints(label)
        label.set_figures(_columns("8.1 MB/s", "6.3 MB/s"))
        qt.app().processEvents()
        self.assertEqual(paints.count, 0)
        qt.close_and_delete(label)


class TestOnHome(unittest.TestCase):
    def setUp(self):
        qt.app()
        self.addCleanup(i18n.set_language, "es")

    def _window(self, dump="5800x3d", size=(1366, 768), letter="normal", **preferences):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        self.addCleanup(qt.reset_theme)
        prefs = Preferences(window_width=size[0], window_height=size[1], font_scale=letter,
                            **preferences).normalized()
        theme.apply(qt.app(), "dark", "normal", theme.letter_size(letter, *size))
        window = MainWindow(prefs)
        window.resize(*size)
        window.show()
        self.addCleanup(qt.close_and_delete, window)
        return window, shared_snapshot(EQUIPOS / dump)

    def test_the_names_and_the_rates_never_move(self):
        window, snapshot = self._window()
        home = window.home_page
        names = {"discos": ("Lectura", "Escritura"), "red": ("Bajada", "Subida")}
        for card, (first, second) in names.items():
            label, places = getattr(home, card).nombre, set()
            for n, rate in enumerate(RATES):
                other = RATES[-1 - n]
                window._on_sample(moving(snapshot, rate, other, rate, other, n + 1))
                geometry.settle(qt.app(), 4)
                shown = painted(label)
                self.assertEqual([text for text, *_at in shown],
                                 [first, render.rate(rate), second, render.rate(other)])
                places.add((label.geometry().getRect(), shown[0][1], shown[2][1],
                            round(shown[1][1]) // 3, round(shown[3][1]) // 3))
            self.assertEqual(len(places), 1, places)

    def test_nothing_else_on_the_page_moves(self):
        window, snapshot = self._window()
        home = window.home_page
        cards = (home.cpu, home.gpu, home.memoria, home.discos, home.red)
        places = set()
        for n, rate in enumerate(RATES):
            window._on_sample(moving(snapshot, rate, rate, rate, rate, n + 1))
            geometry.settle(qt.app(), 4)
            places.add(tuple(card.geometry().getRect() for card in cards)
                       + (home.discos.grafica.geometry().getRect(),))
        self.assertEqual(len(places), 1)

    def test_whole_at_every_width_letter_and_language(self):
        """The worst of each, in one line and inside its card."""
        families = [f for f in ("Noto Sans", "DejaVu Sans") if f in QFontDatabase.families()]
        self.assertTrue(families)
        before = qt.app().font()
        self.addCleanup(qt.app().setFont, before)
        for family in families:
            font = QFont(before)
            font.setFamily(family)
            qt.app().setFont(font)
            for size in ((640, 700), (900, 680), (1366, 768)):
                for letter in ("normal", "máximo"):
                    for language in ("es", "en"):
                        for unit in ("bytes", "bits"):
                            with self.subTest(family=family, size=size, letter=letter,
                                              language=language, unit=unit):
                                i18n.set_language(language)
                                window, snapshot = self._window(
                                    size=size, letter=letter, network_unit=unit)
                                self._whole(window, snapshot, unit == "bits")
                                qt.close_and_delete(window)

    def _whole(self, window, snapshot, bits):
        home = window.home_page
        window._on_sample(moving(snapshot, 999.96e6, 999.96e3, 999.96e6 / (8 if bits else 1),
                                 12.3e9 / (8 if bits else 1)))
        geometry.settle(qt.app(), 6)
        self.assertLessEqual(home.widget().width(), home.viewport().width())
        for card, said in ((home.discos, ("1000.0 MB/s", "1000.0 kB/s")),
                           (home.red, ("1000.0 Mb/s", "12.3 Gb/s") if bits
                            else ("1000.0 MB/s", "12.3 GB/s"))):
            label = card.nombre
            shown = painted(label)
            self.assertEqual((shown[1][0], shown[3][0]), said)
            self.assertLessEqual(shown[1][1], shown[1][2])
            for _text, start, end, foot in shown:
                self.assertGreaterEqual(start, 0)
                self.assertLessEqual(end, label.width())
                self.assertLess(foot, label.height() + 1)
            if shown[0][3] == shown[2][3]:
                self.assertLess(shown[1][2], shown[3][1])

    def test_a_direction_that_isnt_read_and_neither(self):
        window, snapshot = self._window()
        home = window.home_page
        window._on_sample(moving(snapshot, None, 5e6, 3e6, None))
        self.assertEqual(painted(home.discos.nombre)[1][0], render.DASH)
        self.assertEqual(painted(home.red.nombre)[3][0], render.DASH)
        # Only what is read is said in words.
        self.assertEqual(home.discos.nombre.text(), "escritura 5.0 MB/s")
        window._on_sample(moving(snapshot, None, None, None, None, 2))
        self.assertEqual(home.discos.nombre._figures, ())
        self.assertIn("libres", home.discos.nombre.text())

    def test_the_first_reading_keeps_their_place(self):
        window, snapshot = self._window()
        home = window.home_page
        window._on_sample(dataclasses.replace(
            moving(snapshot, None, None, None, None, 0), first_reading=True))
        geometry.settle(qt.app(), 6)
        before = [painted(card.nombre) for card in (home.discos, home.red)]
        places = [card.nombre.geometry() for card in (home.discos, home.red)]
        window._on_sample(moving(snapshot, 8.1e6, 6.3e6, 1e6, 2e6))
        geometry.settle(qt.app(), 6)
        self.assertEqual(places, [card.nombre.geometry() for card in (home.discos, home.red)])
        for first, card in zip(before, (home.discos, home.red)):
            now = painted(card.nombre)
            self.assertEqual([p[0] for p in first][::2], [p[0] for p in now][::2])
            self.assertEqual([p[1] for p in first][::2], [p[1] for p in now][::2])

    def test_the_report_and_copying_read_the_same_line(self):
        from silux.ui import full_report

        window, snapshot = self._window()
        window._on_sample(moving(snapshot, 8.1e6, 6.3e6, 1.4e6, 213.1e3))
        geometry.settle(qt.app())
        home = window.home_page
        said = "\n".join(full_report._lineas(home.widget(), home.widget()))
        self.assertIn("lectura 8.1 MB/s escritura 6.3 MB/s", said)
        self.assertIn("↓ 1.4 MB/s ↑ 213.1 kB/s", said)

    def _processor(self, window, snapshot, usage, clock, temp, second):
        types = tuple(dataclasses.replace(kind, clocks=dataclasses.replace(
            kind.clocks, current_hz=clock)) for kind in snapshot.cpu.types)
        window._on_sample(dataclasses.replace(
            snapshot, first_reading=False, monotonic_ns=snapshot.monotonic_ns + second * 10**9,
            cpu=dataclasses.replace(snapshot.cpu, usage_percent=usage, types=types)))
        geometry.settle(qt.app(), 3)
        return painted(window.home_page.cpu.nombre)

    def test_the_processors_clock_stays_as_its_usage_grows(self):
        window, snapshot = self._window()
        starts = set()
        for second, (usage, clock) in enumerate(((0.0, 800e6), (9.9, 999e6), (10.0, 4.55e9),
                                                 (100.0, 3.6e9)), 1):
            shown = self._processor(window, snapshot, usage, clock, None, second)
            self.assertEqual(shown[0][0], render.percent(usage))
            starts.add(tuple(round(start) // 3 for _t, start, _e, _f in shown))
        self.assertEqual(len(starts), 1, starts)

    def test_a_graphics_card_asleep_and_back(self):
        window, snapshot = self._window()
        home = window.home_page
        gpu = snapshot.gpus[0]
        later = dataclasses.replace(snapshot, first_reading=False,
                                    monotonic_ns=snapshot.monotonic_ns + 10**9)
        window._on_sample(later)
        geometry.settle(qt.app(), 4)
        before = (painted(home.gpu.nombre), home.gpu.geometry())
        window._on_sample(dataclasses.replace(
            later, monotonic_ns=later.monotonic_ns + 10**9,
            gpus=(dataclasses.replace(gpu, suspended=True, busy_percent=None, temp_c=None,
                                      power_w=None, memory=dataclasses.replace(
                                          gpu.memory, used_bytes=None, total_bytes=None)),)))
        geometry.settle(qt.app(), 4)
        self.assertEqual(home.gpu.geometry(), before[1])
        window._on_sample(dataclasses.replace(later, monotonic_ns=later.monotonic_ns + 2 * 10**9))
        geometry.settle(qt.app(), 4)
        self.assertEqual((painted(home.gpu.nombre), home.gpu.geometry()), before)

    def test_the_other_card_works_for_a_while_and_back(self):
        """The Intel's «0 MHz en reposo», first for a moment, widened the
        first place for good: the NVIDIA's temperature went 120 px to the
        right and its video memory no longer fitted. So did a sample without
        the usage."""
        from unittest.mock import PropertyMock

        from silux.model import Snapshot

        snapshot = dataclasses.replace(shared_snapshot(EQUIPOS / "i5-12450h"), first_reading=False)
        nvidia = snapshot.working_gpu
        [intel] = [n for n in range(len(snapshot.gpus)) if n != nvidia]
        no_usage = dataclasses.replace(snapshot, gpus=tuple(
            dataclasses.replace(gpu, busy_percent=None) if n == nvidia else gpu
            for n, gpu in enumerate(snapshot.gpus)))
        with pantalla.Ventana(snapshot) as window:
            window.resize(1366, 768)
            window.select_section("nav.home")
            home, seconds = window.home_page, iter(range(1, 20))

            def shown(what, working):
                with mock.patch.object(Snapshot, "working_gpu", PropertyMock(return_value=working)):
                    window._on_sample(dataclasses.replace(
                        what, monotonic_ns=snapshot.monotonic_ns + next(seconds) * 10**9))
                    geometry.settle(qt.app(), 4)
                    return painted(home.gpu.nombre), home.video_memory.isVisibleTo(home)

            before = shown(snapshot, nvidia)
            self.assertTrue(before[1])
            for name, other, working in (("the Intel", snapshot, intel),
                                         ("no usage", no_usage, nvidia)):
                with self.subTest(name):
                    self.assertNotEqual(shown(other, working)[0], before[0])
                    self.assertEqual(shown(snapshot, nvidia), before)

    def test_a_hot_temperature_in_its_colour(self):
        palette = theme.palette_for(qt.app(), "dark")
        window, snapshot = self._window()
        gpu = snapshot.gpus[0]
        self.assertIsNotNone(gpu.temp_critical_c)
        window._on_sample(dataclasses.replace(
            snapshot, first_reading=False, monotonic_ns=snapshot.monotonic_ns + 10**9,
            gpus=(dataclasses.replace(gpu, temp_c=gpu.temp_critical_c + 1),)))
        colours = [figure.colour for figure in window.home_page.gpu.nombre._figures]
        self.assertEqual(colours, [None, palette.crit, None])


if __name__ == "__main__":
    unittest.main()
