"""The maker's logo beside a processor's, a graphics card's, a board's or a
machine's name.

One logo per maker, in full colour, as CPU-Z shows them; CPU-X, GPL-3 and
for Linux, shows Intel's and AMD's the same way. Where a logo doesn't read
on a dark background (AMD's is black), the dark theme takes its light
version. A maker without one here gets the section's own icon. Where each
file comes from, and under which licence, is in
`silux/db/THIRD_PARTY_NOTICES.md`.

The files are read as the sidebar's icons are (`icons._read_svg`, by
QImageReader's SVG plugin): the AppImage doesn't ship QtSvg.
"""

from __future__ import annotations

import os
import re
from typing import Iterator, Optional

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QImageReader, QPainter, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .. import sysroot
from ..model import Board
from . import icons, theme
from .theme import BLACK, WHITE, Palette

# Each maker's file for a light background and for a dark one; None where
# the same reads on both. A logo of a single colour that wouldn't is painted
# white (black, on the light theme) instead of having a second file.
LOGOS = {
    "intel": ("logo-intel.svg", "logo-intel-dark.svg"),
    "amd": ("logo-amd.svg", "logo-amd-dark.svg"),
    "nvidia": ("logo-nvidia.svg", "logo-nvidia-dark.svg"),
    "apple": ("logo-apple.svg", "logo-apple-dark.svg"),
    "qualcomm": ("logo-qualcomm.svg", None),
    "arm": ("logo-arm.svg", None),
    # Boards' and machines'.
    "acer": ("logo-acer.svg", None),
    "asrock": ("logo-asrock.svg", None),
    "asus": ("logo-asus.svg", WHITE),
    "compaq": ("logo-compaq.svg", None),
    "dell": ("logo-dell.svg", None),
    "dynabook": ("logo-dynabook.svg", WHITE),
    "emachines": ("logo-emachines.svg", "logo-emachines-dark.svg"),
    "framework": ("logo-framework.svg", WHITE),
    "fujitsu": ("logo-fujitsu.svg", None),
    "gateway": ("logo-gateway.svg", "logo-gateway-dark.svg"),
    "gigabyte": ("logo-gigabyte.svg", WHITE),
    "honor": ("logo-honor.svg", WHITE),
    "hp": ("logo-hp.svg", WHITE),
    "huawei": ("logo-huawei.svg", WHITE),
    "ibm": ("logo-ibm.svg", None),
    "lenovo": ("logo-lenovo.svg", None),
    "lg": ("logo-lg.svg", "logo-lg-dark.svg"),
    "medion": ("logo-medion.svg", "logo-medion-dark.svg"),
    "microsoft": ("logo-microsoft.svg", None),
    "msi": ("logo-msi.svg", WHITE),
    "nec": ("logo-nec.svg", WHITE),
    "packardbell": ("logo-packardbell.svg", "logo-packardbell-dark.svg"),
    "positivo": ("logo-positivo.svg", "logo-positivo-dark.svg"),
    "razer": (BLACK, "logo-razer.svg"),
    "samsung": ("logo-samsung.svg", WHITE),
    "sharp": ("logo-sharp.svg", None),
    "sony": ("logo-sony.svg", WHITE),
    "supermicro": ("logo-supermicro.svg", None),
    "system76": ("logo-system76.svg", "logo-system76-dark.svg"),
    "toshiba": ("logo-toshiba.svg", None),
    "tuxedo": ("logo-tuxedo.svg", "logo-tuxedo-dark.svg"),
    "valve": ("logo-valve.svg", None),
    "xiaomi": ("logo-xiaomi.svg", None),
    "zotac": ("logo-zotac.svg", "logo-zotac-dark.svg"),
}

# A maker's name as the kernel, CPUID or pci.ids write it, by its logo.
MAKERS = {
    "intel": "intel", "genuineintel": "intel",
    "amd": "amd", "authenticamd": "amd", "advanced micro devices": "amd", "ati": "amd",
    "nvidia": "nvidia",
    "apple": "apple",
    "qualcomm": "qualcomm",
    "arm": "arm", "arm limited": "arm",
}


def maker(vendor: Optional[str]) -> Optional[str]:
    """«amd» for «AMD», «AuthenticAMD» or «Advanced Micro Devices, Inc.»;
    None for a maker without a logo here."""
    if not vendor:
        return None
    name = vendor.strip().lower().rstrip(".").removesuffix(", inc").removesuffix(" inc")
    return MAKERS.get(name) or next((logo for key, logo in MAKERS.items()
                                     if name.startswith(key + " ")), None)


