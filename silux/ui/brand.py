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

from PySide6.QtCore import QBuffer, QByteArray, QSize, Qt
from PySide6.QtGui import QImageReader, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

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


# Each logo's area, as a share of its box's height squared: the same for
# all, so a nearly square one (Intel's) and a long one (NVIDIA's) weigh
# alike, which filling the box doesn't give. Small enough that neither the
# tallest (Apple's) nor the longest (NVIDIA's, Qualcomm's) meets the box.
AREA = 0.75


def fitted_size(natural: QSize, box: QSize) -> QSize:
    """A logo of `natural` proportions at the same area as every other,
    never out of `box`."""
    ratio = natural.width() / natural.height()
    height = (AREA * box.height() ** 2 / ratio) ** 0.5
    width = ratio * height
    shrink = min(1.0, box.width() / width, box.height() / height)
    return QSize(max(1, round(width * shrink)), max(1, round(height * shrink)))


def logo_pixmap(key: str, dark: bool, box: QSize, scale: float = 2.0) -> QPixmap:
    """`key`'s logo at the area every logo has (`fitted_size`), sharp on
    dense screens. An empty pixmap where it can't be read."""
    try:
        data = (icons.ASSETS / logo_file(key, dark)).read_bytes()
    except OSError:
        return QPixmap()
    buffer = QBuffer()
    buffer.setData(QByteArray(data))
    buffer.open(QBuffer.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer, b"svg")
    natural = reader.size()
    if not natural.isValid() or natural.isEmpty():
        return QPixmap()
    reader.setScaledSize(fitted_size(natural, box) * scale)
    image = reader.read()
    if image.isNull():
        return QPixmap()
    pixmap = QPixmap.fromImage(image)
    pixmap.setDevicePixelRatio(scale)
    return pixmap


class BrandLogo(QLabel):
    """The maker's logo in a box of fixed size, or the section's icon."""

    def __init__(self, section: str, palette: Palette, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._section, self._palette = section, palette
        self.setObjectName("BrandLogo")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        height = int(theme.METRICS.base_pt * 4)
        self.setFixedSize(int(height * 2.6), height)
        self._vendor: Optional[str] = "\0"
        # The key of the logo shown, None for the section's icon (tests).
        self.shown: Optional[str] = None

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


def beside(name_block: QWidget, logo: BrandLogo) -> QWidget:
    """A header's name block, and the logo at its right, centred with it."""
    row_widget = QWidget()
    row = QHBoxLayout(row_widget)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(theme.METRICS.card_gap)
    row.addWidget(name_block, 1)
    row.addWidget(logo, 0, Qt.AlignmentFlag.AlignVCenter)
    return row_widget
