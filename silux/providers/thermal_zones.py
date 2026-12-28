"""The thermal zones a board's device tree declares: what each part of the chip
reads, from where the kernel slows it down or turns it off, and whether it is
slowing it down right now.

A zone is one probe with a name («cpu-thermal»), its trip points and what
cools it (Documentation/devicetree/bindings/thermal/thermal-zones.yaml and
Documentation/driver-api/thermal/sysfs-api.rst, Linux 7.4). Many drivers also
register a hwmon chip for it, with its name in underscores
(drivers/thermal/thermal_hwmon.c); others don't, and there the zone is the
only place the temperature is in. A hwmon chip's reading is kept, and gets
from here its place, its name and its limits.

Only where a device tree describes the machine: ACPI's zones and Intel's
package are `hwmon.py`'s. All of it reads without permissions.
"""

from __future__ import annotations

import dataclasses
import os
import re
from dataclasses import dataclass
from typing import Optional

from .. import sysroot, thermal
from ..i18n import _
from ..model import DeviceKind, HeatBrake, Sensor, SensorKind
from ..uevents import DeviceChanges, Discovery
from . import devicetree
from .base import Draft, Provider, read_int, read_text
from .hwmon import HwmonSensors, device_names

ZONES = "/sys/class/thermal"
# Asked by number, not by listing the folder: a dump that only checked the
# folder would list it empty. A Snapdragon has some forty zones; numbers are
# missing where a driver took its zone back.
MOST_NUMBERS = 256
MISSING_IN_A_ROW = 16
# The trip points of a zone, and what cools it: a handful of each.
MOST_PARTS = 32

# Whose temperature a zone gives, by its name, as the 735 names in the arm64
# boards of Linux 7.4 are written (arch/arm64/boot/dts): the processor's cores
# («cpu-thermal», «cpu0-top», «cpuss-1», «bigcore0», «littlecore», «cluster1»,
# «pwr-cluster»), but not its regulators' («bigcpu-reg»); and the whole chip's.
_CORES = re.compile(r"(?!.*-reg$)(?:(?:ap-)?cpu|(?:pwr-)?cluster|big|little)")
_WHOLE_CHIP = re.compile(r"(?:soc|package|main)\d*$")
# Parts with a name of their own, whatever cools them: a board may slow the
# processor down for its graphics', its case's or its charger's sake.
_ANOTHER_PART = re.compile(
    r"gpu|g3d|mali|apu|npu|vpu|nsp|cdsp|dsp|hvx|hmx|ddr|dram|mem|modem|mdm|wifi|wlan|wcss|rf|pa-?\d"
    r"|pm[a-z]*\d|pmic|smb|batt|charg|skin|key|cover|cam|video|display|board|pcie|usb|.*-reg$")

# What lowers the processor's clock when it heats up, by the name the kernel
# gives it: «cpufreq-cpu0», «thermal-cpufreq-0» before Linux 5.12, and
# «idle-cpu0», which makes it rest (drivers/thermal/cpufreq_cooling.c and
# cpuidle_cooling.c). A fan is another thing.
_CPU_BRAKE = re.compile(r"cpufreq-|thermal-cpufreq-|idle-cpu")
# What lowers another part's, its graphics' («devfreq-ff9a0000.gpu»).
_BRAKE = re.compile(rf"{_CPU_BRAKE.pattern}|devfreq-")

# A Qualcomm power chip with no probe to read answers this until it overheats
# (DEFAULT_TEMP in drivers/thermal/qcom/qcom-spmi-temp-alarm.c, Linux 7.4).
_QUALCOMM_POWER_CHIP = re.compile(r"pm[a-z]*\d")
QUALCOMM_NO_PROBE_C = 37.0

# The names worth a word; the rest are said as the board writes them.
_LABELS = {"cpu": "sensor.cpu", "gpu": "sensor.zone.gpu", "soc": "sensor.zone.chip",
           "package": "sensor.zone.chip"}
