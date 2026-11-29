"""The processor test in Performance, mounted for real: the picture over the
shared memory with a frame on each CPU's tile, the header that says what
will run, the cores or the result beside the picture, the large view and
one test at a time. What runs the native module is skipped where this
branch's isn't installed, and runs on two CPUs."""

import dataclasses
import time
import unittest
from unittest import mock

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
        # And the line on a plate of the surface's colour, in the middle:
        # somewhere between its letters, that colour.
        surface = self.palette.q("surface")
        plate = [self.colour(view, 320, y) for y in range(160, 200, 2)]
        self.assertTrue(any(abs(c.red() - surface.red()) + abs(c.green() - surface.green())
                            + abs(c.blue() - surface.blue()) < 30 for c in plate))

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
        with mock.patch.object(view, "update") as update:
            view.set_captions("Silux · Render", "0:11 de 5:00")
        region = update.call_args.args[0]
        self.assertTrue(region.contains(QPoint(320, 350)))
        self.assertFalse(region.contains(QPoint(320, 180)))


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

    def test_the_line_of_a_test_under_way(self):
        plan = cputest.make_plan([0, 1], seconds=300)
        live = cputest.Live(plan.cpus, 576)
        live.take({"done": [[3, 17, 0]], "active": [], "ns": 2_000_000_000, "rays": 0})
        self.assertEqual(render.cpu_test_progress(live, plan),
                         "Calentando · vuelta 4 · 1 cuadro comprobado")
        live.take({"done": [[8, 18, 1], [8, 2, 0]], "active": [],
                   "ns": 130_000_000_000, "rays": 20_000_000})
        self.assertEqual(render.cpu_test_progress(live, plan),
                         "2:07 de 5:00 · vuelta 9 · 3 cuadros comprobados")
        i18n.set_language("en")
        self.assertEqual(render.cpu_test_progress(live, plan, "one"),
                         "One thread · 2:07 of 5:00 · pass 9 · 3 tiles checked")

    def test_the_choices_and_what_they_do(self):
        self.assertEqual([render.cpu_test_length(s) for s in cputest.DURATIONS],
                         ["Rápida · 1 min", "Estándar · 5 min", "Estabilidad · 10 min",
                          "Estabilidad · 20 min", "Estabilidad · 30 min"])
        self.assertEqual(render.cpu_test_about("all", 300.0, 16, None),
                         "Cinco minutos con los 16 hilos al 100 %. "
                         "Es la medida que se compara con otros equipos.")
        self.assertEqual(render.cpu_test_about("one", 60.0, 16, 3),
                         "Un minuto con un solo hilo al 100 %, en la CPU 3. "
                         + _("cputest.use.quick"))
        self.assertTrue(render.cpu_test_about("both", 1200.0, 1, None).startswith(
            "Veinte minutos con su único hilo al 100 %, dos veces."))
        i18n.set_language("en")
        self.assertEqual(render.cpu_test_about("all", 300.0, 16, None),
                         "Five minutes with all 16 threads at 100 %. "
                         "It's the figure that compares with other computers.")

    def test_what_a_finished_test_says(self):
        threads = tuple(cputest.Thread(cpu, 10, 1.0, 4350.0) for cpu in range(16))
        result = cputest.Result(timestamp=1.0, seconds_asked=300.0, isa="avx2", rate=1.8e9,
                                rays_per_s=5.01e7, checked=13_544, threads=threads,
                                curve=(1000.0, 990.0, 970.0), temperature_peak_c=81.4)
        self.assertEqual(render.cpu_test_checked(result),
                         f"{render.thousands(13_544)} cuadros comprobados, ninguno mal")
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
                         f"{render.thousands(12_345)} cuadros comprobados, ninguno mal")
        wrong = cputest.Result(timestamp=1.0, checked=900, wrong=2, reason="wrong_units")
        self.assertEqual(render.cpu_test_outcome(wrong),
                         _("cputest.wrong").format(wrong="2", checked="900"))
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
                         "Otros programas ocupan un 23 % del procesador: ciérralos si puedes,"
                         " o la cifra saldrá más baja.")
        result = cputest.Result(timestamp=1.0, background_pct=7.6, throttled=True,
                                throttled_ms=1500)
        self.assertEqual(render.cpu_test_after("busy", result),
                         "Otros programas se llevaron un 8 % del procesador mientras se medía:"
                         " la cifra sale más baja.")
        self.assertEqual(render.cpu_test_after("throttled", result),
                         "El procesador se frenó por temperatura durante 1.5 s.")
        untimed = dataclasses.replace(result, throttled_ms=None)
        self.assertEqual(render.cpu_test_after("throttled", untimed),
                         _("cputest.after.throttled.untimed"))


