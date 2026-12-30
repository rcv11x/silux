"""Los iconos de la barra lateral y la marca del programa.

Un icono de trazo por sección, todos del mismo grosor y dibujados en la misma
caja de 20 unidades: trece nombres seguidos se leen, no se reconocen, y un
icono delante de cada uno deja encontrar la sección sin leer la lista.

Van escritos aquí como trazados SVG y se pintan con el color del tema, en vez
de viajar como trece archivos por color. Se leen con `QImageReader`, que usa
el complemento `qsvg` de `imageformats`, y así no hace falta el módulo
`QtSvg`, que no se empaqueta (`tools/build_appimage.py`, `QT_MODULES`). El
empaquetador se para si ese complemento no entra en el AppImage.
"""

from __future__ import annotations

import functools
import pathlib
import re
from typing import Optional

from PySide6.QtCore import QBuffer, QByteArray, QPointF, QRectF, QSize
from PySide6.QtGui import QIcon, QImage, QImageReader, QPainter, QPixmap

ASSETS = pathlib.Path(__file__).parent / "assets"
# The colours Home's circuit is drawn in, in its file: they are changed for
# the theme's grey and its accent (`circuit`).
DRAWN_GREY, DRAWN_ACCENT = "#8792A2", "#F2994A"

# Cada uno en una caja de 20 × 20, con trazo de 1,5 y extremos redondos. La
# clave es la de la sección (`SECTIONS` en `ui/app.py`).
NAV = {
    "nav.home": '<path d="M3 9.5 L10 3.5 L17 9.5 V16.5 H12.5 V12 H7.5 V16.5 H3 Z"/>',
    "nav.cpu": ('<rect x="5.5" y="5.5" width="9" height="9" rx="1.5"/>'
                '<path d="M8 2.5V5 M12 2.5V5 M8 15V17.5 M12 15V17.5 '
                'M2.5 8H5 M2.5 12H5 M15 8H17.5 M15 12H17.5"/>'),
    "nav.caches": ('<path d="M10 3 L17 6.5 L10 10 L3 6.5 Z M3 10 L10 13.5 L17 10 '
                   'M3 13.5 L10 17 L17 13.5"/>'),
    "nav.board": ('<rect x="3" y="3" width="14" height="14" rx="2"/>'
                  '<rect x="6" y="6" width="4.5" height="4.5"/>'
                  '<path d="M13 6.5H14.5 M13 9.5H14.5 M6 13.5H14"/>'),
    "nav.memory": ('<rect x="2.5" y="6" width="15" height="7" rx="1"/>'
                   '<path d="M5.5 13V15.5 M8.5 13V15.5 M11.5 13V15.5 M14.5 13V15.5 '
                   'M6 8.5V10.5 M10 8.5V10.5 M14 8.5V10.5"/>'),
    "nav.graphics": ('<rect x="2.5" y="4" width="15" height="9.5" rx="1.5"/>'
                     '<path d="M7 16.5H13 M10 13.5V16.5"/>'),
    "nav.storage": ('<ellipse cx="10" cy="5.5" rx="6" ry="2.5"/>'
                    '<path d="M4 5.5V14.5 C4 16 7 17 10 17 C13 17 16 16 16 14.5 V5.5 '
                    'M4 10 C4 11.5 7 12.5 10 12.5 C13 12.5 16 11.5 16 10"/>'),
    "nav.network": ('<circle cx="10" cy="10" r="7"/>'
                    '<path d="M3 10H17 M10 3 C7 5.5 7 14.5 10 17 M10 3 C13 5.5 13 14.5 10 17"/>'),
    # Un conector USB visto de frente: lo que se enchufa.
    "nav.devices": ('<path d="M10 2.5 V12 M7 5.5 L10 2.5 L13 5.5"/>'
                    '<rect x="6.5" y="12" width="7" height="5.5" rx="1"/>'
                    '<path d="M8.6 14.5H8.7 M11.3 14.5H11.4"/>'),
    "nav.battery": ('<rect x="2.5" y="6.5" width="13" height="7" rx="1.5"/>'
                    '<path d="M17.5 9V11 M5 9V11 M7.5 9V11"/>'),
    "nav.system": ('<rect x="2.5" y="4" width="15" height="12" rx="2"/>'
                   '<path d="M6 8.5 L8.5 10.5 L6 12.5 M10.5 12.5H14"/>'),
    "nav.benchmark": ('<path d="M3.5 14 A7 7 0 1 1 16.5 14 M10 13 L13.5 8"/>'
                      '<circle cx="10" cy="13" r="0.9"/>'),
    "nav.sensors": '<path d="M2.5 10H6 L8 5 L11.5 15 L13.5 10 H17.5"/>',
    "nav.settings": ('<path d="M3 6H10.5 M15.5 6H17 M3 14H4.5 M9.5 14H17"/>'
                     '<circle cx="13" cy="6" r="2.2"/><circle cx="7" cy="14" r="2.2"/>'),
    "nav.about": ('<circle cx="10" cy="10" r="7"/><path d="M10 9V14"/>'
                  '<circle cx="10" cy="6.3" r="0.9"/>'),
}


