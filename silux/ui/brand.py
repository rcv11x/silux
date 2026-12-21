"""The maker's logo beside a CPU's or a graphics card's name.

One logo per maker (Intel, AMD, NVIDIA, Apple, Qualcomm, Arm), in full
colour, as CPU-Z shows them; CPU-X, GPL-3 and for Linux, shows Intel's and
AMD's the same way. Where a logo doesn't read on a dark background (AMD's
is black), the dark theme takes its light version. A maker without one here
gets the section's own icon. Where each file comes from, and under which
licence, is in `silux/db/THIRD_PARTY_NOTICES.md`.

The files are read as the sidebar's icons are (`icons._leer`, by
QImageReader's SVG plugin): the AppImage doesn't ship QtSvg.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QImageReader, QPainter, QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from .. import sysroot
from . import icons, theme
from .theme import Palette

# Each maker's file for a light background and for a dark one; None where
# the same reads on both.
LOGOS = {
    "intel": ("logo-intel.svg", "logo-intel-dark.svg"),
    "amd": ("logo-amd.svg", "logo-amd-dark.svg"),
    "nvidia": ("logo-nvidia.svg", "logo-nvidia-dark.svg"),
    "apple": ("logo-apple.svg", "logo-apple-dark.svg"),
    "qualcomm": ("logo-qualcomm.svg", None),
    "arm": ("logo-arm.svg", None),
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


def logo_file(key: str, dark: bool) -> str:
    """The file of `key`'s logo for the theme: its light version on a dark
    background, where it has one."""
    light_bg, dark_bg = LOGOS[key]
    return dark_bg if dark and dark_bg else light_bg


# The box's width, in heights: the name starts this far from the margin on
# every page. Wider, a square logo leaves a wide gap before the name;
# narrower, the makers' come out too small.
BOX_WIDTH = 1.8
# The longest of `LOGOS`, in heights: Qualcomm's, and NVIDIA's just under it.
LONGEST = 5.5
# A logo's area, as a share of its box's height squared: the same for every
# maker's, so a short one (Intel's) and a long one weigh alike, which filling
# the box doesn't give. The largest at which the longest still fits.
MAKER_AREA = BOX_WIDTH ** 2 / LONGEST
# A distribution's is an icon, nearly square, and alone on its page: it
# takes the header's whole height (the name and the line under it).
ICON_AREA = 1.0
# Between the box and the name, at least: the longest logo fills its box.
NAME_GAP = 16
# Alpha, of 255, from which a pixel counts as drawn, and the side a logo is
# looked at to find where its drawing starts.
DRAWN_ALPHA = 12
LOOKED_AT = 256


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
    natural = reader.size()
    if not natural.isValid():
        # A format that doesn't say its size before it is read.
        natural = QImageReader(path).read().size()
    if natural.isEmpty():
        return QImage()
    looked_at = natural.scaled(LOOKED_AT, LOOKED_AT, Qt.AspectRatioMode.KeepAspectRatio)
    reader.setScaledSize(looked_at.expandedTo(QSize(1, 1)))
    drawn = drawn_rect(reader.read())
    if drawn.isEmpty():
        return QImage()
    wanted = fitted_size(drawn.size(), box, area) * scale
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


def logo_pixmap(key: str, dark: bool, box: QSize, scale: float = 2.0) -> QPixmap:
    """`key`'s logo at the area every maker's has, sharp on dense screens.
    An empty pixmap where it can't be read."""
    image = _read_logo(str(icons.ASSETS / logo_file(key, dark)), box, MAKER_AREA, scale)
    if image.isNull():
        return QPixmap()
    pixmap = QPixmap.fromImage(image)
    pixmap.setDevicePixelRatio(scale)
    return pixmap


def _luminance(red: float, green: float, blue: float) -> float:
    """WCAG 2.1's relative luminance of a colour given 0 to 1 per channel."""
    def linear(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue)


