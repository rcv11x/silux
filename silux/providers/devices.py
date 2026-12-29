"""What is plugged in: USB, sound, cameras and the Bluetooth adapter.

Not the machine's own hardware but what's around it, so it has its own
page. Read from sysfs and `/proc/asound` without permissions on every
sample, since things get plugged and unplugged with Silux open.

**Never read, on purpose:** a USB device's `serial`, a Bluetooth adapter's
`address` and what it is paired with. The first identifies one device, the
last is someone else's. A file never opened never reaches the model or a
dump.
"""

from __future__ import annotations

import dataclasses
import glob
import os
import pathlib
import re
from typing import Optional

from .. import hid_descriptor, sysroot, usbids
from ..model import BluetoothAdapter, Camera, SoundCard, UsbDevice
from ..usbids import maker_string
from . import board_net, devicetree, hdaudio
from .base import Draft, Provider, read_hex, read_text

USB = "/sys/bus/usb/devices"

# Sound cards made in software, by the driver name /proc/asound/cards gives
# them (sound/drivers/aloop.c, dummy.c and virmidi.c): no hardware behind.
VIRTUAL_SOUND_DRIVERS = frozenset({"Loopback", "Dummy", "VirMIDI"})

# What snd_hda_intel names a controller that may be a graphics card's
# (`driver_short_names` in sound/pci/hda/hda_intel.c): «HDA ATI HDMI»,
# «HDA Intel HDMI», «HDA NVidia». Without a codec, one of these can't be told
# from the board's; any other HD Audio controller is the board's or the
# processor's («HD-Audio Generic», «HDA Intel PCH»).
GRAPHICS_HDA_NAMES = ("HDMI", "NVidia")

# A device's kind by its interfaces' class, most specific first: a keyboard
# with a card reader is a reader, a camera with a microphone is a camera.
BY_INTERFACE = (
    ("0e", "video"), ("08", "storage"), ("0b", "smartcard"), ("01", "audio"),
    ("e0", "wireless"), ("07", "printer"), ("03", "input"),
    ("02", "comm"), ("0a", "comm"), ("ff", "vendor"), ("11", "billboard"),
)
# A USB-C hub's, dock's or monitor's «Billboard» (USB-IF's defined class
# codes, 11h): it only describes the video modes the port takes. There is
# nothing in it for a driver to run.
BILLBOARD_CLASS = "11"
# Those of the input class, whatever its boot protocol says.
INPUT_KINDS = frozenset({"keyboard_mouse", "keyboard", "mouse", "input"})
# The kernel's driver for Logitech's wireless receivers: every device in its
# table is one (`logi_dj_receivers`, drivers/hid/hid-logitech-dj.c, Linux 7.0).
RECEIVER_DRIVER = "logitech-djreceiver"
_PORT = re.compile(r"\d+-\d+(\.\d+)*")

# A light controller, by the name it writes or the one usb.ids gives its ids.
# A board's may say it is a keyboard by its boot protocol, and has no key:
# «ITE Device(8595)», which usb.ids calls «IT8297 RGB LED Controller».
_LIGHTS = re.compile(r"\b(?:LED|RGB) Controller\b", re.IGNORECASE)


def _kind(node: str) -> str:
    """What it is. Never «per interface», which is how a device defers to
    its interfaces; they are asked instead."""
    own = (read_text(f"{node}/bDeviceClass") or "").lower()
    if own == "09":
        return "hub"
    if own == "e0":
        return "wireless"
    interfaces = glob.glob(os.path.join(sysroot.path(node), "*:*"))
    classes, protocols = set(), set()
    for interface in interfaces:
        base = sysroot.unrooted(interface)
        code = (read_text(f"{base}/bInterfaceClass") or "").lower()
        classes.add(code)
        if code == "03":
            protocols.add((read_text(f"{base}/bInterfaceProtocol") or "").lower())
    for code, kind in BY_INTERFACE:
        if code in classes:
            if kind == "input":
                # The boot protocol: 01 keyboard, 02 mouse.
                if {"01", "02"} <= protocols:
                    return "keyboard_mouse"         # a receiver with both
                return "keyboard" if "01" in protocols else "mouse" if "02" in protocols \
                    else "input"
            return kind
    return "other"


