"""Sensores' table as the closed design draws it.

Taller rows that grow with the font, a device as a band across the table,
the figures that aren't the reading in grey, a pinned sensor's device in grey
after its name, and a button that hides the curves. It is the same tree, so
what hangs from its rows (tooltips, folds, widths, sorting, pins, search, CSV
and the colour of each level) has its own tests.
"""

import dataclasses
import unittest

from tests import qt


class OnSensores(unittest.TestCase):
    """The window on Sensores with the 5800X3D's dump, one sensor pinned."""

    @classmethod
    def setUpClass(cls):
        from silux.ui import theme
        from tests.test_equipos import EQUIPOS, foto
        cls.app = qt.app()
        theme.apply(cls.app, "dark", "normal")
        cls.snapshot = foto(EQUIPOS / "5800x3d")[0]
        cls.pinned = next(s for s in cls.snapshot.sensors
                          if s.kind.value == "temperature" and not s.placeholder)

    def window(self, size=(1440, 900), **prefs):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow
        prefs.setdefault("sensor_pinned", (self.pinned.key,))
        prefs = dataclasses.replace(Preferences(), fluid_charts=False, **prefs).normalized()
        window = MainWindow(prefs)
        self.addCleanup(window.deleteLater)
        window.resize(*size)
        window.show()
        window.select_section("Sensores")
        window._on_sample(self.snapshot)
        window._on_sample(dataclasses.replace(self.snapshot))
        for _turn in range(5):
            self.app.processEvents()
        return window

    def tree(self, window):
        return window.monitor_page.tree

    def first_sensor_row(self, tree):
        device = tree.topLevelItem(1)
        category = device.child(0)
        return category.child(0)

    def cell_image(self, tree, item, column):
        rect = tree.visualItemRect(item)
        left = tree.columnViewportPosition(column)
        image = tree.viewport().grab().toImage()
        return image.copy(left, rect.top(), tree.columnWidth(column), rect.height())

    @staticmethod
    def brightest(image) -> int:
        return max(image.pixelColor(x, y).lightness()
                   for x in range(image.width()) for y in range(image.height()))