# A machine's or a board's maker as its firmware writes it in the DMI, by its
# logo: in lower case, only its words, without the legal form at the end
# (`_plain`). From what the kernel's drivers compare the DMI's vendors with
# (Linux v7.3: drivers/, sound/ and arch/x86) and, those marked, from a
# machine Silux has read. Compared whole: a name that only starts like
# another's is another company («Hewlett Packard Enterprise», «Micro
# Electronics»).
#
# Left out, as their name doesn't say who made it: «Google», which other
# makers' Chromebooks declare too, HP's and Samsung's among them (iwlwifi's
# fw/regulatory.c), and «FUJITSU SIEMENS», a brand of its own.
BOARD_MAKERS = {
    "gigabyte technology": "gigabyte", "gigabyte": "gigabyte",
    "asustek computer": "asus", "asus": "asus",
    "asrock": "asrock",
    "micro star international": "msi", "micro star": "msi", "msi": "msi",
    # Misspelt so on some boards (ahci.c), and shortened, «MICRO-STAR INT'L
    # CO.,LTD.» (msi-laptop.c).
    "micro star interantional": "msi", "micro star int": "msi", "micro star int l": "msi",
    "supermicro": "supermicro",
    "intel": "intel", "intel r client systems": "intel",
    "dell": "dell", "dell computer": "dell",
    "hp": "hp", "hewlett packard": "hp",
    "lenovo": "lenovo",
    "acer": "acer",
    "apple": "apple", "apple computer": "apple",
    "framework": "framework",
    "valve": "valve",
    "microsoft": "microsoft",
    "samsung electronics": "samsung",
    "lg electronics": "lg",
    "sony": "sony",
    "system76": "system76",
    "tuxedo": "tuxedo",
    "toshiba": "toshiba",
    "dynabook": "dynabook",
    "fujitsu": "fujitsu", "fujitsu client computing": "fujitsu",
    "huawei": "huawei",
    "honor": "honor",
    "xiaomi": "xiaomi",
    "razer": "razer",
    "medion": "medion",
    "ibm": "ibm",
    "nec": "nec",
    "sharp": "sharp",
    "packard bell": "packardbell",
    "gateway": "gateway",
    "emachines": "emachines",
    "compaq": "compaq",
    "zotac": "zotac",
    "positivo tecnologia": "positivo",
    "positivo": "positivo", "positivo informatica": "positivo",   # read
}
# A maker whose logo has no free licence, and so no file here, by the one its
# own system installs: painted from there, as a distribution's is, and copied
# nowhere. Raspberry Pi OS's is in `rpd-common`. On another system, or
# without its desktop, the section's icon.
SYSTEM_LOGOS = {
    "raspberry pi foundation": "/usr/share/raspberrypi-artwork/raspberry-pi-logo.svg",
    "raspberry pi": "/usr/share/raspberrypi-artwork/raspberry-pi-logo.svg",
}
# Makers' names others write too, by what the machine or its board must be
# called to be theirs. «Intel Corporation» is what a tablet's or a nameless
# board's firmware is left with («VALLEYVIEW C0 PLATFORM» in hci_bcm.c, a
# Chinese «INTEL H81»), and «Microsoft Corporation», a Hyper-V machine's.
ONLY_WHEN_NAMED = {
    "intel": re.compile(r"\bNUC", re.IGNORECASE),
    "microsoft": re.compile(r"\bSurface\b", re.IGNORECASE),
}
# How a DMI field starts in a virtual machine (`dmi_vendor_table` in systemd
# 258's src/basic/virt.c). The processor's «hypervisor» bit is x86's alone:
# an ARM guest has none, and on a Mac its maker says «Apple Inc.».
HYPERVISORS = ("KVM", "OpenStack", "KubeVirt", "Amazon EC2", "QEMU", "VMware", "VMW",
               "innotek GmbH", "VirtualBox", "Oracle Corporation", "Xen", "Bochs",
               "Parallels", "BHYVE", "Hyper-V", "Apple Virtualization",
               "Google Compute Engine")
_LEGAL_WORDS = frozenset(("inc", "co", "ltd", "corp", "corporation", "company", "limited",
                          "llc", "gmbh", "ag", "sa"))


