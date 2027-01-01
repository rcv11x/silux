"""Presentation layer: turns values into text.

All the program's formatting lives here and only here. The model keeps
hertz, bytes and degrees; the interface and the CLI call these functions.
It's what allows a real JSON output, switching from °C to °F without
touching collection, and translating without rewriting anything.
"""

from __future__ import annotations

import dataclasses
import math
import os
import pathlib
import re
import time
from typing import NamedTuple, Optional, Sequence

from . import features, harmless_errors
from .charts import GUIDE_STEPS
from .i18n import _
from .model import (
    LOGICAL_NON_VOLATILE,
    ROUNDING_MARGIN,
    UNITS,
    UNLIKE_PROCESSORS,
    Cache,
    Clocks,
    CpuType,
    Display,
    Edid,
    Gpu,
    GpuApi,
    GpuMemory,
    Need,
    NetworkInterface,
    PcieLink,
    Power,
    SensorKind,
    short_brand,
    short_vendor,
    stacked_l3,
    thread_name,
)
from .smart import packed_temperature
from .spd import jedec_grade
from .throttling import HEALTHY_REASONS

DASH = "—"

# How many decimals each sensor quantity takes. Rounding them all alike
# spoils half: a voltage at one decimal stops being a voltage (0.845 V
# becomes 0.8 and says nothing) and a fan with decimals says no more. It
# lives here and not on the sensors page because the report uses it too.
SENSOR_DECIMALS = {
    SensorKind.TEMPERATURE: 1,
    SensorKind.VOLTAGE: 3,
    SensorKind.FAN: 0,
    SensorKind.POWER: 1,
    SensorKind.CURRENT: 2,
    SensorKind.ENERGY: 0,
    # Clocks in MHz, whole: «4227 MHz», not «4227.3». A tenth of a megahertz
    # says nothing.
    SensorKind.CLOCK: 0,
    # Kept whole by who reads them (`derived.DECIMALS`): a «.0» would be a
    # decimal nobody measured.
    SensorKind.MEMORY: 0,
    SensorKind.DATA: 0,
}
# Rates that go from a tenth to six figures: whole from a thousand up, where
# the tenth says nothing and took a digit's room.
WHOLE_FROM_A_THOUSAND = frozenset({SensorKind.NETWORK, SensorKind.BANDWIDTH})


def helper_failure(failure) -> str:
    """What the helper said when it exited without answering."""
    if failure.said:
        return _("perm.died.said").format(code=failure.exit_code, said=failure.said)
    return _("perm.died").format(code=failure.exit_code)


# What an install left half done, by what is left (`PrivilegedClient.leftover`),
# and the command that removes it: the file alone, and the helper's own folder
# with `rmdir`, which only takes an empty one.
HELPER_LEFTOVER = {
    "helper": ("settings.perm.leftover.helper", "settings.perm.leftover.byhand.helper"),
    "policy": ("settings.perm.leftover.policy", "settings.perm.leftover.byhand.policy"),
}


def helper_leftover(kind: str, path, by_hand: bool) -> str:
    """What an install left half done and where, and, where Silux can't ask
    for the password to remove it, the command that does."""
    said, command = HELPER_LEFTOVER[kind]
    text = _(said).format(path=path)
    if by_hand:
        text = f"{text} {_(command).format(path=path, folder=pathlib.Path(path).parent)}"
    return text


def sensor_decimals(sensor) -> int:
    """The decimals a sensor's value takes: its own when it has them, or
    its kind's."""
    if sensor.decimals is not None:
        return sensor.decimals
    return SENSOR_DECIMALS.get(sensor.kind, 1)


def sensor_value(value: Optional[float], kind: SensorKind,
                 decimals: Optional[int] = None) -> str:
    """A sensor's value with the decimals it takes.

    No unit: whoever adds it decides first whether to convert, as the screen
    does with Fahrenheit.
    """
    if value is None:
        return DASH
    if decimals is None:
        decimals = SENSOR_DECIMALS.get(kind, 1)
    if kind in WHOLE_FROM_A_THOUSAND and abs(value) >= 1000:
        decimals = 0
    return f"{value:.{decimals}f}"


def _none(value: object) -> bool:
    return value is None or value == ""


# SMBIOS memory enumerations, by the specification's code (DSP0134 tables 75
# and 78): the model keeps the code and its name is said here.
FORM_FACTOR_KEYS = {
    0x03: "smbios.form.simm", 0x04: "smbios.form.sip", 0x05: "smbios.form.chip",
    0x06: "smbios.form.dip", 0x07: "smbios.form.zip", 0x08: "smbios.form.card",
    0x09: "smbios.form.dimm", 0x0A: "smbios.form.tsop", 0x0B: "smbios.form.rowofchips",
    0x0C: "smbios.form.rimm", 0x0D: "smbios.form.sodimm", 0x0E: "smbios.form.srimm",
    0x0F: "smbios.form.fbdimm", 0x10: "smbios.form.die", 0x11: "smbios.form.camm",
    0x12: "smbios.form.cudimm", 0x13: "smbios.form.csodimm",
}
ERROR_CORRECTION_KEYS = {
    0x03: "smbios.ecc.none", 0x04: "smbios.ecc.parity", 0x05: "smbios.ecc.single",
    0x06: "smbios.ecc.multi", 0x07: "smbios.ecc.crc",
}


def memory_form_factor(code: Optional[int], translate=_) -> Optional[str]:
    """A memory module's form factor by its SMBIOS code; None if unknown."""
    key = FORM_FACTOR_KEYS.get(code) if code is not None else None
    return translate(key) if key else None


def module_form(module) -> Optional[str]:
    """A module's form, the same with permissions as without: its SPD's
    («UDIMM», «SODIMM») before the firmware's coarser «DIMM»."""
    spd = module.spd
    return (spd.module_type if spd else None) or memory_form_factor(module.form_factor)


def memory_error_correction(code: Optional[int], translate=_) -> Optional[str]:
    """The memory's error correction by its SMBIOS code; None if unknown."""
    key = ERROR_CORRECTION_KEYS.get(code) if code is not None else None
    return translate(key) if key else None


def disk_kind(kind: Optional[str]) -> str:
    """A disk's kind as shown: the acronyms as they are, flash by name."""
    if kind == "Flash":
        return _("storage.kind.flash")
    if kind == "SD":
        return _("storage.kind.sd")
    return kind or DASH


def disk_kinds(disks) -> list[str]:
    """«1 × HDD», «1 × Memoria flash», «1 × sin tipo conocido»: every disk
    counted, the ones whose kind isn't known too."""
    from .model import DISK_KINDS

    counts = [(kind, sum(1 for d in disks if d.kind == kind)) for kind in DISK_KINDS]
    parts = [f"{n} × {disk_kind(kind)}" for kind, n in counts if n]
    if unknown := sum(1 for d in disks if d.kind is None):
        parts.append(f"{unknown} × {_('storage.kind.unknown')}")
    return parts


def firmware_mismatch(text: str) -> str:
    """«DDR · según la BIOS, no coincide»: what the firmware's table says of a
    module that the SPD of the others contradicts (`model.firmware_contradicted`)."""
    return f"{text} · {_('memory.source.bios.mismatch')}"


def memory_module_maker(module) -> Optional[str]:
    """Its maker, saying so when only the firmware's table gives it."""
    text = memory_maker(module.maker)
    if text and module.maker_from_firmware:
        return f"{text} · {_('memory.source.bios')}"
    return text


def memory_module_part(module) -> Optional[str]:
    """Its part number, saying so when only the firmware's table gives it."""
    if not module.part:
        return None
    return f"{module.part} · {_('memory.source.bios')}" if module.part_from_firmware else module.part


def memory_rated(module) -> str:
    """«3200 MT/s», saying so when only the firmware's table gives it."""
    if not module.rated_mts:
        return DASH
    if kinds := fast_profile_kinds([module.spd]):
        # What it promises with its profile on, and what it does without.
        text = f'{module.rated_mts} MT/s {_("memory.rated.with").format(kinds=kinds)}'
        jedec = module.spd.jedec
        return f'{text} · {_("memory.rated.stock").format(mts=jedec.speed_mts)}' if jedec else text
    text = f"{module.rated_mts} MT/s"
    return f"{text} · {_('memory.source.bios')}" if module.rated_from_firmware else text


def fast_profile_kinds(infos) -> Optional[str]:
    """«XMP o EXPO»: the profiles these DDR5 modules reach the speed they are
    rated for with, the kinds all of them have; None if any needs none."""
    kinds = [{p.name.split()[0] for p in info.fast_profiles} if info is not None else set()
             for info in infos]
    common = set.intersection(*kinds) if kinds else set()
    return enumeration([kind for kind in ("XMP", "EXPO") if kind in common], "list.or") or None


def spd_timings(spd) -> list[tuple[list[str], object]]:
    """A module's JEDEC timings and its profiles, each with its names: an
    XMP and an EXPO that say the same go together. JEDEC's are always apart:
    a DDR4's XMP may repeat them."""
    named: dict[tuple, tuple[list[str], object]] = {}
    for timing in spd.profiles:
        figures = (timing.speed_mts, timing.summary, timing.trc, timing.voltage_v)
        named.setdefault(figures, ([], timing))[0].append(timing.name)
    return [*([([spd.jedec.name], spd.jedec)] if spd.jedec else []), *named.values()]


def _in_runs(numbers: list[int], run_of: str) -> list[str]:
    """1, 2, 3 and 7 as `run_of` 1 and 3, and 7: from three in a row on."""
    runs: list[list[int]] = []
    for number in numbers:
        if runs and number == runs[-1][-1] + 1:
            runs[-1].append(number)
        else:
            runs.append([number])
    pieces = []
    for run in runs:
        pieces += ([run_of.format(first=run[0], last=run[-1])] if len(run) > 2
                   else [str(number) for number in run])
    return pieces


def modules_named(numbers: list[int]) -> str:
    """«Módulo 2», «Módulos 1 y 2», «Módulos 1 a 4», «Módulos 1 a 4 y 7»."""
    if len(numbers) == 1:
        return _("memory.module.n").format(n=numbers[0])
    return _("memory.modules.n").format(
        n=enumeration(_in_runs(numbers, _("memory.modules.run"))))


class TimingRow(NamedTuple):
    """A row of the timings table; `shorter`, its name where the whole one
    doesn't fit: cut, «Módulos 1…» was the same for every profile."""

    cells: list[str]
    shorter: str
    tooltip: str


def timing_rows(modules) -> list[TimingRow]:
    """The timings table: a row per profile. The modules whose profiles all
    read the same share their rows, and one that differs in any has its own.
    A module not read keeps its number and has none, so no run of numbers
    goes over it."""
    alike: dict[tuple, list[tuple[int, object]]] = {}
    for number, module in enumerate(modules, 1):
        if (spd := module.spd) is None:
            continue
        rows = tuple((enumeration(names), f"{timing.speed_mts} MT/s", str(timing.cl or DASH),
                      spd_time(timing.taa_ps), str(timing.trcd or DASH), str(timing.trp or DASH),
                      str(timing.tras or DASH), str(timing.trc or DASH), timing_voltage(timing, spd))
                     for names, timing in spd_timings(spd))
        alike.setdefault(rows, []).append((number, spd))
    table = []
    # The short name says whose it is unless it's everyone's.
    everyone = len(alike) == 1 and all(m.spd is not None for m in modules)
    for rows, group in alike.items():
        numbers = [number for number, _spd in group]
        whose = modules_named(numbers)
        brief = "" if everyone else f'{", ".join(_in_runs(numbers, "{first}–{last}"))}: '
        chips = [f"{spd.part_number or ''} · {spd.address}".strip(" ·") for _number, spd in group]
        if len(group) > 1:
            chips = [f"{modules_named([number])}: {chip}"
                     for (number, _spd), chip in zip(group, chips)]
        for name, *figures in rows:
            named = f"{whose} · {name}"
            table.append(TimingRow([named, *figures], brief + name, "\n".join([named, *chips])))
    return table


def spd_profile_lines(spd) -> list[tuple[str, str]]:
    """A module's profiles for the terminal: «XMP 1 y EXPO 1», «6000 MT/s ·
    30-38-38-96 · 1.35 V»."""
    if spd is None:
        return []
    return [(enumeration(names),
             f"{timing.speed_mts} MT/s · {timing.summary} · {timing_voltage(timing, spd)}")
            for names, timing in spd_timings(spd) if timing is not spd.jedec]


def timing_voltage(timing, spd) -> str:
    """A profile's voltage in the timings table: «1.35 / 1.50 V» for the
    JEDEC row of a module declaring both (DDR3L)."""
    if timing is spd.jedec and len(spd.voltages_v) > 1:
        return " / ".join(f"{v:.2f}" for v in sorted(spd.voltages_v)) + " V"
    return f"{timing.voltage_v:.2f} V" if timing.voltage_v else DASH


def memory_voltage(module) -> str:
    """«1.35 V»: the one the firmware's table says it runs at, marked when
    only that table says so; without it, the SPD's nominal, named so."""
    if module.voltage_mv is not None:
        text = f"{module.voltage_mv / 1000:.2f} V"
        return f"{text} · {_('memory.source.bios')}" if module.voltage_from_firmware else text
    if (choice := voltage_choice(module)):
        return f"{choice} · {_('memory.source.spd.nominal')}"
    if module.nominal_voltage_mv is not None:
        return f"{module.nominal_voltage_mv / 1000:.2f} V · {_('memory.source.spd.nominal')}"
    return DASH


def module_type(module) -> Optional[str]:
    """A module's technology: «DDR3L» for DDR3 its SPD declares at 1.35 V."""
    spd = module.spd
    name = memory_type(module.type) or (spd.dram_type if spd else None)
    if name == "DDR3" and spd is not None and 1.35 in spd.voltages_v:
        return "DDR3L"
    return name


# LPDDR4X (JEDEC JESD209-4-1) lowers LPDDR4's I/O voltage, VDDQ, from 1.1 V
# (JESD209-4) to 0.6 V. SMBIOS has no LPDDR4X type (DSP0134 3.7.0, type 17's
# memory types), and calls it LPDDR4: at 0.6 V it can only be the 4X.
LPDDR4X_VDDQ_MV = 600


def lpddr4x_by_voltage(module) -> bool:
    """Whether what SMBIOS calls LPDDR4 is an LPDDR4X, by the voltage it
    says it runs at: deduced, and said so (`module_type_label`)."""
    return ((module.type or "").upper() == "LPDDR4"
            and module.voltage_configured_mv is not None
            and abs(module.voltage_configured_mv - LPDDR4X_VDDQ_MV) <= 50)


def module_type_label(module) -> Optional[str]:
    """`module_type` as the page shows it: an LPDDR4X deduced from its
    voltage says it is deduced."""
    if lpddr4x_by_voltage(module):
        return _("memory.type.deduced").format(type="LPDDR4X")
    return module_type(module)


def memory_module_type(module) -> Optional[str]:
    """`module_type`, saying so when only the firmware's table gives it."""
    text = module_type(module)
    if text and module.spd is None and module.type:
        return f"{text} · {_('memory.source.bios')}"
    return text


def memory_types(modules) -> list[str]:
    """The modules' technologies, each once, as the page labels them.

    A firmware's «DDR3» says nothing against an SPD's «DDR3L»: SMBIOS has no
    type for the low-voltage DDR3, so a module whose SPD wasn't read is
    called DDR3 whatever it is. Two of one part, one read and one not, read
    as a mix. «DDR3» stays only if an SPD says so.
    """
    found: dict[str, list] = {}
    for module in modules:
        if module_type(module):
            found.setdefault(module_type_label(module), []).append(module)
    if "DDR3L" in found and all(m.spd is None for m in found.get("DDR3", ())):
        found.pop("DDR3", None)
    return sorted(found)


def voltage_choice(module) -> Optional[str]:
    """«1.35 V o 1.50 V» when the SPD declares several and the firmware's
    table, which says the one in use, isn't read."""
    spd = module.spd
    if module.voltage_configured_mv or spd is None or len(spd.voltages_v) < 2:
        return None
    return enumeration([f"{v:.2f} V" for v in sorted(spd.voltages_v)], "list.or")


def memory_type(name: Optional[str], translate=_) -> Optional[str]:
    """A memory technology: its name, or SMBIOS 1Fh said in words."""
    if name == LOGICAL_NON_VOLATILE:
        return translate("smbios.type.logicalnvm")
    return name


def made(year: Optional[int], week: Optional[int], translate=_) -> Optional[str]:
    """When a piece was made, as its own standard dates it: «week 16 of
    2024» (EDID, SPD). The year alone without its week."""
    if not year:
        return None
    return translate("date.week").format(semana=week, anio=year) if week else str(year)


def cpu_clock(value_hz: Optional[float], at_rest: bool) -> str:
    """A processor's clock, or «— en reposo»: an idle thread has no clock,
    and the kernel's fill-in is no reading (`LogicalCpu.clock_at_rest`), so
    a dash goes where the figure would, and why on hover
    (`cpu_clock_why`)."""
    if at_rest:
        return f"{DASH} {_('cpu.clock.at_rest')}"
    return hz(value_hz)


def cpu_clock_why(at_rest: bool) -> str:
    """Why an idle thread's clock is a dash; "" for one that has a figure."""
    return _("cpu.clock.at_rest.why") if at_rest else ""


def measured_clock(clocks) -> Optional[tuple[str, str]]:
    """The clock a board's firmware measures and its why, saying it is the
    real one where the kernel's is another; None where nobody measures it."""
    if not clocks.measured_hz:
        return None
    clock = hz(clocks.measured_hz)
    if clocks.asked_hz is not None:
        clock = _("cpu.clock.measured.real").format(clock=clock, asked=hz(clocks.asked_hz))
    return clock, _("cpu.clock.measured.tip")


def last_clock_why(last_hz: Optional[float]) -> str:
    """What the figure of a thread at rest is, on hover: the last clock
    measured on it, or why there is only a dash."""
    if last_hz:
        return _("cpu.clock.at_rest.last")
    return f"{_('cpu.clock.at_rest.never')} {_('cpu.clock.at_rest.why')}"


def last_multiplier(clocks) -> Optional[str]:
    """The multiplier of the last clock of a processor at rest; None without
    one, or without the bus clock it comes from."""
    if not (clocks.at_rest and clocks.last_hz and clocks.bus_hz):
        return None
    return multiplier(clocks.last_hz / clocks.bus_hz)


# As high as each kind of sensor gets on the machines Silux runs on, to give
# its column that room from the start. The kinds left out only grow.
SENSOR_TOPS = {
    SensorKind.TEMPERATURE: 100.0,
    SensorKind.VOLTAGE: 99.0,
    SensorKind.FAN: 9999.0,
    SensorKind.POWER: 999.0,
    SensorKind.CURRENT: 99.0,
    SensorKind.CLOCK: 9999.0,
    SensorKind.USAGE: 100.0,
    SensorKind.MEMORY: 999999.0,
    SensorKind.NETWORK: 999999.0,
    SensorKind.BANDWIDTH: 999999.0,
    SensorKind.DATA: 999999.0,
}
# What is nearly always far from its top: six figures only in a download of
# over 100 MB/s. Its room is kept without the usual air around it.
TRAFFIC = frozenset({SensorKind.NETWORK, SensorKind.BANDWIDTH, SensorKind.DATA,
                     SensorKind.MEMORY})


def sensor_widest(sensor, fahrenheit: bool = False) -> tuple[str, str]:
    """The widest its reading can be written, and its minimum, maximum and
    mean, which go without the unit: what its row reserves, so that no column
    moves when it goes from one figure to a longer one, or to rest."""
    digits = sensor_decimals(sensor)
    unit = sensor.unit
    # Without a top, or past it (what crossed the network in months), with a
    # digit to spare.
    top = SENSOR_TOPS.get(sensor.kind, 0.0)
    if abs(sensor.value) > top:
        top = 10 * abs(sensor.value)
    if sensor.kind is SensorKind.TEMPERATURE:
        top, unit = in_temperature_unit(top, fahrenheit), temperature_unit(fahrenheit)
    figure = sensor_value(top, sensor.kind, digits)
    reading = f"{figure} {unit}".strip()
    if sensor.gpu_core_clock:
        reading = max(reading, gpu_clock(0), key=len)
    return reading, figure


def network_widest(interfaces) -> tuple[str, str]:
    """`sensor_widest` of these interfaces' rates, up to what the fastest
    link carries: their rows come with the second reading, and the columns
    they need were there from the first."""
    # A megabit is 125 kB.
    links = (125.0 * (interface.speed_mbps or 0) for interface in interfaces)
    figure = sensor_value(max((SENSOR_TOPS[SensorKind.NETWORK], *links)),
                          SensorKind.NETWORK)
    return f"{figure} {UNITS[SensorKind.NETWORK]}", figure


def gpu_clock(value: Optional[float]) -> str:
    """A GPU's engine clock. At 0 the driver read 0, a figure, and it is
    said with what it means: «0 MHz (en reposo)»."""
    if value == 0:
        return f"{hz(0)} ({_('gpu.clock.idle')})"
    return hz(value)


# Where a card's main temperature is measured (`Gpu.temp_sensor`), as named
# beside it: the same row in the three makes.
GPU_TEMPERATURE_NAMES = {
    "edge": "gpu.sensor.temp.edge",
    "package": "gpu.sensor.temp.package",
    "die": "gpu.sensor.temp.die",
}


def gpu_temperature(gpu) -> tuple[str, Optional[float]]:
    """A card's own temperature, the big figure's, and its name: «Temperatura
    (borde)», «(paquete)», «(chip)» as its driver says where it measures, and
    plain «Temperatura» when it doesn't. Only its own sensor's: an integrated
    card without one shows the processor package's in its tile, named so,
    and that isn't a sensor of the card. An APU whose driver reads the whole
    chip's register (`temp_is_the_chips`) has the package's, whatever its
    label (`base.frozen_gpu`)."""
    key = GPU_TEMPERATURE_NAMES.get(gpu.temp_sensor or "", "gpu.sensor.temp")
    return _(key), gpu.temp_c


def gpu_voltage(value: Optional[float]) -> str:
    """A GPU core's voltage, or that it is at rest: only at 0, as the clock.
    A few millivolts are what the driver read, and they show."""
    if value == 0:
        return _("gpu.clock.idle")
    return volts(value)


def hz(value: Optional[float], decimals: int | None = None) -> str:
    if _none(value):
        return DASH
    value = float(value)
    if value >= 1e9:
        return f"{value / 1e9:.{2 if decimals is None else decimals}f} GHz"
    if value >= 1e6:
        return f"{value / 1e6:.{0 if decimals is None else decimals}f} MHz"
    # A zero isn't scaled: a GPU in deep idle reads 0 and came out as
    # «0 kHz», suggesting a tiny frequency rather than a stop. Choosing the
    # unit by magnitude makes no sense without a magnitude. Still not a
    # missing datum: stopped is the answer.
    if value == 0:
        return "0 MHz"
    return f"{value / 1e3:.0f} kHz"


def size(value: Optional[int]) -> str:
    """Memory, video memory and caches, which come in powers of two: «15.9
    GiB», «512 MiB», with their own symbols so they aren't read as a disk's
    GB. Always in the largest unit that applies: preferring the one the
    division came out exact in showed 13.9 MiB of cache as «14208 KiB».
    """
    if _none(value):
        return DASH
    value = int(value)
    for unit, factor in (("PiB", 1024**5), ("TiB", 1024**4), ("GiB", 1024**3),
                         ("MiB", 1024**2), ("KiB", 1024)):
        if value >= factor:
            scaled = value / factor
            return f"{int(scaled)} {unit}" if scaled.is_integer() else f"{scaled:.1f} {unit}"
    return f"{value} B"


def file_size(value: Optional[int]) -> str:
    """A test file's size: «1 GiB», and «4095 MiB» for one that isn't a
    whole number of GiB, which `size` would round to «4.0 GiB»."""
    if not _none(value) and int(value) > 1024**3 and int(value) % 1024**3:
        return f"{thousands(int(value) // 1024**2)} MiB"
    return size(value)


def calculating() -> str:
    """A figure made of two readings, while there is only one: «Calculando…»,
    not the dash of what can't be read."""
    return _("value.calculating")


def first_or(value, text: str, first_reading: bool) -> str:
    """`text`, or «Calculando…» if `value` is still missing on the first
    reading."""
    return calculating() if value is None and first_reading else text


def decimal_size(value: Optional[int]) -> str:
    """Disks, partitions, what a filesystem holds and what crosses a network,
    in decimal units as a disk is sold and `df -H` writes: «512 GB», «2.0 TB».
    One family per block: a 1 TB disk with «418 GiB used» didn't add up.
    Three figures at most; `size` gives the binary one for the tooltip."""
    if _none(value):
        return DASH
    value = int(value)
    for unit, factor in (("TB", 1000**4), ("GB", 1000**3), ("MB", 1000**2), ("kB", 1000)):
        if value >= factor:
            scaled = value / factor
            return f"{scaled:.{0 if scaled >= 100 else 1}f} {unit}"
    return f"{value} B"


def temperature_unit(fahrenheit: bool = False) -> str:
    """«°C» or «°F»: the only place either is written for a temperature."""
    return "°F" if fahrenheit else "°C"


def in_temperature_unit(celsius: Optional[float], fahrenheit: bool = False) -> Optional[float]:
    """A temperature in the unit shown. Its level is always decided in °C
    (`thermal`): only showing it converts."""
    if _none(celsius):
        return None
    return float(celsius) * 9 / 5 + 32 if fahrenheit else float(celsius)


def temperature(value: Optional[float], fahrenheit: bool = False) -> str:
    """«84.9 °C», a reading with a decimal."""
    shown = in_temperature_unit(value, fahrenheit)
    return DASH if shown is None else (
        f"{shown:.{TEMPERATURE_DECIMALS}f} {temperature_unit(fahrenheit)}")


def temperature_whole(value: Optional[float], fahrenheit: bool = False) -> str:
    """«85 °C», «185 °F»: converted first, then rounded half up. For a limit,
    which a part declares in whole kelvin (358 K is 84.85 °C) or degrees."""
    shown = in_temperature_unit(value, fahrenheit)
    return DASH if shown is None else f"{math.floor(shown + 0.5)} {temperature_unit(fahrenheit)}"


def temperature_difference(delta: Optional[float], fahrenheit: bool = False) -> str:
    """«5 °C» between two temperatures: in °F it's 9 °F, ×1.8 with no 32
    added, since a difference has no zero to move."""
    if _none(delta):
        return DASH
    shown = float(delta) * 1.8 if fahrenheit else float(delta)
    return f"{math.floor(shown + 0.5)} {temperature_unit(fahrenheit)}"


def cpu_temperature_source(cpu) -> str:
    """Where the processor's temperature comes from, when it isn't its own
    sensor: the hottest of the firmware's ACPI zones (`temp_acpi_zones`), or
    of its board's (`temp_zones`). "" when its own sensor gives it."""
    if cpu.temp_zones and cpu.temp_zones != ("cpu-thermal",):
        key = "cpu.tip.temp.zones" if len(cpu.temp_zones) > 1 else "cpu.tip.temp.zone"
        return _(key).format(n=len(cpu.temp_zones), names=", ".join(cpu.temp_zones))
    if not cpu.temp_acpi_zones:
        return ""
    return _("cpu.tip.temp.acpi").format(n=cpu.temp_acpi_zones)


def temperature_limits(high: Optional[float], critical: Optional[float],
                       fahrenheit: bool = False, fans: bool = False) -> str:
    """«aviso 70 °C · crítica 75 °C», the limits a part declares, or "".

    The same figure twice is one: a part whose max is its crit goes straight
    to red there, and «aviso» would promise a warning before it. With `fans`,
    the high one is where the firmware asks for every fan
    (`thermal.max_is_fan_point`), and it says so.
    """
    if high is not None and high == critical:
        high = None
    high_key = "temp.limit.fans" if limits_name_the_fan_point(high, critical, fans) \
        else "temp.limit.high"
    parts = [_(key).format(v=temperature_whole(value, fahrenheit))
             for key, value in ((high_key, high), ("temp.limit.critical", critical))
             if value is not None]
    return " · ".join(parts)


def cpu_heat(cpu, fahrenheit: bool = False) -> list[tuple[str, tuple[str, str]]]:
    """The rows of what a board does about its processor's heat, where its
    device tree declares it: each its key, its text and its why."""
    rows = []
    if cpu.temp_zones and (limits := temperature_limits(
            cpu.temp_high_c, cpu.temp_critical_c, fahrenheit)):
        key = "cpu.heat.limits.tip" + ("" if cpu.temp_high_c is not None else ".critical")
        rows.append(("cpu.heat.limits", (limits, _(key))))
    if brake := cpu.heat_brake:
        said = "now" if brake.now else "seen" if brake.seen else "no"
        rows.append(("cpu.heat.brake", (_(f"cpu.heat.brake.{said}"), _("cpu.heat.brake.tip"))))
    return rows


def pi_brakes(states) -> str:
    """«low voltage and temperature limit»: why a Raspberry Pi's firmware
    holds the processor down."""
    return enumeration([_(f"pi.brake.{state}") for state in states], "list.and")


def pi_firmware_brake(firmware) -> list[tuple[str, tuple[str, str]]]:
    """The rows of what a Raspberry Pi's firmware does about the heat or the
    voltage by itself, as `cpu_heat`'s."""
    if firmware is None or firmware.now is None:
        return []
    return [("cpu.heat.firmware", (_("pi.brake.yes").format(why=pi_brakes(firmware.now))
                                   if firmware.now else _("pi.brake.no"), _("pi.brake.tip"))),
            ("cpu.heat.firmware.boot", (pi_brakes(firmware.since_boot) if firmware.since_boot
                                        else _("pi.brake.none"), _("pi.brake.boot.tip")))]


def limits_name_the_fan_point(high: Optional[float], critical: Optional[float],
                              fans: bool) -> bool:
    """Whether `temperature_limits` lists the fan point: there's a high one,
    it's a fan point, and it isn't the critical (then only that is said)."""
    return fans and high is not None and high != critical


def volts(value: Optional[float]) -> str:
    return DASH if _none(value) else f"{float(value):.3f} V"


def cpu_voltage(cpu_type: CpuType) -> str:
    """«0.866 V»; with several processors, each one's."""
    known = [_("cpu.processor.value").format(n=number, value=volts(value))
             for number, value in enumerate(cpu_type.voltages_v, 1) if value is not None]
    return " · ".join(known) or volts(cpu_type.voltage_v)


def power_figure(value: Optional[float]) -> str:
    """Watts without the unit: one decimal below 10 W, where a tenth still
    says something (an idle integrated card's 0.4 W), none above."""
    if _none(value):
        return DASH
    return figure(value, 1 if round(abs(float(value)), 1) < 10 else 0)


def watts(value: Optional[float]) -> str:
    return DASH if _none(value) else f"{power_figure(value)} W"


def watt_hours(value: Optional[float]) -> str:
    """A battery's energy, with the same decimal wherever it is: the badge
    said «50 Wh» above a «Design 50.5 Wh»."""
    return DASH if _none(value) else f"{float(value):.1f} Wh"


def battery_empty_why(battery) -> str:
    """Why a battery the firmware declares gives no figure: its voltage is
    impossible, it reads zero, or it gives nothing. "" for one that gives
    its figures. The window and the terminal say the same."""
    if not battery.without_data:
        return ""
    if battery.impossible_voltage_v and battery.design_voltage_v:
        return _("bat.nodata.impossible").format(
            tension=f"{battery.impossible_voltage_v:.2f} V",
            nominal=f"{battery.design_voltage_v:.2f} V")
    if battery.impossible_voltage_v:
        # No nominal to set it against: above what any computer's pack has.
        return _("bat.nodata.impossible.any").format(
            tension=f"{battery.impossible_voltage_v:.2f} V")
    if battery.zeroed:
        return _("bat.nodata.zeroed")
    return _("bat.nodata")


def figure(value: Optional[float], decimals: int = 0) -> str:
    """A big tile's figure, without its unit, which goes apart.

    With the value font's tabular figures, what it measures only depends on
    how many it has: the width each tile reserves (`StatTile.reserve`)
    comes from here too, with the cap of what it can come to say.
    """
    return DASH if _none(value) else f"{float(value):.{decimals}f}"


# A reading's temperature: one decimal on every page, as in Sensores and the
# report, so the same reading reads the same everywhere. Limits a part
# declares in whole degrees keep none (`temperature_whole`).
TEMPERATURE_DECIMALS = 1


def temperature_figure(shown: Optional[float]) -> str:
    """A big tile's temperature, already in the unit shown: «50.9»."""
    return figure(shown, TEMPERATURE_DECIMALS)


def percent(value: Optional[float]) -> str:
    return DASH if _none(value) else f"{percent_figure(value)} %"


def percent_figure(value: Optional[float]) -> str:
    """A big tile's percentage, its «%» apart: «9.0», as `percent` says it."""
    return figure(value, 1)


# A formatted figure and its unit: «44.3» and « %», «4.57» and « GHz».
_FIGURE_AND_UNIT = re.compile(r"^(.*\d)(\s*[^\d\s][^\d]*)$")


def between(low: str, high: str) -> str:
    """«entre 44.3 y 46.2 %»: two figures, already formatted, with their
    unit said once when it's the same; whole when it isn't («850 MHz»,
    «1.2 GHz»)."""
    low_parts, high_parts = _FIGURE_AND_UNIT.match(low), _FIGURE_AND_UNIT.match(high)
    if low_parts and high_parts and low_parts.group(2) == high_parts.group(2):
        low = low_parts.group(1)
    return _("history.band").format(low=low, high=high)


def whole_percent(value: Optional[float]) -> str:
    """«32 %»: where a decimal would claim more than the figure knows."""
    return DASH if _none(value) else f"{float(value):.0f} %"


