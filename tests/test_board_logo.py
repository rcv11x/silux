"""Who made the board or the machine, by its logo in Motherboard's header.

The logo is of whoever makes what the title names, from the DMI, and only
where that is sure. The cases:
- a self-built computer: the board's maker (Gigabyte, ASUS, ASRock, MSI),
  whatever the system's fields say or leave unfilled;
- a laptop, a branded desktop, an all-in-one, a Steam Deck, a Framework:
  the machine's maker, also on another's board (an HP on a Pegatron one, a
  TUXEDO on a Clevo one);
- a mini PC with nothing but fillers, and no DMI at all (an ARM board): the
  section's icon;
- «INTEL», left on a nameless board, and «GOOGLE», on every maker's
  Chromebooks: the section's icon; a NUC is Intel's;
- «Microsoft Corporation» on a Surface, and on a Hyper-V machine: only the
  Surface is Microsoft's;
- a virtual machine (QEMU, VMware, VirtualBox, Hyper-V), also one that
  carries its host's names, and an ARM one, whose processor doesn't say it
  is a guest (Apple's on a Mac): the section's icon;
- a hackintosh, which declares itself a Mac, and a guest that hides its
  hypervisor and carries its host's DMI: they can't be told, and get the
  logo of who they say they are;
- a container sees its host's DMI, and the title names the host: no case of
  its own;
- a server (Supermicro);
- the same maker in capitals, with other punctuation or legal form, or
  misspelt, as the kernel's own tables have it; a name that contains another
  maker's;
- a maker without a freely licensed logo (Biostar, AZW): the section's icon;
- Raspberry Pi, which has none either, but whose own system installs it: that
  file, painted from where it is; on another system, the section's icon;
- AORUS and ROG boards: Gigabyte's and ASUS's, as neither has a freely
  licensed logo of its own;
- the narrowest window, the light and dark themes, a screen at 125 %,
  150 % and 300 %.
"""

import dataclasses
import re
import unittest

from PySide6.QtCore import QPoint, QSize
from PySide6.QtGui import QColor

from silux.model import Board
from silux.ui import brand, icons, theme
from tests import pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def _by(vendor, name="X", **fields):
    """The logo of a board of `vendor` called `name`."""
    return brand.board_maker(Board(vendor=vendor, name=name, **fields))


