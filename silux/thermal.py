"""How hot a temperature is, by the limits the hardware itself declares.

Three levels: normal; «alto» (amber) from its `max`; «crítico» (red) from
its `crit`. Where the part declares no limit there's no colour: a limit
made up here would paint a machine's normal work as a warning, and a false
warning costs every true one its trust. Where `max` and `crit` are the same
figure, it goes straight to red there, as the part says.

Every place that colours a temperature (Sensors, Home, the CPU page, the
disks) asks here: the same reading has the same colour everywhere.
"""

from __future__ import annotations

from typing import Optional

OK = "ok"
HIGH = "alto"
CRITICAL = "crítico"

# No part's limit is outside this: what is, is a field nobody filled. 0 K
# (−273.15 °C), 0xFFFF K (65261.85 °C) and 0 are what chips leave there.
CEILING_C = 200.0


# Limits a driver gives every part it drives, not the part's own (Linux
# 6.18): k10temp's `temp1_max` is 70 °C on every AMD before Zen
# (k10temp.c), and radeon's `temp1_crit` is R600_TEMP_RANGE_MAX, 120 °C, the
# range each of its *_dpm.c programs. By hwmon chip name. And a DDR5 module's
# `temp1_max` (spd5118), 55 °C on every one: the warning the module starts
# with, not a limit of the part (the author's decision, December 2026); its
# `temp1_crit` counts.
DRIVER_CONSTANTS = {"k10temp": frozenset({"max"}), "radeon": frozenset({"crit"}),
                    "spd5118": frozenset({"max"})}


def from_the_driver(chip: str, which: str) -> bool:
    """Whether `chip`'s `max` or `crit` is the driver's constant."""
    return which in DRIVER_CONSTANTS.get(chip, ())


# A `max` that is where the firmware asks for every fan, not a limit of the
# part: coretemp's `tempX_max`, «All cooling devices should be turned on»,
# while its `tempX_crit` is the «Maximum junction temperature»
# (Documentation/hwmon/coretemp.rst, Linux 7.3). It still colours a reading
# from there; it isn't called a maximum, and nothing is measured against it.
FAN_POINT_CHIPS = frozenset({"coretemp"})


def max_is_fan_point(chip: Optional[str]) -> bool:
    """Whether `chip`'s `max` is a fan point (`FAN_POINT_CHIPS`)."""
    return chip in FAN_POINT_CHIPS


def limit(celsius: Optional[float]) -> Optional[float]:
    """A declared limit, or None if it's one nobody filled."""
    if celsius is None or not 0 < celsius <= CEILING_C:
        return None
    return celsius


def limits(high: Optional[float], critical: Optional[float]
           ) -> tuple[Optional[float], Optional[float]]:
    """The pair, each checked; a warning above the critical one warns of
    nothing and goes."""
    high, critical = limit(high), limit(critical)
    if high is not None and critical is not None and high > critical:
        high = None
    return high, critical


def level(celsius: Optional[float], high: Optional[float],
          critical: Optional[float], sheet_high: Optional[float] = None) -> str:
    """OK, HIGH from `high` on, CRITICAL from `critical` on.

    `sheet_high` is the maximum on the maker's sheet, for a part that
    declares no limit of its own: it only warns. The sheet says where the
    part throttles, not where the machine shuts down.
    """
    high, critical = limits(high, critical)
    if celsius is None:
        return OK
    if critical is not None and celsius >= critical:
        return CRITICAL
    if high is None and critical is None:
        high = limit(sheet_high)
    if high is not None and celsius >= high:
        return HIGH
    return OK


# What a part's room is measured to when only its maker's sheet gives a limit.
SHEET = "sheet"


def headroom(celsius: Optional[float], high: Optional[float], critical: Optional[float],
             sheet_high: Optional[float] = None) -> Optional[tuple[float, str]]:
    """Degrees left to the first limit the part declares, and which one:
    its warning (HIGH), its critical one, or its sheet's maximum. Negative
    once past it; None without a temperature or any limit."""
    if celsius is None:
        return None
    high, critical = limits(high, critical)
    for value, which in ((high, HIGH), (critical, CRITICAL), (limit(sheet_high), SHEET)):
        if value is not None:
            return round(value - celsius, 1), which
    return None
