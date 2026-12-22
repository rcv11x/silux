"""Interprets the diagnostic data a disk returns.

The privileged helper fetches the bytes without looking at them; they are
parsed here, without privileges, since parsing binary formats is where most
memory bugs come from, and doing it as root would hand the problem over.

The two formats have little in common:

- **NVMe** has a fixed, well-defined log: every field has its place and
  means the same on any disk. One of the few formats in this industry that
  can be trusted without checking the maker.
- **SATA** has a table of numbered attributes, and each maker decides what
  goes in which. The numbers that matter have been the same for twenty
  years, but an attribute's raw value can mean hours on one disk and
  minutes on another, so only those with an agreed meaning are read.
"""

from __future__ import annotations

import re
import struct
from typing import NamedTuple, Optional

from . import drivedb
from .model import DiskHealth

# An NVMe «data unit» is a thousand 512-byte sectors.
NVME_DATA_UNIT = 1000 * 512
# The logical sectors SATA counts what was written in.
ATA_SECTOR = 512

# What one unit of attribute 241 is worth, by the disk's maker.
#
# The attribute is called «LBAs written» and almost everyone counts 512-byte
# sectors, but nothing requires it and some makers count much larger
# blocks. Kioxia uses 32 MiB blocks: assuming 512 bytes, a disk with 23 TiB
# written claimed 367 MB, 65 536 times less.
#
# Not even the reference tools agree. `smartctl` labels the attribute
# «Lifetime_Writes_GiB», which would give 735 TiB, more than the disk could
# take, and libatasmart assumes 32 MiB. Since the attribute itself can't
# tell, only what was measured on real hardware goes here: write a known
# amount and see how much the counter rises.
#
# Anything not in this table counts 512-byte sectors, as nearly every disk
# does.
ATA_WRITE_UNIT: dict[str, int] = {
    # Checked on a 240 GB KIOXIA-EXCERIA SATA: 4.09 GiB written, the counter
    # rose 133 units → 31.5 MiB per unit, so 32 MiB.
    "kioxia": 32 * 1024 * 1024,
    # Toshiba sold these same disks before its memory division was renamed
    # Kioxia, and they share firmware.
    "toshiba": 32 * 1024 * 1024,
}


def _write_unit(vendor: Optional[str], model: Optional[str],
                      firmware: Optional[str] = None, attribute: int = 241) -> Optional[int]:
    """What one unit of this counter is worth on this disk.

    What was measured first; then smartmontools' drive database, which needs
    the whole model (sysfs cuts it to 16 characters); then 512-byte sectors,
    as the standard counts them. None when the counter is the flash's and
    not what the computer wrote, or when the disk's own model isn't known
    (a USB bridge that doesn't pass it): the unit depends on the maker.
    """
    for text in (vendor, model):
        if not text:
            continue
        lowered = text.lower()
        for brand, unit in ATA_WRITE_UNIT.items():
            if brand in lowered:
                return unit
    if model:
        family = drivedb.database().family(model, firmware)
        if family is not None:
            return family.units.get(attribute, ATA_SECTOR)
    return ATA_SECTOR if model else None


def _unit_is_known(vendor: Optional[str], model: Optional[str],
                   firmware: Optional[str], attribute: int) -> bool:
    """Whether this counter's unit was measured or smartmontools' drive
    database gives it for this family: otherwise 512 bytes is a guess."""
    if any(brand in (text or "").lower() for text in (vendor, model) for brand in ATA_WRITE_UNIT):
        return True
    family = drivedb.database().family(model, firmware) if model else None
    return family is not None and attribute in family.units

ABSOLUTE_ZERO = 273.15


class _Nvme:
    """Offsets in the NVMe health log, fixed by the specification."""

    CRITICAL_WARNING = 0
    TEMPERATURE = 1
    AVAILABLE_SPARE = 3
    PERCENTAGE_USED = 5
    DATA_UNITS_READ = 32
    DATA_UNITS_WRITTEN = 48
    POWER_CYCLES = 112
    POWER_ON_HOURS = 128
    UNSAFE_SHUTDOWNS = 144
    MEDIA_ERRORS = 160