def _not_only_input(node: str) -> bool:
    """Whether any of its interfaces isn't of the input class (HID, 03)."""
    interfaces = sorted(glob.glob(os.path.join(sysroot.path(node), "*:*")))
    return any((read_text(f"{sysroot.unrooted(i)}/bInterfaceClass") or "03").lower() != "03"
               for i in interfaces)


def _is_lights(node: str, product: Optional[str]) -> bool:
    """Whether what says it is a keyboard or an input device is named as a
    light controller."""
    if product and _LIGHTS.search(product):
        return True
    ids = f"{read_text(f'{node}/idVendor')}:{read_text(f'{node}/idProduct')}"
    # A dump made before this was asked says nothing of it: this machine's
    # usb.ids isn't its own.
    if sysroot.active() and not sysroot.did_record("usbids", ids):
        return False
    return bool(_LIGHTS.search(_listed_product(node) or ""))


# A root hub's interface («1-0:1.0»): the kernel always binds `hub` to it.
_ROOT_INTERFACE = re.compile(r"\d+-0:1\.0")


def _drivers_known(entries) -> bool:
    """Whether interfaces' driver links can be read here at all: a root hub's
    always has one, so a dump made before they were kept has none."""
    return any(_ROOT_INTERFACE.fullmatch(entry.name)
               and os.path.lexists(os.path.join(entry.path, "driver"))
               for entry in entries)


def _with_drivers(device: UsbDevice, known: bool) -> UsbDevice:
    """`device` saying whether any of its interfaces has a driver bound, and
    whether it is that of wireless receivers or they are all the kernel's
    Bluetooth one: a dongle that is Wi-Fi too has another beside it, and
    stays a radio."""
    if device.is_hub:
        return device
    node = sysroot.path(f"{USB}/{device.port}")
    interfaces = sorted(glob.glob(f"{node}/{device.port}:*"))
    drivers = {_driver(i) for i in interfaces} - {None}
    if "btusb" in drivers:
        # Some Broadcom and Atheros adapters give their maker's class: the
        # driver bound says what they are.
        device = dataclasses.replace(
            device, bluetooth=drivers == {"btusb"},
            kind="wireless" if device.kind == "vendor" else device.kind)
    if device.kind == "vendor" and board_net.is_the_boards_card(
            f"{USB}/{device.port}", interfaces):
        # Its maker's class again, and the network interface it has says it.
        device = dataclasses.replace(device, kind="network")
    # The interface's driver is `usbhid` for all of these: what tells a
    # receiver is the one bound to the HID device under it.
    if device.kind in INPUT_KINDS and any([
            _driver(under) == RECEIVER_DRIVER for i in interfaces for under in _folders(i)]):
        device = dataclasses.replace(device, receiver=True)
    if not known or not interfaces:
        return device
    # Each one looked at, not up to the first bound: a dump copies what's read.
    bound = any([os.path.lexists(os.path.join(i, "driver")) for i in interfaces])
    classes = {(read_text(f"{sysroot.unrooted(i)}/bInterfaceClass") or "").lower()
               for i in interfaces}
    missing = not bound and classes != {BILLBOARD_CLASS}
    vendor_only = classes == {"ff"}
    if (device.without_driver, device.vendor_class_only) == (missing, vendor_only):
        return device
    return dataclasses.replace(device, without_driver=missing, vendor_class_only=vendor_only)


def _folders(interface: str) -> list[str]:
    """The folders right under an interface, its devices among them. Listed
    and not looked for by pattern, which asks of every file: this is done
    every sample."""
    try:
        with os.scandir(interface) as entries:
            return sorted(e.path for e in entries if e.is_dir(follow_symlinks=False))
    except OSError:
        return []


# A HID device's folder: bus, maker, model and a number («0003:1050:0407.0009»).
_HID_DEVICE = re.compile(r"[0-9A-F]{4}:[0-9A-F]{4}:[0-9A-F]{4}\.[0-9A-F]{4,}")


def _applications(path: str) -> Optional[frozenset]:
    """What a report descriptor's applications are; None where there is none
    to read, as in a dump from before they were kept."""
    try:
        with open(path, "rb") as descriptor:
            data = descriptor.read(hid_descriptor.MAX_BYTES)
    except OSError:
        return None
    return hid_descriptor.applications(data)