def _plain(vendor: str) -> str:
    """«ASUSTeK COMPUTER INC.» → «asustek computer»."""
    words = re.findall(r"[a-z0-9]+", vendor.lower())
    while len(words) > 1 and words[-1] in _LEGAL_WORDS:
        words.pop()
    return " ".join(words)


def _is_a_guest(board: Board) -> bool:
    """Whether the DMI names a hypervisor, in the fields systemd looks at."""
    return any(value.startswith(HYPERVISORS) for value in (
        board.system_name, board.system_vendor, board.vendor, board.bios_vendor,
        board.system_version) if value)


def board_maker(board: Board) -> Optional[str]:
    """The logo of who made the machine or the board that `board` names;
    None where that isn't sure."""
    if _is_a_guest(board):
        return None
    plain = _plain(board.named_vendor or "")
    if plain in ONLY_WHEN_NAMED and not any(
            ONLY_WHEN_NAMED[plain].search(name)
            for name in (board.system_name, board.system_family, board.name) if name):
        return None
    return BOARD_MAKERS.get(plain)


def system_logo(board: Board) -> Optional[str]:
    """The file this system has of the logo of `board`'s maker
    (`SYSTEM_LOGOS`); None where it hasn't."""
    path = None if _is_a_guest(board) else SYSTEM_LOGOS.get(_plain(board.named_vendor or ""))
    return path if path and os.path.isfile(sysroot.path(path)) else None


def logo_file(key: str, dark: bool) -> tuple[str, Optional[str]]:
    """The file of `key`'s logo for the theme, and the colour to paint it in
    where the theme takes the other's in one colour."""
    light_bg, dark_bg = LOGOS[key]
    if dark:
        return (light_bg, dark_bg) if dark_bg in (None, WHITE) else (dark_bg, None)
    return (dark_bg, light_bg) if light_bg == BLACK else (light_bg, None)


# The box's width, in heights: the name starts this far from the margin on
# every page. Wider, a square logo leaves a wide gap before the name;
# narrower, the makers' come out too small.
BOX_WIDTH = 1.8
# The longest of a processor's or a card's makers, in heights: Qualcomm's,
# and NVIDIA's just under it. A board maker's longer one (Gigabyte's, 8) is
# as wide as the box, and lower: thin letters in one line weigh less for it
# than every other logo would by shrinking to its area.
LONGEST = 5.5
# A logo's area, as a share of its box's height squared: the same for every
# maker's, so a short one (Intel's) and a long one weigh alike, which filling
# the box doesn't give. The largest at which the longest still fits.
MAKER_AREA = BOX_WIDTH ** 2 / LONGEST
# Arm's three thick letters fill more of their area than any other's
# drawing, and looked larger at the same one: its share of `MAKER_AREA`.
LIGHTER = {"arm": 0.82}
# A distribution's is an icon, nearly square, and alone on its page: it
# takes the header's whole height (the name and the line under it), up to
# one this much wider than tall (CachyOS's is 1.36). A wordmark, less.
ICON_AREA = 1.4
# Between the box and the name, at least: the longest logo fills its box.
NAME_GAP = 16
# Alpha, of 255, from which a pixel counts as drawn, and the side a logo is
# looked at to find where its drawing starts.
DRAWN_ALPHA = 12
LOOKED_AT = 256
# How much larger than its own pixels a picture (not a vector file) goes.
ENLARGED_AT_MOST = 1.5


def _header_metrics() -> tuple[QFontMetrics, QFontMetrics]:
    """A header's name and the line under it, as the style sheet sets them."""
    m = theme.METRICS
    name, line = QFont(), QFont()
    name.setPixelSize(m.headline_px)
    name.setWeight(QFont.Weight.DemiBold)
    line.setPixelSize(m.small_pt + 3)
    return QFontMetrics(name), QFontMetrics(line)


def header_height() -> int:
    """A header's name and the line under it, each on one line, and the
    room between them: the height a square logo beside them takes."""
    name, line = _header_metrics()
    # A card's body puts this between its widgets (`widgets.Card`).
    gap = max(4, theme.METRICS.card_gap - 2)
    return name.height() + gap + line.height()


def logo_drop() -> int:
    """How far below the header's top the logo's box goes, for its middle to
    be that of the letters: a name has more clear room above its capitals
    than its line has under its letters, and a logo centred on the labels
    looked high."""
    name, line = _header_metrics()
    return max(0, round((name.ascent() - name.capHeight() - line.descent()) / 2))


