"""Every sensor of the machine, from /sys/class/hwmon.

The whole tree is walked once and gives two things: the full sensor list
the Monitor page uses, and the specific values (per-core temperature,
voltage) the CPU page needs. Two passes would read the same files twice per
sample.

Here also lives what most sets a Linux hardware monitor apart: **finding
which driver is missing**. The machine is limited not by what the program can
read but by the modules the kernel has loaded. A board without its Super I/O
module shows no fan and no voltage, and saying so is worth more than any
extra sensor.
"""

from __future__ import annotations

import dataclasses
import functools
import os
import pathlib
import re
import time
from typing import Callable, Iterable, Iterator, Optional

from .. import chip_turn, features, rawcpuid, sysroot, system_deps, thermal
from ..i18n import _
from ..model import (
    CHIPSET_CHIPS,
    DISK_VENDOR_FILLERS,
    DeviceKind,
    Disk,
    DriverHint,
    Need,
    Power,
    Sensor,
    SensorKind,
    short_brand,
)
from ..pci_address import is_pci_name
from ..processors import dies_in_order
from ..uevents import DeviceChanges, Discovery
from ..usbids import maker_string
from .base import (
    Draft,
    Provider,
    ata_identity,
    frozen_gpu,
    hwmon_label,
    is_virtual_machine,
    mean,
    read_hwmon_once,
    read_int,
    read_text,
    voltages_left_at_zero,
)
from .battery import readable_voltage
from .dmi import PORTABLE_CHASSIS

HWMON = pathlib.Path("/sys/class/hwmon")
POWER_SUPPLY = pathlib.Path("/sys/class/power_supply")

# File prefix -> (kind, divisor to the model's unit)
MEASUREMENTS: dict[str, tuple[SensorKind, float]] = {
    "temp": (SensorKind.TEMPERATURE, 1000.0),      # millidegrees
    "in": (SensorKind.VOLTAGE, 1000.0),            # millivolts
    "fan": (SensorKind.FAN, 1.0),                  # already RPM
    "power": (SensorKind.POWER, 1_000_000.0),      # microwatts
    "curr": (SensorKind.CURRENT, 1000.0),          # milliamps
    "energy": (SensorKind.ENERGY, 1_000_000.0),    # microjoules
    # GPUs publish their clocks here, in hertz. They go to megahertz, the unit
    # the tree keeps every clock in, the processor's included.
    "freq": (SensorKind.CLOCK, 1_000_000.0),
}

# Channels not named `_input`. amdgpu publishes power as `power1_average` (a
# mean over the last window, not an instant reading).
ALTERNATIVES = ("_average",)

# Which device each chip belongs to. Order matters: the first rule wins.
# amd_energy (drivers/hwmon/amd_energy.c, in Linux 5.8 to 5.12) and zenergy,
# its fork outside the kernel, count each Zen core's energy and the socket's
# («Ecore000», «Esocket0»): the processor's, not a device of their own.
CPU_CHIP = re.compile(
    r"^(coretemp|k10temp|k8temp|zenpower|cpu_thermal|fam15h_power|amd_energy|zenergy)$")
# The `*_wmi` ones are the sensors the board maker exposes through its own
# interface, next to the same board named by its Super I/O; a laptop maker's
# firmware (dell_smm, thinkpad, hp; System76's, system76_acpi.c, Linux 7.3)
# and the chipset's sensors are the machine's too.
BOARD_CHIP = re.compile(
    r"^(nct\d+|it\d+|w836\d+|f71\d+|smsc|lm\d+|nzxt|asus|acpitz|thermal|atk0110"
    r"|\w+_wmi|dell_smm|system76_acpi|thinkpad|hp$|pch_\w+|prom21_xhci)")
# Drivers that read not their own chip but another driver's, another way:
# `gigabyte_wmi` asks the board's firmware for its Super I/O's temperatures,
# which `it87` reads directly. Only what is known goes here, and even so the
# readings confirm it before they are taken as repeated.
MIRRORS = {"gigabyte_wmi": re.compile(r"^it8\d+")}
# An it87 chip on a Gigabyte board, as the out-of-tree driver names it: its
# model and the SIV of the board's layout («it8688_40050607»).
SIV_CHIP = re.compile(r"^it\d+_[0-9a-f]{8}$")
# The same chip from an it87 older than September 2026's c8d2038, which
# added the SIV to the name: «it8688».
BARE_IT87_CHIP = re.compile(r"^it\d+$")
# How far apart two readings of the same sensor, one after the other, can be:
# the chip rounds to degrees and milliseconds pass between them.
MIRROR_MARGIN = 2.0

DISK_CHIP = re.compile(r"^(drivetemp|nvme)")
# Drivers that publish the processor's TDP as a power «crit» (the kernel's
# fam15h_power documentation: «power1_crit: TDP limit»).
TDP_AS_CRIT = frozenset({"fam15h_power"})
NET_CHIP = re.compile(r"^(r8\d+|e1000|igb|ixgbe|iwlwifi|mt79|ath\d+k?)")
# The hint for a board's Super I/O chip, which is no module's name.
SUPERIO = "(Super I/O)"
# The memory modules' own sensors (the SPD hub of DDR5, the JC-42 of DDR4).
MEMORY_CHIP = re.compile(r"^(spd5118|jc42)")
# Wi-Fi cards, whose sensor does not always hang from their interface.
WIFI_CHIP = re.compile(r"^(iwlwifi|mt79|ath\d+k?)")
GPU_CHIP = re.compile(r"^(amdgpu|radeon|i915|xe|nouveau)")

# Super I/O chips: without any, the board is giving no fans. ASUS's ATK0110
# (`atk0110`, drivers/hwmon/asus_atk0110.c) and `asus_wmi_sensors` are the
# board's Super I/O read through its firmware: its driver would read the
# same again. Not `asusec` (asus-ec-sensors), the embedded controller's few
# readings, nor `asus` (eeepc-wmi).
SUPERIO_CHIPS = re.compile(
    r"^(nct\d+|it\d+|w836\d+|f71\d+|smsc|nzxt|asus_wmi_sensors|atk0110)")

# it87's chips count the time a fan takes to go round, in 16 bits, and all of
# them on is a fan that doesn't turn: `FAN16_FROM_REG` gives 1350000 / (2 ×
# count), and 0 for 0xffff (drivers/hwmon/it87.c, Linux 6.18, and the driver
# outside the kernel, 385.7acfdb0). A counter read just short of the end gives the least
# it can say, 10 RPM: on a still fan or an empty header, now and then. With
# the older 8-bit counters nothing gives 10.
IT87_CHIPS = re.compile(r"^it8\d")
IT87_SLOWEST_RPM = 1350000 // (2 * 0xfffe)

_CORE_LABEL = re.compile(r"^Core\s+(\d+)$", re.IGNORECASE)
_PACKAGE_LABEL = re.compile(r"^(Package id \d+|Tdie|Tctl|CPU Temperature)$", re.IGNORECASE)
_VCORE_LABEL = re.compile(r"(vcore|cpu\s*v(core|oltage)|vid)", re.IGNORECASE)
_PACKAGE_NUMBER = re.compile(r"^Package id (\d+)$")
_CORETEMP_DEVICE = re.compile(r"^coretemp-coretemp\.(\d+)$")


def coretemp_zones(sensors: Iterable[Sensor]) -> dict[str, int]:
    """The die each coretemp device reads, as the kernel numbers them
    (`processors`), by the device in its sensors' keys: it is in its «Package
    id N», and in its name, for the processors with no sensor of the package."""
    zones = {}
    for sensor in sensors:
        if sensor.chip != "coretemp":
            continue
        device = sensor.key.rpartition("/")[0]
        if match := _PACKAGE_NUMBER.match(sensor.chip_label or ""):
            zones[device] = int(match.group(1))
        elif match := _CORETEMP_DEVICE.match(device):
            zones.setdefault(device, int(match.group(1)))
    return zones


def coretemp_dies(draft: Draft, sensors: Iterable[Sensor]) -> dict[str, tuple[int, int]]:
    """The package and die each coretemp device reads, by the device in its
    sensors' keys. None at all where that isn't certain: also with a number
    past the dies there are, which says that one is off, and that those after
    it aren't where their number says."""
    dies = dies_in_order(draft.dies) or []
    zones = coretemp_zones(sensors)
    if any(zone >= len(dies) for zone in zones.values()):
        return {}
    return {device: dies[zone] for device, zone in zones.items()}


# What an ACPI thermal zone the firmware declares and connects to nothing
# returns: always the same number, measured by nobody. Tenths of kelvin
# written in the table (2900, 3010 and 3030; and 2832, 10.0 °C, an HP's
# second zone beside its 27.8 with the processor at 49).
ACPI_ZONES_CHIP = "acpitz"
# The fan the firmware describes (ACPI PNP0C0B), by its hwmon's name in
# `drivers/acpi/fan_hwmon.c`.
ACPI_FAN_CHIP = "acpi_fan"
FILLER_VALUES = frozenset((10.0, 16.8, 27.8, 29.8))
# A zone whose critical trip point is below this is no measurement, whatever
# it reads: no running machine would shut down there. A Gigabyte X570's three
# zones read 16.8 °C with their critical point at 20.8.
FIRMWARE_CRITICAL_BELOW_C = 45.0

# k10temp's `temp1_crit` before Zen is the part's own HTC limit, unless its
# 7-bit field is all ones (0x7f × 0.5 + 52 °C): a field nobody filled. The
# driver shows it when the chip has HTC, not when it is set (k10temp.c,
# Linux 6.18).
K10TEMP_HTC_FIELD_FULL_C = 0x7F * 0.5 + 52
THERMAL_ZONES = "/sys/class/thermal"
FIRST_BMC = "/sys/devices/platform/ipmi_bmc.0"
# The zones, and the trip points of each, asked for: a machine has a handful.
MAX_THERMAL_ZONES = 64
MAX_TRIP_POINTS = 16