def _driver(interface: str) -> Optional[str]:
    """The driver bound to an interface, by where its link points."""
    try:
        return os.path.basename(os.readlink(os.path.join(interface, "driver")))
    except OSError:
        return None


# What udev says a video node can do, from the driver's own answer (systemd,
# src/udev/v4l_id/v4l_id.c): read there, the device isn't opened or woken.
UDEV_CAPABILITIES = "ID_V4L_CAPABILITIES"
UDEV_NODE = "/run/udev/data/c{dev}"


def _in_the_chip(physical: str) -> bool:
    """Whether a video device is a part of a board's own chip: neither
    plugged in nor a card, by the bus the kernel links it to. On a PC, what
    isn't on either is a laptop's camera (the `auxiliary` bus of an IPU6)."""
    if not devicetree.is_described():
        return False
    bus = os.path.join(physical, "subsystem")
    return os.path.exists(bus) and os.path.basename(os.path.realpath(bus)) not in ("usb", "pci")


def _gives_images(nodes: list[str]) -> bool:
    """Whether a part of the chip, by all its video nodes, is a camera: it
    gives images and takes none. A video decoder or an image processor is a
    video device too, and takes in what it works on (a Raspberry Pi's
    bcm2835-codec and bcm2835-isp). Without udev's word nothing is said."""
    can: set[str] = set()
    for node in nodes:
        record = read_text(UDEV_NODE.format(dev=read_text(f"{node}/dev") or "")) or ""
        for line in record.splitlines():
            key, _sep, value = line.partition("=")
            if key == f"E:{UDEV_CAPABILITIES}":
                can.update(value.split(":"))
    return "capture" in can and not can & {"video_output", "video_m2m"}