# The button that folds the sidebar: a window with its side column, and an
# arrow towards where the column goes.
SIDEBAR = {
    "fold": ('<rect x="2.5" y="3.5" width="15" height="13" rx="2"/>'
             '<path d="M7.5 3.5V16.5 M13.5 7.5 L11 10 L13.5 12.5"/>'),
    "unfold": ('<rect x="2.5" y="3.5" width="15" height="13" rx="2"/>'
               '<path d="M7.5 3.5V16.5 M11 7.5 L13.5 10 L11 12.5"/>'),
}


def _read_svg(svg: bytes, side: int, scale: float = 2.0) -> QPixmap:
    """An SVG painted at `side` pixels, sharp on a dense screen too."""
    buffer = QBuffer()
    buffer.setData(QByteArray(svg))
    buffer.open(QBuffer.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer, b"svg")
    real = max(1, round(side * scale))
    reader.setScaledSize(QSize(real, real))
    image = reader.read()
    if image.isNull():
        # Without the SVG plugin there is no icon, and that can't take the
        # window down: its gap stays.
        image = QImage(real, real, QImage.Format.Format_ARGB32)
        image.fill(0)
    pixmap = QPixmap.fromImage(image)
    pixmap.setDevicePixelRatio(scale)
    return pixmap


def _stroked(body: str, color: str, side: int, scale: float = 2.0) -> QPixmap:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="none" '
           f'color="{color}" stroke="{color}" stroke-width="1.5" stroke-linecap="round" '
           f'stroke-linejoin="round">{body}</svg>')
    return _read_svg(svg.encode(), side, scale)


def nav_icon(section: str, color: str, open_color: str, side: int) -> QIcon:
    """A section's icon: in `color`, and in `open_color` when it's the one
    open. Empty if the section has none drawn."""
    body = NAV.get(section)
    icon = QIcon()
    if body is None:
        return icon
    icon.addPixmap(_stroked(body, color, side), QIcon.Mode.Normal)
    icon.addPixmap(_stroked(body, open_color, side), QIcon.Mode.Selected)
    return icon


# The sidebar's foot: where people who use Silux talk, and the report to send;
# and closing what goes over the window, in the same strokes.
FOOT = {
    "close": '<path d="M5.5 5.5 L14.5 14.5 M14.5 5.5 L5.5 14.5"/>',
    # A cup with its handle, and steam over it.
    "coffee": ('<path d="M4 8.5 H13.5 V12.5 A3.5 3.5 0 0 1 10 16 H7.5 A3.5 3.5 0 0 1 4 12.5 Z"/>'
               '<path d="M13.5 9.5 H14.5 A2 2 0 0 1 14.5 13.5 H13.5"/>'
               '<path d="M7 3.5 V6 M10.5 3.5 V6"/>'),
    "report": ('<rect x="3" y="5" width="14" height="10" rx="1.5"/>'
               '<path d="M3.5 5.5 L10 10.5 L16.5 5.5"/>'),
}