def _zones_with_a_filler_critical(chip: str) -> frozenset[str]:
    """The channels («temp1») of an ACPI zones chip whose zone declares a
    critical trip point below FIRMWARE_CRITICAL_BELOW_C. The kernel gives one
    hwmon device per zone type, with a tempN per zone of that type in the
    order of their numbers. A zone that publishes no critical point is left
    as it is."""
    # Asked zone by zone, not by listing the folder: a dump that only checked
    # it would list it empty, and its zones would read as none.
    base = pathlib.Path(sysroot.path(THERMAL_ZONES))
    zones = [base / f"thermal_zone{number}" for number in range(MAX_THERMAL_ZONES)
             if read_text(str(base / f"thermal_zone{number}" / "type")) == chip]
    fixed = set()
    for index, zone in enumerate(zones, 1):
        for trip in range(MAX_TRIP_POINTS):
            if read_text(str(zone / f"trip_point_{trip}_type")) != "critical":
                continue
            critical = read_int(str(zone / f"trip_point_{trip}_temp"))
            if critical is not None and 0 < critical < FIRMWARE_CRITICAL_BELOW_C * 1000:
                fixed.add(f"temp{index}")
    return frozenset(fixed)


def _is_filler(sensor: Sensor) -> Optional[bool]:
    """Whether a temperature is a number nobody measured; None for chips
    that give no such number.

    A Super I/O gives zero or below for an input the board never wired (an
    AUXTIN at −1 °C, the PCH readings the firmware never passes on at 0), a
    GPU's driver gives 0 for a sensor the card lacks, and thinkpad_acpi
    publishes every slot of the embedded controller's table, at 0 where no
    probe is behind it. Nothing inside a running computer is at or below
    freezing.
    """
    if sensor.kind is not SensorKind.TEMPERATURE:
        return None
    if sensor.chip == ACPI_ZONES_CHIP:
        return sensor.value in FILLER_VALUES
    if (SUPERIO_CHIPS.match(sensor.chip) or GPU_CHIP.match(sensor.chip)
            or sensor.chip == THINKPAD_EC_CHIP):
        return sensor.value <= 0
    return None


# The name thinkpad_acpi gives its hwmon (thinkpad_acpi.c).
THINKPAD_EC_CHIP = "thinkpad"


# The CPU's chips, by preference: the first ones measure the die.
CPU_CHIPS = ("coretemp", "k10temp", "zenpower", "cpu_thermal", "k8temp", "acpitz")

# Where an AMD's k10temp reads: the data fabric's function 3, at 00:18.3.
K10TEMP_NODE = "/sys/devices/pci0000:00/0000:00:18.3"
_PCI_ALIAS = re.compile(r"pci:v0000([0-9A-Fa-f]{4})d0000([0-9A-Fa-f]{4})")
PciIds = frozenset[tuple[int, int]]


def _pci_ids(aliases: Iterable[str]) -> PciIds:
    return frozenset((int(m.group(1), 16), int(m.group(2), 16))
                     for alias in aliases if (m := _PCI_ALIAS.match(alias)))


@functools.lru_cache(maxsize=8)
def _kernel_pci_ids(folder: str, module: str) -> tuple[Optional[PciIds], Optional[PciIds]]:
    """The (vendor, device) pairs `module` declares in the running kernel's
    tables at `folder` (/lib/modules/RELEASE): as a module it can load
    (modules.alias, «alias pci:v…d… k10temp» lines) and built into it
    (modules.builtin.modinfo, NUL-separated «k10temp.alias=pci:v…d…»
    entries). Each None if its file can't be read. They come with each
    kernel: what they hold is what that kernel knows."""
    def read(name: str) -> Optional[str]:
        try:
            return pathlib.Path(folder, name).read_text(errors="replace")
        except OSError:
            return None

    loadable, built_in = read("modules.alias"), read("modules.builtin.modinfo")
    return (
        None if loadable is None else _pci_ids(
            parts[1] for line in loadable.splitlines()
            if len(parts := line.split()) == 3 and parts[0] == "alias" and parts[2] == module),
        None if built_in is None else _pci_ids(
            entry.partition("=")[2] for entry in built_in.split("\0")
            if entry.startswith(f"{module}.alias=")),
    )


def _k10temp_state(draft: Draft) -> Optional[tuple[str, str]]:
    """What the running kernel says of an AMD processor's 00:18.3, where
    k10temp would read its temperature, when no driver is bound to it:
    ("unknown", "1022:114b") when the kernel has k10temp, as a module or
    built in, and k10temp has no alias for it; ("loadable", id) when k10temp
    is a module with its alias. None otherwise, and nothing is supposed: a
    driver bound, not an AMD, k10temp built in and knowing it, or a kernel
    whose tables can't be read or don't bring k10temp at all."""
    if not any(entry.get("vendor") == "AMD" for entry in draft.types.values()):
        return None
    if (read_text(f"{K10TEMP_NODE}/vendor") or "").lower() != "0x1022":
        return None
    if os.path.exists(sysroot.path(f"{K10TEMP_NODE}/driver")):
        return None
    try:
        device = int(read_text(f"{K10TEMP_NODE}/device") or "", 16)
    except ValueError:
        return None
    release = sysroot.uname().get("release")
    if not release:
        return None
    loadable, built_in = _kernel_pci_ids(str(sysroot.path(f"/lib/modules/{release}")),
                                         "k10temp")
    pair, name = (0x1022, device), f"1022:{device:04x}"
    if loadable and pair in loadable:
        return "loadable", name
    if built_in and pair in built_in:
        return None
    # k10temp is in that kernel, as a module or built in, without this one.
    if loadable or built_in:
        return "unknown", name
    return None


def is_board_chip(chip: str) -> bool:
    """Whether `device_for` gives this chip the board's kind: its own, and
    those no pattern names."""
    if CPU_CHIP.match(chip):
        return False
    return bool(BOARD_CHIP.match(chip)) or not (
        any(pattern.match(chip) for pattern in (DISK_CHIP, GPU_CHIP, NET_CHIP, MEMORY_CHIP))
        or _power_supply_kind(chip))


def device_names(draft: Draft) -> tuple[str, str]:
    """The processor's and the board's names in the sensor tree."""
    cpu_name = short_brand(draft.types[next(iter(draft.types), "")].get("brand")
                           if draft.types else None)
    return cpu_name, draft.board.display_name or _("board.unnamed")


def device_for(chip: str, entry: pathlib.Path, cpu_name: str, board_name: str,
               gpu_names: Optional[dict[str, str]] = None) -> tuple[str, str, str]:
    """Which tree device this chip hangs from, and its kind.

    The name matters: a tree saying "coretemp" and "nct6683" makes one know
    what each thing is; one saying the processor's and the board's names
    reads by itself, as HWMonitor and HWiNFO do.

    The kind comes from here too: it is the same decision. With only the name
    returned, the tree had to work the kind out again by comparing strings.

    And its key, built from the same raw things as its name and never from
    the name, which is in the interface's language: the tree groups by it.
    """
    if CPU_CHIP.match(chip):
        return cpu_name, DeviceKind.CPU, "cpu"
    if BOARD_CHIP.match(chip):
        return board_name, DeviceKind.BOARD, "board"
    if DISK_CHIP.match(chip):
        disk = _disk_name(entry)
        return disk or _("sensor.dev.storage"), DeviceKind.DISK, f"disk:{disk or ''}"
    if GPU_CHIP.match(chip):
        # The real name when known: «amdgpu» says nothing on a machine with
        # two GPUs, and with one it still makes one know the driver.
        slot = _pci_slot(entry) or ""
        if entry_name := (gpu_names or {}).get(slot):
            return entry_name, DeviceKind.GPU, f"gpu:{slot}"
        return _("sensor.dev.gpuchip").format(chip=chip), DeviceKind.GPU, f"gpu-chip:{chip}"
    if NET_CHIP.match(chip):
        if interface := _net_iface(entry):
            return _("sensor.dev.net").format(chip=interface), DeviceKind.NETWORK, f"net:{interface}"
        # An iwlwifi sensor read «Network (iwlwifi_1)»: without its
        # interface, what it is and not the driver's name.
        wifi = bool(WIFI_CHIP.match(chip))
        backup = _("sensor.dev.wifi") if wifi else render_chip(chip)
        return (_("sensor.dev.net").format(chip=backup), DeviceKind.NETWORK,
                f"net-chip:{'wifi' if wifi else chip}")
    if MEMORY_CHIP.match(chip):
        return _("sensor.mem"), DeviceKind.MEMORY, "memory"
    if (supply := _power_supply_kind(chip)):
        return _power_supply_name(chip), DeviceKind.POWER, _power_supply_key(*supply)
    if chip == ACPI_FAN_CHIP:
        # The fan the firmware describes, apart: under the machine's name a
        # ThinkPad had two «Fan 1», this one and `thinkpad`'s, which may be
        # the same fan read twice.
        return _("sensor.dev.acpi_fan"), DeviceKind.BOARD, "acpi-fan"
    if chip in DRIVER_DEVICES:
        return _(DRIVER_DEVICES[chip]), DeviceKind.BOARD, f"chip:{chip}"
    return chip, DeviceKind.BOARD, f"chip:{chip}"


# What a laptop publishes as a sensor chip, raw unless translated.
# `ucsi_source_psy_USBC000:001` is the kernel's name for the USB-C port that
# negotiates charging, which nobody would recognize in the tree.
_POWER_SUPPLIES = (
    (re.compile(r"^(?:BAT|CMB)(\d*)$", re.I), "sensor.dev.battery"),
    (re.compile(r"^(?:AC|ADP)(\d*)$", re.I), "sensor.dev.adapter"),
    # No number: what follows `USBC` is an ACPI id, not the port's number.
    (re.compile(r"^(ucsi)[-_].*$", re.I), "sensor.dev.usbc"),
)
_IS_USBC = _POWER_SUPPLIES[-1][0]
_IS_BATTERY = _POWER_SUPPLIES[0][0]
# A USB-C port measures nothing. With a Power Delivery contract its voltage
# and current are the contract's; without one, ucsi gives a fixed 5 V and
# the current the Type-C link advertises, agreed by nobody (psy.c, Linux 6.18
# and 7.0). No PD contract goes above 5 A, extended range included.
CONTRACT_LABELS = {"voltage_now": "sensor.contract.voltage",
                   "current_now": "sensor.contract.current"}
