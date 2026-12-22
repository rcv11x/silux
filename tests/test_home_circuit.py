"""The circuit traces of Home's header: decoration, in the room left free.

The cases:
- a page of any width, narrow to very wide: never over a text or a button,
  whole or not at all, and once there is room, there in every wider one;
- a very long machine name, several graphics cards, a virtual machine with
  its label, a header with a row less and too low for them;
- every letter and density, both languages, both themes and another accent;
- the distribution's logo beside the name;
- a text that grows with the window open: the traces go, and come back;
- a screen scaled to 100, 125 and 150 %;
- readings that come: not painted again;
- nothing in the header moves for them, and none of them in the page as text;
- no SVG plugin, or no file: nothing painted, and nothing fails.
"""

import dataclasses
import re
import unittest
from unittest import mock

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QRegion
from PySide6.QtWidgets import QWidget

from silux import i18n
from silux.settings import Preferences
from silux.ui import circuit, theme
from silux.ui.pages.home import HomePage
from tests import geometry, pantalla, qt
from tests.interval import later
from tests.test_equipos import EQUIPOS, shared_snapshot

# One graphics card; two; a hybrid with a long name; an Atom; a Steam Deck; a
# virtual machine, with its label in the header.
DUMPS = ("5800x3d", "ryzen5-5600g-rx5500xt", "i9-12900k", "atom-n470", "custom-apu-0405",
         "qemu-kvm")
WIDE = 2560