# A flash memory chip, its legs on two sides (a processor has them on four).
# Nothing publishes whether a drive is a stick, a box or a card
# (`providers/storage.py`), so no drawing says it.
_FLASH = ('<rect x="4.75" y="2.75" width="10.5" height="14.5" rx="1"/>'
          '<path d="M2 5.75H4 M2 10H4 M2 14.25H4 M16 5.75H18 M16 10H18 M16 14.25H18"/>')

# What kind a thing is, where that tells rows apart at a glance (the author's
# list for the 23rd): a drive's, a network interface's, a device's. In the
# bar's own strokes and one colour: these are kinds, not brands.
KINDS = {
    # The same chip, and a bolt for the faster way it talks: solid, as a
    # stroke was lost at this size.
    "drive.nvme": (_FLASH + '<path fill="currentColor" stroke="none" '
                            'd="M11 5 H13 L11 9 H13 V10 L9 15 H8 L9 11 H7 V10 Z"/>'),
    "drive.ssd": _FLASH,
    # A spinning disk: its platter and the arm over it.
    "drive.hdd": ('<rect x="3" y="3" width="14" height="14" rx="2"/>'
                  '<circle cx="10" cy="9.5" r="4"/><path d="M10 9.5H10.01 M13.5 15 L11 11"/>'),
    # An RJ45 socket.
    "net.ethernet": ('<path d="M4 5.5H16V13.5H13V16H7V13.5H4Z"/>'
                     '<path d="M7.5 8.5V10.5 M10 8.5V10.5 M12.5 8.5V10.5"/>'),
    # A wired card whose socket isn't known: one machine and the ones it reaches.
    "net.wired": ('<rect x="7.25" y="3" width="5.5" height="4.5" rx="1"/>'
                  '<rect x="2.75" y="12.5" width="5.5" height="4.5" rx="1"/>'
                  '<rect x="11.75" y="12.5" width="5.5" height="4.5" rx="1"/>'
                  '<path d="M10 7.5V10 M5.5 12.5V10H14.5V12.5"/>'),
    "net.wifi": ('<path d="M2.5 8 A11 11 0 0 1 17.5 8 M5 11 A7.5 7.5 0 0 1 15 11 '
                 'M7.5 14 A3.5 3.5 0 0 1 12.5 14"/><path d="M10 16.5H10.01"/>'),
    "dev.usb": ('<circle cx="10" cy="16" r="1.5"/>'
                '<path d="M10 14.5V3 M8 5 L10 3 L12 5 M10 11 L6 8.5V7 M10 9.5 L14 7V5.5"/>'),
    # A USB-C port, seen from the front.
    "dev.usbc": ('<rect x="2.75" y="6.25" width="14.5" height="7.5" rx="3.75"/>'
                 '<path d="M6.5 10H13.5"/>'),
    # Sound itself, as a wave: a microphone and a loudspeaker are both audio.
    "dev.sound": '<path d="M3 8.5V11.5 M6.5 6V14 M10 3.5V16.5 M13.5 6V14 M17 8.5V11.5"/>',
    # A frame and a play mark: a camera and a capture device are both video.
    "dev.video": ('<rect x="2.5" y="4" width="15" height="12" rx="1.5"/>'
                  '<path d="M8.3 7.2 L12.7 10 L8.3 12.8 Z"/>'),
    "dev.camera": ('<rect x="2.5" y="6" width="11" height="8" rx="1.5"/>'
                   '<path d="M13.5 9 L17.5 6.5V13.5 L13.5 11"/>'),
    # Two rows of keys and the space bar, small enough to need whole pixels:
    # at 20 of them, a table's size, each stroke's edges fall on them.
    "dev.keyboard": ('<rect x="2.75" y="4.75" width="14.5" height="10.5" rx="1.5"/>'
                     '<path stroke-width="1" stroke-linecap="butt" d="M5 7.5H7 M8 7.5H10 '
                     'M11 7.5H13 M14 7.5H15 M5 9.5H6 M7 9.5H9 M10 9.5H12 M13 9.5H15 '
                     'M7 12.5H13"/>'),
    "dev.mouse": '<rect x="6" y="3" width="8" height="14" rx="4"/><path d="M10 3V8"/>',
    "dev.bluetooth": '<path d="M6.5 6.5 L13.5 13 L10 16.5V3.5 L13.5 7 L6.5 13.5"/>',
    # A wireless receiver: what is plugged in, and the waves over it.
    "dev.receiver": ('<path d="M6 6A5.5 5.5 0 0 1 14 6 M3.75 3.75A8.5 8.5 0 0 1 16.25 3.75"/>'
                     '<rect x="6" y="9" width="8" height="8.25" rx="1.25"/>'
                     '<path d="M8.6 12.75H8.7 M11.3 12.75H11.4"/>'),
    # A graphics card on its bracket, with its fan: also an integrated one,
    # which the table says is in the processor.
    "dev.gpu": ('<path d="M2.75 4V16.5"/><rect x="2.75" y="5.75" width="14.5" height="8" rx="1"/>'
                '<circle cx="11" cy="9.75" r="2.25"/><path d="M6 13.75V16H11V13.75"/>'),
    # A screen on its stand, and a laptop's own.
    "dev.monitor": NAV["nav.graphics"],
    "dev.panel": ('<rect x="4.25" y="4.25" width="11.5" height="8" rx="1"/>'
                  '<path d="M2.5 15.75H17.5"/>'),
    # One line in, three out.
    "dev.hub": ('<rect x="2.75" y="7.75" width="4.5" height="4.5" rx="1"/>'
                '<path d="M7.5 10H16 M11 4.5V15.5 M11 4.5H16 M11 15.5H16"/>'),
    "dev.key": ('<circle cx="6.5" cy="10" r="3.5"/>'
                '<path d="M10 10H17.5V13 M14 10V12.5"/>'),
    "dev.lights": ('<path d="M7.5 13.5 C7.5 12 5 11 5 7.8 A5 5 0 0 1 15 7.8 '
                   'C15 11 12.5 12 12.5 13.5 Z M8 16.5H12"/>'),
    "dev.printer": ('<path d="M6 7V3H14V7 M6 14H3.5V7H16.5V14H14"/>'
                    '<rect x="6" y="11.5" width="8" height="5.5"/>'),
    "dev.gamepad": ('<path d="M6 7H14 A3.5 3.5 0 0 1 17 12.5 L16 15 A1.5 1.5 0 0 1 13.5 15.5 '
                    'L12 13H8 L6.5 15.5 A1.5 1.5 0 0 1 4 15 L3 12.5 A3.5 3.5 0 0 1 6 7Z"/>'
                    '<path d="M7 9.5V11.5 M6 10.5H8 M12.5 10.5H12.51 M14 9.5H14.01"/>'),
}