USB_PD_MAX_CURRENT_UA = 5_000_000
USB_TYPEC_VSAFE5V_UV = 5_000_000


def _has_pd_contract(port: pathlib.Path) -> bool:
    """`usb_type` marks the one in use: «C [PD] PD_PPS». Where it can't be
    read, only a PD contract gives a voltage other than 5 V."""
    usb_type = read_text(str(port / "usb_type"))
    if usb_type is not None:
        return "[PD]" in usb_type
    voltage = read_int(str(port / "voltage_now"))
    return voltage is not None and voltage not in (0, USB_TYPEC_VSAFE5V_UV)


def _by_number(path: pathlib.Path) -> tuple:
    """«temp2» before «temp10»: as text, coretemp's cores came out of order
    («Core 8, 12, Package, 20…, 0, 4»)."""
    hit = re.match(r"^([a-z]+)(\d+)_", path.name)
    return (hit.group(1), int(hit.group(2))) if hit else (path.name, 0)


def render_chip(chip: str) -> str:
    from ..render import chip_name
    return chip_name(chip)


def render_bus_address(device: str) -> str:
    from ..render import bus_address
    return bus_address(device)


def _i2c_device(entry: pathlib.Path) -> Optional[str]:
    """The I2C device a hwmon chip hangs from, «0-0050»; None off the bus."""
    try:
        name = (entry / "device").resolve().name
    except OSError:
        return None
    return name if re.fullmatch(r"\d+-[0-9a-f]{4}", name) else None


def _also_in_power_supply(chip: str) -> bool:
    """Whether this hwmon chip is the same device as a power supply entry.

    On a laptop, the battery and USB-C ports hang from both places with the
    same name. The folder must exist and publish something to be read: if
    `power_supply` gave none of those three values, skipping the hwmon chip
    would lose the value instead of deduplicating it.
    """
    # hwmon writes underscores where power_supply has dashes, and leaves the
    # ones it had: «ucsi_source_psy_USBC000:001» is «ucsi-source-psy-USBC000:001»,
    # and a Snapdragon's has both, «ucsi-source-psy-pmic_glink.ucsi.01».
    for entry_name in dict.fromkeys((chip, chip.replace("_", "-"))):
        folder = sysroot.path(POWER_SUPPLY) / entry_name
        if folder.is_dir() and any((folder / field).exists()
                                    for field in ("voltage_now", "current_now", "power_now")):
            return True
    if not _IS_USBC.match(chip) or "_" not in chip.partition("psy_")[2]:
        return False
    return any(entry.name.replace("-", "_") == chip
               for entry in sysroot.path(POWER_SUPPLY).iterdir())


def _power_supply_kind(chip: str) -> Optional[tuple[str, int]]:
    """Which power supply it is: its name's key, and its number (0 for none)."""
    for pattern, key in _POWER_SUPPLIES:
        if (hit := pattern.match(chip)):
            return key, _power_supply_number(hit)
    return None


def _power_supply_number(hit: re.Match) -> int:
    suffix = hit.group(1)
    return int(suffix) + 1 if suffix.isdigit() and int(suffix) else 0


def _power_supply_key(key: str, number: int) -> str:
    return f"power:{key}:{number}"


def _power_supply_name(chip: str) -> Optional[str]:
    """«Battery» instead of «BAT0», «USB-C port» instead of the kernel's name.

    The number stays when there is one: a laptop with two batteries must tell
    them apart, and with one the number is not needed.
    """
    for pattern, key in _POWER_SUPPLIES:
        if (hit := pattern.match(chip)):
            number = _power_supply_number(hit)
            return f"{_(key)} {number}" if number else _(key)
    return None


def _pci_slot(entry: pathlib.Path) -> Optional[str]:
    """The PCI address of the device a sensor chip hangs from."""
    try:
        target = (entry / "device").resolve()
    except OSError:
        return None
    while target.name and target.name != "/":
        if is_pci_name(target.name):
            return target.name
        target = target.parent
    return None


def _net_name(entry: pathlib.Path) -> Optional[str]:
    """The network interface a sensor belongs to.

    A Realtek's temperature sensor hangs not from the card but from the MDIO
    bus that talks to the physical chip, a couple of levels down, so it climbs
    to the interface's `net/`.

    Virtual interfaces do not count. Climbing blindly reached
    `/sys/devices/virtual`, which has a `net/` too (loopback and bridges), and
    any virtual sensor's temperature ended under «Network (lo)». Stopping
    where devices end does not work either: the MDIO bus is a container
    without `uevent`, right in the middle of the good path.
    """
    interface = _net_iface(entry)
    return _("sensor.dev.net").format(chip=interface) if interface else None


def _net_iface(entry: pathlib.Path) -> Optional[str]:
    """The network interface a sensor belongs to, raw (`_net_name`)."""
    try:
        current = (entry / "device").resolve()
    except OSError:
        return None
    for _level in range(6):
        net = current / "net"
        if net.is_dir() and "/virtual/" not in f"{net}/":
            interfaces = sorted(p.name for p in net.iterdir())
            if interfaces:
                return interfaces[0]
        if current.parent == current:
            break
        current = current.parent
    return None


def _disk_name(entry: pathlib.Path) -> Optional[str]:
    """The model of the disk a temperature chip belongs to: a SATA disk's
    whole one, as Storage names it, and not the 16 characters of SCSI's."""
    if whole := ata_identity(entry / "device")[0]:
        return whole
    for candidate in (entry / "device" / "model", entry / "device" / "device" / "model"):
        if (model := read_text(str(candidate))):
            vendor = (read_text(str(candidate.parent / "vendor")) or "").strip()
            # drivetemp's SATA disk read «ATA KIOXIA-EXCERIA S».
            if vendor in DISK_VENDOR_FILLERS:
                vendor = ""
            return " ".join(f"{vendor} {model}".split())
    return None


# amdgpu's labels are the firmware's. They say something to whoever knows
# what an «sclk» is, and nothing otherwise.
GPU_LABELS = {
    "sclk": "sensor.gpucore", "mclk": "sensor.mem", "fclk": "Fabric",
    "socclk": "SoC", "vddgfx": "sensor.gpucore", "vddnb": "Northbridge",
    "vddc": "sensor.gpucore", "edge": "sensor.edge",
    "junction": "sensor.hotspot", "mem": "sensor.mem",
    "PPT": "sensor.package",
    # xe's (xe_hwmon.c): the GPU package's channel and its memory chips',
    # named as on the Graphics page («Chips de memoria»).
    "pkg": "sensor.package", "vram": "gpu.sensor.memtemp",
}


# dell_smm's labels, fixed in the driver (dell-smm-hwmon.c) and in English.
DELL_SMM_LABELS = {
    "GPU": "sensor.dell.gpu", "SODIMM": "sensor.dell.sodimm", "Other": "sensor.dell.other",
    "Ambient": "sensor.dell.ambient", "Processor Fan": "sensor.dell.fan.cpu",
    "Motherboard Fan": "sensor.dell.fan.board", "Video Fan": "sensor.dell.fan.gpu",
    "Power Supply Fan": "sensor.dell.fan.psu", "Chipset Fan": "sensor.dell.fan.chipset",
    "Other Fan": "sensor.dell.fan.other",
}

# corsair-psu's labels, fixed in the driver (drivers/hwmon/corsair-psu.c, as
# the module of Linux 7.3.8 carries them) in its own shorthand: what each
# reads, and the rail after it («v_out +12v»). And the decimals each takes:
# the mains input in whole volts (230 V), an output in hundredths (12.13 V);
# the others keep their kind's.
CORSAIR_PSU_CHIP = "corsairpsu"
CORSAIR_PSU_LABELS = {
    "v_in": "sensor.psu.vin", "v_out": "sensor.psu.vout", "curr in": "sensor.psu.cin",
    "curr": "sensor.psu.cout", "power total": "sensor.psu.ptotal", "power": "sensor.psu.pout",
    "vrm temp": "sensor.psu.vrm", "case temp": "sensor.psu.case", "psu fan": "sensor.psu.fan",
}
CORSAIR_PSU_DECIMALS = {"v_in": 0, "v_out": 2}
_CORSAIR_PSU_RAIL = re.compile(r"^(v_out|curr|power) (\+[\d.]+)v$")
# Its id table (`corsairpsu_idtable` in corsair-psu.c, Linux 7.3): the model
# behind each of Corsair's (1b1c) USB ids, as the driver names it. These
# supplies write no product of their own, only spaces.
CORSAIR_USB_VENDOR = "1b1c"
CORSAIR_PSU_MODELS = {
    "1c03": "HX550i", "1c04": "HX650i", "1c05": "HX750i", "1c06": "HX850i",
    "1c07": "HX1000i Legacy", "1c08": "HX1200i Legacy", "1c09": "RM550i",
    "1c0a": "RM650i", "1c0b": "RM750i", "1c0c": "RM850i", "1c0d": "RM1000i",
    "1c1e": "HX1000i Series 2023", "1c1f": "HX1500i Legacy, Series 2023 and 2025",
    "1c23": "HX1200i Series 2023", "1c27": "HX1200i Series 2025",
}