def whole_share(part: float, whole: float) -> str:
    """A part's percentage with no decimal and without the «%». From both
    figures and not from a percentage already rounded: 0.54 % was 0.5 first
    and then 0."""
    return f"{100 * part / whole:.0f}" if whole else "0"


def axis_figure(value: float, unit: str, top: float, fahrenheit: bool = False) -> str:
    """A chart's guide: «50 %», «7.5 W», «1.2 GHz», «100 °F». A round figure
    (`charts.guide_top`), so with no decimal it doesn't need; of a power, the
    limit too and its half: «253 W» and «126 W», «32.5 W». A clock's, all in
    the unit of the axis' `top`: «1.5 GHz», «0.75 GHz» and «0 GHz»."""
    if unit == "°C":
        value, unit = in_temperature_unit(value, fahrenheit), temperature_unit(fahrenheit)
    elif unit == "Hz":
        value, unit = (value / 1e9, "GHz") if top >= 1e9 else (value / 1e6, "MHz")
    elif unit == "W" and value >= 100:
        value = float(f"{value:.0f}")
    # A zero worked out from another unit comes with a hair of it.
    return f"{round(value, 6) + 0.0:.3g} {unit}" if value < 1000 else f"{value:.0f} {unit}"


def axis_figures(unit: str, fahrenheit: bool = False) -> list[str]:
    """What `axis_figure` writes along the axes a unit has, for the room the
    guides keep: a percentage ends at 100, a temperature a little further;
    watts and clocks, wherever the part's do."""
    if unit in ("%", "°C"):
        kept = shown_unit(unit, fahrenheit)
        tops = (100.0,) if unit == "%" else (200.0, 240.0) if fahrenheit else (100.0, 120.0)
        return [axis_figure((top * share - kept[1]) / kept[0], unit, top, fahrenheit)
                for top in tops for share in (1.0, 0.5, 0.0)]
    tops = [ten * step for ten in {"W": (1.0, 10.0, 100.0), "Hz": (100e6, 1e9)}.get(unit, ())
            for step in GUIDE_STEPS]
    return [axis_figure(top * share, unit, top) for top in tops for share in (1.0, 0.5)] + (
        [axis_figure(32.5, unit, 65.0)] if unit == "W" else [])


# The drivers whose usage Silux works out, from how long the kernel counts
# each engine busy (their PMU; v3d's `gpu_stats`). The others' own counters are
# whole: amdgpu's `gpu_busy_percent` and NVML's utilization.
COMPUTED_GPU_USAGE = frozenset({"i915", "xe", "v3d"})


def gpu_usage_is_whole(gpu) -> bool:
    return gpu.driver not in COMPUTED_GPU_USAGE


def gpu_usage(gpu, value: Optional[float]) -> str:
    """A graphics card's usage, or one of its engines': «83 %» where its
    driver counts in whole points, «83.4 %» where it is worked out."""
    return whole_percent(value) if gpu_usage_is_whole(gpu) else percent(value)


def gpu_usage_figure(gpu, value: Optional[float]) -> str:
    """The same for a big tile, its «%» apart: «83» or «83.4»."""
    return figure(value) if gpu_usage_is_whole(gpu) else percent_figure(value)


def chart_line(measure: str, seconds: float) -> str:
    """What a small chart draws and how far back it goes: «uso · últimos
    90 s», «uso · últimos 5 min»."""
    if not measure:
        return ""
    whole = round(seconds)
    span = (_("time.seconds").format(n=whole) if whole < 180 and whole % 60 or whole <= 60
            else duration(whole))
    return _("home.chart.label").format(medida=measure, tramo=span)


def change(fraction: Optional[float]) -> str:
    """«▲ 3 %», «▼ 12 %»: how much a figure moved, as a fraction of the one
    before."""
    if _none(fraction):
        return DASH
    return f"{'▲' if fraction >= 0 else '▼'}\u00a0{whole_percent(abs(fraction) * 100)}"


def change_verdict(verdict) -> str:
    """P1, in words: whether a change is within what the test varies on this
    machine, and by what that is measured (`variation.Verdict`); "" without
    one."""
    if verdict is None:
        return ""
    margin = f"{verdict.margin * 100:.1f} %"
    if verdict.basis == "laps":
        key = "disktest.change.beyond.laps" if verdict.beyond else "disktest.change.within.laps"
        return _(key).format(margin=margin)
    key = "disktest.change.beyond.history" if verdict.beyond else "disktest.change.within.history"
    return _(key).format(margin=margin, runs=verdict.runs)


def multiplier(value: Optional[float]) -> str:
    return DASH if _none(value) else f"× {float(value):.1f}"


def clock_and_multiplier(frequency: Optional[int],
                         factor: Optional[float]) -> str:
    """«3.40 GHz  × 34.0», or just the part that's known.

    Both go on the same row, and joining them bluntly left the missing one's
    gap showing: a processor without a published multiplier came out as
    «1.60 GHz  —», and one with neither as «—  —». A dash marks a missing
    datum, and there it read as a formatting fault.
    """
    pieces = [p for p in (hz(frequency), multiplier(factor)) if p != DASH]
    return "  ".join(pieces) or DASH


def dec(value: Optional[int]) -> str:
    """An integer as is. It exists so as not to write `x or DASH`: stepping 0
    is a real stepping, and `or` would turn it into a dash."""
    return DASH if value is None else str(value)


def hex_id(value: Optional[int]) -> str:
    """As datasheets show it: decimal and hexadecimal together."""
    if value is None:
        return DASH
    return f"{value} (0x{value:X})"


def signature(value: Optional[int]) -> str:
    """CPUID leaf 1's EAX register, as is."""
    return DASH if value is None else f"0x{value:08X}"


def signature_tooltip(cpu_type: CpuType) -> str:
    """Explain where the composed family and model come from.

    It's the question everyone asks seeing a "model 5" on a processor Intel
    calls 165: CPUID splits each value into a base and an extended field,
    and what counts is the sum.
    """
    if cpu_type.signature is None:
        return ""
    raw = cpu_type.signature
    return _("cpu.sig.tooltip").format(
        eax=signature(raw),
        fb=(raw >> 8) & 0xF, fe=(raw >> 20) & 0xFF, familia=cpu_type.disp_family,
        mb=(raw >> 4) & 0xF, me=(raw >> 16) & 0xF, modelo=cpu_type.disp_model,
        stepping=raw & 0xF)


def midr(cpu_type: CpuType) -> Optional[str]:
    """«0x410FD034», a processor's MIDR_EL1; where its cores are of several
    revisions, each with its CPUs: «0x512F0011 (0-3) · 0x511F0011 (4-9)».
    None where it has CPUID."""
    if cpu_type.midrs:
        return " · ".join(f"{signature(value)} ({_cpu_range(cpus)})"
                          for value, cpus in cpu_type.midrs)
    return signature(cpu_type.midr) if cpu_type.midr is not None else None


# The rows of what CPUID or an x86 register gives.
_CPUID_ROWS = frozenset({
    "cpu.field.package", "cpu.field.family", "cpu.field.model", "cpu.field.stepping",
    "cpu.field.signature", "cpu.field.microcode", "cpu.clock.bus", "cpu.clock.multiplier"})


def rows_it_lacks(cpu_type: CpuType) -> frozenset[str]:
    """The rows this processor has nothing for by the kind it is, which go: a
    «—» would read as something Silux couldn't read. One identified by its
    MIDR has no CPUID; the note on `cpu.cpuid` says it once."""
    if cpu_type.midr is None:
        return frozenset()
    # These the firmware or the kernel may give on any: only without them. The
    # base and the voltage have a note each, which says why.
    clocks = cpu_type.clocks
    unsaid = {key for key, value in (("cpu.clock.maxsilicon", clocks.max_turbo_hz),
                                     ("cpu.clock.turbo", clocks.turbo_enabled),
                                     ("cpu.clock.base", clocks.base_hz),
                                     ("cpu.field.voltage", cpu_type.voltage_v),
                                     ("cpu.field.process", cpu_type.technology)) if value is None}
    return _CPUID_ROWS | unsaid


def virtual_machine(cpu_type: CpuType) -> Optional[str]:
    """Who's underneath, or nothing on bare metal.

    It lives here and not in each page because two ask for it (Home and CPU)
    and because it changes how everything else reads: a virtual machine's
    cores, sockets and caches are the ones the hypervisor made up, not those
    of the part whose name is in the headline.
    """
    if not cpu_type.in_virtual_machine:
        return None
    if cpu_type.hypervisor:
        return _("cpu.vm.named").format(nombre=cpu_type.hypervisor)
    return _("cpu.vm")


def load_average(values: tuple[float, ...], threads: int = 0) -> str:
    """Load at 1, 5 and 15 minutes, with the thread count as reference."""
    if not values:
        return DASH
    text = " · ".join(f"{v:.2f}" for v in values)
    return counted("cpu.load.threads", threads, carga=text) if threads else text


def cache_size(value: Optional[int]) -> str:
    """«1.25 MiB»: a cache's size with the decimals it needs, so that «4 ×
    1.25 MiB» adds up to the 5 MiB of the level."""
    if _none(value):
        return DASH
    for unit, factor in (("MiB", 1024**2), ("KiB", 1024)):
        if value >= factor:
            scaled = value / factor
            for digits in (0, 1, 2):
                if round(scaled, digits) == scaled:
                    return f"{scaled:.{digits}f} {unit}"
            return size(value)
    return f"{value} B"


def cache_size_short(value: Optional[int]) -> str:
    """«48K», «1.25M»: a cache's size where «48 KiB» doesn't fit, written
    as sysfs writes it."""
    full = cache_size(value)
    for unit, letter in ((" MiB", "M"), (" KiB", "K")):
        if full.endswith(unit):
            return full[:-len(unit)] + letter
    return full


def cache_blocks_short(count: int, short: str) -> str:
    """«4 × 32K»: a run of blocks of the cache map, labelled once."""
    return f"{count} × {short}" if count > 1 else short


def cache_block_tip(label: str, size_bytes: Optional[int], cpus) -> str:
    """«L2 P · 1.25 MiB · CPU 0, 1»: what one block of the cache map is."""
    return _("caches.map.tip").format(level=label, size=cache_size(size_bytes),
                                      cpus=_cpu_range(tuple(sorted(cpus))))


def cache_summary(cache: Cache) -> str:
    """«6 × 32 KiB, 8 vías»: how a cache hierarchy reads."""
    parts = [cache_size(cache.size_bytes)]
    if cache.instances > 1:
        parts[0] = f"{cache.instances} × {parts[0]}"
    if cache.ways:
        parts.append(counted("cache.ways", cache.ways))
    return ", ".join(parts)


def caches_summary(caches) -> str:
    """One row for all the caches of a level: «2 × 32 MiB, 16 vías», or
    «96 MiB + 32 MiB, 16 vías» when the level is not the same everywhere, as in
    a Ryzen with V-Cache on one of its two chiplets."""
    if len(caches) == 1:
        return cache_summary(caches[0])
    ordered = sorted(caches, key=lambda c: -c.size_bytes)
    parts = [f"{c.instances} × {cache_size(c.size_bytes)}" if c.instances > 1
             else cache_size(c.size_bytes) for c in ordered]
    text = " + ".join(parts)
    ways = {c.ways for c in ordered}
    if len(ways) == 1 and None not in ways:
        text += ", " + counted("cache.ways", ways.pop())
    return text


def cache_label(cache: Cache) -> str:
    keys = {"data": "cache.label.data", "instruction": "cache.label.instr"}
    return _(keys.get(cache.kind, "cache.label.unified")).format(n=cache.level)


def cache_line(cache) -> str:
    """«línea 64 B · 2 hilos»: what of the two the kernel says. An ARM's line
    size comes from its firmware, which may leave it out."""
    if not cache.line_bytes:
        return _("caches.shared.one" if cache.shared_by == 1 else "caches.shared.many").format(
            n=cache.shared_by) if cache.shared_by else ""
    if not cache.shared_by:
        return _("cpu.cache.line.alone").format(b=cache.line_bytes)
    return _("cpu.cache.line.one" if cache.shared_by == 1 else "cpu.cache.line").format(
        b=cache.line_bytes, hilos=cache.shared_by)


def from_cpu_table(value: Optional[str], translate_key=None) -> str:
    """A datum that comes from the processor table and not the silicon.

    The codename, node and package aren't read from the processor: they're
    in a table that's a snapshot of the day it was made, and one released
    later isn't there. It's said so, not with a dash, which reads as «this
    machine doesn't have it». `translate_key`, as in `core_type_label`.
    """
    return value or (translate_key or _)("cpu.notintable")


LAUNCH_MONTHS = ("cpu.launch.month.1", "cpu.launch.month.2", "cpu.launch.month.3",
                 "cpu.launch.month.4", "cpu.launch.month.5", "cpu.launch.month.6",
                 "cpu.launch.month.7", "cpu.launch.month.8", "cpu.launch.month.9",
                 "cpu.launch.month.10", "cpu.launch.month.11", "cpu.launch.month.12")
LAUNCH_QUARTERS = ("cpu.launch.quarter.1", "cpu.launch.quarter.2", "cpu.launch.quarter.3",
                   "cpu.launch.quarter.4")


def cpu_launch(cpu_type, translate_key=None) -> Optional[str]:
    """«abril de 2022 · según AMD», when the maker launched this exact model
    (`CpuType.launched`), or its quarter, «2.º trimestre de 2020 · según
    Intel»; None where there is none, which no row explains. Nor for a
    virtual processor, which isn't looked up."""
    if not cpu_type.launched or cpu_type.in_virtual_machine:
        return None
    translate = translate_key or _
    year, part = cpu_type.launched.split("-")
    if part.startswith("Q"):
        when = translate(LAUNCH_QUARTERS[int(part[1:]) - 1]).format(year=year)
    else:
        when = translate("cpu.launch.month").format(
            month=translate(LAUNCH_MONTHS[int(part) - 1]), year=year)
    return translate("cpu.launch").format(when=when, maker=cpu_type.vendor)


def x86_64_level(cpu_type: CpuType) -> Optional[str]:
    """«x86-64-v3», as distributions write it; None on another architecture."""
    level = cpu_type.x86_64_level
    return f"x86-64-v{level}" if level else None


def cpu_socket(value: Optional[str], translate_key=None) -> str:
    """A processor's package from the table, a soldered one in words of the
    interface's language (`db.SOLDERED`). Of a model sold in several, one or
    another: «FP7 o FP7r2», not a list that reads like a single name."""
    from . import db
    if value == db.SOLDERED:
        return (translate_key or _)("cpu.socket.soldered")
    if value and ", " in value:
        *others, last = value.split(", ")
        return f"{', '.join(others)} {(translate_key or _)('list.or')} {last}"
    return from_cpu_table(value, translate_key)


def amd_core_name(cpu_type: CpuType) -> Optional[str]:
    """«Zen 5» or «Zen 5c», as AMD sells an AMD's two core types: the
    family's generation, and «c» for the compact ones, which CPUID calls
    efficiency. None where the generation isn't known."""
    generation = cpu_type.zen_generation
    if generation is None or cpu_type.key not in ("performance", "efficiency"):
        return None
    return f"Zen {generation}{'c' if cpu_type.key == 'efficiency' else ''}"


def core_type_label(cpu_type: CpuType, hybrid: bool, translate_key=None) -> str:
    """`translate_key` lets fixed Spanish be asked for from outside the
    interface.

    The report is in Spanish whatever happens, so `in_spanish` goes in there
    instead of `_`; with the normal function, the report of someone with the
    interface in English would mix both languages on one page.
    """
    tr = translate_key or _
    if not hybrid:
        return tr("cpu.type.generic")
    # «P» and «E» are Intel's names; ARM calls the same thing big.LITTLE. The
    # split is the same, the name isn't, and whoever looks at their phone
    # doesn't recognize «E core» anywhere.
    if features.is_arm(cpu_type.architecture):
        keys = {"performance": "core.type.big", "efficiency": "core.type.little"}
    elif cpu_type.vendor == "AMD":
        # AMD names neither P nor E: «Zen 5» and «Zen 5c», or what its CPUID
        # says, performance and efficiency.
        if name := amd_core_name(cpu_type):
            return tr("core.type.amd.zen").format(name=name)
        keys = {"performance": "core.type.amd.performance",
                "efficiency": "core.type.amd.efficiency"}
    else:
        keys = {"performance": "core.type.p", "efficiency": "core.type.e",
                "low_power": "core.type.lpe"}
    if cpu_type.key in keys:
        return tr(keys[cpu_type.key])
    # Its core's name where the processor gives one («Cortex-A720»): a phone's
    # three types are neither big nor LITTLE.
    return tr("core.type.named").format(nombre=cpu_type.label or cpu_type.key)


def instructions(cpu_type: CpuType, limit: int | None = None) -> str:
    from .features import for_architecture

    starred, pretty = for_architecture(cpu_type.architecture)
    present = set(cpu_type.features)
    shown = [pretty.get(f, f.upper()) for f in starred if f in present]
    if cpu_type.smt:
        shown.insert(0, "HT" if cpu_type.vendor == "Intel" else "SMT")
    if limit is not None and len(shown) > limit:
        return ", ".join(shown[:limit]) + f" (+{len(shown) - limit})"
    return ", ".join(shown) if shown else DASH


def power_headline(power: Power) -> str:
    """A short line putting the power draw in context: "of 65 W sustained".
    With several processors, that it is all of theirs, or whose."""
    if power.package_w is None:
        return ""
    if power.processors:
        return _several_processors_headline(power)
    if power.limit_long_w:
        return _("cpu.power.headline").format(
            pct=f"{power.load_percent:.0f}", w=f"{power.limit_long_w:g}")
    return ""


def _several_processors_headline(power: Power) -> str:
    """«17 % de 190 W · 2 procesadores»; without every one's limit, how many
    there are; and whose the figure is, where one's couldn't be measured."""
    measured = [p.number for p in power.processors if p.package_w is not None]
    if len(measured) < len(power.processors):
        return " · ".join(_("cpu.processor.only").format(n=number) for number in measured)
    if power.load_percent is None:
        return _("cpu.power.together").format(n=len(measured))
    return _("cpu.power.headline.many").format(
        pct=f"{power.load_percent:.0f}", w=f"{power.sustained_limit_w:g}", n=len(measured))


def has_cpu_power_limit(power: Power, kind: str) -> bool:
    """Whether any processor's PL1 (`kind` «long») or PL2 («short») is known."""
    return any(getattr(own, f"limit_{kind}_w") or getattr(own, f"limit_{kind}_unlimited")
               for own in (power, *power.processors))


def _each_ones_limit(power: Power, kind: str) -> dict[int, str]:
    """Each processor's, by its number, those that are known."""
    return {own.number: power_limit(getattr(own, f"limit_{kind}_w"), None,
                                    getattr(own, f"limit_{kind}_unlimited"))
            for own in power.processors
            if getattr(own, f"limit_{kind}_w") or getattr(own, f"limit_{kind}_unlimited")}


def alike_power_limits(power: Power, kind: str) -> bool:
    """Whether every processor has the same one."""
    each = _each_ones_limit(power, kind)
    return len(each) == len(power.processors) and len(set(each.values())) == 1


def cpu_power_limit(power: Power, kind: str, with_window: bool = True) -> str:
    """PL1 (`kind` «long») or PL2 («short»): «95 W (ventana de 10.0 s)». With
    several processors, that it is each one's, or each one's own where they
    differ or one's isn't known."""
    text = power_limit(getattr(power, f"limit_{kind}_w"),
                       getattr(power, f"window_{kind}_s") if with_window else None,
                       getattr(power, f"limit_{kind}_unlimited"))
    if not power.processors:
        return text
    if alike_power_limits(power, kind):
        return _("cpu.limit.each").format(limit=text)
    return " · ".join(_("cpu.processor.value").format(n=number, value=value)
                      for number, value in _each_ones_limit(power, kind).items()) or text


def cpu_power_limits_line(power: Power) -> str:
    """The terminal's: «95 W sostenido · 114 W de pico», and with several
    processors «…, por procesador», or a line's worth of each."""
    def line(own) -> str:
        def one(kind: str) -> str:
            if getattr(own, f"limit_{kind}_unlimited"):
                return power_limit(None, None, True)
            return watts(getattr(own, f"limit_{kind}_w"))
        return _("cli.dump.limits.value").format(sustained=one("long"), peak=one("short"))

    if not power.processors:
        return line(power)
    if all(alike_power_limits(power, kind) for kind in ("long", "short")):
        return _("cpu.limit.each").format(limit=line(power))
    return " · ".join(_("cpu.processor.value").format(n=own.number, value=line(own))
                      for own in power.processors
                      if any(own.number in _each_ones_limit(power, kind) for kind in ("long", "short")))


# The idle bar's tones, from the lightest state to the deepest: the deeper it
# sleeps, the more it looks like the background. What stands out is the active.
_IDLE_TONES = ("accent/0.6", "accent/0.4", "accent/0.25", "accent/0.15", "line")


_CORETEMP_PACKAGE = re.compile(r"^Package id (\d+)$")
_CORETEMP_CORE = re.compile(r"^Core (\d+)$")


def bus_address(device: str) -> str:
    """«0x50» for the I2C device «0-0050»: the address, as on the board's
    documentation and in `i2cdetect`."""
    return f"0x{device.rsplit('-', 1)[-1][-2:]}"


def sensor_label(sensor) -> str:
    """A sensor's name in the tree, in the interface's language.

    Only the labels `coretemp` publishes in English: «Package id 0» is
    «Paquete» and «Core 3», «Núcleo 3». The model keeps them as they are,
    which the report and the CSV want; other chips' are the maker's and
    aren't touched.
    """
    if sensor.chip == "coretemp":
        if (match := _CORETEMP_PACKAGE.match(sensor.label)):
            number = int(match.group(1))
            # Under its own processor's name (`DerivedSensors._by_processor`),
            # which package it is is already said.
            if number == 0 or sensor.device_key.startswith("cpu:"):
                return _("sensor.package")
            return f'{_("sensor.package")} {number}'
        if (match := _CORETEMP_CORE.match(sensor.label)):
            key = {"performance": "sensor.core.p", "efficiency": "sensor.core.e",
                   "low_power": "sensor.core.lpe"}.get(
                sensor.core_type or "", "sensor.core")
            number = sensor.core_number
            return _(key).format(n=int(match.group(1)) if number is None else number)
    # A laptop's firmware names its fans as the kernel's attributes do.
    if (key := _FAN_LABELS.get(sensor.label)) is not None:
        return _(key)
    return sensor.label


_FAN_LABELS = {"cpu_fan": "sensor.fan.cpu", "gpu_fan": "sensor.fan.gpu"}


def idle_name(name: str) -> str:
    """«C2», not «C2_ACPI».

    `intel_idle` appends «_ACPI» to the states it takes from the firmware's
    table when it has none of its own for that processor. It says where the
    state came from, not which state it is.
    """
    return name[:-len("_ACPI")] if name.endswith("_ACPI") else name


class Segment(NamedTuple):
    """A stacked bar's segment. `key` is what it is, raw, and what the bar
    goes by; `label` and `tooltip` are only painted."""

    key: str
    label: str
    value: float
    token: str
    tooltip: str = ""


def idle_segments(states) -> list[Segment]:
    """The idle bar's segments: the active part and each state, out of 100."""
    asleep = sum(e.percent for e in states)
    spans = [Segment("active", _("cpu.idle.active"),
                      max(0.0, round(100.0 - asleep, 1)), "accent")]
    timed = [e for e in states if e.percent > 0]
    for i, state in enumerate(timed):
        # The deepest always in the background's tone.
        tone = _IDLE_TONES[-1] if i == len(timed) - 1 and len(timed) > 1 \
            else _IDLE_TONES[min(i, len(_IDLE_TONES) - 2)]
        spans.append(Segment(state.name, idle_name(state.name), state.percent, tone))
    return spans


def idle_line(states) -> Optional[str]:
    """«C1 y C2 son estados de reposo: cuanto más alto el número…»: what the
    bar's states are, in one short line. How long the deepest one lasts,
    and whose numbering it is, goes on hover (`idle_deepest`)."""
    names = [idle_name(e.name) for e in states if e.percent > 0 and e.name != "POLL"]
    if not names:
        return None
    return counted("cpu.idle.line", len(names), names=enumeration(names))


def idle_deepest(states) -> Optional[str]:
    """«C2, the deepest idle: between 54 % and 73 % depending on the thread.»"""
    if not states:
        return None
    deepest = states[-1]
    # «C2_ACPI»: intel_idle took the states from the firmware's _CST table
    # (intel_idle_init_cstates_acpi), and the number is ACPI's level, not the
    # processor's C-state. «C2 is this processor's deepest», on a Comet
    # Lake that goes far deeper, was not true.
    acpi = deepest.name.endswith("_ACPI")
    # One decimal, as every share of time at rest (docs/convenciones.md).
    low, high = f"{deepest.low:.1f}", f"{deepest.high:.1f}"
    # One thread, or all alike: one figure, not «between 77 % and 77 %».
    share = (_("cpu.idle.share.one").format(pct=low) if low == high
             else _("cpu.idle.share.range").format(bajo=low, alto=high))
    if acpi:
        share = share[:1].upper() + share[1:]
    sentence = _("cpu.idle.deepest.acpi") if acpi else _("cpu.idle.deepest")
    return sentence.format(nombre=idle_name(deepest.name), tiempo=share)


def power_breakdown(power: Power) -> str:
    """The breakdown by domain, which explains a low idle power draw."""
    parts = [
        (f'{_("power.cores")} {watts(power.core_w)}', power.core_w),
        (f'{_("power.uncore")} {watts(power.uncore_w)}', power.uncore_w),
        (f'{_("power.igpu")} {watts(power.graphics_w)}', power.graphics_w),
        (f"DRAM {watts(power.dram_w)}", power.dram_w),
    ]
    return " · ".join(text for text, value in parts if value is not None)


def power_tooltip(power: Power) -> str:
    measured = [p for p in power.processors if p.package_w is not None]
    package = (_("power.processors").format(n=len(measured)) if len(measured) > 1
               else _("power.package"))
    lines = [f'{package} {watts(power.package_w)}']
    if breakdown := power_breakdown(power):
        lines.append(breakdown.replace(" · ", "\n"))
    if measured:
        lines.append("\n" + "\n".join(
            _("cpu.processor.value").format(n=p.number, value=watts(p.package_w)) for p in measured))
    limits = [f'{_(key)} {cpu_power_limit(power, kind, with_window=False)}'
              for key, kind in (("power.pl1", "long"), ("power.pl2", "short"))
              if has_cpu_power_limit(power, kind)]
    if limits:
        lines.append("\n" + "\n".join(limits))
    return "\n".join(lines)


def plural(amount: int, singular: str, plural_: str) -> str:
    """The word that fits the quantity.

    Seems trivial until a machine with a single memory module reads «1
    modules read» and thinks the program is broken. When someone is going to
    trust the figures, agreement is part of trusting.
    """
    return singular if amount == 1 else plural_


def cores(n: int) -> str:
    """«1 núcleo», «8 núcleos»."""
    return _("home.cores.one" if n == 1 else "home.cores.many").format(n=n)


# How the split of a hybrid processor names each core type, short.
CORE_TYPE_SHORT = {
    "intel": {"performance": "core.short.p", "efficiency": "core.short.e",
              "low_power": "core.short.lpe"},
    "amd": {"performance": "core.short.amd.performance",
            "efficiency": "core.short.amd.efficiency"},
    "arm": {"performance": "core.short.big", "efficiency": "core.short.little"},
}


def cores_by_type(cpu) -> str:
    """«14 núcleos (6 P + 8 E)»: a hybrid's cores with how many of each type,
    named as `core_type_label` names them; «8 núcleos» otherwise."""
    total = cores(cpu.total_cores)
    split = [t for t in cpu.types if t.cores]
    if not cpu.hybrid or len(split) < 2:
        return total
    parts = []
    for cpu_type in split:
        if features.is_arm(cpu_type.architecture):
            family = "arm"
        else:
            family = "amd" if cpu_type.vendor == "AMD" else "intel"
        key = CORE_TYPE_SHORT[family].get(cpu_type.key)
        name = (family == "amd" and amd_core_name(cpu_type)) or (
            _(key) if key else cpu_type.label or cpu_type.key)
        parts.append(f"{cpu_type.cores} {name}")
    return _("home.cores.split").format(nucleos=total, tipos=" + ".join(parts))


def cpu_header_line(cpu) -> str:
    """CPU's header, one line of what sets this machine apart: «8 núcleos ·
    16 hilos · AM4». A virtual machine says so first; the sockets, only
    above one. The codename, process, architecture and the package's pins
    are in the page's tables, not repeated here."""
    primary = cpu.types[0] if cpu.types else None
    parts = []
    if primary is not None and (vm := virtual_machine(primary)):
        parts.append(vm)
    parts += [cores_by_type(cpu), threads(cpu.total_threads)]
    if cpu.sockets > 1:
        parts.append(_("cpu.sockets.many").format(n=cpu.sockets))
    if primary is not None and primary.socket:
        # «AM4», not «AM4 (PGA-1331)»: the pins are in the table's row.
        parts.append(cpu_socket(primary.socket).split(" (", 1)[0])
    return " · ".join(p for p in parts if p)


def threads(n: int) -> str:
    """«1 hilo», «16 hilos»."""
    return _("home.threads.one" if n == 1 else "home.threads.many").format(n=n)


def unique_id(raw: Optional[str]) -> Optional[str]:
    """A part's unique identifier, or nothing if it identifies nothing.

    All zeros is a driver's way of saying it doesn't have one.
    """
    if not raw or not raw.strip().strip("0"):
        return None
    return raw.strip()


_DMI_DATE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")


def bios_date(raw: Optional[str]) -> Optional[str]:
    """The BIOS date without ambiguity: «2025-10-28».

    The firmware writes it as month/day/year, American style, and painted as
    is «06/08/2023» reads in Spain as the sixth of August when it's the
    eighth of June. Year-month-day can't be confused. What doesn't have that
    shape is left as it comes: better than inventing an order.
    """
    if not raw:
        return None
    parts = _DMI_DATE.fullmatch(raw.strip())
    if parts is None:
        return raw.strip()
    month, day, year = (int(p) for p in parts.groups())
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return raw.strip()
    return f"{year:04d}-{month:02d}-{day:02d}"


def bios_summary(board) -> str:
    """«AMI 1.80 (2023-06-08)»: whose the BIOS is, which, and from when."""
    together = " ".join(p for p in (short_vendor(board.bios_vendor), board.bios_version) if p)
    date = bios_date(board.bios_date)
    return f"{together} ({date})" if together and date else together or DASH


def lock_tooltip(note) -> str:
    """What a datum missing for permissions says on its padlock.

    Why it's missing, in the note's words, and what happens on clicking it.
    """
    return f"{note.message}\n\n{_('lock.tip.outdated' if note.helper_outdated else 'lock.tip')}"


def permission_action(note) -> str:
    """The button of a note that needs permissions: give them, or update the
    installed helper when it is from another version."""
    return _("perm.replace.button") if note.helper_outdated else _("perm.read.button")


# A notice's heading by what it needs, where the note brings none. Graphics
# says two of them its own way (`pages/graphics.py`).
NEED_TITLES = {
    Need.ROOT: "note.needsroot",
    Need.DATABASE: "note.database",
    Need.HARDWARE: "note.hardware",
    Need.PACKAGE: "note.package",
    Need.DRIVER: "note.needsmodule",
    Need.PLATFORM: "note.platform",
    Need.ERROR: "note.failed",
    Need.KERNEL: "note.kernel",
}


def note_title(note, titles: dict = NEED_TITLES) -> str:
    """A notice's heading: the note's own, else the one of its kind."""
    return note.title or _(titles.get(note.need, note.need.value))