# Mass storage in the USB tree, a pen drive or an external disk of either
# kind: the sidebar's own drive.
KINDS["dev.storage"] = NAV["nav.storage"]

# What a section inside a page is about, before its title: one drawing for one
# subject on every page. A subject that is a page's own, or a kind of thing,
# takes that one's (`nav.memory`, `dev.gpu`); these are the rest. No title of
# those pages goes without, or the ones beside it look out of line. Never a
# cogwheel: it reads as «settings».
KINDS.update(NAV)
KINDS.update({
    "topic.cores": ('<rect x="3" y="3" width="5.75" height="5.75" rx="1"/>'
                    '<rect x="11.25" y="3" width="5.75" height="5.75" rx="1"/>'
                    '<rect x="3" y="11.25" width="5.75" height="5.75" rx="1"/>'
                    '<rect x="11.25" y="11.25" width="5.75" height="5.75" rx="1"/>'),
    # Two cores over the cache they share.
    "topic.shared": ('<rect x="3" y="3" width="5.5" height="5" rx="1"/>'
                     '<rect x="11.5" y="3" width="5.5" height="5" rx="1"/>'
                     '<path d="M5.75 8V12.5 M14.25 8V12.5"/>'
                     '<rect x="3" y="12.5" width="14" height="4.5" rx="1"/>'),
    "topic.power": '<path d="M11.25 2.5 L4.5 11.5 H9.5 L8.75 17.5 L15.5 8.5 H10.5 Z"/>',
    # A clock signal, not a clock's face: that would be the time.
    "topic.clocks": '<path d="M2.5 14.5H5.5V5.5H10V14.5H14.5V5.5H17.5"/>',
    "topic.timings": ('<circle cx="10" cy="11.5" r="6"/>'
                      '<path d="M8 2.5H12 M10 2.5V5.5 M10 11.5 L12.25 9.25"/>'),
    "topic.instructions": '<path d="M6 6 L2.5 10 L6 14 M14 6 L17.5 10 L14 14 M11.5 4.5 L8.5 15.5"/>',
    # What goes in and out, of the memory or of a network interface.
    "topic.traffic": ('<path d="M6.5 16.5V3.5 M3 7 L6.5 3.5 L10 7 '
                      'M13.5 3.5V16.5 M10 13 L13.5 16.5 L17 13"/>'),
    "topic.swap": ('<path d="M3 6.5H16.5 M13 3 L16.5 6.5 L13 10 '
                   'M17 13.5H3.5 M7 10 L3.5 13.5 L7 17"/>'),
    # A whole and the part taken from it.
    "topic.partitions": ('<path d="M8.5 4.5 A6.75 6.75 0 1 0 15.5 11.5H8.5Z '
                         'M11.75 2.75 A6 6 0 0 1 17.25 8.25H11.75Z"/>'),
    "topic.boot": '<path d="M10 2.75V9.5 M6 5.25 A6.75 6.75 0 1 0 14 5.25"/>',
    "topic.security": ('<path d="M10 2.5 L16.5 5V9.5 C16.5 13.5 13.75 16.25 10 17.5 '
                       'C6.25 16.25 3.5 13.5 3.5 9.5V5Z"/>'),
    "topic.errors": '<path d="M10 3 L17.5 16.5H2.5Z M10 8V12 M10 14.25H10.01"/>',
    # A solid in space: what draws in 3D.
    "topic.3d": ('<path d="M10 2.75 L16.5 6.25V13.75L10 17.25L3.5 13.75V6.25Z '
                 'M3.5 6.25L10 9.75L16.5 6.25 M10 9.75V17.25"/>'),
    # A device over the socket it goes in: not a card, which is the graphics
    # one's, in the first row under this title.
    "topic.pcie": ('<rect x="4.75" y="2.75" width="10.5" height="6.5" rx="1"/>'
                   '<path d="M8 9.5V12.75 M12 9.5V12.75 M2.75 11.75V16.75H17.25V11.75"/>'),
    # Slots of three lengths, as on a board: ×16, ×4 and ×1.
    "topic.slots": ('<rect x="2.5" y="3" width="15" height="3.5" rx="1"/>'
                    '<rect x="2.5" y="8.25" width="10" height="3.5" rx="1"/>'
                    '<rect x="2.5" y="13.5" width="5.5" height="3.5" rx="1"/>'),
    # The code written in a chip: wide and with four legs, for no one to take
    # it for the flash drive's or the processor's, which are empty.
    "topic.firmware": ('<rect x="2.5" y="4.75" width="15" height="10.5" rx="1"/>'
                       '<path d="M6 2.5V4.5 M14 2.5V4.5 M6 15.5V17.5 M14 15.5V17.5 '
                       'M8 7.75L5.75 10L8 12.25 M12 7.75L14.25 10L12 12.25"/>'),
    # A chip and what it joins. A square in another is the board's at this size.
    "topic.chipset": ('<rect x="6.75" y="6.75" width="6.5" height="6.5" rx="1"/>'
                      '<path d="M6.5 6.5L4 4 M13.5 6.5L16 4 M6.5 13.5L4 16 M13.5 13.5L16 16"/>'
                      '<g fill="currentColor"><circle cx="3.5" cy="3.5" r="1"/>'
                      '<circle cx="16.5" cy="3.5" r="1"/><circle cx="3.5" cy="16.5" r="1"/>'
                      '<circle cx="16.5" cy="16.5" r="1"/></g>'),
    # What the board has on and off.
    "topic.platform": '<path d="M2.75 5.5L4.25 7L7 4 M2.75 13.5L4.25 15L7 12 M10.5 5.75H17.25 M10.5 13.75H17.25"/>',
    # The computer by its label, with its maker, its model and its SKU. Not by
    # its shape: a chassis type can't be trusted (a Steam Deck's says laptop).
    "topic.machine": '<path d="M3 3H10L17 10L10 17L3 10Z M6.75 6.75H6.76"/>',
    # A penguin, for Linux.
    "topic.kernel": ('<path d="M10 2.5C7.5 2.5 6.5 4.25 6.5 6.25C6.5 8.75 4 10.5 4 14C4 16.5 6.5 17.25 '
                     '10 17.25C13.5 17.25 16 16.5 16 14C16 10.5 13.5 8.75 13.5 6.25C13.5 4.25 12.5 2.5 '
                     '10 2.5Z M7.5 17C6.75 13.25 8 11 10 11C12 11 13.25 13.25 12.5 17"/>'
                     '<path fill="currentColor" stroke="none" d="M8.25 6.5H11.75L10 9Z"/>'),
    # A motor.
    "topic.engines": ('<path d="M8 3.25H13 M10.5 3.25V5.75 M5.5 5.75H12.5L14.75 8V9.5H17V14.5H14.75V16H8.25'
                      'L5.5 13.5Z M2.75 7V12.25 M2.75 9.75H5.5"/>'),
    # Traffic with nothing solid around it.
    # A device nobody knows how to speak to: a part and a question.
    "topic.nodriver": ('<rect x="3" y="3" width="14" height="14" rx="2"/>'
                       '<path d="M8 8.25A2 2 0 1 1 10.25 10.2V11.25 M10.25 13.75H10.26"/>'),
    "topic.virtual": ('<path d="M2.75 5V4.25A1.5 1.5 0 0 1 4.25 2.75H5 M8.5 2.75H11.5 '
                      'M15 2.75H15.75A1.5 1.5 0 0 1 17.25 4.25V5 M17.25 8.5V11.5 '
                      'M17.25 15V15.75A1.5 1.5 0 0 1 15.75 17.25H15 M11.5 17.25H8.5 '
                      'M5 17.25H4.25A1.5 1.5 0 0 1 2.75 15.75V15 M2.75 11.5V8.5 '
                      'M6 8H13.5 M11.75 6.25L13.5 8 M14 12H6.5 M8.25 13.75L6.5 12"/>'),
})


