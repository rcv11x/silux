"""What a Raspberry Pi's firmware watches and the kernel publishes: whether the
board is getting the voltage it needs.

The kernel's driver, `raspberrypi-hwmon`, registers as «rpi_volt» and has one
file, `in0_lcrit_alarm` (Documentation/hwmon/raspberrypi-hwmon.rst, Linux
7.4). Every two seconds it asks the firmware whether the voltage has been
under the limit since the last time, and clears it: a 1 lasts while it goes
on, and a dip shorter than that shows too (drivers/hwmon/raspberrypi-hwmon.c).

The firmware also knows whether it is slowing the processor down, by the heat
or by the voltage. No file of the kernel's gives that, only a program that
asks the firmware itself (`vcgencmd get_throttled`), so Silux doesn't say it.
"""

from __future__ import annotations

import glob
import os
from typing import Optional

from .. import sysroot
from ..model import SupplyAlarm
from .base import Draft, Provider, read_int, read_text

HWMON = "/sys/class/hwmon"
CHIP = "rpi_volt"
ALARM = "in0_lcrit_alarm"


class SupplyVoltage(Provider):
    name = "raspberrypi-hwmon"
    provides = "supply"

    def __init__(self) -> None:
        self._file: Optional[str] = None
        # Whether it has been low in any reading since Silux was opened.
        self._seen = False

    def available(self) -> bool:
        if self._file is None:
            for folder in sorted(glob.glob(os.path.join(sysroot.path(HWMON), "hwmon*"))):
                here = sysroot.unrooted(folder)
                if read_text(f"{here}/name") == CHIP:
                    self._file = f"{here}/{ALARM}"
        return self._file is not None

    def collect(self, draft: Draft) -> None:
        alarm = read_int(self._file) if self._file else None
        if alarm is None:
            return
        self._seen = self._seen or alarm != 0
        draft.supply = SupplyAlarm(low=alarm != 0, seen=self._seen)