# SATA attributes that mean the same for every maker.
ATA_POWER_ON_HOURS = 9
ATA_POWER_CYCLES = 12
ATA_TEMPERATURE = 194
# The usual one, and the one Crucial and Micron use for the same thing.
ATA_WRITTEN = (241, 246)
ATA_READ = (242, 247)

# Counters that fit in 32 bits with room to spare, where several makers use
# the top two bytes for something else. A Seagate claimed 132 trillion
# power-on hours, fifteen billion years, because it keeps something of its
# own there; its low 32 bits are 13 147 hours, a disk a year and a half
# old.
ATA_32_BITS = (ATA_POWER_ON_HOURS, ATA_POWER_CYCLES)

# No disk ever made has been on for two hundred years. Above that, the
# counter doesn't mean what it seems and is better not shown.
PLAUSIBLE_HOURS = 200 * 365 * 24
ATA_REALLOCATED = 5
ATA_PENDING = 197
ATA_UNCORRECTABLE = 198
# Which attribute holds an SSD's life depends on its family: 233 is the life
# left on an Intel and the gigabytes the flash wrote on a WD Blue, which came
# out as «100 %» with 112 of its 200 TB written. smartmontools' drive
# database says it for each family (`silux.drivedb`); a disk whose family it
# doesn't know has no life figure.
#
# Most keep it in the normalized value, which goes from 100 down as the drive
# wears whatever the name says (left or used): 233, 177, 202, and a Samsung's
# or an Intel's 173. Where drivedb.h says the raw half counts the life used
# (Crucial's 202, the «…_Used» names), the two halves must add up to 100: a
# BX500 gave 75 in both. Two are found with it in either half, each 0 to 100: 231
# in the normalized value on most drives and in the raw one on others, and 169
# on Silicon Motion controllers, whose normalized value stays at 100. For those
# the figures alone can't say which, and two that disagree give none.
# Kingston's Phison drives keep 231 in the raw value's bytes 1-0 («SMART
# Attribute Details», Kingston, SATA Design-In SSD) and the wear used in the
# normalized one. Kingston's Phison firmware starts with «SBFK»: the A400s
# smartmontools' drivedb tested with a Phison S11.
LIFE_IN_EITHER_HALF = (231, 169)
ATA_LIFE_LEFT_231 = 231
LIFE_IN_THE_RAW_VALUE = ((re.compile(r"KINGSTON\s.*"), re.compile(r"SBFK\w{4}")),)


class _Life(NamedTuple):
    left: Optional[int] = None
    # The life left by each half of an attribute whose halves disagree: the
    # normalized one's, and the raw one's (itself, or 100 minus it where it
    # counts the life used).
    disputed: Optional[tuple[int, int]] = None
    # The disk's model is known and drivedb.h has no family for it.
    family_unknown: bool = False
    # ("silux" or "system", its revision): the drivedb.h the life came from.
    source: Optional[tuple[str, Optional[int]]] = None


def _life_left(table: dict[int, tuple[int, int]], model: Optional[str],
               firmware: Optional[str]) -> _Life:
    """The life left, by the attribute the disk's family keeps it in."""
    if not model:
        return _Life()
    database = drivedb.database()
    family = database.family(model, firmware)
    if family is None:
        return _Life(family_unknown=True)
    source = (database.origin, database.revision)
    for attribute in family.life:
        entry = table.get(attribute)
        if entry is None:
            continue
        normalized, raw = entry
        if attribute in family.raw_used:
            # The raw half counts the life used and the normalized one what
            # is left: drivedb.h's «norm = max(100-raw,0)». Two that don't
            # add up are two figures of what is left, and neither is shown.
            left_by_raw = max(100 - raw, 0)
            if normalized == left_by_raw:
                return _Life(left=normalized, source=source)
            return _Life(disputed=(normalized, left_by_raw))
        if attribute not in LIFE_IN_EITHER_HALF:
            # Only the normalized half holds it, and the raw one is a
            # counter (a Samsung's 177, its blocks' erases): nothing to set
            # it against. Above 100 it is no percentage left.
            if normalized > 100:
                continue
            return _Life(left=normalized, source=source)
        if attribute == ATA_LIFE_LEFT_231 and firmware and any(
                m.fullmatch(model) and f.fullmatch(firmware) for m, f in LIFE_IN_THE_RAW_VALUE):
            life = raw & 0xFFFF
            return _Life(left=life, source=source) if life <= 100 else _Life()
        if normalized == raw:
            return _Life(left=normalized, source=source)
        return _Life(disputed=(normalized, raw))
    return _Life()


