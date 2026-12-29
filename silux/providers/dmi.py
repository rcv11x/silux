"""Motherboard, firmware and chipset.

Three sources for one question, what the machine is built on:

* `/sys/class/dmi/id`: the board, firmware and system as SMBIOS declares
  them. The serial numbers and UUID next to them are root-only, and this
  provider never looks at them.
* `/sys/firmware/efi` and `/sys/class/tpm`: how the machine boots.
* The PCI bus: the LPC/eSPI bridge on bus 0 *is* the chipset, and pci.ids
  names it.

Makers leave SMBIOS fields with fillers like «Default string». Those are
dropped: an empty field beats a filler shown as data.
"""

from __future__ import annotations

import os
import pathlib
import re
from typing import Optional

from .. import pciids, sysroot
from ..i18n import _
from ..model import Board, Need, clean_dmi
from .base import Draft, Provider, is_virtual_machine, read_text

SYS_DMI = "/sys/class/dmi/id"
PCI_DEVICES = pathlib.Path("/sys/bus/pci/devices")
# A TPM 2.0 in ACPI (its ID in the TCG's ACPI specification, and in tpm_crb.c
# and tpm_tis.c), and the device the kernel makes of it.
TPM2_ACPI = "/sys/bus/acpi/devices/MSFT0101:00"
TPM2_PLATFORM = "/sys/devices/platform/MSFT0101:00"
EFI = pathlib.Path("/sys/firmware/efi")
SECURE_BOOT = EFI / "efivars" / "SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"
# A TPM 1.x's `caps`, as the kernel's caps_show writes it.
_TCG_VERSION = re.compile(r"^TCG version:\s*(\d+\.\d+)", re.M)

# SMBIOS gives a number; Silux gives the name, as a key translated when
# painted.
CHASSIS_TYPES = {
    "1": "chassis.other", "2": "chassis.unknown", "3": "chassis.desktop",
    "4": "chassis.lowdesktop", "5": "chassis.pizzabox", "6": "chassis.minitower",
    "7": "chassis.tower", "8": "chassis.laptop", "9": "chassis.laptop",
    "10": "chassis.notebook", "11": "chassis.handheld", "12": "chassis.dock",
    "13": "chassis.aio", "14": "chassis.subnotebook", "15": "chassis.compact",
    "16": "chassis.lunchbox", "17": "chassis.rack", "18": "chassis.expansion",
    "23": "chassis.rack", "24": "chassis.smalldesktop", "30": "chassis.tablet",
    "31": "chassis.convertible", "32": "chassis.detachable",
    "35": "chassis.minipc",
}

# Chassis whose fans hang off the embedded controller rather than a Super
# I/O on a board: a laptop must not be sent to `sensors-detect`.
PORTABLE_CHASSIS = frozenset(("chassis.laptop", "chassis.notebook", "chassis.subnotebook",
                              "chassis.handheld", "chassis.tablet", "chassis.convertible",
                              "chassis.detachable"))

CLASS_HOST_BRIDGE = 0x060000
CLASS_ISA_BRIDGE = 0x060100
# Modern Intel chipsets present themselves as an eSPI controller, which the
# kernel classifies like the old ISA bridge.
CHIPSET_CLASSES = (CLASS_ISA_BRIDGE,)

# "H510 Chipset eSPI Controller" -> "H510"; "B550 LPC Bridge" -> "B550".
_CHIPSET_MODEL = re.compile(
    r"\b([A-Z]{1,3}\d{2,4}[A-Z]*)\b(?=.*(chipset|lpc|espi|isa))", re.IGNORECASE
)
# Older pci.ids files put it last: «LPC Controller/eSPI Controller (H670)».
_CHIPSET_MODEL_LAST = re.compile(
    r"(?:chipset|lpc|espi|isa).*\(([A-Z]{1,3}\d{2,4}[A-Z]*)\)\s*$", re.IGNORECASE
)


# «500 Series Chipset Family On-Package eSPI Controller»: a family.
_CHIPSET_FAMILY = re.compile(r"\b(\d{3} Series)\s+Chipset\b", re.IGNORECASE)


# On AM4 and AM5 the LPC bridge on bus 0 is the FCH inside the processor,
# named the same on every board, so the board's name gives the chipset
# («B550M» is a microATX B550). The list is closed on purpose: a letter and
# three digits can also be a laptop («Aspire A515-45»), and a missing
# chipset explained beats one made up.
_AMD_CHIPSETS = ("A320", "B350", "X370", "B450", "X470", "A520", "B550", "X570",
                 "A620", "B650", "X670", "B840", "B850", "X870",
                 "X399", "TRX40", "TRX50", "WRX80", "WRX90")
_CHIPSET_IN_BOARD_NAME = re.compile(rf"\b({'|'.join(_AMD_CHIPSETS)})(E\b)?")
AMD = "Advanced Micro Devices"