# What each note is about, by its path, for a list of them out of their
# pages: the terminal's. A card's number is a «*». The notes that permissions
# solve bring theirs (`Note.what`), which the window counts and lists.
NOTE_NAMES = {
    "batteries": "nav.battery", "board": "nav.board", "board.name": "missing.board.name",
    "board.packages.pciids": "missing.pciids",
    "cpu.clocks.base_hz": "what.cpu.base", "cpu.clocks.bus_hz": "missing.cpu.bus",
    "cpu.clocks.current_hz": "missing.cpu.clock", "cpu.clocks.driver": "missing.cpu.driver",
    "cpu.clocks.max_hz": "missing.cpu.max", "cpu.clocks.max_turbo_hz": "missing.cpu.maxturbo",
    "cpu.clocks.turbo_enabled": "missing.cpu.turbo", "cpu.codename": "missing.cpu.codename",
    "cpu.caches": "nav.caches", "cpu.cpuid": "missing.cpu.cpuid",
    "cpu.identity": "missing.cpu.identity", "cpu.idle_states": "missing.cpu.idle",
    "cpu.power": "what.cpu.power", "cpu.power.core_w": "missing.cpu.corepower",
    "cpu.power.limits": "missing.cpu.limits", "cpu.socket": "what.cpu.socket",
    "cpu.technology": "missing.cpu.technology", "cpu.temp_c": "missing.cpu.temp",
    "cpu.thermal_throttle": "missing.cpu.throttle", "cpu.topology": "missing.cpu.topology",
    "cpu.types": "missing.cpu.identity", "cpu.usage_percent": "missing.cpu.usage",
    "cpu.voltage_v": "what.cpu.voltage",
    "disks": "nav.storage", "disks.health": "what.disks.health",
    "gpus": "nav.graphics", "gpus.*": "missing.gpu", "gpus.*.metrics": "missing.gpu.metrics",
    "gpus.*.power_w": "what.gpu.power", "gpus.*.temp_c": "missing.gpu.temp",
    "gpus.*.usage": "what.gpu.usage", "gpus.*.vmem": "missing.gpu.vmem",
    "gpus.apis": "missing.gpu.apis", "gpus.apis.failed": "missing.gpu.apis",
    "gpus.apis.opencl": "missing.gpu.apis", "gpus.apis.vaapi": "missing.gpu.apis",
    "gpus.apis.vulkan": "missing.gpu.apis",
    "gpus.displays": "missing.gpu.displays", "gpus.load": "what.gpu.usage",
    "gpus.nvidia": "missing.gpu.nvidia", "gpus.packages.apis": "missing.gpu.apis",
    "gpus.packages.nvml": "missing.gpu.nvml", "gpus.packages.pnpids": "missing.pnpids",
    "memory.traffic": "what.memory.traffic", "modules": "what.memory.modules",
    "network": "nav.network", "network.packages.usbids": "missing.usbids",
    "packages": "missing.packages", "pci_devices": "nav.devices", "platform": "missing.platform",
    "privileged.agent": "missing.agent", "privileged.pkexec": "missing.permissions",
    "privileged.python3": "missing.permissions", "report.cpu.lowpower": "missing.cpu.lowpower",
    "report.power.discarded": "missing.power.discarded",
    "sensors": "nav.sensors", "sensors.bmc": "missing.board.sensors",
    "sensors.derived": "nav.sensors", "spd": "missing.spd",
    "supply": "supply.title",
    "system": "nav.system", "system.boot.systemctl": "missing.systemctl",
    "system.health": "missing.system.health", "system.kernel": "missing.kernel",
    "system.kmod": "missing.kmod", "system.memory": "missing.system.memory",
    "system.vulnerabilities": "missing.vulnerabilities", "system.xdg-open": "missing.xdgopen",
    "usb_devices": "nav.devices",
}
_GPU_NUMBER = re.compile(r"^gpus\.\d+")


def note_name(note) -> str:
    """The name of what a note says is missing, «Memory traffic»; empty for a
    path nobody named, which a test doesn't let pass."""
    path = _GPU_NUMBER.sub("gpus.*", note.path)
    if path.startswith("cpu.types."):
        path = "cpu.types"
    return note.what or (_(NOTE_NAMES[path]) if path in NOTE_NAMES else "")


def permission_title(note, title: str) -> str:
    """A notice's title: the page's own, or that the helper is out of date."""
    return _("perm.outdated.title") if note.helper_outdated else title


# What a note says when it asks for nothing (docs/convenciones.md): this
# machine doesn't publish it, or Silux doesn't read
# it yet. Its datum shows «—» with the why in its tooltip, and a folded grey
# line sums them up, instead of a notice. Permissions, a module to load, a
# package to install or a kernel to update ask for something, and stay notices.
INFORMATIVE_NEEDS = (Need.HARDWARE, Need.DATABASE)


def is_informative(note) -> bool:
    return note.need in INFORMATIVE_NEEDS


def is_absent_by_design(note, board) -> bool:
    """Whether a note only says what the firmware of a machine described by a
    device tree has no table for, as every such machine: it asks for nothing
    and nothing failed, so it goes folded and after what there is."""
    return note.need is Need.PLATFORM and board.named_by_device_tree


def note_line(note) -> str:
    """A note in one paragraph: what it says and its hint."""
    return " ".join(part for part in (note.message, note.hint) if part)


def note_tip(note) -> str:
    """The why of a «—», for its tooltip: what the note says and its hint."""
    return "\n\n".join(part for part in (note.message, note.hint) if part)


def one_permission_notice(notes) -> list:
    """A page's notes with those that need permissions as one, where the
    first of them was: one line that says how many, and under «More
    information» what each says and why, with one button. Two notices alike
    in a row, each with its button, read as the same twice; each its line
    in one notice was two or three lines where one goes."""
    root = [n for n in notes if n.need is Need.ROOT]
    if len(root) < 2:
        return list(notes)
    messages = list(dict.fromkeys(n.message for n in root if n.message))
    hints = " ".join(dict.fromkeys(n.hint for n in root if n.hint))
    joined = dataclasses.replace(
        root[0],
        message=_("perm.notice.title.many").format(n=len(root)),
        hint="\n".join(messages + ([hints] if hints else [])),
        helper_outdated=any(n.helper_outdated for n in root),
        title="", key="")
    merged, placed = [], False
    for note in notes:
        if note.need is not Need.ROOT:
            merged.append(note)
        elif not placed:
            merged.append(joined)
            placed = True
    return merged


# How the kernel names a link's duplex, and by which key it's said here.
# What's not in the table («unknown», from an interface without a cable) isn't
# painted: it's not a duplex, there's just no negotiation.
DUPLEX = {"full": "net.duplex.full", "half": "net.duplex.half"}


def link_speed(interface) -> Optional[str]:
    """«2.5 Gb/s»: the speed the link was negotiated at."""
    return network_speed(interface.speed_mbps)


def network_speed(mbps: Optional[int]) -> Optional[str]:
    """«2.5 Gb/s» or «100 Mb/s», or None without one."""
    if not mbps:
        return None
    return f"{mbps / 1000:g} Gb/s" if mbps >= 1000 else f"{mbps} Mb/s"


def wifi_speed(kbps: Optional[int]) -> Optional[str]:
    """«234 Mb/s», «6.5 Mb/s» or «2.4 Gb/s»: a Wi-Fi speed, rounded, as its
    steps aren't round figures."""
    if not kbps:
        return None
    if kbps >= 1_000_000:
        return f"{figure(kbps / 1e6, 1)} Gb/s"
    return f"{figure(kbps / 1000, 1 if kbps < 10_000 else 0)} Mb/s"


def card_maximum(interface) -> Optional[str]:
    """The fastest a network card can go: a wired one's is a round figure; a
    Wi-Fi's, «867 Mb/s, en 5 GHz», with the band if it goes slower in another."""
    if interface.kind != "wifi":
        return network_speed(interface.card_max_mbps)
    speed = wifi_speed((interface.card_max_mbps or 0) * 1000)
    if speed is None or not interface.card_max_bands:
        return speed
    return _("net.wifi.max.band").format(
        speed=speed, bands=enumeration([f"{band:g}" for band in interface.card_max_bands]))


def wifi_channel(link) -> Optional[str]:
    """«60 · 5 GHz · 80 MHz de ancho»: where the card and its router talk."""
    if link is None or link.channel is None:
        return None
    parts = [str(link.channel), f"{link.band_ghz:g} GHz"]
    if link.width_mhz:
        parts.append(_("net.wifi.width").format(mhz=link.width_mhz))
    return " · ".join(parts)


def wifi_signal(link) -> Optional[str]:
    """«−69 dBm»."""
    return None if link is None or link.signal_dbm is None else f"−{-link.signal_dbm} dBm"


def usb_narrower(interface) -> Optional[str]:
    """That a board's card goes through a USB port slower than it."""
    if not interface.usb_mbps:
        return None
    return _("net.usb.narrower").format(
        usb=network_speed(interface.usb_mbps),
        card=network_speed(max(interface.card_max_mbps or 0, interface.speed_mbps or 0)))


def link_summary(interface) -> Optional[str]:
    """«2.5 Gb/s · dúplex completo»: how the link was negotiated; a Wi-Fi's,
    the fastest it went each way in the last minute; before it, the download's
    so far and that the upload is still being measured, or that nothing is
    known yet. After it, a way nothing was seen of isn't named."""
    if (link := interface.wifi) is not None:
        ways = [_(key).format(speed=speed) for key, speed in (
            ("net.wifi.down", wifi_speed(link.rx_kbps)),
            ("net.wifi.up", wifi_speed(link.tx_kbps))) if speed]
        if link.speed_pending:
            return _("net.wifi.seconds").format(down=ways[0]) if ways else _("net.wifi.pending")
        return _("net.wifi.minute").format(ways=enumeration(ways)) if ways else None
    speed = link_speed(interface)
    if speed is None:
        return None
    key = DUPLEX.get((interface.duplex or "").lower())
    return f"{speed} · {_(key)}" if key else speed


def rate(value: Optional[float], bits: bool = False) -> str:
    """A transfer rate: «2.1 MB/s» or «17.6 Mb/s», to choose.

    Both units are right and differ by a factor of eight, which is exactly
    what confuses: the same link is 116 MB/s in a download manager and
    931 Mb/s in a speed test. As there's no answer good for everyone, both
    are offered and the viewer decides.

    Both in powers of a thousand, not 1024. That's networking's convention
    (a «gigabit» link is a billion bits per second), and following it makes
    the two units match each other and what a speed test shows, exactly eight
    times. With powers of 1024 it would come out 976 and nobody would see
    where the difference comes from. Accumulated totals are decimal too
    (`decimal_size`), like the disks they end up on.
    """
    if _none(value):
        return DASH
    value = float(value) * (8 if bits else 1)
    scale = ((1e9, "Gb/s" if bits else "GB/s"),
              (1e6, "Mb/s" if bits else "MB/s"),
              (1e3, "kb/s" if bits else "kB/s"))
    for factor, unit in scale:
        if value >= factor:
            return f"{value / factor:.1f} {unit}"
    return f"{value:.0f} {'b/s' if bits else 'B/s'}"


def shown_unit(unit: str, fahrenheit: bool = False, bits: bool = False) -> tuple[float, float]:
    """What a figure on screen is of the value a chart keeps in its base
    unit: by how much, and plus how much. A chart's scale is round in what
    is read: 60, 80 and 100 °F, and not the 68 °F that 20 °C are."""
    if unit == "°C" and fahrenheit:
        return 9 / 5, 32.0
    if unit == "B/s" and bits:
        return 8.0, 0.0
    return 1.0, 0.0


def interface_state(interface: NetworkInterface) -> str:
    """The link's state, in one word."""
    if not interface.up:
        # Telling «off» from «on but unplugged» saves a look behind the
        # machine, but only makes sense where there's a cable: a bridge for
        # virtual machines or a tunnel is stopped, not unplugged.
        cabled = interface.kind in ("ethernet", "wifi")
        if cabled and interface.carrier is False:
            return _("net.state.nosignal" if interface.kind == "wifi"
                     else "net.state.nocable")
        return _("net.state.down")
    if interface.ipv4 or interface.ipv6:
        return _("net.state.up")
    return _("net.state.noaddress")


def rpm(value: Optional[int]) -> str:
    return DASH if _none(value) else f"{int(value)} RPM"


def fan_duty(rpm_value: Optional[int], percent_value: Optional[float]) -> Optional[float]:
    """The duty asked of a fan, or None for a 0 with the fan turning: some
    amdgpu cards read it so, and «0 %» beside 1621 RPM said it had stopped."""
    return None if percent_value == 0 and rpm_value else percent_value


def fan(rpm_value: Optional[int], percent_value: Optional[float],
        fans: Optional[int] = None) -> str:
    """The fan, with both figures or whichever there is, and how many fans
    when there are several.

    amdgpu publishes the revolutions; NVML the percentage, and since R555
    the revolutions too. Putting «—» with «(0.0 %)» looked as if one datum
    were missing and another extra, when both say it's stopped.
    """
    if _none(rpm_value) and _none(percent_value):
        return DASH
    # Its revolutions say it, whatever the PWM duty asks: «0 %» next to
    # a fan spinning down read as a broken reading, and a fan spinning
    # with its duty read as 0 is not stopped.
    if rpm_value == 0:
        text = _("fan.stopped.rpm")
    elif _none(rpm_value):
        # A percentage is what the driver asks, not a measure: 0 % is no
        # proof the fan has stopped.
        text = _("fan.at").format(p=percent(percent_value))
    else:
        text = f"{int(rpm_value)} RPM"
        if not _none(percent_value) and percent_value != 0:
            text += f"   ({percent(percent_value)})"
    if fans and fans > 1:
        text += f" · {_('fan.count').format(n=fans)}"
    return text


def fan_tip(gpu) -> str:
    """What the fan's figures are: a stop by its revolutions, the driver's
    target when there's only a percentage, the first fan's with several."""
    if gpu.fan_rpm == 0 and not gpu.integrated:
        return _("gpu.tip.fan.zerorpm")
    if _none(gpu.fan_rpm) and not _none(gpu.fan_percent):
        return _("gpu.tip.fan.target")
    if not _none(gpu.fan_rpm) and gpu.fan_count and gpu.fan_count > 1:
        return _("gpu.tip.fan.first")
    return ""


# What a legal name carries after the name, and nobody says.
_LEGAL_FORM = re.compile(
    r"[,\s]+(?:Co\.?,?\s*Ltd\.?|Inc\.?|Corp(?:oration)?\.?|Ltd\.?|Limited|LLC|GmbH"
    r"|S\.?A\.?|AG|B\.?V\.?|A\.\s?[SŞ]\.?)$", re.IGNORECASE)
_BRAND_IN_BRACKETS = re.compile(r"\[([^\]]+)\]\s*$")
# What usb.ids adds after some makers: «Microchip Technology, Inc. (formerly SMSC)».
_FORMER_NAME = re.compile(r"\s*\(formerly [^)]*\)\s*$", re.IGNORECASE)


def maker(name: Optional[str]) -> Optional[str]:
    """A maker's brand, not its legal name.

    «Micro-Star International Co., Ltd. [MSI]» is an MSI and «Tul
    Corporation / PowerColor» a PowerColor. The firmware and `pci.ids` give
    the company's name; what's on the box is kept here. First the known ones
    (`model.short_vendor`), then what `pci.ids` itself marks as the brand
    (in brackets, or after the slash) and, failing that, the legal form at
    the end is dropped.
    """
    if not name:
        return None
    known = short_vendor(name)
    if known != name:
        return known
    if (bracketed := _BRAND_IN_BRACKETS.search(name)):
        return bracketed.group(1).split("/")[0]
    if " / " in name:
        return name.rsplit(" / ", 1)[1].strip()
    clean = _FORMER_NAME.sub("", name).strip() or name.strip()
    while (short := _LEGAL_FORM.sub("", clean)) != clean and short:
        clean = short
    # What's left of a full stop, never part of a brand.
    return clean.rstrip(" .") or clean


# A graphics card's memory maker, as amdgpu writes it: lowercase words of its
# own list (`mem_info_vram_vendor`, amdgpu_vram_mgr.c). Matched whole, so
# that a JEDEC name like «Infineon (Siemens)» is left alone.
_VRAM_MAKERS = {"samsung": "Samsung", "infineon": "Infineon", "elpida": "Elpida",
                "etron": "Etron", "nanya": "Nanya", "hynix": "SK Hynix",
                "mosel": "Mosel Vitelic", "winbond": "Winbond", "esmt": "ESMT",
                "micron": "Micron"}


def vram_maker(name: Optional[str]) -> Optional[str]:
    """The brand of a graphics card's memory chips."""
    if not name:
        return None
    return _VRAM_MAKERS.get(name.strip().lower()) or maker(name)


def memory_maker(name: Optional[str]) -> Optional[str]:
    """A memory module's maker, also when the firmware writes its JEDEC code.

    MSI's writes «04EF» (bank 5, Team Group) where others write the name: the
    first byte counts continuation codes, the second is the code, both with
    their parity bit.
    """
    if name and re.fullmatch(r"[0-9A-Fa-f]{4}", name.strip()):
        from .spd import _vendor
        code = int(name.strip(), 16)
        # Code 0 is no maker's, with or without its parity bit: a filler.
        if code & 0x7F == 0:
            return None
        vendor_name = _vendor(code >> 8, code & 0xFF)
        return maker(vendor_name) if vendor_name else _("mem.maker.code").format(codigo=name.strip())
    return maker(name)


def with_maker(vendor: Optional[str], model: Optional[str]) -> Optional[str]:
    """A product's name starting with its brand.

    `pci.ids` gives the model without the maker: «RTL8111/8168/8211/8411 PCI
    Express Gigabit Ethernet Controller» doesn't say it's a Realtek, which
    is the first thing looked for. If the model already starts with the
    brand, it isn't repeated.
    """
    if not model:
        return None
    brand = maker(vendor)
    if not brand or model.lower().startswith(brand.lower()):
        return model
    return f"{brand} {model}"


def network_kind(kind: Optional[str]) -> str:
    """An interface's type, said in the interface's language: «Ethernet»,
    «Wi-Fi», «Bridge». The provider keeps the key, not the text."""
    if not kind:
        return DASH
    text = _(f"net.kind.{kind}")
    return kind if text == f"net.kind.{kind}" else text


# What an interface may lack, and how the card's foot names it.
INTERFACE_DEVICE_FIELDS = {
    "net.field.mac": "net.na.mac",
    "gpu.field.driver": "net.na.driver",
    "storage.col.model": "net.na.model",
    "net.field.slot": "net.na.slot",
}


# One sentence per card of a graphics card's page, by its group.
SILENT_GPU = {"card": "gpu.na.silent.card", "memory": "gpu.na.silent.memory",
              "clocks": "gpu.na.silent.clocks", "sensors": "gpu.na.silent.sensors"}


def silent_gpu_rows(labels: list[str], driver: Optional[str], group: str) -> tuple[str, str]:
    """«nouveau no da más sensores» and its tooltip: one short sentence for
    what a card's driver gives no value for, without listing or counting
    them; the tooltip names each row."""
    sentence = _(SILENT_GPU[group]).format(driver=driver or _("gpu.na.silent.nodriver"))
    return sentence, "\n".join(labels)


def unpublished_by_driver(driver: Optional[str]) -> str:
    """The why of a «—» on a row every dedicated card has: the card has it,
    its driver doesn't publish it."""
    if not driver:
        return _("gpu.na.dedicated.nodriver")
    return _("gpu.na.dedicated").format(driver=driver)


def interface_missing(interface) -> list[str]:
    """The fields of INTERFACE_DEVICE_FIELDS this interface doesn't have."""
    values = {
        "net.field.mac": interface.mac,
        "gpu.field.driver": interface.driver,
        "storage.col.model": network_model(interface),
        "net.field.slot": interface.pci_slot or interface.usb_port,
    }
    return [key for key in INTERFACE_DEVICE_FIELDS if not values[key]]


def usb_port(port: Optional[str]) -> Optional[str]:
    """«bus 1, puerto 3» for the kernel's «1-3»; «puerto 3.2» is port 2 of a
    hub on port 3."""
    if not port or "-" not in port:
        return None
    bus, _sep, path = port.partition("-")
    return _("net.usbport").format(bus=bus, puerto=path)


def interface_footnote(interface, missing: Optional[list] = None) -> Optional[str]:
    """«No tiene dirección física, driver, modelo ni ranura PCI: es una
    interfaz virtual, sin tarjeta detrás.» `missing`, the fields to name;
    all it lacks when not given."""
    missing = interface_missing(interface) if missing is None else missing
    if not missing:
        return None
    fields = enumeration([_(INTERFACE_DEVICE_FIELDS[key]) for key in missing], "list.nor")
    if interface_is_virtual(interface):
        return _("net.na.virtual").format(fields=fields)
    return _("net.na.device.many" if len(missing) > 1 else "net.na.device").format(fields=fields)


def interface_is_virtual(interface) -> bool:
    """A software interface, with no card behind it."""
    return interface.kind in ("virtual", "loopback", "puente")


def network_model_source(interface) -> str:
    """Where a card's model comes from, when neither it nor the system's
    lists say it (`NetworkInterface.model_source`); "" when they do."""
    from . import db

    key = {"kernel": "net.model.kernel", "phy": "net.model.phy",
           "firmware": "net.model.firmware",
           "unsaid": "net.model.unsaid"}.get(interface.model_source or "")
    return _(key).format(linux=db.network_cards_linux()) if key else ""


def network_model(interface) -> Optional[str]:
    """A network card's model with the brand; «Broadcom Wi-Fi» where nothing
    says which of the maker's it is."""
    if interface.model_source == "unsaid":
        return _("net.model.maker").format(maker=interface.vendor)
    return with_maker(interface.vendor, interface.model)


def network_name(interface) -> str:
    """What a network card is called: its model with the brand, or the
    interface's name if the model isn't known."""
    return network_model(interface) or interface.name


# The kernel appends to some chips' names where it found them: the Super
# I/O's address («it8688_40050607») or the network card's MDIO bus
# («r8169_0_600:00»). It tells two identical ones apart; it's not for reading.
_CHIP_ADDRESS = re.compile(r"(?:_[0-9a-f]{6,}|_\d+_[0-9a-f]+:\d+)$")


def sensor_source(sensor) -> str:
    """Where a sensor is read, for its tooltip: its chip and input, or in
    plain words what the kernel calls by a maker's name on any processor."""
    from .providers.derived import RAPL_CHIP

    if sensor.chip == RAPL_CHIP:
        return _("sensors.source.rapl")
    return f"{sensor.chip} · {sensor.key}"


# What a chip is called on screen when two readings of a device need it:
# the maker or the table, not the kernel's driver name.
_CHIP_NAMES = {"acpitz": "ACPI", "asus": "ASUS", "dell_smm": "Dell", "thinkpad": "ThinkPad",
               "hp": "HP", "gigabyte_wmi": "Gigabyte", "asus_wmi_sensors": "ASUS",
               "prom21_xhci": "AMD"}


def chip_name(chip: str) -> str:
    """A sensor chip's name without the address the kernel appends, and in
    plain words where it is a maker's firmware, the ACPI table or a chipset
    (an Intel PCH's driver is `pch_` and its generation)."""
    bare = _CHIP_ADDRESS.sub("", chip)
    if bare.startswith("pch_"):
        return "Intel"
    return _CHIP_NAMES.get(bare, bare)


# What an embedded controller publishes, counted by branch: «4 ventiladores».
_EC_KINDS = {"cat.temperature": "sensors.ec.temperatures", "cat.fan": "sensors.ec.fans",
             "cat.power": "sensors.ec.powers", "cat.voltage": "sensors.ec.voltages",
             "cat.current": "sensors.ec.currents", "cat.energy": "sensors.ec.energies"}


def ec_tip(categories: dict) -> Optional[str]:
    """The tooltip of an embedded controller in Sensors, from its device in
    `Snapshot.sensor_tree`: what an EC is, and what this one publishes here,
    in its branches' order. Only what it publishes, not what it controls:
    that depends on each machine. None for a device that isn't one."""
    from .providers.hwmon import EC_CHIPS

    sensors = [s for group in categories.values() for s in group]
    if not sensors or any(s.chip not in EC_CHIPS for s in sensors):
        return None
    pieces = [counted(_EC_KINDS[category], len(group))
              for category, group in categories.items() if category in _EC_KINDS]
    return _("sensors.ec.tip").format(list=enumeration(pieces))


def placeholder_note(chip: str, readings, fahrenheit: bool = False) -> str:
    """Why a chip's fixed readings (`Sensor.placeholder`) are no measurement:
    an ACPI zone the firmware wired to no sensor, or an input with nothing
    connected («a steady 0.0 °C or -1.0 °C»)."""
    from .providers.hwmon import ACPI_ZONES_CHIP

    if chip == ACPI_ZONES_CHIP:
        shown = ", ".join(temperature(v, fahrenheit) for v in sorted(readings))
        return _("sensors.placeholder").format(chip=chip_name(chip), valor=shown)
    shown = enumeration([temperature(v, fahrenheit) for v in sorted(readings, reverse=True)],
                        last="list.or")
    return _("sensors.placeholder.input").format(chip=chip_name(chip), valor=shown)


# How each bus is written. The kernel gives them in lower case, and putting
# them all in capitals leaves «NVME» next to a properly written «NVMe». The
# virtio ones as QEMU and the kernel write them.
_BUSES = {"nvme": "NVMe", "virtio-scsi": "virtio-scsi", "virtio-blk": "virtio-blk"}


def disk_bus(transport: Optional[str]) -> str:
    """A disk's bus as it's written: «NVMe», «SATA», «USB»."""
    if not transport:
        return DASH
    return _BUSES.get(transport, transport.upper())


def built_in(where: str) -> str:
    """«en el procesador», «en el chipset»."""
    return _("board.pci.oncpu" if where == "cpu" else "board.pci.onchipset")


def pcie_link(link: PcieLink, maximum: bool = False) -> str:
    """«PCIe 5.0 × 16», as everyone but sysfs names it."""
    generation = link.max_generation if maximum else link.generation
    width = link.max_width if maximum else link.current_width
    speed = link.max_speed_gts if maximum else link.current_speed_gts
    if generation is None and speed is None:
        return DASH
    name = f"PCIe {generation}.0" if generation else f"{speed:g} GT/s"
    return f"{name} × {width}" if width else name


def pcie_device_max(link: PcieLink) -> str:
    """What the device supports, «PCIe 5.0 × 16», and not what it reaches
    where it is; a dash when that isn't known."""
    return pcie_link(PcieLink(max_speed_gts=link.device_max_speed_gts,
                              max_width=link.device_max_width), maximum=True)


def pcie_limit_note(link: PcieLink) -> Optional[str]:
    """Why a card doesn't reach what it supports, or that what it supports
    isn't known; None when it does reach it, or when how far it gets isn't
    known (through a Thunderbolt tunnel)."""
    reach = pcie_link(link, maximum=True)
    if reach == DASH:
        return None
    if not link.device_max_speed_gts:
        return _("pcie.limit.unknown")
    if (link.device_max_speed_gts <= link.max_speed_gts + 0.1
            and (link.device_max_width or 0) <= (link.max_width or 0)):
        return None
    return _("pcie.limit").format(card=pcie_device_max(link), reach=reach)


def _slower_with_fewer_lanes(link: PcieLink) -> bool:
    """Below its top speed and with fewer lanes than both ends allow: the
    speed comes back under load, and whether the lanes do isn't known until
    it works."""
    return bool(link.current_speed_gts and link.max_speed_gts
                and link.current_speed_gts < link.max_speed_gts - 0.1
                and link.current_width and link.max_width
                and link.current_width < link.max_width)


def gpu_link(gpu) -> str:
    """The link a card reaches, which names it: the maximum, not the one of
    the moment, which drops at idle; the current one when that's all. Fewer
    lanes at full speed aren't idle but a link trained narrower, so that one
    is named (see `gpu_link_tip`). With fewer lanes and less speed, the speed
    it reaches and no lanes: a card trained at × 4 rests at × 4 too, and
    «× 16» was a promise. An integrated GPU says where it is: an APU's link
    is internal, not a slot."""
    if gpu.built_in:
        return built_in(gpu.built_in)
    if not gpu.link:
        return DASH
    if gpu.link.fewer_lanes_at_full_speed:
        return pcie_link(gpu.link)
    if _slower_with_fewer_lanes(gpu.link):
        return pcie_link(PcieLink(max_speed_gts=gpu.link.max_speed_gts), maximum=True)
    reached = pcie_link(gpu.link, maximum=True)
    return reached if reached != DASH else pcie_link(gpu.link)


def gpu_link_tip(gpu) -> Optional[str]:
    """The maximum, on hover, when the header names a narrower link or leaves
    its lanes out."""
    if gpu.built_in or not gpu.link or not (
            gpu.link.fewer_lanes_at_full_speed or _slower_with_fewer_lanes(gpu.link)):
        return None
    return pcie_note(gpu.link)


def pcie_note(link: PcieLink) -> Optional[str]:
    """Why the link runs slower than it can, when it does.

    Almost always the card is idle and the driver lowered the link to save
    power, so it's said as a remark, not a warning: on an idle machine it's
    what should happen. That is the speed: of the lanes it can't be said.
    """
    if not link.downgraded:
        return None
    if link.fewer_lanes_at_full_speed:
        # Saving power usually lowers the speed; fewer lanes at full speed
        # may be the card's own power saving or a link trained narrower.
        return _("pcie.now.lanes").format(actual=pcie_link(link),
                                          max=pcie_link(link, maximum=True))
    if _slower_with_fewer_lanes(link):
        return _("pcie.now.both").format(actual=pcie_link(link), lanes=link.current_width,
                                         max=pcie_link(link, maximum=True))
    return _("pcie.now").format(actual=pcie_link(link),
                                max=pcie_link(link, maximum=True))


def pci_link_why(device, drive) -> Optional[str]:
    """Why a device of Motherboard's table runs at less than it supports. A
    drive's (`drive`, its Storage one), as there; without it, who limits it
    isn't known. The idle note is a graphics card's: that a Wi-Fi's or an
    Ethernet's link drops at idle isn't known."""
    if device.kind == "nvme":
        return disk_link_why(drive) if drive is not None else None
    idle = pcie_note(device.link) if device.kind == "gpu" else None
    return " ".join(filter(None, (idle, pcie_limit_note(device.link)))) or None


def gpu_memory_summary(memory: GpuMemory) -> str:
    """«2.0 GB of 15.9 GB  (12 %)», or nothing if how much is used is unknown.

    Returning the total when the driver didn't publish the used memory had
    the page paint it under «In use», and integrated graphics claimed all of
    it occupied. A missing datum is said to be missing.
    """
    if memory.total_bytes is None or memory.used_bytes is None:
        return DASH
    return (_("gpu.vram.of").format(usado=size(memory.used_bytes),
                                    total=size(memory.total_bytes))
            + f"   ({whole_share(memory.used_bytes, memory.total_bytes)} %)")


def possible_texts(formatter, top: float) -> list[str]:
    """What `formatter` can write for a value between 0 and `top`.

    To reserve the longest one's width so the column doesn't dance as the
    figures change. The longest comes right before a change of unit or one
    more digit («1023.9 MB», «999.9 W»), so it's tried there in base 2 and
    base 10, and a little above the cap: a power draw can exceed its own for
    an instant. And closer still, where rounding already goes up and the
    unit hasn't changed: 999.96 MB/s is written «1000.0 MB/s», one figure
    more than «999.9».
    """
    ceiling = float(top) * 1.1
    runs = {0.0, float(top), ceiling}
    for base in (2, 10):
        power_value = 1.0
        while power_value <= ceiling:
            for margin in (1e-4, 1e-6):
                runs.add(power_value * (1 - margin))
            power_value *= base
    texts = []
    for value in sorted(runs):
        text = formatter(value)
        if text not in texts:
            texts.append(text)
    return texts


def bandwidth(value: Optional[int], decimals: int = 0) -> str:
    """Memory bandwidth, in spec sheets' units."""
    if _none(value):
        return DASH
    return f"{float(value) / 1e9:.{decimals}f} GB/s"


def rate_figure(bytes_per_second: Optional[float], unit: float) -> str:
    """A rate in a table whose unit is said once, at its foot: «6592»,
    «63.3», «0.024». `unit` is the bytes per second one of them is (1e6 for
    MB/s, 1e9 for GB/s). From a hundred up, whole: a decimal there is noise.
    Below one, three decimals, as CrystalDiskMark: a pen drive's random
    writes are tens of kB/s, and one decimal said 0."""
    if _none(bytes_per_second):
        return DASH
    value = float(bytes_per_second) / unit
    if value >= 100:
        return thousands(round(value))
    return f"{value:.1f}" if value >= 1 else f"{value:.3f}"


def disk_rate(bytes_per_second: Optional[float]) -> str:
    """«6592 MB/s»: a disk test's figure, in the unit its table uses."""
    return DASH if _none(bytes_per_second) else f"{rate_figure(bytes_per_second, 1e6)} MB/s"


def core_cycles(nanoseconds: Optional[float], frequency_hz: Optional[float]) -> Optional[float]:
    """How many of the core's cycles a latency is. A cache answers in
    cycles, so this is the figure that doesn't move with the clock."""
    if _none(nanoseconds) or not frequency_hz:
        return None
    return float(nanoseconds) * float(frequency_hz) / 1e9


def vram_kind(memory: GpuMemory) -> str:
    """The memory type alone: GDDR6, HBM2e. Nothing more.

    The bus width is another datum with its own row.
    """
    return memory.kind or DASH


def vram_bus(memory: GpuMemory) -> str:
    """The memory bus width: «256 bits»."""
    return (_("gpu.bus.bits").format(n=memory.bus_bits)
            if memory.bus_bits else DASH)


# Each maker counts its processing units its own way, and they aren't
# equivalent.
PROCESSING_UNITS = {
    "NVIDIA": "gpu.units.cuda",
    "AMD": "gpu.units.cu",
    "Intel": "gpu.units.eu",
}


def tflops(value: float) -> str:
    """«15.1 TFLOPS»; an integrated GPU's, under one, in GFLOPS: «405 GFLOPS»."""
    if value < 1:
        return f"{value * 1000:.0f} GFLOPS"
    return f"{value:.1f} TFLOPS"


def fill_rate(per_second: float, key: str) -> str:
    """«161.3 Gpíxeles/s»: a fill rate in thousands of millions."""
    return _(key).format(n=f"{per_second:.1f}")


def rays_tick(value: float, decimals: int = 0) -> str:
    """«48 M»: a mark on the axis of a curve of rays per second."""
    return f"{figure(value / 1e6, decimals)} M"


def rays_ticks(values: Sequence[float]) -> list[str]:
    """The marks of one axis, whole where that tells them apart: a slow
    processor's take decimals, or they say «1 M» three times."""
    for decimals in range(4):
        marks = [rays_tick(value, decimals) for value in values]
        if len(set(marks)) == len(marks):
            return marks
    return [rays_tick(value) for value in values]


def rays_per_second(value: Optional[float]) -> str:
    """«41.2 M rays/s», or that the rate is still being measured."""
    if _none(value):
        return _("cputest.rate.pending")
    return _("cputest.rate.rays").format(n=f"{value / 1e6:.1f}")


def clock(seconds: Optional[float]) -> str:
    """«2:07»: minutes and seconds, as a stopwatch shows them."""
    whole = max(0, int(seconds or 0))
    return f"{whole // 60}:{whole % 60:02d}"