class ConnectedDevices(Provider):
    name = "devices"
    provides = "usb_devices"

    def __init__(self) -> None:
        # Each USB device's reading, by port and by its sysfs entry's inode:
        # unplugging one device and plugging another into the same port makes
        # a new entry with a new inode. While nothing changes, a sample only
        # lists the folder.
        self._usb_read: dict[tuple[str, int], UsbDevice] = {}
        # What each HID device's descriptor says, by its folder: its number
        # isn't given again while the machine is on.
        self._hid_read: dict[str, frozenset] = {}
        # Sound cards, by the text of `/proc/asound/cards`: read again only
        # when it changes.
        self._sound_read: tuple[Optional[str], list[SoundCard]] = (None, [])

    def available(self) -> bool:
        return True

    def collect(self, draft: Draft) -> None:
        draft.usb_devices = self._usb()
        draft.sound_cards = self._sound()
        draft.cameras = self._cameras()
        draft.bluetooth = self._bluetooth()

    def _usb(self) -> list[UsbDevice]:
        out = []
        seen: dict[tuple[str, int], UsbDevice] = {}
        try:
            entries = sorted(os.scandir(sysroot.path(USB)), key=lambda e: e.name)
        except OSError:
            entries = []
        for entry in entries:
            port = entry.name
            if not _PORT.fullmatch(port):
                continue                 # interfaces («1-3:1.0») and roots («usb1»)
            key = (port, entry.inode())
            if (known := self._usb_read.get(key)) is not None:
                seen[key] = known
                out.append(known)
                continue
            node = sysroot.unrooted(entry.path)
            vendor_id, product_id = read_text(f"{node}/idVendor"), read_text(f"{node}/idProduct")
            try:
                speed = float(read_text(f"{node}/speed") or "")
            except ValueError:
                speed = None
            vendor = maker_string(read_text(f"{node}/manufacturer"))
            product = usbids.product_string(read_text(f"{node}/product"))
            listed = None
            if not (vendor and product) and vendor_id and product_id:
                try:
                    listed = usbids.lookup(int(vendor_id, 16), int(product_id, 16))
                except ValueError:
                    listed = None
            kind = _kind(node)
            if kind in ("keyboard", "input") and _is_lights(node, product):
                kind = "lights"
            device = UsbDevice(
                port=port,
                vendor=vendor,
                product=product,
                usb_id=f"{vendor_id}:{product_id}" if vendor_id and product_id else None,
                ids_vendor=listed[0] if listed else None,
                ids_product=(listed[1] if listed else None) or board_net.usb_model(
                    read_hex(f"{node}/idVendor"), read_hex(f"{node}/idProduct")),
                kind=kind,
                not_only_input=kind in ("keyboard", "mouse") and _not_only_input(node),
                speed_mbps=speed,
                version=(read_text(f"{node}/version") or "").strip() or None,
            )
            seen[key] = device
            out.append(device)
        self._usb_read = seen
        # Read every sample: a driver loaded or a device bound shows at once.
        known = _drivers_known(entries)
        read: dict[str, frozenset] = {}
        out = [_with_drivers(self._as_it_says(device, read), known) for device in out]
        self._hid_read = read
        return out

    def _as_it_says(self, device: UsbDevice, read: dict[str, frozenset]) -> UsbDevice:
        """`device` with the kind its HID descriptors give it, where they say
        more than its boot protocol (`hid_descriptor.kind`). They hang from
        the device the HID driver makes, which may come after the USB one:
        looked for every sample, and each read once (`read`, this sample's)."""
        if device.kind not in INPUT_KINDS:
            return device
        node = sysroot.path(f"{USB}/{device.port}")
        usages: set[tuple[int, int]] = set()
        for interface in sorted(glob.glob(f"{node}/{device.port}:*")):
            for under in _folders(interface):
                if not _HID_DEVICE.fullmatch(os.path.basename(under)):
                    continue
                if (said := self._hid_read.get(under)) is None:
                    said = _applications(f"{under}/report_descriptor")
                if said is not None:
                    read[under] = said
                    usages |= said
        kind = hid_descriptor.kind(usages, device.kind)
        if kind is None:
            return device
        return dataclasses.replace(device, kind=kind, not_only_input=(
            kind in ("keyboard", "mouse") and _not_only_input(f"{USB}/{device.port}")))

    def _sound(self) -> list[SoundCard]:
        cards_text = read_text("/proc/asound/cards")
        if cards_text == self._sound_read[0]:
            return list(self._sound_read[1])
        out = self._read_sound(cards_text)
        self._sound_read = (cards_text, out)
        return list(out)

    @staticmethod
    def _read_sound(cards_text: Optional[str]) -> list[SoundCard]:
        out = []
        lines = (cards_text or "").splitlines()
        for first, second in zip(lines[::2], lines[1::2]):
            match = re.match(r"\s*(\d+)\s+\[.*?\]:\s*(\S+)\s+-\s*(.*)", first)
            if not match:
                continue
            index, driver, name = match.group(1), match.group(2), match.group(3).strip()
            codecs = hdaudio.of_card(index)
            if driver in VIRTUAL_SOUND_DRIVERS:
                out.append(SoundCard(name=name or driver, kind="virtual"))
            elif "usb" in driver.lower() or "usb-" in second:
                device = _usb_device_at(second)
                if device and USB_AUDIO_FILLER.fullmatch(name):
                    # The name usb.ids gives it, as the USB list and Cameras
                    # do: a C310's microphone was «USB Device 0x46d:0x81b».
                    name = _listed_product(device) or name
                out.append(SoundCard(name=name or None, kind="usb",
                                        camera=_is_camera_mic(device)))
            elif codecs and all("HDMI" in c for c in codecs):
                out.append(SoundCard(kind="hdmi", codec=codecs[0],
                                     pci_slot=hdaudio.controller(index)))
            elif codecs:
                out.append(SoundCard(kind="board",
                                        codec=next(c for c in codecs if "HDMI" not in c)))
            elif driver == "HDA-Intel" and not any(n in name for n in GRAPHICS_HDA_NAMES):
                out.append(SoundCard(kind="board", no_codec=True))
            else:
                out.append(SoundCard(name=name, kind="other"))
        return out

    @staticmethod
    def _cameras() -> list[Camera]:
        # A device creates several nodes (image and metadata), grouped by the
        # device they hang from. A virtual camera hangs from none.
        groups: dict[str, list] = {}
        for path in sorted(glob.glob(os.path.join(sysroot.path("/sys/class/video4linux"), "video*"))):
            # V4L2 adds what each node is after «: » («Integrated Camera:
            # Integrated C»). A bare «:» is no separator: the UVC driver's own
            # name for a camera that writes none is «UVC Camera (046d:081b)».
            name = (read_text(f"{sysroot.unrooted(path)}/name") or "").split(": ")[0].strip()
            link = pathlib.Path(path, "device")
            try:
                physical = str(link.resolve()) if link.exists() else None
            except OSError:
                physical = None
            # A USB device's interfaces («…:1.0», «…:1.2») are the same device.
            key = re.sub(r":\d+\.\d+$", "", physical) if physical else f"virtual:{name}"
            if physical and UVC_FILLER.fullmatch(name):
                # That filler (`uvc_probe`, drivers/media/usb/uvc/uvc_driver.c):
                # the name usb.ids gives it, as the USB list does. The node
                # hangs from an interface; the device is its parent.
                name = _listed_product(sysroot.unrooted(os.path.dirname(physical))) or name
            group = groups.setdefault(key, [name, 0, physical is None, []])
            group[1] += 1
            if physical and _in_the_chip(physical):
                group[3].append(sysroot.unrooted(path))
        return [Camera(name=name or None, nodes=nodes, virtual=virtual)
                for name, nodes, virtual, on_chip in groups.values()
                if not on_chip or _gives_images(on_chip)]

    @staticmethod
    def _bluetooth() -> list[BluetoothAdapter]:
        out = []
        for path in sorted(glob.glob(os.path.join(sysroot.path("/sys/class/bluetooth"), "hci*"))):
            name = os.path.basename(path)
            if ":" in name:
                continue                 # connections («hci0:256») are not adapters
            try:
                physical = pathlib.Path(path, "device").resolve()
            except OSError:
                physical = None
            on_usb = bool(physical and "/usb" in str(physical))
            product = None
            if on_usb:
                device = sysroot.unrooted(str(physical.parent))
                product = read_text(f"{device}/product") or _listed_product(device)
            powered = None
            for rfkill in glob.glob(os.path.join(path, "rfkill*", "state")):
                powered = (read_text(sysroot.unrooted(rfkill)) or "").strip() == "1"
            out.append(BluetoothAdapter(name=name, product=product,
                                           bus="usb" if on_usb else "board", powered=powered))
        return out


