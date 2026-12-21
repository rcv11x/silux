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
- a wordmark four times as wide as tall: its shape kept, at the makers' area;
- a dark logo with no variant on the dark theme: shown all the same;
- its files are the window's alone: not in the JSON;
- no LOGO= (the dumps without it): nothing, the title on the margin.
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

    def test_kept_wide_at_the_makers_area(self):
        """A wordmark, four times as wide as tall: its proportions kept, at
        the area a maker's logo has, inside the box."""
        from silux.ui.brand import AREA

        with _with_icons("5800x3d", {"cachyos.png": "#3C6EB4"}, size=(1024, 256)) as snapshot:
            page = _header(snapshot, dark=True)
            self.addCleanup(page.deleteLater)
            pixmap = page.brand.pixmap()
            ratio = pixmap.devicePixelRatio()
            width, height = pixmap.width() / ratio, pixmap.height() / ratio
            self.assertAlmostEqual(width / height, 4.0, delta=0.1)
            box = page.brand.size()
            self.assertLessEqual(width, box.width())
            self.assertLessEqual(height, box.height())
            self.assertAlmostEqual(width * height / (AREA * box.height() ** 2), 1.0, delta=0.1)


class TestALowContrastOneWithoutAVariant(unittest.TestCase):

    def test_shown_all_the_same(self):
        """A dark logo with no light variant, on the dark theme: it is the
        system's own logo and nothing shows better, so it is shown rather
        than dropped (the reviewer's minor 3, the author's call)."""
        with _with_icons("5800x3d", {"cachyos.png": "#151515"}) as snapshot:
            page = _header(snapshot, dark=True)
            self.addCleanup(page.deleteLater)
            self.assertEqual(page.brand.shown, "distribution")
            self.assertEqual(_centre(page).name().upper(), "#151515")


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
