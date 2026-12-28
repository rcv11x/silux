"""What the processor test's tab adds around the picture, mounted for real:
the «?» of its choices, the share of the reference machine, the dot of a
preferred core, the latest result under the picture, the earlier tests, the
grain and the comparison."""

import dataclasses
import json
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import cpu_ranking, cputest, render
from silux.i18n import _
from tests.test_cpu_ranking import FIVE, TABLE
from tests.test_cputest_page import Case
from tests.test_equipos import EQUIPOS, shared_snapshot


def standard(score: float = 987.0, threads: str = "all", **changes) -> cputest.Result:
    """A clean standard test that scores `score`, made at rest."""
    base = json.loads(cputest.REFERENCE.read_text())["tables"][TABLE][threads]
    fields = dict(timestamp=1764855900.0, threads_asked=threads,
                  seconds_asked=cputest.STANDARD_S, rate=base * score / 1000,
                  rays_per_s=5e7 * score / 1000, table=TABLE, checked=900,
                  brand="AMD Ryzen 7 5800X3D 8-Core Processor", logical=16, cpus_allowed=16,
                  curve=(2.0e9, 2.1e9, 2.05e9), clock_curve=(4400.0, 4390.0, 4410.0),
                  background_pct=0.8, background_peak_pct=1.4)
    fields.update(changes)
    return cputest.Result(**fields)


class TestTheHelp(Case):
    def test_the_test_and_its_length_say_what_their_options_are(self):
        section = self.section()
        self.assertEqual(section.test_help.toolTip(), _("cputest.help.test"))
        self.assertEqual(section.length_help.toolTip(), _("cputest.help.length"))
        for mark in (section.test_help, section.length_help):
            self.assertTrue(mark.isVisibleTo(section))
        # Every length the list offers is explained.
        for key in ("cputest.length.quick", "cputest.length.standard",
                    "cputest.length.stability"):
            self.assertIn(_(key).split(" (")[0], _("cputest.help.length"))


class TestTheShareOfTheReference(Case):
    def test_a_result_says_its_share_of_the_reference_machine(self):
        section = self.section()
        section._show_results((standard(527.0),))
        self.assertEqual(section.result_panel.versus.text(),
                         _("cputest.versus").format(pct="53 %", machine="AMD Ryzen 7 5800X3D"))
        self.assertTrue(section.result_panel.versus.isVisibleTo(section))

    def test_without_a_score_nothing(self):
        section = self.section()
        section._show_results((standard(table="0ld"),))
        self.assertEqual(render.cpu_test_versus(standard(table="0ld")), "")
        self.assertFalse(section.result_panel.versus.isVisibleTo(section))


class TestThePreferredCores(Case):
    def test_each_thread_of_a_preferred_core_gets_its_dot(self):
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        preferred = render.best_core_ids(snapshot.cpu.logical)
        self.assertTrue(preferred)
        section = self.section()
        section.apply(snapshot)
        mosaic = section.cores_panel.mosaic
        with mock.patch.object(type(mosaic), "_paint_preferred") as dot:
            mosaic.repaint()
        marked = {mosaic._cell(index).topLeft().toTuple()
                  for index, logical in enumerate(mosaic._cpus) if logical.core_id in preferred}
        self.assertEqual(len(marked), 2 * len(preferred))
        self.assertEqual({call.args[1].topLeft().toTuple() for call in dot.call_args_list},
                         marked)

    def test_the_dot_is_in_the_accent_chosen(self):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.cputest import CoreMosaic

        snapshot = shared_snapshot(EQUIPOS / "5800x3d-noviembre")
        palette = theme.tinted(theme.DARK, "green")
        mosaic = CoreMosaic(palette, Preferences().normalized())
        self.addCleanup(mosaic.deleteLater)
        mosaic.resize(400, 200)
        mosaic.set_cpus(snapshot)
        image = mosaic.grab().toImage()
        index = next(i for i, logical in enumerate(mosaic._cpus)
                     if logical.core_id in mosaic._preferred)
        cell = mosaic._cell(index)
        radius = max(2.0, mosaic.side * 0.09)
        centre = image.pixelColor(round(cell.right() - radius - 3), round(cell.top() + radius + 3))
        self.assertEqual(centre.name(), palette.q("accent").name())
        # Over a square full of the accent, the colour of its number, not
        # the accent: in the accent it went into the square.
        busy = [dataclasses.replace(logical, usage_percent=100.0) for logical in snapshot.cpu.logical]
        mosaic.set_cpus(dataclasses.replace(
            snapshot, cpu=dataclasses.replace(snapshot.cpu, logical=tuple(busy))))
        image = mosaic.grab().toImage()
        full = image.pixelColor(round(cell.right() - radius - 3), round(cell.top() + radius + 3))
        self.assertEqual(full.name(), palette.q("bg").name())
        self.assertEqual(mosaic.dot_colour(0.4).name(), palette.q("ink").name())
        # Its clock is in what its square says under the pointer.
        tip = mosaic.tip(index)
        self.assertIn(render.hz(mosaic._cpus[index].freq_hz, 2), tip)
        self.assertIn(_("cputest.cell.preferred"), tip)


