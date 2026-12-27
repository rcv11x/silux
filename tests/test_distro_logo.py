"""The distribution's logo in System's header: the icon the system has.

os-release's LOGO= names an icon of the system's own theme
(os-release(5)); Silux looks for it where the icon theme specification
puts application icons and paints it, copying nothing. Of its variants
(«-dark», «-light», «-symbolic») it takes the one that shows best on the
theme's background. No LOGO=, or no icon: nothing, not a stand-in.

The cases:
- the dumps' own LOGO=: read (cachyos, fedora-logo-icon…), and no file
  found, as no dump carries the system's artwork;
- ryzen7-8700g's, which an older anonymiser had rewritten and is put back
  as Arch publishes it: «archlinux-logo»;
- an icon put in a dump's copy, with a light and a dark variant: both
  found, the dark one on the light theme and the other way round;
- a «-symbolic» one, painted in the text's colour;
- a name with a path or spaces: not looked for;
- where each system puts it: a theme, the icons folder's top (CachyOS),
  pixmaps alone (Arch), NixOS's system profile;
- a wordmark four times as wide as tall: its shape kept, as wide as the box;
- a dark logo with no variant on the dark theme, or a white one on the
  light theme: on a plate of the other theme's background;
- one whose name is lost and one that only loses its edge;
- a 24 px picture: never blown up to the header's height;
- its files are the window's alone: not in the JSON;
- no LOGO= (the dumps without it): nothing, the title on the margin;
- Debian, whose os-release has none either: the picture `debconf` installs,
  by the system's ID; not in Mint, which has the same file and isn't Debian,
  nor in one whose LOGO= names another.
"""

import contextlib
import pathlib
import unittest

from PySide6.QtGui import QColor, QImage

from silux import volcado
from silux.collector import Collector
from silux.providers import system as system_provider
from tests import qt
from tests.interval import second_snapshot
from tests.test_equipos import EQUIPOS, shared_snapshot

APPS = "usr/share/icons/hicolor/256x256/apps"


def _icon(path: pathlib.Path, colour: str, width: int = 256, height: int = 256) -> None:
    """An icon file of one colour, an ellipse filling most of it on a
    transparent ground: a disc when square, a wordmark's shape when wide."""
    qt.app()
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    a, b = width / 2, height / 2
    for y in range(height):
        for x in range(width):
            if ((x - a) / a) ** 2 + ((y - b) / b) ** 2 < 0.75:
                image.setPixelColor(x, y, QColor(colour))
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(str(path), "PNG")


@contextlib.contextmanager
def _with_icons(dump: str, icons: dict, folder: str = APPS, size=(256, 256)):
    """The dump's snapshot with these icon files in its copy, mounted while
    the window reads them, as a live system has them while Silux runs."""
    with volcado.mounted(EQUIPOS / dump) as root:
        for name, colour in icons.items():
            _icon(pathlib.Path(root) / folder / name, colour, *size)
        collector = Collector()
        try:
            snapshot = second_snapshot(collector)
        finally:
            collector.close()
        yield snapshot


def _header(snapshot, dark: bool):
    from silux.settings import Preferences
    from silux.ui import theme
    from silux.ui.pages.system import SystemPage

    app = qt.app()
    page = SystemPage(theme.palette_for(app, "dark" if dark else "light"),
                      Preferences().normalized())
    page.resize(1400, 900)
    page.show()
    page.apply(snapshot)
    app.processEvents()
    return page