def _listed_product(node: str) -> Optional[str]:
    """usb.ids' name for a USB device that writes none of its own, as the
    USB list names it."""
    vendor_id, product_id = read_text(f"{node}/idVendor"), read_text(f"{node}/idProduct")
    if not (vendor_id and product_id):
        return None
    try:
        listed = usbids.lookup(int(vendor_id, 16), int(product_id, 16))
    except ValueError:
        return None
    return listed[1] if listed else None


# The USB video class: a camera.
VIDEO_CLASS = "0e"

# The UVC driver's name for a camera that writes no product of its own.
UVC_FILLER = re.compile(r"UVC Camera \([0-9a-f]{4}:[0-9a-f]{4}\)")
# snd-usb-audio's name for a sound card whose device writes no product of its
# own: «USB Device %#04x:%#04x» (`usb_audio_make_shortname`, sound/usb/card.c,
# Linux 7.3).
USB_AUDIO_FILLER = re.compile(r"USB Device 0x[0-9a-f]+:0x[0-9a-f]+")


def _usb_device_at(line: str) -> Optional[str]:
    """The USB device a sound card hangs from, unrooted; None off USB.

    `/proc/asound/cards` says where it hangs («… at usb-0000:0e:00.3-4.1.4,
    high speed»): the controller and the port path, on one of the buses of
    that controller.
    """
    match = re.search(r"usb-([0-9a-fA-F:.]+)-([\d.]+)", line)
    if not match:
        return None
    controller, ports = match.groups()
    for bus in glob.glob(os.path.join(sysroot.path("/sys/bus/usb/devices"), "usb*")):
        if controller not in os.path.realpath(bus):
            continue
        number = os.path.basename(bus)[3:]
        device_path = os.path.join(os.path.dirname(bus), f"{number}-{ports}")
        if glob.glob(device_path + ":*"):
            return sysroot.unrooted(device_path)
    return None


def _is_camera_mic(device: Optional[str]) -> bool:
    """Whether the USB device a sound card hangs from is a camera: any of
    its interfaces is video."""
    if device is None:
        return False
    for interface in glob.glob(sysroot.path(device) + ":*"):
        if (read_text(sysroot.unrooted(os.path.join(interface, "bInterfaceClass"))) or "").strip() == VIDEO_CLASS:
            return True
    return False
