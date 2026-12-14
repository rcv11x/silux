"""The names of a sound card's HD Audio codecs, without waking them.

`/proc/asound/cardN/codec#M` is the codec's whole dump, and the kernel builds
it by asking the codec: `print_codec_info` powers it up
(`CLASS(snd_hda_power, pm)`, sound/hda/common/proc.c, Linux 7.3), and a
sleeping codec wakes. An HDMI codec on a graphics card is tied to the card
(`quirk_gpu_hda`, drivers/pci/quirks.c): on a hybrid laptop, waking it
wakes the dedicated card. Silux read it at start, when the sound cards
changed and whenever the static data was read again.

The name is in sysfs too, kept in the codec's structure and read without
talking to it: the «Codec:» line is `vendor_name` and `chip_name`
(`print_codec_core_info`; `CODEC_ATTR_STR`, sound/hda/core/sysfs.c).

A codec is one because it is on the HD Audio bus (`/sys/bus/hdaudio`), not
by the shape of its folder's name, and it belongs to the controller it hangs
from: its parent in sysfs, the device `/sys/class/sound/cardN/device` points
at. Dumps made before these were read keep no list of the bus's devices:
for those alone, the first line of `codec#M`, as before.
"""

from __future__ import annotations

import glob
import os
import pathlib
import re
from typing import Optional

from .. import sysroot
from .base import read_text

BUS = "/sys/bus/hdaudio/devices"


def _bus() -> Optional[list[pathlib.Path]]:
    """Every codec on the HD Audio bus, where it really is; None when the
    machine (an old dump) doesn't list them."""
    folder = sysroot.path(BUS)
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return None
    return [pathlib.Path(os.path.realpath(os.path.join(folder, name))) for name in names]


def _name(codec: pathlib.Path) -> Optional[str]:
    """«Realtek ALC897», «ATI R6xx HDMI»: what the «Codec:» line says."""
    vendor = read_text(sysroot.unrooted(str(codec / "vendor_name")))
    chip = read_text(sysroot.unrooted(str(codec / "chip_name")))
    return " ".join(part for part in (vendor, chip) if part) or None


def _from_proc(card: str) -> list[str]:
    """An old dump's codecs of a card, from the first line of `codec#M`."""
    names = []
    for path in sorted(glob.glob(os.path.join(sysroot.path(f"/proc/asound/card{card}"),
                                              "codec#*"))):
        line = (read_text(sysroot.unrooted(path)) or "").split("\n", 1)[0]
        if codec := line.partition(":")[2].strip():
            names.append(codec)
    return names


def _card_device(card: str) -> Optional[pathlib.Path]:
    """Where an ALSA card's `device` link leads: its controller, or with SOF
    and the other ASoC drivers the machine driver's platform device, a child
    of the controller (`sof_machine_register`)."""
    device = sysroot.path(f"/sys/class/sound/card{card}/device")
    if not os.path.exists(device):
        return None
    return pathlib.Path(os.path.realpath(device))


def _cards() -> list[str]:
    """The ALSA cards' numbers, as /sys/class/sound lists them."""
    try:
        names = os.listdir(sysroot.path("/sys/class/sound"))
    except OSError:
        return []
    return sorted(name.removeprefix("card") for name in names
                  if name.startswith("card") and name[4:].isdigit())


def under(controller: pathlib.Path, cards: list[str]) -> list[str]:
    """The names of the codecs of the ALSA cards whose device is this sound
    controller itself (its sysfs folder, rooted): a graphics card's HDMI
    audio. A controller whose card hangs from a machine driver (SOF, ASoC)
    drives more than its HD Audio codecs (SoundWire, the microphones), and
    gives none. `cards`: its ALSA cards, for an old dump."""
    codecs = _bus()
    if codecs is None:
        return [name for card in cards for name in _from_proc(card)]
    here = pathlib.Path(os.path.realpath(controller))
    if not any(_card_device(card) == here for card in _cards()):
        return []
    return [name for codec in codecs if codec.parent == here and (name := _name(codec))]


def of_card(card: str) -> list[str]:
    """The names of an ALSA card's codecs (`card` is its number): those that
    hang from its device, or from the controller its machine driver hangs
    from (SOF, ASoC)."""
    codecs = _bus()
    if codecs is None:
        return _from_proc(card)
    device = _card_device(card)
    if device is None:
        return []
    return [name for codec in codecs
            if (codec.parent == device or codec.parent in device.parents)
            and (name := _name(codec))]


PCI_DEVICES = "/sys/bus/pci/devices"


def controller(card: str) -> Optional[str]:
    """The PCI address of an ALSA card's controller («0000:03:00.1»): the
    device its `device` link leads to, when that one is on the PCI bus (its
    `subsystem` says so). A card whose device is a machine driver's (SOF,
    ASoC) or a USB interface has none.

    An old dump keeps no /sys/class/sound: there, the PCI device under which
    the card's codecs hang, `hdaudioC<card>D<address>` as the kernel names
    them (`snd_hdac_device_init`, sound/hda/core/device.c, Linux 7.3), the
    way `pci._hdmi_audio` reads the same dumps."""
    device = _card_device(card)
    if device is not None:
        subsystem = device / "subsystem"
        if os.path.exists(subsystem) and os.path.basename(os.path.realpath(subsystem)) == "pci":
            return device.name
        return None
    codec = re.compile(rf"hdaudioC{re.escape(card)}D\d+")
    folder = sysroot.path(PCI_DEVICES)
    try:
        slots = sorted(os.listdir(folder))
    except OSError:
        return None
    for slot in slots:
        try:
            children = os.listdir(os.path.join(folder, slot))
        except OSError:
            continue
        if any(codec.fullmatch(child) for child in children):
            return slot
    return None


def all_codecs() -> list[str]:
    """Every codec's name, card by card in their order."""
    codecs = _bus()
    if codecs is None:
        return [name for path in sorted(glob.glob(os.path.join(
                    sysroot.path("/proc/asound"), "card*")))
                for name in _from_proc(os.path.basename(path).removeprefix("card"))]
    return [name for codec in codecs if (name := _name(codec))]
