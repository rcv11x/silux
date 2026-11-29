"""The processor test's preview in Performance, mounted for real: the picture
over the shared memory with a frame on each CPU's tile, the card's row, and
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


class CardCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from silux.ui import theme

        cls.app = app()
        theme.apply(cls.app, "dark", "normal")
        cls.palette = theme.palette_for(cls.app, "dark")

    def setUp(self):
        cputest.clear_history()
        self.addCleanup(cputest.clear_history)

    def card(self, run=None):
        from silux.ui.pages.cputest import CpuTestCard

        card = CpuTestCard(self.palette, run=run)
        self.addCleanup(card.deleteLater)
        card.resize(900, 800)
        card.show()
        return card

    def finish(self, card) -> None:
        """Whatever a test left running ends before the next."""
        card.stop()
        self.assertTrue(wait(lambda: not card.running))


class TestTheView(CardCase):

    def view(self):
        from silux.ui.renderview import RenderView

        picture = cputest.Picture(WIDTH, HEIGHT)
        self.addCleanup(lambda: picture.memory.closed or picture.close())
        view = RenderView(self.palette)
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
        # and where it is, and the old frame is gone.
        with mock.patch.object(view, "update") as update:
            view.show_progress((), {7: 101})
        region = update.call_args.args[0]
        self.assertTrue(region.contains(QPoint(80, 62)) and region.contains(QPoint(100, 62)))
        self.assertFalse(region.contains(QPoint(300, 300)))
        self.assertNotEqual(self.colour(view, 80, 62).rgb(), accent.rgb())
        self.assertEqual(self.colour(view, 100, 62).rgb(), accent.rgb())
        with mock.patch.object(view, "update") as update:
            view.show_progress((), {})
        self.assertTrue(update.call_args.args[0].contains(QPoint(100, 62)))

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
        update.assert_not_called()
        self.assertEqual(view.active, {2: 9})


class TestTheLines(unittest.TestCase):

    def tearDown(self):
        i18n.set_language("es")

    def test_the_rate_in_millions_of_rays_or_that_it_is_coming(self):
        self.assertEqual(render.rays_per_second(41_230_000), "41.2 M rayos/s")
        self.assertEqual(render.rays_per_second(None), _("cputest.rate.pending"))
        i18n.set_language("en")
        self.assertEqual(render.rays_per_second(41_230_000), "41.2 M rays/s")

    def test_the_line_of_a_test_under_way(self):
        plan = cputest.make_plan([0, 1], seconds=60)
        live = cputest.Live(plan.cpus, 576)
        live.take({"done": [[3, 17, 0]], "active": [], "ns": 4_000_000_000, "rays": 0})
        self.assertEqual(render.cpu_test_live(live, plan),
                         "4 s de 1 min 3 s · vuelta 4 · 1 cuadro · midiendo el ritmo…")
        i18n.set_language("en")
        live.take({"done": [[3, 18, 1], [4, 2, 0]], "active": [],
                   "ns": 5_000_000_000, "rays": 20_000_000})
        self.assertEqual(render.cpu_test_live(live, plan),
                         "5 s of 1 min 3 s · pass 5 · 3 tiles · 20.0 M rays/s")

    def test_how_it_ended(self):
        done = cputest.Result(timestamp=1.0, rate=1e9, rays_per_s=4.1e7, checked=12_345,
                              table="e4fde39f")
        self.assertEqual(render.cpu_test_outcome(done),
                         f"{render.thousands(12_345)} cuadros comprobados, ninguno mal"
                         " · 41.0 M rayos/s de media · tabla e4fde39f")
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


class TestWithoutTheModule(CardCase):

    def test_it_says_what_it_needs_and_can_start_again(self):
        card = self.card()
        states = []
        card.running_changed.connect(states.append)
        with mock.patch.object(cputest, "native_module", return_value=None):
            card.run_button.click()
            self.assertTrue(wait(lambda: states == [True, False]))
        self.assertEqual(card.status.text(), _("cputest.reason.no_module"))
        self.assertTrue(card.run_button.isVisibleTo(card) and card.run_button.isEnabled())
        self.assertFalse(card.cancel_button.isVisibleTo(card))
        self.assertFalse(card.view.isVisibleTo(card))
        self.assertEqual(cputest.load_history(), [])

    def test_it_plans_every_cpu_the_snapshot_has(self):
        card = self.card()
        card.apply(shared_snapshot(EQUIPOS / "5800x3d"))
        with mock.patch.object(cputest, "native_module", return_value=None):
            plan = card.plan()
        self.assertEqual((plan.cpus, plan.threads, plan.report), (tuple(range(16)), "all", True))


@unittest.skipUnless(NATIVE is not None, "this branch's silux_bench isn't installed")
class TestWithTheModule(CardCase):

    def short(self, card, seconds: float = 60.0):
        """Two CPUs, and the warm-up short: the plan the card makes otherwise."""
        plan = card.plan()
        card.plan = lambda: dataclasses.replace(plan, cpus=plan.cpus[:2], seconds=seconds,
                                                warmup=0.2)

    def test_it_paints_as_it_goes_and_says_how_it_goes(self):
        card = self.card()
        self.addCleanup(self.finish, card)
        self.short(card)
        card.start()
        run = card._run
        self.assertTrue(wait(lambda: run.live is not None and run.live.active
                             and run.live.rays_per_s is not None))
        self.assertTrue(card.view.isVisibleTo(card))
        self.assertLessEqual(set(card.view.active), set(run.plan.cpus))
        self.assertEqual(card.view.active, run.live.active)
        self.assertEqual(card.status.text(), render.cpu_test_live(run.live, run.plan))
        self.assertNotEqual(run.picture.memory[:], bytes(len(run.picture.memory)))
        self.assertTrue(card.cancel_button.isVisibleTo(card))
        self.assertFalse(card.run_button.isVisibleTo(card))

        card.cancel_button.click()
        self.assertTrue(wait(lambda: not card.running))
        self.assertEqual(card.status.text(), _("cputest.reason.cancelled"))
        self.assertEqual(card.view.active, {})
        # The picture stays, and a stopped test isn't saved.
        self.assertTrue(card.view.isVisibleTo(card))
        self.assertEqual(cputest.load_history(), [])

    def test_a_finished_test_says_what_it_checked_and_is_saved(self):
        card = self.card()
        self.addCleanup(self.finish, card)
        self.short(card, seconds=1.0)
        # The window hands every snapshot to the run.
        snapshot = shared_snapshot(EQUIPOS / "i5-10400-turbo")
        card._run.take(snapshot)
        card.start()
        self.assertTrue(wait(lambda: card._run.result is not None))
        result = card._run.result
        self.assertTrue(result.measured, (result.reason, result.detail))
        self.assertEqual(card.status.text(), render.cpu_test_outcome(result))
        self.assertEqual(result.table, NATIVE.cpu_info()["table"])
        # With the conditions of the snapshots it was given.
        self.assertEqual((result.governor, result.temperature_start_c),
                         (snapshot.cpu.types[0].clocks.governor, snapshot.cpu.temperature_c))
        self.assertIsNotNone(result.background_pct)
        self.assertEqual(cputest.load_history(), [result])
        self.assertTrue(card.run_button.isVisibleTo(card) and card.run_button.isEnabled())

    def test_a_card_made_while_it_runs_picks_it_up_with_its_picture(self):
        from silux.ui.pages.cputest import CpuTestRun

        run = CpuTestRun()
        self.addCleanup(run.deleteLater)
        first = self.card(run)
        self.addCleanup(self.finish, first)
        self.short(first)
        first.start()
        self.assertTrue(wait(lambda: run.live is not None and run.live.units > 0))
        # What the window does when it rebuilds its pages.
        first.deleteLater()
        self.app.processEvents()
        second = self.card(run)
        self.assertTrue(second.view.isVisibleTo(second))
        self.assertIs(second.view._picture, run.picture)
        self.assertTrue(second.cancel_button.isVisibleTo(second))
        self.assertFalse(second.run_button.isVisibleTo(second))
        units = run.live.units
        self.assertTrue(wait(lambda: run.live.units > units))
        self.assertEqual(second.status.text(), render.cpu_test_live(run.live, run.plan))
        second.cancel_button.click()
        self.assertTrue(wait(lambda: not second.running))
        self.assertEqual(second.status.text(), _("cputest.reason.cancelled"))


class TestTheWindowsSnapshots(CardCase):

    def test_every_snapshot_reaches_the_run_whatever_page_is_open(self):
        from tests.test_settings_feedback import _window

        window = _window()
        self.addCleanup(window.close)
        window.select_section("Sensores")
        first = shared_snapshot(EQUIPOS / "i5-10400-turbo")
        window._on_sample(first)
        run = window._cpu_run
        with mock.patch.object(cputest, "native_module", return_value=None):
            self.assertTrue(run.start(cputest.make_plan([0], seconds=1.0)))
            window._on_sample(_hotter(first, 25.0))
            self.assertTrue(wait(lambda: run.result is not None))
        start = first.cpu.temperature_c
        self.assertEqual((run.result.temperature_start_c, run.result.temperature_peak_c),
                         (start, start + 25.0))


def _hotter(snapshot, degrees: float):
    cpu = dataclasses.replace(snapshot.cpu, package_temp_c=snapshot.cpu.temperature_c + degrees)
    return dataclasses.replace(snapshot, cpu=cpu)


class TestOneTestAtATime(CardCase):

    def test_the_render_and_every_other_test_wait_for_each_other(self):
        from silux.settings import Preferences
        from silux.ui.pages.benchmarks import BenchmarksPage

        page = BenchmarksPage(self.palette, Preferences().normalized())
        self.addCleanup(page.deleteLater)
        page.show()
        busy = _("bench.tabs.busy")
        # It is at the top of the processor's tab.
        self.assertIs(page.render_card.parentWidget(), page.cpu_tab.widget())
        page.render_card.running_changed.emit(True)
        for button in (page.cpu_tab.run_button, page.cpu_tab.quick_button,
                       page.memory_tab.run_button, page.disk_tab.run_button):
            self.assertFalse(button.isEnabled())
        self.assertEqual(page.memory_tab.blocked_note.text(),
                         busy.format(test=_("cputest.title")))
        page.render_card.running_changed.emit(False)
        self.assertTrue(page.memory_tab.run_button.isEnabled())
        self.assertTrue(page.cpu_tab.run_button.isEnabled())
        for tab, name in ((page.cpu_tab, "bench.tab.cpu"), (page.memory_tab, "bench.tab.memory"),
                          (page.disk_tab, "bench.tab.disk")):
            tab.running_changed.emit(True)
            self.assertFalse(page.render_card.run_button.isEnabled())
            self.assertEqual(page.render_card.blocked_note.text(), busy.format(test=_(name)))
            tab.running_changed.emit(False)
            self.assertTrue(page.render_card.run_button.isEnabled())
            self.assertFalse(page.render_card.blocked_note.isVisibleTo(page.render_card))