def fitted_size(natural: QSize, box: QSize, area: float) -> QSize:
    """A logo of `natural` proportions at `area` (`MAKER_AREA`, `ICON_AREA`),
    never out of `box`."""
    ratio = natural.width() / natural.height()
    height = (area * box.height() ** 2 / ratio) ** 0.5
    width = ratio * height
    shrink = min(1.0, box.width() / width, box.height() / height)
    return QSize(max(1, round(width * shrink)), max(1, round(height * shrink)))


def drawn_rect(image: QImage) -> QRect:
    """Where `image` has something drawn, without the clear margin around it;
    empty where nothing is."""
    alpha = image.convertToFormat(QImage.Format.Format_Alpha8)
    width, stride = alpha.width(), alpha.bytesPerLine()
    pixels = bytes(alpha.constBits())
    faint = bytes(0 if value <= DRAWN_ALPHA else 1 for value in range(256))
    left, right, rows = width, -1, []
    for y in range(alpha.height()):
        row = pixels[y * stride:y * stride + width].translate(faint)
        first = row.find(1)
        if first >= 0:
            rows.append(y)
            left, right = min(left, first), max(right, row.rfind(1))
    if not rows:
        return QRect()
    return QRect(left, rows[0], right - left + 1, rows[-1] - rows[0] + 1)


def _read_logo(path: str, box: QSize, area: float, scale: float) -> QImage:
    """An image file's drawing at `area`, never out of `box`, `scale` times
    denser. Its clear margin is left out before it is measured: CachyOS's
    icon has a quarter of its height clear, and came out smaller than
    Fedora's. A null image where it can't be read or nothing is drawn."""
    reader = QImageReader(path)
    # Asked before reading: afterwards Qt gives an empty name.
    vector = bytes(reader.format().data()).startswith(b"svg")
    natural = reader.size()
    if not natural.isValid():
        # A format that doesn't say its size before it is read.
        natural = QImageReader(path).read().size()
    if natural.isEmpty():
        return QImage()
    looked_at = natural.scaled(LOOKED_AT, LOOKED_AT, Qt.AspectRatioMode.KeepAspectRatio)
    reader.setScaledSize(looked_at.expandedTo(QSize(1, 1)))
    looked = reader.read()
    # A damaged file can say its size and still not be read.
    drawn = drawn_rect(looked) if not looked.isNull() else QRect()
    if drawn.isEmpty():
        return QImage()
    fitted = fitted_size(drawn.size(), box, area)
    if not vector:
        # A small picture stays small rather than blurred.
        most = drawn.height() * natural.height() / looked_at.height() * ENLARGED_AT_MOST
        if fitted.height() > most:
            fitted = fitted.scaled(fitted.width(), max(1, round(most)),
                                   Qt.AspectRatioMode.KeepAspectRatio)
    wanted = fitted * scale
    # The whole file as large as leaves its drawing at the size wanted, and
    # the drawing cut out of it: a vector file is drawn sharp at that size.
    across, down = wanted.width() / drawn.width(), wanted.height() / drawn.height()
    reader = QImageReader(path)
    reader.setScaledSize(QSize(max(1, round(looked_at.width() * across)),
                               max(1, round(looked_at.height() * down))))
    image = reader.read()
    if image.isNull():
        return image
    corner = QPoint(round(drawn.x() * across), round(drawn.y() * down))
    return image.convertToFormat(QImage.Format.Format_ARGB32).copy(QRect(corner, wanted))


def _paint(image: QImage, colour: str) -> None:
    """All that is drawn in `image`, in one colour."""
    painter = QPainter(image)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(image.rect(), QColor(colour))
    painter.end()


def logo_pixmap(key: str, dark: bool, box: QSize, scale: float = 2.0) -> QPixmap:
    """`key`'s logo at the area every maker's has (`LIGHTER` apart), sharp
    on dense screens. An empty pixmap where it can't be read."""
    file, colour = logo_file(key, dark)
    image = _read_logo(str(icons.ASSETS / file), box,
                       MAKER_AREA * LIGHTER.get(key, 1.0), scale)
    if image.isNull():
        return QPixmap()
    if colour is not None:
        _paint(image, colour)
    pixmap = QPixmap.fromImage(image)
    pixmap.setDevicePixelRatio(scale)
    return pixmap


