"""A figure that changes fades from the old one to the new one (`ui.fade`).

What a fade must never do: show a value nobody read, move or dim what is
the same in both, end in something else than the new figure, or go on
working when nothing changes. The cases:
- a tile's figure (CPU, Graphics, Storage, Network, Battery) and a card's
  headline on Home, plain and with a temperature in its level's colour;
- a digit more or less, a word in place of the figure, the «—»;
- on every page, the ground painted under it is the page's own;
- another change before the first one ends;
- smooth motion off, the page out of sight, the window hidden: at once;
- a page thrown away half way (a change of theme).
"""

import dataclasses
import os
import pathlib
import subprocess
import sys
import unittest
from unittest import mock

from tests import geometry, pantalla, qt
from tests.interval import later
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "no PySide6")
class _WithFades(unittest.TestCase):
    def setUp(self):
        from silux.ui import theme
        from silux.ui.fade import Fade

        self.app = qt.app()
        self.addCleanup(qt.reset_theme)
        theme.apply(self.app, "dark", "normal")
        self.addCleanup(setattr, Fade, "on", Fade.on)
        self.addCleanup(Fade.finish_all)
        Fade.on = True
        # The fade's clock, by hand.
        self.elapsed = 0
        patch = mock.patch("silux.ui.fade.QElapsedTimer")
        self.clock = patch.start().return_value
        self.clock.elapsed.side_effect = lambda: self.elapsed
        self.addCleanup(patch.stop)

    def tile(self, unit: str = "%"):
        from PySide6.QtWidgets import QVBoxLayout, QWidget

        from silux.ui import theme
        from silux.ui.widgets import StatTile

        page = QWidget()
        page.setObjectName("Root")
        self.addCleanup(page.deleteLater)
        tile = StatTile("Uso", unit, theme.DARK)
        QVBoxLayout(page).addWidget(tile)
        tile.reserve(["100"])
        page.resize(300, 200)
        page.show()
        geometry.settle(self.app)
        return tile

    def look(self, widget):
        """The widget as it is on the window, over what is under it, at the
        fade's moment (`elapsed`)."""
        if widget.fade.running and self.elapsed:
            widget.fade._take_the_new_one()
        window = widget.window()
        place = widget.mapTo(window, widget.rect().topLeft())
        return window.grab().toImage().copy(place.x(), place.y(),
                                            widget.width(), widget.height())


class TestATile(_WithFades):
    def test_it_starts_as_it_was_and_ends_as_it_will_be(self):
        tile = self.tile()
        tile.update_value("44")
        geometry.settle(self.app)
        tile.value.fade.finish()
        old = self.look(tile.value)
        tile.update_value("47")
        self.assertTrue(tile.value.fade.running)
        # Its text is the new one from the start: what a report or a reader
        # takes from it is never the old figure.
        self.assertEqual(tile.value.text(), "47")
        self.assertEqual(self.look(tile.value), old)
        self.elapsed = 10_000
        arrived = self.look(tile.value)
        tile.value.fade.finish()
        self.assertEqual(self.look(tile.value), arrived)
        self.assertNotEqual(arrived, old)

    def test_half_way_only_what_changes_does(self):
        from PySide6.QtGui import QFontMetrics

        tile = self.tile()
        tile.update_value("44")
        tile.value.fade.finish()
        old = self.look(tile.value)
        tile.update_value("47")
        self.elapsed = 125
        middle = self.look(tile.value)
        self.elapsed = 10_000
        new = self.look(tile.value)
        # The digit that stays and the unit after the figure, to the pixel.
        metrics = QFontMetrics(tile.value.font())
        first, both = (metrics.horizontalAdvance(t) for t in ("4", "47"))
        changed = {x for x in range(old.width()) for y in range(old.height())
                   if old.pixel(x, y) != new.pixel(x, y)}
        self.assertTrue(changed)
        self.assertTrue(all(first - 2 <= x <= both + 2 for x in changed), sorted(changed))
        for x in range(old.width()):
            for y in range(old.height()):
                if old.pixel(x, y) == new.pixel(x, y):
                    self.assertEqual(middle.pixel(x, y), old.pixel(x, y), (x, y))
        self.assertNotIn(middle, (old, new))

    def test_a_word_a_dash_and_more_digits(self):
        tile = self.tile()
        for text, word in (("9", False), ("10", False), ("100", False), ("en reposo", True),
                           ("—", False), ("7", False)):
            with self.subTest(text=text):
                self.elapsed = 0
                tile.update_value(text, word=word)
                geometry.settle(self.app)
                self.look(tile.value)
                self.elapsed = 10_000
                arrived = self.look(tile.value)
                tile.value.fade.finish()
                self.assertEqual(self.look(tile.value), arrived)

    def test_the_same_figure_again_is_no_change(self):
        tile = self.tile()
        tile.update_value("44")
        tile.value.fade.finish()
        tile.update_value("44")
        self.assertFalse(tile.value.fade.running)

    def test_another_before_it_ends_starts_from_the_last_one(self):
        tile = self.tile()
        for text in ("10", "20"):
            tile.update_value(text)
        tile.value.fade.finish()
        twenty = self.look(tile.value)
        tile.update_value("20")
        tile.update_value("30")
        self.assertEqual(self.look(tile.value), twenty)

    def test_the_timer_stops_with_the_last_one(self):
        from silux.ui.fade import Fade

        tile = self.tile()
        tile.update_value("44")
        self.assertTrue(Fade._timer.isActive())
        Fade._step()
        self.assertTrue(tile.value.fade.running)
        self.elapsed = Fade.MS
        Fade._step()
        self.assertFalse(tile.value.fade.running)
        self.assertFalse(Fade._timer.isActive())

    def test_without_smooth_motion_or_out_of_sight_at_once(self):
        from silux.ui.fade import Fade

        tile = self.tile()
        Fade.on = False
        tile.update_value("44")
        self.assertFalse(tile.value.fade.running)
        Fade.on = True
        tile.window().hide()
        tile.update_value("45")
        self.assertFalse(tile.value.fade.running)


