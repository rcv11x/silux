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

RATE = json.loads(cputest.REFERENCE.read_text())["tables"][TABLE]["all"]


def standard(score: float = 987.0, threads: str = "all", **changes) -> cputest.Result:
    """A clean standard test that scores `score`."""
    base = json.loads(cputest.REFERENCE.read_text())["tables"][TABLE][threads]
    fields = dict(timestamp=1764855900.0, threads_asked=threads,
                  seconds_asked=cputest.STANDARD_S, rate=base * score / 1000,
                  rays_per_s=5e7 * score / 1000, table=TABLE, checked=900,
                  brand="AMD Ryzen 7 5800X3D 8-Core Processor", logical=16, cpus_allowed=16,
                  curve=(2.0e9, 2.1e9, 2.05e9), clock_curve=(4400.0, 4390.0, 4410.0))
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
            self.assertIn(_(key).split(" ·")[0], _("cputest.help.length"))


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

        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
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

    def test_starting_again_brings_the_grain_back(self):
        view, _scaled, _tile = self.view(arrived={0, 1, 2})
        view.crossfade()
        self.assertEqual(view.arrived, set())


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
        self.assertEqual([figure for _name, figure, _mine in rows],
                         [900.0, 800.0, 750.0, 700.0, 600.0, 500.0])
        self.assertEqual([name for name, _figure, mine in rows if mine], ["AMD Ryzen 7 5800X3D"])

    def test_each_bar_goes_under_its_name_and_figure_this_one_in_the_accent(self):
        from PySide6.QtGui import QFontMetrics

        section = self.mounted(FIVE, [standard(750.0)])
        bars = section.ranking
        image = bars.grab().toImage()
        step = bars._row_height()
        line = QFontMetrics(bars._font).height()
        mine = next(row for row, (_n, _f, is_mine) in enumerate(bars._rows) if is_mine)
        accent, line_colour = self.palette.q("accent").name(), self.palette.q("line").name()
        for row in range(len(bars._rows)):
            bar_y = round(row * step + line + 3 + bars._bar_height() / 2)
            colour = image.pixelColor(4, bar_y).name()
            with self.subTest(row=row):
                self.assertEqual(colour, accent if row == mine else line_colour)
        # The longest bar goes across the whole width.
        self.assertEqual(image.pixelColor(bars.width() - 3, round(line + 3 + bars._bar_height() / 2))
                         .name(), line_colour)

    def test_a_test_that_isnt_comparable_isnt_set_beside_them(self):
        quick = standard(750.0, seconds_asked=cputest.QUICK_S)
        section = self.mounted(FIVE, [quick])
        self.assertTrue(section.ranking_card.isVisibleTo(section))
        self.assertFalse(any(mine for _name, _figure, mine in section.ranking._rows))


if __name__ == "__main__":
    unittest.main()