# A USB device's kind (`providers/devices.py`) and a PCI one's
# (`providers/pci.py`), as `KINDS` draws them. The ones left out have no icon:
# modems, a maker's own class; «input», which may be a gamepad or anything
# else with buttons; «keyboard_mouse», which a receiver says it is and so does
# a mouse with keys of its own; and «wireless», a class Bluetooth shares with
# other radios (`usb_icon` goes by the driver of these two).
USB_ICONS = {"audio": "dev.sound", "video": "dev.video", "keyboard": "dev.keyboard",
             "mouse": "dev.mouse", "storage": "dev.storage", "hub": "dev.hub",
             "smartcard": "dev.key", "printer": "dev.printer", "lights": "dev.lights",
             "security_key": "dev.key", "gamepad": "dev.gamepad", "billboard": "dev.usbc"}
# Nor do the PCI classes tell one network from another: some Wi-Fi cards say
# they are Ethernet, and 0280 is any that isn't.
PCI_ICONS = {"audio": "dev.sound", "usb": "dev.usb", "nvme": "drive.nvme"}

# The USB drivers of Ethernet adapters alone (drivers/net/usb, Linux 7.3).
# The rest there give an Ethernet interface to phones, modems and cables
# between two machines too, with no port: `cdc_ether`, `cdc_ncm`,
# `rndis_host`, `qmi_wwan`…
USB_ETHERNET_DRIVERS = frozenset({
    "aqc111", "asix", "ax88179_178a", "catc", "ch9200", "dm9601", "kaweth", "lan78xx",
    "mcs7830", "pegasus", "r8152", "r8153_ecm", "rtl8150", "smsc75xx", "smsc95xx",
    "sr9700", "sr9800"})

