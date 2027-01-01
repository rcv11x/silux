"""The processor test in Performance, mounted for real: the picture over the
shared memory with a frame on each CPU's tile, the header that says what
will run, the cores or the result beside the picture, the large view and
one test at a time. What runs the native module is skipped where this
branch's isn't installed, and runs on two CPUs."""

import dataclasses
import time
import unittest
from unittest import mock

from PySide6.QtCore import QEvent, QPoint, QRectF

from silux import cputest, i18n, render
from silux.i18n import _
from tests.qt import app
from tests.test_equipos import EQUIPOS, shared_snapshot

NATIVE = cputest.native_module()
WIDTH, HEIGHT, TILE = 1280, 720, 40


def wait(condition, seconds: float = 30.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app().processEvents()
        if condition():
            return True
        time.sleep(0.02)
    return condition()


def paint_tile(picture, tile: int, bgr: tuple[int, int, int]) -> None:
    """One tile of the picture in one colour, as the child writes it: blue,
    green, red and 255."""
    columns = WIDTH // TILE
    left, top = (tile % columns) * TILE, (tile // columns) * TILE
    for row in range(top, top + TILE):
        start = (row * WIDTH + left) * 4
        picture.memory[start:start + TILE * 4] = bytes((*bgr, 255)) * TILE


def _hotter(snapshot, degrees: float):
    cpu = dataclasses.replace(snapshot.cpu, package_temp_c=snapshot.cpu.temperature_c + degrees)
    return dataclasses.replace(snapshot, cpu=cpu)


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from silux.ui import theme

        cls.app = app()
        theme.apply(cls.app, "dark", "normal")
        cls.palette = theme.palette_for(cls.app, "dark")

    def setUp(self):
        cputest.clear_history()
        self.addCleanup(cputest.clear_history)

    def section(self, run=None, width: int = 1400):
        from silux.settings import Preferences
        from silux.ui.pages.cputest import CpuTestSection

        section = CpuTestSection(self.palette, Preferences().normalized(), run=run)
        self.addCleanup(section.deleteLater)
        section.resize(width, 1000)
        section.show()
        self.app.processEvents()
        return section

    def finish(self, section) -> None:
        """Whatever a test left running ends before the next."""
        section.stop()
        self.assertTrue(wait(lambda: not section.running))


class TestTheView(Case):

    def view(self, clock=None):
        from silux.ui.renderview import RenderView

        picture = cputest.Picture(WIDTH, HEIGHT)
        self.addCleanup(lambda: picture.memory.closed or picture.close())
        view = RenderView(self.palette) if clock is None else RenderView(self.palette, clock=clock)
        self.addCleanup(view.deleteLater)
        view.resize(640, 360)
        view.set_picture(picture, TILE)
        view.show()
        return view, picture

    def colour(self, view, x: int, y: int):
        from PySide6.QtGui import QColor

        self.app.processEvents()
        return QColor(view.grab().toImage().pixel(x, y))

    def test_it_keeps_the_pictures_proportions(self):
        view, _picture = self.view()
        self.assertTrue(view.hasHeightForWidth())
        self.assertEqual(view.heightForWidth(1280), 720)
        self.assertEqual(view.heightForWidth(640), 360)
        self.assertEqual(view.widthForHeight(360), 640)

    def test_what_the_child_writes_is_there_at_the_next_repaint(self):
        view, picture = self.view()
        # At half size, tile 0 is the top left 20 by 20 pixels, tile 1 the
        # next 20.
        paint_tile(picture, 0, (0, 0, 255))
        view.show_progress((0,), {})
        red = self.colour(view, 10, 10)
        self.assertEqual((red.red(), red.green(), red.blue()), (255, 0, 0))
        # Written after the image was made: the same memory, no copy.
        paint_tile(picture, 1, (0, 255, 0))
        view.show_progress((1,), {})
        green = self.colour(view, 30, 10)
        self.assertEqual((green.red(), green.green(), green.blue()), (0, 255, 0))

    def test_each_cpu_has_a_frame_in_the_accent_on_its_tile(self):
        from PySide6.QtCore import QPoint

        view, _picture = self.view()
        accent = self.palette.q("accent")
        # Tile 100 is the fifth of the fourth row: from (80, 60), 20 wide.
        # Its top left corner's arm goes down from there.
        view.show_progress((), {7: 100})
        self.assertEqual(self.colour(view, 80, 62).rgb(), accent.rgb())
        # It moves on to the next tile: what is repainted is where it was
        # and where it is, nothing else.
        with mock.patch.object(view, "update") as update:
            view.show_progress((), {7: 101})
            view.flush()
        region = update.call_args.args[0]
        self.assertTrue(region.contains(QPoint(80, 62)) and region.contains(QPoint(100, 62)))
        self.assertFalse(region.contains(QPoint(300, 300)))
        self.assertEqual(self.colour(view, 100, 62).rgb(), accent.rgb())

    def test_the_frame_a_cpu_left_stays_a_moment_and_fades_out(self):
        from silux.ui import renderview

        now = [100.0]
        view, _picture = self.view(clock=lambda: now[0])
        accent = self.palette.q("accent")
        view.show_progress((), {7: 100})
        view.show_progress((), {7: 101})
        self.assertEqual(set(view.fading), {(7, 100)})
        # Still there, a little dimmer, without its number.
        left = self.colour(view, 80, 62)
        self.assertNotEqual(left.rgb(), self.colour(view, 300, 300).rgb())
        self.assertLess(abs(left.blue() - accent.blue()), 120)
        # Half way through the fade, dimmer still; at the end, gone.
        now[0] += renderview.HOLD_S + renderview.FADE_S / 2
        half = self.colour(view, 80, 62)
        self.assertNotEqual(half.rgb(), left.rgb())
        now[0] += renderview.FADE_S
        view._fade()
        self.assertEqual(view.fading, {})
        self.assertFalse(view._timer.isActive())

    def test_a_cpu_leaves_only_its_last_few_frames_behind(self):
        from silux.ui import renderview

        now = [0.0]
        view, _picture = self.view(clock=lambda: now[0])
        for tile in range(10):
            now[0] += 0.01
            view.show_progress((), {3: tile, 4: 200 + tile})
        self.assertEqual(sorted(tile for cpu, tile in view.fading if cpu == 3),
                         list(range(9 - renderview.TRAIL, 9)))
        self.assertEqual(len(view.fading), 2 * renderview.TRAIL)
        self.assertTrue(view._timer.isActive())

    def test_a_wrong_unit_keeps_a_red_frame_with_its_cpu(self):
        view, _picture = self.view()
        crit = self.palette.q("crit")
        view.show_progress((), {5: 100}, {100: 5})
        self.assertEqual(self.colour(view, 80, 62).rgb(), crit.rgb())
        # Long after its CPU moved on.
        view.show_progress((), {5: 300})
        view.show_progress((), {5: 301})
        self.assertEqual(view.wrong, {100: 5})
        self.assertEqual(self.colour(view, 80, 62).rgb(), crit.rgb())

    def test_a_frame_at_the_edge_stays_on_the_picture(self):
        view, _picture = self.view()
        # Taller than the picture: 20 pixels of nothing above and below it.
        view.resize(640, 400)
        view.show_progress((), {7: 0})
        # The corner's arm down the left edge: on the picture, not over it.
        outside = self.colour(view, 0, 19)
        self.assertEqual(outside.rgb(), self.palette.q("surface_alt").rgb())
        self.assertEqual(self.colour(view, 0, 24).rgb(), self.palette.q("accent").rgb())

    def test_a_picture_whose_memory_went_is_no_longer_read(self):
        view, picture = self.view()
        paint_tile(picture, 0, (0, 0, 255))
        picture.close()
        # Reading unmapped memory would bring the process down here.
        background = self.colour(view, 10, 10)
        self.assertEqual(background.rgb(), self.palette.q("surface_alt").rgb())

    def test_hidden_it_paints_nothing_and_keeps_where_each_cpu_is(self):
        view, _picture = self.view()
        view.hide()
        with mock.patch.object(view, "update") as update:
            view.show_progress((3, 4), {2: 9})
            view.show_progress((5,), {2: 10})
        update.assert_not_called()
        self.assertEqual(view.active, {2: 10})
        # Nor does a frame that fades wake it.
        self.assertFalse(view._timer.isActive())

    def test_before_any_test_the_finished_scene_dimmed_with_its_line(self):
        from silux.ui.pages.cputest import teaser_image
        from silux.ui.renderview import RenderView

        view = RenderView(self.palette)
        self.addCleanup(view.deleteLater)
        view.resize(640, 360)
        view.show()
        empty = self.colour(view, 20, 20)
        self.assertEqual(empty.rgb(), self.palette.q("surface_alt").rgb())
        image = teaser_image()
        self.assertFalse(image.isNull())
        self.assertEqual((image.width(), image.height()), (WIDTH, HEIGHT))
        view.set_teaser(image, "Pulsa Empezar")
        corner = self.colour(view, 20, 20)
        self.assertNotEqual(corner.rgb(), empty.rgb())
        # Dimmed: darker than the scene itself there.
        scene = image.scaled(640, 360).pixelColor(20, 20)
        self.assertLess(corner.lightness(), scene.lightness())
        # And the line on a dark plate, in the middle: somewhere between its
        # letters, darker than the veiled scene around it.
        plate = [self.colour(view, 320, y) for y in range(165, 196, 2)]
        self.assertLess(min(c.lightness() for c in plate), 30)

    def test_the_veil_is_the_same_dark_one_in_either_theme(self):
        from silux.ui import theme
        from silux.ui.pages.cputest import teaser_image
        from silux.ui.renderview import RenderView

        seen = []
        for name in ("dark", "light"):
            view = RenderView(theme.palette_for(self.app, name))
            self.addCleanup(view.deleteLater)
            view.resize(640, 360)
            view.set_teaser(teaser_image(), "")
            view.show()
            seen.append(self.colour(view, 20, 20).rgb())
        self.assertEqual(seen[0], seen[1])

    def test_on_black_the_picture_goes_alone_with_h(self):
        view, _picture = self.view()
        from PySide6.QtGui import QColor

        view.resize(640, 400)
        view.set_backdrop(QColor(0, 0, 0))
        self.assertEqual(self.colour(view, 5, 5).rgb(), QColor(0, 0, 0).rgb())
        view.set_captions("Silux · Render", "0:10 de 5:00")
        view.show_progress((), {7: 0})
        framed = self.colour(view, 0, 24)
        view.set_overlays(False)
        self.assertNotEqual(self.colour(view, 0, 24).rgb(), framed.rgb())
        view.set_overlays(True)
        self.assertEqual(self.colour(view, 0, 24).rgb(), framed.rgb())

    def test_a_number_stays_in_its_tile_clear_of_the_captions_or_isnt_drawn(self):
        view, _picture = self.view()
        view.set_captions("Silux · Render · AMD Ryzen 7 5800X3D · 8 núcleos / 16 hilos · Todos",
                          "0:10 de 5:00 · vuelta 3 · 6 673 comprobaciones")
        for size in ((720, 405), (1280, 720), (1920, 1080)):
            view.resize(*size)
            captions = [box for box in view._caption_boxes() if not box.isEmpty()]
            for tile in range(32 * 18):
                label = view._label_box(15, tile)
                if label.isEmpty():
                    continue
                # Its own tile's: moved under a caption, it read as the next
                # row's.
                self.assertTrue(view._tile_box(tile).contains(label.center()), (size, tile))
                self.assertFalse(any(label.intersects(box) for box in captions), (size, tile))

    def test_a_number_under_a_caption_goes_to_the_other_end_of_its_tile(self):
        view, _picture = self.view()
        # Tiles of 60 px: room at their other end.
        view.resize(1920, 1080)
        view.set_captions("Silux · Render · AMD Ryzen 7 5800X3D", "0:10 de 5:00 · vuelta 3")
        top, _bottom = view._caption_boxes()
        tile = view._tile_box(1)
        self.assertTrue(top.intersects(QRectF(tile.center().x() - 5, tile.center().y() - 5,
                                              10, 10)))
        label = view._label_box(2, 1)
        self.assertFalse(label.isEmpty())
        self.assertFalse(label.intersects(top))
        self.assertGreater(label.center().y(), tile.center().y())

    def test_a_number_never_goes_under_a_caption(self):
        view, _picture = self.view()
        view.set_captions("Silux · Render · AMD Ryzen 7 5800X3D", "0:10 de 5:00 · vuelta 3")
        top, bottom = view._caption_boxes()
        # Tile 1 is under the top caption; the last row's middle, under the
        # bottom one.
        for cpu, tile in ((2, 1), (3, 32 * 17 + 16)):
            label = view._label_box(cpu, tile)
            self.assertFalse(label.intersects(top) or label.intersects(bottom), (cpu, tile))

    def test_a_cpu_under_the_pointer_lights_its_frame(self):
        view, _picture = self.view()
        # Full size: tile 100 is (160, 120) to (200, 160); (170, 150) is in
        # it, clear of its corners and of its number.
        view.resize(1280, 720)
        view.show_progress((), {7: 100, 8: 200})
        plain = self.colour(view, 170, 150)
        with mock.patch.object(view, "update") as update:
            view.highlight(7)
        self.assertTrue(update.called)
        lit = self.colour(view, 170, 150)
        self.assertNotEqual(lit.rgb(), plain.rgb())
        view.highlight(None)
        self.assertEqual(self.colour(view, 170, 150).rgb(), plain.rgb())

    def test_words_over_the_picture_for_the_large_view(self):
        view, _picture = self.view()
        before = self.colour(view, 30, 15)
        view.set_captions("Silux · Render", "0:10 de 5:00")
        self.assertNotEqual(self.colour(view, 30, 15).rgb(), before.rgb())
        view.set_captions("", "")
        self.assertEqual(self.colour(view, 30, 15).rgb(), before.rgb())
        # They change with every report: only where they go is repainted.
        from PySide6.QtCore import QPoint

        view.set_captions("Silux · Render", "0:10 de 5:00")
        view.flush()
        with mock.patch.object(view, "update") as update:
            view.set_captions("Silux · Render", "0:11 de 5:00")
            view.flush()
        region = update.call_args.args[0]
        self.assertTrue(region.contains(QPoint(320, 350)))
        self.assertFalse(region.contains(QPoint(320, 180)))

    def test_reports_coming_fast_are_repainted_at_most_every_paint_ms(self):
        from silux.ui import renderview

        now = [100.0]
        view, picture = self.view(clock=lambda: now[0])
        self.app.processEvents()
        with mock.patch.object(view, "update") as update:
            # The child reports some fifteen times a second.
            for tile in range(10):
                paint_tile(picture, tile, (0, 0, 255))
                view.show_progress((tile,), {3: tile})
            self.app.processEvents()
            self.assertEqual(update.call_count, 1)
            # Until PAINT_MS have gone, what comes waits.
            view.show_progress((20,), {3: 20})
            self.app.processEvents()
            self.assertEqual(update.call_count, 1)
            self.assertTrue(view._flusher.isActive())
            self.assertGreater(view._flusher.remainingTime(), renderview.PAINT_MS / 2)
        # And nothing was lost: every tile is there at the next repaint.
        red = self.colour(view, 20 * 9 + 10, 10)
        self.assertEqual((red.red(), red.green(), red.blue()), (255, 0, 0))

    def test_a_repaint_copies_its_scaled_picture_and_scales_only_the_new_tiles(self):
        view, picture = self.view()
        self.colour(view, 0, 0)
        scaled = view._scaled
        self.assertIsNotNone(scaled)
        self.assertEqual((scaled.width(), scaled.height()), (640, 360))
        paint_tile(picture, 5, (0, 255, 0))
        view.show_progress((5,), {})
        green = self.colour(view, 20 * 5 + 10, 10)
        self.assertEqual((green.red(), green.green(), green.blue()), (0, 255, 0))
        # The same copy, with that tile scaled into it; not the whole again.
        self.assertIs(view._scaled, scaled)
        self.assertEqual(view._stale_tiles, set())
        # Another size is another copy.
        view.resize(1280, 720)
        self.colour(view, 0, 0)
        self.assertEqual((view._scaled.width(), view._scaled.height()), (1280, 720))

    def test_fading_frames_are_repainted_with_the_rest_at_most_every_paint_ms(self):
        from silux.ui import renderview

        now = [100.0]
        view, _picture = self.view(clock=lambda: now[0])
        self.app.processEvents()
        view.show_progress((), {3: 10})
        view.show_progress((), {3: 11})
        self.assertEqual(set(view.fading), {(3, 10)})
        view.flush()
        self.assertEqual(view._timer.interval(), renderview.PAINT_MS)
        with mock.patch.object(view, "update") as update:
            # A step of the fade right after a repaint waits for the next.
            now[0] += 0.05
            view._fade()
            update.assert_not_called()
            self.assertTrue(view._flusher.isActive())
            now[0] += renderview.PAINT_MS / 1000
            view.flush()
            update.assert_called_once()

    def test_a_frame_s_boxes_are_worked_out_once_for_each_size_and_captions(self):
        view, _picture = self.view()
        view.show_progress((), {3: 10, 4: 1})
        view.show_progress((), {3: 12, 4: 1})
        self.colour(view, 0, 0)
        label = view._label_box(4, 1)
        with mock.patch.object(view, "_caption_boxes", wraps=view._caption_boxes) as captions:
            # The child reports some fifteen times a second, and each report
            # and each repaint asks where every frame is.
            for _report in range(15):
                view.show_progress((), {3: 12, 4: 1})
                view.flush()
                self.colour(view, 0, 0)
            self.assertEqual(captions.call_count, 0)
        # Words over its tile move the number or leave it out; another size
        # moves it all.
        view.set_captions("Silux · Render · AMD Ryzen 7 5800X3D", "")
        self.assertNotEqual(view._label_box(4, 1), label)
        view.set_captions("", "")
        self.assertEqual(view._label_box(4, 1), label)
        view.resize(1280, 720)
        self.assertEqual(view._label_box(4, 1).center(), label.center() * 2)
        # A long test passes every CPU over every tile: the boxes kept don't
        # grow with it.
        from silux.ui import renderview

        with mock.patch.object(renderview, "FRAMES_KEPT", 8):
            for tile in range(40):
                view.show_progress((), {3: tile, 4: 100 + tile})
            self.assertLessEqual(len(view._frames), 8)

    def test_seen_again_it_reads_what_the_child_painted_meanwhile(self):
        view, picture = self.view()
        self.colour(view, 0, 0)
        view.hide()
        paint_tile(picture, 2, (255, 0, 0))
        view.show_progress((2,), {})
        view.show()
        blue = self.colour(view, 20 * 2 + 10, 10)
        self.assertEqual((blue.red(), blue.green(), blue.blue()), (0, 0, 255))


class TestTheLines(unittest.TestCase):

    def tearDown(self):
        i18n.set_language("es")

    def test_the_rate_in_millions_of_rays_or_that_it_is_coming(self):
        self.assertEqual(render.rays_per_second(41_230_000), "41.2 M rayos/s")
        self.assertEqual(render.rays_per_second(None), _("cputest.rate.pending"))
        i18n.set_language("en")
        self.assertEqual(render.rays_per_second(41_230_000), "41.2 M rays/s")

    def test_a_stopwatch(self):
        self.assertEqual([render.clock(s) for s in (0, 7.9, 127, 300, 1800)],
                         ["0:00", "0:07", "2:07", "5:00", "30:00"])

    def test_the_machine_its_threads_and_their_clocks(self):
        cpu = shared_snapshot(EQUIPOS / "5800x3d").cpu
        self.assertEqual(render.cpu_test_machine(cpu), "AMD Ryzen 7 5800X3D · 8 núcleos / 16 hilos")
        self.assertEqual([render.cpu_test_threads(kind, 16) for kind in ("all", "one", "both")],
                         ["Todos (16 hilos)", "Uno (1 hilo)", "Todos y uno"])
        clocks = [4_380_000_000, 4_450_000_000] + [4_400_000_000] * 14
        logical = tuple(dataclasses.replace(cell, freq_hz=hz)
                        for cell, hz in zip(cpu.logical, clocks))
        self.assertEqual(render.cpu_test_cores(dataclasses.replace(cpu, logical=logical)),
                         "16 hilos · 4.40 GHz de media · mín. 4.38 · máx. 4.45")

    def test_the_bar_of_a_test_under_way_says_the_threads_once(self):
        cpu = shared_snapshot(EQUIPOS / "5800x3d").cpu
        plan = cputest.make_plan(range(16), seconds=300.0)
        self.assertEqual(render.cpu_test_focus(cpu, plan),
                         "AMD Ryzen 7 5800X3D · Render · Todos (16 hilos) · Estándar (5 min)")

    def test_the_package_says_a_dash_for_what_it_doesnt_know(self):
        cpu = shared_snapshot(EQUIPOS / "5800x3d").cpu
        unknown = dataclasses.replace(cpu, package_temp_c=None, types=tuple(
            dataclasses.replace(kind, temp_c=None) for kind in cpu.types),
            power=dataclasses.replace(cpu.power, package_w=None),
            logical=tuple(dataclasses.replace(logical, freq_hz=None) for logical in cpu.logical))
        self.assertEqual(render.cpu_test_package(unknown), (render.DASH,) * 3)

    def test_the_package_line_has_the_cores_mean_clock(self):
        cpu = shared_snapshot(EQUIPOS / "5800x3d").cpu
        clocks = [logical.freq_hz for logical in cpu.logical if logical.freq_hz]
        clock, _temperature, _power = render.cpu_test_package(cpu)
        self.assertEqual(clock, render.hz(sum(clocks) / len(clocks), 2))

    def test_a_cell_says_what_a_preferred_core_is(self):
        logical = shared_snapshot(EQUIPOS / "5800x3d").cpu.logical[3]
        cell = dataclasses.replace(logical, freq_hz=4_400_000_000, usage_percent=100.0,
                                   temp_c=None)
        self.assertEqual(render.cpu_test_cell(cell, False), "CPU 3\n4.40 GHz · 100 %")
        self.assertIn(_("cputest.cell.preferred"), render.cpu_test_cell(cell, True))

    def test_a_test_that_didnt_drop_says_so(self):
        result = cputest.Result(timestamp=1.0, rate=1.0, curve=(1000.0, 998.0, 1004.0))
        self.assertEqual(render.cpu_test_held(result), _("cputest.held.full"))
        result = cputest.Result(timestamp=1.0, rate=1.0, curve=(1000.0, 970.0))
        self.assertEqual(render.cpu_test_held(result), "Sostuvo el 97 %")

    # A Snapdragon X Plus's four standard tests, in millions of work a second
    # every ten seconds, with their units and what is said of each. The second
    # was its worst, and read «Sin bajar»: it ended as fast as it began. Where
    # one ended is said if it isn't that lowest.
    SANK = (
        (43130, "Llegó a bajar al 24 %", (
            1815, 1832, 1823, 1829, 1825, 1812, 1818, 1787, 1804, 1789, 1136, 455, 447, 447, 855,
            1828, 1818, 1823, 1243, 448, 446, 450, 451, 452, 885, 1818, 1823, 1793, 447, 435)),
        (30695, "Llegó a bajar al 24 % y acabó al 100 %", (
            1805, 708, 448, 446, 458, 610, 1816, 1838, 1813, 694, 456, 447, 446, 457, 452, 447, 1450,
            1833, 1821, 807, 454, 448, 446, 454, 445, 447, 450, 452, 1466, 1826)),
        (35744, "Llegó a bajar al 24 % y acabó al 66 %", (
            1809, 1825, 1814, 1812, 1802, 943, 447, 450, 447, 1464, 1810, 1828, 1754, 446, 446, 453,
            445, 447, 1079, 1826, 1815, 1317, 456, 448, 447, 441, 445, 444, 453, 1185)),
        (42117, "Llegó a bajar al 23 %", (
            1804, 1825, 1820, 1822, 1813, 1795, 1809, 1789, 1413, 444, 423, 445, 1121, 1816, 1815,
            1807, 1786, 441, 442, 448, 449, 1294, 1821, 1820, 1809, 810, 446, 448, 447, 433)))

    def test_one_that_sank_and_came_back_didnt_hold(self):
        for units, said, curve in self.SANK:
            result = cputest.Result(timestamp=1.0, rate=1.0, units=units, measured_seconds=300.0,
                                    curve=tuple(rate * 1e6 for rate in curve))
            with self.subTest(units):
                self.assertEqual(render.cpu_test_held(result), said)

    def test_what_it_did_once_and_where_it_stayed(self):
        """Down and back up once, whole or in part; and a laptop that settles,
        which is said by what it kept."""
        for curve, said in (((1000.0, 400.0, 1000.0, 1000.0), "Llegó a bajar al 40 % y acabó al 100 %"),
                            ((1180.0, 1180.0, 760.0, 900.0, 900.0),
                             "Llegó a bajar al 64 % y acabó al 76 %"),
                            ((1000.0, 950.0, 780.0, 740.0, 740.0), "Sostuvo el 74 %"),
                            # A dip under a tenth is no fall.
                            ((1000.0, 930.0, 1000.0), _("cputest.held.full")),
                            # Something else let go of the machine.
                            ((700.0, 1000.0, 1000.0), _("cputest.held.full"))):
            result = cputest.Result(timestamp=1.0, rate=1.0, curve=curve)
            with self.subTest(said):
                self.assertEqual(render.cpu_test_held(result), said)

    def test_a_slow_board_s_uneven_steps_are_no_fall(self):
        """Some forty units every ten seconds: evened out, it held."""
        curve = (1000.0, 780.0, 1050.0, 990.0, 820.0, 1000.0) * 5
        result = cputest.Result(timestamp=1.0, rate=1.0, units=1200, measured_seconds=300.0,
                                curve=curve)
        self.assertNotIn("bajar al", render.cpu_test_held(result))

    def test_the_figure_is_the_score_once_there_is_one(self):
        result = cputest.Result(timestamp=1.0, rate=0.9e9, rays_per_s=5.0e7, table="e4fde39f",
                                threads_asked="all")
        self.assertEqual((render.cpu_test_figure(result), render.cpu_test_secondary(result)),
                         ("50.0 M rayos/s", ""))
        with mock.patch.object(cputest, "score", return_value=1004.4):
            self.assertEqual((render.cpu_test_figure(result), render.cpu_test_secondary(result)),
                             (f"{render.thousands(1004)} puntos", "50.0 M rayos/s"))

    def test_a_saved_test_as_its_row(self):
        clean = cputest.Result(timestamp=1.0, threads_asked="all", seconds_asked=300.0,
                               rate=1.0, rays_per_s=5.0e7, logical=16, turbo=True)
        self.assertEqual(render.cpu_test_history_row(clean)[1:],
                         ["16 hilos · 5 min", "50.0 M rayos/s"])
        self.assertEqual(render.cpu_test_history_tip(clean),
                         "Limpia\nMotor de la prueba: versión 1")
        busy = dataclasses.replace(clean, background_pct=20.0, threads_asked="one")
        self.assertEqual(render.cpu_test_history_row(busy)[1:],
                         ["1 hilo · 5 min", "⚠ 50.0 M rayos/s"])
        second = dataclasses.replace(busy, engine_version=2)
        self.assertEqual(render.cpu_test_history_tip(second).splitlines(),
                         ["Con avisos", render.cpu_test_after("busy", busy),
                          "Motor de la prueba: versión 2"])
        # Saved before tests kept their threads: only what is known, with no
        # dash on its own.
        old = dataclasses.replace(clean, logical=None, seconds_asked=60.0)
        self.assertEqual(render.cpu_test_history_row(old)[1], "1 min")

    def test_in_the_list_a_date_of_this_year_goes_without_it(self):
        # Midday, so no time zone moves it to another day.
        moment = time.mktime((2026, 11, 29, 12, 5, 0, 0, 0, -1))
        self.assertEqual(render.moment_short(moment, now=moment + 3600), "29/11 12:05")
        earlier = time.mktime((2025, 3, 2, 12, 0, 0, 0, 0, -1))
        self.assertEqual(render.moment_short(earlier, now=moment), "02/03/2025")

    def test_the_line_of_a_test_under_way(self):
        plan = cputest.make_plan([0, 1], seconds=300)
        live = cputest.Live(plan.cpus, 576)
        # What has been checked, from the start to the end: one count, that
        # doesn't turn into another once the picture is whole.
        # The minute it warms up, how much of it has gone.
        live.take({"done": [[3, 17, 0]], "active": [], "ns": 2_000_000_000, "rays": 0})
        self.assertEqual(render.cpu_test_progress(live, plan),
                         "Calentando · 0:02 de 1:00 · 1 comprobación")
        live.take({"done": [[4, 17, 0], [0, 18, 1]], "active": [], "ns": 61_000_000_000,
                   "rays": 0})
        self.assertEqual(render.cpu_test_progress(live, plan), "0:01 de 5:00 · 3 comprobaciones")
        live.take({"done": [[8, tile, 1] for tile in range(576)], "active": [],
                   "ns": 187_000_000_000, "rays": 20_000_000})
        self.assertEqual(render.cpu_test_progress(live, plan),
                         "2:07 de 5:00 · 579 comprobaciones")
        i18n.set_language("en")
        self.assertEqual(render.cpu_test_progress(live, plan, "one"),
                         "One thread · 2:07 of 5:00 · 579 checks")

    def test_the_choices_and_what_they_do(self):
        self.assertEqual([render.cpu_test_length(s) for s in cputest.DURATIONS],
                         ["Rápida (1 min)", "Estándar (5 min)", "Estabilidad (10 min)",
                          "Estabilidad (20 min)", "Estabilidad (30 min)"])
        # As the author worded them: what it does, and what it is for.
        self.assertEqual(render.cpu_test_about("all", 300.0, 16, None),
                         "5 minutos con los 16 hilos al 100 %. "
                         "Antes calienta 1 minuto, que no cuenta. "
                         "Es la que sirve para comparar con otros equipos.")
        self.assertEqual(render.cpu_test_about("all", 60.0, 16, None),
                         "1 minuto con los 16 hilos al 100 %. "
                         "Sirve para comparar con tus otras pruebas rápidas.")
        self.assertEqual(render.cpu_test_about("one", 60.0, 16, 3),
                         "1 minuto con un solo hilo al 100 %, en la CPU 3. "
                         + _("cputest.use.quick"))
        self.assertTrue(render.cpu_test_about("both", 1200.0, 1, None).startswith(
            "20 minutos con su único hilo al 100 %, dos veces."))
        self.assertEqual(_("cputest.intro"), "Renderiza una escena y comprueba cada cuadro. "
                                             "Mide cuánto rinde el procesador y si calcula bien.")
        self.assertEqual(_("cputest.teaser"), "Pulsa Empezar para hacer la prueba.")
        self.assertEqual(render.counted("cputest.ranking.empty", 5), "La comparación aparecerá "
                         "cuando haya resultados de 5 procesadores.")
        self.assertEqual(_("cputest.history.empty"), "Aún no has hecho ninguna prueba.")
        i18n.set_language("en")
        self.assertEqual(render.cpu_test_about("all", 300.0, 16, None),
                         "5 minutes with all 16 threads at 100 %. "
                         "First it warms up for 1 minute, which doesn't count. "
                         "This is the one to compare with other computers.")

    def test_what_a_finished_test_says(self):
        threads = tuple(cputest.Thread(cpu, 10, 1.0, 4350.0) for cpu in range(16))
        result = cputest.Result(timestamp=1.0, seconds_asked=300.0, isa="avx2", rate=1.8e9,
                                rays_per_s=5.01e7, checked=13_544, threads=threads,
                                curve=(1000.0, 990.0, 970.0), temperature_peak_c=81.4)
        self.assertEqual(render.cpu_test_checked(result),
                         f"{render.thousands(13_544)} comprobaciones, sin errores")
        # «Sin errores» with one too.
        self.assertEqual(render.cpu_test_checked(dataclasses.replace(result, checked=1)),
                         "1 comprobación, sin errores")
        self.assertEqual(render.cpu_test_what(result), "Render · 16 hilos · 5 min · AVX2")
        self.assertEqual(render.cpu_test_held(result),
                         "Sostuvo el 97 % · pico de 81 °C · 4.35 GHz de media")
        self.assertEqual(render.cpu_test_held(result, fahrenheit=True),
                         "Sostuvo el 97 % · pico de 179 °F · 4.35 GHz de media")
        portable = dataclasses.replace(result, isa="portable", threads=threads[:1])
        self.assertEqual(render.cpu_test_what(portable),
                         "Render · 1 hilo · 5 min · sin instrucciones vectoriales")
        one = dataclasses.replace(result, rate=1.8e8)
        self.assertEqual(render.cpu_test_scaling(result, one), "Con todos, 10.0 veces lo de uno")
        self.assertEqual(render.cpu_test_scaling(result, cputest.Result(timestamp=1.0)), "")

    def test_how_it_ended(self):
        done = cputest.Result(timestamp=1.0, rate=1e9, rays_per_s=4.1e7, checked=12_345)
        self.assertEqual(render.cpu_test_outcome(done),
                         f"{render.thousands(12_345)} comprobaciones, sin errores")
        wrong = cputest.Result(timestamp=1.0, checked=900, wrong=2, reason="wrong_units")
        self.assertEqual(render.cpu_test_outcome(wrong),
                         "2 de 900 comprobaciones no salieron como debían. "
                         "El procesador ha calculado mal.")
        for reason in ("cancelled", "no_module"):
            self.assertEqual(render.cpu_test_outcome(cputest.Result(timestamp=1.0, reason=reason)),
                             _(render.CPU_TEST_REASONS[reason]))
        # A traceback isn't for the window: only its last line.
        failed = cputest.Result(timestamp=1.0, reason="failed",
                                detail="Traceback (most recent call last):\n  x\nOSError: no\n")
        self.assertEqual(render.cpu_test_outcome(failed),
                         _("cputest.reason.failed").format(detail="OSError: no"))

    def test_the_warnings_before_and_after(self):
        self.assertEqual(render.cpu_test_warning("busy", 23.4),
                         "Otros programas usan el 23 % del procesador. Ciérralos o la "
                         "puntuación saldrá peor de lo que da tu equipo.")
        result = cputest.Result(timestamp=1.0, background_pct=7.6, throttled=True,
                                throttled_ms=1500)
        self.assertEqual(render.cpu_test_after("busy", result),
                         "Otros programas usaron un 8 % del procesador durante la prueba. "
                         "La cifra es algo más baja.")
        self.assertEqual(render.cpu_test_after("throttled", result),
                         "El procesador se frenó por temperatura durante 1.5 s.")
        untimed = dataclasses.replace(result, throttled_ms=None)
        self.assertEqual(render.cpu_test_after("throttled", untimed),
                         _("cputest.after.throttled.untimed"))


class TestTheSection(Case):
    """The header, the picture and the panel, without running anything."""

    def test_it_offers_render_the_three_threads_and_five_lengths(self):
        # What doesn't exist yet isn't offered, greyed or announced.
        section = self.section()
        self.assertEqual([section.test_box.itemData(i)
                          for i in range(section.test_box.count())], ["render"])
        self.assertEqual([section.threads_box.itemData(i) for i in range(3)],
                         ["all", "one", "both"])
        self.assertEqual([section.length_box.itemData(i)
                          for i in range(section.length_box.count())], list(cputest.DURATIONS))
        self.assertEqual(section.length_box.currentData(), cputest.STANDARD_S)

    def test_the_line_under_it_says_what_the_choices_do(self):
        section = self.section()
        section.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        with mock.patch.object(cputest, "native_module", return_value=None):
            section._describe()
            self.assertEqual(section.about.text(),
                             render.cpu_test_about("all", 300.0, 16, None))
            section.length_box.setCurrentIndex(0)
            section.length_box.activated.emit(0)
            self.assertEqual(section.about.text(), render.cpu_test_about("all", 60.0, 16, None))
            plans = section.plans()
        self.assertEqual([(plan.threads, plan.seconds, len(plan.cpus)) for plan in plans],
                         [("all", 60.0, 16)])

    def test_before_it_starts_one_amber_line_says_what_would_spoil_it(self):
        section = self.section()
        laptop = shared_snapshot(EQUIPOS / "i5-8350u")
        batteries = tuple(dataclasses.replace(battery, status="bat.status.discharging")
                          for battery in laptop.batteries)
        section.apply(dataclasses.replace(laptop, batteries=batteries))
        self.assertEqual(section.warning.objectName(), "WarnText")
        self.assertIn(_("cputest.warn.battery"), section.warning.full_text())
        # Plugged into a quiet desktop, the line is there and says nothing:
        # nothing moves when it comes and goes.
        section.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        self.assertEqual(section.warning.full_text(), "")
        self.assertTrue(section.warning.isVisibleTo(section))

    def test_other_programs_only_after_three_seconds_of_them_and_never_silux(self):
        section = self.section()
        section._busy = cputest.Busy(own=lambda: 0.0)
        base = shared_snapshot(EQUIPOS / "5800x3d")

        def at(seconds: float, usage: float):
            return dataclasses.replace(base, monotonic_ns=round(seconds * 1e9),
                                       cpu=dataclasses.replace(base.cpu, usage_percent=usage))

        section.apply(at(0, 2.0))
        section.apply(at(1, 60.0))
        self.assertEqual(section.warning.full_text(), "")
        for seconds in (2, 3, 4):
            section.apply(at(seconds, 30.0))
        self.assertIn(render.cpu_test_warning("busy", 30.0), section.warning.full_text())
        # Silux's own work isn't the others': with the window taking all of
        # it, there is nothing to say.
        own = iter(float(n) for n in range(0, 100, 5))
        section._busy = cputest.Busy(own=lambda: next(own))
        for seconds in range(5):
            section.apply(at(seconds, 31.25))
        self.assertEqual(section.warning.full_text(), "")

    def test_the_test_just_finished_isnt_other_programs(self):
        section = self.section()
        section._busy = cputest.Busy(own=lambda: 0.0)
        base = shared_snapshot(EQUIPOS / "5800x3d")

        def at(seconds: float, usage: float):
            return dataclasses.replace(base, monotonic_ns=round(seconds * 1e9),
                                       cpu=dataclasses.replace(base.cpu, usage_percent=usage))

        # The test runs in a child: all of the machine, and none of it in
        # this process's own time.
        with mock.patch.object(type(section), "running", new_callable=mock.PropertyMock,
                               return_value=True):
            for seconds in range(6):
                section.apply(at(seconds, 100.0))
        # The first snapshot after it still covers its last moments.
        section.apply(at(6, 100.0))
        for seconds in (7, 8, 9):
            section.apply(at(seconds, 1.0))
            self.assertEqual(section.warning.full_text(), "")

    def test_what_the_result_says_of_how_it_measured_isnt_repeated_above(self):
        section = self.section()
        laptop = shared_snapshot(EQUIPOS / "i5-8350u")
        batteries = tuple(dataclasses.replace(battery, status="bat.status.discharging")
                          for battery in laptop.batteries)
        on_battery = dataclasses.replace(laptop, batteries=batteries)
        with mock.patch.object(cputest, "native_module", return_value=None):
            section._run.start([cputest.make_plan([0], seconds=1.0)])
        self.assertTrue(wait(lambda: not section.running))
        section._run.results = [cputest.Result(timestamp=1.0, rate=1.0, on_battery=True)]
        section.apply(on_battery)
        self.assertNotIn(_("cputest.warn.battery"), section.warning.full_text())

    def running(self):
        """A section whose run is under way, told by hand what the child
        would report: `report(i)` is its i-th report."""
        from silux.ui.pages.cputest import CpuTestRun

        run = CpuTestRun()
        self.addCleanup(run.deleteLater)
        section = self.section(run)
        picture = cputest.Picture(WIDTH, HEIGHT)
        self.addCleanup(picture.close)
        run.picture, run.tile, run._tiles = picture, TILE, 4
        run.plans = (cputest.make_plan([0, 1], seconds=300.0),)
        run._begin(0, announce=False)
        # Under way as far as the section can tell; nothing runs.
        run._thread = mock.Mock()
        self.addCleanup(setattr, run, "_thread", None)
        section.view.set_picture(picture, TILE)

        def report(i: int) -> None:
            run._on_message({"done": [[0, i % 4, 0]], "active": [[0, i + 1]],
                             "ns": (i + 1) * 66_000_000, "rays": 1000 * (i + 1)})

        return section, report

    def test_the_line_and_the_rate_follow_the_reports_at_most_every_paint_ms(self):
        section, report = self.running()
        with mock.patch.object(section.progress, "set_state") as set_state, \
                mock.patch.object(section.cores_panel, "show_rate") as show_rate:
            # The child reports some fifteen times a second.
            for i in range(10):
                report(i)
            self.assertEqual((set_state.call_count, show_rate.call_count), (1, 1))
            # PAINT_MS later, the latest once.
            section._lines.timeout.emit()
            self.assertEqual((set_state.call_count, show_rate.call_count), (2, 2))
            section._lines.timeout.emit()
            self.assertEqual(set_state.call_count, 2)

    def test_out_of_sight_the_reports_touch_nothing_and_it_catches_up_when_seen(self):
        section, report = self.running()
        section.hide()
        with mock.patch.object(section.view, "show_progress") as show_progress, \
                mock.patch.object(section.progress, "set_state") as set_state:
            for i in range(5):
                report(i)
            show_progress.assert_not_called()
            set_state.assert_not_called()
            section.show()
            # Once, with where each CPU is now.
            show_progress.assert_called_once_with((), section._run.live.active,
                                                  section._run.live.wrong)
            self.assertEqual(set_state.call_count, 1)

    def test_past_its_high_limit_it_says_so_in_amber_and_goes_on(self):
        from silux import thermal

        section, _report = self.running()
        # The 5800X3D's limit is its AMD sheet's Tjmax, a maximum.
        amd = shared_snapshot(EQUIPOS / "5800x3d")
        high, _critical = cputest.temperature_limits(amd.cpu)
        self.assertIsNotNone(high)
        hot = _hotter(amd, high + 2 - amd.cpu.temperature_c)
        self.assertEqual(hot.cpu.temp_level, thermal.HIGH)
        section._run.take(hot)
        section.apply(hot)
        self.assertEqual(section.hot.objectName(), "WarnText")
        self.assertEqual(section.hot.full_text(), "⚠ " + render.cpu_test_hot_now(hot.cpu))
        self.assertIn(render.temperature_whole(high), section.hot.full_text())
        self.assertFalse(section._run.cancelling)
        section.apply(amd)
        self.assertEqual(section.hot.full_text(), "")

    def test_past_coretemps_fan_point_it_says_nothing(self):
        """coretemp's high one is where the firmware asks for every fan, no
        limit: past it, amber, no warning (test_coretemp_fan_point)."""
        from silux import thermal

        section, _report = self.running()
        intel = shared_snapshot(EQUIPOS / "i5-10400-turbo")
        hot = _hotter(intel, intel.cpu.temp_high_c + 2 - intel.cpu.temperature_c)
        self.assertEqual(hot.cpu.temp_level, thermal.HIGH)
        section._run.take(hot)
        section.apply(hot)
        self.assertEqual(section.hot.full_text(), "")
        self.assertFalse(section._run.cancelling)

    def test_at_its_critical_temperature_it_stops_and_says_why(self):
        section, _report = self.running()
        run = section._run
        intel = shared_snapshot(EQUIPOS / "i5-10400-turbo")
        _high, critical = cputest.temperature_limits(intel.cpu)
        burning = _hotter(intel, critical - intel.cpu.temperature_c)
        run.take(intel)
        run._watch = cputest.Watch(intel)
        run.take(burning)
        self.assertTrue(run.cancelling)
        # The child answers a stop with what it did.
        run._on_part(cputest.Result(timestamp=1.0, reason="cancelled", interrupted=True,
                                    checked=400))
        result = run.result
        self.assertEqual((result.reason, result.temperature_peak_c, result.measured),
                         ("critical_temperature", critical, False))
        run._thread = None
        run._on_done()
        text = section.result_panel.checked.text()
        self.assertEqual(text, render.cpu_test_outcome(result))
        self.assertIn(render.temperature_whole(critical), text)
        self.assertEqual(section.result_panel.checked.property("tone"), "no")

    def test_a_result_that_isnt_compared_says_so_under_how_it_was_measured(self):
        section = self.section()
        result = cputest.Result(timestamp=1.0, rate=1.0e9, rays_per_s=3.0e7, on_battery=True,
                                checked=900, background_pct=0.8)
        section._show_results((result,))
        from PySide6.QtWidgets import QLabel

        said = " ".join(label.text() for label in section._after.findChildren(QLabel))
        self.assertIn(render.cpu_test_after("battery", result), said)
        # Why, and what to do.
        self.assertIn(render.cpu_test_unranked(result), said)
        self.assertIn(_("cputest.unranked.battery"), said)
        # Measured clean, nothing of the kind.
        section._show_results((dataclasses.replace(result, on_battery=False),))
        self.assertIsNone(section._after)

    def test_a_hybrid_s_slow_thread_is_against_its_own_kind_of_core(self):
        base = shared_snapshot(EQUIPOS / "i7-12700kf")
        self.assertTrue(base.cpu.hybrid)
        self.assertEqual({cpu.type_key for cpu in base.cpu.logical},
                         {"performance", "efficiency"})
        fast = "performance"

        def clocked(slow=None):
            logical = tuple(dataclasses.replace(
                cpu, usage_percent=100.0,
                freq_hz=(3_000_000_000 if cpu.index == slow else
                         4_700_000_000 if cpu.type_key == fast else 3_600_000_000))
                for cpu in base.cpu.logical)
            return dataclasses.replace(base, cpu=dataclasses.replace(base.cpu, logical=logical))

        section = self.section()
        section.apply(clocked())
        mosaic = section.cores_panel.mosaic
        # Every E-core below every P-core, and none of them slow.
        self.assertEqual(mosaic.slow, {})
        self.assertEqual(len(mosaic._cpus), len(base.cpu.logical))
        p_core = next(cpu.index for cpu in base.cpu.logical if cpu.type_key == fast)
        section.apply(clocked(slow=p_core))
        self.assertEqual(mosaic.slow, {p_core: 4_700_000_000})

    def test_out_of_sight_the_cores_wait_for_it_to_be_seen(self):
        section = self.section()
        first = shared_snapshot(EQUIPOS / "5800x3d")
        section.apply(first)
        section.hide()
        later = _hotter(first, 10.0)
        with mock.patch.object(section.cores_panel, "apply") as apply:
            section.apply(later)
            apply.assert_not_called()
            section.show()
            apply.assert_called_once_with(later)

    def test_the_picture_fits_the_height_it_is_given_and_the_panel_goes_beside_or_under(self):
        section = self.section(width=1700)
        section.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        section.stage.set_room(500)
        self.app.processEvents()
        self.assertLessEqual(section.view.height(), 500)
        self.assertEqual(section.view.width(), section.view.widthForHeight(section.view.height()))
        self.assertTrue(section.stage.wide)
        # Beside it, ten cells a row at least.
        self.assertGreaterEqual(section.cores_panel.mosaic.columns(), 10)
        section.resize(700, 1000)
        self.app.processEvents()
        self.assertFalse(section.stage.wide)
        self.assertLessEqual(section.view.height(), 500)
        self.assertGreaterEqual(section.stage.side.y(), section.view.geometry().bottom())

    def test_it_follows_the_height_of_its_page(self):
        from PySide6.QtWidgets import QScrollArea

        scroll = QScrollArea()
        self.addCleanup(scroll.deleteLater)
        scroll.setWidgetResizable(True)
        section = self.section()
        scroll.setWidget(section)
        scroll.resize(1400, 700)
        scroll.show()
        section.follow(scroll)
        self.app.processEvents()
        room = 700 - section.header.height()
        self.assertLessEqual(section.view.height(), room)
        scroll.resize(1400, 900)
        self.app.processEvents()
        self.assertGreater(section.view.height(), room - 50)

    def test_without_the_module_it_says_what_it_needs_and_can_start_again(self):
        section = self.section()
        states = []
        section.running_changed.connect(states.append)
        with mock.patch.object(cputest, "native_module", return_value=None):
            section.run_button.click()
            self.assertTrue(wait(lambda: states == [True, False]))
        self.assertTrue(section.result_panel.isVisibleTo(section))
        self.assertEqual(section.result_panel.checked.text(), _("cputest.reason.no_module"))
        self.assertTrue(section.run_button.isVisibleTo(section) and section.run_button.isEnabled())
        self.assertFalse(section.cancel_button.isVisibleTo(section))
        self.assertEqual(cputest.load_history(), [])

    def test_at_every_width_no_choice_is_cut_and_no_button_breaks(self):
        # Narrower than all of it at its natural width, the buttons go to a
        # line of their own: a list cut its choice and «Ver en grande» broke
        # in two, its second line clipped.
        section = self.section()
        section.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        lines = set()
        for width in range(700, 1800, 50):
            section.resize(width, 1000)
            self.app.processEvents()
            lines.add(section.choice_line.folded)
            for box in (section.test_box, section.threads_box, section.length_box):
                self.assertEqual(box.shown_text(), box.currentText(), width)
            for button in (section.big_button, section.run_button):
                self.assertGreaterEqual(button.width(), button.sizeHint().width(), width)
            # On one line or two, «Empezar» ends at the right edge.
            line = section.choice_line
            end = section.run_button.mapTo(line, QPoint(section.run_button.width(), 0)).x()
            self.assertEqual(end, line.width(), width)
        self.assertEqual(lines, {True, False})

    def test_up_to_a_hundred_and_twenty_eight_threads_fit_beside_the_picture(self):
        section = self.section(width=1700)
        section.stage.set_room(600)
        base = shared_snapshot(EQUIPOS / "5800x3d")
        first = base.cpu.logical[0]
        for count in (8, 16, 24, 32, 64, 128):
            logical = tuple(dataclasses.replace(first, index=i, core_id=i // 2,
                                                usage_percent=float(i * 37 % 100),
                                                freq_hz=4_400_000_000)
                            for i in range(count))
            section.apply(dataclasses.replace(base, cpu=dataclasses.replace(base.cpu,
                                                                             logical=logical)))
            self.app.processEvents()
            self.assertTrue(section.stage.wide, count)
            panel = section.cores_panel
            self.assertLessEqual(panel.heightForWidth(panel.width()), section.view.height(),
                                 count)
            self.assertEqual(len(section.cores_panel.mosaic._cpus), count)

    def test_the_curve_goes_from_under_the_lowest_to_over_the_highest_and_isnt_a_wall(self):
        from PySide6.QtGui import QFontMetrics

        from silux.ui.pages.cputest import RateCurve

        curve = RateCurve(self.palette)
        self.addCleanup(curve.deleteLater)
        self.assertIsNone(curve.scale())
        curve.set_values([40e6, 50e6, 45e6], 60.0, 3.0)
        low, high = curve.scale()
        self.assertAlmostEqual(low, 0.8 * 40e6)
        self.assertAlmostEqual(high, 1.05 * 50e6)
        line = QFontMetrics(curve._font).height()
        self.assertEqual(curve.maximumHeight(), 9 * line)
        self.assertLessEqual(curve.maximumHeight(), 160)
        self.assertEqual(render.rays_tick(47.6e6), "48 M")

    def test_the_lowest_and_the_highest_are_marked_once_their_circles_dont_touch(self):
        from silux.ui.pages.cputest import RateCurve

        curve = RateCurve(self.palette)
        self.addCleanup(curve.deleteLater)
        curve.resize(420, curve.maximumHeight())
        # As a five-minute test starts: two points beside the axis, whose
        # circles read as an «8».
        curve.set_values([17.05e6, 17.32e6], 360.0, 60.0)
        self.assertEqual(curve.extremes(), (0, 1))
        self.assertEqual(curve.marks(curve.points()), [])
        # Further on, both, each on its point.
        curve.set_values([17.05e6, 17.32e6] + [17.2e6] * 60 + [18.9e6] + [17.2e6] * 60, 360.0, 60.0)
        points = curve.points()
        self.assertEqual(curve.marks(points), [points[0], points[62]])

    def test_the_mosaic_shrinks_to_fit_and_says_its_clocks_on_one_line(self):
        # Narrow enough that 128 of its largest squares don't fit beside
        # the picture.
        section = self.section(width=1300)
        section.stage.set_room(600)
        base = shared_snapshot(EQUIPOS / "5800x3d")
        first = base.cpu.logical[0]
        logical = tuple(dataclasses.replace(first, index=i, core_id=i // 2,
                                            freq_hz=4_400_000_000) for i in range(128))
        section.apply(dataclasses.replace(base, cpu=dataclasses.replace(base.cpu,
                                                                         logical=logical)))
        self.app.processEvents()
        mosaic = section.cores_panel.mosaic
        self.assertLess(mosaic.side, mosaic.largest)
        self.assertLessEqual(mosaic.height(), round(section.view.height() * 0.45) + 1)
        self.assertFalse(section.cores_panel.summary.wordWrap())
        # Every square with its number, «127» too, in one letter for all: a
        # square without one read as a gap.
        from PySide6.QtGui import QFontMetrics

        font = mosaic.number_font()
        self.assertIsNotNone(font)
        self.assertLessEqual(QFontMetrics(font).horizontalAdvance("127") + 2, mosaic.side)

    def test_a_square_is_as_full_as_it_is_busy_and_amber_when_slow(self):
        from silux.settings import Preferences
        from silux.ui.pages.cputest import CoreMosaic

        mosaic = CoreMosaic(self.palette, Preferences().normalized())
        self.addCleanup(mosaic.deleteLater)
        mosaic.resize(400, 100)
        base = shared_snapshot(EQUIPOS / "5800x3d")
        busy = [(4_400_000_000, 100.0)] * 6 + [(3_500_000_000, 100.0)]
        idle = [(4_300_000_000, 4.0)]
        cells = tuple(dataclasses.replace(base.cpu.logical[0], index=i, core_id=i // 2,
                                          freq_hz=hz, usage_percent=usage)
                      for i, (hz, usage) in enumerate(busy + idle))
        mosaic.set_cpus(dataclasses.replace(base, cpu=dataclasses.replace(base.cpu,
                                                                           logical=cells)))
        # At rest, near empty however high its clock: the load says how full.
        self.assertEqual([round(mosaic.fill(cell), 2) for cell in cells],
                         [1.0] * 7 + [0.04])
        self.assertEqual(mosaic.slow, {6: 4_400_000_000})
        image = mosaic.grab().toImage()

        def colour(index):
            corner = mosaic._cell(index).topLeft()
            return image.pixelColor(round(corner.x()) + 3, round(corner.y()) + 3)

        def near(colour, name):
            other = self.palette.q(name)
            return sum(abs(a - b) for a, b in ((colour.red(), other.red()),
                                               (colour.green(), other.green()),
                                               (colour.blue(), other.blue())))

        self.assertLess(near(colour(6), "warn"), near(colour(6), "accent"))
        self.assertLess(near(colour(0), "accent"), near(colour(0), "warn"))
        # What the amber means, under the pointer.
        self.assertIn(render.hz(4_400_000_000, 2), mosaic.tip(6))

    def test_the_tooltip_is_qt_s_own_with_the_square_under_the_pointer(self):
        # Opened on every move and moved by hand over the square, on Wayland
        # it stayed half faded, elsewhere and with the first square's words.
        from PySide6.QtCore import QPoint
        from PySide6.QtGui import QHelpEvent
        from PySide6.QtWidgets import QApplication, QToolTip

        section = self.section(width=1700)
        section.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        self.app.processEvents()
        mosaic = section.cores_panel.mosaic
        self.addCleanup(QToolTip.hideText)
        for index in (1, 9, 3):
            at = mosaic._cell(index).center().toPoint()
            QApplication.sendEvent(mosaic, QHelpEvent(QHelpEvent.Type.ToolTip, at,
                                                      mosaic.mapToGlobal(at)))
            with self.subTest(index=index):
                self.assertTrue(QToolTip.isVisible())
                self.assertEqual(QToolTip.text(), mosaic.tip(index))
        # Between two squares, none.
        gap = QPoint(round(mosaic._cell(0).right()) + 1, round(mosaic._cell(0).center().y()))
        QApplication.sendEvent(mosaic, QHelpEvent(QHelpEvent.Type.ToolTip, gap,
                                                  mosaic.mapToGlobal(gap)))
        # Qt hides it after a moment, as any tooltip.
        self.assertTrue(wait(lambda: not QToolTip.isVisible(), 2.0))

    def test_with_the_pointer_still_the_tooltip_follows_each_snapshot(self):
        from PySide6.QtGui import QHelpEvent
        from PySide6.QtWidgets import QApplication, QToolTip

        section = self.section(width=1700)
        base = shared_snapshot(EQUIPOS / "5800x3d")
        section.apply(base)
        self.app.processEvents()
        mosaic = section.cores_panel.mosaic
        self.addCleanup(QToolTip.hideText)
        at = mosaic._cell(3).center().toPoint()
        QApplication.sendEvent(mosaic, QHelpEvent(QHelpEvent.Type.ToolTip, at,
                                                  mosaic.mapToGlobal(at)))
        before = QToolTip.text()
        logical = list(base.cpu.logical)
        logical[3] = dataclasses.replace(logical[3], freq_hz=1_234_000_000, usage_percent=77.0)
        section.apply(dataclasses.replace(base, cpu=dataclasses.replace(
            base.cpu, logical=tuple(logical))))
        self.assertNotEqual(QToolTip.text(), before)
        self.assertEqual(QToolTip.text(), mosaic.tip(3))
        self.assertIn(render.hz(1_234_000_000, 2), QToolTip.text())
        # Once the pointer has gone, a snapshot doesn't bring it back.
        QApplication.sendEvent(mosaic, QEvent(QEvent.Type.Leave))
        QToolTip.hideText()
        self.assertTrue(wait(lambda: not QToolTip.isVisible(), 2.0))
        section.apply(base)
        self.assertFalse(QToolTip.isVisible())

    def test_narrow_the_bar_keeps_the_whole_name_and_its_buttons_go_under_it(self):
        section = self.section(width=560)
        section.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        with mock.patch.object(cputest, "native_module", return_value=None):
            section.start()
            self.app.processEvents()
            name = section.focus_what
            self.assertEqual(name.text(), render.cpu_test_focus(
                shared_snapshot(EQUIPOS / "5800x3d").cpu, section._run.plan))
            self.assertTrue(section.focus_row.folded)
            buttons = section.cancel_button.parentWidget()
            self.assertGreaterEqual(buttons.y(), name.geometry().bottom())
            # The whole of it: as tall as its words need at its width.
            self.assertGreaterEqual(name.height(), name.heightForWidth(name.width()))
            self.assertTrue(wait(lambda: not section.running))
        # Wide, all on one line.
        section = self.section(width=1700)
        section.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        with mock.patch.object(cputest, "native_module", return_value=None):
            section.start()
            self.app.processEvents()
            self.assertFalse(section.focus_row.folded)
            self.assertTrue(wait(lambda: not section.running))

    def test_the_earlier_tests_never_need_scrolling_sideways(self):
        for logical in (16, 128):
            cputest.append_history(cputest.Result(
                timestamp=1.7e9, threads_asked="all", seconds_asked=1800.0, rate=1.0,
                rays_per_s=123.4e6, logical=logical, background_pct=30.0))
        for width in (700, 900, 1400, 1700, 2300):
            section = self.section(width=width)
            section.stage.set_room(600)
            self.app.processEvents()
            table = section.history
            self.assertTrue(table.isVisibleTo(section))
            self.assertFalse(section.history_empty.isVisibleTo(section))
            # When, the test and its figure: nothing more to fit.
            self.assertEqual(len(render.cpu_test_history_row(cputest.load_history()[0])), 3)
            self.assertEqual(table.horizontalScrollBar().maximum(), 0, width)
            self.assertEqual(table.verticalScrollBar().maximum(), 0, width)

    def test_the_package_s_power_is_whole_when_it_grows_a_figure(self):
        # Before a test the package draws tens of watts; under it, hundreds.
        # Whole at once: until the layout caught up, the frame painted then
        # showed «111 \», the width of «84 W».
        from PySide6.QtGui import QFontMetrics

        section = self.section(width=1700)
        base = shared_snapshot(EQUIPOS / "5800x3d")
        label = section.cores_panel.package_power
        for watts in (38.0, 111.4, 284.0):
            power = dataclasses.replace(base.cpu.power, package_w=watts)
            section.apply(dataclasses.replace(base, cpu=dataclasses.replace(base.cpu,
                                                                             power=power)))
            self.assertEqual(label.text(), render.watts(watts))
            self.assertGreaterEqual(label.width(),
                                    QFontMetrics(label.font()).horizontalAdvance(label.text()),
                                    watts)
            self.app.processEvents()

    def test_a_new_rate_doesnt_lay_the_page_out_again_and_is_whole(self):
        # Five times a second: a label that changes width has the whole page
        # laid out again each time.
        from PySide6.QtCore import QEvent, QObject
        from PySide6.QtGui import QFontMetrics

        class Layouts(QObject):
            count = 0

            def eventFilter(self, watched, event):  # noqa: N802
                if event.type() == QEvent.Type.LayoutRequest:
                    self.count += 1
                return False

        section = self.section(width=1700)
        panel = section.cores_panel
        panel.set_running(True, 300.0, 3.0)
        label = panel.rate

        def settle():
            # A new size lays the page out a level a round of events.
            for _round in range(10):
                self.app.processEvents()

        def whole(rate):
            self.assertGreaterEqual(label.width(),
                                    QFontMetrics(label.font()).horizontalAdvance(label.text()),
                                    rate)

        # The first figure, in the big letter, may.
        panel._set_rate(41.2e6)
        whole(41.2e6)
        settle()
        layouts = Layouts()
        self.app.installEventFilter(layouts)
        self.addCleanup(self.app.removeEventFilter, layouts)
        for rate in (49.8e6, 11.1e6, 50.0e6):
            panel._set_rate(rate)
            self.app.processEvents()
            whole(rate)
        settle()
        self.assertEqual(layouts.count, 0)
        # Another digit, another size: whole at once.
        for rate in (111.1e6, 9.9e6, 8888.8e6):
            panel._set_rate(rate)
            whole(rate)
        # Before the first figure, as wide as the line that says it is coming.
        panel._set_rate(None)
        self.assertEqual(label.width(),
                         QFontMetrics(label.font()).horizontalAdvance(label.text()))

    def test_before_the_first_rate_the_curve_has_its_test_s_time_and_no_dash(self):
        from silux.ui.pages.cputest import RateCurve

        curve = RateCurve(self.palette)
        self.addCleanup(curve.deleteLater)
        # Not known yet: nothing at all, not «0:00 · 0:00 · 0:01».
        self.assertEqual(curve.axis(), ())
        curve.set_values((), 303.0, 3.0)
        self.assertEqual(curve.axis(), ("0:00", "2:30", "5:00"))
        section = self.section(width=1700)
        section.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        with mock.patch.object(cputest, "native_module", return_value=None):
            section.start()
            panel = section.cores_panel
            plan = section._run.plan
            self.assertEqual(panel.curve.axis()[-1], render.clock(plan.seconds))
            # Until there is a rate, it says it is measuring it: a dash in
            # the big letter was a stray line.
            self.assertEqual(panel.rate.text(), _("cputest.rate.pending"))
            self.assertTrue(wait(lambda: not section.running))

    def test_the_empty_cards_speak_in_the_letter_of_the_rest(self):
        from silux.ui import theme
        from silux.ui.theme import ui_font

        section = self.section()
        size = ui_font(theme.METRICS.base_pt).pointSizeF()
        self.assertEqual(section.history_empty.font().pointSizeF(), size)
        self.assertEqual(section.ranking_empty.font().pointSizeF(), size)

    def test_a_cell_under_the_pointer_lights_its_cpus_frame(self):
        from PySide6.QtCore import QEvent, QPointF, Qt
        from PySide6.QtGui import QMouseEvent

        section = self.section(width=1700)
        section.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        self.app.processEvents()
        mosaic = section.cores_panel.mosaic
        centre = mosaic._cell(3).center()
        move = QMouseEvent(QEvent.Type.MouseMove, centre, mosaic.mapToGlobal(centre),
                           Qt.MouseButton.NoButton, Qt.MouseButton.NoButton,
                           Qt.KeyboardModifier.NoModifier)
        mosaic.mouseMoveEvent(move)
        self.assertEqual(section.view.highlighted, 3)
        mosaic.leaveEvent(QEvent(QEvent.Type.Leave))
        self.assertIsNone(section.view.highlighted)
        self.assertIsNone(mosaic._at(QPointF(-5, -5)))

    def test_while_it_runs_the_header_is_one_bar(self):
        section = self.section()
        section.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        self.app.processEvents()
        tall = section.header.sizeHint().height()
        states = []
        section.running_changed.connect(states.append)
        with mock.patch.object(cputest, "native_module", return_value=None):
            section.start()
            self.assertTrue(section.focus.isVisibleTo(section))
            self.assertFalse(section.full.isVisibleTo(section))
            self.assertLess(section.header.sizeHint().height(), tall)
            self.assertEqual(section.focus_what.text(), render.cpu_test_focus(
                shared_snapshot(EQUIPOS / "5800x3d").cpu, section._run.plan))
            self.assertTrue(wait(lambda: states == [True, False]))
        self.assertTrue(section.full.isVisibleTo(section))
        self.assertFalse(section.focus.isVisibleTo(section))

    def test_its_earlier_tests_and_no_comparison_yet(self):
        from unittest import mock

        from silux import cpu_ranking

        cputest.append_history(cputest.Result(timestamp=1.0, threads_asked="all",
                                              seconds_asked=60.0, rate=1.0, rays_per_s=5e7,
                                              logical=16))
        # One processor short of a comparison, whatever the shipped table has.
        entries = cpu_ranking.load()
        brands = sorted({e.brand for e in entries})[:cpu_ranking.MIN_PROCESSORS - 1]
        with mock.patch.object(cpu_ranking, "load",
                               return_value=[e for e in entries if e.brand in brands]):
            section = self.section()
        self.assertTrue(section.history.isVisibleTo(section))
        self.assertFalse(section.history_empty.isVisibleTo(section))
        # Too few processors measured yet: when the comparison comes, and
        # the report that fills it.
        self.assertTrue(section.ranking_card.isVisibleTo(section))
        self.assertFalse(section.ranking.isVisibleTo(section))
        self.assertTrue(section.send_report.isVisibleTo(section))

    def test_with_the_shipped_table_the_comparison_shows(self):
        """Five processors since 9 December 2026: the bars, and no request
        for a report under them."""
        from silux import cpu_ranking

        self.assertGreaterEqual(len({e.brand for e in cpu_ranking.load()}),
                                cpu_ranking.MIN_PROCESSORS)
        section = self.section()
        self.assertTrue(section.ranking.isVisibleTo(section))
        self.assertFalse(section.ranking_empty.isVisibleTo(section))
        self.assertFalse(section.send_report.isVisibleTo(section))

    def test_this_machines_test_from_the_table_shows_once(self):
        """An i5-10400 showed twice at 505 (December 2026): as its own result
        and as the table's entry that came from its report."""
        brand = "Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz"
        table = cputest.reference_scales()[0]
        reference = cputest._reference()["tables"][table]["all"]
        noon = time.mktime((2026, 12, 9, 12, 0, 0, 0, 0, -1))
        mine = cputest.Result(timestamp=noon, threads_asked="all",
                              seconds_asked=cputest.STANDARD_S, rate=reference * 0.505,
                              rays_per_s=2.56e7, logical=12, table=table, brand=brand,
                              background_pct=0.9)
        self.assertEqual(round(cputest.score(mine)), 505)
        self.assertTrue(cputest.comparable(mine))
        cputest.append_history(mine)
        section = self.section()
        rows = [row for row in section.ranking._rows if row[0] == "Intel Core i5-10400"]
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0][2])

    def test_one_slowed_by_the_heat_is_ranked_and_marked(self):
        """By the processor's own word or by its board's firmware's. Short of
        voltage, it isn't ranked."""
        scale = cputest.reference_scales()[0]
        rate = cputest._reference()["tables"][scale]["all"]
        clean = cputest.Result(timestamp=time.time(), threads_asked="all",
                               seconds_asked=cputest.STANDARD_S, rate=rate, rays_per_s=5.0e7,
                               logical=4, table=scale, brand="A board of its own",
                               background_pct=0.9)
        mark = _("cputest.ranking.braked")
        for changes, ranked, marked in (({}, True, False), ({"throttled": True}, True, True),
                                        ({"firmware_brakes": ("hot",)}, True, True),
                                        ({"firmware_brakes": ("undervoltage",)}, False, False)):
            with self.subTest(changes):
                cputest.save_history([dataclasses.replace(clean, **changes)])
                bars = self.section().ranking
                mine = [(row, line) for row, line in enumerate(bars.report_lines())
                        if "A board of its own" in line]
                self.assertEqual(len(mine), ranked)
                for row, line in mine:
                    self.assertEqual(f"A board of its own · {mark}:" in line, marked, line)
                    tip = bars.tip_at((row + 0.5) * bars._row_height())
                    self.assertEqual(_("cputest.ranking.braked.tip") in tip, marked)
                self.assertEqual(sum(mark in line for line in bars.report_lines()), int(marked))

    def test_a_test_of_another_engine_isnt_among_the_others(self):
        """Its rays show, in the list and the result, but with no score to
        set beside the table's."""
        scale = cputest.reference_scales()[0]
        rate = cputest._reference()["tables"][scale]["all"]
        second = cputest.Result(timestamp=time.time(), threads_asked="all",
                                seconds_asked=cputest.STANDARD_S, rate=rate, rays_per_s=5.0e7,
                                logical=16, table=scale, engine_version=999,
                                brand="A processor of its own", background_pct=0.9)
        first = dataclasses.replace(second, engine_version=1, timestamp=second.timestamp - 60)
        # And a later one that isn't comparable doesn't empty it.
        for results, shown in (([second], False), ([first], True), ([second, first], True)):
            with self.subTest(engines=[result.engine_version for result in results]):
                cputest.save_history(results)
                section = self.section()
                self.assertTrue(section.ranking._rows)
                self.assertEqual(any(row[2] for row in section.ranking._rows), shown)

    def test_the_comparison_paints_this_machine_in_the_accent(self):
        from PySide6.QtGui import QColor, QFontMetrics

        from silux.ui.pages.cputest import RankingBars

        bars = RankingBars(self.palette)
        self.addCleanup(bars.deleteLater)
        bars.resize(400, 100)
        bars.set_rows([("Ryzen 7 5800X3D", 1000.0, False), ("Core i5-10400", 600.0, True)])
        bars.show()
        self.app.processEvents()
        image = bars.grab().toImage()
        # Each row is one line, its bar centred on it, between the names'
        # column and the figures'.
        step = bars.sizeHint().height() // 2
        middle = QFontMetrics(bars._font).height() // 2
        mine = QColor(image.pixel(round(400 * 0.55), step + middle))
        theirs = QColor(image.pixel(round(400 * 0.55), middle))
        self.assertEqual(mine.rgb(), self.palette.q("accent").rgb())
        self.assertNotEqual(theirs.rgb(), mine.rgb())

    def test_a_laptops_processor_says_so(self):
        """The author asked for laptops marked (December 2026): a T14 beside
        desktops is no like with like."""
        from silux.ui.pages.cputest import RankingBars

        bars = RankingBars(self.palette)
        self.addCleanup(bars.deleteLater)
        bars.set_rows([("Ryzen 7 5800X3D", 1003.0, False, False),
                       ("Core i5-1135G7", 281.0, False, True)])
        self.assertEqual(bars.report_lines()[1],
                         f"- Core i5-1135G7 · {_('cputest.ranking.laptop')}: 281")

    def test_ten_processors_fit_where_four_did(self):
        """A row was two and a half lines, its name over its bar: one line
        now, the name, the bar and the figure side by side."""
        from PySide6.QtGui import QFontMetrics

        from silux.ui.pages.cputest import RankingBars

        bars = RankingBars(self.palette)
        self.addCleanup(bars.deleteLater)
        bars.set_rows([(f"CPU {n}", 100.0 * n, n == 3, False) for n in range(1, 11)])
        line = QFontMetrics(bars._font).height()
        self.assertLessEqual(bars.sizeHint().height(), 10 * 1.6 * line)

    def test_the_comparison_says_its_bars_in_the_report(self):
        """With a fifth processor in the table (December 2026) the card
        showed its bars, and the report, an empty «Comparación»: painted by
        hand, the bars said nothing to it."""
        from silux.ui.pages.cputest import RankingBars

        bars = RankingBars(self.palette)
        self.addCleanup(bars.deleteLater)
        bars.set_rows([("Ryzen 7 5800X3D", 1003.0, False), ("Core i5-10400", 505.0, True)])
        self.assertEqual(bars.report_lines(),
                         [f"- Ryzen 7 5800X3D: {render.thousands(1003)}",
                          f"- Core i5-10400: 505 ({_('cputest.ranking.this').lower()})"])

    def test_the_image_to_share_says_what_it_was_under_the_picture(self):
        from PySide6.QtGui import QColor, QImage

        from silux.ui.tarjeta import draw_cpu_test

        picture = QImage(1280, 720, QImage.Format.Format_RGB32)
        picture.fill(QColor(200, 120, 40))
        image = draw_cpu_test(picture, ["AMD Ryzen 7 5800X3D · 8 núcleos / 16 hilos",
                                        "51.2 M rayos/s", "Render · 16 hilos · 5 min · AVX2"])
        self.assertEqual((image.width(), image.height()), (1280, 720 + 144))
        self.assertEqual(QColor(image.pixel(640, 300)).rgb(), QColor(200, 120, 40).rgb())
        band = {image.pixel(x, y) for x in range(0, 1280, 7) for y in range(725, 860, 5)}
        self.assertGreater(len(band), 2)

    def test_save_image_writes_the_png_where_it_is_asked(self):
        import pathlib
        import tempfile

        from PySide6.QtGui import QColor, QImage

        section = self.section()
        picture = QImage(64, 36, QImage.Format.Format_RGB32)
        picture.fill(QColor(10, 20, 30))
        path = pathlib.Path(tempfile.mkdtemp()) / "render.png"
        section._run.results = [cputest.Result(timestamp=1.0, rate=1.0)]
        with mock.patch.object(section, "share_image", return_value=picture), \
                mock.patch("silux.ui.pages.cputest.QFileDialog.getSaveFileName",
                           return_value=(str(path), "")):
            section.save_image()
        self.assertTrue(path.exists())
        self.assertEqual(QImage(str(path)).size(), picture.size())
        self.assertIn("render.png", section.result_panel.saved.text())

    def test_another_test_under_way_blocks_it(self):
        section = self.section()
        section.set_blocked("Memoria")
        self.assertFalse(section.run_button.isEnabled())
        self.assertEqual(section.blocked_note.text(), _("bench.tabs.busy").format(test="Memoria"))
        section.set_blocked(None)
        self.assertTrue(section.run_button.isEnabled())
        self.assertFalse(section.blocked_note.isVisibleTo(section))