class _Home(unittest.TestCase):

    def _page(self, snapshot, choice: str = "dark", scale: str = "normal",
              accent: str = theme.ACCENT_DEFAULT, width: int = WIDE,
              density: str = "normal") -> HomePage:
        """Home alone, themed as the program does, with the snapshot."""
        palette = theme.apply(qt.app(), choice, density, scale, accent)
        page = HomePage(palette, Preferences(density=density).normalized())
        self.addCleanup(qt.close_and_delete, page)
        page.resize(width, 900)
        page.show()
        page.apply(snapshot)
        geometry.settle(qt.app())
        return page

    def _dump(self, name: str):
        return shared_snapshot(EQUIPOS / name)

    def _whole(self, page) -> None:
        """Inside the header, and as large as it is drawn."""
        traces = page.circuit
        self.assertTrue(traces.parentWidget().rect().contains(traces.geometry()))
        self.assertAlmostEqual(traces.width() / traces.height(), 4, delta=0.05)

    def _nothing_under(self, page) -> None:
        """What the header paints where the traces go, without them, is one
        flat colour: seen in its pixels, not in the sums that place them."""
        traces, header = page.circuit, page.circuit.parentWidget()
        picture = QImage(header.size(), QImage.Format.Format_RGB32)
        picture.fill(QColor(page._p.bg))
        with mock.patch.object(circuit, "STRENGTH", 0.0):
            header.render(picture, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
        # A margin around them too: a text that ends against them reads badly.
        area = traces.geometry().adjusted(-8, -4, 0, 0).intersected(header.rect())
        patch = picture.copy(area)
        flat = QImage(patch.size(), patch.format())
        flat.fill(patch.pixelColor(0, 0))
        self.assertEqual(patch, flat, f"something under the traces at {area}")

    def _sweep(self, page, widths) -> list[int]:
        """The widths of `widths` at which the traces are there, each checked."""
        shown = []
        for width in widths:
            page.resize(width, 900)
            geometry.settle(qt.app(), 2)
            if page.circuit.isVisibleTo(page):
                shown.append(width)
                self._whole(page)
                self._nothing_under(page)
        return shown


class TestTheRoom(_Home):

    def test_never_over_a_text_or_a_button_at_any_width(self):
        # From the narrowest window with its sidebar folded to a very wide
        # one, and pixel by pixel where they first show.
        widths = list(range(304, WIDE + 1, 24))
        for dump in DUMPS:
            with self.subTest(dump=dump):
                page = self._page(self._dump(dump))
                shown = self._sweep(page, widths)
                if not shown:
                    continue
                self.assertEqual(shown, [w for w in widths if w >= shown[0]],
                                 "they come and go as the window grows")
                self._sweep(page, range(shown[0] - 24, shown[0] + 1))

    def test_they_show_on_a_usual_screen_and_not_on_a_narrow_one(self):
        page = self._page(self._dump("5800x3d"), width=1600)
        self.assertTrue(page.circuit.isVisibleTo(page))
        page.resize(640, 680)
        geometry.settle(qt.app())
        self.assertFalse(page.circuit.isVisibleTo(page))

    def test_a_very_long_name(self):
        snapshot = self._dump("5800x3d")
        # Without a board's name, the title is the machine's.
        system = dataclasses.replace(snapshot.system, hostname="a very long name " * 12)
        page = self._page(dataclasses.replace(snapshot, board=None, system=system), width=1600)
        self.assertGreater(page.title.height(), 2 * page.title.fontMetrics().height() - 4)
        self.assertFalse(page.circuit.isVisibleTo(page))
        self._sweep(page, range(400, WIDE + 1, 120))

    def test_several_graphics_cards(self):
        snapshot = self._dump("ryzen5-5600g-rx5500xt")
        page = self._page(dataclasses.replace(snapshot, gpus=snapshot.gpus * 3), width=1100)
        self.assertFalse(page.circuit.isVisibleTo(page))
        self._sweep(page, range(400, WIDE + 1, 120))

    def test_a_header_too_low(self):
        # Without a row, less height than they take, however wide.
        page = self._page(self._dump("5800x3d"))
        self.assertTrue(page.circuit.isVisibleTo(page))
        for label in page.facts["home.card.gpu"]:
            label.hide()
        geometry.settle(qt.app())
        self.assertFalse(page.circuit.isVisibleTo(page))

    def test_at_every_letter_and_density(self):
        # They are as large as the letter: there is room for them with all.
        for density in ("normal", "compact"):
            for scale in ("normal", "grande", "mayor", "máximo"):
                with self.subTest(density=density, letter=scale):
                    page = self._page(self._dump("5800x3d"), scale=scale, density=density)
                    self.assertTrue(page.circuit.isVisibleTo(page))
                    self._whole(page)
                    self._nothing_under(page)

    def test_over_what_is_repainted_by_itself(self):
        # The line of how it is, rich text: Qt repaints it whole each time
        # the page is laid out, and what is over it.
        page = self._page(self._dump("5800x3d"))
        self.assertTrue(page.status.isVisibleTo(page))
        self.assertFalse(page.circuit.geometry().intersects(page.status.geometry()))

    def test_the_largest_letter_both_languages_and_themes(self):
        for language in ("es", "en"):
            for choice in ("dark", "light"):
                with self.subTest(language=language, theme=choice), i18n.speaking(language):
                    page = self._page(self._dump("5800x3d"), choice, "máximo")
                    self.assertTrue(self._sweep(page, range(400, WIDE + 1, 120)))

    def test_with_the_distributions_logo(self):
        from tests.test_distro_logo import _with_icons

        with _with_icons("5800x3d", {"cachyos.png": "#00aa88"}) as snapshot:
            page = self._page(snapshot)
            self.assertTrue(page.brand.isVisibleTo(page))
            self.assertTrue(self._sweep(page, range(400, WIDE + 1, 120)))

    def test_a_text_that_grows_sends_them_away_and_they_come_back(self):
        page = self._page(self._dump("5800x3d"), width=1300)
        self.assertTrue(page.circuit.isVisibleTo(page))
        row = page.facts["home.card.gpu"][1]
        short = row.text()
        row.setText("Radeon RX 9070 XT · " * 8)
        geometry.settle(qt.app())
        self.assertFalse(page.circuit.isVisibleTo(page))
        row.setText(short)
        geometry.settle(qt.app())
        self.assertTrue(page.circuit.isVisibleTo(page))
        self._nothing_under(page)

    def test_nothing_moves_for_them(self):
        def places(page) -> list[QRect]:
            return [QRect(w.mapTo(page, QPoint(0, 0)), w.size())
                    for w in page.findChildren(QWidget) if not isinstance(w, circuit.CircuitTraces)]

        with_them = self._page(self._dump("5800x3d"), width=1600)
        self.assertTrue(with_them.circuit.isVisibleTo(with_them))
        with mock.patch.object(circuit, "free_room", return_value=QRect()):
            without = self._page(self._dump("5800x3d"), width=1600)
            self.assertFalse(without.circuit.isVisibleTo(without))
            self.assertEqual(places(with_them), places(without))


class _Painted(QObject):
    """How many times a widget is painted."""

    def __init__(self, widget):
        super().__init__(widget)
        self.times = 0
        widget.installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        self.times += event.type() == QEvent.Type.Paint
        return False


class TestTheyAreStill(_Home):

    def test_a_reading_doesnt_paint_them_again(self):
        snapshot = self._dump("5800x3d")
        with pantalla.Ventana(snapshot) as window:
            window.resize(1600, 900)
            window.select_section("nav.home")
            window._on_sample(later(snapshot))
            geometry.settle(qt.app(), 8)
            home = window.home_page
            self.assertTrue(home.circuit.isVisible())
            painted, charts = _Painted(home.circuit), _Painted(home.cpu.grafica)
            for second in range(2, 8):
                cpu = dataclasses.replace(snapshot.cpu, usage_percent=10.0 * second)
                window._on_sample(later(dataclasses.replace(snapshot, cpu=cpu), second))
                geometry.settle(qt.app(), 3)
            # The page did paint: its chart, with each reading.
            self.assertGreater(charts.times, 3)
            self.assertEqual(painted.times, 0)

    def test_drawn_once_for_each_size_and_colours(self):
        circuit._drawn.cache_clear()
        page = self._page(self._dump("5800x3d"), width=1600)
        for _again in range(5):
            page.circuit.repaint()
        self.assertEqual(circuit._drawn.cache_info().misses, 1)


class TestTheySayNothing(_Home):

    def test_no_clicks_no_focus_and_not_in_the_page_as_text(self):
        snapshot = self._dump("5800x3d")
        with pantalla.Ventana(snapshot) as window:
            window.resize(1600, 900)
            window.select_section("nav.home")
            geometry.settle(qt.app(), 8)
            home = window.home_page
            self.assertTrue(home.circuit.isVisible())
            header = home.circuit.parentWidget()
            self.assertIsNot(header.childAt(home.circuit.geometry().center()), home.circuit)
            self.assertEqual(home.circuit.focusPolicy(), Qt.FocusPolicy.NoFocus)
            with_them = window.page_as_text()
            home.circuit.hide()
            self.assertEqual(with_them, window.page_as_text())


class TestTheDrawing(_Home):

    def _painted(self, page, scale: float = 1.0) -> QImage:
        """The traces alone, at full strength, on nothing."""
        size = page.circuit.size()
        picture = QImage(round(size.width() * scale), round(size.height() * scale),
                         QImage.Format.Format_ARGB32)
        picture.setDevicePixelRatio(scale)
        picture.fill(0)
        with mock.patch.object(circuit, "STRENGTH", 1.0):
            page.circuit.render(picture, QPoint(0, 0), QRegion(), QWidget.RenderFlag(0))
        return picture

    def test_in_the_themes_grey_and_accent(self):
        for choice, accent in (("dark", "amber"), ("light", "amber"), ("dark", "blue")):
            with self.subTest(theme=choice, accent=accent):
                page = self._page(self._dump("5800x3d"), choice, accent=accent)
                picture = self._painted(page)
                solid = {picture.pixelColor(x, y).name().upper()
                         for x in range(picture.width()) for y in range(picture.height())
                         if picture.pixelColor(x, y).alpha() == 255}
                self.assertIn(page._p.muted.upper(), solid)
                self.assertIn(page._p.accent.upper(), solid)

    def test_they_fade_towards_the_text_with_no_ground(self):
        picture = self._painted(self._page(self._dump("5800x3d")))

        def strongest(x: int) -> int:
            return max(picture.pixelColor(x, y).alpha() for y in range(picture.height()))

        width = picture.width()
        at = [strongest(round(width * share)) for share in (0.01, 0.2, 0.4, 0.6)]
        self.assertLess(at[0], 16)
        self.assertEqual(at, sorted(set(at)))
        # Between the traces, nothing at all.
        clear = sum(picture.pixelColor(x, y).alpha() == 0
                    for x in range(width) for y in range(picture.height()))
        self.assertGreater(clear, 0.8 * width * picture.height())

    def test_sharp_on_a_scaled_screen(self):
        page = self._page(self._dump("5800x3d"))
        size = page.circuit.size()
        for scale in (1.0, 1.25, 1.5, 2.0):
            with self.subTest(scale=scale):
                picture = self._painted(page, scale)
                own = circuit._drawn(round(size.width() * scale), round(size.height() * scale),
                                     page._p.muted, page._p.accent)
                # Placed pixel on pixel: what was drawn, not resized.
                expected = QImage(picture.size(), picture.format())
                expected.fill(0)
                painter = QPainter(expected)
                painter.drawImage(0, 0, own)
                painter.end()
                picture.setDevicePixelRatio(1.0)
                self.assertEqual(picture, expected)

    def test_the_file_is_only_strokes_at_45_degrees(self):
        svg = (circuit.ASSETS / circuit.DRAWING).read_text(encoding="utf-8")
        self.assertIn("Silux's own drawing", svg)
        self.assertEqual(set(re.findall(r"#[0-9A-Fa-f]{6}", svg)),
                         {circuit.DRAWN_GREY, circuit.DRAWN_ACCENT})
        self.assertNotIn("<rect", svg)
        self.assertEqual(set(re.findall(r'fill="([^"]+)"', svg)), {"none"})
        turns = 0
        for path in re.findall(r' d="([^"]+)"', svg):
            x = y = 0.0
            for order, numbers in re.findall(r"([MHVL])([\d. ]+)", path):
                values = [float(n) for n in numbers.split()]
                to_x, to_y = {"H": (values[0], y), "V": (x, values[0])}.get(
                    order, tuple(values[-2:]))
                if order == "L":
                    self.assertAlmostEqual(abs(to_x - x), abs(to_y - y), places=6)
                    turns += 1
                x, y = to_x, to_y
        self.assertGreater(turns, 3)

    def test_without_the_plugin_or_the_file_nothing_is_painted(self):
        page = self._page(self._dump("5800x3d"))
        with mock.patch.object(circuit, "_drawn", return_value=QImage()):
            picture = self._painted(page)
        empty = QImage(picture.size(), picture.format())
        empty.fill(0)
        self.assertEqual(picture, empty)
        circuit._drawn.cache_clear()
        with mock.patch.object(circuit, "DRAWING", "not-there.svg"):
            self.assertTrue(circuit._drawn(40, 10, "#000000", "#ffffff").isNull())
        circuit._drawn.cache_clear()


if __name__ == "__main__":
    unittest.main()
