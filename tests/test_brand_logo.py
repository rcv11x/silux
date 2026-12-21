"""The maker's logo beside CPU's and Graphics' names.

Every logo weighs the same: filling one box made Intel's, nearly square,
twice NVIDIA's, long. A virtual CPU and an emulated card show the section's
own icon, not the maker the hypervisor declares. And the logo never covers
the name: the longest the dumps have, with the window at its smallest.
"""

import unittest

from PySide6.QtCore import QPoint, QSize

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

    def test_every_logo_has_the_same_area_inside_its_box(self):
        qt.app()
        height = int(theme.METRICS.base_pt * 4)
        box = QSize(int(height * 2.6), height)
        areas = {}
        for key in brand.LOGOS:
            pixmap = brand.logo_pixmap(key, False, box)
            self.assertFalse(pixmap.isNull(), key)
            size = pixmap.deviceIndependentSize()
            self.assertLessEqual(size.width(), box.width(), key)
            self.assertLessEqual(size.height(), box.height(), key)
            areas[key] = size.width() * size.height()
        self.assertLess(max(areas.values()) / min(areas.values()), 1.1, areas)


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


class TestTheLogoBesideTheName(unittest.TestCase):
    """atom-n470's card has the dumps' longest name (54 characters)."""

    def test_it_never_covers_the_name_at_the_smallest_window(self):
        snapshot = shared_snapshot(EQUIPOS / "atom-n470")
        with pantalla.Ventana(snapshot) as window:
            window.resize(theme.METRICS.min_window_w, theme.METRICS.min_window_h)
            for section in ("CPU", "Gráficos"):
                page = _page(window, section)
                header = page if section == "CPU" else _first_card(page)
                logo, title = header.brand, header.title
                qt.app().processEvents()
                self.assertTrue(logo.isVisible(), section)
                left = logo.mapTo(window, QPoint(0, 0)).x()
                right = title.mapTo(window, QPoint(title.width(), 0)).x()
                self.assertLessEqual(right, left, section)
                # Wrapped, not cut: the whole name fits in the lines it got.
                self.assertGreaterEqual(title.height(), title.heightForWidth(title.width()),
                                        section)
                # And the logo inside the page, not past its right edge.
                edge = page.mapTo(window, QPoint(page.width(), 0)).x()
                self.assertLessEqual(logo.mapTo(window, QPoint(logo.width(), 0)).x(), edge,
                                     section)


if __name__ == "__main__":
    unittest.main()