def _contrast(image: QImage, background: QColor) -> float:
    """How well an icon shows on a background: the contrast ratio between
    the background and the icon's visible pixels, on the average of their
    luminance weighted by how opaque each one is."""
    step = max(1, min(image.width(), image.height()) // 48)
    total = weight = 0.0
    for y in range(0, image.height(), step):
        for x in range(0, image.width(), step):
            pixel = image.pixelColor(x, y)
            alpha = pixel.alphaF()
            if alpha > 0.1:
                total += alpha * _luminance(pixel.redF(), pixel.greenF(), pixel.blueF())
                weight += alpha
    if not weight:
        return 0.0
    ink = total / weight
    paper = _luminance(background.redF(), background.greenF(), background.blueF())
    light, dark = max(ink, paper), min(ink, paper)
    return (light + 0.05) / (dark + 0.05)


# The contrast a logo needs to show (WCAG 2.1's for graphics, 1.4.11).
CONTRAST_FLOOR = 3.0


def distro_pixmap(files, palette: Palette, box: QSize, scale: float = 2.0) -> QPixmap:
    """The distribution's logo from the system's own icon files: the plain
    one, in its colours, while it shows on the page's background; else the
    «-dark» or «-light» variant that shows best; a «-symbolic» one, painted
    in the text's colour as its specification asks, only when nothing else
    shows. An empty pixmap where there is none."""
    background = QColor(palette.bg)
    found = []
    for path in files:
        image = _read_logo(sysroot.path(path), box, ICON_AREA, scale)
        if image.isNull():
            continue
        stem = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        symbolic = stem.endswith("-symbolic")
        if symbolic:
            painter = QPainter(image)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            painter.fillRect(image.rect(), QColor(palette.ink))
            painter.end()
        variant = 2 if symbolic else 1 if stem.endswith(("-dark", "-light")) else 0
        found.append((variant, _contrast(image, background), image))
    if not found:
        return QPixmap()
    # The plain one first, then the variants, then the symbolic one: the
    # first that shows; with none showing, the one that shows best.
    showing = sorted((f for f in found if f[1] >= CONTRAST_FLOOR),
                     key=lambda f: (f[0], -f[1]))
    best = (showing[0] if showing else max(found, key=lambda f: f[1]))[2]
    pixmap = QPixmap.fromImage(best)
    pixmap.setDevicePixelRatio(scale)
    return pixmap


class BrandLogo(QLabel):
    """The maker's logo in a box of fixed size, or the section's icon."""

    def __init__(self, section: str, palette: Palette, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._section, self._palette = section, palette
        self.setObjectName("BrandLogo")
        # On the page's own left margin, whatever the logo's width. The box
        # is as tall as the name and its line, and as wide on every page, so
        # the name at its right starts in the same place with every maker.
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        height = header_height()
        self.setFixedSize(round(height * BOX_WIDTH), height)
        self._vendor: Optional[str] = "\0"
        # The key of the logo shown, None for the section's icon (tests).
        self.shown: Optional[str] = None
        # Nothing to show at all (a distribution without its icon): the
        # header gives it no room.
        self.absent = False

    def set_vendor(self, vendor: Optional[str]) -> None:
        if vendor == self._vendor:
            return
        self._vendor = vendor
        key = maker(vendor)
        dark = self._palette.bg == theme.DARK.bg
        # Sharp on the screen it is on, and never under 2× (a window moved
        # to a denser screen keeps it until the next maker).
        scale = max(2.0, self.devicePixelRatioF())
        pixmap = logo_pixmap(key, dark, self.size(), scale) if key is not None else QPixmap()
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

    def _comfortable(self) -> int:
        """The column's width with nothing but its wrapping text wrapped: a
        line with a button (what permissions would bring) whole."""
        widest = self._narrowest()
        for index in range(self.column.count()):
            item = self.column.itemAt(index)
            widget = item.widget()
            if widget is not None and (widget.isHidden()
                                       or isinstance(widget, QLabel) and widget.wordWrap()):
                continue
            widest = max(widest, item.sizeHint().width())
        return widest

    def _fit_logo(self, width: int) -> None:
        # The logo stays only while the whole column still fits beside it
        # unwrapped: with large letters or a small window it goes before any
        # line or button is squeezed or wrapped.
        shown = not self.logo.absent and width >= self._comfortable() + self._room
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