class TestTheTable(unittest.TestCase):

    def test_as_each_firmware_writes_it(self):
        for vendor, logo in (
                ("Gigabyte Technology Co., Ltd.", "gigabyte"),
                ("Gigabyte Technology Co.,Ltd.", "gigabyte"),
                ("GIGABYTE", "gigabyte"),
                ("ASUSTeK COMPUTER INC.", "asus"),
                ("ASUSTek Computer INC.", "asus"),
                ("ASUS", "asus"),
                ("ASRock", "asrock"),
                ("Micro-Star International Co., Ltd.", "msi"),
                ("MICRO-STAR INTERNATIONAL CO., LTD", "msi"),
                ("MICRO-STAR INT'L CO.,LTD.", "msi"),
                # Misspelt so on MSI's own boards (the kernel's ahci.c).
                ("MICRO-STAR INTERANTIONAL CO.,LTD", "msi"),
                ("MSI", "msi"), ("Micro-Star", "msi"),
                ("Positivo Tecnologia SA", "positivo"),
                ("Dell Inc.", "dell"), ("Dell Computer Corporation", "dell"),
                ("HP", "hp"), ("Hewlett-Packard", "hp"),
                ("LENOVO", "lenovo"), ("Acer", "acer"),
                ("Apple Inc.", "apple"), ("Apple Computer, Inc.", "apple"),
                ("SAMSUNG ELECTRONICS CO., LTD.", "samsung"),
                ("Samsung Electronics", "samsung"),
                ("LG Electronics Inc.", "lg"),
                ("Supermicro", "supermicro"), ("Valve", "valve"),
                ("Framework", "framework"), ("HUAWEI", "huawei"),
                ("FUJITSU CLIENT COMPUTING LIMITED", "fujitsu")):
            with self.subTest(vendor):
                self.assertEqual(_by(vendor), logo)

    def test_a_filler_or_another_company_is_nobody(self):
        for vendor in (None, "", " ", "To Be Filled By O.E.M.", "System manufacturer",
                       "Default string", "Co., Ltd.",
                       # Each contains a maker's name.
                       "Hewlett Packard Enterprise", "HPE", "Micro Electronics Inc",
                       "Micro Computer (HK) Tech Limited", "Intelbras", "ASRockRack",
                       "FUJITSU SIEMENS", "Pineapple Inc.", "Dellorto",
                       # Hypervisors'.
                       "QEMU", "VMware, Inc.", "innotek GmbH", "Xen",
                       # Without a freely licensed logo.
                       "BIOSTAR Group", "AZW", "Alienware", "HUANANZHI",
                       # Which every maker's Chromebooks declare.
                       "GOOGLE", "Google"):
            with self.subTest(vendor):
                self.assertIsNone(_by(vendor))

    def test_a_name_others_write_too_needs_the_model_s(self):
        for vendor, name, logo in (
                ("Microsoft Corporation", "Surface Pro 4", "microsoft"),
                ("Microsoft Corporation", "Virtual Machine", None),
                ("Microsoft Corporation", None, None),
                ("Intel Corporation", "NUC8BEB", "intel"),
                ("Intel(R) Client Systems", "LAPBC710", "intel"),
                ("Intel Corporation", "VALLEYVIEW C0 PLATFORM", None),
                ("INTEL", "H81", None)):
            with self.subTest(name):
                self.assertEqual(_by(vendor, name), logo)

    def test_the_model_wherever_the_firmware_says_it(self):
        # A NUC's version is a code that takes the title's place: the model is
        # in the product's name, its family or the board's name. A Surface's
        # did too, until a row of codes was told from a name.
        surface = Board(vendor="Microsoft Corporation", name="Surface Pro 4",
                        system_vendor="Microsoft Corporation", system_name="Surface Pro 4",
                        system_version="D:0B:08F:1C:03P:38", system_family="Surface")
        nuc = Board(vendor="Intel Corporation", name="NUC7i5BNB", version="J31144-304",
                    system_vendor="Intel Corporation", system_name="NUC7i5BNH",
                    system_version="J31169-311", system_family="Intel NUC")
        self.assertNotIn("NUC", nuc.display_name)
        self.assertEqual(surface.display_name, "Microsoft Corporation Surface Pro 4")
        for board, logo in ((surface, "microsoft"), (nuc, "intel")):
            with self.subTest(logo):
                self.assertEqual(brand.board_maker(board), logo)

    def test_a_guest_its_processor_doesn_t_tell(self):
        # An ARM one: x86's «hypervisor» bit isn't there.
        apple = "Apple Virtualization Generic Platform"
        self.assertIsNone(brand.board_maker(Board(
            vendor="Apple Inc.", name=apple, system_vendor="Apple Inc.", system_name=apple,
            system_version="1", bios_vendor="Apple Inc.")))
        self.assertEqual(_by("Apple Inc.", "Mac-F2268DAE"), "apple")
        # Another maker's names, and the hypervisor in one field or another.
        for fields in ({"system_name": "KVM Virtual Machine"}, {"system_vendor": "QEMU"},
                       {"system_name": "VMware20,1"}, {"bios_vendor": "innotek GmbH"},
                       {"system_name": "Parallels ARM Virtual Machine"},
                       {"system_version": "Hyper-V UEFI Release v4.1"}):
            with self.subTest(**fields):
                self.assertIsNone(_by("Dell Inc.", **fields))

    def test_every_entry_has_its_logo(self):
        self.assertLessEqual(set(brand.BOARD_MAKERS.values()), set(brand.LOGOS))
        for name in brand.BOARD_MAKERS:
            # Written as it is compared, or it would never match.
            self.assertEqual(brand._plain(name), name)
        self.assertLessEqual(set(brand.ONLY_WHEN_NAMED), set(brand.BOARD_MAKERS))


