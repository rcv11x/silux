"""The maker's logo beside CPU's, Graphics' and Motherboard's names.

Every logo weighs the same: filling one box made Intel's, nearly square,
twice NVIDIA's, long. A virtual CPU and an emulated card show the section's
own icon, not the maker the hypervisor declares. And the logo never covers
the name: the longest the dumps have, with the window at its smallest.
"""

import pathlib
import tempfile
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
    """Every maker's logo has the same area, the largest at which a processor
    maker's longest fits the box, and a longer one (Gigabyte's) the box's
    whole width: with each as large as the box allowed, Intel's looked twice
    AMD's, and NVIDIA's small. A distribution's icon, alone on its page,
    takes the header's whole height."""

    def _box(self) -> QSize:
        qt.app()
        height = brand.header_height()
        return QSize(round(height * brand.BOX_WIDTH), height)

    def test_every_makers_at_the_same_area_inside_the_box(self):
        box = self._box()
        for key in brand.LOGOS:
            for dark in (False, True):
                with self.subTest(key, dark=dark):
                    pixmap = brand.logo_pixmap(key, dark, box)
                    self.assertFalse(pixmap.isNull())
                    size = pixmap.deviceIndependentSize()
                    self.assertLessEqual(size.width(), box.width())
                    self.assertLessEqual(size.height(), box.height())
                    if size.width() < box.width() - 1:
                        self.assertAlmostEqual(size.width() * size.height() / box.height() ** 2,
                                               brand.MAKER_AREA * brand.LIGHTER.get(key, 1),
                                               delta=0.04)
                    else:
                        self.assertGreaterEqual(size.width() / size.height(),
                                                brand.LONGEST * 0.97)
        # Room isn't wasted: the longest takes the box's whole width.
        longest = max(brand.logo_pixmap(key, False, box).deviceIndependentSize().width()
                      for key in brand.LOGOS)
        self.assertGreaterEqual(longest, box.width() * 0.97)

    def test_a_square_icon_takes_the_header_s_height(self):
        box = self._box()
        # Fedora's and Arch's, square, and CachyOS's, a third wider: it came
        # out lower than theirs.
        for drawn in (QSize(128, 128), QSize(136, 100)):
            with self.subTest(drawn=drawn):
                self.assertEqual(brand.fitted_size(drawn, box, brand.ICON_AREA).height(),
                                 box.height())
        # A wordmark stays in the box, lower.
        wide = brand.fitted_size(QSize(400, 100), box, brand.ICON_AREA)
        self.assertLessEqual(wide.width(), box.width())
        self.assertLess(wide.height(), box.height() / 2)

    def test_a_file_s_clear_margin_doesn_t_count(self):
        """CachyOS's icon, a quarter of its height clear, came out smaller
        than Fedora's, which fills its file."""
        from PySide6.QtGui import QColor, QImage, QPainter

        box = self._box()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        sizes = []
        for margin in (0, 60):
            image = QImage(400, 400, QImage.Format.Format_ARGB32)
            image.fill(QColor(0, 0, 0, 0))
            painter = QPainter(image)
            painter.fillRect(margin, margin, 400 - 2 * margin, 400 - 2 * margin,
                             QColor("#3C6EB4"))
            painter.end()
            path = f"{folder.name}/{margin}.png"
            image.save(path)
            pixmap = brand.distro_pixmap((path,), theme.LIGHT, box)
            sizes.append(pixmap.deviceIndependentSize())
            # Cut on the drawing: no clear row or column left around it.
            self.assertEqual(brand.drawn_rect(pixmap.toImage()).size(), pixmap.size())
        self.assertEqual(*sizes)
        self.assertEqual(sizes[0].height(), box.height())

    def test_a_vector_file_is_as_tall_as_any_whatever_size_it_says(self):
        """Manjaro's says 14 px: it isn't a small picture to keep small."""
        box = self._box()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = pathlib.Path(folder.name) / "logo.svg"
        path.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" '
                        'viewBox="0 0 14 14"><path fill="#35BF5C" d="M0 0h14v14H0z"/></svg>')
        pixmap = brand.distro_pixmap((str(path),), theme.LIGHT, box)
        self.assertEqual(pixmap.deviceIndependentSize().height(), box.height())

    def test_a_file_with_nothing_drawn_is_no_logo(self):
        from PySide6.QtGui import QColor, QImage, QImageReader

        box = self._box()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        image = QImage(64, 64, QImage.Format.Format_ARGB32)
        image.fill(QColor(0, 0, 0, 0))
        image.save(f"{folder.name}/clear.png")
        (pathlib.Path(folder.name) / "broken.svg").write_text("<svg")
        # Cut half way: it still says its size, and can't be read.
        for x in range(64):
            for y in range(64):
                image.setPixelColor(x, y, QColor(x * 4, y * 4, x * y % 256))
        image.save(f"{folder.name}/cut.png")
        cut = pathlib.Path(folder.name) / "cut.png"
        cut.write_bytes(cut.read_bytes()[:len(cut.read_bytes()) // 2])
        self.assertTrue(QImageReader(str(cut)).size().isValid())
        for name in ("clear.png", "broken.svg", "cut.png", "missing.png"):
            with self.subTest(name):
                self.assertTrue(brand.distro_pixmap((f"{folder.name}/{name}",),
                                                    theme.LIGHT, box).isNull())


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
        for section in ("CPU", "Gráficos", "Placa base"):
            page = _page(window, section)
            yield section, page, (_first_card(page) if section == "Gráficos" else page)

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

    def test_against_the_name_and_the_name_always_in_one_place(self):
        # The logo's box starts where the header does, on the page's margin;
        # the name, at the same x whatever the logo: it doesn't move from page
        # to page or from maker to maker (Intel, AMD, QEMU's generic icon).
        # In its box, the logo is against the name: the same gap with all.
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
                                        & Qt.AlignmentFlag.AlignRight)
                        names.add(_x(header.title, window) - _x(box, window))
        self.assertEqual(len(names), 1, names)

    def test_a_gap_before_the_name_and_centred_on_it_and_its_line(self):
        # On the name and the line under it, never on the permissions' line
        # below them: the i5-10400's two headers have it, the 5800X3D's CPU too.
        # With the style sheet, which gives the name and its line their size.
        self.addCleanup(qt.reset_theme)
        theme.apply(qt.app(), "light", "normal")
        for dump in ("i5-10400", "5800x3d"):
            with pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
                window.resize(1920, 1080)
                for section, _page, header in self._headers(window):
                    qt.app().processEvents()
                    with self.subTest(dump=dump, section=section):
                        logo, title, line = header.brand, header.title, header.subtitle
                        self.assertGreaterEqual(_x(title, window),
                                                _x(logo, window) + logo.width() + brand.NAME_GAP)
                        # From the top of the name's capitals to the foot of
                        # its line's letters.
                        name = title.fontMetrics()
                        top = (title.mapTo(window, QPoint(0, 0)).y()
                               + (title.height() - name.height()) / 2
                               + name.ascent() - name.capHeight())
                        words = line.fontMetrics()
                        bottom = (line.mapTo(window, QPoint(0, 0)).y()
                                  + (line.height() + words.height()) / 2 - words.descent())
                        middle = logo.mapTo(window, QPoint(0, 0)).y() + logo.height() / 2
                        self.assertAlmostEqual(middle, (top + bottom) / 2, delta=2)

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

    def test_there_at_every_usual_window(self):
        """The permissions' line, asked whole, took the logo away from 900 px
        (the window's first size) to 1280. The i5-10400's headers have one
        each, atom-n470's card and the i9-12900k's machine the longest names:
        two lines beside the logo, and never gone at one width and back at a
        narrower one."""
        self.addCleanup(qt.reset_theme)
        theme.apply(qt.app(), "light", "normal", "normal")
        for dump in ("i5-10400", "atom-n470", "i9-12900k"):
            with pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
                for width, height in ((900, 680), (1000, 700), (1100, 700), (1280, 720),
                                      (1280, 800), (1366, 768)):
                    window.resize(width, height)
                    for section, page, header in self._headers(window):
                        for _pass in range(4):
                            qt.app().processEvents()
                        with self.subTest(dump=dump, section=section, width=width):
                            logo, title = header.brand, header.title
                            self.assertTrue(logo.isVisible())
                            self.assertLessEqual(_x(logo, window) + logo.width(),
                                                 _x(title, window))
                            self.assertLessEqual(title.heightForWidth(title.width()),
                                                 2 * title.heightForWidth(1 << 20))
                            self._assert_nothing_cut(logo.parentWidget())

    def _assert_nothing_cut(self, header):
        from PySide6.QtWidgets import QAbstractButton, QLabel, QWidget

        for widget in header.findChildren(QWidget):
            if not widget.isVisible() or widget is header.logo:
                continue
            corner = widget.mapTo(header, QPoint(widget.width(), widget.height()))
            self.assertLessEqual(corner.x(), header.width(), widget)
            self.assertLessEqual(corner.y(), header.height(), widget)
            if isinstance(widget, QLabel) and widget.wordWrap():
                self.assertGreaterEqual(widget.height(), widget.heightForWidth(widget.width()))
            if isinstance(widget, QAbstractButton) and widget.text():
                self.assertGreaterEqual(widget.width(), widget.minimumSizeHint().width())

    def test_gone_before_the_name_takes_three_lines(self):
        # A name of three lines beside it and two without it.
        from PySide6.QtWidgets import QLabel

        qt.app()
        logo = brand.BrandLogo("nav.board", theme.LIGHT)
        header = brand.LogoHeader(logo)
        self.addCleanup(header.deleteLater)
        name = QLabel("Desktop " * 6)
        name.setWordWrap(True)
        header.column.addWidget(name)
        line, room = name.heightForWidth(1 << 20), header._room

        def lines(width):
            return round(name.heightForWidth(width) / line)

        seen = set()
        for width in range(name.minimumSizeHint().width() + room, 900, 5):
            shown = header._has_room(width)
            beside, alone = lines(width - room), lines(width)
            self.assertEqual(shown, beside <= 2 or beside == alone, (width, beside, alone))
            seen.add((shown, min(beside, 3)))
        self.assertLessEqual({(True, 1), (True, 2), (False, 3)}, seen)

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