# The processor test's choices and what it says of them (`cputest`).
CPU_TEST_LENGTHS = {60.0: "cputest.length.quick", 300.0: "cputest.length.standard"}
CPU_TEST_SPANS = {60.0: "cputest.span.1", 300.0: "cputest.span.5", 600.0: "cputest.span.10",
                  1200.0: "cputest.span.20", 1800.0: "cputest.span.30"}
CPU_TEST_THREADS = {"all": "cputest.threads.all", "one": "cputest.threads.one",
                    "both": "cputest.threads.both"}
CPU_TEST_PHASES = {"all": "cputest.phase.all", "one": "cputest.phase.one"}
CPU_TEST_RESULTS = {"all": "cputest.result.all", "one": "cputest.result.one"}
# Instruction sets by their own names, which aren't translated.
CPU_TEST_ISAS = {"avx2": "AVX2", "sse2": "SSE2", "avx512": "AVX-512", "neon": "NEON"}
CPU_TEST_BEFORE = {"battery": "cputest.warn.battery", "saving": "cputest.warn.saving",
                   "turbo_off": "cputest.warn.turbo_off", "busy": "cputest.warn.busy"}
CPU_TEST_AFTER = {"battery": "cputest.after.battery", "saving": "cputest.after.saving",
                  "turbo_off": "cputest.after.turbo_off", "busy": "cputest.after.busy",
                  "throttled": "cputest.after.throttled", "hot": "cputest.after.hot",
                  "virtual": "cputest.after.virtual", "limited": "cputest.after.limited",
                  "clock_dropped": "cputest.after.clock_dropped",
                  "firmware": "cputest.after.firmware",
                  "undervoltage": "cputest.after.undervoltage"}
# What its clock did, by `cputest.ClockDrop.how`: here, and in the report.
CPU_TEST_CLOCK = {"stayed": "cputest.after.clock_dropped", "partly": "cputest.after.clock_partly",
                  "back": "cputest.after.clock_back", "often": "cputest.after.clock_often"}
CPU_TEST_CLOCK_ROW = {"stayed": "report.cputest.dropped", "partly": "report.cputest.dropped.partly",
                      "back": "report.cputest.dropped.back", "often": "report.cputest.dropped.often"}
# A test that ended within these points of its lowest ended there.
CPU_TEST_SAME_PLACE = 3.0
CPU_TEST_REASONS = {"cancelled": "cputest.reason.cancelled",
                    "no_module": "cputest.reason.no_module"}
# The same choices as the full report writes them, in a sentence.
CPU_TEST_CHOSEN_THREADS = {"all": "report.cputest.chosen.all", "one": "report.cputest.chosen.one",
                           "both": "report.cputest.chosen.both"}
CPU_TEST_CHOSEN_LENGTHS = {60.0: "report.cputest.chosen.quick",
                           300.0: "report.cputest.chosen.standard"}


def moment(timestamp: float) -> str:
    """«29/11/2026 21:40»: when something was measured."""
    return time.strftime("%d/%m/%Y %H:%M", time.localtime(timestamp))


def moment_short(timestamp: float, now: Optional[float] = None) -> str:
    """«29/11 21:40» this year, and «29/11/2025» an earlier one: when, in a
    narrow list."""
    then = time.localtime(timestamp)
    this_year = time.localtime(time.time() if now is None else now).tm_year
    return time.strftime("%d/%m %H:%M" if then.tm_year == this_year else "%d/%m/%Y", then)


def time_of_day(timestamp: float) -> str:
    """«21:40»: a moment today or soon, in local time."""
    return time.strftime("%H:%M", time.localtime(timestamp))


def instant(timestamp: float) -> str:
    """«21:28:03»: a moment to the second, in local time."""
    return time.strftime("%H:%M:%S", time.localtime(timestamp))


def stretch(start: float, end: float, with_day: bool = False) -> str:
    """«de 14:00 a 14:15»: from when to when, in local time; to the second
    when it lasts under a minute, and a second is a moment, «21:28:03».
    `with_day`, «13/12 · de 14:00 a 14:15», and each its own day when they
    are of two. Over the hour the clocks go back it would end before it
    starts, «de 2:45 a 2:00»: only when it starts."""
    step = 60 if end - start >= 60 else 1
    if end - start <= 1 or time.localtime(end)[:6] <= time.localtime(start)[:6]:
        text = time_mark(start, step)
        return f"{time_mark(start, 24 * 3600)} · {text}" if with_day else text
    first, last = time_mark(start, step), time_mark(end, step)
    if not with_day:
        return _("history.stretch").format(start=first, end=last)
    days = [time_mark(at, 24 * 3600) for at in (start, end)]
    if days[0] == days[1]:
        return f"{days[0]} · " + _("history.stretch").format(start=first, end=last)
    return _("history.stretch").format(start=f"{days[0]} {first}", end=f"{days[1]} {last}")


def time_mark(timestamp: float, step: float) -> str:
    """A time mark under a curve whose marks go every `step` seconds:
    «21:33:15» under a minute, «21:30» under a day, and from a day the date
    as each language writes it without doubt: «13/12», «13 Dec» (an
    English reader takes «07/12» for the 12th of July). The month's name
    is Silux's, not the system locale's."""
    then = time.localtime(timestamp)
    if step < 60:
        return time.strftime("%H:%M:%S", then)
    if step < 24 * 3600:
        return time.strftime("%H:%M", then)
    return _("history.mark.day").format(day=then.tm_mday, month=then.tm_mon,
                                        month_name=_(MONTH_KEYS[then.tm_mon - 1]))


# The months' short names, written out so the language tools see each key.
MONTH_KEYS = ("history.month.1", "history.month.2", "history.month.3", "history.month.4",
              "history.month.5", "history.month.6", "history.month.7", "history.month.8",
              "history.month.9", "history.month.10", "history.month.11", "history.month.12")


# Why checking for or installing a new version failed, by `UpdateError.code`.
# «ratelimit» and «http» carry a value of their own (`update_reason`).
UPDATE_REASONS = {
    "offline": "updates.err.offline", "dns": "updates.err.dns",
    "timeout": "updates.err.timeout", "cut": "updates.err.cut", "tls": "updates.err.tls",
    "nocerts": "updates.err.nocerts", "notls": "updates.err.notls",
    "connection": "updates.err.connection", "nochild": "updates.err.nochild",
    "badreply": "updates.err.badreply", "insecure": "updates.err.insecure",
    "noasset": "updates.err.noasset", "nosums": "updates.err.nosums",
    "badhash": "updates.err.badhash", "toolarge": "updates.err.toolarge",
    "write": "updates.err.write", "otherarch": "updates.err.otherarch",
}


def test_blocked(by: Optional[str]) -> Optional[str]:
    """Why the processor's or the memory's test can't start now: it isn't for
    this architecture, or the test called `by` is running. None when it can."""
    if not features.native_tests_run_here():
        return _("bench.notx86")
    return None if by is None else _("bench.tabs.busy").format(test=by)


def memory_test_intro(caches=("L1", "L2", "L3")) -> str:
    """What the memory test does, naming the caches this processor has."""
    return _("memtest.intro").format(levels=enumeration([*caches, "RAM"], "list.and"))


def memory_test_help(caches=("L1", "L2", "L3")) -> str:
    """What its figures are; writing without the cache, only where that is
    measured (`memtest.operations`)."""
    from . import memtest

    skips = any(non_temporal for _operation, non_temporal in memtest.operations())
    return _("memtest.help.levels").format(
        levels=enumeration(caches, "list.and"),
        moves=_("memtest.help.moves" if skips else "memtest.help.moves.cached"))


def cpu_test_teaser() -> str:
    """What the processor's test says over its picture before starting: how
    to, or that it doesn't run on this kind of processor yet."""
    if features.native_tests_run_here():
        return _("cputest.teaser")
    machine = os.uname().machine
    return _("cputest.teaser.notyet").format(
        architecture="ARM" if features.is_arm(machine) else machine)


def update_reason(code: str, reset_at: Optional[float] = None,
                  status: Optional[int] = None) -> str:
    """Why it failed, as the window and the report say it."""
    if code == "ratelimit":
        if reset_at is None:
            return _("updates.err.ratelimit.later")
        return _("updates.err.ratelimit").format(time=time_of_day(reset_at))
    if code == "http":
        return _("updates.err.http").format(status=status if status is not None else "?")
    return _(UPDATE_REASONS.get(code, "updates.err.connection"))


# Why a report couldn't be sent, by `report_upload`'s and `updates`' codes.
# What only means the server is out of reach says so, whatever the cause.
UPLOAD_REASONS = {
    "offline": "report.upload.err.offline", "dns": "report.upload.err.unreachable",
    "timeout": "report.upload.err.unreachable", "cut": "report.upload.err.unreachable",
    "connection": "report.upload.err.unreachable", "tls": "report.upload.err.tls",
    "insecure": "report.upload.err.tls", "nocerts": "report.upload.err.nocerts",
    "notls": "updates.err.notls", "toolarge": "report.upload.err.toolarge",
    "rejected": "report.upload.err.rejected", "full": "report.upload.err.full",
    "badreply": "report.upload.err.badreply", "nochild": "report.upload.err.nochild",
}


def upload_reason(code: str, reset_at: Optional[float] = None,
                  status: Optional[int] = None) -> str:
    """Why the report couldn't be sent, and what to do: keep it as a file,
    or try again where that may go (`report_upload.retry_from`); a limit
    already says from when."""
    from .report_upload import retry_from

    again = code != "ratelimit" and retry_from(code, reset_at) == 0.0
    return _("report.upload.failed").format(
        reason=upload_cause(code, reset_at, status),
        what=_("report.upload.failed.retry" if again else "report.upload.failed.keep"))


def upload_cause(code: str, reset_at: Optional[float] = None,
                 status: Optional[int] = None) -> str:
    """Only why the report couldn't be sent, by its code: the terminal's
    report is already a file, and says itself how to send it again."""
    if code == "ratelimit":
        return (_("report.upload.err.ratelimit.later") if reset_at is None
                else _("report.upload.err.ratelimit").format(time=time_of_day(reset_at)))
    if code == "http":
        return _("report.upload.err.http").format(status=status if status is not None else "?")
    return _(UPLOAD_REASONS.get(code, "report.upload.err.unreachable"))


def cpu_test_length(seconds: float) -> str:
    """«Estándar (5 min)», as the list offers it; just how long it is if it
    isn't one of the list's: the terminal's may be any."""
    from . import cputest

    if seconds not in cputest.DURATIONS:
        return duration(seconds)
    return _(CPU_TEST_LENGTHS.get(seconds, "cputest.length.stability")).format(
        length=duration(seconds))


def cpu_test_threads(kind: str, count: Optional[int] = None) -> str:
    """«Todos (16 hilos)», «Uno (1 hilo)», «Todos y uno»: the choice, and
    how many threads it is where that is known."""
    name = _(CPU_TEST_THREADS.get(kind, "cputest.threads.all"))
    if kind == "both" or not count:
        return name
    return f"{name} ({threads(1 if kind == 'one' else count)})"


def cpu_test_choices(kind: str, count: Optional[int], seconds: float) -> str:
    """«Prueba: Render · Núcleos: todos (16 hilos) · Duración: Estándar
    (5 min)»: the choices as the full report writes them."""
    if count or kind == "one":
        cores = _(CPU_TEST_CHOSEN_THREADS.get(kind, "report.cputest.chosen.all")).format(
            threads=threads(1 if kind == "one" else count))
    else:
        cores = cpu_test_threads(kind)
    length = _(CPU_TEST_CHOSEN_LENGTHS.get(seconds, "report.cputest.chosen.stability")).format(
        length=duration(seconds))
    return " · ".join((f"{_('cputest.option.test')}: {_('cputest.test.render')}",
                       f"{_('cputest.option.threads')}: {cores}",
                       f"{_('cputest.option.length')}: {length}"))


def cpu_test_focus(cpu, plan) -> str:
    """The bar of a test under way: «AMD Ryzen 7 5800X3D · Render · Todos
    (16 hilos) · Estándar (5 min)»."""
    name = processors_name(cpu) if cpu is not None and cpu.types else ""
    parts = [name, _("cputest.test.render"), cpu_test_threads(plan.threads, len(plan.cpus)),
             cpu_test_length(plan.seconds)]
    return " · ".join(part for part in parts if part)


def cpu_test_machine(cpu) -> str:
    """«AMD Ryzen 7 5800X3D · 8 núcleos / 16 hilos», as Home names it."""
    if not cpu.types:
        return DASH
    return (f"{processors_name(cpu)} · "
            f"{cores(sum(t.cores for t in cpu.types))} / "
            f"{threads(sum(t.threads for t in cpu.types))}")


def cpu_test_cores(cpu) -> str:
    """«16 hilos · 4.40 GHz de media · mín. 4.38 · máx. 4.45»."""
    from . import cputest

    parts = [threads(len(cpu.logical))]
    clocks = cputest.clocks_now(cpu)
    if clocks:
        mean = cputest.mean_clock_hz(cpu)
        # The unit once, with the mean: the other two read as its kin. Each
        # with its own if one of them isn't in GHz.
        once = min(clocks) >= 1e9
        parts += [_("cputest.cores.mean").format(v=hz(mean)),
                  _("cputest.cores.min").format(v=figure(min(clocks) / 1e9, 2) if once else hz(min(clocks))),
                  _("cputest.cores.max").format(v=figure(max(clocks) / 1e9, 2) if once else hz(max(clocks)))]
    return " · ".join(parts)


def cpu_test_cell(logical, preferred: bool, fahrenheit: bool = False,
                  others_hz: Optional[int] = None) -> str:
    """What one CPU of the grid says under the pointer: its clock, usage and
    temperature, what being one of the preferred cores means and, when it
    is slow (`cputest.slow_threads`), the clock of the others, `others_hz`."""
    parts = [part for part in (
        hz(logical.freq_hz, 2) if logical.freq_hz else "",
        whole_percent(logical.usage_percent) if logical.usage_percent is not None else "",
        temperature_whole(logical.temp_c, fahrenheit) if logical.temp_c is not None else "")
        if part]
    lines = [thread_name(logical.index)]
    if parts:
        lines.append(" · ".join(parts))
    if others_hz:
        lines.append(_("cputest.cell.slow").format(hz=hz(others_hz, 2)))
    if preferred:
        lines.append(_("cputest.cell.preferred"))
    return "\n".join(lines)


def cpu_test_package(cpu, fahrenheit: bool = False) -> tuple[str, str, str]:
    """The cores' mean clock, and the package's temperature and power, «—»
    for what isn't known."""
    from . import cputest

    mean = cputest.mean_clock_hz(cpu)
    return (hz(mean, 2) if mean else DASH, temperature_whole(cpu.temperature_c, fahrenheit),
            watts(cpu.power.package_w))


def lacks_power(cpu) -> bool:
    """Whether this processor has nothing that counts what it draws, by the
    kind it is: where its power goes there is nothing, not a «—»."""
    return (cpu.power.package_w is None and bool(cpu.types)
            and cpu.types[0].midr is not None)


def cpu_test_about(threads: str, seconds: float, count: int, one_cpu: Optional[int]) -> str:
    """What a test of those choices does, in plain words: «5 minutos con los
    16 hilos al 100 %. Antes calienta 1 minuto, que no cuenta. Es la que
    sirve para comparar con otros equipos.»"""
    from . import cputest

    def span_of(length: float) -> str:
        return _(CPU_TEST_SPANS[length]) if length in CPU_TEST_SPANS else duration(length)

    span = span_of(seconds)
    if threads == "one":
        what = _("cputest.about.one").format(span=span, cpu=one_cpu)
    elif threads == "both":
        what = counted("cputest.about.both", count, span=span, n=count)
    else:
        what = counted("cputest.about.all", count, span=span, n=count)
    warmup = cputest.warmup_for(seconds)
    if warmup > cputest.WARMUP_S:
        # «1 minuto» on one line: split, the figure ended one and its unit
        # began the next.
        heat = span_of(warmup).replace(" ", " ")
        what = f"{what} {_('cputest.about.heat').format(span=heat)}"
    if seconds < 300.0:
        use = _("cputest.use.quick")
    elif seconds > 300.0:
        use = _("cputest.use.stability")
    else:
        use = _("cputest.use.standard")
    return f"{what} {use}"


def cpu_test_warning(code: str, usage: Optional[float] = None) -> str:
    """What would take from a test started now (`cputest.warnings_before`)."""
    return _(CPU_TEST_BEFORE[code]).format(pct=whole_percent(usage))


def cpu_test_progress(live, plan, phase: Optional[str] = None) -> str:
    """A test under way, on one line: «2:07 de 5:00 · 1843 comprobaciones»,
    with the stretch it is on when there are two (`cputest.Live`). The same
    count from its start to its end, and the one the result gives; the
    picture itself shows how it fills."""
    counted_s = live.elapsed_s - plan.warmup
    if counted_s < 0:
        warmed = _("cputest.clock").format(done=clock(live.elapsed_s), total=clock(plan.warmup))
        when = f"{_('cputest.warming')} · {warmed}"
    else:
        when = _("cputest.clock").format(done=clock(min(counted_s, plan.seconds)),
                                         total=clock(plan.seconds))
    parts = [when, counted("cputest.checked", live.units, n=thousands(live.units))]
    if phase in CPU_TEST_PHASES:
        parts.insert(0, _(CPU_TEST_PHASES[phase]))
    return " · ".join(parts)


def cpu_test_checked(result) -> str:
    """«4778 comprobaciones, sin errores», or how many weren't right."""
    if result.wrong:
        return _("cputest.wrong").format(wrong=thousands(result.wrong),
                                         checked=thousands(result.checked))
    return counted("cputest.none_wrong", result.checked, n=thousands(result.checked))


def cpu_test_what(result) -> str:
    """«Render · 16 hilos · 5 min · AVX2»: what was measured."""
    threads = len(result.threads)
    isa = CPU_TEST_ISAS.get(result.isa or "") or _("cputest.isa.portable")
    return " · ".join((_("cputest.test.render"),
                       counted("cputest.what.threads", threads, n=threads),
                       duration(result.seconds_asked), isa))


def cpu_test_held(result, fahrenheit: bool = False) -> str:
    """«Sostuvo el 97 % · pico de 72 °C · 4.35 GHz de media», with what is
    known of it. Of one that sank and came back, how low it went and, if it
    isn't there, where it ended: as it began isn't having held."""
    from . import cputest

    parts = []
    kept = cputest.sustained(result.curve)
    if (sank := cputest.sank_to(result)) is not None:
        low = whole_percent(sank)
        parts.append(_("cputest.held.sank").format(pct=low)
                     if kept is None or kept - sank < CPU_TEST_SAME_PLACE
                     else _("cputest.held.sank.end").format(pct=low, end=whole_percent(kept)))
    elif kept is not None:
        # What rounds to all of it is all of it: «sin bajar».
        parts.append(_("cputest.held.full") if kept >= 99.5
                     else _("cputest.held").format(pct=whole_percent(kept)))
    if result.temperature_peak_c is not None:
        parts.append(_("cputest.peak").format(
            temp=temperature_whole(result.temperature_peak_c, fahrenheit)))
    if (mhz := cputest.mean_mhz(result)) is not None:
        parts.append(_("cputest.mean_clock").format(clock=hz(mhz * 1e6)))
    if result.background_pct is not None:
        parts.append(_("cputest.others").format(
            mean=whole_percent(result.background_pct),
            peak=whole_percent(result.background_peak_pct or result.background_pct)))
    # On most machines the window is a few tenths of a point: said where it
    # takes something from the figure.
    if result.silux_pct is not None and result.silux_pct >= 1.0:
        parts.append(_("cputest.silux").format(pct=whole_percent(result.silux_pct)))
    return " · ".join(parts)


def cpu_test_clock_drop(drop) -> str:
    """What the clock did (`cputest.ClockDrop`), in a sentence."""
    end = drop.to_mhz if drop.how == "stayed" else drop.lowest_mhz
    # The unit once if both are in GHz; «from 3.41 to 851 MHz» isn't a fall.
    start = figure(drop.from_mhz / 1e3, 2) if end >= 1000 else hz(drop.from_mhz * 1e6)
    return _(CPU_TEST_CLOCK[drop.how]).format(
        start=start, end=hz(end * 1e6), last=hz(drop.to_mhz * 1e6), n=drop.minute, times=drop.times)


def cpu_test_after(code: str, result, fahrenheit: bool = False) -> str:
    """What a finished test has to be read with (`cputest.warnings_after`)."""
    if code == "throttled" and result.throttled_ms is None:
        return _("cputest.after.throttled.untimed")
    if code == "firmware":
        return _("cputest.after.firmware").format(why=pi_brakes(result.firmware_brakes))
    if code == "clock_dropped":
        from . import cputest

        return cpu_test_clock_drop(cputest.clock_dropped(result))
    if code == "hot":
        return _("cputest.after.hot").format(
            temp=temperature_whole(result.temperature_peak_c, fahrenheit),
            limit=temperature_whole(result.temperature_high_c, fahrenheit))
    if code == "limited":
        if result.cpu_quota is not None and (result.cpus_allowed is None
                                             or result.cpu_quota < result.cpus_allowed):
            quota = f"{result.cpu_quota:.1f}".rstrip("0").rstrip(".")
            return counted("cputest.after.quota", result.cpu_quota, n=quota)
        return _("cputest.after.limited").format(used=result.cpus_allowed, total=result.logical)
    throttled_s = (result.throttled_ms or 0) / 1000
    return _(CPU_TEST_AFTER[code]).format(pct=whole_percent(result.background_pct),
                                          time=seconds(throttled_s))


# Why a measured result isn't set beside other machines', and what to do.
CPU_TEST_UNRANKED = {
    "wrong": "cputest.unranked.wrong", "battery": "cputest.unranked.battery",
    "undervoltage": "cputest.unranked.undervoltage",
    "saving": "cputest.unranked.saving", "turbo_off": "cputest.unranked.turbo_off",
    "virtual": "cputest.unranked.virtual", "limited": "cputest.unranked.limited",
    "busy": "cputest.unranked.busy", "others_unknown": "cputest.unranked.others_unknown",
}


def cpu_test_unranked(result) -> str:
    """The line that says a measured result isn't set beside other
    machines' (`cputest.unranked`), why and what to do; nothing if it is,
    or has no figure."""
    from . import cputest

    codes = cputest.unranked(result)
    if not result.measured or not codes:
        return ""
    why = " ".join(_(CPU_TEST_UNRANKED[code]).format(
        pct=whole_percent(result.background_pct or 0.0),
        limit=whole_percent(cputest.RANKED_BUSY_PCT))
        for code in codes if code in CPU_TEST_UNRANKED)
    return _("cputest.unranked").format(why=why).strip()


def cpu_test_hot_now(cpu, fahrenheit: bool = False) -> str:
    """While a test runs, that the processor is past the high limit its
    sensor declares: the test goes on, and it can be cancelled. Not past
    coretemp's, where the firmware asks for every fan: that's no limit, and
    at the critical one the test stops by itself."""
    from . import cputest, thermal

    if cpu.temp_level != thermal.HIGH or cpu.temp_high_is_fans:
        return ""
    high, _critical = cputest.temperature_limits(cpu)
    if high is None:
        return ""
    return _("cputest.hot.now").format(temp=temperature_whole(cpu.temperature_c, fahrenheit),
                                       limit=temperature_whole(high, fahrenheit))


def cpu_test_scaling(every, one) -> str:
    """«Con todos, 10.8 veces lo de uno», between two results of a test of
    both."""
    if not (every.measured and one.measured and one.rate):
        return ""
    return _("cputest.scaling").format(n=f"{every.rate / one.rate:.1f}")


def cpu_test_figure(result) -> str:
    """A measured test's main figure: its score once there is a reference,
    and its rays per second until then."""
    from . import cputest

    points = cputest.score(result)
    if points is not None:
        return cpu_test_points(points)
    return rays_per_second(result.rays_per_s)


def cpu_ranking_in_table(score: Optional[float], tests: int) -> str:
    """What the comparison's table has for this machine's processor, from
    other reports: «In the table: 987, the median of 3 tests». Empty when
    it has nothing."""
    if score is None or not tests:
        return ""
    return counted("cputest.ranking.intable", tests, score=thousands(round(score)))


def cpu_test_secondary(result) -> str:
    """Under a score, its rays per second; nothing under the rays."""
    from . import cputest

    return rays_per_second(result.rays_per_s) if cputest.score(result) is not None else ""


def cpu_test_versus(result) -> str:
    """«99 % de un Ryzen 7 5800X3D»: its score as a share of the reference
    machine's; nothing without a score."""
    from . import cputest

    points = cputest.score(result)
    machine = cputest.reference_machine(result.scale)
    if points is None or machine is None:
        return ""
    return _("cputest.versus").format(
        pct=whole_percent(points / cputest.REFERENCE_SCORE * 100),
        machine=cpu_short_name(machine))


def cpu_test_clock_tick(mhz: float) -> str:
    """«4.40 GHz», a clock in MHz as the test's curve writes it."""
    return hz(mhz * 1e6)


def cpu_test_clock_ticks(values: Sequence[float]) -> list[str]:
    """The marks of the axis of that curve."""
    return [cpu_test_clock_tick(mhz) for mhz in values]


def cpu_test_curve_reading(counted_s: float, value: str) -> str:
    """«2:14 · 49.8 M rays/s»: a point of a test's curve under the pointer,
    at the counted time; before the time counts, «Calentando»."""
    when = _("cputest.warming") if counted_s < 0 else clock(counted_s)
    return f"{when} · {value}"


def cpu_test_points(score: float) -> str:
    """«987 puntos»."""
    return _("cputest.points").format(n=thousands(round(score)))


def cpu_test_last_when(result) -> str:
    """«04/12 14:45 · 5 min»: when the latest test was, and how long."""
    return f"{moment_short(result.timestamp)} · {duration(result.seconds_asked)}"


def cpu_test_history_row(result) -> list[str]:
    """A saved test as its row: when, the test (its threads and length) and
    its figure, marked «⚠» if something took from it (`cpu_test_history_tip`
    says what)."""
    from . import cputest

    threads_used = result.logical if result.threads_asked == "all" else 1
    # Saved before a test kept its threads: only its length.
    test = " · ".join(part for part in (threads(threads_used) if threads_used else "",
                                        duration(result.seconds_asked)) if part)
    figure = cpu_test_figure(result) if result.measured else cpu_test_outcome(result)
    if cputest.warnings_after(result):
        figure = f"⚠ {figure}"
    return [moment_short(result.timestamp), test, figure]


def cpu_test_history_tip(result, fahrenheit: bool = False) -> str:
    """Whether a saved test was measured clean, or with what, and which
    version of the engine measured it."""
    from . import cputest

    codes = cputest.warnings_after(result)
    lines = [_("cputest.history.warned" if codes else "cputest.history.clean")]
    lines += [cpu_test_after(code, result, fahrenheit) for code in codes]
    lines.append(_("cputest.history.engine").format(
        version=result.engine_version or cputest.FIRST_ENGINE))
    return "\n".join(lines)


def cpu_test_share_lines(result, machine: str) -> list[str]:
    """What the image to share says under the picture."""
    return [machine, cpu_test_figure(result),
            " · ".join((cpu_test_what(result), moment(result.timestamp),
                        f"Silux {result.version}" if result.version else "Silux"))]


def cpu_test_outcome(result, fahrenheit: bool = False) -> str:
    """How a processor test ended, on one line (`cputest.Result`)."""
    if result.measured or result.reason == "wrong_units":
        return cpu_test_checked(result)
    if result.reason == "critical_temperature":
        return _("cputest.reason.critical").format(
            temp=temperature_whole(result.temperature_peak_c, fahrenheit),
            limit=temperature_whole(result.temperature_critical_c, fahrenheit))
    if result.reason == "no_memory":
        from .cputest import RUN_BYTES

        return _("cputest.reason.no_memory").format(need=f"{RUN_BYTES >> 20} MiB")
    if result.reason in CPU_TEST_REASONS:
        return _(CPU_TEST_REASONS[result.reason])
    # A traceback isn't for the window: its last line says what it was,
    # readable and without the user's home, which a checkout's names (a
    # screenshot is shared as it is).
    from .privacidad import one_line, without_home

    lines = [line for line in (result.detail or "").splitlines() if line.strip()]
    said = one_line(without_home(lines[-1])) if lines else result.reason
    return _("cputest.reason.failed").format(detail=said)


# How the FP32 figure's tip names the clock it used.
FP32_TIPS = {"top": "gpu.tip.fp32", "boost": "gpu.tip.fp32.boost",
             "application": "gpu.tip.fp32.application"}