class TestTheDumpsLogo(unittest.TestCase):

    def test_read_from_os_release_and_no_artwork_in_a_dump(self):
        system = shared_snapshot(EQUIPOS / "5800x3d").system
        self.assertEqual(system.logo, "cachyos")
        self.assertEqual(system.logo_files, ())

    def test_arch_s_logo_read_as_arch_names_it(self):
        """ryzen7-8700g's machine is called «archlinux», and an older
        anonymiser had rewritten its os-release (LOGO=silux-pc-logo): put
        back as Arch publishes it, its logo is Arch's own name."""
        system = shared_snapshot(EQUIPOS / "ryzen7-8700g").system
        self.assertEqual(system.logo, "archlinux-logo")
        self.assertEqual(system.logo_files, ())

    def test_its_files_are_the_window_s_alone(self):
        """Where the icon is, a path on the machine, is for the window: not
        in the JSON, and marked so, not as what only the report writes."""
        import dataclasses

        from silux import model
        marker = {f.name: f.metadata for f in dataclasses.fields(model.System)}["logo_files"]
        self.assertEqual(marker, model.WINDOW_ONLY)
        system = dataclasses.replace(shared_snapshot(EQUIPOS / "5800x3d").system,
                                     logo_files=("/usr/share/icons/cachyos.svg",))
        self.assertNotIn("logo_files", model.to_jsonable(system))
        self.assertEqual(model.to_jsonable(system)["logo"], "cachyos")

    def test_only_a_plain_icon_name_is_looked_for(self):
        for name in ("../etc/passwd", "/usr/share/x", "two words", ""):
            with self.subTest(name=name):
                self.assertEqual(system_provider.logo_files(name), ())


class TestDebiansOwn(unittest.TestCase):
    """`debconf` puts it in Debian and in all that comes from it."""

    FOLDER = "usr/share/pixmaps"

    def test_in_a_debian_its_the_logo(self):
        with _with_icons("atom-n470", {"debian-logo.png": "#d70a53"}, self.FOLDER,
                         size=(48, 48)) as snapshot:
            self.assertEqual(snapshot.system.distribution_id, "debian")
            self.assertEqual(snapshot.system.logo_files, ("/usr/share/pixmaps/debian-logo.png",))
            # What os-release says is told as it is.
            self.assertIsNone(snapshot.system.logo)
            page = _header(snapshot, dark=False)
            self.assertEqual(page.brand.shown, "distribution")
            qt.close_and_delete(page)

    def test_nowhere_else(self):
        for dump in ("ryzen7-5800x-nouveau", "i7-10700f", "ryzen-ai9-hx370", "ryzen5-2500u"):
            with self.subTest(dump), _with_icons(
                    dump, {"debian-logo.png": "#d70a53"}, self.FOLDER, size=(48, 48)) as snapshot:
                self.assertNotEqual(snapshot.system.distribution_id, "debian")
                self.assertEqual(snapshot.system.logo_files, ())


class TestAnIconAtTheTopOfTheIconsFolder(unittest.TestCase):
    """CachyOS's own package (cachyos-settings) puts its logo straight in
    /usr/share/icons («cachyos.svg»), not in a theme: where the icon theme
    specification's last lookup finds it (LookupFallbackIcon, 0.13: each
    base folder, then pixmaps). A theme's copy still comes first."""

    def test_found_where_cachyos_puts_it(self):
        with volcado.mounted(EQUIPOS / "5800x3d") as root:
            _icon(pathlib.Path(root) / "usr/share/icons/cachyos.png", "#00aa88")
            self.assertEqual(system_provider.logo_files("cachyos"),
                             ("/usr/share/icons/cachyos.png",))
            _icon(pathlib.Path(root) / APPS / "cachyos.png", "#00aa88")
            self.assertEqual(system_provider.logo_files("cachyos"),
                             (f"/{APPS}/cachyos.png",))