class TestOnTheDumps(unittest.TestCase):

    def test_whoever_makes_what_the_title_names(self):
        for dump, logo in (
                # Self-built: the board's.
                ("celeron-g3900", "asus"), ("i5-10400", "msi"), ("ryzen7-5700x", "asrock"),
                ("i5-3330", "positivo"),
                # AORUS and ROG, by their makers'.
                ("5800x3d", "gigabyte"), ("i5-8600k", "asus"),
                # Branded: the machine's.
                ("i5-8350u", "lenovo"), ("i5-4570", "dell"), ("i7-4710hq", "asus"),
                ("ryzen-ai-max-395", "framework"), ("custom-apu-0405", "valve"),
                # On another maker's board.
                ("athlon-ii-x2-250u", "hp"), ("ryzen-ai9-hx370", "tuxedo"),
                # Without one, or not sure whose.
                ("ryzen3-3100", None), ("ryzen7-8745hs", None), ("celeron-n3060", None),
                ("i7-4790-void", None), ("n100", None), ("ryzen7-5825u", None),
                ("qemu-kvm", None)):
            with self.subTest(dump):
                self.assertEqual(brand.board_maker(shared_snapshot(EQUIPOS / dump).board), logo)

    def test_the_maker_goes_with_the_title(self):
        # An HP all-in-one on a Pegatron board: the title is the machine's,
        # and so is the maker; the board's own card keeps Pegatron.
        board = shared_snapshot(EQUIPOS / "athlon-ii-x2-250u").board
        self.assertEqual((board.named_vendor, board.vendor),
                         ("Hewlett-Packard", "PEGATRON CORPORATION"))
        # A board bought on its own, its system unfilled.
        board = shared_snapshot(EQUIPOS / "ryzen7-5700x").board
        self.assertEqual(board.named_vendor, "ASRock")

    def test_it_is_not_in_the_json(self):
        from silux.model import to_jsonable

        board = shared_snapshot(EQUIPOS / "5800x3d").board
        self.assertNotIn("named_vendor", to_jsonable(board))


def _page(snapshot, palette=theme.LIGHT):
    from silux.settings import Preferences
    from silux.ui.pages.board import BoardPage

    qt.app()
    page = BoardPage(palette, Preferences().normalized())
    page.apply(snapshot)
    return page


class TestOnThePage(unittest.TestCase):

    def _shown(self, snapshot):
        page = _page(snapshot)
        self.addCleanup(page.deleteLater)
        self.assertFalse(page.brand.pixmap().isNull())
        return page.brand.shown

    def test_the_makers_or_the_section_s_icon(self):
        self.assertEqual(self._shown(shared_snapshot(EQUIPOS / "i5-10400")), "msi")
        self.assertIsNone(self._shown(shared_snapshot(EQUIPOS / "n100")))

    def test_a_virtual_machine_with_its_host_s_names(self):
        # VirtualBox, VMware and libvirt (`<sysinfo>` or «host») can pass the
        # host's own DMI to the guest.
        guest = shared_snapshot(EQUIPOS / "qemu-kvm")
        host = shared_snapshot(EQUIPOS / "i5-4570")
        self.assertIsNone(self._shown(dataclasses.replace(guest, board=host.board)))
        self.assertEqual(self._shown(host), "dell")

    def test_without_dmi(self):
        snapshot = dataclasses.replace(shared_snapshot(EQUIPOS / "n100"), board=Board())
        self.assertIsNone(self._shown(snapshot))

    def test_the_logo_never_over_the_name_down_to_the_narrowest_window(self):
        # The dumps' longest machine name, and a short one. Also at the
        # narrowest width that still has the logo, not only at the narrowest.
        for dump in ("i9-12900k", "i5-10400"):
            with pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
                window.select_section("Placa base")
                page = window.stack.currentWidget()
                logo, title = page.brand, page.title
                shown = []
                for width in range(900, theme.METRICS.min_window_w - 1, -20):
                    window.resize(width, theme.METRICS.min_window_h)
                    for _pass in range(4):
                        qt.app().processEvents()
                    with self.subTest(dump=dump, width=width):
                        left = title.mapTo(window, QPoint(0, 0)).x()
                        if logo.isVisible():
                            shown.append(width)
                            self.assertLessEqual(
                                logo.mapTo(window, QPoint(0, 0)).x() + logo.width(), left)
                        self.assertGreaterEqual(title.height(),
                                                title.heightForWidth(title.width()))
                        self.assertLessEqual(left + title.width(),
                                             page.mapTo(window, QPoint(0, 0)).x() + page.width())
                self.assertIn(900, shown)
                self.assertLess(min(shown), 900)