# The PCI drivers of cards with an RJ45 socket: those that name no fibre in
# what they tell `ethtool` (drivers/net/ethernet, Linux 7.0), Realtek's own
# r8125, and Intel's e1000, e1000e and igb and Realtek's r8169, but for the
# chips `_MAYBE_FIBRE` names. The other drivers (ixgbe, i40e, mlx5_core,
# atlantic…) serve cards with either socket, and nothing in sysfs says which.
PCI_SOCKET_DRIVERS = frozenset({
    "8139cp", "8139too", "alx", "atl1", "atl1c", "atl1e", "atl2", "b44", "e100", "e1000",
    "e1000e", "igb", "igc", "jme", "r8125", "r8169", "sis190", "via-rhine"})
# Those drivers' cards for fibre, by their pci.ids name. Most say it; the
# rest are called as the ones for copper («82576 Gigabit Network Connection»
# is 8086:10e6 and 8086:10c9), so none of that name is known to have an RJ45:
# the ids with FIBER, SERDES or SGMII in Intel's e1000_hw.h (e1000, igb) and
# hw.h (e1000e), Linux 7.0, that the pci.ids of 2026 doesn't tell apart.
# RTL8127 is one id for a card with RJ45 and another with SFP+ (r8169's
# `sfp_mode`).
_MAYBE_FIBRE = re.compile(
    r"fib(?:er|re)|serdes|sgmii|sfp|backplane|rtl8127"
    r"|82545gm|82546gb|82571eb|82572ei|82576\b|dh89|i210 gigabit network|"
    r"i350 gigabit connection|connection i354", re.IGNORECASE)