def chipset_from_board_name(board: Optional[str]) -> Optional[str]:
    """The AMD chipset in a board's name, if there is one."""
    match = _CHIPSET_IN_BOARD_NAME.search(board or "")
    return match.group(1) + (match.group(2) or "") if match else None


def chipset(bridge: Optional[tuple[str, str]], board: Optional[str]) -> Optional[str]:
    """«Intel H510», «AMD X570», or nothing if nobody says.

    `bridge` is pci.ids's maker and name for the LPC/eSPI bridge. An AMD
    bridge without a model falls back to the board's name; failing that, a
    PCI device's name is never taken for a chipset.
    """
    if bridge is None:
        return None
    vendor, name = bridge
    match = _CHIPSET_MODEL.search(name) or _CHIPSET_MODEL_LAST.search(name)
    model = match.group(1) if match else None
    if model is None and (family := _CHIPSET_FAMILY.search(name)):
        # A laptop's PCH names its family, not a model: «500 Series».
        model = family.group(1)
    if model is None and vendor.startswith(AMD):
        model = chipset_from_board_name(board)
    brand = "AMD" if vendor.startswith(AMD) else vendor.split()[0]
    return f"{brand} {model}" if model else None


def _on_a_root_bus(entry: pathlib.Path) -> bool:
    """Whether a PCI device sits right on a root complex's bus
    («/sys/devices/pci0000:80/0000:80:1f.0»), not behind a bridge."""
    try:
        parent = os.path.basename(os.path.dirname(os.readlink(entry)))
    except OSError:
        return False
    return re.fullmatch(r"pci[0-9a-f]{4,8}:[0-9a-f]{2}", parent) is not None


def _dmi(field: str) -> Optional[str]:
    return clean_dmi(read_text(f"{SYS_DMI}/{field}"))


# A Dell server's SKU: two fields in one, the second the model's name again.
_SKU_AND_MODEL = re.compile(r"SKU=([^;]*);ModelName=.*", re.IGNORECASE)


def _system_sku() -> Optional[str]:
    """The system's SKU; of «SKU=NotProvided;ModelName=…», none."""
    sku = _dmi("product_sku")
    if sku is not None and (both := _SKU_AND_MODEL.fullmatch(sku)):
        sku = clean_dmi(both.group(1))
        return None if sku is None or sku.casefold() == "notprovided" else sku
    return sku