class TestTheSystemsOwnFile(unittest.TestCase):
    """Raspberry Pi's logo, where its system installs it (`rpd-common`). The
    machine is made up, and the drawing isn't the logo."""

    FILE = "usr/share/raspberrypi-artwork/raspberry-pi-logo.svg"
    DRAWING = ('<svg xmlns="http://www.w3.org/2000/svg" width="300" height="385">'
               '<ellipse cx="150" cy="192" rx="140" ry="180" fill="#c51a4a"/></svg>')

    def _shown(self, files: dict, **board):
        """What the page shows, read while the machine is mounted."""
        from tests import made_up_arm

        snapshot = made_up_arm.snapshot(files)
        snapshot = dataclasses.replace(snapshot,
                                       board=dataclasses.replace(snapshot.board, **board))
        with made_up_arm.mounted(files):
            page = _page(snapshot)
            self.addCleanup(page.deleteLater)
            return page.brand

    def test_painted_from_where_it_is(self):
        from tests import made_up_arm

        files = made_up_arm.raspberry_pi()
        self.assertIsNone(self._shown(files).shown)
        logo = self._shown({**files, self.FILE: self.DRAWING})
        self.assertEqual(logo.shown, f"/{self.FILE}")
        red = logo.pixmap().toImage()
        self.assertEqual(red.pixelColor(red.width() // 2, red.height() // 2).name(), "#c51a4a")

    def test_only_on_its_makers_board(self):
        from tests import made_up_arm

        files = {**made_up_arm.raspberry_pi(), self.FILE: self.DRAWING}
        self.assertIsNone(self._shown(files, vendor="Radxa", system_vendor=None).shown)
        self.assertEqual(self._shown(files, vendor="Gigabyte Technology Co., Ltd.").shown,
                         "gigabyte")

    def test_none_of_it_goes_with_silux(self):
        self.assertFalse(list(icons.ASSETS.glob("*raspberry*")))
        self.assertFalse(set(brand.SYSTEM_LOGOS) & set(brand.BOARD_MAKERS))


class TestEachFile(unittest.TestCase):

    def _box(self) -> QSize:
        qt.app()
        height = brand.header_height()
        return QSize(round(height * brand.BOX_WIDTH), height)

    def test_seen_on_both_themes(self):
        box = self._box()
        for key in brand.LOGOS:
            for palette in (theme.LIGHT, theme.DARK):
                dark = palette is theme.DARK
                with self.subTest(key, dark=dark):
                    image = brand.logo_pixmap(key, dark, box).toImage()
                    self.assertGreaterEqual(brand.shown_share(image, QColor(palette.bg)),
                                            brand.SHOWS_FROM)

    def test_none_dim_on_the_dark_theme(self):
        """Half of what is drawn, at 3:1 with the page or more (WCAG 2.1's
        for a graphic): LG's red was at 2.4. The greys and greens of three
        that are mostly letters, at the 4.5 of a text."""
        page = QColor(theme.DARK.bg)

        def contrast(colour):
            ink, paper = (brand._luminance(c.redF(), c.greenF(), c.blueF())
                          for c in (QColor(colour), page))
            return (max(ink, paper) + 0.05) / (min(ink, paper) + 0.05)

        box = self._box()
        for key in brand.LOGOS:
            with self.subTest(key):
                image = brand.logo_pixmap(key, True, box).toImage()
                drawn = sorted(contrast(image.pixelColor(x, y))
                               for x in range(image.width()) for y in range(image.height())
                               if image.pixelColor(x, y).alpha() == 255)
                self.assertGreaterEqual(round(drawn[len(drawn) // 2], 1), 3.0)
        for key in ("zotac", "lg", "gateway"):
            with self.subTest(key, letters=True):
                text = (icons.ASSETS / brand.logo_file(key, True)[0]).read_text(encoding="utf-8")
                fills = [QColor(c) for c in re.findall(r'fill="(#[0-9A-Fa-f]{3,6})"', text)]
                dull = [c for c in fills if c.red() <= max(c.green(), c.blue())]
                self.assertTrue(dull)
                for colour in dull:
                    self.assertGreaterEqual(contrast(colour), 4.5, colour.name())

    def test_painted_only_where_it_is_of_one_colour(self):
        """Painted whole, what a logo has inside in another colour (the «IA»
        in Positivo's box) would be gone."""
        box = self._box()
        painted = 0
        for key in brand.LOGOS:
            for dark in (False, True):
                if brand.logo_file(key, dark)[1] is None:
                    continue
                painted += 1
                with self.subTest(key):
                    image = brand.logo_pixmap(key, not dark, box).toImage()
                    solid = {image.pixelColor(x, y).rgb()
                             for x in range(image.width()) for y in range(image.height())
                             if image.pixelColor(x, y).alpha() == 255}
                    self.assertTrue(solid)
                    for channel in (QColor.red, QColor.green, QColor.blue):
                        values = [channel(QColor(colour)) for colour in solid]
                        self.assertLessEqual(max(values) - min(values), 3)
        self.assertTrue(painted)

    def test_the_same_size_on_any_screen(self):
        box = self._box()
        for key in ("gigabyte", "dell", "msi"):
            sizes = [brand.logo_pixmap(key, False, box, scale).deviceIndependentSize()
                     for scale in (1.25, 1.5, 2.0, 3.0)]
            for size in sizes[1:]:
                with self.subTest(key, size=size):
                    self.assertAlmostEqual(size.width(), sizes[0].width(), delta=1)
                    self.assertAlmostEqual(size.height(), sizes[0].height(), delta=1)

    def test_only_a_drawing(self):
        """From outside: no script, link, picture inside nor anything that
        loads another file."""
        files = {f for pair in brand.LOGOS.values() for f in pair if f and f.endswith(".svg")}
        self.assertEqual(files, {p.name for p in icons.ASSETS.glob("logo-*.svg")})
        for name in sorted(files):
            text = (icons.ASSETS / name).read_text(encoding="utf-8")
            with self.subTest(name):
                self.assertNotRegex(text, re.compile(
                    r"<script|<image|<foreignObject|<use|href\s*=|@import|data:|javascript:"
                    r"|\son\w+\s*=|url\((?!#)", re.IGNORECASE))
                # An empty path, which Qt complains of on the terminal, and a
                # folder of whoever drew it, in the editor's own notes.
                self.assertNotRegex(text, r"\sd=\"\"|/home/|[A-Z]:\\")

    def test_each_one_s_origin_is_written_down(self):
        notices = (icons.ASSETS.parents[1] / "db" / "THIRD_PARTY_NOTICES.md").read_text(
            encoding="utf-8")
        for path in icons.ASSETS.glob("logo-*.svg"):
            with self.subTest(path.name):
                self.assertTrue(f"`{path.name}`" in notices, "not in the notices")


if __name__ == "__main__":
    unittest.main()