class TestTheSection(Case):
    """The header, the picture and the panel, without running anything."""

    def test_it_offers_render_now_the_three_threads_and_five_lengths(self):
        section = self.section()
        self.assertEqual(section.test_box.count(), 2)
        self.assertFalse(section.test_box.model().item(1).isEnabled())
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

    def test_before_it_starts_it_says_what_would_spoil_it(self):
        section = self.section()
        laptop = shared_snapshot(EQUIPOS / "i5-8350u")
        batteries = tuple(dataclasses.replace(battery, status="bat.status.discharging")
                          for battery in laptop.batteries)
        section.apply(dataclasses.replace(laptop, batteries=batteries))
        notice = section._before
        self.assertIsNotNone(notice)
        self.assertIn(_("cputest.warn.battery"), notice.findChild(
            type(section.about), "NoticeBody").text())
        # The same notice the next second; without the battery's line when
        # plugged in, and none when nothing is left to say.
        section.apply(dataclasses.replace(laptop, batteries=batteries))
        self.assertIs(section._before, notice)
        plugged = dataclasses.replace(laptop, batteries=())
        section.apply(plugged)
        if cputest.warnings_before(plugged):
            self.assertNotIn(_("cputest.warn.battery"), section._before.findChild(
                type(section.about), "NoticeBody").text())
        else:
            self.assertIsNone(section._before)
        section.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        self.assertIsNone(section._before)

    def test_the_picture_fits_the_height_it_is_given_and_the_panel_goes_beside_or_under(self):
        section = self.section(width=1700)
        section.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        section.stage.set_room(500)
        self.app.processEvents()
        self.assertLessEqual(section.view.height(), 500)
        self.assertEqual(section.view.width(), section.view.widthForHeight(section.view.height()))
        self.assertTrue(section.stage.wide)
        # Beside it, two cells a row.
        self.assertGreaterEqual(section.cores_panel.cores.width(),
                                2 * section.cores_panel.cores._cell_w)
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
        section.plans = lambda: tuple(dataclasses.replace(plan, cpus=plan.cpus[:2],
                                                          seconds=seconds, warmup=0.2)
                                      for plan in plans)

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
        self.assertEqual(section.progress.label.text(),
                         render.cpu_test_progress(run.live, run.plan))
        self.assertNotEqual(run.picture.memory[:], bytes(len(run.picture.memory)))
        self.assertTrue(section.cancel_button.isVisibleTo(section))
        self.assertFalse(section.run_button.isVisibleTo(section))
        self.assertFalse(section.threads_box.isEnabled())
        # The cores and the rate of the moment, with its curve.
        self.assertTrue(section.cores_panel.rate_part.isVisibleTo(section))
        self.assertEqual(section.cores_panel.rate.text(),
                         render.rays_per_second(run.live.rays_per_s))
        self.assertGreater(section.cores_panel.curve.points, 0)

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
        self.assertEqual(panel.figure.text(), render.rays_per_second(result.rays_per_s))
        self.assertEqual(panel.what.text(), render.cpu_test_what(result))
        self.assertEqual(result.table, NATIVE.cpu_info()["table"])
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
        self.assertEqual(second.progress.label.text(),
                         render.cpu_test_progress(run.live, run.plan))
        second.cancel_button.click()
        self.assertTrue(wait(lambda: not second.running))
        self.assertEqual(second.result_panel.checked.text(), _("cputest.reason.cancelled"))

    def test_the_large_view_shows_the_same_picture_and_says_how_it_goes(self):
        section = self.section()
        self.addCleanup(self.finish, section)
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
        # F11 and Esc: full screen and back, and Esc again closes it.
        big.toggle_full_screen()
        self.assertTrue(big.isFullScreen())
        self.assertNotIn(_("cputest.big.hint"), big.view._captions[0])
        big.leave()
        self.assertFalse(big.isFullScreen())
        big.leave()
        self.assertTrue(wait(lambda: section.big is None))


class TestTheRun(Case):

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
        # It is at the top of the processor's tab.
        self.assertIs(render_test.parentWidget(), page.cpu_tab.widget())
        render_test.running_changed.emit(True)
        for button in (page.cpu_tab.run_button, page.cpu_tab.quick_button,
                       page.memory_tab.run_button, page.disk_tab.run_button):
            self.assertFalse(button.isEnabled())
        self.assertEqual(page.memory_tab.blocked_note.text(),
                         busy.format(test=_("cputest.title")))
        render_test.running_changed.emit(False)
        self.assertTrue(page.memory_tab.run_button.isEnabled())
        self.assertTrue(page.cpu_tab.run_button.isEnabled())
        for tab, name in ((page.cpu_tab, "bench.tab.cpu"), (page.memory_tab, "bench.tab.memory"),
                          (page.disk_tab, "bench.tab.disk")):
            tab.running_changed.emit(True)
            self.assertFalse(render_test.run_button.isEnabled())
            self.assertEqual(render_test.blocked_note.text(), busy.format(test=_(name)))
            tab.running_changed.emit(False)
            self.assertTrue(render_test.run_button.isEnabled())
            self.assertFalse(render_test.blocked_note.isVisibleTo(render_test))