@unittest.skipUnless(NATIVE is not None, "this branch's silux_bench isn't installed")
class TestWithTheModule(Case):

    def short(self, section, seconds: float = 60.0):
        """Two CPUs, and the warm-up short: the plans the section makes otherwise."""
        plans = section.plans()
        section.plans = lambda *_cpus: tuple(dataclasses.replace(plan, cpus=plan.cpus[:2],
                                                                 seconds=seconds, warmup=0.2)
                                             for plan in plans)

    def test_while_it_runs_the_earlier_tests_stay_under_the_cores(self):
        section = self.section(width=1700)
        self.addCleanup(self.finish, section)
        self.short(section)
        section.start()
        self.assertTrue(wait(lambda: section._run.live is not None))
        self.app.processEvents()
        # To compare the rate now with yours; and the column beside the
        # picture isn't left mostly empty.
        self.assertTrue(section.cores_panel.isVisibleTo(section))
        self.assertTrue(section.history_card.isVisibleTo(section))
        self.assertGreater(section.history_card.y(), section.cores_panel.y())
        # Only where they fit beside the picture: with 128 threads they made
        # the column taller than it, and left a gap under the picture.
        section.stage.set_room(500)
        base = shared_snapshot(EQUIPOS / "5800x3d")
        logical = tuple(dataclasses.replace(base.cpu.logical[0], index=i, core_id=i // 2)
                        for i in range(128))
        section.apply(dataclasses.replace(base, cpu=dataclasses.replace(base.cpu,
                                                                         logical=logical)))
        # The mosaic's new height goes up from layout to layout, one turn
        # of the loop each.
        for _turn in range(5):
            self.app.processEvents()
        stage = section.stage
        self.assertTrue(stage.wide)
        self.assertLessEqual(stage._side_height(stage.side.width()), section.view.height(),
                             ("shown", section.history_card.isVisibleTo(section),
                              section.ranking_card.isVisibleTo(section),
                              "cores", section.cores_panel.height()))
        self.assertFalse(section.ranking_card.isVisibleTo(section))

    def test_it_paints_as_it_goes_and_says_how_it_goes(self):
        section = self.section()
        self.addCleanup(self.finish, section)
        self.short(section)
        section.start()
        run = section._run
        self.assertTrue(wait(lambda: run.live is not None and run.live.active
                             and run.live.rays_per_s is not None and run.live.history))
        self.assertLessEqual(set(section.view.active), set(run.plan.cpus))
        self.assertEqual(section.view.active, run.live.active)
        # The line follows the reports at most every PAINT_MS: it catches up.
        self.assertTrue(wait(lambda: section.progress.label.text()
                             == render.cpu_test_progress(run.live, run.plan)))
        self.assertNotEqual(run.picture.memory[:], bytes(len(run.picture.memory)))
        self.assertTrue(section.cancel_button.isVisibleTo(section))
        self.assertFalse(section.run_button.isVisibleTo(section))
        self.assertFalse(section.threads_box.isVisibleTo(section))
        # The cores and the rate of the moment, with its curve.
        self.assertTrue(section.cores_panel.rate_part.isVisibleTo(section))
        self.assertTrue(wait(lambda: section.cores_panel.rate.text()
                             == render.rays_per_second(run.live.rays_per_s)))
        self.assertTrue(wait(lambda: section.cores_panel.curve._values == run.live.history))
        # A line of some 150 px at most, not a wall.
        curve = section.cores_panel.curve
        self.assertLessEqual(curve.height(), curve.maximumHeight())

        section.cancel_button.click()
        self.assertTrue(wait(lambda: not section.running))
        self.assertTrue(section.result_panel.isVisibleTo(section))
        self.assertEqual(section.result_panel.checked.text(), _("cputest.reason.cancelled"))
        self.assertEqual(section.view.active, {})
        # The picture stays, and a stopped test isn't saved.
        self.assertIs(section.view._picture, run.picture)
        self.assertEqual(cputest.load_history(), [])

    def test_a_finished_test_puts_its_result_in_place_of_the_cores(self):
        section = self.section()
        self.addCleanup(self.finish, section)
        self.short(section, seconds=1.0)
        # The window hands every snapshot to the run.
        snapshot = shared_snapshot(EQUIPOS / "i5-10400-turbo")
        section._run.take(snapshot)
        section.start()
        self.assertTrue(wait(lambda: not section.running and section._run.result is not None))
        result = section._run.result
        self.assertTrue(result.measured, (result.reason, result.detail))
        panel = section.result_panel
        self.assertTrue(panel.isVisibleTo(section))
        self.assertFalse(section.cores_panel.isVisibleTo(section))
        self.assertEqual(panel.checked.text(), render.cpu_test_checked(result))
        self.assertEqual(panel.checked.property("tone"), "yes")
        # Its score, set against the reference of its own table, with its
        # rays under it.
        self.assertEqual(panel.figure.text(), render.cpu_test_figure(result))
        self.assertIsNotNone(cputest.score(result))
        self.assertEqual(panel.secondary.text(), render.rays_per_second(result.rays_per_s))
        self.assertEqual(panel.what.text(), render.cpu_test_what(result))
        self.assertEqual(result.table, NATIVE.cpu_info()["table"])
        # How it went, second by second, in the height beside the picture.
        self.assertEqual(panel.curve._values, section._run.histories[0])
        self.assertEqual(panel.curve.isVisibleTo(section), len(panel.curve._values) >= 2)
        # With the conditions of the snapshots it was given.
        self.assertEqual((result.governor, result.temperature_start_c),
                         (snapshot.cpu.types[0].clocks.governor, snapshot.cpu.temperature_c))
        self.assertIsNotNone(result.background_pct)
        self.assertEqual(cputest.load_history(), [result])
        self.assertTrue(section.run_button.isVisibleTo(section)
                        and section.run_button.isEnabled())

    def test_all_and_one_runs_both_and_says_both(self):
        section = self.section()
        self.addCleanup(self.finish, section)
        section.threads_box.setCurrentIndex(section.threads_box.findData(cputest.BOTH))
        self.short(section, seconds=0.6)
        phases = []
        section._run.phase_started.connect(phases.append)
        section.start()
        self.assertTrue(wait(lambda: not section.running and len(section._run.results) == 2,
                             seconds=60))
        every, one = section._run.results
        self.assertEqual((every.threads_asked, one.threads_asked), ("all", "one"))
        self.assertEqual(phases, [1])
        self.assertTrue(every.measured and one.measured)
        self.assertEqual(section.result_panel.scaling.text(),
                         render.cpu_test_scaling(every, one))
        self.assertTrue(section.result_panel.second.isVisibleTo(section))
        self.assertEqual(cputest.load_history(), [one, every])

    def test_the_second_run_says_so_over_the_picture_while_it_fills(self):
        # Between all threads and one the picture goes back to black: the
        # words over it say why, until it is whole again.
        from silux.ui.pages.cputest import CpuTestRun

        run = CpuTestRun()
        self.addCleanup(run.deleteLater)
        picture = cputest.Picture(WIDTH, HEIGHT)
        self.addCleanup(picture.close)
        run.picture, run.tile, run._tiles = picture, TILE, 4
        run.plans = cputest.make_plans([0, 1], cputest.BOTH, seconds=60.0)
        section = self.section(run)
        run._thread = mock.Mock()
        self.addCleanup(setattr, run, "_thread", None)
        run._begin(0)
        run._on_message({"done": [[0, 0, 0]], "active": [], "ns": 10**9, "rays": 1})
        section._show_lines()
        self.assertEqual(section.view._captions[0], "")
        run._begin(1)
        run._on_message({"done": [[0, 0, 0]], "active": [], "ns": 10**9, "rays": 1})
        section._show_lines()
        self.assertEqual(section.view._captions[0], "Ahora con un hilo")
        run._on_message({"done": [[0, tile, 0] for tile in range(4)], "active": [],
                         "ns": 2 * 10**9, "rays": 1})
        section._show_lines()
        self.assertEqual(section.view._captions[0], "")

    def test_a_section_made_while_it_runs_picks_it_up_with_its_picture(self):
        from silux.ui.pages.cputest import CpuTestRun

        run = CpuTestRun()
        self.addCleanup(run.deleteLater)
        first = self.section(run)
        self.addCleanup(self.finish, first)
        self.short(first)
        first.start()
        self.assertTrue(wait(lambda: run.live is not None and run.live.units > 0))
        # What the window does when it rebuilds its pages.
        first.deleteLater()
        self.app.processEvents()
        second = self.section(run)
        self.assertIs(second.view._picture, run.picture)
        self.assertTrue(second.cancel_button.isVisibleTo(second))
        self.assertFalse(second.run_button.isVisibleTo(second))
        units = run.live.units
        self.assertTrue(wait(lambda: run.live.units > units))
        self.assertTrue(wait(lambda: second.progress.label.text()
                             == render.cpu_test_progress(run.live, run.plan)))
        second.cancel_button.click()
        self.assertTrue(wait(lambda: not second.running))
        self.assertEqual(second.result_panel.checked.text(), _("cputest.reason.cancelled"))

    def test_the_large_view_shows_the_same_picture_and_says_how_it_goes(self):
        section = self.section()
        self.addCleanup(self.finish, section)
        section.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        self.short(section)
        section.show_big()
        big = section.big
        self.assertIsNotNone(big)
        # Before a test, the finished scene.
        self.assertIsNotNone(big.view._teaser)
        section.start()
        run = section._run
        self.assertTrue(wait(lambda: run.live is not None and run.live.active))
        self.assertIs(big.view._picture, run.picture)
        self.assertTrue(wait(lambda: big.view.active == run.live.active))
        top, bottom = big.view._captions
        self.assertIn(_("cputest.big.hint"), top)
        self.assertTrue(bottom.startswith(render.cpu_test_progress(run.live, run.plan)[:4]))
        # The machine, and its threads said once.
        big._hint.timeout.emit()
        self.assertEqual(big.view._captions[0],
                         "Silux · Render · AMD Ryzen 7 5800X3D · 8 núcleos / 16 hilos · Todos")
        # On black, whatever the theme.
        self.assertEqual(big.view._backdrop.rgb(), 0xFF000000)
        # The keys' words go a moment after, and come back when the pointer
        # moves.
        big._hint.timeout.emit()
        self.assertNotIn(_("cputest.big.hint"), big.view._captions[0])
        from PySide6.QtCore import QEvent, QPointF, Qt
        from PySide6.QtGui import QMouseEvent

        move = QMouseEvent(QEvent.Type.MouseMove, QPointF(10, 10), QPointF(10, 10),
                           Qt.MouseButton.NoButton, Qt.MouseButton.NoButton,
                           Qt.KeyboardModifier.NoModifier)
        big.eventFilter(big.view, move)
        self.assertIn(_("cputest.big.hint"), big.view._captions[0])
        # H: the picture alone; again, with its frames.
        big.toggle_overlays()
        self.assertFalse(big.view.overlays)
        big.toggle_overlays()
        self.assertTrue(big.view.overlays)
        # F11 and Esc: full screen and back, and Esc again closes it.
        big.toggle_full_screen()
        self.assertTrue(big.isFullScreen())
        big.leave()
        self.assertFalse(big.isFullScreen())
        big.leave()
        self.assertTrue(wait(lambda: section.big is None))


class TestTheRun(Case):

    def test_the_picture_comes_out_of_the_noise_once_and_stays_clean(self):
        # Starting it again every while looked like a fault: once whole, the
        # picture stays as it is until the end, however long the test.
        from silux.ui.pages.cputest import CpuTestRun

        run = CpuTestRun()
        picture = cputest.Picture(WIDTH, HEIGHT)
        self.addCleanup(picture.close)
        run.picture, run._tiles = picture, 4
        run.plans = (cputest.make_plan([0, 1], seconds=300.0),)
        run._begin(0, announce=False)
        for seconds in range(5, 360, 5):
            run._on_message({"done": [[0, tile, 0] for tile in range(4)], "active": [],
                             "ns": seconds * 10**9, "rays": 1})
        self.assertEqual(picture.restarts(), 0)
        # Every tile stays arrived: no grain comes back over them.
        self.assertEqual(run.live.shown, {0, 1, 2, 3})


    def test_it_runs_until_its_end_is_handled_not_until_its_thread_is_gone(self):
        from silux.ui.pages.cputest import CpuTestRun

        run = CpuTestRun()
        self.addCleanup(run.deleteLater)
        ended = []
        run.finished.connect(ended.append)
        with mock.patch.object(cputest, "native_module", return_value=None):
            self.assertTrue(run.start([cputest.make_plan([0], seconds=1.0)]))
            run._thread.join(10)
            # The thread is gone and its end not handled yet: another test
            # can't start, or that end would be taken for the new one's.
            self.assertTrue(run.running)
            self.assertFalse(run.start([cputest.make_plan([0], seconds=1.0)]))
            self.assertTrue(wait(lambda: ended))
        self.assertFalse(run.running)
        self.assertEqual(ended[0][0].reason, "no_module")

    def test_while_it_runs_the_machine_neither_sleeps_nor_locks_its_screen(self):
        from silux.ui.pages.cputest import CpuTestRun

        run = CpuTestRun()
        self.addCleanup(run.deleteLater)
        run._inhibition = mock.Mock()
        with mock.patch.object(cputest, "native_module", return_value=None):
            self.assertTrue(run.start([cputest.make_plan([0], seconds=1.0)]))
            run._inhibition.hold.assert_called_once_with(_("cputest.inhibit.why"))
            run._inhibition.release.assert_not_called()
            self.assertTrue(wait(lambda: not run.running))
        run._inhibition.release.assert_called_once_with()

    def test_it_starts_when_nothing_can_keep_the_machine_awake(self):
        """An AppImage without QtDBus: the test runs without being held."""
        import sys

        from silux.ui.pages.cputest import CpuTestRun

        run = CpuTestRun()
        self.addCleanup(run.deleteLater)
        with mock.patch.object(cputest, "native_module", return_value=None), \
                mock.patch.dict(sys.modules, {"PySide6.QtDBus": None}), \
                mock.patch("sys.stderr"):
            self.assertTrue(run.start([cputest.make_plan([0], seconds=1.0)]))
            self.assertTrue(run.running)
            self.assertEqual(run._inhibition.held, ())
            self.assertTrue(wait(lambda: not run.running))

    def test_a_failure_in_its_thread_still_ends_it(self):
        from silux.ui.pages.cputest import CpuTestRun

        run = CpuTestRun()
        self.addCleanup(run.deleteLater)
        with mock.patch.object(cputest, "native_module", return_value=None), \
                mock.patch.object(cputest, "run", side_effect=RuntimeError("broken")), \
                mock.patch("threading.excepthook"):
            run.start([cputest.make_plan([0], seconds=1.0)])
            self.assertTrue(wait(lambda: not run.running))


class TestTheWindowsSnapshots(Case):

    def test_every_snapshot_reaches_the_run_whatever_page_is_open(self):
        from tests.test_settings_feedback import _window

        window = _window()
        self.addCleanup(window.close)
        window.select_section("Sensores")
        first = shared_snapshot(EQUIPOS / "i5-10400-turbo")
        window._on_sample(first)
        run = window._cpu_run
        with mock.patch.object(cputest, "native_module", return_value=None):
            self.assertTrue(run.start([cputest.make_plan([0], seconds=1.0)]))
            window._on_sample(_hotter(first, 25.0))
            self.assertTrue(wait(lambda: run.result is not None))
        start = first.cpu.temperature_c
        self.assertEqual((run.result.temperature_start_c, run.result.temperature_peak_c),
                         (start, start + 25.0))


class TestOneTestAtATime(Case):

    def test_the_render_and_every_other_test_wait_for_each_other(self):
        from silux.settings import Preferences
        from silux.ui.pages.benchmarks import BenchmarksPage

        page = BenchmarksPage(self.palette, Preferences().normalized())
        self.addCleanup(page.deleteLater)
        page.show()
        busy = _("bench.tabs.busy")
        render_test = page.render_test
        # It is the processor's tab.
        self.assertIs(render_test.parentWidget(), page.cpu_tab.widget())
        render_test.running_changed.emit(True)
        for button in (page.memory_tab.run_button, page.disk_tab.run_button):
            self.assertFalse(button.isEnabled())
        self.assertEqual(page.memory_tab.blocked_note.text(),
                         busy.format(test=_("cputest.title")))
        render_test.running_changed.emit(False)
        self.assertTrue(page.memory_tab.run_button.isEnabled())
        for tab, name in ((page.memory_tab, "bench.tab.memory"),
                          (page.disk_tab, "bench.tab.disk")):
            tab.running_changed.emit(True)
            self.assertFalse(render_test.run_button.isEnabled())
            self.assertEqual(render_test.blocked_note.text(), busy.format(test=_(name)))
            tab.running_changed.emit(False)
            self.assertTrue(render_test.run_button.isEnabled())
            self.assertFalse(render_test.blocked_note.isVisibleTo(render_test))