# The chips no device names, named by what their driver says it is in its own
# source (MODULE_DESCRIPTION): a driver's name is no device's. corsair-psu.c
# and cros_ec_hwmon.c, Linux 7.3. steamdeck-hwmon.c is in Valve's
# linux-neptune kernel, not upstream: «Steam Deck EC sensors driver», checked
# with modinfo and sysfs on SteamOS's 6.16.12-valve23.
CROS_EC_CHIP = "cros_ec"
STEAMDECK_EC_CHIP = "steamdeck_hwmon"
# «Dell WMI sensor driver» (dell-wmi-ddv.c, modinfo on Linux 7.3.8): beside
# dell_smm it reads the same embedded controller another way, so it stays a
# device of its own rather than repeating the board's readings in them.
DELL_DDV_CHIP = "dell_ddv"
# Two drivers for a Surface's «Surface Aggregator Module (embedded
# controller)» (SENSORS_SURFACE_TEMP in drivers/hwmon/Kconfig, Linux 7.4).
SURFACE_FAN_CHIP = "surface_fan"
SURFACE_THERMAL_CHIP = "surface_thermal"
# A Qualcomm laptop's, one for each speaker: «WSA8840/WSA8845/WSA8845H smart
# speaker amplifier», and the WSA8830 to WSA8835 before it (Documentation/
# devicetree/bindings/sound/qcom,wsa8840.yaml and qcom,wsa883x.yaml, Linux 7.4).
WSA883X_CHIP = "wsa883x"
WSA884X_CHIP = "wsa884x"
DRIVER_DEVICES = {CORSAIR_PSU_CHIP: "sensor.dev.corsairpsu", CROS_EC_CHIP: "sensor.dev.cros_ec",
                  STEAMDECK_EC_CHIP: "sensor.dev.steamdeck_ec",
                  DELL_DDV_CHIP: "sensor.dev.dell_ddv",
                  SURFACE_FAN_CHIP: "sensor.dev.surface_fan",
                  SURFACE_THERMAL_CHIP: "sensor.dev.surface_thermal",
                  WSA883X_CHIP: "sensor.dev.speaker_amp", WSA884X_CHIP: "sensor.dev.speaker_amp"}
# The embedded controllers among them: a chip apart from the processor that
# publishes what the firmware reads (`render.ec_tip`).
EC_CHIPS = frozenset((CROS_EC_CHIP, STEAMDECK_EC_CHIP, SURFACE_FAN_CHIP, SURFACE_THERMAL_CHIP))
# Drivers that read the whole machine's fans through its maker's firmware
# (dell-smm-hwmon, hp-wmi-sensors, thinkpad_acpi, system76_acpi, Linux 7.3):
# a machine whose fans come from one has no Super I/O left to load.
FIRMWARE_FAN_CHIPS = EC_CHIPS | frozenset(("dell_smm", "hp", "thinkpad", "system76_acpi"))
# steamdeck-hwmon's labels, written in the driver itself (`*str = "System
# Fan"` and the other three), not given by the firmware. cros_ec's come from
# the EC's firmware (EC_CMD_TEMP_SENSOR_GET_INFO) and stay as they are.
STEAMDECK_EC_LABELS = {
    "System Fan": "sensor.steamdeck.fan", "Battery Temp": "sensor.steamdeck.battery",
    # The USB-C PD contract, named as the charger's elsewhere (`CONTRACT_LABELS`).
    "PD Contract Voltage": "sensor.contract.voltage",
    "PD Contract Current": "sensor.contract.current",
}


def _corsair_psu_label(label: str) -> tuple[Optional[str], Optional[int]]:
    """A corsair-psu label in words («Salida +12 V») and its decimals; the
    label as it is when the driver writes one this table doesn't know."""
    if match := _CORSAIR_PSU_RAIL.match(label):
        what, rail = match.groups()
        return (_(CORSAIR_PSU_LABELS[what]).format(rail=f"{rail} V"),
                CORSAIR_PSU_DECIMALS.get(what))
    if label in CORSAIR_PSU_LABELS:
        return _(CORSAIR_PSU_LABELS[label]), CORSAIR_PSU_DECIMALS.get(label)
    return None, None


# corsair-cpro (Commander PRO, the 1000D's controller). Its fan labels are
# written by the driver (`get_fan_cnct` in corsair-cpro.c, Linux 7.3.8) from
# the type the device reports for each connector: «fan5 4pin», «fan5 3pin» or
# «fan5 other»; an empty connector isn't published at all (`ccp_is_visible`).
# Its three voltages have no label; Documentation/hwmon/corsair-cpro.rst
# (7.3.8) says what each reads: in0 SATA 12 V, in1 SATA 5 V, in2 SATA 3.3 V.
CORSAIR_CPRO_CHIP = "corsaircpro"
_CORSAIR_CPRO_FAN = re.compile(r"^fan(\d+) (3pin|4pin|other)$")
CORSAIR_CPRO_FANS = {"3pin": "sensor.cpro.fan.3pin", "4pin": "sensor.cpro.fan.4pin",
                     "other": "sensor.cpro.fan.other"}
CORSAIR_CPRO_VOLTAGES = {"0": "sensor.cpro.sata12", "1": "sensor.cpro.sata5",
                         "2": "sensor.cpro.sata3v3"}


def _friendly(chip: str, prefix: str, index: str, label: Optional[str]) -> str:
    if label:
        if GPU_CHIP.match(chip):
            return _(GPU_LABELS.get(label, label))
        if chip == "dell_smm" and label in DELL_SMM_LABELS:
            return _(DELL_SMM_LABELS[label])
        if chip == CORSAIR_PSU_CHIP:
            return _corsair_psu_label(label)[0] or label
        if chip == CORSAIR_CPRO_CHIP and (fan := _CORSAIR_CPRO_FAN.match(label)):
            return _(CORSAIR_CPRO_FANS[fan.group(2)]).format(n=fan.group(1))
        if chip == STEAMDECK_EC_CHIP and label in STEAMDECK_EC_LABELS:
            return _(STEAMDECK_EC_LABELS[label])
        # NVMe's overall temperature is labelled in English by the kernel.
        if DISK_CHIP.match(chip) and label == "Composite":
            return _("sensor.nvme.composite")
        return label
    if CHIPSET_CHIPS.match(chip) and prefix == "temp":
        return _("sensor.chipset")
    # i915's one temperature, unlabelled, is the GPU package's: hwm_temp_read
    # reads PCU_PACKAGE_TEMPERATURE (i915_hwmon.c, Linux 6.13). Named as on
    # the Graphics page.
    if chip == "i915" and prefix == "temp" and index == "1":
        return _("sensor.package")
    # drivetemp's one temperature is the drive's, «Current drive temperature»
    # (Documentation/hwmon/drivetemp.rst): named as an NVMe's.
    if chip == "drivetemp" and prefix == "temp":
        return _("sensor.nvme.composite")
    if chip == CORSAIR_CPRO_CHIP and prefix == "in" and index in CORSAIR_CPRO_VOLTAGES:
        return _(CORSAIR_CPRO_VOLTAGES[index])
    # A thermal zone's one temperature, by its zone's name: the board's device
    # tree calls «cpu-thermal» the processor's (bcm283x.dtsi), in the form
    # Documentation/devicetree/bindings/thermal/thermal-zones.yaml asks for.
    if chip == "cpu_thermal" and prefix == "temp":
        return _("sensor.cpu")
    fallback = {
        "temp": "sensor.temp", "in": "sensor.voltage", "fan": "sensor.fan",
        "power": "sensor.power", "curr": "sensor.current",
        "energy": "sensor.energy",
    }
    return f"{_(fallback.get(prefix, prefix))} {index}"


# How far a threshold of each kind can reasonably go. Chips leave unused
# fields as they come and the kernel returns them: an NVMe published «high =
# 65261.85 °C», 0xFFFF in kelvin, a factory value nobody filled. Unfiltered,
# half the sensors would have a limit no board reaches, and an alarm that
# never fires is as useless as none.
CAPS = {
    SensorKind.TEMPERATURE: 200.0,      # °C
    SensorKind.VOLTAGE: 30.0,           # V
    SensorKind.FAN: 30_000.0,           # RPM
    SensorKind.POWER: 2_000.0,          # W
    SensorKind.CURRENT: 200.0,          # A
    SensorKind.USAGE: 100.0,            # %
}


_NVME_NAMESPACE = re.compile(r"nvme\d+n\d+")


def _disk_block(entry: pathlib.Path) -> Optional[str]:
    """The drive a disk's temperature chip hangs from, as Storage names it:
    the namespace under an NVMe controller («nvme0n1»), the block device
    under a SATA one («sda»)."""
    device = entry / "device"
    for found in sorted(device.glob("block/*")):
        return found.name
    for found in sorted(device.glob("nvme*")):
        if _NVME_NAMESPACE.fullmatch(found.name):
            return found.name
    return None


def _device_name(entry: pathlib.Path) -> str:
    """The name of the device a hwmon hangs from («nvme1», «2:0:0:0»), or
    its own if it hangs from none."""
    try:
        return (entry / "device").resolve(strict=True).name
    except OSError:
        return entry.name


def _usb_name(entry: pathlib.Path) -> Optional[str]:
    """What the USB device a chip hangs from writes of itself, its maker and
    product («Corsair Commander PRO»), as Devices names it; None off USB or
    when it writes no product."""
    # A HID chip's device is the HID one, under the USB device's interface:
    # the USB device is a few folders up, the first with an idVendor.
    folder = entry / "device"
    for _level in range(4):
        if read_text(str(folder / "idVendor")) is not None:
            product = read_text(str(folder / "product"))
            if not product:
                return None
            maker = maker_string(read_text(str(folder / "manufacturer")))
            return f"{maker} {product}" if maker else product
        folder = folder / ".."
    return None


def _driver_model(entry: pathlib.Path, chip: str) -> Optional[str]:
    """The model a driver's own id table gives the USB device a chip hangs
    from («Corsair RM1000i»), for one that writes no product; None if the
    table doesn't have it."""
    if chip != CORSAIR_PSU_CHIP:
        return None
    folder = entry / "device"
    for _level in range(4):
        if (vendor := read_text(str(folder / "idVendor"))) is not None:
            model = CORSAIR_PSU_MODELS.get(read_text(str(folder / "idProduct")) or "")
            return f"Corsair {model}" if vendor == CORSAIR_USB_VENDOR and model else None
        folder = folder / ".."
    return None


# A USB device's folder: its bus, then its chain of ports («6-8.2.3»). The
# name only gives the ports once the folder is known to be a USB device: an
# I2C device's («10-0050») has the same shape.
_USB_PORTS = re.compile(r"^\d+-([\d.]+)$")
# What a device's folder publishes, by bus, where its `subsystem` link isn't
# there: a USB device its idVendor and a USB interface its bInterfaceNumber,
# a HID device its report_descriptor, a PCI device its class.
_BUS_FILES = {"usb": ("idVendor", "bInterfaceNumber"), "hid": ("report_descriptor",),
              "pci": ("class",)}