def gpu_figure_rows(figures) -> list[tuple[str, str, str]]:
    """A card's calculated figures as (field, value, how it was worked out).
    That they are calculated, and with what clock, the card says once
    (`gpu_figures_line`), not each value."""
    clock = hz(figures.clock_hz)
    rows = []
    # Units the driver gives are already on the page, and aren't calculated.
    if not figures.units_read:
        rows.append(("gpu.field.units", thousands(figures.shading_units),
                     _("gpu.tip.units").format(cus=thousands(figures.shading_units // 64))))
    if figures.texture_units:
        rows.append(("gpu.field.tmus", thousands(figures.texture_units), _("gpu.tip.tmus")))
    if figures.tflops is not None:
        rows.append(("gpu.field.fp32", tflops(figures.tflops),
                     _(FP32_TIPS[figures.clock_source]).format(
                         units=thousands(figures.shading_units), ops=figures.operations,
                         clock=clock)))
    if figures.gigapixels is not None:
        rows.append(("gpu.field.pixels", fill_rate(figures.gigapixels, "gpu.pixels"),
                     _("gpu.tip.pixels").format(clock=clock)))
    if figures.gigatexels is not None:
        rows.append(("gpu.field.texels", fill_rate(figures.gigatexels, "gpu.texels"),
                     _("gpu.tip.texels").format(clock=clock)))
    return rows


# The clock the figures are worked out with (`gpu_figures.Figures.clock_source`),
# and the figures that go by it: the units are counted without any.
FIGURES_CLOCKS = {"top": "gpu.calculated.clock.top", "boost": "gpu.calculated.clock.boost",
                  "application": "gpu.calculated.clock.application"}
BY_A_CLOCK = frozenset({"gpu.field.fp32", "gpu.field.pixels", "gpu.field.texels"})


def gpu_figures_line(figures) -> str:
    """«Calculado con el reloj máximo, no leído: rendimiento FP32»: what of
    the card is worked out and with which clock, said once under it, or ""
    when nothing is. How fast that clock is, on hover (`gpu_figures_tip`)."""
    if figures is None:
        return ""
    fields = [field for field, _value, _tip in gpu_figure_rows(figures)]
    units = enumeration(_in_a_sentence(f for f in fields if f not in BY_A_CLOCK))
    clocked = enumeration(_in_a_sentence(f for f in fields if f in BY_A_CLOCK))
    clock = _(FIGURES_CLOCKS[figures.clock_source])
    if units and clocked:
        return _("gpu.calculated.line.both").format(units=units, clock=clock, fields=clocked)
    if clocked:
        return _("gpu.calculated.line.clock").format(clock=clock, fields=clocked)
    return _("gpu.calculated.line").format(fields=units) if units else ""


def _in_a_sentence(fields) -> list[str]:
    """Rows' names inside a sentence: «relleno de píxeles», not «Relleno de
    píxeles»; a name that opens with an acronym keeps it («FP32 performance»,
    not «fP32 performance»). The FP32 one has its own: «calculado: cálculo FP32»
    says it twice."""
    names = []
    for field in fields:
        name = _("gpu.calculated.fp32" if field == "gpu.field.fp32" else field)
        keep = len(name) > 1 and name[1].isupper()
        names.append(name if keep else name[:1].lower() + name[1:])
    return names


def gpu_figures_tip(figures) -> str:
    """The same sentence and how fast its clock is, «Ese reloj es de 2.97
    GHz.», for its tooltip; "" when no figure goes by one. It starts with
    the sentence: the report writes it in its place."""
    if figures is None or figures.clock_hz is None:
        return ""
    if not any(field in BY_A_CLOCK for field, _value, _tip in gpu_figure_rows(figures)):
        return ""
    return (f"{gpu_figures_line(figures)} "
            + _("gpu.calculated.clock.value").format(clock=hz(figures.clock_hz)))


def compute_units(gpu) -> str:
    """«64 compute units», «2048 CUDA cores»."""
    if not gpu.compute_units:
        return DASH
    key = PROCESSING_UNITS.get(gpu.vendor or "", "gpu.units.generic")
    return f"{gpu.compute_units} {_(key)}"


def compute_units_short(gpu) -> Optional[str]:
    """The same for a badge: «64 CU», «2048 CUDA»."""
    if not gpu.compute_units:
        return None
    short = {"NVIDIA": "CUDA", "AMD": "CU", "Intel": "EU"}.get(gpu.vendor or "", "u.")
    return f"{gpu.compute_units} {short}"


def resizable_bar(memory: GpuMemory) -> str:
    """Whether the CPU reaches all of VRAM or only a 256 MB window."""
    if memory.resizable_bar is None:
        return DASH
    if memory.resizable_bar:
        return _("gpu.rebar.on")
    window = size(memory.visible_bytes) if memory.visible_bytes else DASH
    return _("gpu.rebar.off").format(ventana=window)


# Where to find which channel a module is on. The firmware writes it in
# several ways depending on who made the board, and none is mandatory:
# «P0 CHANNEL A» in the bank, «DIMM_A1» in the locator, «ChannelA-DIMM0» on
# laptops.
_CHANNEL = (
    re.compile(r"CHANNEL[\s_-]*([A-H])\b", re.I),
    re.compile(r"\bDIMM[\s_-]*([A-H])\d", re.I),
    re.compile(r"\bCH([A-H])\b", re.I),
)

# And which controller it hangs from, when the firmware says. Needed because
# the letter alone doesn't identify a channel: a laptop with two modules can
# call them «Controller0-ChannelA» and «Controller1-ChannelA-DIMM0», both
# «channel A» and two different channels, one per controller. Counting only
# letters said «single channel» on a machine running dual channel, and then
# advised spreading the modules, already spread.
_CONTROLLER = re.compile(r"CONTROLLER[\s_-]*(\d+)", re.I)

# What having so many channels populated is called. Above four the number is
# said: nobody uses «octuple channel».
CHANNEL_NAMES = {1: "mem.chan.1", 2: "mem.chan.2",
                     3: "mem.chan.3", 4: "mem.chan.4"}


def _channel_of(module) -> Optional[str]:
    """Which channel a module is on, if the firmware says.

    Not the letter but something that really identifies the channel: when
    the locator names the controller, the letter alone repeats between them
    and two well-spread modules looked to be in the same place.
    """
    for text in (module.bank, module.locator):
        if not text:
            continue
        for pattern in _CHANNEL:
            if (match := pattern.search(text)):
                letter = match.group(1).upper()
                controller = _CONTROLLER.search(text)
                return f"{controller.group(1)}:{letter}" if controller else letter
    return None


# A slot's name on a machine with several processors, read whole: the
# processor, what is between it and the channel (a node, a controller, a
# memory riser), and the channel. «P1-DIMMA1», «CPU2_DIMM_B1», Gigabyte's
# «DIMM_P1_I0», Supermicro's «P0_Node1_Channel0_Dimm0».
_SLOT_PROCESSOR = re.compile(r"(?:CPU|PROC(?:ESSOR)?|P)[\s_#-]*\d+", re.I)
_BEFORE_THE_CHANNEL = re.compile(
    r"(?:[\s_#-]|(?:CPU|PROC(?:ESSOR)?|SOCKET|NODE|CONTROLLER|IMC|MC|P|M)[\s_#-]*\d+|DIMM(?![\s_#-]*\d))*",
    re.I)
_CHANNEL_IN_SEVERAL = (
    re.compile(r"CHAN(?:NEL)?[\s_#-]*([A-Z]|\d+)(?![A-Z0-9])", re.I),
    # «DIMM_P1_I0» before «DIMM_B1»: there the P is the processor's.
    re.compile(r"DIMM[\s_#-]*(?:CPU|P)\d+[\s_#-]+([A-Z])\d", re.I),
    re.compile(r"DIMM[\s_#-]*([A-OQ-Z]|P(?!\d+[\s_#-]*[A-Z]))\d", re.I),
)


def _channel_and_whose(text: Optional[str]) -> Optional[tuple[str, str]]:
    """Which channel a slot's name says and all that comes before it, which
    tells one processor's, node's or controller's from another's. None unless
    it says its processor, and every piece before the channel is known: one
    that isn't may be the slot's own number, and each would count."""
    if not text or not _SLOT_PROCESSOR.search(text):
        return None
    for pattern in _CHANNEL_IN_SEVERAL:
        if (match := pattern.search(text)):
            before = text[:match.start(1)]
            known = _BEFORE_THE_CHANNEL.fullmatch(re.sub(r"CHAN(?:NEL)?[\s_#-]*$", "", before, flags=re.I))
            return (re.sub(r"[\s_#-]+", " ", before).upper(), match.group(1).upper()) if known else None
    return None


def _channels_of_several(modules) -> Optional[int]:
    """How many channels the modules of several processors are on. The bank and
    the locator say it apart, and where both do they have to agree."""
    counts = set()
    for texts in ([m.bank for m in modules], [m.locator for m in modules]):
        told = {_channel_and_whose(text) for text in texts}
        if None not in told:
            counts.add(len(told))
    return counts.pop() if len(counts) == 1 else None


def memory_channels(modules, processors: int = 1) -> Optional[int]:
    """How many channels have at least one module fitted; with several
    processors, all of theirs, and only if every module says its own.

    None when the firmware doesn't say which channel each slot is on, as on
    boards that number banks instead of naming them. Making it up would be
    worse than not giving it: in single channel memory performs half, and
    saying the opposite sends someone to open the machine for nothing.
    """
    populated = [m for m in modules if m.populated]
    if not populated:
        return None
    if processors > 1:
        return _channels_of_several(populated)
    channels = {c for m in populated if (c := _channel_of(m))}
    return len(channels) or None


def _lpddr_channel_bits(modules) -> Optional[int]:
    """The width of an LPDDR's channels, from SMBIOS's data width: one for
    all of them, or None. A DIMM's channel is 64 bits, and not said."""
    fitted = [m for m in modules if m.populated]
    if not fitted or not all((m.type or "").upper().startswith("LPDDR") for m in fitted):
        return None
    widths = {m.data_width for m in fitted}
    return widths.pop() if len(widths) == 1 and None not in widths else None


def memory_channel_label(modules, processors: int = 1) -> Optional[str]:
    """«Dual channel», «single channel»… with how many modules make it. With
    several processors, how many channels there are among them: «dual» is
    what one processor has."""
    count = memory_channels(modules, processors)
    if count is None:
        return None
    if processors > 1:
        name = _("mem.chan.processors").format(n=count, p=processors)
    elif (bits := _lpddr_channel_bits(modules)):
        # An LPDDR channel is 16 or 32 bits, not a DIMM's 64: «8 channels»
        # alone reads as four times the bus.
        name = counted("mem.chan.n.width", count, bits=bits)
    elif count in CHANNEL_NAMES:
        name = _(CHANNEL_NAMES[count])
    else:
        name = _("mem.chan.n").format(n=count)
    fitted = sum(1 for m in modules if m.populated)
    modules_text = _("mem.modules.one" if fitted == 1
                    else "mem.modules.many").format(n=fitted)
    return f"{name} · {modules_text}"


def spd_time(picoseconds: Optional[int]) -> str:
    """A time from a module's SPD, to a tenth: «13.8 ns», «16.0 ns». Exact to
    the picosecond, as it declares it, only in the JSON."""
    if not picoseconds:
        return DASH
    tenths = (picoseconds + 50) // 100
    return f"{tenths // 10}.{tenths % 10} ns"


def nanoseconds(value: Optional[float]) -> str:
    """«0.96 ns», «9.24 ns», «64.9 ns», «123 ns»: three figures from one
    nanosecond up, two decimals below. Every L1 is around one nanosecond,
    and with a single decimal 0.96 and 1.04 both read «1.0»."""
    if _none(value):
        return DASH
    value = float(value)
    decimals = 2 if value < 10 else 1 if value < 100 else 0
    return f"{value:.{decimals}f} ns"


def microseconds(nanoseconds: Optional[float]) -> str:
    """How long a disk took to answer: «46.5 µs», «312 µs», «1.5 ms»."""
    if _none(nanoseconds):
        return DASH
    value = float(nanoseconds) / 1e3
    if value >= 1000:
        return f"{value / 1e3:.1f} ms"
    return f"{value:.0f} µs" if value >= 100 else f"{value:.1f} µs"


def nanoseconds_mark(value: float) -> str:
    """A mark on a scale of nanoseconds: «0.1 ns», «1 ns», «100 ns»."""
    return f"{float(value):g} ns"


def memory_theoretical_bandwidth(modules, processors: int = 1) -> Optional[int]:
    """What this memory would give if nothing held it back, in bytes per second.

    A multiplication, not a measurement: transfers per second times the
    bytes each moves, times the populated channels. It's for setting
    next to what's measured to see how much is used; alone it says little,
    since no machine reaches its theoretical figure.

    Without the channels it isn't computed. Assuming two is the very mistake
    that once gave a wrong warning: in single channel memory performs half,
    and this would show a percentage double the real one.

    A channel is as wide as SMBIOS's data width says: 64 bits a DIMM's, 16
    an LPDDR4's (JESD209-4). Counted at eight bytes, an LG gram's LPDDR4X
    came out at 273 GB/s and not 68. Without it, a DIMM's is 64 bits and an
    LPDDR's isn't guessed.
    """
    parts = memory_theoretical_parts(modules, processors)
    if parts is None:
        return None
    channels, mts = parts
    fitted = [m for m in modules if m.populated]
    widths = {m.data_width for m in fitted}
    if len(widths) == 1 and (width := widths.pop()):
        channel_bytes = width // 8
    elif any((m.type or "").upper().startswith("LPDDR") for m in fitted):
        return None
    else:
        channel_bytes = 8
    return mts * 1_000_000 * channel_bytes * channels


def no_memory_maximum(snapshot) -> str:
    """Why the memory test can't say what share of the maximum it read, where
    it isn't for want of permissions: offered there, they brought nothing."""
    state = snapshot.privileged
    if snapshot.modules:
        return _("memtest.share.unknown")
    if snapshot.not_on_this_platform("modules"):
        return _("memtest.share.nochannels")
    if snapshot.cpu.in_virtual_machine:
        return _("memtest.share.virtual")
    if state.already_root or state.connected:
        return _("memtest.share.nomodules")
    if not state.supported:
        return _("memory.elev.nopkexec")
    # Nobody in the session to ask for the password: its note says it.
    agent = next((n.message for n in snapshot.notes if n.path == "privileged.agent"), None)
    return agent or _("memtest.share.unknown")


def memory_theoretical_parts(modules, processors: int = 1) -> Optional[tuple[int, int]]:
    """The populated channels and the MT/s the theoretical figure is made of."""
    channels = memory_channels(modules, processors)
    if not channels:
        return None
    speeds = [m.running_mts for m in modules if m.populated and m.running_mts]
    if not speeds:
        return None
    # The slowest: the controller runs everything at the lowest it's given.
    return channels, min(speeds)


def memory_bandwidth_share(measured_value: Optional[int], theoretical: Optional[int]) -> Optional[float]:
    """What fraction of the theoretical figure is reached, in percent."""
    if not measured_value or not theoretical:
        return None
    return round(measured_value / theoretical * 100, 1)


# The pieces firmware sticks into a slot's locator, written thus, without
# spaces and each maker its own way: «Controller0-ChannelA»,
# «ChannelA-DIMM0», «DIMM_A1», «DIMM A», «DIMM 0».
_SLOT_CONTROLLER = re.compile(r"controller\s*[-_]?\s*(\d+)", re.I)
_SLOT_CHANNEL = re.compile(r"chan(?:nel)?\s*[-_]?\s*([a-z])\b", re.I)
# «DIMM_A1» carries channel and number together; «DIMM 0» only the number;
# «DIMM A» only the channel. The order matters: the first that matches wins.
_SLOT_DIMM_CHANNEL_AND_NUMBER = re.compile(r"dimm\s*[-_]?\s*([a-z])\s*(\d+)", re.I)
_SLOT_DIMM_NUMBER = re.compile(r"dimm\s*[-_]?\s*(\d+)", re.I)
_SLOT_DIMM_CHANNEL = re.compile(r"dimm\s*[-_]?\s*([a-z])\b", re.I)


def _slot_parts(locator: str) -> dict:
    """What a slot's locator says, field by field.

    Empty if nothing is recognized, and then the caller keeps the raw text:
    making up a position from something not understood is worse than
    showing what the firmware wrote.
    """
    pieces: dict = {}
    if (home := _SLOT_CONTROLLER.search(locator)):
        pieces["controlador"] = home.group(1)
    if (home := _SLOT_CHANNEL.search(locator)):
        pieces["canal"] = home.group(1).upper()

    if (home := _SLOT_DIMM_CHANNEL_AND_NUMBER.search(locator)):
        pieces.setdefault("canal", home.group(1).upper())
        pieces["dimm"] = home.group(2)
    elif (home := _SLOT_DIMM_NUMBER.search(locator)):
        pieces["dimm"] = home.group(1)
    elif (home := _SLOT_DIMM_CHANNEL.search(locator)):
        pieces.setdefault("canal", home.group(1).upper())
    return pieces


# What each USB speed is called. The negotiated one, not the device's
# version: a USB 2.0 keyboard runs at 12 Mb/s and that's fine.
_USB_SPEEDS = {1.5: "usb.speed.low", 12.0: "usb.speed.full", 480.0: "usb.speed.high",
                    5000.0: "usb.speed.super", 10000.0: "usb.speed.superplus",
                    20000.0: "usb.speed.superplus", 40000.0: "usb.speed.usb4"}
USB_KINDS = {
    "hub": "usb.kind.hub", "keyboard": "usb.kind.keyboard", "mouse": "usb.kind.mouse",
    "keyboard_mouse": "usb.kind.keyboardmouse", "input": "usb.kind.input",
    "audio": "usb.kind.audio", "video": "usb.kind.video", "storage": "usb.kind.storage",
    "wireless": "usb.kind.wireless", "smartcard": "usb.kind.smartcard",
    "comm": "usb.kind.comm", "printer": "usb.kind.printer", "vendor": "usb.kind.vendor",
    "lights": "usb.kind.lights", "network": "usb.kind.network", "other": "usb.kind.other",
    # By their HID descriptor (`hid_descriptor`).
    "gamepad": "usb.kind.gamepad", "security_key": "usb.kind.securitykey",
    "ups": "usb.kind.ups", "touchscreen": "usb.kind.touchscreen",
    "touchpad": "usb.kind.touchpad", "tablet": "usb.kind.tablet",
    "barcode": "usb.kind.barcode", "billboard": "usb.kind.billboard",
}


def usb_figure(mbps: float) -> str:
    """«480 Mb/s», «5 Gb/s»."""
    return f"{mbps / 1000:g} Gb/s" if mbps >= 1000 else f"{mbps:g} Mb/s"


def usb_speed(mbps: Optional[float]) -> str:
    """«Full speed (12 Mb/s)», «SuperSpeed (5 Gb/s)»."""
    if _none(mbps):
        return DASH
    figure = usb_figure(mbps)
    key = _USB_SPEEDS.get(float(mbps))
    return f"{_(key)} ({figure})" if key else figure


def disk_link(disk) -> str:
    """«PCIe 4.0 × 4», «SATA 6 Gb/s», «USB 5 Gb/s»: the link a disk runs
    over now."""
    if disk.link:
        return pcie_link(disk.link)
    if disk.sata_gbps:
        return f"SATA {disk.sata_gbps:g} Gb/s"
    if disk.usb_mbps:
        return f"USB {usb_figure(disk.usb_mbps)}"
    return DASH


def disk_life(health) -> str:
    """«95 %», and on a SATA disk, which drivedb.h said where its life is:
    «95 % · según la base de datos de smartmontools (copia de Silux, r6366)»."""
    if health.life_left_percent is None:
        return DASH
    text = f"{health.life_left_percent} %"
    if health.life_source is not None and health.life_source[1] is not None:
        origin, revision = health.life_source
        key = "storage.life.source.system" if origin == "system" else "storage.life.source.silux"
        text += " · " + _(key).format(revision=revision)
    return text


def disk_life_missing(health) -> str:
    """Why an SSD whose diagnosis was read gives no life: the two halves of
    its wear counter disagree, smartmontools' database doesn't know its
    model, or none of what it publishes is known to be its life. Not that it
    publishes none: a WD Blue keeps a wear indicator (230) that drivedb.h
    names without saying what it counts."""
    if health.life_left_disputed:
        left, other = health.life_left_disputed
        return _("storage.na.life.disputed").format(left=left, other=other)
    if health.life_family_unknown:
        return _("storage.na.life.family")
    return _("storage.na.life")


def disk_span(first: float, last: float) -> tuple[str, str]:
    """«61», «63»: where a file lay on a disk, as whole percents that
    hold it: the first rounded down and the last up."""
    low = max(0, math.floor(first * 100))
    return str(low), str(min(100, max(low + 1, math.ceil(last * 100))))


# USB's speeds in Mb/s: full speed (1.1) and high speed (2.0).
USB_FULL_SPEED = 12.0
USB_HIGH_SPEED = 480.0


def disk_link_full(disk) -> str:
    """`disk_link`, and what the disk supports when it runs at less: «PCIe
    4.0 × 4 (el disco admite PCIe 5.0 × 4)». Without a link, a dash."""
    text = disk_link(disk)
    supported = None
    if disk.link:
        if disk.link.downgraded:
            supported = pcie_link(disk.link, maximum=True)
    elif disk.sata_max_gbps and disk_link_note(disk):
        supported = f"{disk.sata_max_gbps:g} Gb/s"
    return f"{text} ({_('storage.link.supports').format(max=supported)})" if supported else text


def disk_port_spare(disk) -> Optional[str]:
    """That an NVMe runs at all it can and its port supports more: a faster
    one would go faster there."""
    if disk.link_limit != "disk":
        return None
    return _("storage.pcie.disk").format(port=pcie_link(disk.port_at_its_slot(), maximum=True))


def disk_link_why(disk) -> Optional[str]:
    """Which end keeps a PCIe or SATA link at what it is, for the report and
    the terminal, which have no hover. Not a USB one's: its card has it in
    sight."""
    if disk.transport == "usb":
        return None
    return disk_link_note(disk) or disk_port_spare(disk)


def _nvme_link_note(disk) -> Optional[str]:
    """Why an NVMe's link runs below what the disk supports, when it does.
    Not a card's note (`pcie_note`): an NVMe in a slower port never reaches
    what it supports, idle or not. Who limits it is said only when both ends
    were read (`Disk.link_limit`)."""
    link, port = disk.link, disk.port_at_its_slot()
    if not link.downgraded:
        return None
    now, most = pcie_link(link), pcie_link(link, maximum=True)
    limit = disk.link_limit
    if limit is None:
        return _("storage.pcie.unknown").format(now=now, disk=most)
    if limit == "port":
        return _("storage.pcie.port").format(disk=most, port=pcie_link(port, maximum=True))
    if limit == "both":
        return _("storage.pcie.both").format(disk=most, port=pcie_link(port, maximum=True))
    shared = pcie_link(PcieLink(max_speed_gts=min(link.max_speed_gts, port.max_speed_gts),
                                max_width=min(link.max_width, port.max_width)), maximum=True)
    return _("storage.pcie.below" if limit == "below" else "storage.pcie.lanes").format(
        now=now, both=shared)


def disk_link_note(disk) -> Optional[str]:
    """Why a SATA disk's link runs slower than the disk supports, when it
    does: the port, the cable or the controller. An NVMe's, from its two ends.

    Over USB, what a slow link is known to be: a bridge that declares 2.0 is
    USB 2; one that declares 2.1 at USB 2's speed may be USB 3 (a USB 3
    device at that speed declares 2.1), so the note says what it would take.
    """
    if disk.link:
        return _nvme_link_note(disk)
    if disk.sata_gbps and disk.sata_max_gbps and disk.sata_gbps < disk.sata_max_gbps:
        return _("storage.sata.below").format(actual=f"{disk.sata_gbps:g} Gb/s",
                                               max=f"{disk.sata_max_gbps:g} Gb/s")
    if disk.usb_mbps is not None and disk.usb_version is not None:
        if disk.usb_mbps <= USB_FULL_SPEED:
            return _("storage.usb.fullspeed")
        if disk.usb_mbps <= USB_HIGH_SPEED:
            return _("storage.usb.usb2" if disk.usb_version < 2.1 else "storage.usb.highspeed")
    return None


# What each PCIe generation's lane carries, in bits per second: its rate and
# what its line code leaves of it (8b/10b up to 2.0, 128b/130b since).
_PCIE_LANE = {2.5: 2.5e9 * 8 / 10, 5.0: 5e9 * 8 / 10, 8.0: 8e9 * 128 / 130,
              16.0: 16e9 * 128 / 130, 32.0: 32e9 * 128 / 130}


def link_bytes_per_second(disk) -> Optional[float]:
    """The most a disk's link carries, in bytes per second: its line rate
    less its line code. SATA and USB 3.0 lose 2 bits in 10, USB 3.1 and 3.2
    4 in 132; USB 2.0's 480 Mb/s is given as it is. None without a link."""
    if disk.link and disk.link.current_width:
        bits = _PCIE_LANE.get(disk.link.current_speed_gts)
        return None if bits is None else bits / 8 * disk.link.current_width
    if disk.sata_gbps:
        return disk.sata_gbps * 1e9 * 8 / 10 / 8
    if disk.usb_mbps:
        bits = disk.usb_mbps * 1e6
        if disk.usb_mbps >= 10000:
            bits *= 128 / 132
        elif disk.usb_mbps >= 5000:
            bits *= 8 / 10
        return bits / 8
    return None


def usb_kind(device) -> str:
    """What it is, in a word: «teclado», «almacenamiento»."""
    # Its class is any radio's; the driver it has, only Bluetooth's.
    if device.bluetooth:
        return _("usb.kind.bluetooth")
    return _(USB_KINDS.get(device.kind, "usb.kind.other"))


def usb_name(device) -> str:
    """The name the device writes, else the one usb.ids gives its ids, else
    «Dispositivo USB 046d:c52b»; with no ids either, what it is."""
    if device.product or device.ids_product:
        return device.product or device.ids_product
    if device.usb_id:
        return _("usb.unnamed").format(id=device.usb_id)
    name = usb_kind(device)
    return name[:1].upper() + name[1:]


def usb_maker(device) -> str:
    """Who makes it: what the device writes, else usb.ids', both as a brand
    (the legal name, «MediaTek Inc.» or «Genesys Logic, Inc.», is not what's
    on the box).

    A device that writes its product's name as its maker too («8BitDo Retro
    R8 Mouse Adapter» twice) names no maker: usb.ids' then."""
    own = maker(device.vendor)
    if own and own == usb_name(device):
        own = None
    return own or maker(device.ids_vendor) or ""


def sound_graphics(slot: Optional[str], hdmi_only: bool, gpus,
                   pci_devices=()) -> Optional[Gpu]:
    """The graphics card a sound controller at `slot` belongs to: the one
    on the same PCI device (another function of it), the dedicated one the
    kernel links it to (`PciDevice.supplier`: an Arc's sound sits behind its
    own switch port, at another address), or, for sound that is all HDMI apart
    from any card's device, the integrated graphics (Haswell puts it at
    00:03.0, its GPU at 00:02.0). Devices, Board and the terminal ask."""
    if not slot:
        return None
    device = slot.rsplit(".", 1)[0]
    same = next((g for g in gpus if g.pci_slot and g.pci_slot.rsplit(".", 1)[0] == device), None)
    if same is not None:
        return same
    # Only a dedicated card's: Intel's chipset sound links to the integrated
    # GPU too, for the display power its HDMI codec needs, and is the
    # board's sound, not the GPU's.
    supplier = next((d.supplier for d in pci_devices if d.slot == slot and d.supplier), None)
    linked = next((g for g in gpus
                   if supplier and g.pci_slot == supplier and not g.built_in), None)
    if linked is not None:
        return linked
    if hdmi_only:
        return next((g for g in gpus if g.pci_slot and g.built_in), None)
    return None


def graphics_where(gpu: Gpu) -> str:
    """Where a graphics card's sound is: «on the graphics card», or for an
    integrated one, in the processor or the chipset."""
    return built_in(gpu.built_in) if gpu.built_in else _("board.pci.ongpu")


def devices_summary(sound_cards: int, cameras: int, bluetooth: int) -> str:
    """Devices' header line, «2 tarjetas de sonido · 1 cámara»: only what
    there is. What there's none of isn't named (docs/convenciones.md)."""
    return " · ".join(counted(key, n) for key, n in (
        ("dev.sound", sound_cards), ("dev.cameras", cameras), ("dev.bt", bluetooth)) if n)


def sound_card(card, gpu: Optional[Gpu] = None) -> str:
    """«HDMI · Radeon 780M» (`gpu`, the card its sound is), «Board · Realtek
    ALCS1200A», or the USB device's name. Not ALSA's («HDA ATI HDMI»,
    «HD-Audio Generic»)."""
    if card.kind == "hdmi":
        return _("sound.hdmi.of").format(gpu=gpu_name(gpu)) if gpu is not None else _("sound.hdmi")
    if card.kind == "board":
        if card.no_codec:
            return _("sound.board.nocodec")
        return _("sound.board").format(codec=card.codec) if card.codec else _("sound.board.plain")
    if card.kind == "usb":
        return card.name or _("sound.usb.camera" if card.camera else "sound.usb")
    return card.name or _("sound.other")


def in_zfs_pool(disks) -> int:
    """The bytes of these disks' partitions in a ZFS pool: in use, apart
    from `space`'s unmounted. What the pool has used and free isn't read."""
    return sum(p.size_bytes or 0 for d in disks for p in d.partitions
               if p.zfs_member and not p.mountpoint)


def space(disks, swaps=()) -> tuple[int, int, int, int, int]:
    """Used, free, reserved, swap and unmounted bytes of these disks.

    Free is what the mounted partitions say; what is mounted and is neither
    used nor free is the filesystem's own (ext4 keeps 5 % for root, and its
    tables). A partition in use as swap isn't mounted but isn't idle either:
    it goes apart, from `swaps` (/proc/swaps). What is left unmounted
    (another system, space outside any partition) is said apart too.
    Without this, ext4's reserve read as unmounted space.
    """
    # Where each one lives: an encrypted swap is a device-mapper over its
    # partition (`Swap.partition`).
    in_swap = {s.partition or s.device.removeprefix("/dev/") for s in swaps
               if s.kind == "partition" and not s.zram}
    used = free = reserved = mounted = swap = 0
    for disk in disks:
        swap += sum(p.size_bytes or 0 for p in disk.partitions
                    if p.name in in_swap and not p.mountpoint)
        for partition in disk.mounted_partitions:
            used += partition.used_bytes or 0
            free += partition.free_bytes or 0
            if partition.size_bytes:
                mounted += partition.size_bytes
                reserved += max(0, partition.size_bytes - (partition.used_bytes or 0)
                                 - (partition.free_bytes or 0))
    total = sum(d.size_bytes or 0 for d in disks)
    unmounted = max(0, total - mounted - swap - in_zfs_pool(disks))
    # Below 1 % of what they are part of it is a vfat's clusters and the
    # partitions' alignment: «Sin montar 1.6 MB» is not space anyone looks for.
    return (used, free, reserved if reserved >= mounted / 100 else 0, swap,
            unmounted if unmounted >= total / 100 else 0)


def trim(disk) -> Optional[str]:
    """What shows of a drive's TRIM, claiming no more than what shows.

    «Supports it» is a fact. That it's being done is a sign: the partition
    mounted with `discard`, or `fstrim.timer` enabled, which may not cover
    that partition. A spinning disk that supports discards is an SMR, and
    it's said so; a virtual one isn't spinning even if it says so. One that
    doesn't support them doesn't show the row.
    """
    if not disk.discard:
        return None
    parts = [_("disk.trim.smr") if disk.kind == "HDD" else _("disk.trim.yes")]
    if disk.discard_mounted:
        parts.append(_("disk.trim.mounted"))
    if disk.fstrim_timer:
        parts.append(_("disk.trim.timer"))
    if len(parts) == 1 and disk.kind != "HDD":
        parts.append(_("disk.trim.unseen"))
    return " · ".join(parts)


# A SATA disk's SMART attributes that mean the same on almost all of them.
# The rest are shown with their number: their name depends on the maker.
SMART_COMMON = {
    1: "smart.attr.1", 5: "smart.attr.5", 9: "smart.attr.9", 12: "smart.attr.12",
    187: "smart.attr.187", 188: "smart.attr.188", 190: "smart.attr.190",
    192: "smart.attr.192", 194: "smart.attr.194",
    197: "smart.attr.197", 198: "smart.attr.198", 199: "smart.attr.199",
    241: "smart.attr.241", 242: "smart.attr.242",
}


# The attributes whose raw value packs a temperature, as smartctl reads them
# by default («tempminmax»): the current one in the lowest byte, and the
# lowest and highest the drive kept in bytes 2 and 4.
PACKED_TEMPERATURES = (190, 194)


def smart_temperature(raw: int, fahrenheit: bool = False) -> Optional[str]:
    """«27 °C, mín 14, máx 41» from a packed raw value; None if it holds no
    temperature."""
    packed = packed_temperature(raw)
    if packed is None:
        return None
    now, low, high = packed
    if low is None:
        return temperature_whole(now, fahrenheit)
    figure = lambda v: f"{round(in_temperature_unit(v, fahrenheit)):.0f}"
    return _("smart.attr.temperature").format(
        now=temperature_whole(now, fahrenheit), low=figure(low), high=figure(high))


# What a few attributes count on a disk with heads (smartmontools' names,
# drivedb.h's default table): 192 is Power-Off_Retract_Count there, and an
# SSD maker's «unexpected power loss» on flash.
SMART_SPINNING = {192: "smart.attr.192.hdd"}


def smart_rows(health, fahrenheit: bool = False,
               spinning: bool = False) -> list[tuple[str, str]]:
    """A disk's whole diagnosis, in rows of name and value.

    First what has a fixed name (NVMe's comes so from the standard) and
    then, on SATA, the attribute table as is: number, name if it's a common
    one, normalized value and raw counter; a temperature packed in the raw
    value, decoded as smartctl does.
    """
    rows: list[tuple[str, str]] = []
    for key, value in (
            ("smart.cycles", health.power_cycles), ("smart.unsafe", health.unsafe_shutdowns),
            ("smart.mediaerrors", health.media_errors),
            ("smart.spare", f"{health.spare_percent} %" if health.spare_percent is not None else None),
            ("smart.read", decimal_size(health.read_bytes) if health.read_bytes else None),
            ("smart.warning", None if health.critical_warning is None
             else _("smart.warning.none") if health.critical_warning == 0
             else f"0x{health.critical_warning:02x}")):
        if value is not None:
            rows.append((_(key), thousands(value) if isinstance(value, int) else str(value)))
    for number, normalized, raw in health.attributes:
        key = (SMART_SPINNING.get(number) if spinning else None) or SMART_COMMON.get(number)
        if number in health.no_fault_attributes:
            # «Unreadable sectors» over the GiB this family counts there.
            key = None
        name = _(key) if key else _("smart.attr.other")
        decoded = (smart_temperature(raw, fahrenheit) if number in PACKED_TEMPERATURES
                   else None)
        rows.append((f"{number} · {name}", decoded or _("smart.attr.value").format(
            normalizado=normalized, crudo=thousands(raw))))
    return rows


def iommu(platform, board) -> Optional[str]:
    """«active (34 groups)» or «not enabled»: what a BIOS has a setting for.
    On a board with a device tree there may be none to enable, and nothing is
    said."""
    if not platform.iommu_groups:
        return None if board.device_tree else _("plat.iommu.off")
    return counted("plat.iommu.on", platform.iommu_groups)


def physical_addresses(cpu_type: CpuType) -> Optional[str]:
    """«39 bits (512 GiB)»: how wide the processor's physical addresses are,
    and what they reach; None where it isn't said."""
    bits = cpu_type.physical_address_bits
    return f"{bits} bits ({size(2 ** bits)})" if bits else None


def microcode(cpu_type: CpuType, translate_key=None) -> str:
    """«0xf4», and that there is a newer one where the kernel says so."""
    if not cpu_type.microcode:
        return DASH
    if not cpu_type.microcode_old:
        return cpu_type.microcode
    return (translate_key or _)("cpu.microcode.old").format(revision=cpu_type.microcode)


# What is said of `Platform.virtualization`, and what its tooltip adds.
VIRTUALIZATION = {"active": "plat.virt.active", "present": "plat.virt.present",
                  "off": "plat.virt.off", "guest": "plat.virt.guest",
                  "unsupported": "plat.virt.none"}
VIRTUALIZATION_TIPS = {"present": "plat.virt.present.tip", "off": "plat.virt.off.tip"}


def virtualization(platform, translate_key=None) -> Optional[str]:
    """«active (AMD-V), with the KVM module loaded», «turned off (VT-x)»: the
    same on CPU and on Motherboard. None where it isn't known.

    «Active» says the module is loaded, not that a virtual machine is
    running: «in use» read as one in every machine.
    """
    key = VIRTUALIZATION.get(platform.virtualization or "")
    if key == "plat.virt.guest" and not platform.virtualization_kind:
        key = "plat.virt.guest.none"
    return (translate_key or _)(key).format(tipo=platform.virtualization_kind) if key else None


def virtualization_tip(platform) -> str:
    """Why it is as `virtualization` says, where there is more to say."""
    key = VIRTUALIZATION_TIPS.get(platform.virtualization or "")
    return _(key) if key else ""


def above_4g(platform) -> Optional[str]:
    """«active (4 devices use it)». With none, nothing is claimed."""
    if not platform.above_4g_devices:
        return None
    return _("plat.above4g.one" if platform.above_4g_devices == 1
             else "plat.above4g.many").format(n=platform.above_4g_devices)


# The thousands separator: a thin no-break space (U+202F). Neither a point
# nor a comma, which each language reads as the other's decimal: «4.136 h»
# looked like four hours. It's what the standard asks for (ISO 80000-1, the
# SI), and reads the same in Spanish and English.
THOUSANDS_SPACE = "\u202f"


def thousands(value: Optional[int]) -> str:
    """«19 877»: an integer with its thousands separated by a thin space,
    the same in any locale; four figures together («4096», «1439»)."""
    if _none(value):
        return DASH
    value = int(value)
    if abs(value) < 10_000:
        return str(value)
    return f"{value:,}".replace(",", THOUSANDS_SPACE)


# A figure's space before its unit, in any text: «33.0 °C», «2.5 Gb/s», «90 s».
# Symbols only, whole: a word («16 hilos», «5 minutes») may start a line.
_BEFORE_A_UNIT = re.compile(
    "(?<=\\d)[ \u00a0]"
    r"(°[CF]|%|[kMG]?Hz|[mkµ]?[WVA]|[mkM]?Wh|m?Ah|m?J|RPM|[MGT]T/s"
    r"|[kKMGTP]?i?B(?:/s)?|[kKMGT]?b/s|bits?|IOPS|[MGT]?FLOPS"
    r"|G(?:pixels|píxeles|texels)/s|[nµm]?s|min|h|d|[nµm]m)(?![\w/])")
NO_BREAK_SPACE = "\u00a0"


def keep_units(text: str, joiner: str = "") -> str:
    """The text with each figure held to its unit by a no-break space: a line
    that wrapped left «33.0» at its end and «°C» at the next one's start.
    `joiner`, a character of no width, goes after the unit's slash, where Qt
    breaks a line too: «21.4 MB/» and «s».

    For what is painted (`ui.labels.Label`), never for what is written: in
    the terminal, the JSON and the report the space stays a plain one, which
    is what whoever searches them types."""
    return _BEFORE_A_UNIT.sub(
        lambda found: NO_BREAK_SPACE + found[1].replace("/", "/" + joiner), text)


def seconds(value: Optional[float]) -> str:
    """«13.3 s»."""
    return DASH if _none(value) else f"{float(value):.1f} s"


def time_window(value: Optional[float]) -> str:
    """A RAPL time window, which goes from milliseconds to tens of seconds:
    «28.0 s», «2.4 ms»."""
    if _none(value):
        return DASH
    if value >= 1:
        return seconds(value)
    if value >= 1e-3:
        return f"{value * 1e3:.1f} ms"
    return f"{value * 1e6:.0f} µs"


def thermal_throttle(throttles) -> str:
    """«ninguno desde el arranque», or «5 en los núcleos (0.6 s) · 2 del
    procesador entero (1.4 s)»."""
    if throttles is None:
        return DASH
    parts = []
    for count, ms, key in ((throttles.core_count, throttles.core_ms, "cpu.throttle.cores"),
                           (throttles.package_count, throttles.package_ms,
                            "cpu.throttle.package")):
        if not count:
            continue
        # Thousands of events in 0 ms don't add up: the kernel counted them
        # without their time, and the time isn't said.
        if ms:
            parts.append(_(key).format(n=thousands(count), tiempo=seconds(ms / 1000)))
        else:
            parts.append(_(f"{key}.untimed").format(n=thousands(count)))
    return " · ".join(parts) or _("cpu.throttle.none")


def power_limit(limit_w: Optional[float], window_s: Optional[float],
                unlimited: bool = False) -> str:
    """«65.0 W (ventana de 28.0 s)», the watts alone without a window, or
    «sin límite» for one the firmware left open."""
    if unlimited:
        return _("cpu.limit.unlimited")
    if _none(window_s):
        return limit_watts(limit_w)
    return _("cpu.limit.window").format(limite=limit_watts(limit_w), ventana=time_window(window_s))


# What a PCI device is by its class, to name what `pci.ids` doesn't have.
# Those of `providers/pci.CLASES`: what the Board table shows.
PCI_CLASSES = {
    "0300": "board.pci.class.vga", "0302": "board.pci.class.3d",
    "0380": "board.pci.class.display", "0108": "board.pci.class.nvme",
    "0106": "board.pci.class.ahci", "0104": "board.pci.class.raid",
    "0200": "board.pci.class.ethernet", "0280": "board.pci.class.network",
    "0c03": "board.pci.class.usb", "0403": "board.pci.class.hda",
    "0401": "board.pci.class.audio",
}


def pci_unnamed(device) -> Optional[str]:
    """«Intel, audio HD (8086:f0c8)»: what isn't in `pci.ids`, by what it is.

    The brand, the device class and its identifier, as whoever wants to
    report or find it searches for it.
    """
    brand = maker(device.vendor)
    ids = (f"{device.vendor_id:04x}:{device.device_id:04x}"
           if device.vendor_id is not None and device.device_id is not None else None)
    kind = PCI_CLASSES.get(device.pci_class or "")
    if brand and kind:
        text = _("board.pci.unnamed").format(marca=brand, clase=_(kind))
    else:
        text = brand or (_(kind) if kind else None)
    if ids:
        text = f"{text} ({ids})" if text else ids
    return text


# The boot phases, in order, with each one's `Boot` field.
BOOT_PHASES = (("sys.boot.phase.firmware", "firmware_s"),
                     ("sys.boot.phase.loader", "loader_s"),
                     ("sys.boot.phase.kernel", "kernel_s"),
                     ("sys.boot.phase.initrd", "initrd_s"),
                     ("sys.boot.phase.userspace", "userspace_s"),
                     ("sys.boot.phase.total", "total_s"))


def pcie_errors(link) -> str:
    """«ninguno desde el arranque», or «3 corregidos · 1 fatal»."""
    if link is None or link.correctable_errors is None:
        return DASH
    parts = []
    for count, key in ((link.correctable_errors, "pcie.errors.correctable"),
                       (link.nonfatal_errors, "pcie.errors.nonfatal"),
                       (link.fatal_errors, "pcie.errors.fatal")):
        if count:
            parts.append(_(key + (".one" if count == 1 else "")).format(n=thousands(count)))
    return " · ".join(parts) or _("pcie.errors.none")


def limit_watts(value: Optional[float]) -> str:
    """A power limit as the maker writes it, «340 W», «67.5 W», and with
    its decimal below 10 W as every power: «9.0 W». A measurement goes
    through `watts`."""
    if _none(value):
        return DASH
    whole = float(value).is_integer() and abs(float(value)) >= 10
    return f"{figure(value, 0 if whole else 1)} W"


def gpu_power_estimate(gpu) -> str:
    """«53 W (average of the driver's samples over the last 2.4 s)»: the
    figure an NVIDIA's driver calculates where it measures no power, said to
    be that."""
    if _none(gpu.power_estimate_w):
        return DASH
    detail = _("gpu.power.estimate.detail").format(window=seconds(gpu.power_estimate_window_s))
    return f"{watts(gpu.power_estimate_w)} ({detail})"


def gpu_power_origin(gpu) -> Optional[str]:
    """«media entre muestras»: where a dedicated Radeon's power comes from.
    A card read once a sample says the same as a single reading; its tooltip
    (`gpu_power_origin_tip`) says why."""
    if gpu.power_origin is None:
        return None
    shown = "one" if gpu.power_origin == "per_sample" else gpu.power_origin
    return _(f"gpu.expert.powerfrom.{shown}")


def gpu_power_origin_tip(gpu) -> str:
    return _(f"gpu.tip.powerfrom.{gpu.power_origin}") if gpu.power_origin else ""


def gpu_energy_counter(gpu) -> Optional[str]:
    """«coincide con la media»: how a dedicated Radeon's energy counter
    checked against the mean of its readings."""
    if gpu.energy_counter is None:
        return None
    return _(f"gpu.expert.counter.{gpu.energy_counter}")


def gpu_factory_power_limit(gpu) -> str:
    """«340 W (330 W de fábrica)»: the cap in force and the factory one.
    The range the driver accepts goes in the tooltip: in the row it was cut."""
    now = limit_watts(gpu.power_cap_w) if gpu.power_cap_w is not None else ""
    if gpu.power_cap_default_w is not None and gpu.power_cap_default_w != gpu.power_cap_w:
        factory = _("gpu.power.factory").format(w=limit_watts(gpu.power_cap_default_w))
        return f"{now} ({factory})" if now else factory
    return now or gpu_power_range(gpu) or DASH


def gpu_power_range(gpu) -> str:
    """«admite 231–340 W», or «hasta 340 W» without a minimum."""
    parts = []
    if gpu.power_cap_min_w and gpu.power_cap_max_w is not None:
        parts.append(_("gpu.power.range").format(desde=figure(gpu.power_cap_min_w, 0),
                                                  hasta=limit_watts(gpu.power_cap_max_w)))
    elif gpu.power_cap_max_w is not None and gpu.power_cap_max_w != gpu.power_cap_default_w:
        # A minimum of 0 W is no limit: some drivers write it as «none».
        parts.append(_("gpu.power.upto").format(hasta=limit_watts(gpu.power_cap_max_w)))
    return " · ".join(parts)


# What marks the DPM step in use: inside the list, which then fits its row.
ACTIVE_STEP = "▸"


def dpm_levels(levels, scale: int = 1) -> str:
    """«▸500 · 2520 MHz»: a DPM table's steps, the one in use marked, each
    `scale` times the driver's (`Gpu.memory_clock_scale`). Under the first,
    AMD's deep sleep says its clock after them, and «en reposo» only when the
    driver says the core is off (at 0) or marks no step. One mark and each
    clock once: an APU's table repeats its last ones, for each voltage it
    has, and amdgpu marks every step equal to the clock now («1000 · ▸2800 ·
    ▸2800»)."""
    # Each clock as it is said, and whether it is the one in use.
    clocks: dict[str, bool] = {}
    for level in levels:
        if not level.deep_sleep:
            said = figure(level.hz * scale / 1e6, 0)
            clocks[said] = clocks.get(said, False) or level.active
    marked = next((said for said, active in clocks.items() if active), None)
    steps = " · ".join(f"{ACTIVE_STEP if said == marked else ''}{said}" for said in clocks) + " MHz"
    sleeping = next((level for level in levels if level.deep_sleep and level.active), None)
    if sleeping is not None and sleeping.hz:
        steps += " · " + _("gpu.expert.now.deepsleep").format(
            mhz=figure(sleeping.hz * scale / 1e6, 0))
    elif not any(level.active and level.hz for level in levels):
        steps += " · " + _("gpu.expert.now.asleep")
    return steps


def power_profile(name: str) -> str:
    """amdgpu's power profile in the interface's words, its own name after."""
    key = f"gpu.profile.{name.lower()}"
    text = _(key)
    return name if text == key else f"{text} ({name})"


def overdrive_key(clocks) -> str:
    """The text for OverDrive on, by what its table lets be changed."""
    lets = set(clocks.od_lets)
    if "voltage" in lets and len(lets) > 1:
        return "gpu.expert.on"
    return {frozenset({"core"}): "gpu.expert.on.core",
            frozenset({"core", "memory"}): "gpu.expert.on.clocks"}.get(
                frozenset(lets), "gpu.expert.on.alone")


def overdrive_settings(clocks, memory_scale: int = 1) -> Optional[str]:
    """«core 500–2990 MHz · memory 97–1300 MHz · core voltage −20 mV»: the
    OverDrive table in force, the memory's as its DPM steps are written
    (`memory_scale`, `Gpu.memory_clock_scale`). A zero offset is no offset,
    and isn't said."""
    mhz = lambda hz, scale=1: f"{hz * scale / 1e6:.0f}"
    parts = []
    if clocks.od_core_hz:
        parts.append(_("gpu.od.core").format(low=mhz(clocks.od_core_hz[0]),
                                            high=mhz(clocks.od_core_hz[1])))
    if clocks.od_memory_hz:
        parts.append(_("gpu.od.memory").format(
            low=mhz(clocks.od_memory_hz[0], memory_scale),
            high=mhz(clocks.od_memory_hz[1], memory_scale)))
    if clocks.od_voltage_offset_mv:
        parts.append(_("gpu.od.offset").format(
            mv=f"{clocks.od_voltage_offset_mv:+d}".replace("-", "−")))
    return " · ".join(parts) or None


def gpu_driver_version(gpu) -> Optional[str]:
    """«Mesa 26.2.6» when the version is Mesa's, the userspace driver;
    NVIDIA's own as it is."""
    if not gpu.driver_version:
        return None
    if gpu.userspace_driver:
        return f"{gpu.userspace_driver} {gpu.driver_version}"
    return gpu.driver_version


def api_driver(api, gpu) -> Optional[str]:
    """A library's driver: «radv (Mesa 26.2.6)», «rusticl (Mesa 26.2.6)»,
    or another maker's by its name, «AMD Accelerated Parallel Processing»:
    Mesa's version is not its."""
    if api.implementation and gpu.userspace_driver and gpu.driver_version:
        if not api.by_mesa:
            return api.implementation
        return f"{api.implementation} ({gpu.userspace_driver} {gpu.driver_version})"
    return api.driver


def vram_tip(gpu) -> Optional[str]:
    """Why a card sold as «16 GB» shows 15.9 GiB: the driver gets the chips'
    whole GiB minus what the card's firmware keeps for itself. The chips' size
    isn't published; memory comes in whole GiB, and what the firmware keeps
    is under one."""
    total = gpu.memory.total_bytes
    if gpu.integrated or not total:
        return None
    chips = -(-total // 1024 ** 3)                    # the next whole GiB
    kept = chips * 1024 ** 3 - total
    if not 1024 ** 2 <= kept < 1024 ** 3:
        return None
    # amdgpu's total is already what the card's firmware hands over; through
    # NVML, the card and its driver have both had their part.
    key = "gpu.tip.vram.kept" if gpu.driver == "amdgpu" else "gpu.tip.vram.kept.driver"
    return _(key).format(total=f"{thousands(total // 1024 ** 2)} MiB", chips=chips,
                         kept=size(kept))


def gpu_power_tip(gpu) -> str:
    """What a dedicated Intel card's power counts, which depends on its
    driver: i915's energy counter is the GPU package's (PCU_PACKAGE_ENERGY_
    STATUS), xe's `energy1` the whole card's (i915_hwmon.c, xe_hwmon.c,
    Linux 7.3). "" for the rest."""
    if gpu.integrated or gpu.power_w is None:
        return ""
    if gpu.driver == "i915":
        return _("gpu.tip.power.i915")
    if gpu.driver == "xe":
        return _("gpu.tip.power.xe")
    return ""


def gpu_power_limit_tip(gpu) -> str:
    """The current cap, and whether someone raised it above the factory one."""
    tip = _("gpu.tip.powercap")
    if allowed := gpu_power_range(gpu):
        tip = f"{allowed[:1].upper()}{allowed[1:]}. {tip}"
    if (gpu.power_cap_w is not None and gpu.power_cap_default_w is not None
            and gpu.power_cap_w > gpu.power_cap_default_w):
        tip += " " + _("gpu.power.raised")
    return tip


# Bit by bit, as Documentation/admin-guide/tainted-kernels.rst lists them,
# with the letter each one has in /sys/module/<name>/taint.
TAINT_BITS = 20
TAINT_LETTERS = "PFSRMBUDAWCIOELKXTNJ"


# The bits that say what a module is like: its license, forced in, from
# staging, out of tree, unsigned. The others a module can set (live patching,
# a distribution's mark…) say something of the kernel.
MODULE_KIND_BITS = (0, 1, 10, 12, 13)


def taint_reasons(mask: int, modules: tuple = ()) -> list[str]:
    """Why the kernel is tainted, in the bits' order. The modules alike are
    named once, with all they are: «módulos de fuera del kernel y sin firmar:
    it87, v4l2loopback». A bit whose module isn't known (unloaded since) is
    said without a name."""
    alike: dict[tuple[int, ...], list[str]] = {}
    for name, letters in modules:
        kinds = tuple(bit for bit in MODULE_KIND_BITS
                      if mask >> bit & 1 and TAINT_LETTERS[bit] in letters)
        if kinds:
            alike.setdefault(kinds, []).append(name)
    reasons = []
    for bit in range(TAINT_BITS):
        if not mask >> bit & 1:
            continue
        reason = _(f"sys.taint.{bit}")
        if bit not in MODULE_KIND_BITS:
            names = [name for name, letters in modules if TAINT_LETTERS[bit] in letters]
            reasons.append(f"{reason} ({', '.join(names)})" if names else reason)
        elif not any(bit in kinds for kinds in alike):
            reasons.append(reason)
        # Each group once, at the first bit it has.
        for kinds in sorted(k for k in alike if k[0] == bit):
            reasons.append(counted(
                "sys.taint.modules", len(alike[kinds]), names=", ".join(alike[kinds]),
                what=enumeration([_(f"sys.taint.which.{kind}") for kind in kinds])))
    return reasons


# amdgpu marks the kernel out of spec (S) when it loads with OverDrive in its
# feature mask: amdgpu_device.c, next to «Overdrive is enabled».
OVERDRIVE_TAINT = "S"


def taint_culprits(snapshot) -> tuple:
    """Who tainted the kernel, as `taint_reasons` takes them: the modules
    that say so, and amdgpu's OverDrive, which says so in the kernel's log."""
    culprits = tuple(snapshot.system.tainting_modules) if snapshot.system else ()
    if any(g.driver == "amdgpu" and g.clocks.overdrive for g in snapshot.gpus):
        culprits += ((_("sys.taint.overdrive"), OVERDRIVE_TAINT),)
    return culprits


def tainted(mask: int | None, modules: tuple = ()) -> str:
    """«no», or the reasons: «the kernel issued a warning · unsigned module: wl»."""
    if mask is None:
        return DASH
    if not mask:
        return _("sys.taint.no")
    reasons = taint_reasons(mask, modules)
    unknown = mask >> TAINT_BITS
    if unknown:
        reasons.append(_("sys.taint.other").format(mask=mask))
    return " · ".join(reasons)


def boot_phases(boot) -> list[tuple[str, str]]:
    """Each known phase with how long it took: [("sys.boot.phase.firmware", "5.2 s"), …].

    Each separately and the total apart, so there's no doubt whether one
    includes another: the loader publishes two instants counted from
    power-on, and shown as they are it's unclear whether the second adds to
    the first. Without the firmware there's no total (`Boot.total_s`).
    """
    return [(key, seconds(getattr(boot, field))) for key, field in BOOT_PHASES
            if getattr(boot, field) is not None]


def swap_summary(swap) -> str:
    """«45.0 MB of 31.3 GB · zstd · compresses 2.1 to 1 · priority 100»."""
    parts = [_("sys.swap.used").format(usado=size(swap.used_bytes), total=size(swap.size_bytes))]
    if swap.zram:
        if swap.algorithm:
            parts.append(swap.algorithm)
        if swap.ratio:
            parts.append(_("sys.swap.ratio").format(n=f"{swap.ratio:.1f}"))
    if swap.priority is not None:
        parts.append(_("sys.swap.priority").format(n=swap.priority))
    return " · ".join(parts)


def swap_name(swap) -> str:
    """«zram0 (in memory)», «/swapfile (file)», «/dev/sda2 (partition)»."""
    if swap.zram:
        return _("sys.swap.zram").format(nombre=swap.device.rsplit("/", 1)[-1])
    return _("sys.swap.file" if swap.kind == "file" else "sys.swap.partition").format(
        nombre=swap.device)


# The kernel drivers whose userspace side is Mesa.
_MESA_DRIVERS = ("amdgpu", "radeon", "i915", "xe", "nouveau")


def graphics_stack(snapshot) -> Optional[str]:
    """«Mesa 26.2.6», or «NVIDIA 570.86» on the proprietary driver.

    Nothing new is read: with a free driver, the version OpenGL declares is
    Mesa's («26.2.6-arch3.1», here without the package's suffix).
    """
    for gpu in snapshot.gpus:
        if gpu.driver in _MESA_DRIVERS:
            for api in gpu.apis:
                if api.name == "OpenGL" and api.driver:
                    return f"Mesa {api.driver.split('-')[0]}"
        elif gpu.driver == "nvidia" and gpu.driver_version:
            return f"NVIDIA {gpu.driver_version}"
    return None


def counted(key: str, count: int, translate=None, **values) -> str:
    """The text for `count` of something: `key`, or `key.one` for exactly
    one when the language has it. `n` is the count unless given.
    `translate`, as in `core_type_label`, for a fixed language."""
    tr = translate or _
    one = f"{key}.one"
    chosen = one if count == 1 and tr(one) != one else key
    values.setdefault("n", count)
    return tr(chosen).format(**values)


def enumeration(pieces, last: str = "list.and") -> str:
    """«the maker, the chips and the date»: a list as it's spoken.

    For the notes naming what's missing. A comma-separated list of field
    names reads like a form; a sentence doesn't. `last` is the conjunction's
    key: «y» by default, «ni» for what's negated.
    """
    pieces = [p for p in pieces if p]
    if len(pieces) <= 1:
        return "".join(pieces)
    return f"{', '.join(pieces[:-1])} {_(last)} {pieces[-1]}"


def slot_names(zocalos: list[tuple[Optional[str], Optional[str]]],
               processors: int = 1) -> list[str]:
    """Each slot's name, in order: unique, and understandable. With several
    processors, the firmware's: what its letters stand for isn't known.

    Takes each one's locator and bank, as the firmware gives them, and
    returns one name per slot in the same order. By position and not by
    locator because locators repeat: some boards call their four slots
    «DIMM 0», «DIMM 1», «DIMM 0», «DIMM 1» and put the channel in the bank
    («P0 CHANNEL A», «P0 CHANNEL B»). With a dictionary by locator, the two
    fitted modules were both «DIMM 1» and the two empty slots «DIMM 0».

    Each maker splits the datum its own way (ASUS «DIMM_A2», MSI «DIMM_A1»,
    OEMs «ChannelA-DIMM0», Lenovo «Controller0-ChannelA»), so what both
    fields say is put together. The rule: **the channel shows whenever it's
    known**, since it decides performance and is what's looked for here;
    the DIMM number and the controller only when without them two slots
    would be called the same.

    If one isn't understood, the firmware's text stays, which beats making
    up a position; and if two still match, the bank is added and, as a last
    resort, their order number. Two never come out the same.
    """
    raw_values = [(localizador or "").strip() for localizador, _bank in zocalos]
    pieces = []
    for localizador, bank_name in zocalos:
        own = _slot_parts(localizador or "")
        # The bank fills in what the locator leaves out, and never corrects it.
        for field, value in _slot_parts(bank_name or "").items():
            if field != "dimm":
                own.setdefault(field, value)
        pieces.append(own)

    def tag(own: dict, fields: tuple) -> str:
        parts = []
        if "controlador" in fields and "controlador" in own:
            parts.append(_("memory.slot.controller").format(n=own["controlador"]))
        if "canal" in own:
            parts.append(_("memory.slot.channel").format(c=own["canal"]))
        if "dimm" in fields and "dimm" in own:
            parts.append(_("memory.slot.dimm").format(n=own["dimm"]))
        return " · ".join(parts)

    if pieces and all(pieces) and processors == 1:
        # Least to most: a field is added only if without it two slots would
        # be called the same, one before two.
        # The controller before the DIMM number: a channel is a controller's
        # letter, and two «Channel A» on two controllers are two channels.
        for fields in ((), ("controlador",), ("dimm",), ("dimm", "controlador")):
            names = [tag(own, fields) for own in pieces]
            if all(names) and len(set(names)) == len(names):
                return names

    # Not understood, or not told apart even with everything: the firmware's
    # text, and the least needed so no two match.
    names = [raw or _("memory.slot") for raw in raw_values]
    if len(set(names)) < len(names):
        repeated = {n for n in names if names.count(n) > 1}
        names = [f"{name} · {memory_bank(bank_name)}"
                   if name in repeated and bank_name and bank_name.strip() else name
                   for name, (_locator, bank_name) in zip(names, zocalos)]
    if len(set(names)) < len(names):
        repeated = {n for n in names if names.count(n) > 1}
        vistos: dict[str, int] = {}
        out = []
        for name in names:
            if name in repeated:
                vistos[name] = vistos.get(name, 0) + 1
                name = f"{name} ({vistos[name]})"
            out.append(name)
        names = out
    return names


_REDUNDANT_BANK = re.compile(r"^bank[\s_-]*", re.I)


def memory_bank(bank: Optional[str]) -> Optional[str]:
    """The bank without repeating the word the row already carries.

    The firmware writes «BANK 0» and the row is titled «Bank», so it read
    «Bank: BANK 0». Dropped only when the value starts with it and something
    is left after: bank locators carrying more («Node0_Bank0») stay whole,
    since there the rest does tell apart.
    """
    if not bank:
        return bank
    clean = _REDUNDANT_BANK.sub("", bank.strip()).strip()
    return clean or bank


def memory_speed(mts: Optional[int]) -> Optional[int]:
    """The grade name a firmware speed belongs to.

    The SMBIOS table carries what the BIOS wrote, and each rounds the grades
    with a third its own way: DDR4-2666 is 2666.67 MT/s, and some write 2666
    and others 2667. Showing the raw value left two conventions on one card
    («Rated for 3200» and «Running at 2667»), when 2667 names no speed.

    Normalized **when painting** and not before: the model still keeps what
    the firmware said, which is what's needed to check against `dmidecode`,
    and the row's tooltip takes care of that.
    """
    if not mts:
        return mts
    return jedec_grade(mts) or mts


def set_stock_mts(modules) -> Optional[int]:
    """The speed a set of modules should run at with nothing turned on, where
    any is a DDR5 with a fast profile: all share one clock, and it's the
    slowest's, of those whose SPD was read (the firmware's figure may be the
    profile's). None for any other set: each module's own counts there."""
    fitted = [m for m in modules if m.populated]
    if not any(m.spd is not None and m.spd.fast_profiles for m in fitted):
        return None
    return min((m.stock_mts for m in fitted if m.stock_mts and not m.rated_from_firmware),
               default=None)


def memory_module_verdict(module, limit=None, modules=()) -> Optional[str]:
    """Whether a module runs slower than it allows, and why, among the
    `modules` fitted with it.

    None if it runs at its own speed; «profile» if that is a DDR5 set's
    stock speed and it has a faster profile, which nobody has to turn on;
    «cpu_max» if at the processor's official maximum (`limit`, from
    `db.memory_limit`), which is neither a fault nor an inactive profile;
    «slow» if below without that explaining it.
    """
    current = memory_speed(module.running_mts)
    if stock := set_stock_mts(modules or (module,)):
        if not current or current >= stock * (1 - ROUNDING_MARGIN):
            return "profile" if without_its_profile(module, stock) else None
    elif not module.underclocked:
        return None
    if limit and current and current >= limit.mts * (1 - ROUNDING_MARGIN):
        return "cpu_max"
    return "slow"


def above_cpu_maximum(module, limit=None) -> bool:
    """Running faster than the processor's official maximum (`limit`, from
    `db.memory_limit`): a fast profile or a hand setting, whose voltage the
    firmware's table often doesn't show."""
    current = memory_speed(module.running_mts)
    return bool(limit and current and current > limit.mts * (1 + ROUNDING_MARGIN))


def memory_limit_label(limit) -> str:
    """«i5-10400», or «Ryzen 7 5800X3D with 2 single-rank modules».

    On AMD the figure holds for that module layout and no other: with four
    dual-rank modules the same processor guarantees less. It's said.
    """
    if not limit.layout:
        return limit.model
    count, ranges = limit.layout.rstrip("R").split("x")
    return _("mem.layout.one" if ranges == "1" else "mem.layout.many").format(
        modelo=limit.model, n=count, r=ranges)


def memory_speed_warning(modules, limit=None, chipset: bool = False) -> Optional[str]:
    """Why the memory doesn't run faster, when there's something to say."""
    said = _memory_speed(modules, limit, chipset)
    return said[0] if said else None


def memory_speed_tip(modules, limit=None, chipset: bool = False) -> str:
    """Where the warning's figures come from, for its tooltip; empty if it
    says none or has nothing to add."""
    said = _memory_speed(modules, limit, chipset)
    return said[1] if said else ""


def _fast_profile(module) -> Optional[str]:
    """«XMP» or «EXPO» when a module's rating is its SPD's fast profile
    rather than JEDEC's speed; None otherwise."""
    info = module.spd
    if info is None or not info.rated_mts:
        return None
    jedec = info.jedec.speed_mts if info.jedec else None
    if jedec and info.rated_mts <= jedec * (1 + ROUNDING_MARGIN):
        return None
    if info.rated_mts in info.xmp_speeds_mts:
        return "XMP"
    for profile in info.profiles:
        if profile.speed_mts == info.rated_mts:
            for name in ("XMP", "EXPO"):
                if profile.name.startswith(name):
                    return name
    return None


def without_its_profile(module, stock: int) -> bool:
    """Whether a DDR5 with a fast profile runs at its set's stock speed
    (`set_stock_mts`). Faster, it is on another of its profiles or set by
    hand, and there's nothing to advise; slower, something else holds it
    back. Only with the speed the BIOS set."""
    if module.spd is None or not module.spd.fast_profiles or not module.configured_mts:
        return False
    return abs(memory_speed(module.configured_mts) - stock) <= stock * ROUNDING_MARGIN


def memory_profile_advice(modules) -> Optional[tuple[str, str]]:
    """That these DDR5 modules are made for more with their profile, and its
    tooltip: advice, never a warning. Only with all of them at their stock
    speed and rated for the same with one kind of profile; and never as a
    promise: the board, the processor and four modules may not reach it."""
    fitted = [m for m in modules if m.populated]
    kinds, stock = fast_profile_kinds([m.spd for m in fitted]), set_stock_mts(fitted)
    if (not kinds or not stock or len({m.rated_mts for m in fitted}) > 1
            or not all(without_its_profile(m, stock) for m in fitted)):
        return None
    rated = fitted[0].rated_mts
    current = memory_speed(min(m.configured_mts for m in fitted))
    text = _("mem.profile.advice.one" if len(fitted) == 1 else "mem.profile.advice")
    return (text.format(rated=rated, kinds=kinds, current=current),
            _("mem.slow.tip.profile").format(rated=rated, actual=current, profile=kinds))


def _memory_speed(modules, limit, chipset: bool) -> Optional[tuple[str, str]]:
    """The warning and its tooltip.

    The set's ceiling isn't the fastest module's: it's the slowest's, since
    all run on the same clock. With one 3200 module and one 2667 the machine
    won't see 3200 whatever is enabled, so promising it sent someone to
    fight the BIOS for nothing.

    Three answers, not two: there's real headroom (and then the inactive
    fast profile is the usual explanation), there's none but one module
    declares more than another (which must be said, or the card's high
    figure makes no sense), or there's nothing to say.
    """
    fitted = [m for m in modules if m.populated and m.rated_mts]
    if not fitted:
        return None
    # A rating from the SPD and one from the firmware's table aren't the same
    # figure: the SPD gives the module's fast profile, the table often JEDEC's
    # speed. Compared, one kit with an unread SPD read as a slower module.
    # Where any SPD was read, only those rate the set.
    from_spd = [m for m in fitted if not m.rated_from_firmware]
    rated = from_spd or fitted
    ceiling = min(m.rated_mts for m in rated)
    highest = max(m.rated_mts for m in rated)
    # One clock for all: where the firmware writes a different speed for
    # each module, the slowest is the one the set can run at.
    running = [m.running_mts for m in fitted if m.running_mts]
    current = memory_speed(min(running)) if running else None
    if not current:
        # Without the firmware's table the speed in use isn't known, but all
        # modules run on one clock: the slowest's rating is the ceiling.
        if highest > ceiling * (1 + ROUNDING_MARGIN):
            return _("mem.mixed.rated").format(lento=ceiling, rapido=highest), ""
        return None

    # What a DDR5's profile promises isn't what it should be running at: that
    # is `memory_profile_advice`'s.
    rated = [m for m in rated if m.stock_mts]
    if not rated:
        return None
    slowest = min(rated, key=lambda m: m.stock_mts)
    ceiling, highest = slowest.stock_mts, max(m.stock_mts for m in rated)
    if current < ceiling * (1 - ROUNDING_MARGIN):
        # At the processor's maximum there's no profile to enable: it's what
        # its maker guarantees, and fast modules don't change it.
        if limit and current >= limit.mts * (1 - ROUNDING_MARGIN):
            return (_("mem.cpumax" if ceiling == slowest.rated_mts else "mem.cpumax.stock").format(
                        actual=current, rated=ceiling, modelo=memory_limit_label(limit)), "")
        if ceiling != slowest.rated_mts:
            return (_("mem.slow.stock").format(rated=ceiling, actual=current),
                    _("mem.slow.tip.spd").format(rated=ceiling, actual=current))
        if profile := _fast_profile(slowest):
            return (_("mem.slow.xmp" if profile == "XMP" else "mem.slow.expo").format(
                        rated=ceiling, actual=current),
                    _("mem.slow.tip.profile").format(rated=ceiling, actual=current,
                                                     profile=profile))
        # With the controller in the chipset, the limit is the board's, not
        # the processor's.
        return (_("mem.slow.chipset" if chipset else "mem.slow").format(
                    rated=ceiling, actual=current),
                _("mem.slow.tip.spd" if from_spd else "mem.slow.tip.bios").format(
                    rated=ceiling, actual=current))
    # Where the slowest has a faster profile, the set may go past its stock
    # speed: nothing is said of how far.
    if highest > ceiling * (1 + ROUNDING_MARGIN) and slowest.stock_mts == slowest.rated_mts:
        return _("mem.mixed").format(actual=current, lento=ceiling, rapido=highest), ""
    return None


def memory_channel_warning(modules, processors: int = 1) -> Optional[str]:
    """When memory performs below what it could. Of one processor's: with
    several, how each one's is spread is another matter.

    One of the few hardware problems at once very common, very costly in
    performance and completely invisible: nothing in the system warns that
    both modules are on the same channel, and with integrated graphics that
    takes away half the frames.
    """
    channels = memory_channels(modules, processors)
    if processors > 1 or channels is None or channels > 1:
        return None
    fitted = sum(1 for m in modules if m.populated)
    free_slots = sum(1 for m in modules if not m.populated)
    if fitted > 1:
        return _("mem.channel.same").format(n=fitted)
    if free_slots:
        return _("mem.channel.single")
    return None


# Each reason of `disk_health`, as a sentence: the NVMe warning bits read
# as part of one, the others whole.
_NVME_REASONS = {
    "nvme.spare": "disk.warn.spare",
    "nvme.temperature": "disk.warn.temp",
    "nvme.reliability": "disk.warn.reliability",
    "nvme.readonly": "disk.warn.readonly",
    "nvme.backup_device": "disk.warn.backup",
    "nvme.pmr": "disk.warn.pmr",
}
_SECTOR_KINDS = ("reallocated", "pending", "uncorrectable")


def disk_reason(reason, usb: bool = False) -> str:
    """A `disk_health.Reason` in words. `usb`: a drive behind a USB adapter,
    whose cable errors are between the two and not with the board."""
    if reason.code in _NVME_REASONS:
        return _(_NVME_REASONS[reason.code]).capitalize() + "."
    if reason.code == "nvme.unknown":
        return _("disk.warn.unknown").format(codigo=f"{reason.count:#04x}")
    if reason.code == "media_errors":
        return counted("disk.warn.media", reason.count, n=thousands(reason.count))
    if reason.code == "sectors":
        sectors = [counted(f"disk.sectors.{kind}", count, n=thousands(count))
                   for kind, count in zip(_SECTOR_KINDS, reason.figures) if count]
        return _("disk.warn.sectors").format(lista=enumeration(sectors))
    if reason.code == "life_low":
        return _("disk.warn.life").format(pct=reason.count)
    if reason.code == "worn_out":
        return _("disk.warn.worn")
    if reason.code == "cable":
        return counted("disk.warn.cable.usb" if usb else "disk.warn.cable",
                       reason.count, n=thousands(reason.count))
    return reason.code


# What to say of a device that only works with a driver from outside the
# kernel, by that driver (`providers.pci.OUT_OF_TREE_DRIVERS`).
_OUT_OF_TREE_HINTS = {"wl": "dev.nodriver.wl"}


def driver_hint(device) -> Optional[str]:
    """What to do about a PCI device with no driver, when the one it needs
    is known; None for the rest, which the general sentence covers."""
    from .providers.pci import OUT_OF_TREE_DRIVERS

    driver = OUT_OF_TREE_DRIVERS.get((device.vendor_id, device.device_id))
    if driver is None:
        return None
    return _(_OUT_OF_TREE_HINTS[driver]).format(device=device.name or pci_id(device))


def pci_id(device) -> str:
    """«14e4:4365», or a dash without the IDs."""
    if device.vendor_id is None or device.device_id is None:
        return DASH
    return f"{device.vendor_id:04x}:{device.device_id:04x}"


def disk_label(disk) -> str:
    """«nvme0n1 · KINGSTON SNV3S500G»: its device and its model, which tell
    apart two drives of the same model."""
    return f"{disk.name} · {disk.model}" if disk.model else disk.name


def disk_warnings(health) -> list[tuple[str, str]]:
    """What a disk is saying about itself, as `(level, sentence)`: its
    health's reasons (`disk_health`), «crítico» those that mean «back it up
    now». Unsafe shutdowns aren't one: they count power cuts and reset
    buttons, normal on a desktop."""
    from . import disk_health, thermal

    verdict = disk_health.verdict(health)
    return [(thermal.CRITICAL if disk_health.backup_reason(reason) else thermal.HIGH,
             disk_reason(reason))
            for reason in verdict.reasons]


_HEALTH_LEVELS = {"fine": "disk.health.fine", "watch": "disk.health.watch",
                  "backup": "disk.health.backup", "no_data": "disk.health.no_data",
                  "locked": "disk.health.locked"}
_HEALTH_TEXTS = {"fine": "disk.health.fine.text", "no_data": "disk.health.no_data.text",
                 "locked": "disk.health.locked.text"}


def disk_health_level(level: str) -> str:
    """«Fine», «Watch», «Back it up now»… for a `disk_health` level."""
    return _(_HEALTH_LEVELS[level])


def disk_attention(flagged) -> tuple[str, str]:
    """Storage's notice of the drives that need attention, `(disk, level)`
    each: its one line, «Un disco pide atención: sdc · CT500MX500SSD1
    (vigilar)», and what «More information» unfolds. The why and what to do
    are in each drive's card, once; with several, the line names them by
    device and the unfolded part by their whole name."""
    level_of = lambda level: disk_health_level(level).lower()
    if len(flagged) == 1:
        disk, level = flagged[0]
        named = f"{disk_label(disk)} ({level_of(level)})"
        more = _("storage.health.attention.more")
    else:
        named = " · ".join(f"{disk.name} ({level_of(level)})" for disk, level in flagged)
        more = "\n".join([f"{disk_label(disk)}: {disk_health_level(level)}"
                          for disk, level in flagged]
                         + [_("storage.health.attention.more")])
    return counted("storage.health.attention", len(flagged), disks=named), more


def disk_health_text(verdict, virtual: bool = False, mmc: bool = False,
                     usb: bool = False, sd: bool = False) -> str:
    """Why a disk is at its level: its reasons, and what to do when it is
    to be watched; or what there is to say without any. `virtual`: a
    virtual machine's disk, which has no diagnosis of its own; `mmc`, an
    eMMC or an SD card, which keeps none, and `sd` when it is known to be
    the card; `usb`, one behind an adapter."""
    if not verdict.reasons:
        if virtual and verdict.level == "no_data":
            return _("disk.health.virtual.text")
        if mmc and verdict.level == "no_data":
            return _("disk.health.mmc.sd" if sd else "disk.health.mmc.text")
        if verdict.level == "fine" and verdict.uncorrected:
            # «No errors» over «Uncorrected errors: 1» in its diagnosis.
            return counted("disk.health.fine.uncorrected", verdict.uncorrected,
                           n=thousands(verdict.uncorrected))
        return _(_HEALTH_TEXTS.get(verdict.level, "disk.health.no_data.text"))
    # The cable's says what to do about it itself, so it goes last: what is
    # said of the others' figure isn't about its own.
    cable = [disk_reason(r, usb) for r in verdict.reasons if r.code == "cable"]
    others = [r for r in verdict.reasons if r.code != "cable"]
    lines = [disk_reason(reason) for reason in others]
    if verdict.level == "watch" and others:
        # «If the figure goes up» is for a count; the life left only goes
        # down, and an NVMe at 2 % said it all the same.
        codes = {reason.code for reason in others}
        if codes & {"media_errors", "sectors"}:
            lines.append(_("disk.health.watch.hint"))
        elif "life_low" in codes:
            lines.append(_("disk.health.watch.life"))
        else:
            lines.append(_("disk.health.watch.other"))
    return " ".join(lines + cable)


def uptime(seconds: float) -> str:
    """How long the machine has been on: «2 d 14 h 07 min», which reads
    better than a number of seconds."""
    total = int(seconds)
    days, rest = divmod(total, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    if days:
        return _("sys.uptime.dhm").format(d=days, h=hours, m=f"{minutes:02d}")
    if hours:
        return _("sys.uptime.hm").format(h=hours, m=f"{minutes:02d}")
    return _("sys.uptime.m").format(m=minutes)


def duration(seconds: float) -> str:
    """«40 s», «2 min 10 s». No decimals: nobody measures throttling in tenths."""
    if seconds < 60:
        return _("time.seconds").format(n=f"{seconds:.0f}")
    minutes, rest = divmod(int(seconds), 60)
    if rest:
        return _("time.minsec").format(m=minutes, s=rest)
    return _("time.minutes").format(m=minutes)


def home_path(text, home: Optional[str] = None) -> str:
    """Paths as they are shown: the home folder as «~», wherever it is in
    the text (an error message carries its path). People share
    screenshots, and the home folder has the user's name in it."""
    text = str(text)
    home = (home if home is not None else str(pathlib.Path.home())).rstrip("/")
    if not home:
        return text
    return re.sub(r"(?<![\w/.-])" + re.escape(home) + r"(?=$|[/\s'\"),:;])", "~", text)


# A test release's name, as GitHub and the CHANGELOG write it: a name, so
# it isn't translated.
TEST_RELEASE = "prueba"


def version(full: str) -> str:
    """The version as shown. Since the rolling release it is the day it was
    published, «2026.11.28», shown as it is. Before it: «0.4», not «0.4.0»;
    «0.4.1» for a fix release; «0.4-prueba1» for a prueba, in every
    language.
    """
    # A test version goes as PEP 440 asks («0.4.0rc1») and is shown by its
    # release's name: «0.4-prueba1».
    run = re.fullmatch(r"(\d+\.\d+\.\d+)rc(\d+)", full)
    if run:
        return f"{version(run.group(1))}-{TEST_RELEASE}{run.group(2)}"
    parts = full.split(".")
    if len(parts) == 3 and parts[2] == "0":
        return ".".join(parts[:2])
    return full


def distribution(name: Optional[str], version_id: Optional[str]) -> Optional[str]:
    """The distribution with its version, which most already carry in
    PRETTY_NAME: «Ubuntu 24.04.5 LTS» holds «24.04». A number inside
    another («2» in «12») is not it."""
    if not version_id:
        return name
    if not name:
        return version_id
    if re.search(rf"(?<![\w.]){re.escape(version_id)}(?!\w)", name):
        return name
    return f"{name} {version_id}"


def day(date) -> str:
    """«04/12/2026», as `moment` writes the day."""
    return date.strftime("%d/%m/%Y")


def changelog_markdown(body: str, emoji: bool = True) -> str:
    """A version's notes as the window shows them: each heading a level
    down, under the version's own; and without their emoji where there is
    no emoji font, which would show a box."""
    if not emoji:
        body = re.sub(r"^(#{1,6}) [^\w«\"(]+", r"\1 ", body, flags=re.MULTILINE)
    return re.sub(r"^(#{1,5}) ", r"#\1 ", body, flags=re.MULTILINE)


# The order of the engine bars, from the most looked at to the least.
ENGINE_ORDER = ("engine.render", "engine.compute", "engine.video",
                    "engine.decode", "engine.encode", "engine.videoenhance",
                    "engine.copy")


def engine_levels(gpu) -> list[tuple[str, Optional[float]]]:
    """A graphics card's usage bars per engine: (key, percentage).

    Only the engines this card lets be measured, each from where its driver
    gives it (docs/motores-de-graficas.md):

    - Intel (i915, xe) enumerates its engines: one bar per type, with each
      type's busiest, because two half-busy decoders aren't a video at full.
      With None, the engine is there and a permission holds its usage.
    - AMD doesn't enumerate engines: the graphics usage and its video
      engine's (VCN), which encodes and decodes with one figure. Since VCN 4
      decoding also goes through the encode queue, so there's no separating
      them: one bar, not two with a split datum.
    - NVIDIA has NVENC and NVDEC apart, and NVML measures them apart: two
      bars.

    A resting card has no bars: nothing was read from it.
    """
    if getattr(gpu, "resting", False):
        return []
    if gpu.engines:
        by_type: dict[str, list] = {}
        for engine in gpu.engines:
            if engine.kind:
                by_type.setdefault(engine.kind, []).append(engine.busy_percent)
        out = []
        for key in ENGINE_ORDER:
            if key in by_type:
                read_values = [v for v in by_type[key] if v is not None]
                out.append((key, max(read_values) if read_values else None))
        return out
    if gpu.vendor == "AMD":
        out = [("engine.render", gpu.busy_percent),
                  ("engine.video", gpu.video_busy_percent)]
    elif gpu.vendor == "NVIDIA":
        out = [("engine.render", gpu.busy_percent),
                  ("engine.decode", gpu.decode_busy_percent),
                  ("engine.encode", gpu.encode_busy_percent)]
    else:
        return []
    return [(k, v) for k, v in out if v is not None]


def engine_flags(engines) -> str:
    """The flags the kernel puts on each engine, the engines with the same
    ones together: «vcs0, vcs1: hevc, sfc · vecs0, vecs1: sfc». "" with none.
    i915's are its `engine/*/capabilities`, and only `hevc` and `sfc` exist:
    they aren't the card's codecs."""
    by_flags: dict[tuple, list[str]] = {}
    for engine in engines:
        if engine.capabilities:
            by_flags.setdefault(tuple(engine.capabilities), []).append(engine.name)
    return " · ".join(f"{', '.join(names)}: {', '.join(flags)}"
                      for flags, names in by_flags.items())


def engine_gaps(gpu, nvml_answered: bool = False) -> list[str]:
    """The engines every card has and this one doesn't let be measured.

    Every card has a graphics and a video engine; on NVIDIA, the video one
    is two. What its driver doesn't publish gets no bar and is named at the
    foot, so it doesn't disappear silently. What's there and held by a
    permission isn't this: it carries a padlock (`engine_levels` with None).
    `nvml_answered`: NVML answered this sample (the snapshot's «nvml»
    capability).
    """
    if getattr(gpu, "resting", False):
        return []
    if not gpu.driver:
        # With no driver bound nothing is published, and «a driver is
        # missing» already says why: saying the card doesn't give its
        # engines would be a conclusion about a card nobody asked.
        return []
    if gpu.driver == "xe":
        # xe does publish its engines' usage, with a PMU silux doesn't read
        # yet (docs/pendientes.md): saying the card doesn't give it would be
        # false. Its notice says so.
        return []
    expected = (("engine.render", "engine.decode", "engine.encode")
                 if gpu.vendor == "NVIDIA" else ("engine.render", "engine.video"))
    measured = {key for key, _level in engine_levels(gpu)}
    if gpu.driver == "nvidia" and not measured and not nvml_answered:
        # NVIDIA's driver publishes them through NVML: with no answer this
        # sample, none measured isn't the card hiding them. NVML answering
        # without them (NOT_SUPPORTED on an old GeForce) is.
        return []
    return [key for key in expected if key not in measured]


def gpu_rest(gpu) -> str:
    """Why nothing was read from a card, in a word: asleep, or left alone
    while nothing uses it so that it can fall asleep. "" when it was read."""
    if getattr(gpu, "suspended", False):
        return _("gpu.asleep.short")
    if getattr(gpu, "left_to_sleep", False):
        return _("gpu.lefttosleep.short")
    return ""


def gpu_asleep(gpu, fahrenheit: bool = False) -> str:
    """What's said of a suspended card, or "" if it's awake.

    No figures for now, which weren't read, and with the last thing known
    and when, if it was seen awake: a temperature without its time would
    read as the current one.
    """
    if getattr(gpu, "left_to_sleep", False):
        return _("gpu.lefttosleep")
    if not getattr(gpu, "suspended", False):
        return ""
    text = _("gpu.asleep")
    if gpu.last_awake_s is not None:
        import time
        hour = time.strftime("%H:%M", time.localtime(gpu.last_awake_s))
        if gpu.last_temp_c is not None:
            text += " " + _("gpu.asleep.lasttemp").format(
                hora=hour, valor=temperature(gpu.last_temp_c, fahrenheit))
        else:
            text += " " + _("gpu.asleep.last").format(hora=hour)
    return text


def throttle_episode(episode, ahora_ns: int) -> Optional[str]:
    """How long it's been (or was) throttling, and why.

    «Throttling for hot-spot temperature» says what happens now and not what
    one wants to know. A card touching its power limit half a second at each
    scene change works as designed; one held against its thermal limit for a
    minute has a cooling problem. Same datum, opposite conclusion.
    """
    if episode is None:
        return None
    how_long = duration(episode.duration_s(ahora_ns))
    reasons = ", ".join(sorted(_(r) for r in episode.reasons)) or _("throttle.unknown")
    key = "throttle.ongoing" if episode.ongoing() else "throttle.past"
    return _(key).format(tiempo=how_long, motivos=reasons)


def gpu_core_top_row(clocks) -> str:
    """The name of the row with the highest clock the driver gives for the
    core: by what it is (`GpuClocks.core_max_kind`), as a card may go past it."""
    return {"game": "gpu.clock.coregame",
            "top_step": "gpu.clock.coretop"}.get(clocks.core_max_kind, "gpu.clock.coremax")


def gpu_clock_limits(clocks) -> Optional[str]:
    """«350 MHz – 900 MHz», only if someone changed the engine's limits.

    From the factory the set minimum and maximum are the silicon's (RPn and
    RP0), and repeating them would say the same twice. Without the silicon's
    there's nothing to compare with.
    """
    fitted = (clocks.core_min_hz, clocks.core_max_hz)
    silicon = (clocks.silicon_min_hz, clocks.silicon_max_hz)
    if None in fitted or None in silicon or fitted == silicon:
        return None
    return f"{hz(fitted[0])} – {hz(fitted[1])}"


def gpu_sleep(gpu) -> str:
    """How long the card has slept, or that it isn't allowed to."""
    if gpu.sleep_enabled is False:
        return _("gpu.engines.rc6off")
    return percent(gpu.sleep_percent)


def data_rate(per_second: Optional[float]) -> str:
    """The rate a memory's pins move data at: «20.1 Gb/s», written as every
    other rate in Silux (a link's «5 Gb/s»), not «Gbps»."""
    if _none(per_second) or not per_second:
        return DASH
    return f"{float(per_second) / 1e9:.1f} Gb/s"


def gpu_memory_clock(gpu, driver_hz: Optional[int], rate: bool = False) -> str:
    """A memory clock the driver gives, as GPU-Z writes it: «2516 MHz»; with
    `rate`, the rate data moves at beside it, «2516 MHz (20.1 Gb/s
    efectivos)». Only where the memory type is known: NVML says none, and an
    NVIDIA's stays as nvidia-smi gives it."""
    from .amdgpu import TRANSFERS

    if driver_hz is None:
        return DASH
    if gpu.vendor != "AMD":
        return hz(driver_hz)
    text = f"{driver_hz * gpu.memory_clock_scale / 1e6:.0f} MHz"
    if rate and (transfers := TRANSFERS.get(gpu.memory.kind or "")):
        return _("gpu.clock.memrate").format(
            clock=text, rate=data_rate(driver_hz * transfers))
    return text


def performance_state(state: Optional[int]) -> str:
    """«P8», as nvidia-smi writes it."""
    return DASH if state is None else f"P{state}"


def throttle_state(gpu) -> str:
    """Whether the card is throttling, and for what reasons. An APU's whole
    chip at a limit is said as the chip's, with the graphics' own state
    beside it only when that holds them back too."""
    chip = _("gpu.throttle.chip").format(
        reasons=", ".join(_(r) for r in gpu.chip_throttle_reasons)) if gpu.chip_throttle_reasons else ""
    if not gpu.throttled:
        return chip or (DASH if gpu.throttled is None else _("gpu.throttle.none"))
    if not gpu.throttle_reasons:
        own = _("gpu.throttle.some")
    else:
        reasons = ", ".join(_(r) for r in gpu.throttle_reasons)
        # Those a healthy card gives almost idle aren't said as a brake.
        own = (_("gpu.throttle.ceiling").format(reasons=reasons)
               if HEALTHY_REASONS.issuperset(gpu.throttle_reasons)
               else _("gpu.throttle.why").format(motivos=reasons))
    return f"{own} · {chip}" if chip else own


def throttle_tip(gpu) -> str:
    """What that row means, and for the reasons a healthy card also gives,
    that they are no fault: only when it gives no other, a temperature for
    one, and never of a reason nobody knows."""
    tip = _("gpu.tip.state")
    if gpu.throttle_reasons and HEALTHY_REASONS.issuperset(gpu.throttle_reasons):
        tip += "\n\n" + _("gpu.tip.state.ceiling")
    if gpu.chip_throttle_reasons:
        # First, as it is what the row says; and that it's normal, only of a
        # limit of power or current, never of a temperature.
        hot = set(gpu.chip_throttle_reasons) & {"gpu.throttle.amd.tsoc"}
        tip = _("gpu.tip.state.chip.hot" if hot else "gpu.tip.state.chip") + "\n\n" + tip
    return tip


def board_name(board) -> str:
    """The board's or the machine's name, or that the firmware gives none."""
    return board.display_name or _("board.unnamed")


def cards_that_draw(gpus) -> list:
    """A machine's graphics for a summary: without the part of a SoC that
    only puts the picture out, where another draws."""
    return [gpu for gpu in gpus if not gpu.display_only] or list(gpus)


def gpu_name(gpu) -> str:
    """The card's name; without one (no pci.ids on the system), its maker and
    whether it's integrated, «Intel, gráfica integrada»; and with not even
    the maker, which one it is."""
    if gpu.display_name:
        return gpu.display_name
    if gpu.display_only:
        return _("gpu.unnamed.display")
    if brand := maker(gpu.vendor):
        kind = "gpu.unnamed.integrated" if gpu.integrated else "gpu.unnamed.card"
        return _("gpu.unnamed").format(brand=brand, kind=_(kind))
    return _("sensor.dev.gpu").format(n=gpu.index)


def gpu_header_line(gpu, several: bool = False, processor: Optional[str] = None) -> str:
    """A card's header, one line of what sets it apart: «PowerColor · 16 GiB
    GDDR6 · PCIe 4.0 × 16». An integrated GPU's says where it is and what it
    has: «Integrada en el Core i5-10400 · 23 unidades de ejecución · usa la
    RAM del sistema», with `processor` the short name of the one it is in
    when that is known. «Principal» only where there's another card to tell
    it from (`several`). Its driver, Mesa and codename are in its tables."""
    if gpu.integrated:
        parts = [integrated_place(gpu, processor),
                 compute_units(gpu) if gpu.compute_units else None]
        # A processor's GPU has no memory of its own. A chipset's could have
        # had (AMD's RS780 «sideport»), and nothing published tells.
        if gpu.built_in == "cpu":
            parts.append(_("gpu.header.system_ram"))
    else:
        memory = None
        if gpu.memory.total_bytes:
            memory = " ".join(p for p in (size_rounded(gpu.memory.total_bytes),
                                          gpu.memory.kind) if p)
        link = gpu_link(gpu)
        parts = [gpu_card_maker(gpu), memory, link if link != DASH else None]
    if several and gpu.primary:
        parts.append(_("gpu.chip.primary"))
    return " · ".join(p for p in parts if p)


def integrated_place(gpu, processor: Optional[str] = None) -> str:
    """«Integrada en el Core i5-10400», or in the processor or the chipset
    when which one isn't known."""
    if gpu.built_in == "cpu":
        return (_("gpu.header.in").format(processor=processor) if processor
                else _("gpu.header.in.cpu"))
    return _("gpu.header.in.chipset")


def size_rounded(value: Optional[int]) -> str:
    """`size` for a figure said in passing: «6 GiB», not «6.0 GiB», where
    the tenth is a zero."""
    return re.sub(r"\.0(?= )", "", size(value))


def gpu_card_maker(gpu) -> Optional[str]:
    """Who made the card; None for an integrated GPU, whose PCI subsystem
    names the machine's or the board's maker, not a card's."""
    if gpu.built_in is not None:
        return None
    return maker(gpu.subsystem_name)


def codecs_note(gpu, system) -> str:
    """Under the codecs: that NVIDIA's VA-API driver only decodes, or that
    Mesa came without the patented ones. Empty otherwise."""
    if gpu.codecs_decode_only:
        return _("gpu.codec.decode_only.nvdec")
    return patented_codecs(gpu, system)


def patented_codecs(gpu, system) -> str:
    """Under the codecs, that Mesa came without the patented ones; on
    Fedora, with the package that adds them. Empty otherwise."""
    if not gpu.patented_codecs_left_out:
        return ""
    fedora = system is not None and system.fedora_family
    return _("gpu.codec.patents.fedora" if fedora else "gpu.codec.patents")


def monitor_name(monitor: Optional[Edid]) -> str:
    """The model as the sticker on the back would show it."""
    if monitor is None:
        return DASH
    # The brand, not the legal name: «GIGA-BYTE TECHNOLOGY CO., LTD. AORUS
    # FO27Q2» ate up the outputs table's width. And once: many models start
    # with it («LG HDR 4K», «ASUS VA24E»).
    return (with_maker(monitor.manufacturer, monitor.model)
            or maker(monitor.manufacturer) or monitor.manufacturer_id or DASH)


def usb_display_outputs(outputs) -> str:
    """«2 salidas de DisplayLink, por USB · 1 con monitor: ASUS VP228», for
    the GPU that draws them; "" without any."""
    if not outputs:
        return ""
    text = counted("gpu.displays.usb", len(outputs))
    plugged = [d for d in outputs if d.connected]
    if plugged:
        text += " · " + counted("gpu.displays.usb.plugged", len(plugged),
                                monitores=", ".join(monitor_name(d.monitor) for d in plugged))
    return text


def monitor_diagonal(monitor: Optional[Edid]) -> Optional[str]:
    """«26.7"», or «≈ 27"» when the monitor only gives whole centimetres.

    With half a centimetre of error per side the diagonal moves a quarter of
    an inch: one decimal there is a precision the datum doesn't have.
    """
    if monitor is None or not monitor.diagonal_inches:
        return None
    if monitor.size_exact:
        return f'{monitor.diagonal_inches}"'
    return f'≈ {monitor.diagonal_inches:.0f}"'


def monitor_size(monitor: Edid) -> Optional[str]:
    """The diagonal for the monitors table, or that the EDID gives only the
    proportion: «16:9», as some TVs write it where the size goes."""
    if monitor.size_is_ratio:
        ratio = "16:9" if monitor.width_mm * 9 == monitor.height_mm * 16 else "16:10"
        return _("gpu.display.size.ratio").format(ratio=ratio)
    return monitor_diagonal(monitor)


def monitor_summary(monitor: Optional[Edid]) -> str:
    """«26.7" · 590 × 334 mm · week 16 of 2024»."""
    if monitor is None:
        return DASH
    inches = monitor_diagonal(monitor)
    measurement = (f"{monitor.width_mm} × {monitor.height_mm} mm"
              if monitor.width_mm and monitor.height_mm and not monitor.size_is_ratio
              else None)
    parts = [p for p in (inches, measurement, made(monitor.year, monitor.week)) if p]
    return " · ".join(parts) if parts else DASH


def display_resolution(display: Display) -> Optional[str]:
    """The mode it runs at; where that couldn't be asked, the monitor's
    preferred one, named so (and why, `displays_resolution_note`)."""
    if display.resolution:
        return display.resolution
    if display.preferred_resolution:
        return _("gpu.display.preferred.only").format(res=display.preferred_resolution)
    return None


# The drivers whose outputs are set by the kernel: on them, a connected
# output the kernel has disabled shows nothing. NVIDIA's own can drive a
# monitor the kernel lists as disabled.
KERNEL_MODESETTING = frozenset({"amdgpu", "radeon", "i915", "xe", "nouveau"})


def displays_resolution_note(displays, driver: Optional[str] = None) -> Optional[str]:
    """Under the monitors table: a monitor whose preferred mode isn't the one
    it runs at, an output connected and dark, and those whose running mode
    couldn't be asked, whose resolution is the preferred one. None when none."""
    connected = [d for d in displays if d.connected]
    parts = [_("gpu.displays.prefers").format(salida=d.connector, res=d.preferred_resolution)
             for d in connected if d.resolution and d.preferred_resolution
             and d.preferred_resolution != d.resolution]
    unknown = [d for d in connected if not d.resolution and d.preferred_resolution]
    dark = [d.connector for d in unknown if not d.enabled and driver in KERNEL_MODESETTING]
    unasked = [d.connector for d in unknown if d.connector not in dark]
    if dark:
        parts.append(_("gpu.displays.dark").format(outputs=enumeration(dark)))
    if unasked:
        parts.append(_("gpu.displays.preferred.only").format(salidas=enumeration(unasked)))
    return " ".join(parts) or None


def display_refresh(display: Display) -> tuple[str, str]:
    """The Monitors table's refresh: the one in use, as the resolution's
    column shows the mode in use, with what the monitor's EDID declares in
    its tooltip («60 Hz», «admite 49–76 Hz, según su EDID»). Without a mode
    in use, the EDID's, marked as such as the resolution marks its preferred
    one («24–120 Hz (admite)»), so the column never mixes the two unsaid."""
    monitor = display.monitor
    declared = monitor.refresh_summary if monitor else None
    if not display.active_refresh_hz:
        if not declared:
            return DASH, ""
        if monitor.refresh_range:
            return (_("gpu.display.refresh.supports").format(rango=declared),
                    _("gpu.display.refresh.range").format(rango=declared))
        return (_("gpu.display.refresh.preferred").format(hz=declared),
                _("gpu.display.refresh.native").format(hz=declared))
    # A mode's clock gives 239.97 for 240: within 0.05 it is the whole one,
    # and 59.94 keeps what sets it apart from 60.
    hz = display.active_refresh_hz
    in_use = f"{round(hz) if abs(hz - round(hz)) < 0.05 else round(hz, 2):g} Hz"
    if monitor is None or not declared:
        return in_use, ""
    if monitor.refresh_range:
        return in_use, _("gpu.display.refresh.range").format(rango=monitor.refresh_range)
    return in_use, _("gpu.display.refresh.native").format(hz=declared)


def display_mode(display: Display) -> str:
    """The mode in one line, for the terminal and the short report: the
    resolution and the refresh as the Monitors table has them, and with the
    refresh in use, the range its tooltip gives: «2560 × 1440 · 240 Hz
    (admite 48–240 Hz)»."""
    if not display.connected:
        return DASH
    refresh, _tip = display_refresh(display)
    monitor = display.monitor
    # Not a range the refresh in use is out of: a 500 Hz monitor's EDID may
    # stop at 255.
    if (display.active_refresh_hz and monitor and monitor.refresh_range
            and (monitor.refresh_min_hz or 0) <= round(display.active_refresh_hz)
            <= monitor.refresh_max_hz):
        refresh = _("gpu.display.refresh.both").format(hz=refresh, rango=monitor.refresh_range)
    resolution = display.resolution
    if resolution and display.preferred_resolution \
            and display.preferred_resolution != resolution:
        resolution += f' ({_("gpu.display.preferred").format(res=display.preferred_resolution)})'
    elif not resolution and display.preferred_resolution:
        resolution = _("gpu.display.preferred.only").format(res=display.preferred_resolution)
    parts = [p for p in (resolution, refresh) if p and p != DASH]
    return " · ".join(parts) if parts else DASH


def display_summary(display: Display) -> str:
    """A video output whose monitor says nothing of itself: the mode it runs
    at, as one with its EDID, or only that something is plugged in.

    On purpose it doesn't say whether the display is on. The kernel
    publishes an `enabled` and a `dpms` that seem to, but under Wayland the
    compositor takes over the modeset and sysfs says «disabled» and «Off» of
    displays working right in front of you. A datum that lies on the most
    common desktop isn't shown.
    """
    if not display.connected:
        return _("display.unplugged")
    mode = display_mode(display)
    return mode if mode != DASH else _("display.connected")


def gpu_api_summary(api: GpuApi) -> str:
    """«1.4.354 · Mesa 26.2.1 · 64 compute units»."""
    parts = [api.version or DASH]
    if api.driver:
        parts.append(api.driver)
    if api.extra:
        parts.append(api.extra)
    return " · ".join(parts)


# A field the anonymized photo would still change, by its top field and its
# last name, as the kind of data it is (`annex.what.*`).
_ANNEX_FIELDS = {
    ("gpus", "unique_id"): "gpu_id", ("gpus", "serial"): "monitor_serial",
    ("disks", "serial"): "disk_serial", ("disks", "mountpoint"): "mount",
    ("batteries", "serial"): "battery_serial", ("system", "hostname"): "machine_name",
    ("network", "name"): "interface", ("network", "mac"): "mac", ("network", "ipv4"): "ip",
    ("network", "ipv6"): "ipv6", ("network", "gateway"): "router",
    ("usb_devices", ""): "usb", ("sound_cards", ""): "sound", ("cameras", ""): "camera",
    ("bluetooth", ""): "bluetooth", ("sensors", ""): "text", ("notes", ""): "text",
}


ANNEX_WHAT = {
    "email": "annex.what.email",
    "serial": "annex.what.serial",
    "disk_serial": "annex.what.disk_serial",
    "monitor_serial": "annex.what.monitor_serial",
    # The serial a monitor's EDID writes as text, beside its four bytes.
    "monitor_serial_number": "annex.what.monitor_serial",
    "memory_serial": "annex.what.memory_serial",
    "battery_serial": "annex.what.battery_serial",
    "mac": "annex.what.mac",
    "usb": "annex.what.usb",
    "sound": "annex.what.sound",
    "camera": "annex.what.camera",
    "bluetooth": "annex.what.bluetooth",
    "router": "annex.what.router",
    "ip": "annex.what.ip",
    "ipv6": "annex.what.ipv6",
    "gpu_id": "annex.what.gpu_id",
    "interface": "annex.what.interface",
    "machine": "annex.what.machine",
    "machine_name": "annex.what.machine_name",
    "mount": "annex.what.mount",
    "text": "annex.what.text",
    "free_text": "annex.what.free_text",
}


def annex_what(kind: str) -> str:
    """What kind of data held back the annex, in words («una dirección IP»)."""
    return _(ANNEX_WHAT.get(kind, ANNEX_WHAT["machine"]))


def annex_refusal(fields: list[str], files: Optional[dict] = None) -> str:
    """Why the annex was not written: what was still to cover and which of
    the dump's files held it, never its value."""
    kinds = []
    for field in fields:
        top = re.split(r"[.\[]", field, maxsplit=1)[0]
        leaf = field.rsplit(".", 1)[-1] if "." in field else ""
        kind = _ANNEX_FIELDS.get((top, leaf)) or _ANNEX_FIELDS.get((top, ""), "machine")
        if kind not in kinds:
            kinds.append(kind)
    text = _("report.annex.refused").format(
        que=", ".join(annex_what(c) for c in kinds), campos=", ".join(fields[:5]))
    where = list(dict.fromkeys(str(path) for field in fields[:5]
                               for path in (files or {}).get(field, ())))
    if where:
        text += " " + _("report.annex.refused.where").format(archivos=", ".join(where[:5]))
    return text


def annex_removed(removed: list[dict]) -> Optional[str]:
    """What was taken out of the annex, a file or one of `grabado.json`'s
    answers, and what each held, or None."""
    if not removed:
        return None
    items = "; ".join(_("report.annex.removed.item").format(
        que=annex_what(str(q.get("dato", ""))), ruta=q.get("ruta", "")) for q in removed[:10])
    key = "report.annex.removed.one" if len(removed) == 1 else "report.annex.removed"
    return _(key).format(n=len(removed), lista=items)


def annex_cut(files: list[dict]) -> Optional[str]:
    """Which files the annex doesn't hold whole for their size, and how much
    of each it does, or None."""
    if not files:
        return None
    parts = []
    for file in files[:10]:
        kept = file.get("van")
        parts.append(_("report.annex.cut.first" if kept else "report.annex.cut.none").format(
            path=file.get("ruta", ""), size=size(kept)))
    return _("report.annex.cut").format(files="; ".join(parts))


def turbo(clocks: Clocks) -> str:
    """«activado», «desactivado», or «no tiene» for a part without one."""
    if clocks.turbo_supported is False:
        return _("cpu.turbo.none")
    if clocks.turbo_enabled is None:
        return DASH
    return _("board.on") if clocks.turbo_enabled else _("board.off")


def silicon_ceiling(cpu_type, fastest: bool = True) -> tuple[str, str]:
    """The «Maximum (silicon)» row and its tooltip. AMD's sheet gives the
    processor's boost, its fastest cores': on a hybrid, only the type with
    the highest ceiling (`fastest`) has it, and the others their own.

    An AMD's ceiling is worked out from the firmware's CPPC figures, by the
    kernel with amd-pstate (`amd_pstate_max_freq`) and by Silux otherwise,
    and it comes out 1 to 2 % above the boost AMD gives. With the model on
    amd.com, the row shows AMD's and the tooltip the worked-out one.
    Without CPPC nothing publishes it, and the row is AMD's, said so.
    Elsewhere, the ceiling as it is read, with no tooltip.
    """
    clocks = cpu_type.clocks
    sheet = sheet_boost_hz(cpu_type) if fastest else None
    if sheet is None:
        return clock_and_multiplier(clocks.max_turbo_hz, clocks.max_turbo_multiplier), ""
    row = _("cpu.clock.maxsilicon.sheet").format(clock=hz(sheet))
    if not clocks.max_turbo_hz:
        return row, _("cpu.tip.maxsilicon.sheetonly")
    tip = ("cpu.tip.maxsilicon.kernel" if (clocks.driver or "").startswith("amd-pstate")
           else "cpu.tip.maxsilicon.cppc")
    return row, _(tip).format(clock=hz(clocks.max_turbo_hz))


def silicon_hz(cpu_type, fastest: bool = True) -> Optional[int]:
    """The silicon's ceiling wherever a sentence or a range names it: AMD's
    where amd.com gives it, as in the row (`silicon_ceiling`), or the one
    read. None where none is read.

    amd-pstate works its own out from CPPC with a fixed 166 on the Zen 3 and
    earlier with preferred cores (`amd_get_boost_ratio_numerator`,
    arch/x86/kernel/acpi/cppc.c, Linux 7.0), and a firmware on another scale
    puts it far off: 3.41 GHz for a Ryzen 7 5700X3D that AMD gives 4.10.
    """
    own = cpu_type.clocks.max_turbo_hz
    if not own:
        return None
    return (sheet_boost_hz(cpu_type) if fastest else None) or own


def highest_clock_hz(cpu_type, fastest: bool = True) -> Optional[int]:
    """The top of the range under the clock: the silicon's ceiling, or the
    kernel's where it lets it go past it."""
    return max(filter(None, (cpu_type.clocks.max_hz, silicon_hz(cpu_type, fastest))),
               default=None)


def has_top_ceiling(cpu_types, cpu_type) -> bool:
    """Whether `cpu_type` has the processor's highest ceiling, the one
    AMD's sheet gives: on a hybrid, a Zen 5c's is lower and keeps its own.
    The window's Clocks and the terminal's both ask here."""
    ceilings = [t.clocks.max_turbo_hz or t.clocks.max_hz or 0 for t in cpu_types]
    own = cpu_type.clocks.max_turbo_hz or cpu_type.clocks.max_hz or 0
    return own >= max(ceilings, default=0)


def sheet_boost_hz(cpu_type) -> Optional[int]:
    """An AMD's boost as amd.com gives it for its exact model, if it does."""
    from . import db

    if "AMD" not in (cpu_type.vendor or ""):
        return None
    row = db.amd_model(cpu_type.brand or "")
    return row["boost_mhz"] * 1_000_000 if row and row.get("boost_mhz") else None


def turbo_deduction(clocks: Clocks, brand: Optional[str],
                    reached_hz: Optional[float]) -> Optional[str]:
    """Why turbo is on, when no driver has a switch to read and the clock
    says it: a part with turbo whose thread reached `reached_hz`, above the
    base AMD's specifications give it (amd.com, `db.amd_model`). Only turbo
    goes there. None when it is read, or nothing can be deduced.

    The margin keeps out a base measured a little high: APERF/MPERF over a
    short interval wanders by about 1 %.
    """
    from . import db

    if clocks.turbo_enabled is not None or not clocks.turbo_supported or clocks.driver:
        return None
    row = db.amd_model(brand or "")
    base_hz = row["base_mhz"] * 1_000_000 if row and row.get("base_mhz") else None
    if not base_hz or not reached_hz or reached_hz <= base_hz * 1.02:
        return None
    return _("cpu.tip.turbo.deduced").format(clock=hz(reached_hz), base=hz(base_hz))


def base_clock(clocks: Clocks) -> str:
    """The base with its multiplier, and where it was set in the BIOS, the
    maker's: «4.20 GHz × 42.0 · fijada en la BIOS (de fábrica, 3.80 GHz)»."""
    base = clock_and_multiplier(clocks.base_hz, clocks.base_multiplier)
    if clocks.base_hz and clocks.factory_base_hz:
        return _("cpu.clock.base.set").format(base=base, factory=hz(clocks.factory_base_hz))
    if clocks.base_hz and clocks.base_from in BASE_SOURCES:
        return _(BASE_SOURCES[clocks.base_from]).format(base=base)
    return base


# Where a base came from, when the screen says it (`Clocks.base_from`).
BASE_SOURCES = {"cppc": "cpu.clock.base.cppc"}


def configured_base(clocks: Clocks) -> Optional[str]:
    """The base the configured TDP gives, when it isn't the specification's."""
    now = clocks.base_configured_hz
    if clocks.base_hz and now and abs(now - clocks.base_hz) >= 50_000_000:
        return hz(now)
    return None


def without_frequency_driver(clocks: Clocks) -> Optional[str]:
    """What a machine without cpufreq has not, and where its frequency
    comes from; None with a driver."""
    if clocks.current_from == "cpuinfo":
        return _("cpu.clocks.nodriver.cpuinfo")
    if clocks.current_from == "msr":
        return _("cpu.clocks.nodriver.msr")
    return None


def without_energy_preference(clocks: Clocks) -> bool:
    """A frequency driver that offers no energy preference (EPP).

    intel_pstate offers it in active mode with HWP and amd-pstate in active
    mode; in passive mode, or with acpi-cpufreq, the file doesn't exist.
    """
    return bool(clocks.driver) and not clocks.energy_preference


def clocks_footnote(clocks: Clocks, midr: Optional[int] = None) -> Optional[str]:
    """What the Clocks card hides and why: no frequency driver, no turbo,
    no energy preference. Not the last one of a processor with a `midr`: the
    drivers that give it are x86's, and none of its own does."""
    parts = [p for p in (
        without_frequency_driver(clocks),
        _("cpu.clocks.noturbo") if clocks.turbo_supported is False else None,
        _("cpu.clocks.noepp").format(driver=clocks.driver)
        if midr is None and without_energy_preference(clocks) else None) if p]
    return " ".join(parts) or None


def turbo_note(clocks: Clocks, silicon: Optional[int] = None) -> Optional[str]:
    """A short sentence when the real ceiling falls short of the silicon's:
    `silicon`, the one its row gives (`silicon_hz`), or the one read."""
    if clocks.turbo_enabled is False and clocks.max_turbo_hz:
        return _("clock.turbo.off").format(max=hz(silicon or clocks.max_turbo_hz))
    if clocks.turbo_headroom_hz:
        # Without turbo, the silicon's ceiling is its base (`turbo_headroom_hz`).
        top = silicon or clocks.max_turbo_hz or clocks.base_hz
        if top > clocks.max_hz:
            return _("clock.turbo.capped").format(actual=hz(clocks.max_hz), max=hz(top))
    return None


def favoured_note(clocks: Clocks) -> Optional[str]:
    """Which CPUs reach the type's ceiling, when not all of them do: a fact
    of the part, not a warning."""
    if clocks.favoured_cpus and clocks.others_max_hz:
        return _("clock.max.favoured").format(
            cpus=_cpu_range(clocks.favoured_cpus), max=hz(clocks.max_hz),
            others=hz(clocks.others_max_hz))
    return None


def kernel_ceiling(clocks: Clocks, translate_key=None) -> str:
    """«4.90 GHz», or with favoured cores «5.00 GHz en las CPU 2, 3 y 4.90
    GHz en las demás». `translate_key`, as in `core_type_label`."""
    tr = translate_key or _
    if clocks.favoured_cpus and clocks.others_max_hz:
        return tr("clock.max.split").format(
            max=hz(clocks.max_hz), cpus=_cpu_range(clocks.favoured_cpus),
            others=hz(clocks.others_max_hz))
    return hz(clocks.max_hz)


def _cpu_range(cpus: tuple[int, ...]) -> str:
    """«0-7» instead of «0, 1, 2, 3, 4, 5, 6, 7» when they're consecutive."""
    if not cpus:
        return ""
    if len(cpus) > 2 and list(cpus) == list(range(cpus[0], cpus[-1] + 1)):
        return f"{cpus[0]}-{cpus[-1]}"
    return ", ".join(str(c) for c in cpus)


def asymmetric_l3(cpu_type) -> Optional[str]:
    """When L3 isn't the same across the processor, what each part gets.

    As in a two-chiplet Ryzen with V-Cache on one only: half its cores have
    96 MB and the other half 32. Not a spec-sheet detail: it's the part's
    reason to exist, and which chiplet the scheduler picks decides whether a
    game performs like the expensive model or the cheap one.

    It describes what's read: the asymmetry is a sysfs fact, and it is called
    V-Cache only where `model.stacked_l3` says the larger one is.
    """
    l3 = [c for c in cpu_type.caches if c.level == 3]
    if len({c.size_bytes for c in l3}) < 2:
        return None

    parts = []
    for cache in sorted(l3, key=lambda c: -c.size_bytes):
        cpus = cache.instance_cpus[0] if cache.instance_cpus else ()
        where = _cpu_range(cpus)
        parts.append(
            _("cache.l3.part").format(tam=size(cache.size_bytes), donde=where)
            if where else _("cache.l3.partsome").format(tam=size(cache.size_bytes)))
    sentence = _("cache.l3.uneven").format(reparto=_("core.join").join(parts))
    if stacked_l3(cpu_type):
        sentence += _("cache.l3.vcache")
    return sentence


def vcache(cpu_type) -> Optional[str]:
    """«3D V-Cache · 96 MiB de L3» when the part has it (`model.stacked_l3`):
    read from its L3, not its name, which an EPYC with it doesn't spell
    «X3D»."""
    if not (stacked := stacked_l3(cpu_type)):
        return None
    return _("cache.vcache.size").format(tam=size(max(c.size_bytes for c in stacked)))


def vcache_field(cpu_type) -> Optional[str]:
    """The CPU page's «3D V-Cache» row, «sí, 96 MiB de L3», only on a part
    that has it: a «no» on every other AMD said nothing anyone looks for."""
    if not (stacked := stacked_l3(cpu_type)):
        return None
    return _("cpu.vcache.yes").format(tam=size(max(c.size_bytes for c in stacked)))


def core_quality_by_type(logical) -> dict[str, list[tuple[int, int, float]]]:
    """By core type, the physical cores sorted best to worst.

    Each row is `(core_id, raw grade, fraction of its type's best)`. The
    fraction is the only thing comparable between machines: the raw grade
    is this part's CPPC performance scale and means something else on
    another.

    Split by type because on an Intel hybrid comparing a P core with an E
    core says nothing about silicon quality: an E core with half the grade
    didn't «come out worse from the wafer», it's another core with another
    purpose and size, and the platform grades it lower by design.

    And grouped by physical core because a core's two threads share silicon
    and necessarily carry the same grade; showing it twice would suggest
    they were measured separately.
    """
    by_type: dict[str, dict[int, int]] = {}
    for cpu in logical:
        if not cpu.quality:
            continue
        cores = by_type.setdefault(cpu.type_key, {})
        cores.setdefault(cpu.core_id, cpu.quality)

    result = {}
    for key, cores in by_type.items():
        # A type whose cores all carry the same grade wasn't measured: the
        # firmware filled the field with the family's constant.
        if len(set(cores.values())) < 2:
            continue
        best = max(cores.values())
        result[key] = sorted(
            ((core, note, note / best) for core, note in cores.items()),
            key=lambda row: (-row[1], row[0]),
        )
    return result


def core_quality(logical) -> list[tuple[int, int, float]]:
    """Like `core_quality_by_type`, flattened, for a single-type CPU."""
    by_type = core_quality_by_type(logical)
    if len(by_type) != 1:
        return []
    return next(iter(by_type.values()))


def best_core_ids(logical, count: int = 2) -> set[int]:
    """The physical cores that get a star: each type's best.

    Each type separately, because the best P core and the best E core are
    two answers to the same question asked of different parts.
    """
    head: set[int] = set()
    for order in core_quality_by_type(logical).values():
        best = order[0][1]
        # Those tied with the best all go: many parts have two, and keeping
        # one by the loop's order would be making up a tiebreak.
        equal = [core for core, note, _fraction in order if note == best]
        head.update(equal[:count])
    return head


def best_cores(logical, count: int = 2) -> str:
    """«Core 1 and core 3», the ones the firmware marks as the best."""
    head = sorted(best_core_ids(logical, count))
    if not head:
        return DASH
    threads = {core: [c.index for c in logical if c.core_id == core] for core in head}
    if all(len(cpus) == 1 for cpus in threads.values()):
        # Without SMT a core is its one CPU, the name the rest of the page
        # uses: the kernel's `core_id` (28, 44 on a 285K) is shown nowhere.
        names = [thread_name(cpus[0]) for cpus in sorted(threads.values())]
        return ", ".join(names[:-1]) + _("core.join") + names[-1] if len(names) > 1 else names[0]
    names = [_("core.name").format(n=core) for core in head]
    if len(names) == 1:
        return names[0].capitalize()
    return (", ".join(names[:-1]) + _("core.join") + names[-1]).capitalize()


def starred_cpus(logical) -> str:
    """The logical CPUs that get a star, so the count adds up.

    With SMT each good core marks its two threads, so four stars show while
    the sentence names two cores. Both are true and don't look it: whoever
    looks counts four and reads two.
    """
    order = core_quality(logical)
    if not order:
        return ""
    best = order[0][1]
    head = {core for core, note, _fraction in order if note == best}
    indexes = sorted(c.index for c in logical if c.core_id in head)
    if len(indexes) <= len(head):        # without SMT there's nothing to clarify
        return ""
    names = [thread_name(i) for i in indexes]
    return ", ".join(names[:-1]) + _("core.join") + names[-1]


def core_quality_spread(logical) -> Optional[str]:
    """How far it is from the best core to the worst within its own type.

    On a hybrid it's said of the type with the widest spread, where the
    difference matters; comparing across types would give a large figure
    with no meaning. See `core_quality_by_type`.
    """
    by_type = core_quality_by_type(logical)
    if not by_type:
        return None
    order = min(by_type.values(), key=lambda rows: rows[-1][2])
    worst = order[-1]
    key = "core.spread.type" if len(by_type) > 1 else "core.spread"
    return _(key).format(n=worst[0], pct=f"{worst[2] * 100:.0f}")




def lost_packets(n: int) -> str:
    """«1 packet discarded», «12 682 packets discarded»."""
    return _("net.lost.one") if n == 1 else _("net.lost").format(n=thousands(n))


def firmware_type(board, translate=_) -> Optional[str]:
    """«UEFI (64 bits)», «UEFI» or «BIOS heredada»."""
    if board.firmware_uefi is None:
        return None
    if not board.firmware_uefi:
        return translate("board.firmware.legacy")
    if board.firmware_bits:
        return translate("board.firmware.uefi.bits").format(bits=board.firmware_bits)
    return "UEFI"


_TPM_UNUSED = {"unused": "board.tpm.unused", "disabled": "board.tpm.disabled"}
_TPM_TIPS = {"unused": "board.tpm.unused.tip", "disabled": "board.tpm.disabled.tip"}


def tpm(board, translate=None) -> str:
    """«TPM 2.0», one there that the system doesn't use, or «not detected»."""
    return board.tpm_version or (translate or _)(
        _TPM_UNUSED.get(board.tpm_unused or "", "board.notdetected"))


def tpm_tip(board) -> str:
    """What is known of a TPM that isn't in use, and that «not detected» isn't
    that there is none; nothing of one that is used, not even where an old
    kernel offers it without its version."""
    if board.tpm_version or board.tpm_offered:
        return ""
    return _(_TPM_TIPS.get(board.tpm_unused or "", "board.tpm.none.tip"))


def supply_line(supply) -> str:
    """Whether the board has run short of voltage, in a sentence."""
    return _("supply.low" if supply.low else "supply.seen" if supply.seen else "supply.ok")


# A device tree writes every name in lower case. Broadcom's, Rockchip's and
# Amlogic's are written in capitals, as the kernel does in the same bindings
# («BCM2837», «RK3588S», «S905X»: Documentation/devicetree/bindings/
# arm/bcm/bcm2835.yaml, arm/rockchip.yaml and arm/amlogic.yaml, Linux 7.4),
# and so are Qualcomm's for laptops («X1E80100»: drivers/soc/qcom/socinfo.c).
_SOC_IN_CAPITALS = re.compile(
    r"brcm,bcm\d+|rockchip,rk\d+s?|amlogic,[as]\d{3}[a-z]?\d?|qcom,x\d[ep]\d+")


def soc(board) -> Optional[str]:
    """«Broadcom BCM2837»: the board's SoC, its model as the device tree
    writes it; in capitals where its maker's names are letters and a number
    (`_SOC_IN_CAPITALS`)."""
    if board is None or not board.soc:
        return None
    model = board.soc.partition(",")[2]
    if _SOC_IN_CAPITALS.fullmatch(board.soc):
        model = model.upper()
    return " ".join(p for p in (maker(board.soc_vendor), model) if p)


def without_chipset(board) -> bool:
    """Whether the board is one with no bridge to look a chipset up by: a
    device tree describes it and PCI shows none. A SoC does its work, and
    «the PCI database doesn't know it» isn't true."""
    return bool(board.device_tree) and not (
        board.chipset or board.chipset_full or board.host_bridge)


def board_chipset(board) -> str:
    """«Intel 500 Series (in the processor's package)» when it is there."""
    if not board.chipset:
        return DASH
    if board.chipset_on_package:
        return f"{board.chipset} ({_('board.chipset.onpackage')})"
    return board.chipset


def packets(interface, received: bool) -> str:
    """«31 074 paquetes», or that they don't add up when the driver's count
    can't be the wire's."""
    fit = interface.received_packets_fit if received else interface.sent_packets_fit
    if not fit:
        return _("net.packets.misfit")
    count = interface.traffic.rx_packets if received else interface.traffic.tx_packets
    return counted("net.packets2", count, n=thousands(count))


def packets_misfit(interface) -> Optional[str]:
    """Why an interface's packets aren't shown, with its numbers; None when
    they add up."""
    from .model import FRAME_OVERHEAD
    traffic = interface.traffic
    sizes = [size / max(count, 1) for size, count, fit in (
        (traffic.rx_bytes, traffic.rx_packets, interface.received_packets_fit),
        (traffic.tx_bytes, traffic.tx_packets, interface.sent_packets_fit)) if not fit]
    if not sizes:
        return None
    key = "net.packets.misfit.why" if interface.driver else "net.packets.misfit.why.nodriver"
    return _(key).format(driver=interface.driver, media=decimal_size(max(sizes)),
                         mtu=interface.mtu, maximo=interface.mtu + FRAME_OVERHEAD)


def packet_problems(traffic, received: bool) -> str:
    """«2506 paquetes descartados» receiving, or sending, with the damaged
    ones apart: a discard is the kernel's choice, an error is a fault."""
    dropped = traffic.rx_dropped if received else traffic.tx_dropped
    errors = traffic.rx_errors if received else traffic.tx_errors
    parts = [lost_packets(dropped)] if dropped else []
    if errors:
        parts.append(_("net.errors").format(n=thousands(errors)))
    return " · ".join(parts) or _("net.nolost")


def cpu_short_name(brand: Optional[str]) -> str:
    """The processor's name without the chaff: «Ryzen 7 5800X3D».

    The brand string comes with tails that don't tell one model from another
    («8-Core Processor», «(R)», «@ 2.90GHz») and in a headline take two
    lines to say nothing: cores and frequency are already next to it, with
    their own label.
    """
    if not brand:
        return DASH
    clean = short_brand(brand)
    return brand if clean == short_brand(None) else clean


def many_processors(name: str, count: int) -> str:
    """«2 × Intel Xeon E5-2640»; the name alone, of one."""
    return f"{count} × {name}" if count > 1 else name


def tested_processor(brand: Optional[str], count: int) -> str:
    """A result's processor in the comparison: how many of it, or each one's
    name where its brand has several."""
    names = (brand or "").split(UNLIKE_PROCESSORS)
    if len(names) > 1:
        return UNLIKE_PROCESSORS.join(map(cpu_short_name, names))
    return many_processors(cpu_short_name(brand), count)


def processors_name(cpu) -> str:
    """What the machine has, by its short name: «2 × Intel Xeon E5-2640», and
    each one's where they aren't alike."""
    if not cpu.types:
        return DASH
    if cpu.processors > 1 and cpu.brands:
        return UNLIKE_PROCESSORS.join(map(cpu_short_name, cpu.brands))
    return many_processors(cpu_short_name(cpu.types[0].brand), cpu.processors)


# A connector's reference on the board's plans, «J10», «J98» or «J6B2»: it is
# in no manual, and names no slot to whoever looks at the board.
_BOARD_REFERENCE = re.compile(r"(?<![\w-])J\d[0-9A-Z]{0,3}(?![\w-])")


def pci_slot_name(raw: Optional[str]) -> str:
    """A slot's name from the firmware's table, «M.2 WLAN slot» for «J98;M.2
    WLAN slot;»: some firmware separates its parts with semicolons, and gives
    the board's own reference too, which isn't shown. Empty if that is all."""
    names = []
    for part in map(str.strip, (raw or "").split(";")):
        name = _BOARD_REFERENCE.sub("", part)
        if name != part:
            # What joined the reference to the rest goes with it, and what is
            # left when it was all there was to say.
            name = " ".join(re.sub(r"\(\s*\)|\[\s*\]", " ", name).split()).strip(" :-/,&")
            if name.lower() == "slot":
                continue
        names.append(name)
    return " · ".join(name for name in names if name)


# What a file name drops from the processor's short name: the maker, the
# generation in front of Intel's and the integrated graphics after AMD's.
_NOT_IN_A_FILE_NAME = re.compile(r"\b(?:AMD|Intel|\d+th\s+Gen)\b|\s+w/\s.*$", re.IGNORECASE)


def report_file_name(brand: Optional[str], day) -> str:
    """«informe-silux-2026-11-28-ryzen-ai-9-hx-370.md»: the day and the
    processor."""
    return "-".join(p for p in (_("app.report.file"), day.isoformat(), model_in_a_file_name(brand))
                    if p) + ".md"


def model_in_a_file_name(brand: Optional[str]) -> str:
    """The processor's model in lower case letters, digits and hyphens only:
    «ryzen-ai-9-hx-370». Empty without one."""
    import unicodedata

    model = _NOT_IN_A_FILE_NAME.sub(" ", cpu_short_name(brand)) if brand else ""
    model = unicodedata.normalize("NFKD", model).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", model).strip("-")


def monitor_color(edid) -> str:
    """What the monitor declares in its extensions: HDR and colour spaces.

    From the CTA-861 blocks, where the modern things live. The EDID's base
    block dates from 1994 and has no room for any of this: without the
    extensions, a panel with HDR10 and BT.2020 is described like one from
    twenty years ago.
    """
    pieces = list(edid.hdr)
    # Of the colour spaces only the widest: showing all six a monitor
    # declares fills the cell without saying much more than the largest.
    for wide in ("BT.2020 RGB", "BT.2020 YCC", "opRGB", "xvYCC709"):
        if wide in edid.color_spaces:
            pieces.append(wide)
            break
    return " · ".join(pieces) if pieces else DASH


# How each package manager is called beside its count.
PACKAGE_MANAGERS = {"pacman": "pacman", "dpkg": "dpkg", "rpm": "RPM", "flatpak": "Flatpak",
                    "snap": "Snap"}


def packages(counts) -> Optional[str]:
    """«1838 (pacman) · 11 (Flatpak)»; None with none counted."""
    if not counts:
        return None
    return " · ".join(f"{thousands(n)} ({PACKAGE_MANAGERS.get(m, m)})" for m, n in counts)


# A release candidate's number, wherever its distribution writes it: Arch and
# the kernel's own «7.4.0-rc7», Fedora «7.4.0-0.rc7.53.fc46», Ubuntu's mainline
# builds «7.4.0-070400rc7-generic». Never after a letter: «-arc770» is a name
# someone gave their kernel. Debian leaves it out of the release («7.4-amd64»)
# and gives its package's version in the build: «Debian 7.4~rc6-1~exp1».
_CANDIDATE = re.compile(r"(?<![A-Za-z])rc(\d+)")
_DEBIAN_CANDIDATE = re.compile(r"\bDebian \d[\d.]*~rc(\d+)")


def kernel_version(release: str, build: Optional[str] = None) -> Optional[str]:
    """A kernel's version without what its distribution adds, «7.4.0», and
    «7.4.0-rc5» for a release candidate: «7.4.0» alone is a release the
    machine doesn't run. None with no version in it."""
    version = re.search(r"\d+\.\d+(?:\.\d+)?", release)
    if version is None:
        return None
    candidate = (_CANDIDATE.search(release, version.end())
                 or _DEBIAN_CANDIDATE.search(build or ""))
    return version.group(0) + (f"-rc{candidate.group(1)}" if candidate else "")


def system_header_line(system) -> str:
    """System's header, one line: «Linux 7.3.9 · KDE Plasma · encendido
    15 h 06 min». The kernel's whole release, the session, the machine's
    name and the desktop's version are in the page's cards."""
    kernel = None
    if system.kernel:
        version = kernel_version(system.kernel, system.kernel_build)
        kernel = f"Linux {version}" if version else system.kernel
    # As the Desktop row names it (`desktop`): «KDE Plasma» only where
    # Plasma's version was read.
    desktop_name = ("KDE Plasma" if system.desktop == "KDE" and system.desktop_version
                    else system.desktop) or None
    up = (_("sys.header.uptime").format(tiempo=uptime(system.uptime_seconds))
          if system.uptime_seconds else None)
    return " · ".join(p for p in (kernel, desktop_name, up) if p)


def no_gpu_why(notes) -> str:
    """Why no graphics card was found when that doesn't mean there is none:
    the notes on «gpus» that say it can't be seen (no DRM in sysfs) or may
    not be loaded (a device tree's). "" when the machine has none to show."""
    for note in notes:
        if note.path == "gpus" and note.need is not Need.HARDWARE:
            return " ".join(part for part in (note.message, note.hint) if part)
    return ""


# How each container `silux.container` names is written: its project's
# own spelling. The JSON keeps the raw name.
CONTAINER_NAMES = {"docker": "Docker", "podman": "Podman", "toolbx": "Toolbx",
                   "distrobox": "Distrobox", "lxc": "LXC", "lxc-libvirt": "LXC (libvirt)",
                   "systemd-nspawn": "systemd-nspawn", "flatpak": "Flatpak",
                   "openvz": "OpenVZ", "rkt": "rkt", "proot": "PRoot", "pouch": "Pouch"}


def container_name(kind: str, translate=_) -> str:
    """The container Silux runs in, as its project writes it: «Docker»,
    «Toolbx»…; one nothing names, «yes, an unidentified container»."""
    if kind == "container-other":
        return translate("report.head.container.unknown")
    return CONTAINER_NAMES.get(kind, kind)


def desktop(name: Optional[str], version: Optional[str]) -> Optional[str]:
    """«KDE Plasma 6.8.3»: the version is Plasma's, not KDE's."""
    if not name:
        return None
    if not version:
        return name
    return f"{'KDE Plasma' if name == 'KDE' else name} {version}"


ACCESS_CONTROL = {"selinux": "SELinux", "apparmor": "AppArmor", "smack": "Smack",
                  "tomoyo": "TOMOYO"}


def access_control(value) -> Optional[str]:
    """«SELinux, aplicando sus reglas», «AppArmor» or «ninguno»."""
    if value is None:
        return None
    name, mode = value
    if not name:
        return _("sys.access.none")
    shown = ACCESS_CONTROL.get(name, name)
    if mode in ("enforcing", "permissive"):
        return _(f"sys.access.{mode}").format(name=shown)
    return shown


# What takes note of a program that crashed, an instance for each: systemd's
# (systemd-coredump(8), systemd 259) and KDE's, started by it
# (`WantedBy=systemd-coredump@.service` in drkonqi's own unit, Plasma 6). KDE's
# fails when it finds nothing to tell in five minutes: no service of the
# machine is wrong, an application closed badly.
_CRASH_HANDLERS = ("systemd-coredump@", "drkonqi-coredump-processor@")


def failed_services(units) -> Optional[tuple[str, ...]]:
    """The failed units that are a service of the machine's; None when it
    couldn't be asked. The snapshot, and so the JSON, has them all."""
    return None if units is None else tuple(
        unit for unit in units if not unit.startswith(_CRASH_HANDLERS))


# What only makes the boot wait until there is a network, and carries none:
# NetworkManager-wait-online.service(8), systemd-networkd-wait-online.service(8),
# whose template waits for one interface.
_WAITS_FOR_THE_NETWORK = re.compile(
    r"(?:NetworkManager-wait-online|systemd-networkd-wait-online(?:@.*)?)\.service")


def worth_a_warning(units, network) -> Optional[tuple[str, ...]]:
    """Of the failed services, those Home warns of: not one that waited for
    the network as the machine started, once there is a network."""
    services = failed_services(units)
    if services is None or not any(i.active and i.default_route for i in network):
        return services
    return tuple(unit for unit in services if not _WAITS_FOR_THE_NETWORK.fullmatch(unit))


# What of a service's name fits on Home in the narrowest window.
LONGEST_UNIT = 40


def unit_in_brief(name: str) -> str:
    """A service's name cut by the middle where it's long: one that unlocks a
    disk has its whole UUID, 83 letters with no space to break the line at."""
    if len(name) <= LONGEST_UNIT:
        return name
    ending = LONGEST_UNIT // 2
    return f"{name[:LONGEST_UNIT - ending - 1]}…{name[-ending:]}"


def failed_units(units, network=()) -> Optional[str]:
    """The failed services, each name once and how many share it: covered, a
    template's instances have all the same («getty@….service»). One that
    waits for the network says so, and whether there is one now."""
    warned = worth_a_warning(units, network)
    units = failed_services(units)
    if units is None:
        return None
    if not units:
        return _("sys.failed.none")
    counts: dict[str, int] = {}
    for unit in units:
        counts[unit] = counts.get(unit, 0) + 1

    def said(name: str, times: int) -> str:
        text = name if times == 1 else _("sys.failed.repeated").format(name=name, n=times)
        if not _WAITS_FOR_THE_NETWORK.fullmatch(name):
            return text
        return f'{text} ({_("sys.failed.waits" if name in warned else "sys.failed.waits.connected")})'

    return ", ".join(said(name, times) for name, times in counts.items())


# The kernel's errors listed, on the page and in the terminal, the most
# repeated first.
KERNEL_ERRORS_SHOWN = 12


def kernel_errors(groups, readable: Optional[bool] = None,
                  cpu_vendor_id: Optional[str] = None) -> Optional[str]:
    """«20, de 8 tipos», or «ninguno»; that it couldn't be read, when the
    system's journal isn't this user's to read. The messages that aren't a
    fault are counted apart: «ninguno · 2 mensajes sin importancia»."""
    if readable is False:
        return _("sys.kerr.unreadable")
    if groups is None:
        return None
    errors, harmless = harmless_errors.split(groups, cpu_vendor_id)
    total = sum(times for _text, times in errors)
    if not errors:
        said = _("sys.kerr.none")
    elif total == len(errors):
        said = counted("sys.kerr.count", total)
    else:
        said = counted("sys.kerr.kinds", len(errors), n=thousands(total), kinds=len(errors))
    if harmless:
        apart = sum(times for _text, times, _why in harmless)
        said += " · " + counted("sys.kerr.harmless", apart, n=thousands(apart))
    return said


def kernel_message(text: str, times: int) -> str:
    """A kernel's message and, repeated, how many times: «… × 3»."""
    return text if times == 1 else f"{text} × {thousands(times)}"


def harmless_reason(reason: str) -> str:
    """Why a kernel's message isn't a fault, in a sentence, from its key in
    `harmless_errors`."""
    return {"tdx": _("sys.kerr.why.tdx"), "sgx": _("sys.kerr.why.sgx"),
            "pcspkr": _("sys.kerr.why.pcspkr"),
            "kvm_amd": _("sys.kerr.why.kvm_amd"),
            "nvrm": _("sys.kerr.why.nvrm"),
            "kvm_intel": _("sys.kerr.why.kvm_intel")}[reason]