def _luminance(red: float, green: float, blue: float) -> float:
    """WCAG 2.1's relative luminance of a colour given 0 to 1 per channel."""
    def linear(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue)


# The contrast from which a part of a logo is told from the page under it:
# white on the light theme's grey is 1.1, and Fedora's blue on it, 2.
TOLD_APART = 1.5
# A logo shows when this much of its width and of its height has something
# told apart. Not its average contrast: Linux Mint's, green in a white ring,
# shows well on a light page at 1.4, and Bazzite's with white letters, at
# 1.5, loses its name.
SHOWS_FROM = 0.6
# And when no more than this much of its drawing is lost (`lost_share`):
# Void's black name across its green ring is 0.29 of it on the dark theme,
# and the strokes Kali's white dragon has outside its disc, 0.12.
LOST_UP_TO = 0.2
# A lost part that spans this much of the drawing both ways is its frame,
# while it is no more than this much of it: a black penguin with a white
# belly is no frame round a belly. Linux Mint's ring is 0.29.
FRAME_SPANS = 0.9
FRAME_UP_TO = 0.4

# Each point of a logo's drawing, in steps, with whether it is told apart.
Ink = dict[tuple[int, int], bool]


def _ink(image: QImage, background: QColor) -> Ink:
    """A logo's drawing in steps, each point with whether it is told apart
    from the background."""
    paper = _luminance(background.redF(), background.greenF(), background.blueF())
    step = max(1, min(image.width(), image.height()) // 48)
    points = {}
    for row, y in enumerate(range(0, image.height(), step)):
        for column, x in enumerate(range(0, image.width(), step)):
            pixel = image.pixelColor(x, y)
            if pixel.alphaF() < 0.5:
                continue
            ink = _luminance(pixel.redF(), pixel.greenF(), pixel.blueF())
            points[column, row] = ((max(ink, paper) + 0.05) / (min(ink, paper) + 0.05)
                                   >= TOLD_APART)
    return points


def shown_share(image: QImage, background: QColor) -> float:
    """How much of a logo is seen on a background, 0 to 1: of its columns
    and of its rows, those with a part told apart, whichever is less."""
    return _shown(_ink(image, background))


def _shown(ink: Ink) -> float:
    if not ink:
        return 0.0
    return min(len({point[axis] for point, told in ink.items() if told})
               / len({point[axis] for point in ink}) for axis in (0, 1))


def lost_share(image: QImage, background: QColor) -> float:
    """How much of a logo's drawing merges with the background, 0 to 1. A
    part inside the rest reads as a hole in it (Fedora's white «f» on the
    light theme), and one all around it as its frame (the white ring of
    Linux Mint's): neither is lost."""
    return _lost(_ink(image, background))


def _lost(ink: Ink) -> float:
    if not ink:
        return 0.0
    spans = [max(p[axis] for p in ink) - min(p[axis] for p in ink) + 1 for axis in (0, 1)]
    left = {point for point, told in ink.items() if not told}
    lost = 0
    while left:
        part, reached, outside = [], [left.pop()], False
        while reached:
            x, y = reached.pop()
            part.append((x, y))
            for beside in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                outside = outside or beside not in ink
                if beside in left:
                    left.remove(beside)
                    reached.append(beside)
        frame = len(part) <= len(ink) * FRAME_UP_TO and all(
            max(p[axis] for p in part) - min(p[axis] for p in part) + 1
            >= spans[axis] * FRAME_SPANS for axis in (0, 1))
        if outside and not frame:
            lost += len(part)
    return lost / len(ink)


def shows(image: QImage, background: QColor) -> bool:
    """Whether a logo is recognised on a background."""
    ink = _ink(image, background)
    return _shown(ink) >= SHOWS_FROM and _lost(ink) <= LOST_UP_TO


def _on_a_plate(path: str, palette: Palette, box: QSize, scale: float) -> QImage:
    """A logo that would be lost on the page (a white one on the light
    theme, black letters on the dark one), in its own colours on a plate of
    the other theme's background."""
    margin = round(box.height() * PLATE_MARGIN)
    logo = _read_logo(path, box - QSize(2 * margin, 2 * margin), ICON_AREA, scale)
    if logo.isNull():
        return logo
    edge = round(margin * scale)
    plate = QImage(logo.width() + 2 * edge, logo.height() + 2 * edge,
                   QImage.Format.Format_ARGB32)
    plate.fill(0)
    painter = QPainter(plate)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    other = theme.LIGHT if palette.bg == theme.DARK.bg else theme.DARK
    painter.setBrush(QColor(other.bg))
    painter.drawRoundedRect(plate.rect(), edge, edge)
    painter.drawImage(edge, edge, logo)
    painter.end()
    return plate


# Between a plate's edge and the logo on it, as a share of the box's height.
PLATE_MARGIN = 0.13


def distro_pixmap(files, palette: Palette, box: QSize, scale: float = 2.0,
                  area: float = ICON_AREA) -> QPixmap:
    """The distribution's logo from the system's own icon files: the plain
    one, in its colours, while it shows on the page's background; else the
    «-dark» or «-light» variant that does; then a «-symbolic» one, painted
    in the text's colour as its specification asks; and where nothing
    shows, the plain one on a plate. An empty pixmap where there is none."""
    background = QColor(palette.bg)
    found = []
    for path in files:
        image = _read_logo(sysroot.path(path), box, area, scale)
        if image.isNull():
            continue
        stem = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        symbolic = stem.endswith("-symbolic")
        if symbolic:
            _paint(image, palette.ink)
        variant = 2 if symbolic else 1 if stem.endswith(("-dark", "-light")) else 0
        ink = _ink(image, background)
        found.append((variant, _shown(ink), _lost(ink), image, path))
    if not found:
        return QPixmap()
    # The plain one first, then the variants, then the symbolic one.
    found.sort(key=lambda f: (f[0], -f[1]))
    best = next((image for _variant, shown, lost, image, _path in found
                 if shown >= SHOWS_FROM and lost <= LOST_UP_TO), None)
    if best is None:
        best = _on_a_plate(sysroot.path(found[0][-1]), palette, box, scale)
    pixmap = QPixmap.fromImage(best)
    pixmap.setDevicePixelRatio(scale)
    return pixmap


class BrandLogo(QLabel):
    """The maker's logo in a box of fixed size, or the section's icon."""

    def __init__(self, section: str, palette: Palette, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._section, self._palette = section, palette
        self.setObjectName("BrandLogo")
        # The box is as tall as the name and its line, and as wide on every
        # page, so the name at its right starts in the same place with every
        # maker. The logo is against the box's right side: the same gap
        # before the name with a narrow one (Apple's) as with a wide one.
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        height = header_height()
        self.setFixedSize(round(height * BOX_WIDTH), height)
        # What is shown, not to draw it again with every reading: a maker and
        # its logo, or a distribution's files.
        self._vendor: Optional[tuple] = None
        # The key of the logo shown, None for the section's icon (tests).
        self.shown: Optional[str] = None
        # Nothing to show at all (a distribution without its icon): the
        # header gives it no room.
        self.absent = False

    def set_vendor(self, vendor: Optional[str]) -> None:
        self._show(vendor, maker(vendor))

    def set_board(self, board: Optional[Board]) -> None:
        """The logo of who made the machine or board `board` names; None for
        the section's icon."""
        if board is None:
            self._show(None, None)
        else:
            self._show(board.named_vendor, board_maker(board) or system_logo(board))

    def _show(self, vendor: Optional[str], key: Optional[str]) -> None:
        """`key`, one of `LOGOS`, or the path of the system's file."""
        if (vendor, key) == self._vendor:
            return
        self._vendor = (vendor, key)
        dark = self._palette.bg == theme.DARK.bg
        # Sharp on the screen it is on, and never under 2× (a window moved
        # to a denser screen keeps it until the next maker).
        scale = max(2.0, self.devicePixelRatioF())
        if key is None:
            pixmap = QPixmap()
        elif key in LOGOS:
            pixmap = logo_pixmap(key, dark, self.size(), scale)
        else:
            pixmap = distro_pixmap((key,), self._palette, self.size(), scale, MAKER_AREA)
        if pixmap.isNull():
            key = None
            pixmap = icons.nav_pixmap(self._section, self._palette.muted,
                                      self.height() - 8) or QPixmap()
        self.shown = key
        self.setPixmap(pixmap)
        self.setToolTip(vendor or "")

    def set_distribution(self, files) -> None:
        """The distribution's logo from the system's icon files, or nothing
        where it has none: no section icon stands in for a distribution."""
        files = tuple(files)
        if files == self._vendor:
            return
        self._vendor = files
        scale = max(2.0, self.devicePixelRatioF())
        # At the area every maker's logo has: a square icon or a wordmark.
        pixmap = distro_pixmap(files, self._palette, self.size(), scale)
        self.shown = "distribution" if not pixmap.isNull() else None
        self.absent = pixmap.isNull()
        self.setPixmap(pixmap)
        self.setToolTip("")
        if isinstance(self.parentWidget(), LogoHeader):
            self.parentWidget().refit()


class LogoHeader(QWidget):
    """A page header with the maker's logo at its left: everything the
    header says goes in `column`, which starts where the name does, so the
    lines under the name (its line, what permissions would bring) line up
    with it. A window too narrow for both lets the logo go: the name and
    what it says come first."""

    def __init__(self, logo: BrandLogo, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.logo = logo
        # One plain column, its left margin the logo's room, and the logo laid
        # in that room by hand: a row holding the column didn't pass on the
        # height a wrapped button asks for, and cut it.
        self.column = QVBoxLayout(self)
        logo.setParent(self)
        logo.move(0, logo_drop())
        self._room = logo.width() + max(NAME_GAP, theme.METRICS.card_gap)
        self._show_logo(True)

    def _show_logo(self, shown: bool) -> None:
        self.logo.setVisible(shown)
        self.column.setContentsMargins(self._room if shown else 0, 0, 0, 0)
        # Laid by hand, the logo isn't counted in the column's height: a
        # header of one short line would cut its bottom.
        self.setMinimumHeight(self.logo.y() + self.logo.height() if shown else 0)
        # Another width for the column is another height for what wraps in
        # it: the card above asks again.
        self.updateGeometry()

    def _narrowest(self) -> int:
        # The column's least width, without the logo's room.
        margins = self.column.contentsMargins()
        return self.column.minimumSize().width() - margins.left() - margins.right()

    def _has_room(self, width: int) -> bool:
        """Whether the logo fits in a header this wide: nothing pushed out
        beside it, and neither the name nor the line under it broken into
        three lines or more: two are as tall as the logo. So it shows from
        one width up, and never goes and comes back as the window grows.

        The permissions' line may break too: asked whole, it took the logo
        away at the usual windows, 900 to 1280 px wide."""
        beside = width - self._room
        if beside < self._narrowest():
            return False
        for text, room in self._lines(beside):
            if not isinstance(text, QLabel) or not text.wordWrap() or text.isHidden():
                continue
            # A width nothing breaks at gives one line's height, as the label
            # counts it.
            if text.heightForWidth(max(1, room)) > 2 * text.heightForWidth(1 << 20):
                return False
        return True

    def _lines(self, width: int) -> Iterator[tuple[QWidget, int]]:
        """Each line of a header `width` px wide and the room it gets. Home's
        name shares its line with a button, and gets what that leaves."""
        for index in range(self.column.count()):
            item = self.column.itemAt(index)
            if (widget := item.widget()) is not None:
                yield widget, width
            elif isinstance(row := item.layout(), QHBoxLayout):
                widgets = [row.itemAt(i).widget() for i in range(row.count())]
                widgets = [w for w in widgets if w is not None and not w.isHidden()]
                # As the row lays them: a button takes what it asks for, not
                # its least, and the name what is left.
                taken = {w: w.sizeHint().width() for w in widgets}
                for widget in widgets:
                    others = sum(taken.values()) - taken[widget]
                    yield widget, width - others - row.spacing() * (len(widgets) - 1)

    def _fit_logo(self, width: int) -> None:
        shown = not self.logo.absent and self._has_room(width)
        if self.logo.isVisibleTo(self) != shown:
            self._show_logo(shown)

    def refit(self) -> None:
        """Look again at whether the logo has room, its picture changed."""
        self._fit_logo(self.width())

    def event(self, event) -> bool:  # noqa: D102
        # What the column holds changes after it is built (the permissions'
        # line comes with the first reading): it is looked at again then.
        if event.type() == QEvent.Type.LayoutRequest:
            self._fit_logo(self.width())
        return super().event(event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit_logo(event.size().width())

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        # As narrow as the column alone: the logo goes before anything is cut.
        hint = super().minimumSizeHint()
        return QSize(self._narrowest(), hint.height())