class TestTheLatestResult(Case):
    def test_hidden_until_there_is_a_measured_test(self):
        section = self.section()
        self.assertFalse(section.last_card.isVisibleTo(section))

    def test_under_the_picture_its_curves_and_when_without_its_figures(self):
        from PySide6.QtWidgets import QLabel

        latest = standard(1010.0, "one", timestamp=2.0)
        cputest.save_history([latest, standard(987.0)])
        section = self.section()
        # As tall as it asks, as in the page that scrolls it.
        section.resize(section.width(), 2400)
        self.app.processEvents()
        card = section.last_card
        self.assertTrue(card.isVisibleTo(section))
        self.assertEqual(card.when.text(), render.cpu_test_last_when(latest))
        # Its figures are in «Resultado» and the list: not again here.
        said = " ".join(label.text() for label in card.findChildren(QLabel))
        for figure in (render.cpu_test_points(1010.0), render.cpu_test_versus(latest)):
            self.assertNotIn(figure, said)
        # Under the picture, as wide as it, beside the panel.
        self.assertTrue(section.stage.wide)
        view = section.view.geometry()
        self.assertEqual(card.geometry().left(), view.left())
        self.assertEqual(card.geometry().width(), view.width())
        self.assertGreater(card.geometry().top(), view.bottom())
        self.assertGreaterEqual(section.stage.height(), card.geometry().bottom())

    def test_the_report_writes_its_figures(self):
        """The report's window ran no test, so «Resultado» is hidden, and
        the whole test goes at the end only for a standard one: a 1-minute
        test wrote its card as «Rayos por segundo Reloj» and nothing else."""
        from silux.ui import full_report

        latest = dataclasses.replace(
            standard(69.0, seconds_asked=60.0, temperature_peak_c=48.0),
            threads=(cputest.Thread(cpu=0, units=10, rate=1.0, mhz=2790.0),
                     cputest.Thread(cpu=1, units=10, rate=1.0, mhz=2800.0)))
        cputest.save_history([latest])
        report = full_report.build(shared_snapshot(EQUIPOS / "celeron-g3900-kernel7"),
                                   sections=["benchmark"])
        card = report.split(f"### {_('cputest.last.title')}\n", 1)[1].split("\n## ", 1)[0]
        lines = [line for line in card.splitlines() if line.strip()]
        self.assertEqual(lines, [
            render.cpu_test_last_when(latest),
            f"{render.cpu_test_points(69.0)} · {render.rays_per_second(latest.rays_per_s)}",
            render.cpu_test_versus(latest),
            render.cpu_test_what(latest),
            render.cpu_test_held(latest),
        ])
        self.assertIn("48", lines[-1])
        self.assertIn(render.hz(2795.0e6, 2), lines[-1])

    def test_its_curves_are_the_rays_and_the_clock_of_the_test(self):
        result = standard(987.0)
        cputest.save_history([result])
        card = self.section().last_card
        self.assertEqual(card.rays._values, list(cputest.rays_curve(result)))
        self.assertAlmostEqual(card.rays._values[0] / result.curve[0],
                               result.rays_per_s / result.rate)
        self.assertEqual(card.clock._values, list(result.clock_curve))
        self.assertEqual(card.rays.axis()[-1], render.clock(30))

    def test_under_everything_when_the_panel_goes_under_the_picture(self):
        cputest.save_history([standard()])
        section = self.section(width=700)
        self.assertFalse(section.stage.wide)
        self.assertGreater(section.last_card.geometry().top(),
                           section.stage.side.geometry().bottom())


def move_to(widget, x: float, y: float) -> None:
    """The pointer over `widget`, at `x`, `y`, as Qt sends it."""
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication

    at = QPointF(x, y)
    QApplication.sendEvent(widget, QMouseEvent(
        QEvent.Type.MouseMove, at, widget.mapToGlobal(at), Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))


