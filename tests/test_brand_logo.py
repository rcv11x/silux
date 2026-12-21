"""The maker's logo beside CPU's and Graphics' names.

Every logo weighs the same: filling one box made Intel's, nearly square,
twice NVIDIA's, long. A virtual CPU and an emulated card show the section's
own icon, not the maker the hypervisor declares. And the logo never covers
the name: the longest the dumps have, with the window at its smallest.
"""

import unittest

from PySide6.QtCore import QPoint, QSize, Qt

from silux.ui import brand, theme
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def _page(window, section: str):
    window.select_section(section)
    qt.app().processEvents()
    return window.stack.currentWidget()


def _first_card(page):
    from silux.ui.pages.graphics import GpuSection

    return next(s for s in page.findChildren(GpuSection) if not s.isHidden())


class TestTheSameWeight(unittest.TestCase):
    """The author's look at CachyOS's logo in System: a square logo takes
    the header's whole height, and the gap before the name is narrow. So
    the box is as wide as `BOX_WIDTH` heights, and a wordmark longer than
    that (AMD's, NVIDIA's, Qualcomm's) shrinks to fit and weighs less."""

    def test_the_same_area_until_the_box_stops_it(self):
        qt.app()
        height = brand.header_height()
        box = QSize(round(height * brand.BOX_WIDTH), height)
        for key in brand.LOGOS:
            with self.subTest(key):
                pixmap = brand.logo_pixmap(key, False, box)
                self.assertFalse(pixmap.isNull())
                size = pixmap.deviceIndependentSize()
                self.assertLessEqual(size.width(), box.width() + 1)
                self.assertLessEqual(size.height(), box.height() + 1)
                area = size.width() * size.height()
                # At the area every logo has, or as wide or as tall as the box
                # allows (a wordmark; Apple's, taller than wide).
                at_area = abs(area / (brand.AREA * height ** 2) - 1) < 0.05
                stopped = size.width() >= box.width() - 1 or size.height() >= box.height() - 1
                self.assertTrue(at_area or stopped, (key, size))
        # Intel's, the widest that isn't a wordmark, keeps its whole weight.
        intel = brand.logo_pixmap("intel", False, box).deviceIndependentSize()
        self.assertAlmostEqual(intel.width() * intel.height() / height ** 2, brand.AREA,
                               delta=0.05)

    def test_a_square_logo_takes_the_header_s_height(self):
        qt.app()
        height = brand.header_height()
        box = QSize(round(height * brand.BOX_WIDTH), height)
        self.assertEqual(brand.fitted_size(QSize(128, 128), box), QSize(height, height))


class TestWhoseLogo(unittest.TestCase):

    def _shown(self, dump: str):
        snapshot = shared_snapshot(EQUIPOS / dump)
        with pantalla.Ventana(snapshot) as window:
            cpu = _page(window, "CPU").brand.shown
            gpu = _first_card(_page(window, "Gráficos")).brand.shown
            return cpu, gpu

    def test_a_real_machine_shows_its_makers(self):
        self.assertEqual(self._shown("i5-10400"), ("intel", "intel"))

    def test_a_virtual_machine_shows_the_sections_icon(self):
        # QEMU declares the host's CPU vendor and emulates a Bochs card.
        snapshot = shared_snapshot(EQUIPOS / "qemu-kvm")
        self.assertTrue(snapshot.cpu.in_virtual_machine)
        self.assertTrue(all(g.virtual for g in snapshot.gpus))
        self.assertEqual(self._shown("qemu-kvm"), (None, None))


def _x(widget, window) -> int:
    return widget.mapTo(window, QPoint(0, 0)).x()


class TestTheLogoBesideTheName(unittest.TestCase):
    """The logo at the left of the whole header (the author's option B):
    the name, its line and the permissions' line all start where the name
    does. atom-n470's card has the dumps' longest name (54 characters)."""

    def _headers(self, window):
        for section in ("CPU", "Gráficos"):
            page = _page(window, section)
            yield section, page, (page if section == "CPU" else _first_card(page))

    def test_wide_every_line_starts_where_the_name_does(self):
        from PySide6.QtWidgets import QWidget

        from silux.ui.widgets import Button

        # The UHD 630 and the i5-10400 without permissions: each header has
        # its permissions' line.
        snapshot = shared_snapshot(EQUIPOS / "i5-10400")
        with pantalla.Ventana(snapshot) as window:
            window.resize(1920, 1080)
            for section, page, header in self._headers(window):
                qt.app().processEvents()
                with self.subTest(section):
                    logo, title = header.brand, header.title
                    self.assertTrue(logo.isVisible())
                    self.assertLessEqual(_x(logo, window) + logo.width(), _x(title, window))
                    self.assertEqual(_x(header.subtitle, window), _x(title, window))
                    line = next(w for w in header.findChildren(QWidget)
                                if w.objectName() == "InlineNotice" and w.isVisible())
                    self.assertTrue([b for b in line.findChildren(Button) if b.isVisible()])
                    self.assertEqual(_x(line, window), _x(title, window))

    def test_on_the_pages_margin_and_the_name_always_in_one_place(self):
        # The logo starts where the header does, on the page's margin; the
        # name, at the same x whatever the logo: it doesn't move from page
        # to page or from maker to maker (Intel, AMD, QEMU's generic icon).
        from silux.ui.brand import LogoHeader

        names = set()
        for dump in ("i5-10400", "5800x3d", "qemu-kvm"):
            with pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
                window.resize(1920, 1080)
                for section, page, header in self._headers(window):
                    qt.app().processEvents()
                    with self.subTest(dump=dump, section=section):
                        box = header.brand.parentWidget()
                        self.assertIsInstance(box, LogoHeader)
                        self.assertTrue(header.brand.isVisible())
                        self.assertEqual(_x(header.brand, window), _x(box, window))
                        self.assertTrue(header.brand.alignment()
                                        & Qt.AlignmentFlag.AlignLeft)
                        names.add(_x(header.title, window) - _x(box, window))
        self.assertEqual(len(names), 1, names)

    def test_never_lower_than_its_logo(self):
        # Laid by hand, the logo wasn't counted in the header's height: QEMU's
        # icon lost its bottom pixels under a one-line header.
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "qemu-kvm")) as window:
            window.resize(1920, 1080)
            for section, _page, header in self._headers(window):
                qt.app().processEvents()
                with self.subTest(section):
                    box = header.brand.parentWidget()
                    self.assertTrue(header.brand.isVisible())
                    self.assertGreaterEqual(box.height(), header.brand.height())

    def test_it_never_covers_the_name_at_the_smallest_window(self):
        snapshot = shared_snapshot(EQUIPOS / "atom-n470")
        with pantalla.Ventana(snapshot) as window:
            window.resize(theme.METRICS.min_window_w, theme.METRICS.min_window_h)
            for section, page, header in self._headers(window):
                logo, title = header.brand, header.title
                qt.app().processEvents()
                with self.subTest(section):
                    # Beside the name or gone, never over it.
                    if logo.isVisible():
                        self.assertLessEqual(_x(logo, window) + logo.width(),
                                             _x(title, window))
                    # Wrapped, not cut: the whole name fits in the lines it got.
                    self.assertGreaterEqual(title.height(),
                                            title.heightForWidth(title.width()))
                    edge = _x(page, window) + page.width()
                    self.assertLessEqual(_x(title, window) + title.width(), edge)


if __name__ == "__main__":
    unittest.main()