def _bus(folder: pathlib.Path) -> Optional[str]:
    """The bus a device's folder is on («usb», «hid», «pci», «i2c»…): what
    its `subsystem` link says, or else what it publishes; None if neither."""
    try:
        return os.readlink(folder / "subsystem").rsplit("/", 1)[-1]
    except OSError:
        pass
    return next((bus for bus, files in _BUS_FILES.items()
                 if any((folder / name).is_file() for name in files)), None)


def _usb_path(entry: pathlib.Path) -> Optional[str]:
    """Where the USB device a chip is plugged, as udev names it in
    ID_PATH_WITH_USB_REVISION (src/udev/udev-builtin-path_id.c, seen on
    systemd 259): its controller's PCI address, its root hub's USB version,
    its chain of ports and the interface the chip hangs from
    («pci-0000:0d:00.0-usbv2-0:8.1:1.0»). None off USB.

    Pins and folded branches are kept by key. A HID device's name
    («0003:1B1C:0C10.0010») carries a counter dealt on each connection, and
    the USB bus number («6» in «6-8.1») follows the order the controllers
    started in: either could hand one board's key to another after a reboot.
    This stays while the cables stay in their ports. The version tells apart
    the USB 2 and USB 3 buses every xHCI controller has: port 8 is on both,
    and plain ID_PATH gives them one path."""
    try:
        device = (entry / "device").resolve(strict=True)
    except OSError:
        return None
    folders = iter((device, *device.parents))
    # Up to its USB device, only one HID device and the USB device's
    # interface, which goes in the path as udev writes it («…-0:8.1:1.0»):
    # two chips on two interfaces of one device stay apart. Anything else (a
    # dock's SCSI disk, an I2C chip behind a USB bridge, a HID device under
    # another, as a receiver's paired devices) is a device of its own below
    # it, which this path doesn't tell apart from its siblings.
    interface = ""
    hid = False
    for folder in folders:
        bus = _bus(folder)
        if bus == "usb" and (match := _USB_PORTS.match(folder.name)):
            ports, root = match.group(1), folder
            break
        if bus == "hid" and not hid and not interface:
            hid = True
        elif bus == "usb" and ":" in folder.name and not interface:
            interface = ":" + folder.name.split(":", 1)[1]
        else:
            return None
    else:
        return None
    # Then hubs up to the root hub, the last USB folder, and its controller.
    for folder in folders:
        if _bus(folder) == "usb":
            root = folder
            continue
        # Not on PCI: a platform controller (ARM, or the two behind one PCI
        # function on a Raspberry Pi 5), which udev names «platform-…». The
        # device's own name tells it apart until a dump shows one.
        if _bus(folder) != "pci":
            return None
        # « 2.00»: only the major number. Seen on USB 2 only (no USB 3
        # device was at hand); the root hub's version is what udev reads.
        # Dumps made before this read don't keep it: there, udev's plain
        # ID_PATH, without the version.
        major = (read_text(str(root / "version")) or "").split(".")[0].strip()
        bus = f"usbv{major}" if major.isdigit() else "usb"
        return f"pci-{folder.name}-{bus}-0:{ports}{interface}"
    return None


def _numbered_alike(chips: list) -> list:
    """Two boards told apart by their device but alike in name (two Commander
    PRO) are numbered by where they're plugged, which a reboot keeps:
    «… 1», «… 2»."""
    # By number, not as text: port 10 comes after port 9.
    apart = sorted((c for c in chips if c.key.startswith("chip:") and "#" in c.key),
                   key=lambda c: [int(p) if p.isdigit() else p
                                  for p in re.split(r"(\d+)", c.key)])
    names = [c.device for c in apart]
    count: dict[str, int] = {}
    numbered = {}
    for chip in apart:
        if names.count(chip.device) > 1:
            count[chip.device] = count.get(chip.device, 0) + 1
            numbered[chip.key] = f"{chip.device} {count[chip.device]}"
    return [dataclasses.replace(c, device=numbered[c.key]) if c.key in numbered else c
            for c in chips]


def _plausible(reading, kind):
    """Drop a threshold outside what that kind of sensor can give."""
    if reading is None:
        return None
    cap = CAPS.get(kind)
    if cap is not None and not -cap <= reading <= cap:
        return None
    return reading


def _thresholds(kind, low, high, critical, chip=None) -> dict:
    """A sensor's three limits, cleaned of those that are not valid.

    Chips carry factory values in fields nobody set, and the kernel returns
    them. An nct6798 publishes `temp_min = 127` and `temp_max = 127` for its
    six temperatures: a board at 34 °C is then «below the minimum» and six
    alarms fire at once. A false alarm costs more trust than a right one wins.

    Fans raise no alarm: one at full speed is what load expects, and one
    stopped is too, as almost every modern card stops them at idle.

    Nor what is plugged in from outside: a USB-C port with nothing connected
    reads 0 V, below any minimum the chip declares. Zero there is not a fault,
    it is that nothing is plugged in.
    """
    if kind is SensorKind.FAN:
        return {"low": None, "high": None, "critical": None}
    if _power_supply_kind(chip or ""):
        return {"low": None, "high": None, "critical": None}

    low = _plausible(low, kind)
    high = _plausible(high, kind)
    critical = _plausible(critical, kind)

    # A minimum above the maximum is a pair nobody filled.
    if low is not None and high is not None and low >= high:
        low = high = None

    if kind is SensorKind.TEMPERATURE:
        # Only what the part declares: without it, no limit and no colour.
        high, critical = thermal.limits(high, critical)
    return {"low": low, "high": high, "critical": critical}


# How often a chip's limits are read again. They don't change on their own:
# a different value is someone setting them, or the chip answering wrong (an
# it8688 returned in3_max as 0.468 V once, and 3.06 V every other time).
LIMITS_REFRESH_S = 60.0
_NOT_YET = object()


class _Limits:
    """A chip's limits, read at the start and again every LIMITS_REFRESH_S,
    never each sample.

    A value that differs from the known one is taken only when the next
    reading says the same: until then the known one stands, so one bad
    reading never becomes a limit and no sample alarms by it. The first
    time there is none to keep, so it is read until two readings agree, or
    there is no limit.

    Kept by the chip (`_Chip.identity`) and the file's name, not by the
    file's path: the kernel gives a gone chip's hwmonN to the next one, which
    would inherit its limits.
    """

    def __init__(self) -> None:
        self._known: dict[tuple[str, str], Optional[int]] = {}
        self._read_at: dict[tuple[str, str], float] = {}
        self._unconfirmed: dict[tuple[str, str], object] = {}

    def read(self, identity: str, path: str) -> Optional[int]:
        key = (identity, os.path.basename(path))
        now = time.monotonic()
        if key in self._known and now - self._read_at[key] < LIMITS_REFRESH_S:
            return self._known[key]
        self._read_at[key] = now
        if key not in self._known:
            self._known[key] = self._agreed(path)
            return self._known[key]
        value = read_int(path)
        if value == self._known[key]:
            self._unconfirmed.pop(key, None)
        elif self._unconfirmed.get(key, _NOT_YET) == value:
            self._known[key] = value
            del self._unconfirmed[key]
        else:
            self._unconfirmed[key] = value
        return self._known[key]

    @staticmethod
    def _agreed(path: str) -> Optional[int]:
        seen: list[Optional[int]] = []
        for _attempt in range(3):
            value = read_int(path)
            if value in seen:
                return value
            seen.append(value)
        return None


@dataclasses.dataclass(frozen=True)
class _Channel:
    """One reading of a chip: its file, and its label, which doesn't change."""
    path: str
    order: int
    label: Optional[str]


@dataclasses.dataclass(frozen=True)
class _Chip:
    """What doesn't change of a hwmon chip while it is there: what it is
    called, what it hangs from and which readings it has."""
    chip: str
    device: str
    device_kind: str
    key: str
    channels: tuple[_Channel, ...]
    # A memory module's chip: its i2c address, in its key.
    address: Optional[str] = None
    # One of several chips of one driver (two NVMe): the device it hangs
    # from, in its key, and among chipset chips, its number. A chip the
    # board doesn't claim, on USB, carries where it's plugged even alone.
    repeated_as: Optional[str] = None
    chipset_number: Optional[int] = None
    # Its name and the device it hangs from: what its limits are kept by
    # (`_Limits`), as the kernel gives a gone chip's hwmonN to the next.
    identity: str = ""
    # An ACPI zones chip's channels that are no measurement, by their zone's
    # critical point (`_zones_with_a_filler_critical`).
    firmware_fixed: frozenset[str] = frozenset()


def _identity_of(entry: pathlib.Path, chip: str) -> str:
    """A chip's name and the device it hangs from, which a new hwmonN
    number doesn't change."""
    device = entry / "device"
    where = os.path.realpath(device) if device.exists() else str(entry.resolve().parent)
    return f"{chip}@{where}"