def _centre(page) -> QColor:
    image = page.brand.pixmap().toImage()
    return image.pixelColor(image.width() // 2, image.height() // 2)


class TestTheIconOnItsTheme(unittest.TestCase):

    def test_both_variants_found_and_the_one_that_shows_on_each_theme(self):
        icons = {"cachyos.png": "#101010", "cachyos-dark.png": "#F0F0F0"}
        with _with_icons("5800x3d", icons) as snapshot:
            self.assertEqual([f.rsplit("/", 1)[-1] for f in snapshot.system.logo_files],
                             ["cachyos.png", "cachyos-dark.png"])
            for dark, wanted in ((True, 240), (False, 16)):
                with self.subTest(dark=dark):
                    page = _header(snapshot, dark)
                    self.addCleanup(page.deleteLater)
                    self.assertEqual(page.brand.shown, "distribution")
                    self.assertTrue(page.brand.isVisible())
                    self.assertEqual(_centre(page).red(), wanted)


class TestTheColourOneFirst(unittest.TestCase):

    def test_a_colour_logo_wins_over_its_symbolic_one(self):
        # Painted in the text's colour, the symbolic one always had the most
        # contrast, and a flat grey glyph took the logo's place (the
        # distribution logo's review). Fedora's blue shows on both themes.
        icons = {"cachyos.png": "#3C6EB4", "cachyos-symbolic.png": "#808080"}
        with _with_icons("5800x3d", icons) as snapshot:
            for dark in (True, False):
                with self.subTest(dark=dark):
                    page = _header(snapshot, dark)
                    self.addCleanup(page.deleteLater)
                    self.assertEqual(_centre(page).name().upper(), "#3C6EB4")


class TestASymbolicIcon(unittest.TestCase):

    def test_painted_in_the_texts_colour(self):
        from silux.ui import theme

        with _with_icons("5800x3d", {"cachyos-symbolic.png": "#808080"}) as snapshot:
            page = _header(snapshot, dark=True)
            self.addCleanup(page.deleteLater)
            self.assertEqual(_centre(page).name().upper(), theme.DARK.ink.upper())


class TestWhereEachSystemPutsIt(unittest.TestCase):

    def test_arch_s_only_in_pixmaps(self):
        """Arch's filesystem package ships archlinux-logo in pixmaps alone."""
        icons = {"archlinux-logo.png": "#1793D1"}
        with _with_icons("ryzen7-8700g", icons, folder="usr/share/pixmaps") as snapshot:
            self.assertEqual(snapshot.system.logo_files,
                             ("/usr/share/pixmaps/archlinux-logo.png",))
            page = _header(snapshot, dark=True)
            self.addCleanup(page.deleteLater)
            self.assertEqual(page.brand.shown, "distribution")
            self.assertEqual(_centre(page).name().upper(), "#1793D1")

    def test_nixos_s_in_its_system_profile(self):
        """NixOS (LOGO=nix-snowflake) has no /usr/share: its icons are in
        the system profile, and inside a dump they come from the dump."""
        from silux import sysroot

        nix = "run/current-system/sw/share/icons/hicolor/256x256/apps"
        with volcado.mounted(EQUIPOS / "5800x3d") as root:
            self.assertTrue(str(sysroot.path(f"/{nix}/nix-snowflake.png")).startswith(str(root)))
            self.assertEqual(system_provider.logo_files("nix-snowflake"), ())
            _icon(pathlib.Path(root) / nix / "nix-snowflake.png", "#7EBAE4")
            self.assertEqual(system_provider.logo_files("nix-snowflake"),
                             (f"/{nix}/nix-snowflake.png",))


class TestAWideLogo(unittest.TestCase):

    def test_kept_wide_and_as_wide_as_the_box(self):
        """A wordmark, four times as wide as tall: its proportions kept, and
        as wide as the box, as a maker's wordmark (NVIDIA's)."""
        with _with_icons("5800x3d", {"cachyos.png": "#3C6EB4"}, size=(1024, 256)) as snapshot:
            page = _header(snapshot, dark=True)
            self.addCleanup(page.deleteLater)
            pixmap = page.brand.pixmap()
            ratio = pixmap.devicePixelRatio()
            width, height = pixmap.width() / ratio, pixmap.height() / ratio
            self.assertAlmostEqual(width / height, 4.0, delta=0.1)
            box = page.brand.size()
            self.assertAlmostEqual(width, box.width(), delta=1)
            self.assertLessEqual(height, box.height())


class TestALowContrastOneWithoutAVariant(unittest.TestCase):

    def test_on_a_plate_of_the_other_theme(self):
        """A dark logo with no light variant on the dark theme, or a white
        one on the light theme: in its own colours, on a plate where it
        shows. Without it, a hole beside the name."""
        from silux.ui import theme

        for colour, dark, plate in (("#151515", True, theme.LIGHT.bg),
                                    ("#FFFFFF", False, theme.DARK.bg)):
            with (self.subTest(colour=colour),
                  _with_icons("5800x3d", {"cachyos.png": colour}) as snapshot):
                page = _header(snapshot, dark=dark)
                self.addCleanup(page.deleteLater)
                self.assertEqual(page.brand.shown, "distribution")
                self.assertEqual(_centre(page).name().upper(), colour)
                image = page.brand.pixmap().toImage()
                self.assertEqual(image.pixelColor(image.width() // 2, 4).name().upper(),
                                 plate.upper())
                # As tall as any other's, and inside its box.
                self.assertAlmostEqual(image.height() / image.devicePixelRatio(),
                                       page.brand.height(), delta=1)

    def test_no_plate_where_it_shows(self):
        """By its average contrast, most of the known ones didn't show on the
        light theme (Fedora's 2.0, Ubuntu's 1.9), and gave way to a flat
        symbolic one."""
        icons = {"cachyos.png": "#51A2DA", "cachyos-symbolic.png": "#808080"}
        with _with_icons("5800x3d", icons) as snapshot:
            page = _header(snapshot, dark=False)
            self.addCleanup(page.deleteLater)
            self.assertEqual(_centre(page).name().upper(), "#51A2DA")


class TestWhatIsLostOfALogo(unittest.TestCase):
    """Each drawn as the ones it stands for, beside the page's background."""

    def _share(self, parts, dark: bool = False) -> float:
        from silux.ui import brand

        return brand.shown_share(*self._drawn(parts, dark))

    def _shows(self, parts, dark: bool = False) -> bool:
        from silux.ui import brand

        return brand.shows(*self._drawn(parts, dark))

    def _drawn(self, parts, dark: bool):
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QPainter

        from silux.ui import theme

        qt.app()
        image = QImage(400, 100, QImage.Format.Format_ARGB32)
        image.fill(0)
        painter = QPainter(image)
        for x, y, width, height, colour in parts:
            painter.fillRect(QRect(x, y, width, height), QColor(colour))
        painter.end()
        page = theme.DARK if dark else theme.LIGHT
        return image, QColor(page.bg)

    def test_a_name_that_is_lost_counts_and_an_edge_doesn_t(self):
        from silux.ui.brand import SHOWS_FROM

        # A coloured mark and its name in white (Bazzite's), and in black on
        # the dark theme (Ubuntu's): the name is most of it.
        name = [(0, 0, 90, 100, "#6D28D9"), (110, 20, 290, 60, "#FFFFFF")]
        self.assertLess(self._share(name), SHOWS_FROM)
        self.assertGreater(self._share(name, dark=True), SHOWS_FROM)
        black = [(0, 20, 330, 60, "#1D1D1B"), (340, 0, 60, 60, "#E95420")]
        self.assertLess(self._share(black, dark=True), SHOWS_FROM)
        # Green in a white ring (Linux Mint's).
        ring = [(0, 0, 400, 100, "#FFFFFF"), (32, 8, 336, 84, "#69B53F")]
        self.assertGreater(self._share(ring), SHOWS_FROM)
        self.assertEqual(self._share([(0, 0, 400, 100, "#FFFFFF")]), 0.0)

    def test_a_large_part_lost_puts_it_on_a_plate(self):
        # A black name across a green ring (Void's): every row and every
        # column has some green, and a third of the drawing is lost.
        across = [(60, 0, 280, 100, "#478061"), (0, 35, 400, 30, "#000000")]
        self.assertGreaterEqual(self._share(across, dark=True), 0.6)
        self.assertFalse(self._shows(across, dark=True))
        self.assertTrue(self._shows(across))
        # Lost all around it, it is a frame (Mint's white ring), and inside
        # it, a hole (Fedora's «f»): the logo is as well recognised.
        ring = [(0, 0, 400, 100, "#FFFFFF"), (32, 8, 336, 84, "#69B53F")]
        hole = [(0, 0, 400, 100, "#51A2DA"), (100, 20, 200, 60, "#FFFFFF")]
        # All around it but most of it, it is the drawing: a black penguin
        # of which only the belly would be seen.
        penguin = [(0, 0, 400, 100, "#000000"), (120, 5, 160, 90, "#FFFFFF"),
                   (10, 45, 380, 10, "#FFFFFF")]
        self.assertGreaterEqual(self._share(penguin, dark=True), 0.6)
        self.assertFalse(self._shows(penguin, dark=True))
        # A small part of it (the words under EndeavourOS's), neither.
        words = [(0, 0, 400, 85, "#7F3FBF"), (0, 88, 400, 12, "#1A1A1A")]
        for name, parts, dark in (("ring", ring, False), ("hole", hole, False),
                                  ("words", words, True)):
            with self.subTest(name):
                self.assertTrue(self._shows(parts, dark))


class TestASmallPicture(unittest.TestCase):

    def test_stays_small_rather_than_blurred(self):
        with _with_icons("5800x3d", {"cachyos.png": "#7C3AED"}, size=(24, 24)) as snapshot:
            page = _header(snapshot, dark=True)
            self.addCleanup(page.deleteLater)
            pixmap = page.brand.pixmap()
            height = pixmap.height() / pixmap.devicePixelRatio()
            self.assertLessEqual(height, 24 * 1.5 + 1)
            self.assertGreater(height, 24)


class TestOnHome(unittest.TestCase):
    """The machine's name shares its line with a button there: with the logo
    beside them, the narrowest window broke the name into four lines."""

    def test_the_name_comes_before_the_logo(self):
        app = qt.app()
        self.addCleanup(qt.reset_theme)
        for dump, icon in (("5800x3d", "cachyos.png"), ("i5-10400", "fedora-logo-icon.png")):
            with self.subTest(dump=dump):
                self._name_first(app, dump, icon)

    def _name_first(self, app, dump: str, icon: str):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.app import MainWindow

        shown = {}
        with _with_icons(dump, {icon: "#00aa88"}) as snapshot:
            for width in (505, 600, 700, 900, 1920):
                theme.apply(app, "dark", "normal", "normal")
                window = MainWindow(Preferences(font_scale="normal", window_width=width,
                                                window_height=700).normalized())
                window.resize(width, 700)
                window.show()
                window._on_sample(snapshot)
                for _turn in range(5):
                    app.processEvents()
                home = window.home_page
                lines = home.title.height() / home.title.fontMetrics().height()
                shown[width] = home.brand.isVisible()
                with self.subTest(width=width):
                    self.assertFalse(home.brand.isVisible() and lines > 2.5, lines)
                    if home.brand.isVisible():
                        # No taller than the lines beside it.
                        facts = home.facts["nav.system"][1]
                        bottom = facts.mapTo(window, facts.rect().bottomLeft()).y()
                        logo = home.brand.mapTo(window, home.brand.rect().bottomLeft()).y()
                        self.assertLessEqual(logo, bottom)
                qt.close_and_delete(window)
        self.assertFalse(shown[505])
        self.assertTrue(shown[900] and shown[1920])


class TestWithoutOne(unittest.TestCase):

    def test_nothing_and_the_title_on_the_margin(self):
        from silux.ui.brand import LogoHeader

        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        page = _header(snapshot, dark=True)
        self.addCleanup(page.deleteLater)
        self.assertIsNone(page.brand.shown)
        self.assertFalse(page.brand.isVisible())
        header = page.findChild(LogoHeader)
        self.assertEqual(page.title.mapTo(header, page.title.rect().topLeft()).x(), 0)


if __name__ == "__main__":
    unittest.main()