def parse(data: bytes, kind: str, vendor: Optional[str] = None,
          model: Optional[str] = None, firmware: Optional[str] = None) -> Optional[DiskHealth]:
    """None if the data doesn't look as it should.

    The vendor and model are only needed on SATA, and only to know which
    units the disk counts what it wrote in. NVMe doesn't need them: its
    health log is defined by the specification and means the same on any
    disk.
    """
    if kind == "nvme":
        return _parse_nvme(data)
    if kind == "ata":
        return _parse_ata(data, vendor, model, firmware)
    return None


def _u128(data: bytes, offset: int) -> Optional[int]:
    """NVMe keeps its counters in 128 bits. Nothing comes close."""
    if offset + 16 > len(data):
        return None
    low, high = struct.unpack_from("<QQ", data, offset)
    return low | (high << 64)


def _parse_nvme(data: bytes) -> Optional[DiskHealth]:
    if len(data) < 512:
        return None

    kelvin = struct.unpack_from("<H", data, _Nvme.TEMPERATURE)[0]
    written = _u128(data, _Nvme.DATA_UNITS_WRITTEN)
    read_units = _u128(data, _Nvme.DATA_UNITS_READ)
    hours = _u128(data, _Nvme.POWER_ON_HOURS)
    used = data[_Nvme.PERCENTAGE_USED]

    health = DiskHealth(
        power_on_hours=hours or None,
        power_cycles=_u128(data, _Nvme.POWER_CYCLES) or None,
        written_bytes=written * NVME_DATA_UNIT if written else None,
        read_bytes=read_units * NVME_DATA_UNIT if read_units else None,
        # A disk can go past 100 %: it still works, it has just used all the
        # life the maker guaranteed.
        percentage_used=used,
        spare_percent=data[_Nvme.AVAILABLE_SPARE],
        unsafe_shutdowns=_u128(data, _Nvme.UNSAFE_SHUTDOWNS) or None,
        media_errors=_u128(data, _Nvme.MEDIA_ERRORS),
        critical_warning=data[_Nvme.CRITICAL_WARNING],
    )
    # A log that is all zeros is a disk that doesn't implement it, not a
    # brand-new one with zero hours.
    if not any((health.power_on_hours, health.written_bytes, kelvin)):
        return None
    return health


def nvme_temperature(data: bytes) -> Optional[float]:
    """The log's temperature, which NVMe gives in kelvin."""
    if len(data) < 3:
        return None
    kelvin = struct.unpack_from("<H", data, _Nvme.TEMPERATURE)[0]
    if not kelvin:
        return None
    return round(kelvin - ABSOLUTE_ZERO, 1)


def _attributes(data: bytes) -> dict[int, tuple[int, int]]:
    """The table's thirty attributes: {id: (normalized, raw)}.

    The normalized value goes from 100 to 0 and the disk interprets it; the
    raw one is the actual counter. Which one counts depends on the attribute.
    """
    found: dict[int, tuple[int, int]] = {}
    for index in range(30):
        start = 2 + index * 12
        if start + 12 > len(data):
            break
        attr_id = data[start]
        if attr_id == 0:                 # empty slot
            continue
        normalized = data[start + 3]
        raw_bytes = data[start + 5:start + 11]
        width = 4 if attr_id in ATA_32_BITS else 6
        raw = int.from_bytes(raw_bytes[:width], "little")
        found[attr_id] = (normalized, raw)
    return found