# And the parts that may have several, with the board's own number: «nsp0» is a
# Qualcomm's «Neural Signal Processor» (Documentation/accel/qaic/aic100.rst).
# Only what every arm64 board of Linux 7.4 names alike. An «aoss» (its
# always-on subsystem) or a «pm8550» (a power chip) stays as it is.
_PARTS = {"npu": "sensor.zone.npu", "nsp": "sensor.zone.npu", "camera": "sensor.zone.camera",
          "video": "sensor.zone.video", "mem": "sensor.zone.memory", "ddr": "sensor.zone.memory"}
_PART = re.compile(rf"({'|'.join(_PARTS)})[-_]?(\d*)")


@dataclass(frozen=True, slots=True)
class Zone:
    """One zone, found once: its files and what doesn't change."""

    type: str                       # «cpu-thermal»
    name: str                       # «cpu»
    chip: str                       # its hwmon chip's name: «cpu_thermal»
    key: str                        # its sensor's: «cpu_thermal/temp1»
    file: str
    high: Optional[float]           # from where the kernel slows something down
    critical: Optional[float]       # where it turns the machine off
    slows_cpu: bool

    @property
    def of_the_cores(self) -> bool:
        return bool(_CORES.match(self.name))

    def label(self) -> str:
        if self.name in _LABELS:
            return _(_LABELS[self.name])
        if part := _PART.fullmatch(self.name):
            return f"{_(_PARTS[part[1]])} {part[2]}".rstrip()
        return self.name

    def is_no_probe(self, celsius: float) -> bool:
        return celsius == QUALCOMM_NO_PROBE_C and bool(_QUALCOMM_POWER_CHIP.match(self.name))


@dataclass(frozen=True, slots=True)
class Found:
    zones: tuple[Zone, ...] = ()
    # The state of each thing that lowers the processor's clock: 0, not now.
    brakes: tuple[str, ...] = ()


def numbered(prefix: str):
    """The folders «…/<prefix>N» that there are, with their `type`."""
    missing = 0
    for number in range(MOST_NUMBERS):
        folder = f"{ZONES}/{prefix}{number}"
        kind = read_text(f"{folder}/type")
        if kind:
            missing = 0
            yield folder, kind
        elif (missing := missing + 1) == MISSING_IN_A_ROW:
            return


def _limits(zone: str) -> tuple[Optional[float], Optional[float], bool]:
    """From where the kernel slows something down, where it turns the machine
    off, and whether what it slows down is the processor.

    Not every «passive» trip point slows something down: only those a brake is
    tied to, which `cdevN_trip_point` says."""
    trips: list[tuple[str, Optional[float]]] = []
    for index in range(MOST_PARTS):
        kind = read_text(f"{zone}/trip_point_{index}_type")
        if kind is None:
            break
        celsius = read_int(f"{zone}/trip_point_{index}_temp")
        trips.append((kind, thermal.limit(celsius / 1000) if celsius is not None else None))
    slowing, slows_cpu = [], False
    for index in range(MOST_PARTS):
        trip = read_int(f"{zone}/cdev{index}_trip_point")
        if trip is None:
            break
        cooler = read_text(f"{zone}/cdev{index}/type") or ""
        if not _BRAKE.match(cooler):
            continue
        slows_cpu = slows_cpu or bool(_CPU_BRAKE.match(cooler))
        if 0 <= trip < len(trips) and trips[trip][1] is not None:
            slowing.append(trips[trip][1])
    critical = next((celsius for kind, celsius in trips if kind == "critical"), None)
    return *thermal.limits(min(slowing, default=None), critical), slows_cpu


def find() -> Found:
    zones: list[Zone] = []
    seen: dict[str, int] = {}
    for folder, kind in numbered("thermal_zone"):
        chip = kind.replace("-", "_")
        # hwmon gives zones of one name one chip, a channel each.
        seen[chip] = seen.get(chip, 0) + 1
        high, critical, slows_cpu = _limits(folder)
        zones.append(Zone(
            type=kind, name=re.sub(r"[-_]thermal$", "", kind), chip=chip,
            key=f"{chip}/temp{seen[chip]}", file=f"{folder}/temp",
            high=high, critical=critical, slows_cpu=slows_cpu))
    # The kernel makes the brake wherever it changes the clock, used or not.
    # Tied to no zone it never moves, and a 0 isn't «it wasn't slowed down»: a
    # Snapdragon X Plus went from 3.4 to 0.85 GHz in a test, and its three
    # hang from none.
    used = any(zone.slows_cpu for zone in zones)
    return Found(tuple(zones), tuple(f"{folder}/cur_state" for folder, kind
                                     in numbered("cooling_device")
                                     if used and _CPU_BRAKE.match(kind)))