class DmiBoard(Provider):
    name = "dmi"
    provides = "board"
    static = True

    def available(self) -> bool:
        return os.path.isdir(sysroot.path(SYS_DMI))

    def unavailable_reason(self):
        if self.available():
            return None
        return ("board", Need.PLATFORM,
                _("prov.dmi.none"), _("prov.dmi.none.hint"))

    def collect(self, draft: Draft) -> None:
        draft.capabilities.add("dmi")
        model, chipset_full, host_bridge = self._chipset(_dmi("board_name"))
        uefi, bits = self._firmware()
        # Asked in any case: a dump keeps what is read, and the next machine
        # with one the kernel can't use has to bring it.
        in_firmware = self._tpm_in_firmware()
        tpm, offered = self._tpm(), self._tpm_offered()
        if tpm is None and offered and in_firmware:
            # An old kernel gives the device and not its version: the
            # firmware's ID is a TPM 2.0's.
            tpm = "TPM 2.0"

        draft.board = Board(
            vendor=_dmi("board_vendor"),
            name=_dmi("board_name"),
            version=_dmi("board_version"),

            bios_vendor=_dmi("bios_vendor"),
            bios_version=_dmi("bios_version"),
            bios_date=_dmi("bios_date"),
            bios_release=_dmi("bios_release"),

            firmware_uefi=uefi,
            firmware_bits=bits,
            secure_boot=self._secure_boot(),
            tpm_version=tpm,
            tpm_unused=None if tpm or offered else in_firmware,
            tpm_offered=offered,

            chipset=model,
            chipset_full=chipset_full,
            chipset_on_package="on-package" in (chipset_full or "").lower(),
            host_bridge=host_bridge,

            system_vendor=_dmi("sys_vendor"),
            system_name=_dmi("product_name"),
            system_version=_dmi("product_version"),
            system_family=_dmi("product_family"),
            system_sku=_system_sku(),

            chassis_vendor=_dmi("chassis_vendor"),
            chassis=CHASSIS_TYPES.get(read_text(f"{SYS_DMI}/chassis_type") or ""),
        )

        # A virtual machine has no board to blame (QEMU declares none); the
        # board page says what it is instead.
        if not draft.board.name and not is_virtual_machine(draft):
            draft.note(
                "board.name", Need.HARDWARE,
                _("prov.dmi.noboard"), _("prov.dmi.noboard.hint"),
            )

    # -- firmware -----------------------------------------------------------

    @staticmethod
    def _firmware() -> tuple[bool, Optional[int]]:
        """Whether it booted from UEFI, and its width."""
        if not sysroot.path(EFI).is_dir():
            return False, None
        bits = read_text(str(sysroot.path(EFI) / "fw_platform_size"))
        return True, int(bits) if bits and bits.isdigit() else None

    @staticmethod
    def _secure_boot() -> Optional[bool]:
        """An EFI variable is 4 bytes of attributes followed by the value."""
        try:
            data = sysroot.path(SECURE_BOOT).read_bytes()
        except OSError:
            return None
        return bool(data[4]) if len(data) >= 5 else None

    @staticmethod
    def _tpm_in_firmware() -> Optional[str]:
        """What the firmware says of a TPM 2.0, by its ACPI device: «disabled»
        or «unused», one that is there whatever the kernel does with it; None
        where it says of none.

        That the device is listed isn't enough: many boards list it always,
        and say in its status (`_STA`, ACPI 6.5, 6.3.7) that it isn't there.
        Bit 0 is present and bit 1 enabled. Without the status, the kernel's
        own device answers: it makes one only for what is present
        (`acpi_dev_ready_for_enumeration`, drivers/acpi/scan.c, 7.0).
        """
        status = read_text(f"{TPM2_ACPI}/status")
        if status is None or not status.isdigit():
            return "unused" if os.path.isdir(sysroot.path(TPM2_PLATFORM)) else None
        bits = int(status)
        if not bits & 0b01:
            return None
        return "unused" if bits & 0b10 else "disabled"

    @staticmethod
    def _tpm_offered() -> bool:
        """Whether the kernel offers a TPM, though it may not say which."""
        return any(pathlib.Path(sysroot.path("/sys/class/tpm")).glob("tpm*"))

    @staticmethod
    def _tpm() -> Optional[str]:
        for entry in sorted(pathlib.Path(sysroot.path("/sys/class/tpm")).glob("tpm*")):
            major = read_text(str(entry / "tpm_version_major"))
            # Old kernels don't publish the major number, only a 1.x's caps.
            caps = [entry / "caps", entry / "device" / "caps"]
            if major == "2":
                return "TPM 2.0"
            if major == "1" or any(path.exists() for path in caps):
                # 1 is every TPM 1.x, 1.1b and 1.2 alike: the minor version
                # is only in the caps.
                for path in caps:
                    found = _TCG_VERSION.search(read_text(str(path)) or "")
                    if found:
                        return f"TPM {found.group(1)}"
                return "TPM 1.x"
            if major:
                return f"TPM {major}"
        return None

    # -- chipset ------------------------------------------------------------

    @staticmethod
    def _chipset(board: Optional[str] = None) -> tuple[Optional[str], Optional[str], Optional[str]]:
        """The LPC/eSPI bridge identifies the chipset; the host bridge is the
        memory controller inside the CPU.

        The bridge is on bus 0 on most boards. An Arrow Lake-S has two: the
        SoC's eSPI on bus 0 and the chipset's (Z890, B860) on a root of its
        own, `0000:80`. A bridge on another root that the system's `pci.ids`
        names wins over bus 0's; with none, bus 0's stands, as before.
        """
        if not sysroot.path(PCI_DEVICES).is_dir():
            return None, None, None

        candidates: dict[int, tuple[int, int]] = {}
        elsewhere: list[tuple[int, int]] = []
        for entry in sorted(sysroot.path(PCI_DEVICES).iterdir()):
            on_bus_0 = entry.name.startswith("0000:00:")
            if not on_bus_0 and not _on_a_root_bus(entry):
                continue
            try:
                device_class = int(read_text(str(entry / "class")) or "0", 16)
                vendor = int(read_text(str(entry / "vendor")) or "0", 16)
                device = int(read_text(str(entry / "device")) or "0", 16)
            except ValueError:
                continue
            if device_class in CHIPSET_CLASSES and not on_bus_0:
                elsewhere.append((vendor, device))
            elif device_class in CHIPSET_CLASSES and CLASS_ISA_BRIDGE not in candidates:
                candidates[CLASS_ISA_BRIDGE] = (vendor, device)
            elif (on_bus_0 and device_class == CLASS_HOST_BRIDGE
                  and CLASS_HOST_BRIDGE not in candidates):
                candidates[CLASS_HOST_BRIDGE] = (vendor, device)

        if elsewhere:
            known = pciids.lookup(elsewhere)
            if pair := next((p for p in elsewhere if p in known), None):
                candidates[CLASS_ISA_BRIDGE] = pair
        names = pciids.lookup(candidates.values())

        model = chipset_full = host = None
        if (pair := candidates.get(CLASS_ISA_BRIDGE)) and pair in names:
            chipset_full = names[pair][1]
            model = chipset(names[pair], board)
        if (pair := candidates.get(CLASS_HOST_BRIDGE)) and pair in names:
            host = names[pair][1]

        return model, chipset_full, host