class TestTheCurvesReading(Case):
    """One widget for every curve of the test: under the pointer, the
    instant and its value; a dot on the lowest and the highest point."""

    RAYS = [4.0e7, 4.6e7, 5.0e7, 4.8e7, 4.2e7, 4.9e7]

    def curve(self, values=None, **kwargs):
        from silux.ui.pages.cputest import RateCurve

        curve = RateCurve(self.palette, **kwargs)
        self.addCleanup(curve.deleteLater)
        values = self.RAYS if values is None else values
        curve.set_values(values, len(values) * 1.0)
        curve.resize(600, 160)
        curve.show()
        self.app.processEvents()
        return curve

    def x_of(self, curve, index: int) -> float:
        plot = curve._plot()
        return plot.left() + (index + 1) * curve._step_px(plot)

    def test_the_pointer_reads_the_point_under_it_with_its_time(self):
        curve = self.curve()
        heard = []
        curve.hovered.connect(heard.append)
        for index in (0, 2, 5):
            move_to(curve, self.x_of(curve, index), 20)
            with self.subTest(index=index):
                self.assertEqual(curve.hover, index)
                self.assertEqual(curve.reading(), render.cpu_test_curve_reading(
                    index + 1.0, render.rays_per_second(self.RAYS[index])))
        self.assertEqual(heard, [1.0, 3.0, 6.0])
        # Left of the curve, over its values, nothing to read.
        move_to(curve, 2, 20)
        self.assertIsNone(curve.hover)
        move_to(curve, self.x_of(curve, 1), 20)
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QApplication
        QApplication.sendEvent(curve, QEvent(QEvent.Type.Leave))
        self.assertIsNone(curve.hover)
        self.assertEqual(heard[-1], None)

    def test_during_the_warm_up_it_says_so(self):
        curve = self.curve()
        curve.set_values(self.RAYS, 10.0, warmup_s=4.0)
        move_to(curve, self.x_of(curve, 1), 20)
        self.assertTrue(curve.reading().startswith(_("cputest.warming")))
        move_to(curve, self.x_of(curve, 5), 20)
        self.assertTrue(curve.reading().startswith(render.clock(2)))

    def test_beyond_what_the_running_test_has_drawn_nothing(self):
        curve = self.curve()
        curve.set_values(self.RAYS, 60.0)
        move_to(curve, self.x_of(curve, 30), 20)
        self.assertIsNone(curve.hover)

    def test_painted_the_point_read_and_the_dots_on_the_lowest_and_the_highest(self):
        curve = self.curve()
        self.assertEqual(curve.extremes(), (0, 2))
        image = curve.grab().toImage()
        plot = curve._plot()
        low, high = curve.scale()

        def at(index):
            y = plot.bottom() - (self.RAYS[index] - low) / (high - low) * plot.height()
            return round(self.x_of(curve, index)), round(y)

        accent = self.palette.q("accent")
        surface = self.palette.q("surface")
        # Hollow: the surface inside, a ring of the accent around it.
        for index in curve.extremes():
            x, y = at(index)
            with self.subTest(extreme=index):
                self.assertEqual(image.pixelColor(x, y).name(), surface.name())
        move_to(curve, self.x_of(curve, 3), 20)
        image = curve.grab().toImage()
        x, y = at(3)
        self.assertEqual(image.pixelColor(x, y).name(), accent.name())

    def test_the_marks_of_a_slow_processor_tell_themselves_apart(self):
        """A Raspberry Pi 3 B+'s 1.3 million rays a second had «1 M» three
        times beside its curve, in the result and in the latest one."""
        for rays, marks in ((1.3e6, ["1.0 M", "1.2 M", "1.4 M"]),
                            (0.33e6, ["0.26 M", "0.31 M", "0.35 M"]),
                            (3.4e6, ["2.7 M", "3.1 M", "3.6 M"])):
            with self.subTest(rays=rays):
                self.assertEqual(self.curve([rays] * 6)._ticks(), marks)
        # Nothing done in a whole curve, which no figure tells apart.
        self.assertEqual(self.curve([0.0] * 6)._ticks(), ["0 M"] * 3)

    def test_and_those_of_a_faster_one_are_whole(self):
        """As they were, from the slowest that never repeated one: 8 million."""
        for rays in (8e6, 12e6, 50e6, 888e6):
            curve = self.curve([rays] * 6)
            low, high = curve.scale()
            with self.subTest(rays=rays):
                self.assertEqual(curve._ticks(), [
                    f"{value / 1e6:.0f} M" for value in (low, (low + high) / 2, high)])
        self.assertEqual(self.curve()._ticks(), ["32 M", "42 M", "52 M"])
        # The clock's, which had two decimals already.
        card = self.section().last_card
        card.clock.set_values([4400.0, 4390.0], 20.0, step_s=10.0)
        self.assertEqual(card.clock._ticks(), ["3.51 GHz", "4.07 GHz", "4.62 GHz"])

    def test_a_flat_curve_has_no_dots(self):
        self.assertEqual(self.curve([5e7] * 6).extremes(), ())

    def test_the_latest_result_reads_both_curves_at_the_same_instant(self):
        result = standard(987.0, curve=(2.0e9, 2.1e9, 2.05e9, 2.2e9),
                          clock_curve=(4400.0, 4390.0, 4410.0, 4380.0))
        cputest.save_history([result])
        card = self.section().last_card
        move_to(card.rays, self.x_of(card.rays, 2), 20)
        self.assertEqual(card.rays.hover, 2)
        self.assertEqual(card.clock.hover, 2)
        self.assertEqual(card.clock.reading(), render.cpu_test_curve_reading(
            card.clock.seconds_at(2), render.cpu_test_clock_tick(4410.0)))
        move_to(card.clock, self.x_of(card.clock, 0), 20)
        self.assertEqual(card.rays.hover, 0)
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QApplication
        QApplication.sendEvent(card.clock, QEvent(QEvent.Type.Leave))
        self.assertIsNone(card.rays.hover)

    def test_the_result_and_the_rate_now_are_the_same_widget(self):
        from silux.ui.pages.cputest import RateCurve

        section = self.section()
        for curve in (section.result_panel.curve, section.cores_panel.curve,
                      section.last_card.rays, section.last_card.clock):
            self.assertIs(type(curve), RateCurve)