_SOME_FOR_FIBRE = frozenset({"e1000", "e1000e", "igb", "r8169"})


def usb_icon(device) -> Optional[str]:
    """A USB device's icon, or None: not a «keyboard» with an interface of
    another class too, which a gamepad also is."""
    if device.bluetooth:
        return "dev.bluetooth"
    if device.receiver:
        return "dev.receiver"
    return None if device.not_only_input else USB_ICONS.get(device.kind)


def pci_icon(device, interface=None, virtual_machine: bool = False) -> Optional[str]:
    """The icon of a row of Motherboard's PCI table, or None. A network card's
    is its interface's (`network_icon`), as the class doesn't tell one from
    another; without its interface it has none."""
    if device.kind in ("ethernet", "wifi"):
        return network_icon(interface, virtual_machine) if interface is not None else None
    return {"gpu": "dev.gpu", "sata": "dev.storage"}.get(device.kind) or PCI_ICONS.get(device.kind)


# The connectors of a screen built into the machine
# (`drm_connector_enum_list`, drivers/gpu/drm/drm_connector.c).
BUILT_IN_SCREENS = ("eDP-", "LVDS-", "DSI-")


def display_icon(connector: str) -> str:
    """A screen's icon by the connector it is on: a machine's own or another."""
    return "dev.panel" if connector.startswith(BUILT_IN_SCREENS) else "dev.monitor"


def drive_icon(disk, virtual_machine: bool = False) -> Optional[str]:
    """A disk's icon, or None: pen drives, virtual disks and those of a kind
    not known have none. Nor has one that isn't on NVMe, SATA or USB: an
    eMMC, an SD card or a UFS are no SSD, and a RAID controller's volume or
    an iSCSI one spins or not by the word of what stands before the disks.
    Nor one behind USB that only its name calls an SSD
    (`providers/storage.py`, `_kind`)."""
    if virtual_machine or disk.transport not in ("nvme", "sata", "usb"):
        return None
    if (disk.kind == "SSD" and disk.transport == "usb" and disk.rotational
            and disk.rotation_rpm is None):
        return None
    return {"NVMe": "drive.nvme", "SSD": "drive.ssd", "HDD": "drive.hdd"}.get(disk.kind or "")