# Each figure of some pages, fading to itself: how far its painting is from
# the usual one, the most of any pixel's channels.
TO_ITSELF = """
from silux.ui import theme
from silux.ui.fade import Fade
from tests import geometry, pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot
app = qt.app()
theme.apply(app, "dark", "normal")
figures = worst = 0
with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
    window.resize(1280, 720)
    Fade.on = True
    for section in ("nav.home", "nav.cpu", "nav.graphics"):
        window.select_section(section)
        geometry.settle(app)
        for fade in window.stack.currentWidget().findChildren(Fade):
            label = fade._label
            if not label.isVisible():
                continue
            def look():
                # Inside its edges, which fall between two pixels.
                ratio, at = label.devicePixelRatioF(), label.mapTo(window, label.rect().topLeft())
                # Kept while its bytes are read: they are its own memory.
                image = window.grab().toImage().copy(
                    round(at.x() * ratio) + 1, round(at.y() * ratio) + 1,
                    int(label.width() * ratio) - 2, int(label.height() * ratio) - 2)
                return bytes(image.constBits())
            fade.finish()
            usual = look()
            fade.before_change()
            fade._take_the_new_one()
            assert fade.running
            fading = look()
            fade.finish()
            figures += 1
            worst = max(worst, *(abs(a - b) for a, b in zip(usual, fading)))
print("scale", app.devicePixelRatio(), "figures", figures > 5, "worst", worst)
"""


@unittest.skipIf(QApplication is None, "no PySide6")
class TestAtEveryScale(unittest.TestCase):
    """At 125 or 150 % a label may start between two pixels: its picture
    started at one, and the whole figure jumped with every sample."""

    def test_what_stays_doesnt_move(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        running = {scale: subprocess.Popen(
            [sys.executable, "-c", TO_ITSELF], cwd=root, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR=scale))
            for scale in ("1.25", "1.5", "1.75")}
        for scale, process in running.items():
            with self.subTest(scale=scale):
                out, err = process.communicate(timeout=120)
                self.assertIn(f"scale {scale} figures True worst 0", out, err[-1500:])


class TestThePages(_WithFades):
    """In the real window, every page with live figures."""

    PAGES = ("Inicio", "CPU", "Gráficos", "Almacenamiento", "Red", "Batería")

    def _labels(self, page):
        from PySide6.QtWidgets import QLabel

        return [label for label in page.findChildren(QLabel)
                if getattr(label, "fade", None) is not None and label.isVisible()]

    def _window(self, dump: str):
        # Not `enterContext`: the floor is Python 3.10.
        context = pantalla.Ventana(shared_snapshot(EQUIPOS / dump))
        window = context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        from silux.ui.fade import Fade
        self.assertTrue(Fade.on, "smooth motion comes on")
        window.select_section("Inicio")
        geometry.settle(self.app)
        return window

    def test_the_ground_is_the_pages_own(self):
        """Painted while it fades, it can't be seen as a box: a label half
        way between a figure and the same one is the label itself."""
        for dump in ("5800x3d", "i5-12450h"):
            window = self._window(dump)
            for theme_name in ("dark", "light"):
                window._on_preferences(dataclasses.replace(window.prefs, theme=theme_name))
                for section in self.PAGES:
                    if not window.select_section(section):
                        continue
                    geometry.settle(self.app)
                    for label in self._labels(window.stack.currentWidget()):
                        with self.subTest(dump=dump, theme=theme_name, section=section,
                                          text=label.text()):
                            label.fade.finish()
                            still = self.look(label)
                            self.elapsed = 0
                            label.fade.before_change()
                            self.assertTrue(label.fade.running)
                            self.elapsed = 125
                            self.assertEqual(self.look(label), still)
                            label.fade.finish()

    def test_a_level_changes_colour_on_the_way(self):
        window = self._window("5800x3d")
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        headline = window.home_page.cpu.nombre
        window._on_sample(later(snapshot))
        headline.fade.finish()
        cool = headline.text()
        self.assertNotIn("<span", cool)
        hot = dataclasses.replace(snapshot, cpu=dataclasses.replace(
            snapshot.cpu, package_temp_c=(snapshot.cpu.temp_critical_c
                                          or snapshot.cpu.temp_high_c
                                          or snapshot.cpu.temp_sheet_high_c) + 5))
        self.elapsed = 0
        window._on_sample(later(hot, 2.0))
        self.assertIn("<span", headline.text())
        self.assertTrue(headline.fade.running)

    def test_a_page_thrown_away_half_way(self):
        from silux.ui.fade import Fade

        window = self._window("5800x3d")
        window.home_page.cpu.nombre.fade.before_change()
        self.assertTrue(Fade._running)
        window._on_preferences(dataclasses.replace(window.prefs, theme="light"))
        Fade._step()
        geometry.settle(self.app)
        self.elapsed = 10_000
        Fade._step()
        self.assertFalse(Fade._running)


if __name__ == "__main__":
    unittest.main()