def _parse_ata(data: bytes, vendor: Optional[str] = None,
               model: Optional[str] = None,
               firmware: Optional[str] = None) -> Optional[DiskHealth]:
    if len(data) < 362:
        return None
    table = _attributes(data)
    if not table:
        return None

    def raw(*attr_ids: int) -> Optional[int]:
        """The first of these attributes the disk publishes.

        Several makers keep the same thing under different numbers, so they
        are tried in order rather than assuming one.
        """
        for attr_id in attr_ids:
            entry = table.get(attr_id)
            if entry:
                return entry[1]
        return None

    def in_bytes(*attr_ids: int) -> Optional[int]:
        """The first of these counters, in bytes, with its own unit."""
        for attr_id in attr_ids:
            entry = table.get(attr_id)
            if entry:
                unit = _write_unit(vendor, model, firmware, attr_id)
                return entry[1] * unit if entry[1] and unit else None
        return None

    def unit_guessed(*attr_ids: int) -> bool:
        """Whether the first of these counters the disk has goes by 512
        bytes because nothing says its unit."""
        attr_id = next((a for a in attr_ids if table.get(a)), None)
        return attr_id is not None and not _unit_is_known(vendor, model, firmware, attr_id)

    life = _life_left(table, model, firmware)
    hours = raw(ATA_POWER_ON_HOURS)
    if hours is not None and hours > PLAUSIBLE_HOURS:
        hours = None

    family = drivedb.database().family(model, firmware)
    # Where this family keeps no fault, whatever the number usually means.
    no_fault = tuple(a for a in (family.no_fault if family else ()) if a in table)

    def faults(attr_id: int) -> Optional[int]:
        return None if attr_id in no_fault else raw(attr_id)

    written = in_bytes(*ATA_WRITTEN)
    return DiskHealth(
        power_on_hours=hours,
        power_cycles=raw(ATA_POWER_CYCLES),
        written_bytes=written,
        read_bytes=in_bytes(*ATA_READ),
        # Counted, but in a unit that isn't known for this disk.
        counters_unit_unknown=written is None and any(
            table.get(attr_id, (0, 0))[1] for attr_id in ATA_WRITTEN),
        written_unit_guessed=unit_guessed(*ATA_WRITTEN),
        read_unit_guessed=unit_guessed(*ATA_READ),
        # The attribute keeps the life left; the model keeps it used.
        percentage_used=100 - life.left if life.left is not None else None,
        life_left_disputed=life.disputed,
        life_family_unknown=life.family_unknown,
        life_source=life.source,
        # Each by its own name: a reallocated sector already failed and was
        # replaced by a spare; a pending one can't be read now; an
        # uncorrectable one couldn't be read in the disk's offline scan.
        reallocated_sectors=faults(ATA_REALLOCATED),
        pending_sectors=faults(ATA_PENDING),
        uncorrectable_sectors=faults(ATA_UNCORRECTABLE),
        no_fault_attributes=no_fault,
        attributes=tuple((attr_id, normalized, raw_value)
                         for attr_id, (normalized, raw_value) in sorted(table.items())),
    )


# The airflow temperature, read where a disk has no 194.
ATA_AIRFLOW_TEMPERATURE = 190


def packed_temperature(raw: int) -> Optional[tuple[int, Optional[int], Optional[int]]]:
    """Degrees now, and the lowest and highest the disk kept, from a 194 or
    190 raw value read as smartctl reads it: now in the low byte, and the
    lowest and highest in bytes 2 and 4 when they make sense around it."""
    now, low, high = raw & 0xFF, (raw >> 16) & 0xFF, (raw >> 32) & 0xFF
    if not 0 < now < 128:
        return None
    if 0 < low <= now <= high < 128:
        return now, low, high
    return now, None, None


def ata_temperature(data: bytes) -> Optional[float]:
    """The temperature from the attribute table, if the disk publishes it."""
    if len(data) < 362:
        return None
    table = _attributes(data)
    for attribute in (ATA_TEMPERATURE, ATA_AIRFLOW_TEMPERATURE):
        if (entry := table.get(attribute)) and (packed := packed_temperature(entry[1])):
            return float(packed[0])
    return None