def network_icon(interface, virtual_machine: bool = False) -> Optional[str]:
    """An interface's icon, or None: only Wi-Fi's and that of a card with a
    socket for a cable, on PCI or a USB adapter: the RJ45 where it is known
    to be one, and a plain wired network's where it may be an SFP. Many more
    call themselves Ethernet and have none: a phone's or a modem's
    connection, one shared over Bluetooth or Thunderbolt, a virtual
    machine's card."""
    if interface.kind == "wifi":
        return "net.wifi"
    if interface.kind != "ethernet" or virtual_machine or interface.driver == "virtio_net":
        return None
    if interface.driver in USB_ETHERNET_DRIVERS:
        return "net.ethernet"
    if not interface.pci_slot:
        return None
    known = interface.driver in PCI_SOCKET_DRIVERS
    if interface.driver in _SOME_FOR_FIBRE:
        # Without a name (no pci.ids, a card newer than it) nobody knows.
        known = bool(interface.model) and not _MAYBE_FIBRE.search(interface.model)
    return "net.ethernet" if known else "net.wired"


def kind_side(line_height: int) -> int:
    """The side of a kind's icon beside a line of text this tall: its strokes
    leave a margin in their box, and so end up as tall as the capitals."""
    return max(12, round(line_height * 0.9))


# One image per kind, size, colour and screen: a page repainted every second
# doesn't read its drawings again. An image and not a `QPixmap`, which can't
# outlive the application.
@functools.lru_cache(maxsize=256)
def kind_image(kind: str, color: str, pixels: int) -> Optional[QImage]:
    """A kind's icon (`KINDS`), `pixels` of the screen on a side; None for a
    kind without one, so a row never gets another kind's."""
    body = KINDS.get(kind)
    return _stroked(body, color, pixels, 1.0).toImage() if body is not None else None


def paint_kind(painter: QPainter, kind: str, color: str, left: float, middle: float,
               side: int) -> None:
    """Paint a kind's icon from `left`, centred on `middle`: drawn at the
    screen's own pixels and set on one of them, so a desktop scaled to 125 %
    or 150 % doesn't blur it."""
    to_screen = painter.deviceTransform()
    scale = to_screen.m11() or 1.0
    pixels = max(1, round(side * scale))
    image = kind_image(kind, color, pixels)
    if image is None:
        return
    corner = to_screen.map(QPointF(left, middle - side / 2))
    from_screen, _invertible = to_screen.inverted()
    place = from_screen.mapRect(QRectF(round(corner.x()), round(corner.y()), pixels, pixels))
    painter.drawImage(place, image, QRectF(image.rect()))


def foot_icon(name: str, color: str, side: int) -> QIcon:
    """An icon of the sidebar's foot, in the bar's own strokes."""
    return QIcon(_stroked(FOOT[name], color, side))


def nav_pixmap(section: str, color: str, side: int) -> Optional[QPixmap]:
    """A section's icon as a picture, for a card's title; None without one."""
    body = NAV.get(section)
    return _stroked(body, color, side) if body is not None else None


def sidebar_icon(folded: bool, color: str, side: int) -> QIcon:
    """The fold button's icon: to fold the bar, or to open it again."""
    return QIcon(_stroked(SIDEBAR["unfold" if folded else "fold"], color, side))


def mark(dark: bool, side: int) -> QPixmap:
    """The mark alone, without its tile, to go beside the name."""
    path = ASSETS / ("silux-mark-dark.svg" if dark else "silux-mark-light.svg")
    try:
        return _read_svg(path.read_bytes(), side)
    except OSError:
        return QPixmap()
