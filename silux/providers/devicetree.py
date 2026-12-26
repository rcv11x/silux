"""The device tree: how the firmware of a machine without ACPI describes it.

Most ARM boards, and RISC-V's and POWER's, start with one. The kernel gives
each property as a file with its raw bytes: a text ends in a NUL, and a list
of texts has one after each.

Read through `/proc/device-tree`. It is a link to
`/sys/firmware/devicetree/base` today, but the kernel's ABI says to follow the
link, whose target may change (Documentation/ABI/testing/sysfs-firmware-ofw).

Only `model` and `compatible` are read, which every board of a model shares.
The tree also holds the board's serial number and its network addresses, which
Silux never asks for (`volcado.DEVICE_TREE_KEPT`).
"""

from __future__ import annotations

import os
from typing import Optional

from .. import sysroot
from .base import read_text

DEVICE_TREE = "/proc/device-tree"


def is_described() -> bool:
    """Whether a device tree describes this machine: its root says what it is
    compatible with. The folder alone doesn't: the kernel makes it with
    CONFIG_OF on any machine, an arm64 server started with ACPI or x86's empty
    root too (drivers/of/base.c, of_core_init; drivers/of/empty_root.dts)."""
    return os.path.isfile(sysroot.path(f"{DEVICE_TREE}/compatible"))


def _texts(name: str) -> tuple[str, ...]:
    raw = read_text(f"{DEVICE_TREE}/{name}") or ""
    return tuple(text for part in raw.split("\x00") if (text := part.strip()))


def model() -> Optional[str]:
    """Which machine it is, as its maker writes it: «Raspberry Pi 4 Model B
    Rev 1.4»."""
    return next(iter(_texts("model")), None)


def compatible() -> tuple[str, ...]:
    """What the machine is, from the most exact to the most general, each as
    «maker,model»: «raspberrypi,3-model-b-plus», «brcm,bcm2837»."""
    return _texts("compatible")
