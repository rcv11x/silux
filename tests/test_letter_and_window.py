"""The letter and the page suit the window: on a large one both grow, instead
of leaving a third of the screen empty beside small text."""

import dataclasses
import json
import os
import tempfile
import unittest
from unittest import mock

from silux import __version__, render, settings
from tests import geometry, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtGui import QFontInfo
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QAbstractButton, QApplication, QComboBox, QLabel
except ImportError:                                    # pragma: no cover
    QApplication = None

# Windows as they come: (width, height) and the letter automatic gives them.
WINDOWS = {
    "the narrowest": ((480, 380), "normal"),
    "a laptop's": ((1280, 800), "normal"),
    "Full HD": ((1920, 1080), "normal"),
    "1200p": ((1920, 1200), "normal"),
    "ultrawide 1080p": ((2560, 1080), "normal"),
    "a portrait 1440p monitor": ((1440, 2560), "normal"),
    "1440p, maximised under a panel": ((2560, 1360), "mayor"),
    "1440p": ((2560, 1440), "mayor"),
    "ultrawide 1440p": ((3440, 1440), "mayor"),
    "half a 4K screen": ((1920, 2160), "normal"),
    "4K": ((3840, 2160), "máximo"),
}


class _WithItsOwnSettings(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": folder.name})
        patch.start()
        self.addCleanup(patch.stop)


class TestTheSizeSaved(_WithItsOwnSettings):
    """A size saved stays the option it was, and the size it was: the steps
    are the published ones, with «auto» besides."""

    def _loaded(self, **saved):
        settings.config_dir().mkdir(parents=True, exist_ok=True)
        settings.config_path().write_text(json.dumps(saved), encoding="utf-8")
        return settings.load().font_scale

    def test_automatic_without_a_file(self):
        self.assertEqual(settings.load().font_scale, "auto")

    def test_a_file_from_before(self):
        for saved, now in (("normal", "normal"), ("grande", "grande"), ("mayor", "mayor"),
                           ("máximo", "máximo"), ("enorme", "auto"), (None, "auto"),
                           (["grande"], "auto")):
            with self.subTest(saved=saved):
                self.assertEqual(self._loaded(font_scale=saved), now)
                # And one a build of these days had moved: as it was left.
                self.assertEqual(self._loaded(font_scale=saved, font_scale_migrated=True), now)
        self.assertEqual(self._loaded(theme="dark"), "auto")

    def test_the_sizes_of_2026_12_19(self):
        from silux.ui import theme
        self.assertEqual(theme.FONT_SCALES,
                         {"normal": 1.0, "grande": 1.15, "mayor": 1.3, "máximo": 1.5})

    def test_chosen_now_it_stays(self):
        for chosen in ("auto", "normal", "grande", "mayor", "máximo"):
            with self.subTest(chosen=chosen):
                settings.save(dataclasses.replace(settings.Preferences(), font_scale=chosen))
                self.assertEqual(settings.load().font_scale, chosen)


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheLetterThatSuits(unittest.TestCase):
    def test_each_window(self):
        from silux.ui import theme
        for name, (size, letter) in WINDOWS.items():
            with self.subTest(window=name):
                self.assertEqual(theme.letter_size("auto", *size), letter)

    def test_a_chosen_one_is_the_same_in_every_window(self):
        from silux.ui import theme
        for chosen in theme.FONT_SCALES:
            for name, (size, _letter) in WINDOWS.items():
                with self.subTest(chosen=chosen, window=name):
                    self.assertEqual(theme.letter_size(chosen, *size), chosen)

    def test_it_does_not_flicker_where_it_changes(self):
        from silux.ui import theme
        edge = (theme.FULL_HD[0] * 1.2, theme.FULL_HD[1] * 1.2)
        self.assertEqual(theme.letter_size("auto", *edge, "normal"), "mayor")
        below = (edge[0] - 20, edge[1] - 20)
        self.assertEqual(theme.letter_size("auto", *below, "normal"), "normal")
        self.assertEqual(theme.letter_size("auto", *below, "mayor"), "mayor")
        self.assertEqual(theme.letter_size("auto", *theme.FULL_HD, "mayor"), "normal")

    def test_every_step_is_seen(self):
        """At least one point more of the text than the one before."""
        from silux.ui import theme
        for density, base in theme.DENSITIES.items():
            sizes = [theme._escalar(base, factor).base_pt
                     for factor in theme.FONT_SCALES.values()]
            with self.subTest(density=density):
                self.assertEqual(sizes[0], base.base_pt)
                self.assertEqual(sizes, sorted(set(sizes)))


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheWindow(_WithItsOwnSettings):
    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def _window(self, width, height, choice="auto", **kept):
        from silux.ui import theme
        from silux.ui.app import MainWindow

        saved = theme.METRICS
        self.addCleanup(setattr, theme, "METRICS", saved)
        self.addCleanup(qt.reset_theme)
        prefs = settings.Preferences(font_scale=choice, window_width=width,
                                     window_height=height, welcome_shown=True,
                                     last_run_version=__version__, **kept).normalized()
        theme.apply(self.app, "dark", prefs.density,
                    theme.letter_size(choice, prefs.window_width, prefs.window_height))
        window = MainWindow(prefs)
        self.addCleanup(qt.close_and_delete, window)
        window.follow_its_size()
        window.show()
        window._on_sample(shared_snapshot(EQUIPOS / "5800x3d"))
        geometry.settle(self.app)
        return window

    def _resized(self, window, width, height):
        """As when the window has kept its new size for a moment."""
        window.resize(width, height)
        geometry.settle(self.app)
        self.assertTrue(window._resized.isActive())
        window._resized.stop()
        window._suit_the_letter()
        geometry.settle(self.app)

    def test_it_grows_with_the_window_and_back(self):
        from silux.ui import theme
        window = self._window(1280, 800)
        normal = theme.METRICS
        window.select_section("Gráficos")
        self._resized(window, 2560, 1440)
        self.assertGreater(theme.METRICS.base_pt, normal.base_pt)
        self.assertGreater(theme.METRICS.chart_height, normal.chart_height)
        # The page that was open, still there.
        self.assertIs(window.stack.currentWidget(), window.graphics_page)
        self._resized(window, 1280, 800)
        self.assertEqual(theme.METRICS, normal)
        # The choice is still automatic, not the size it gave.
        self.assertEqual(window.prefs.font_scale, "auto")

    def test_the_pages_are_built_only_when_the_letter_changes(self):
        window = self._window(1280, 800)
        page = window.home_page
        self._resized(window, 1500, 900)
        self.assertIs(window.home_page, page)

    def test_a_chosen_size_stays(self):
        from silux.ui import theme
        window = self._window(1280, 800, "normal")
        page, metrics = window.home_page, theme.METRICS
        self._resized(window, 2560, 1440)
        self.assertIs(window.home_page, page)
        self.assertEqual(theme.METRICS, metrics)

    def test_it_waits_for_a_test_to_end(self):
        window = self._window(1280, 800)
        page = window.home_page
        with mock.patch.object(type(window.benchmarks_page), "running", return_value="cpu"):
            window.resize(2560, 1440)
            geometry.settle(self.app)
            window._suit_the_letter()
            self.assertIs(window.home_page, page)
            self.assertTrue(window._resized.isActive())
        window._suit_the_letter()
        self.assertIsNot(window.home_page, page)

    def test_it_waits_for_what_is_open_over_the_window(self):
        """A file dialog went with the page it belonged to; the welcome kept
        half its text at the old size; the big render closed."""
        from PySide6.QtWidgets import QDialog

        def dialog(window):
            opened = QDialog(window.monitor_page)
            opened.setModal(True)
            opened.show()
            return opened

        def welcome(window):
            return window.show_welcome()

        def big_render(window):
            window.benchmarks_page.render_test.show_big()
            return window.benchmarks_page.render_test.big

        def whats_new(window):
            # Over the window and no window itself: its text was left at the
            # size before.
            return window.show_whats_new()

        for opens in (dialog, welcome, big_render, whats_new):
            with self.subTest(opens.__name__):
                window = self._window(1280, 800)
                page = window.home_page
                opened = opens(window)
                self.assertTrue(opened.isVisible())
                window.resize(2560, 1440)
                geometry.settle(self.app)
                window._suit_the_letter()
                self.assertIs(window.home_page, page)
                self.assertTrue(opened.isVisible())
                self.assertTrue(window._resized.isActive())
                opened.close()
                geometry.settle(self.app)
                window._suit_the_letter()
                self.assertIsNot(window.home_page, page)
                qt.close_and_delete(window)

    def test_a_recording_goes_on(self):
        """The page that records is built anew with the letter, and with the
        theme: the file stopped growing and nothing said so."""
        from silux.registro import SensorLog

        window = self._window(1280, 800)
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        log = SensorLog(os.path.join(folder.name, "session.csv"))
        window.monitor_page._registro = log
        window.monitor_page._pendiente_abrir = True
        self.addCleanup(log.close)
        # Each a sample of its own: the same one twice is written once.
        window._on_sample(dataclasses.replace(snapshot))
        self.assertEqual(log.rows, 1)
        self._resized(window, 2560, 1440)
        window._on_sample(dataclasses.replace(snapshot))
        self.assertEqual(log.rows, 2)
        window._on_preferences(dataclasses.replace(window.prefs, theme="light"))
        geometry.settle(self.app)
        window._on_sample(dataclasses.replace(snapshot))
        self.assertEqual(log.rows, 3)
        # Its button still says it is recording.
        self.assertEqual(window.monitor_page.record_button.objectName(), "Danger")

    def test_it_leaves_everyone_where_they_were(self):
        window = self._window(1280, 800)
        window.monitor_page.search.setText("cpu")
        window.benchmarks_page.select_tab("disk")
        window.select_section("CPU")
        geometry.settle(self.app)
        bar = window.stack.currentWidget().verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        bar.setValue(bar.maximum() // 2)
        # The theme takes the same path, in a window this page doesn't fit.
        window._on_preferences(dataclasses.replace(window.prefs, theme="light"))
        QTest.qWait(500)
        bar = window.stack.currentWidget().verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        self.assertAlmostEqual(bar.value() / bar.maximum(), 0.5, delta=0.1)
        self._resized(window, 2560, 1440)
        self.assertEqual(window.monitor_page.search.text(), "cpu")
        self.assertEqual(window.benchmarks_page.tab, "disk")

    def test_what_was_chosen_in_performance_stays_chosen(self):
        """Its lists went back to their defaults with the page, and the test
        started was another one than the one chosen."""
        from silux import disktest, i18n

        self.addCleanup(i18n.set_language, i18n.current())
        window = self._window(1500, 900)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        render_test, disk = window.benchmarks_page.render_test, window.benchmarks_page.disk_tab
        # Any choice but the one each list comes with.
        for box in (render_test.threads_box, render_test.length_box, disk.laps_box,
                    disk.pattern_box, disk.block_box, disk.depth_box):
            box.setCurrentIndex((box.currentIndex() + 1) % box.count())
        disk.profile_box.setCurrentIndex(disk.profile_box.findData(disktest.CUSTOM))
        # What «Usar 200 MiB» leaves: a size that isn't on the list.
        disk._offer = 200 * disktest.MIB
        disk._largest_that_fits()
        disk.write_box.setChecked(False)
        disk.choose(folder.name)
        chosen, before = window.benchmarks_page.choices(), disk.plan()
        self.assertEqual((before.folder, before.bytes_, before.write),
                         (folder.name, 200 * disktest.MIB, False))

        def kept(page):
            self.assertIsNot(window.benchmarks_page, page)
            again = window.benchmarks_page
            self.assertEqual(again.choices(), chosen)
            self.assertEqual(again.disk_tab.plan(), before)
            self.assertFalse(again.disk_tab.custom_row.isHidden())
            # And what it says it will do is that.
            self.assertIn(render.file_size(200 * disktest.MIB), again.disk_tab.about.text())
            return again

        page = window.benchmarks_page
        self._resized(window, 2560, 1440)
        page = kept(page)
        for change in ({"theme": "light"}, {"density": "compact"}, {"language": "en"}):
            with self.subTest(change=change):
                window._on_preferences(dataclasses.replace(window.prefs, **change))
                geometry.settle(self.app)
                page = kept(page)
        # The next sample doesn't take them back either.
        window._on_sample(dataclasses.replace(shared_snapshot(EQUIPOS / "5800x3d")))
        self.assertEqual(window.benchmarks_page.choices(), chosen)

    def test_the_folder_of_the_disk_test_stays_from_another_page_too(self):
        """Out of sight, the page built anew has no list of places until it
        is opened: the theme changed from Settings put the test, and what it
        writes, back on the first disk of the list."""
        from silux import i18n
        from silux.ui.pages.disktest import DiskTestTab

        self.addCleanup(i18n.set_language, i18n.current())
        photo = shared_snapshot(EQUIPOS / "5800x3d")
        mounted = [(d.name, p.name) for d in photo.disks for p in d.partitions if p.mountpoint]
        folders = [tempfile.TemporaryDirectory() for _n in range(3)]
        for folder in folders:
            self.addCleanup(folder.cleanup)
        first, second, picked = (folder.name for folder in folders)
        # This machine can't write in the dump's own mounts.
        offered = [(first, *mounted[0]), (second, *mounted[1])]
        patch = mock.patch.object(DiskTestTab, "_offered_places", lambda _tab: list(offered))
        patch.start()
        self.addCleanup(patch.stop)

        for name, in_dialog, chosen, section, changes in (
                ("theme", None, second, "nav.settings", ({"theme": "light"},)),
                ("language", None, second, "nav.settings", ({"language": "en"},)),
                ("twice before going back", None, second, "nav.settings",
                 ({"theme": "light"}, {"theme": "dark"})),
                ("size", None, second, "nav.home", ()),
                ("from the dialog", picked, picked, "nav.settings", ({"theme": "light"},)),
                ("the list's after the dialog's", picked, second, "nav.settings",
                 ({"theme": "light"},))):
            with self.subTest(change=name):
                window = self._window(1280, 800)
                window.select_section("nav.benchmark")
                tab = window.benchmarks_page.disk_tab
                if in_dialog:
                    tab.choose(in_dialog)
                index = tab.place_box.findData(chosen)
                tab.place_box.setCurrentIndex(index)
                tab.place_box.activated.emit(index)
                self.assertEqual(tab.plan().folder, chosen)
                window.select_section(section)
                for change in changes:
                    window._on_preferences(dataclasses.replace(window.prefs, **change))
                    geometry.settle(self.app)
                if not changes:
                    self._resized(window, 2560, 1440)
                window._on_sample(dataclasses.replace(photo))
                window.select_section("nav.benchmark")
                again = window.benchmarks_page.disk_tab
                self.assertIsNot(again, tab)
                self.assertEqual(again.plan().folder, chosen)
                # Chosen there, another one is the one that stays.
                index = again.place_box.findData(first)
                again.place_box.setCurrentIndex(index)
                again.place_box.activated.emit(index)
                window._on_sample(dataclasses.replace(photo))
                self.assertEqual(again.plan().folder, first)
                qt.close_and_delete(window)

    def test_nothing_chosen_nothing_moves(self):
        window = self._window(1280, 800)
        before = window.benchmarks_page.choices()
        window._on_preferences(dataclasses.replace(window.prefs, theme="light"))
        geometry.settle(self.app)
        self.assertEqual(window.benchmarks_page.choices(), before)
        self.assertTrue(window.benchmarks_page.disk_tab.custom_row.isHidden())

    def _scrolled_half_way(self, window, section):
        window.select_section(section)
        geometry.settle(self.app)
        bar = window.stack.currentWidget().verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        bar.setValue(bar.maximum() // 2)

    def _share(self, window) -> float:
        bar = window.stack.currentWidget().verticalScrollBar()
        return bar.value() / bar.maximum() if bar.maximum() else 0.0

    def test_the_scroll_comes_back_however_long_the_page_takes(self):
        """Sensors fills its tree after it is laid out, a language change
        takes longer than a theme's, and so does a slow machine: tried once,
        50 ms later, the page stayed at its top."""
        from silux import i18n

        self.addCleanup(i18n.set_language, i18n.current())
        for section, changes in (("Sensores", ({"language": "en"}, {"language": "es"},
                                               {"theme": "light"})),
                                 ("CPU", ({"language": "en"}, {"language": "es"}))):
            window = self._window(1280, 800)
            for change in changes:
                with self.subTest(section=section, change=change):
                    self._scrolled_half_way(window, section)
                    window._on_preferences(dataclasses.replace(window.prefs, **change))
                    QTest.qWait(500)
                    self.assertAlmostEqual(self._share(window), 0.5, delta=0.1)
            qt.close_and_delete(window)

    def test_a_page_whose_height_comes_late(self):
        window = self._window(1280, 800)
        self._scrolled_half_way(window, "CPU")
        window._keep_the_place()
        content = window.stack.currentWidget().widget()
        window.stack.currentWidget().verticalScrollBar().setValue(0)
        content.setMinimumHeight(0)
        window._give_back_the_place()
        # It grows after the first tries.
        QTest.qWait(120)
        content.setMinimumHeight(content.height() + 900)
        QTest.qWait(500)
        self.assertAlmostEqual(self._share(window), 0.5, delta=0.1)

    def test_twice_in_a_row_and_whoever_scrolls_meanwhile(self):
        window = self._window(1280, 800)
        self._scrolled_half_way(window, "CPU")
        for theme_name in ("light", "dark"):
            window._on_preferences(dataclasses.replace(window.prefs, theme=theme_name))
        QTest.qWait(500)
        self.assertAlmostEqual(self._share(window), 0.5, delta=0.1)
        # Someone scrolls to the top before it has settled: it stays there.
        window._on_preferences(dataclasses.replace(window.prefs, theme="light"))
        QTest.qWait(80)
        window.stack.currentWidget().verticalScrollBar().setValue(0)
        QTest.qWait(500)
        self.assertEqual(self._share(window), 0.0)

    def test_a_minimised_big_render_holds_nothing(self):
        window = self._window(1280, 800)
        window.benchmarks_page.render_test.show_big()
        big = window.benchmarks_page.render_test.big
        self.addCleanup(big.close)
        self.assertTrue(window._something_open())
        big.showMinimized()
        geometry.settle(self.app)
        self.assertFalse(window._something_open())

    def test_closing_the_window_closes_the_big_render(self):
        """It is a window of its own, so Silux went on running with it and
        nothing measuring: minimised, with nothing to see either."""
        for state in ("open", "minimised", "full screen", "closed before", "never opened"):
            with self.subTest(state=state):
                window = self._window(1280, 800)
                section = window.benchmarks_page.render_test
                if state != "never opened":
                    section.show_big()
                    big = section.big
                    self.assertTrue(big.isVisible())
                    if state == "minimised":
                        big.showMinimized()
                    elif state == "full screen":
                        big.toggle_full_screen()
                    elif state == "closed before":
                        big.close()
                    geometry.settle(self.app)
                window.close()
                geometry.settle(self.app)
                # What Qt looks at to end the program.
                self.assertEqual([w for w in self.app.topLevelWidgets() if w.isVisible()], [])
                self.assertIsNone(section.big)

    def test_full_hd_is_as_it_was_with_the_sidebar_folded_too(self):
        from silux.ui.widgets import PAGE_MAX_WIDTH
        for size in ((1920, 1080), (1920, 1200)):
            for folded in (False, True):
                for density in ("compact", "normal", "spacious"):
                    window = self._window(*size, nav_folded=folded, density=density)
                    window.select_section("CPU")
                    geometry.settle(self.app)
                    with self.subTest(window=size, folded=folded, density=density):
                        self.assertLessEqual(window.stack.currentWidget().widget().width(),
                                             PAGE_MAX_WIDTH)
                    qt.close_and_delete(window)

    def test_the_sensor_columns_someone_widened_grow_too(self):
        window = self._window(1280, 800, sensor_columns=(300, 100, 100, 100, 100))
        before = window.prefs.sensor_columns
        self._resized(window, 2560, 1440)
        self.assertGreater(window.prefs.sensor_columns[0], before[0])

    def test_a_report_read_from_the_open_window_leaves_its_letter(self):
        """Its own window, never on screen, is 1400 px wide."""
        from silux.ui import full_report, theme
        window = self._window(2560, 1440)
        metrics, sheet = theme.METRICS, self.app.styleSheet()
        full_report.build(shared_snapshot(EQUIPOS / "5800x3d"), inside_app=True)
        self.assertEqual(theme.METRICS, metrics)
        self.assertEqual(self.app.styleSheet(), sheet)
        self.assertEqual(window._letter, "mayor")

    def test_the_page_uses_a_large_window(self):
        for (width, height), least, most in (((1280, 800), 0, 1600), ((1920, 1080), 1500, 1600),
                                             ((2560, 1440), 2000, 2300),
                                             ((3840, 1440), 2500, 2800)):
            window = self._window(width, height)
            for section in ("Inicio", "CPU", "Gráficos", "Sistema"):
                window.select_section(section)
                geometry.settle(self.app)
                page = window.stack.currentWidget()
                with self.subTest(window=(width, height), section=section):
                    self.assertGreaterEqual(page.widget().width(), least)
                    self.assertLessEqual(page.widget().width(), most)
                    self.assertLessEqual(page.widget().width(), page.viewport().width())

    def test_the_render_and_its_column_grow_with_the_window(self):
        from silux.ui import theme
        sizes = {}
        for size in ((1920, 1080), (2560, 1440)):
            window = self._window(*size)
            window.select_section("Rendimiento")
            geometry.settle(self.app)
            stage = window.benchmarks_page.render_test.stage
            self.assertTrue(stage.wide)
            picture, side = stage.view.size(), stage.side.width()
            sizes[size] = (picture.width(), side)
            with self.subTest(window=size):
                # Its proportions, and all the width between the two.
                self.assertAlmostEqual(picture.height(),
                                       stage.view.heightForWidth(picture.width()), delta=1)
                self.assertEqual(picture.width() + side + theme.METRICS.section_gap,
                                 stage.width())
        small, large = sizes.values()
        self.assertGreater(large[0], small[0] * 1.2)
        self.assertGreater(large[1], small[1])

    def test_no_text_is_left_out_of_the_letter(self):
        """A label with no font of its own takes the system's and stays small
        whatever the size: the names of Graphics' bars did."""
        window = self._window(1280, 800, "máximo")
        window.select_section("CPU")
        from silux.ui import theme
        least = theme.METRICS.small_pt + 1
        for row in range(window.nav.count()):
            window.nav.setCurrentRow(row)
            geometry.settle(self.app)
            for kind in (QLabel, QAbstractButton, QComboBox):
                for widget in window.stack.currentWidget().findChildren(kind):
                    text = (widget.currentText() if kind is QComboBox else widget.text())
                    if not text or not widget.isVisible():
                        continue
                    with self.subTest(section=window.nav.item(row).text(), text=text[:40]):
                        self.assertGreaterEqual(QFontInfo(widget.font()).pixelSize(), least)

    def test_performance_fits_the_narrowest_window_with_results_to_show(self):
        """With a memory test done, the narrowest window at the normal letter
        ran 26 px off in English, and with a larger one 200, the sidebar
        still there."""
        from silux import i18n, memtest
        from silux.ui import theme
        from silux.ui.widgets import Table
        from tests.test_memtest_page import recorded

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_DATA_HOME": folder.name,
                                             "XDG_STATE_HOME": folder.name})
        patch.start()
        self.addCleanup(patch.stop)
        memtest.append_history(recorded("i5-10400-window"))
        self.addCleanup(i18n.set_language, i18n.current())
        for language in ("es", "en"):
            i18n.set_language(language)
            for letter, factor in theme.FONT_SCALES.items():
                narrowest = theme._escalar(theme.NORMAL, factor).min_window_w
                window = self._window(narrowest, 700, letter, language=language)
                window.select_section("Rendimiento")
                page = window.benchmarks_page
                page.memory_tab.show_result(recorded())
                for name in ("cpu", "memory", "disk"):
                    page.select_tab(name)
                    geometry.settle(self.app)
                    tab = page.stack.currentWidget()
                    with self.subTest(language=language, letter=letter, tab=name):
                        self.assertLessEqual(tab.widget().width(), tab.viewport().width())
                        for table in tab.findChildren(Table):
                            if table.isVisible():
                                self.assertEqual(table.horizontalScrollBar().maximum(), 0)
                qt.close_and_delete(window)

    def test_a_tables_header_is_not_smaller_than_its_small_text(self):
        window = self._window(1280, 800)
        from silux.ui import theme
        small = QFontInfo(theme.ui_font(theme.METRICS.small_pt)).pixelSize()
        seen = 0
        for row in range(window.nav.count()):
            window.nav.setCurrentRow(row)
            geometry.settle(self.app)
            for label in window.stack.currentWidget().findChildren(QLabel, "ColumnTitle"):
                if label.isVisible() and label.text():
                    seen += 1
                    with self.subTest(title=label.text()):
                        self.assertGreaterEqual(QFontInfo(label.font()).pixelSize(), small)
        self.assertGreater(seen, 0)


if __name__ == "__main__":
    unittest.main()