def of_the_processor(zones: tuple[Zone, ...]) -> tuple[Zone, ...]:
    """The zones that say how hot the processor is, by the closest there is:
    its cores'; one the kernel slows it down for, unless it is another part's;
    the whole chip's; or the only one the board has."""
    for wanted in (lambda zone: zone.of_the_cores,
                   lambda zone: zone.slows_cpu and not _ANOTHER_PART.match(zone.name),
                   lambda zone: _WHOLE_CHIP.match(zone.name),
                   lambda zone: len(zones) == 1 and not _ANOTHER_PART.match(zone.name)):
        if chosen := tuple(zone for zone in zones if wanted(zone)):
            return chosen
    return ()


class ThermalZones(Provider):
    """After `HwmonSensors`: it completes what that one read."""

    name = "thermal-zones"
    provides = "sensors"

    def __init__(self, changes: Optional[DeviceChanges] = None) -> None:
        self._found = Discovery(changes, ("thermal", "hwmon"), find)
        # Whether the processor was slowed down in any reading since Silux
        # was opened.
        self._braked = False

    def available(self) -> bool:
        return devicetree.is_described() and os.path.isdir(sysroot.path(ZONES))

    def collect(self, draft: Draft) -> None:
        found = self._found.get()
        states = [state for file in found.brakes if (state := read_int(file)) is not None]
        if states:
            now = any(states)
            self._braked = self._braked or now
            draft.cpu_extra["heat_brake"] = HeatBrake(now=now, seen=self._braked)
        if not found.zones:
            return

        places = {sensor.key: index for index, sensor in enumerate(draft.sensors)}
        read: dict[str, Sensor] = {}
        processors = of_the_processor(found.zones)
        for zone in found.zones:
            place = places.get(zone.key)
            sensor = self._sensor(draft, zone, zone in processors,
                                  draft.sensors[place] if place is not None else None)
            if sensor is None:
                continue
            read[zone.key] = sensor
            if place is None:
                draft.sensors.append(sensor)
            else:
                draft.sensors[place] = sensor
        if not read:
            return
        draft.capabilities.add(self.name)
        draft.resolve("sensors")

        # The hottest first: its limits are the ones that count.
        measuring = sorted((read[zone.key] for zone in processors if zone.key in read),
                           key=lambda sensor: -sensor.value)
        if measuring:
            HwmonSensors._spread_temperatures(draft, measuring)
            draft.cpu_extra["temp_zones"] = tuple(sorted(
                zone.type for zone in processors if zone.key in read))
            draft.resolve("cpu.temp_c")

    @staticmethod
    def _sensor(draft: Draft, zone: Zone, of_the_cpu: bool,
                already: Optional[Sensor]) -> Optional[Sensor]:
        """A zone's reading in its place: hwmon's own, or the zone's."""
        if already is not None:
            celsius = already.value
        else:
            raw = read_int(zone.file)
            if raw is None:
                return None
            celsius = round(raw / 1000, 3)
        cpu_name, board_name = device_names(draft)
        device, kind, key = ((cpu_name, DeviceKind.CPU, "cpu") if of_the_cpu
                             else (board_name, DeviceKind.BOARD, "board"))
        no_probe = zone.is_no_probe(celsius)
        order = already.order if already else int(zone.key.rpartition("temp")[2]) - 1
        return dataclasses.replace(
            already or Sensor(key=zone.key, chip=zone.chip, device="", label="",
                              kind=SensorKind.TEMPERATURE, value=celsius, order=order),
            device=device, device_kind=kind, device_key=key, label=zone.label(),
            chip_label=zone.type, unnamed=False, placeholder=no_probe,
            high=None if no_probe else zone.high,
            critical=None if no_probe else zone.critical)