class TestTheEarlierTests(Case):
    def test_the_figure_ends_on_the_right_edge_under_the_picture_too(self):
        cputest.save_history([standard(987.0), standard(986.0, timestamp=1.0)])
        for width in (1400, 700):
            section = self.section(width=width)
            table = section.history
            table.widget().layout().activate()
            self.app.processEvents()
            figure = table.widget().layout().itemAtPosition(1, 2).widget()
            with self.subTest(width=width, under=not section.stage.wide):
                right = figure.mapTo(table.viewport(), figure.rect().topRight()).x()
                self.assertAlmostEqual(right, table.viewport().width() - 1, delta=2)
                self.assertTrue(figure.isVisibleTo(table))


class TestTheGrain(Case):
    """Where no tile has arrived since the picture started, grain, not
    black; drawn when the picture is scaled again, never at each repaint."""

    def view(self, arrived):
        from silux.ui.renderview import RenderView
        from tests.test_cputest_page import HEIGHT, TILE, WIDTH, paint_tile

        picture = cputest.Picture(WIDTH, HEIGHT)
        self.addCleanup(picture.close)
        paint_tile(picture, 0, (0, 0, 255))
        view = RenderView(self.palette)
        self.addCleanup(view.deleteLater)
        view.resize(WIDTH, HEIGHT)
        view.show()
        view.set_picture(picture, TILE, arrived)
        self.app.processEvents()
        return view, view._scaled_picture(), TILE

    def test_the_tiles_still_missing_are_grain(self):
        view, scaled, tile = self.view(arrived={0})
        self.assertEqual(scaled.pixelColor(tile // 2, tile // 2).name(), "#ff0000")
        missing = {scaled.pixelColor(x, y).name()
                   for x in range(tile, 2 * tile) for y in range(tile)}
        self.assertGreater(len(missing), 10)
        self.assertNotIn("#ff0000", missing)
        # A tile that arrives is counted, and scaled over its grain.
        view.show_progress((1,), {})
        self.assertIn(1, view.arrived)

    def test_with_a_picture_that_is_all_there_no_grain(self):
        _view, scaled, tile = self.view(arrived=None)
        self.assertEqual({scaled.pixelColor(x, y).name()
                          for x in range(tile, 2 * tile) for y in range(tile)}, {"#000000"})

    def test_it_costs_nothing_at_a_repaint(self):
        from silux.ui import renderview

        view, _scaled, _tile = self.view(arrived=set())
        with mock.patch.object(renderview, "grain", wraps=renderview.grain) as made:
            view.repaint()
        made.assert_not_called()


class TestTheComparison(Case):
    def mounted(self, entries, history=()):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = pathlib.Path(folder.name) / "table.json"
        cpu_ranking.save(entries, path)
        cputest.save_history(list(history))
        patcher = mock.patch.object(cpu_ranking, "TABLE", path)
        patcher.start()
        self.addCleanup(patcher.stop)
        return self.section()

    def test_with_fewer_than_five_processors_when_it_comes_and_the_report(self):
        section = self.mounted(FIVE[:4], [standard()])
        self.assertTrue(section.ranking_card.isVisibleTo(section))
        self.assertFalse(section.ranking.isVisibleTo(section))
        self.assertTrue(section.ranking_empty.isVisibleTo(section))
        self.assertIn(str(cpu_ranking.MIN_PROCESSORS), section.ranking_empty.text())
        self.assertTrue(section.send_report.isVisibleTo(section))
        asked = []
        section.send_report_requested.connect(lambda: asked.append(True))
        section.send_report.click()
        self.assertEqual(asked, [True])

    def test_with_five_this_machine_among_them_in_the_accent(self):
        section = self.mounted(FIVE, [standard(750.0)])
        self.assertTrue(section.ranking_card.isVisibleTo(section))
        self.assertFalse(section.ranking_empty.isVisibleTo(section))
        self.assertFalse(section.send_report.isVisibleTo(section))
        rows = section.ranking._rows
        self.assertEqual([figure for _name, figure, _mine, _laptop in rows],
                         [900.0, 800.0, 750.0, 700.0, 600.0, 500.0])
        self.assertEqual([name for name, _figure, mine, _laptop in rows if mine],
                         ["AMD Ryzen 7 5800X3D"])

    def test_each_bar_goes_beside_its_name_and_figure_this_one_in_the_accent(self):
        """One line a processor (December 2026): its bar between the names'
        column and the figures', all starting and ending together."""
        section = self.mounted(FIVE, [standard(750.0)])
        bars = section.ranking
        image = bars.grab().toImage()
        mine = next(row for row, (_n, _f, is_mine, _l) in enumerate(bars._rows) if is_mine)
        accent, line_colour = self.palette.q("accent").name(), self.palette.q("line").name()
        for row in range(len(bars._rows)):
            track = bars._track(row)
            colour = image.pixelColor(round(track.left()) + 4, round(track.center().y())).name()
            with self.subTest(row=row):
                self.assertEqual(colour, accent if row == mine else line_colour)
        # The longest bar goes across the whole track.
        top = bars._track(0)
        self.assertEqual(image.pixelColor(round(top.right()) - 3, round(top.center().y())).name(),
                         line_colour)

    def test_this_machines_processor_in_the_table_is_one_row_its_own(self):
        """Two 5800X3D showed, 987 from the table and 985 this machine's
        (December 2026): one row, this machine's in the accent, and the
        table's figure on hover and in the report."""
        from tests.test_cpu_ranking import entry

        table = FIVE + [entry("AMD Ryzen 7 5800X3D 8-Core Processor", 987.0)]
        section = self.mounted(table, [standard(985.0)])
        bars = section.ranking
        x3d = [(round(figure), mine) for name, figure, mine, _laptop in bars._rows
               if "5800X3D" in name]
        self.assertEqual(x3d, [(985, True)])
        row = next(row for row, (_n, _f, mine, _l) in enumerate(bars._rows) if mine)
        tip = bars.tip_at((row + 0.5) * bars._row_height())
        self.assertEqual(tip, render.cpu_ranking_in_table(987.0, 1))
        self.assertIn("987", tip)
        last = len(bars._rows) - 1
        self.assertNotEqual(last, row)
        self.assertEqual(bars.tip_at((last + 0.5) * bars._row_height()), "")
        self.assertIn(tip, "\n".join(bars.report_lines()))

    def test_a_test_that_isnt_comparable_isnt_set_beside_them(self):
        quick = standard(750.0, seconds_asked=cputest.QUICK_S)
        section = self.mounted(FIVE, [quick])
        self.assertTrue(section.ranking_card.isVisibleTo(section))
        self.assertFalse(any(mine for _name, _figure, mine, _laptop in section.ranking._rows))


if __name__ == "__main__":
    unittest.main()