class TestTheTable(OnSensores):

    def test_a_row_is_taller_than_its_line(self):
        """1.65 lines of its text in Normal: 38 px with the large font."""
        from PySide6.QtGui import QFontMetrics

        from silux.ui import theme
        window = self.window()
        tree = self.tree(window)
        line = QFontMetrics(theme.ui_font(theme.METRICS.base_pt)).height()
        self.assertGreaterEqual(tree.sizeHintForRow(0), round(line * 1.6))

    def test_no_zebra_rows(self):
        self.assertFalse(self.tree(self.window()).alternatingRowColors())

    def test_min_and_average_are_grey(self):
        from silux.ui import theme
        tree = self.tree(self.window())
        row = self.first_sensor_row(tree)
        muted = theme.DARK.q("muted")
        for column in (2, 4):
            with self.subTest(column=column):
                self.assertEqual(row.foreground(column).color(), muted)
        self.assertNotEqual(row.foreground(1).color(), muted)

    def test_a_pinned_sensor_has_its_device_in_grey(self):
        from PySide6.QtGui import QFontMetrics
        window = self.window()
        tree = self.tree(window)
        row = tree.pinned_branch.child(0)
        name, device = row.text(0).split(" · ", 1)
        image = self.cell_image(tree, row, 0)
        label_end = (QFontMetrics(tree._label_font).horizontalAdvance(f"{name} · ")
                     + tree.indentation() * 2 + tree.iconSize().width())
        head = image.copy(0, 0, label_end, image.height())
        tail = image.copy(label_end, 0, image.width() - label_end, image.height())
        self.assertLess(self.brightest(tail) + 30, self.brightest(head))

    def test_a_pinned_device_takes_no_room_from_the_curve(self):
        """The grey « · device» is cut if it doesn't fit: the name column is
        as wide as without pins, and the curve keeps that room."""
        every = tuple(s.key for s in self.snapshot.sensors)[:100]
        bare = self.tree(self.window(sensor_pinned=()))
        pinned = self.tree(self.window(sensor_pinned=every))
        self.assertEqual(pinned.columnWidth(0), bare.columnWidth(0))

    def test_saved_widths_leave_the_curve_inside_the_table(self):
        """Widths saved in a wider window carry the curve's too: applied at
        1280 they pushed its end past the table's, and its last point was
        cut. The curve takes what the other columns leave, with its margin,
        however it was saved."""
        saved = (309, 125, 87, 87, 88, 328)
        window = self.window(size=(1280, 800), sensor_columns=saved)
        tree = self.tree(window)
        column = tree.TREND_COLUMN

        def margin() -> int:
            return (tree.viewport().width() - tree.columnViewportPosition(column)
                    - tree.columnWidth(column))

        # Applied again with the table up, as on a rebuild.
        tree.set_column_widths(saved)
        self.assertEqual(margin(), tree.TREND_MARGIN)
        # A figure that doesn't fit widens its column: the curve gives it back.
        tree._ensanchar_para(1, "8888.8 MHz")
        self.assertEqual(margin(), tree.TREND_MARGIN)

    def test_a_device_is_a_band_across_the_table(self):
        """Its row is painted to the end, the curve's column too."""
        from silux.ui import theme
        tree = self.tree(self.window())
        device = tree.topLevelItem(1)
        image = self.cell_image(tree, device, tree.TREND_COLUMN)
        centre = image.pixelColor(image.width() // 2, image.height() // 2)
        self.assertEqual(centre.name(), theme.DARK.q("surface_alt").name())


class TestInANarrowWindow(OnSensores):
    """At 900×680, the window Silux opens with, the maximum and the average
    were behind the tree's side bar. The name gives way, then the curve."""

    SMALL = (900, 680)

    def with_figures(self, size, dump=None, **prefs):
        """The window with a minimum, a maximum and an average in each row."""
        if dump:
            from tests.test_equipos import EQUIPOS, foto
            self.snapshot = foto(EQUIPOS / dump)[0]
        window = self.window(size, **prefs)
        for _sample in range(2):
            window.monitor_page._tracker.update_sensors(self.snapshot.sensors)
            window._on_sample(dataclasses.replace(self.snapshot))
        for _turn in range(5):
            self.app.processEvents()
        return window

    def cut(self, tree) -> list[str]:
        """The figures that don't fit in their cell, and those out of sight."""
        from PySide6.QtGui import QFontMetrics
        from silux.ui.sensortree import without_note
        metrics = QFontMetrics(tree._value_font)
        wrong = []
        rows = {**tree._rows, **tree._pinned_rows}
        for column in range(1, 1 + tree.VALUE_COLUMNS):
            end = tree.columnViewportPosition(column) + tree.columnWidth(column)
            if tree.isColumnHidden(column) or end > tree.viewport().width():
                wrong.append(f"column {column} ends at {end} of {tree.viewport().width()}")
            wrong += [f"{row.text(0)}: {row.text(column)}" for row in rows.values()
                      if metrics.horizontalAdvance(without_note(row.text(column)))
                      + tree.TIGHT_GAP > tree.columnWidth(column)]
        return wrong

    def test_the_four_figures_are_in_sight(self):
        # The longest figures («296387.0 MB») and the longest names.
        for dump in ("5800x3d", "i7-6700k", "ryzen9-9950x3d", "qemu-kvm"):
            with self.subTest(dump=dump):
                tree = self.tree(self.with_figures(self.SMALL, dump, sensor_pinned=()))
                self.assertEqual(self.cut(tree), [])
                self.assertEqual(tree.horizontalScrollBar().maximum(), 0)
                self.assertGreaterEqual(tree.columnWidth(0), tree._name_least())

    def test_a_name_can_be_told_with_any_letter(self):
        """With a large one the least it kept was its icon and its
        indentation: every sensor read «T…» or «P…»."""
        from PySide6.QtGui import QFontMetrics
        from silux.ui import theme
        self.addCleanup(theme.apply, self.app, "dark", "normal")
        for density in ("normal", "spacious"):
            for letter in ("grande", "mayor", "máximo"):
                with self.subTest(density=density, letter=letter):
                    theme.apply(self.app, "dark", density, letter)
                    tree = self.tree(self.with_figures(
                        self.SMALL, density=density, font_scale=letter, sensor_pinned=()))
                    metrics = QFontMetrics(tree._label_font)
                    room = tree.columnWidth(0) - 2 * tree.indentation() - tree.NAME_EXTRAS
                    self.assertGreaterEqual(room, metrics.horizontalAdvance("Contr"))
                    # Where not all fits, the side bar reaches the rest.
                    last = (tree.columnViewportPosition(tree.VALUE_COLUMNS)
                            + tree.columnWidth(tree.VALUE_COLUMNS))
                    self.assertGreaterEqual(tree.horizontalScrollBar().maximum(),
                                            last - tree.viewport().width())

    def test_a_device_s_name_has_the_whole_row(self):
        """Its figures' cells are empty: cut, its warning went with it."""
        from PySide6.QtCore import QModelIndex
        tree = self.tree(self.with_figures(self.SMALL))
        for row in range(tree.topLevelItemCount()):
            self.assertTrue(tree.isFirstColumnSpanned(row, QModelIndex()), row)
            parent = tree.model().index(row, 0)
            if tree.topLevelItem(row) is not tree.pinned_branch:
                self.assertTrue(tree.isFirstColumnSpanned(0, parent), row)

    def test_the_button_with_no_room_looks_off(self):
        window = self.with_figures(self.SMALL)
        button = window.monitor_page.curves_button
        image = button.grab().toImage()
        from silux.ui import theme
        self.assertEqual(image.pixelColor(image.width() // 2, 4).name(),
                         theme.DARK.q("surface_alt").name())

    def test_with_widths_saved_in_a_wide_window_too(self):
        saved = (339, 209, 114, 114, 114, 420)
        window = self.with_figures(self.SMALL, sensor_columns=saved)
        self.assertEqual(self.cut(self.tree(window)), [])
        self.assertEqual(tuple(window.prefs.sensor_columns), saved)

    def test_a_width_dragged_in_it_stays(self):
        window = self.with_figures(self.SMALL)
        tree = self.tree(window)
        tree.header().resizeSection(0, 300)
        window._on_sample(dataclasses.replace(self.snapshot))
        self.app.processEvents()
        self.assertEqual(tree.columnWidth(0), 300)

    def test_dragged_it_stays_when_the_tree_is_built_again(self):
        """A fan that stops moves to another branch: the other columns went
        back to their natural width and the average out of sight."""
        window = self.with_figures(self.SMALL)
        tree = self.tree(window)
        tree.header().resizeSection(0, 130)
        self.app.processEvents()
        window.monitor_page._structure = ()
        window._on_sample(dataclasses.replace(self.snapshot))
        self.app.processEvents()
        self.assertEqual(tree.columnWidth(0), 130)
        self.assertEqual(self.cut(tree), [])
        self.assertEqual(tree.horizontalScrollBar().maximum(), 0)

    def test_only_the_column_dragged_is_kept(self):
        """The others were squeezed by the window, not by anyone."""
        saved = (339, 209, 134, 134, 134, 420)
        window = self.with_figures(self.SMALL, sensor_columns=saved)
        self.tree(window).header().resizeSection(0, 200)
        self.app.processEvents()
        self.assertEqual(tuple(window.prefs.sensor_columns)[:5], (200, 209, 134, 134, 134))

    def test_the_name_gives_way_before_the_curve(self):
        window = self.with_figures((1100, 700))
        tree = self.tree(window)
        self.assertLess(tree.columnWidth(0), tree._wished[0])
        self.assertFalse(tree.isColumnHidden(tree.TREND_COLUMN))
        self.assertGreaterEqual(tree.columnWidth(tree.TREND_COLUMN), tree.TREND_WIDTH)

    def test_the_curve_comes_back_with_the_room_and_its_button_says_it(self):
        from silux.i18n import _
        window = self.with_figures(self.SMALL)
        tree, button = self.tree(window), window.monitor_page.curves_button
        self.assertTrue(tree.isColumnHidden(tree.TREND_COLUMN))
        self.assertEqual((button.isEnabled(), button.isChecked(), button.toolTip()),
                         (False, True, _("sensors.tip.curves.no_room")))
        self.assertTrue(window.prefs.sensor_curves)
        window.resize(1440, 900)
        self.app.processEvents()
        self.assertFalse(tree.isColumnHidden(tree.TREND_COLUMN))
        self.assertEqual((button.isEnabled(), button.toolTip()),
                         (True, _("sensors.tip.curves")))

    def test_without_the_curves_wanted_they_stay_hidden_with_room(self):
        window = self.with_figures(self.SMALL, sensor_curves=False)
        window.resize(1440, 900)
        self.app.processEvents()
        tree = self.tree(window)
        self.assertTrue(tree.isColumnHidden(tree.TREND_COLUMN))
        self.assertTrue(window.monitor_page.curves_button.isEnabled())

    def test_a_note_goes_whole_and_a_cut_name_is_in_its_tooltip(self):
        from PySide6.QtWidgets import QStyleOptionViewItem
        window = self.with_figures(self.SMALL)
        tree = self.tree(window)
        row = next(r for r in tree._rows.values() if r.text(1).startswith("0 MHz · "))
        index = tree.indexFromItem(row, 1)
        for width, shown in ((tree.columnWidth(1), "0 MHz"), (400, row.text(1))):
            option = QStyleOptionViewItem()
            option.font = tree._value_font
            option.rect.setWidth(width)
            tree.itemDelegate().initStyleOption(option, index)
            self.assertEqual(option.text, shown)
        long = next(r for r in tree._rows.values() if r.text(0) == "Controlador de memoria")
        self.assertTrue(long.toolTip(0).startswith("Controlador de memoria\n"))
        self.assertFalse(long.toolTip(1).startswith("Controlador de memoria"))


class TestCurvesButton(OnSensores):
    """«Curvas» hides every curve, and the window keeps the choice."""

    def test_it_hides_the_curves_and_keeps_it(self):
        window = self.window()
        page = window.monitor_page
        self.assertTrue(page.curves_button.isChecked())
        page.curves_button.click()
        self.app.processEvents()
        self.assertTrue(self.tree(window).isColumnHidden(self.tree(window).TREND_COLUMN))
        self.assertFalse(window.prefs.sensor_curves)

    def test_a_window_opens_as_it_was_left(self):
        window = self.window(sensor_curves=False)
        tree = self.tree(window)
        self.assertFalse(window.monitor_page.curves_button.isChecked())
        self.assertTrue(tree.isColumnHidden(tree.TREND_COLUMN))

    def test_hidden_they_are_not_drawn(self):
        from unittest import mock

        from PySide6.QtGui import QPainter
        window = self.window(sensor_curves=False)
        traced = []
        draw_path = QPainter.drawPath

        def counted(painter, *args):
            traced.append(args)
            return draw_path(painter, *args)

        with mock.patch.object(QPainter, "drawPath", counted):
            window._on_sample(dataclasses.replace(self.snapshot))
            self.tree(window).viewport().grab()
            self.app.processEvents()
        self.assertEqual(traced, [])


if __name__ == "__main__":
    unittest.main()