class HwmonSensors(Provider):
    """Lists every chip and hands the CPU page what is its."""

    name = "hwmon"
    provides = "sensors"

    def __init__(self, changes: Optional[DeviceChanges] = None) -> None:
        super().__init__()
        # The chips, their devices and their readings, looked for again when
        # a hwmon chip comes or goes; the names they are given come from the
        # sample (`_chips_named`).
        self._chips = Discovery(changes, ("hwmon",), self._find_chips)
        self._naming: tuple = ()
        # Whether there is an ATA disk, for the drivetemp hint.
        self._ata_disks = Discovery(changes, ("block",), self._has_ata_disks)
        # The ACPI zones seen reading something other than the filler.
        self._live_zones: set[str] = set()
        # The (mirror driver, chip) pairs confirmed as the same reading.
        self._mirrors: set[tuple[str, str]] = set()
        # Whether each kernel module exists, asked to modinfo once: hwmon runs
        # every second, and modinfo is a new process each time.
        self._modules_found: dict[str, bool] = {}
        # Whether it has a management controller, once looked for.
        self._bmc: Optional[bool] = None
        # Whether the running kernel has k10temp for this AMD and nothing is
        # bound to it (`_k10temp_state`): its hint to load it.
        self._k10temp_loadable = False
        # The chips' limits, kept between samples.
        self._limits = _Limits()
        # Each voltage's samples in a row beyond its limits, by key.
        self._out_of_range: dict[str, int] = {}

    def available(self) -> bool:
        return sysroot.path(HWMON).is_dir()

    def unavailable_reason(self):
        if self.available():
            return None
        return ("sensors", Need.DRIVER,
                _("prov.hwmon.nochips"), _("prov.hwmon.nochips.hint"), "",
                _("prov.hwmon.nochips.detail"))

    def collect(self, draft: Draft) -> None:
        cpu_name, board_name = device_names(draft)
        # The GPUs are already listed when this runs: the order of the
        # providers in `collector.py` guarantees it. Named as every page names
        # them.
        from ..render import gpu_name
        gpu_names = {gpu["pci_slot"]: gpu_name(frozen_gpu(gpu))
                     for gpu in draft.gpus if gpu.get("pci_slot")}

        sensors = self._without_fillers(self._read_hwmon(cpu_name, board_name, gpu_names,
                                                         draft.hwmon_reads))
        sensors = self._without_repeats(sensors)
        sensors = self._with_gigabytes_names(draft, sensors)
        sensors = self._with_core_types(draft, sensors)
        sensors = self._with_their_modules(draft, sensors)
        sensors = self._with_the_sheet_maximum(draft, sensors)
        sensors = self._with_the_tdp_apart(draft, sensors)
        sensors += list(self._read_power_supplies())
        sensors = self._counted_out_of_range(sensors)
        if not sensors:
            return

        draft.capabilities.add("hwmon")
        draft.sensors.extend(sensors)
        self._fill_cpu(draft, sensors)
        laptop = draft.board.chassis in PORTABLE_CHASSIS
        draft.driver_hints.extend(self._missing_drivers(sensors, laptop=laptop, disks=draft.disks))
        if self._board_unread(sensors, laptop) and self._has_bmc():
            draft.note("sensors.bmc", Need.DATABASE, _("prov.hwmon.bmc"), _("prov.hwmon.bmc.hint"),
                       key="prov.hwmon.bmc")

    def _counted_out_of_range(self, sensors: list[Sensor]) -> list[Sensor]:
        """Each voltage with how many samples in a row it has been beyond
        its limits (`Sensor.out_of_range_samples`): one reading out of range
        doesn't alarm."""
        counts: dict[str, int] = {}
        counted = []
        for sensor in sensors:
            if sensor.kind is SensorKind.VOLTAGE:
                beyond = sensor.limits_level != thermal.OK
                counts[sensor.key] = self._out_of_range.get(sensor.key, 0) + 1 if beyond else 0
                sensor = dataclasses.replace(sensor, out_of_range_samples=counts[sensor.key])
            counted.append(sensor)
        self._out_of_range = counts
        return counted

    @staticmethod
    def _with_the_tdp_apart(draft: Draft, sensors: list[Sensor]) -> list[Sensor]:
        """fam15h_power's power «crit» is the processor's TDP: shown as that,
        and no alarm. An A8-6410 at 16.6 W, in turbo, read «1 sensor critical»
        against its 15 W."""
        kept = []
        for sensor in sensors:
            if sensor.chip in TDP_AS_CRIT and sensor.kind is SensorKind.POWER and sensor.critical:
                draft.cpu_extra["power"] = dataclasses.replace(
                    draft.cpu_extra.get("power") or Power(), tdp_w=sensor.critical)
                sensor = dataclasses.replace(sensor, critical=None)
            kept.append(sensor)
        return kept

    @staticmethod
    def _with_gigabytes_names(draft: Draft, sensors: list[Sensor]) -> list[Sensor]:
        """An it87 chip named with its SIV gets Gigabyte's name for each
        temperature and fan the driver leaves as a number: it says where the
        board's maker put them («VRM MOS», «SYS_FAN1»)."""
        from .. import db

        vendor = next(iter(draft.types.values()), {}).get("vendor_id") or ""
        # An older it87 leaves the SIV out of the chip's name: the board's,
        # by its DMI name, when the tables give that board only one.
        board_siv = (db.gigabyte_board_siv(draft.board.name or "", vendor)
                     if (draft.board.vendor or "").startswith("Gigabyte") else None)
        named = []
        for sensor in sensors:
            name = None
            chip = sensor.chip
            if board_siv and BARE_IT87_CHIP.match(chip):
                chip = f"{chip}_{board_siv}"
            if sensor.unnamed and SIV_CHIP.match(chip):
                name = db.gigabyte_channel_name(chip, sensor.key.rpartition("/")[2], vendor)
            named.append(dataclasses.replace(sensor, label=name, unnamed=False,
                                             label_from_board_table=True)
                         if name else sensor)
        return named

    @staticmethod
    def _sheet_maximum(draft: Draft) -> Optional[float]:
        """AMD's Tjmax for this exact model, from Zen 2 on, Zen 5 (1Ah)
        included: it is the model's sheet, not a register whose layout
        changed (`msr_voltage.ZEN_FAMILIES` leaves Zen 5 out on purpose).

        Before Zen 2, k10temp's Tctl can carry an offset for fan control and
        older parts' sheets give a case temperature: neither compares with
        what is read. A hypervisor's model is not looked up.
        """
        from .. import db

        if not draft.types or is_virtual_machine(draft):
            return None
        cpu = next(iter(draft.types.values()))
        family, model = cpu.get("disp_family"), cpu.get("disp_model")
        if cpu.get("vendor_id") != "AuthenticAMD" or family is None or model is None:
            return None
        if not (family >= 0x19 or (family == 0x17 and model >= 0x30)):
            return None
        row = db.amd_model(cpu.get("brand") or "")
        return thermal.limit(row.get("tjmax_c")) if row else None

    @classmethod
    def _with_the_sheet_maximum(cls, draft: Draft, sensors: list[Sensor]) -> list[Sensor]:
        """k10temp declares no limit: its temperatures warn from the sheet's."""
        if not any(s.chip == "k10temp" for s in sensors):
            return sensors
        maximum = cls._sheet_maximum(draft)
        if maximum is None:
            return sensors
        return [dataclasses.replace(s, sheet_high=maximum)
                if (s.chip == "k10temp" and s.kind is SensorKind.TEMPERATURE
                    and s.high is None and s.critical is None) else s
                for s in sensors]

    @staticmethod
    def _with_their_modules(draft: Draft, sensors: list[Sensor]) -> list[Sensor]:
        """A memory sensor named by its module: «Temperatura 1» said nothing
        of which. By the module's number where the modules are known, and by
        its chip's address always."""
        from ..model import MemoryModule, module_numbers
        addresses = {s.bus_address for s in sensors if s.bus_address}
        if not addresses:
            return sensors
        modules = draft.modules or [MemoryModule(populated=True, spd=info) for info in draft.spd]
        numbers = module_numbers(modules, addresses)
        out = []
        for sensor in sensors:
            if sensor.bus_address and sensor.kind is SensorKind.TEMPERATURE:
                where = render_bus_address(sensor.bus_address)
                number = numbers.get(sensor.bus_address)
                label = (_("sensor.mem.module").format(n=number, direccion=where)
                         if number else _("sensor.mem.address").format(direccion=where))
                sensor = dataclasses.replace(sensor, label=label)
            out.append(sensor)
        return out

    @staticmethod
    def _with_core_types(draft: Draft, sensors: list[Sensor]) -> list[Sensor]:
        """On a hybrid processor, which type of core each core sensor reads,
        and its place among that type's cores: coretemp numbers them by core
        id («Core 20»), which says neither, and lists the types mixed. They
        go P first, then E, then LP-E, each from 0."""
        types = {cpu.get("core_id"): cpu.get("type_key") for cpu in draft.logical.values()}
        if len({t for t in types.values() if t}) < 2:
            return sensors
        order = ("performance", "efficiency", "low_power")
        ranks = {core: sorted(c for c, t in types.items() if t == kind and c is not None)
                 .index(core)
                 for kind in order for core, t in types.items() if t == kind and core is not None}
        out, cores = [], []
        for sensor in sensors:
            if (sensor.chip in CPU_CHIPS
                    and (match := _CORE_LABEL.match(sensor.chip_label or ""))
                    and types.get(core := int(match.group(1))) in order):
                sensor = dataclasses.replace(sensor, core_type=types[core],
                                             core_number=ranks[core])
                cores.append(len(out))
            out.append(sensor)
        # The core sensors keep their places, and the tree's `order`, in type
        # order.
        ordered = sorted((out[i] for i in cores),
                         key=lambda s: (order.index(s.core_type), s.core_number))
        places = [(i, out[i].order) for i in cores]
        for (place, natural), sensor in zip(places, ordered):
            out[place] = dataclasses.replace(sensor, order=natural)
        return out

    # -- reading ------------------------------------------------------------

    def _without_fillers(self, found_sensors: Iterator[Sensor]) -> list[Sensor]:
        """Mark the temperatures nobody measured (`_is_filler`).

        On a laptop the ACPI zones really measure and can pass through
        27.8 °C like any other value: one seen at another number is not
        marked again, so it is remembered between samples.
        """
        out = []
        for sensor in found_sensors:
            filler = _is_filler(sensor)
            if filler is False:
                self._live_zones.add(sensor.key)
            elif filler and sensor.key not in self._live_zones:
                sensor = dataclasses.replace(sensor, placeholder=True, low=None,
                                             high=None, critical=None)
            out.append(sensor)
        return out

    def _without_repeats(self, found_sensors: list[Sensor]) -> list[Sensor]:
        """Mark the temperatures a driver repeats from another (`MIRRORS`).

        A board can show twelve temperatures that are six: the IT8688's and
        the same again through `gigabyte_wmi`. They are taken as repeated when
        both drivers publish the same number of probes reading the same as
        their pair, within two readings' margin and forgiving one. Once
        confirmed it is remembered: under load a probe can move more than the
        margin between reading one driver and the other, and the tree cannot
        gain and lose six rows every sample.
        """
        def temperatures(chip: str) -> list[Sensor]:
            return sorted((s for s in found_sensors if s.chip == chip
                           and s.kind is SensorKind.TEMPERATURE), key=lambda s: s.order)

        chips = list(dict.fromkeys(s.chip for s in found_sensors))
        repeated: dict[str, str] = {}
        for mirror, pattern in MIRRORS.items():
            own = temperatures(mirror)
            if not own:
                continue
            for chip in chips:
                if not pattern.match(chip):
                    continue
                others = temperatures(chip)
                if len(others) != len(own):
                    continue
                if (mirror, chip) not in self._mirrors:
                    # All but one: the socket's probe moves several degrees a
                    # second, and between reading one driver and the other it
                    # may not match even being the same one.
                    far = sum(1 for a, b in zip(own, others)
                                if abs(a.value - b.value) > MIRROR_MARGIN)
                    if far > (1 if len(own) >= 3 else 0):
                        continue
                    self._mirrors.add((mirror, chip))
                repeated.update({s.key: chip for s in own})
                break
        if not repeated:
            return found_sensors
        return [dataclasses.replace(s, mirror_of=repeated[s.key])
                if s.key in repeated else s for s in found_sensors]

    def _read_hwmon(self, cpu_name: str, board_name: str,
                    gpu_names: Optional[dict[str, str]] = None,
                    reads: Optional[dict] = None) -> Iterator[Sensor]:
        for found in self._chips_named(cpu_name, board_name, gpu_names or {}):
            read_limit = functools.partial(self._limits.read, found.identity)
            no_voltages = (found.device_kind == DeviceKind.GPU and bool(found.channels)
                           and voltages_left_at_zero(
                               pathlib.Path(found.channels[0].path).parent, reads))
            with chip_turn.turn(is_board_chip(found.chip)):
                parsed = [self._parse(found.chip, found.device, pathlib.Path(channel.path),
                                      channel.order, found.device_kind, found.key, reads,
                                      channel.label, read_limit) for channel in found.channels]
            for sensor in parsed:
                if sensor is None or (no_voltages and sensor.kind is SensorKind.VOLTAGE):
                    continue
                if sensor.key.split("/", 1)[1] in found.firmware_fixed:
                    sensor = dataclasses.replace(sensor, placeholder=True, low=None,
                                                 high=None, critical=None)
                if found.address:
                    # Each module's chip on its own: two had the same key.
                    sensor = dataclasses.replace(
                        sensor, key=f"{found.chip}-{found.address}/{sensor.key.split('/', 1)[1]}",
                        bus_address=found.address)
                elif found.repeated_as is not None:
                    # Two drives of one driver (two NVMe) shared their keys,
                    # and with them one row, its peak and its average. By the
                    # device each hangs from, which a reboot keeps.
                    sensor = dataclasses.replace(
                        sensor,
                        key=f"{found.chip}-{found.repeated_as}/{sensor.key.split('/', 1)[1]}")
                    if found.chipset_number and not sensor.chip_label:
                        # Two chained chipset chips: «Chipset 1» and «Chipset 2».
                        sensor = dataclasses.replace(sensor, label=_("sensor.chipset.n").format(
                            n=found.chipset_number))
                yield sensor

    def _chips_named(self, cpu_name: str, board_name: str,
                     gpu_names: dict[str, str]) -> list[_Chip]:
        """The chips, named after this sample's processor, board and cards:
        looked for again when those names change."""
        naming = (cpu_name, board_name, tuple(sorted(gpu_names.items())))
        if naming != self._naming:
            self._naming = naming
            self._chips.forget()
        return self._chips.get()

    def _find_chips(self) -> list[_Chip]:
        if not sysroot.path(HWMON).is_dir():
            return []
        cpu_name, board_name, gpu_names = self._naming
        entries = sorted(sysroot.path(HWMON).iterdir())
        names = [read_text(str(entry / "name")) for entry in entries]
        # Two disks of one model are two devices: the model alone grouped
        # them as one, with every label twice.
        models = [_disk_name(entry) for entry, chip in zip(entries, names)
                  if chip and DISK_CHIP.match(chip)]
        chips = []
        for entry, chip in zip(entries, names):
            if not chip:
                continue
            # A laptop's battery and USB-C ports show in two places: here and
            # in `/sys/class/power_supply`, with the same chip name and values.
            # power_supply's reading stays, as it carries named labels
            # («Voltage» and not «Voltage 0»): there the kernel says what each
            # file is.
            if _also_in_power_supply(chip):
                continue
            device, device_kind, key = device_for(chip, entry, cpu_name, board_name,
                                                  dict(gpu_names))
            if device_kind == DeviceKind.DISK and models.count(_disk_name(entry)) > 1:
                if block := _disk_block(entry):
                    device = f"{device} ({block})"
                key = f"{key}#{_device_name(entry)}"
            repeated = names.count(chip) > 1
            # Several boards of one driver the board doesn't claim (two
            # Commander PRO and a 1000D's controller on corsair-cpro) were one
            # device, their labels numbered across all of them. One on USB is
            # keyed by where it's plugged even alone: plugging a second in
            # would otherwise rekey the first, and lose its pins.
            usb = _usb_path(entry) if key.startswith("chip:") else None
            if usb:
                key = f"{key}#{usb}"
                device = _usb_name(entry) or _driver_model(entry, chip) or device
            elif repeated and key.startswith("chip:"):
                key = f"{key}#{_device_name(entry)}"
            files = sorted(entry.glob("*_input"), key=_by_number)
            seen = {path.name.replace("_input", "") for path in files}
            for suffix in ALTERNATIVES:
                files += [path for path in sorted(entry.glob(f"*{suffix}"), key=_by_number)
                          if path.name.replace(suffix, "") not in seen]
            same = [e for e, c in zip(entries, names) if c == chip]
            chips.append(_Chip(
                chip=chip, device=device, device_kind=device_kind, key=key,
                channels=tuple(_Channel(str(path), order, hwmon_label(path, chip))
                               for order, path in enumerate(files)),
                address=_i2c_device(entry) if device_kind == DeviceKind.MEMORY else None,
                repeated_as=usb or (_device_name(entry) if repeated else None),
                chipset_number=(same.index(entry) + 1
                                if repeated and CHIPSET_CHIPS.match(chip) else None),
                identity=_identity_of(entry, chip),
                firmware_fixed=(_zones_with_a_filler_critical(chip)
                                if chip == ACPI_ZONES_CHIP else frozenset())))
        return _numbered_alike(chips)

    @staticmethod
    def _parse(chip: str, device: str, path: pathlib.Path, order: int = 0,
               device_kind: str = DeviceKind.BOARD, device_key: str = "",
               reads: Optional[dict] = None,
               label_text: Optional[str] = None,
               read_limit: Callable[[str], Optional[int]] = read_int) -> Optional[Sensor]:
        """`read_limit` reads a limit's file: the provider's keeps them
        between samples (`_Limits`)."""
        match = re.match(r"^([a-z]+)(\d+)_(?:input|average)$", path.name)
        if match is None:
            return None
        prefix, index = match.groups()
        suffix = "_average" if path.name.endswith("_average") else "_input"
        if prefix not in MEASUREMENTS:
            return None

        raw = read_hwmon_once(reads, str(path))
        if raw is None:
            return None
        kind, divisor = MEASUREMENTS[prefix]
        if kind is SensorKind.FAN and raw == IT87_SLOWEST_RPM and IT87_CHIPS.match(chip):
            raw = 0

        def threshold(entry_name: str) -> Optional[float]:
            value = read_limit(str(path).replace(suffix, f"_{entry_name}"))
            return None if value is None else value / divisor

        high, critical = (None if thermal.from_the_driver(chip, which) else threshold(which)
                          for which in ("max", "crit"))
        if chip == "k10temp" and critical == K10TEMP_HTC_FIELD_FULL_C:
            critical = None
        return Sensor(
            key=f"{chip}/{prefix}{index}",
            chip=chip,
            device=device,
            device_kind=device_kind,
            device_key=device_key,
            label=_friendly(chip, prefix, index, label_text),
            chip_label=label_text,
            # A chipset's one temperature is named for what it is, and a
            # Commander PRO's voltages by its driver's documentation.
            unnamed=not label_text and not CHIPSET_CHIPS.match(chip) and not (
                chip == CORSAIR_CPRO_CHIP and prefix == "in" and index in CORSAIR_CPRO_VOLTAGES),
            kind=kind,
            value=round(raw / divisor, 3),
            **_thresholds(kind, threshold("min"), high, critical, chip),
            order=order,
            decimals=(_corsair_psu_label(label_text)[1]
                      if chip == CORSAIR_PSU_CHIP and label_text else None),
        )

    @staticmethod
    def _read_power_supplies() -> Iterator[Sensor]:
        """Batteries and adapters. A desktop has none; on a laptop they are
        half of what matters."""
        if not sysroot.path(POWER_SUPPLY).is_dir():
            return
        fields = (
            ("voltage_now", SensorKind.VOLTAGE, 1_000_000.0, "sensor.voltage"),
            ("current_now", SensorKind.CURRENT, 1_000_000.0, "sensor.current"),
            ("power_now", SensorKind.POWER, 1_000_000.0, "sensor.power"),
        )
        entries = sorted(sysroot.path(POWER_SUPPLY).iterdir())
        # A laptop's USB-C ports, numbered in order when there are several,
        # instead of being told apart by the kernel's name.
        ports = [e.name for e in entries if _IS_USBC.match(e.name)]
        # The kernel may call the only battery BAT1: numbered only when there
        # are several.
        batteries = [e.name for e in entries if _IS_BATTERY.match(e.name)]
        for entry in entries:
            name = entry.name
            device = _power_supply_name(name) or _("sensor.dev.power").format(n=name)
            if batteries == [name]:
                device = _("sensor.dev.battery")
            supply = _power_supply_kind(name)
            key = (_power_supply_key(*supply) if supply
                     else f"power-supply:{name}")
            if name in batteries and readable_voltage(entry) is None:
                # A pack that reads no voltage, or an impossible one: Batería
                # says it can't read it, and its 0 V and 0 A are no reading.
                continue
            if name in ports:
                # Nothing plugged in, or no contract: nothing agreed to show.
                if read_int(str(entry / "online")) == 0 or not _has_pd_contract(entry):
                    continue
                if len(ports) > 1:
                    device = f"{device} {ports.index(name) + 1}"
                    key = f"{key}#{ports.index(name) + 1}"
            for filename, kind, divisor, label in fields:
                raw = read_int(str(entry / filename))
                if raw is None:
                    continue
                if name in ports:
                    if raw == 0 or filename not in CONTRACT_LABELS:
                        continue
                    if filename == "current_now" and abs(raw) > USB_PD_MAX_CURRENT_UA:
                        continue
                    label = CONTRACT_LABELS[filename]
                yield Sensor(
                    key=f"power_supply/{name}/{filename}",
                    chip=name,
                    device=device,
                    device_kind=DeviceKind.POWER,
                    device_key=key,
                    label=_(label), kind=kind,
                    value=round(abs(raw) / divisor, 3),
                )

    # -- handing out to the CPU page ----------------------------------------

    def _fill_cpu(self, draft: Draft, sensors: list[Sensor]) -> None:
        by_chip: dict[str, list[Sensor]] = {}
        for sensor in sensors:
            by_chip.setdefault(sensor.chip, []).append(sensor)

        # A zone giving the filler number is nobody's temperature.
        chip = next((name for name in CPU_CHIPS
                     if any(not s.placeholder for s in by_chip.get(name, ()))), None)
        if chip is None:
            draft.note("cpu.temp_c", Need.DRIVER,
                       _("prov.hwmon.nocpu"),
                       _("prov.hwmon.nocpu.hint").format(
                           chips=", ".join(sorted(by_chip))))
        else:
            measuring = [s for s in by_chip[chip] if not s.placeholder]
            self._spread_temperatures(draft, measuring)
            if chip == ACPI_ZONES_CHIP:
                draft.cpu_extra["temp_acpi_zones"] = sum(
                    1 for s in measuring if s.kind is SensorKind.TEMPERATURE)
        # Without the processor's own sensor, what the running kernel says of
        # it: it doesn't know the processor yet, or k10temp is there to load.
        state = _k10temp_state(draft) if chip not in ("k10temp", "zenpower") else None
        self._k10temp_loadable = state is not None and state[0] == "loadable"
        if state is not None and state[0] == "unknown":
            draft.note("cpu.temp_c", Need.KERNEL,
                       _("prov.hwmon.k10temp.unknown").format(id=state[1]),
                       _("prov.hwmon.k10temp.unknown.why"),
                       key="prov.hwmon.k10temp.unknown",
                       title=_("prov.hwmon.k10temp.unknown.title"))

        self._pick_voltage(draft, sensors)

    @staticmethod
    def _spread_temperatures(draft: Draft, sensors: list[Sensor]) -> None:
        # With several processors, or dies, each one's cores by its own
        # sensor: a core's number repeats from one to the next, and the last
        # one's temperature was every one's. Which is whose, or None where
        # that isn't certain: those cores say none.
        several = len(set(draft.dies.values())) > 1
        whose = coretemp_dies(draft, sensors) if several else {}
        per_core: dict[object, float] = {}
        package: list[float] = []
        # `k10temp` only publishes Tdie where Tctl carries an offset for fan
        # control (20 °C on an 1800X, 27 on a Threadripper 1950X). With both,
        # the temperature is Tdie; with Tctl alone, they are the same.
        die: list[float] = []
        unlabelled: list[float] = []
        # The sensors each figure comes from, for their declared limits.
        by_role: dict[str, list[Sensor]] = {"core": [], "die": [], "package": [],
                                            "unlabelled": []}

        for sensor in sensors:
            if sensor.kind is not SensorKind.TEMPERATURE:
                continue
            label_text = sensor.chip_label or ""
            if match := _CORE_LABEL.match(label_text):
                core = int(match.group(1))
                if not several:
                    per_core[core] = sensor.value
                elif (own := whose.get(sensor.key.rpartition("/")[0])) is not None:
                    per_core[(own, core)] = sensor.value
                by_role["core"].append(sensor)
            elif label_text.lower() == "tdie":
                die.append(sensor.value)
                by_role["die"].append(sensor)
            elif _PACKAGE_LABEL.match(label_text):
                package.append(sensor.value)
                by_role["package"].append(sensor)
            else:
                unlabelled.append(sensor.value)
                by_role["unlabelled"].append(sensor)

        source = "die" if die else "package"
        package = die or package
        if package:
            # The package's own sensor, which a GPU inside it shares.
            draft.cpu_extra["package_sensor_temp_c"] = round(max(package), 1)
        if not package and not per_core:
            package = unlabelled            # single-sensor chips, like acpitz
            source = "unlabelled"
        if not package and several and not per_core and by_role["core"]:
            # Whose each core is isn't known, and which is the hottest is.
            package = [sensor.value for sensor in by_role["core"]]
            source = "core"
        # `CpuInfo.temperature_c` is the package's, or else the cores': the
        # limits are those its sensors declare.
        declared = [s for s in by_role[source if package else "core"]
                    if s.high is not None or s.critical is not None]
        if several:
            # The hottest one's, which is the temperature said.
            declared.sort(key=lambda s: s.value, reverse=True)
        if declared:
            draft.cpu_extra["temp_high_c"] = declared[0].high
            draft.cpu_extra["temp_critical_c"] = declared[0].critical
            draft.cpu_extra["temp_high_is_fans"] = thermal.max_is_fan_point(declared[0].chip)
        elif sheet := [s.sheet_high for s in by_role[source if package else "core"]
                       if s.sheet_high is not None]:
            draft.cpu_extra["temp_sheet_high_c"] = sheet[0]

        for index, cpu in draft.logical.items():
            core = cpu.get("core_id", -1)
            if (value := per_core.get((draft.dies.get(index), core) if several else core)) is not None:
                cpu["temp_c"] = value

        if package:
            draft.cpu_extra["package_temp_c"] = round(max(package), 1)

        for entry in draft.types.values():
            average = mean([draft.logical[i].get("temp_c") for i in entry.get("cpus", ())])
            if average is not None:
                entry["temp_c"] = round(average, 1)
            elif package:
                entry["temp_c"] = round(max(package), 1)

    @staticmethod
    def _pick_voltage(draft: Draft, sensors: list[Sensor]) -> None:
        for sensor in sensors:
            if sensor.kind is SensorKind.VOLTAGE and _VCORE_LABEL.search(sensor.chip_label or ""):
                for entry in draft.types.values():
                    entry["voltage_v"] = sensor.value
                return
        # With none labelled, no notice here: `msr_voltage` runs after and
        # knows whether the processor itself can give it. A notice here too
        # said two things of the same, and this one said nothing could be done.

    # -- missing drivers ----------------------------------------------------

    @staticmethod
    def _module_exists(module: str) -> bool:
        return system_deps.module_exists(module)

    def _has_bmc(self) -> bool:
        """Whether a management controller answers in this machine: the kernel
        makes its device when one does, numbered from 0
        (`__ipmi_bmc_register`, drivers/char/ipmi/ipmi_msghandler.c, Linux
        6.12). /sys/class/ipmi is there with none, once the driver is loaded.
        Asked for by its name: listing the folder, a dump that didn't list it
        would say there is none."""
        if self._bmc is None:
            self._bmc = os.path.isdir(sysroot.path(FIRST_BMC))
        return self._bmc

    def _module_found(self, module: str) -> bool:
        if module not in self._modules_found:
            self._modules_found[module] = self._module_exists(module)
        return self._modules_found[module]

    @staticmethod
    def _board_unread(sensors: list[Sensor], laptop: bool) -> bool:
        """Whether the board's own fans and voltages are missing."""
        # The machine's fans already read by its maker's firmware (cros_ec on
        # a Framework Desktop, dell_smm, hp): what the hint promises is there.
        # Not an EC beside a Super I/O (`asusec` gives an ASUS board's few
        # readings), nor a USB fan hub: the board's are still missing.
        board_fans = any(s.kind is SensorKind.FAN and s.chip in FIRMWARE_FAN_CHIPS
                         for s in sensors)
        # A Super I/O hangs from x86's I/O ports, where sensors-detect looks
        # for it: no other architecture has one to load.
        x86 = features.is_x86(rawcpuid.machine())
        return (x86 and not laptop and not board_fans
                and not any(SUPERIO_CHIPS.match(sensor.chip) for sensor in sensors))

    def _missing_drivers(self, sensors: list[Sensor], laptop: bool = False,
                         disks: Iterable[Disk] = ()) -> Iterator[DriverHint]:
        chips = {sensor.chip for sensor in sensors}
        # Where a management controller has them, there is no driver to look
        # for: `collect` says whose they are.
        if self._board_unread(sensors, laptop) and not self._has_bmc():
            yield DriverHint(
                module=SUPERIO,
                provides=_("prov.hint.superio"),
                command="sudo sensors-detect",
                caution=_("prov.hint.superio.caution"),
            )

        if self._k10temp_loadable:
            yield DriverHint(
                module="k10temp",
                provides=_("prov.hint.k10temp"),
                command="sudo modprobe k10temp",
                caution="",
            )

        if ("drivetemp" not in chips and self._ata_disks.get()
                and self._module_found("drivetemp")):
            # Disks runs before this provider: a SATA temperature already
            # here came from the SMART diagnosis, which needs permissions.
            # drivetemp would still give it without them. Behind a SAS card a
            # disk's transport isn't known, and the kernel says it is SATA by
            # its ATA information page: only whether it is there, since its
            # serial number is inside.
            sata = [disk for disk in disks if disk.transport == "sata" or (
                disk.transport is None and os.path.exists(
                    sysroot.path(f"/sys/block/{disk.name}/device/vpd_pg89")))]
            from_smart = bool(sata) and all(disk.temp_c is not None for disk in sata)
            yield DriverHint(
                module="drivetemp",
                provides=_("prov.hint.drivetemp.without_permissions" if from_smart
                           else "prov.hint.drivetemp"),
                command="sudo modprobe drivetemp",
                caution="",
                already_read=from_smart,
            )

    @staticmethod
    def _has_ata_disks() -> bool:
        block = pathlib.Path(sysroot.path("/sys/class/block"))
        if not block.is_dir():
            return False
        return any("/ata" in str(entry.resolve()) for entry in block.glob("sd?"))
