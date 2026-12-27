"""What only a Raspberry Pi's firmware knows: the board's voltages, its
graphics' clock, how the memory is shared out, its own version, whether it is
slowing the processor down and the clock that leaves it at.

Asked as Raspberry Pi's own `vcgencmd` asks it, without running it: a text
goes to the firmware through `/dev/vcio_gencmd`, which Raspberry Pi OS lets
the `video` group open, and another comes back (vcgencmd.c in
raspberrypi/utils; drivers/char/broadcom/vcio.c in raspberrypi/linux,
rpi-6.18.y).

The firmware also takes orders in that very way: with anything written after
it, `get_throttled` forgets what it kept, and `otp_dump` gives the board's
serial number. So:

- only the questions in `QUESTIONS`, whole, are ever sent: anything else is
  refused before the device is opened;
- never `/dev/vcio`, its unrestricted twin, not even as root;
- only on a board its device tree calls a Raspberry Pi;
- if it can't be opened, or fails once, nothing is said and it isn't asked
  again.

This file and what uses `PiFirmware` are one commit, to take out whole.
"""

from __future__ import annotations

import dataclasses
import fcntl
import os
import re
import struct
import time
from typing import Optional

from .. import sysroot
from ..i18n import _
from ..model import Clocks, DeviceKind, GpuClocks, PiFirmware, Sensor, SensorKind
from . import devicetree
from .base import Draft, Provider, read_int, read_text
from .hwmon import device_names
from .sysfs_cpu import SYS_CPU

DEVICE = "/dev/vcio_gencmd"
# They don't change while it runs.
ONCE = ("version", "get_mem arm", "get_mem gpu")
THROTTLED = "get_throttled"
GRAPHICS_CLOCK = "measure_clock v3d"
# «The true/actual clock rate (instead of the last requested value […]) which
# respects clamping, throttling and clock divider limitations» (Raspberry
# Pi's documentation of the mailbox). The kernel's is the last requested.
PROCESSOR_CLOCK = "measure_clock arm"
# Each voltage's question, and the name it goes by.
CHIP_VOLTAGE = "measure_volts core"
VOLTAGES = {CHIP_VOLTAGE: "sensor.pi.core", "measure_volts sdram_c": "sensor.pi.sdram",
            "measure_volts sdram_i": "sensor.pi.sdram.io",
            "measure_volts sdram_p": "sensor.pi.sdram.phy"}
QUESTIONS = frozenset({*ONCE, THROTTLED, GRAPHICS_CLOCK, PROCESSOR_CLOCK, *VOLTAGES})
# The kernel's clock beside the measured one, on a line of its own.
_KERNEL = "kernel_khz="
# Under one part in a hundred they are the same: the firmware's dividers don't
# give the exact figure asked for (1,400,146,000 for 1,400,000,000).
_SAME = 0.01
# As often as the kernel's own driver asks it (raspberrypi-hwmon.c, 7.4).
EVERY_S = 2.0

# What a question travels in (vcgencmd.c): its size, a word for the state, and
# one tag, GET_GENCMD_RESULT, with room for the text both ways.
_TAG = 0x00030080
_ROOM = 4096
_HEAD = struct.Struct("=6I")
_SUCCESS = 0x80000000
# _IOWR(100, 0, char *): both ways, a pointer's size, the driver's letter.
_REQUEST = (3 << 30) | (struct.calcsize("P") << 16) | (100 << 8)

# `get_throttled`'s bits: now, and sixteen further up, since it started
# (Raspberry Pi's documentation of vcgencmd).
STATES = {0: "undervoltage", 1: "capped", 2: "throttled", 3: "hot"}
# The drivers of the graphics the firmware clocks: up to the Pi 3 and since.
GRAPHICS = frozenset({"vc4-drm", "v3d"})


class NotAQuestion(ValueError):
    """Something that isn't in `QUESTIONS`: it was not sent."""


def ask(question: str) -> str:
    """What the firmware answers to one of `QUESTIONS`. OSError if it can't be
    asked, NotAQuestion if it isn't to be."""
    if question not in QUESTIONS:
        raise NotAQuestion(question)
    text = question.encode("ascii")
    message = bytearray(_HEAD.size + _ROOM + 4)
    _HEAD.pack_into(message, 0, len(message), 0, _TAG, _ROOM + 4, 0, 0)
    message[_HEAD.size:_HEAD.size + len(text)] = text
    device = os.open(DEVICE, os.O_RDONLY | os.O_CLOEXEC)
    try:
        fcntl.ioctl(device, _REQUEST, message, True)
    finally:
        os.close(device)
    _size, state, _tag, _room, _length, error = _HEAD.unpack_from(message)
    if state != _SUCCESS or error:
        raise OSError(f"the firmware answered {state:#x}, {error}")
    return message[_HEAD.size:].split(b"\0", 1)[0].decode("ascii", "replace").strip()


def _asked_khz() -> Optional[int]:
    """The clock the kernel asked the firmware for: every core has the same.
    None where it measures it too (cpufreq's average, by the cores' own
    counters): then it isn't what was asked for."""
    here = f"{SYS_CPU}/cpu0/cpufreq"
    if read_int(f"{here}/cpuinfo_avg_freq") is not None:
        return None
    return read_int(f"{here}/scaling_cur_freq")


def _to_keep(question: str) -> str:
    """The answer as a dump keeps it: of the version, its date and how it
    starts, which is what is shown; and with the processor's clock, the one
    the kernel gives, if it was the same before the question and after."""
    if question == PROCESSOR_CLOCK:
        before = _asked_khz()
        answer = ask(question)
        return f"{answer}\n{_KERNEL}{before}" if before and before == _asked_khz() else answer
    answer = ask(question)
    if question != "version":
        return answer
    built, version = _DATE.search(answer), _VERSION.search(answer)
    return "\n".join(part[0] for part in (built, version) if part)


_DATE = re.compile(r"\b([A-Z][a-z]{2}) +(\d{1,2}) (\d{4})\b")
_VERSION = re.compile(r"\bversion ([0-9a-f]{12})")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _figure(pattern: str, answer: Optional[str]) -> Optional[str]:
    found = re.fullmatch(pattern, answer or "")
    return found[1] if found else None


def _mebibytes(answer: Optional[str]) -> Optional[int]:
    figure = _figure(r"(?:arm|gpu)=(\d+)M", answer)
    return int(figure) << 20 if figure else None


def states(bits: int) -> tuple[str, ...]:
    return tuple(name for bit, name in STATES.items() if bits >> bit & 1)


def installed_bytes(cpuinfo: str) -> Optional[int]:
    """The memory soldered on the board, by the `Revision` its kernel gives:
    with bit 23 set, bits 20 to 22 are how many times 256 MB doubles, and 7 is
    «other» (Raspberry Pi's documentation, «New-style revision codes»)."""
    found = re.search(r"^Revision\s*:\s*([0-9a-f]+)$", cpuinfo, re.MULTILINE)
    code = int(found[1], 16) if found else 0
    times = code >> 20 & 7
    return (256 << 20) << times if code >> 23 & 1 and times < 7 else None


class PiFirmwareState(Provider):
    """After the graphics and the board's sensors, which it completes."""

    name = "pi-firmware"
    provides = "sensors"

    def __init__(self) -> None:
        self._once: dict[str, Optional[str]] = {}
        self._last: dict[str, Optional[str]] = {}
        self._at = float("-inf")
        self._failed = False

    def available(self) -> bool:
        return any(name.startswith("raspberrypi,") for name in devicetree.compatible())

    def _may_ask(self) -> bool:
        if self._failed:
            return False
        return bool(sysroot.recorded_keys("pifirmware")) if sysroot.active() \
            else os.access(DEVICE, os.R_OK)

    def _asked(self, question: str) -> Optional[str]:
        """An answer, or None from the first failure on."""
        if self._failed:
            return None
        try:
            return sysroot.recorded("pifirmware", question, _to_keep, question)
        except OSError:
            self._failed = True
            return None

    def _answers(self, voltages: bool) -> dict[str, Optional[str]]:
        if not self._once:
            self._once = {question: self._asked(question) for question in ONCE}
        if time.monotonic() - self._at >= EVERY_S:
            self._last = {question: self._asked(question) for question in
                          (THROTTLED, GRAPHICS_CLOCK, PROCESSOR_CLOCK,
                           *(VOLTAGES if voltages else ()))}
            self._at = time.monotonic()
        return {**self._once, **self._last}

    def collect(self, draft: Draft) -> None:
        # The kernel's word, with the firmware's or without.
        installed = installed_bytes(read_text("/proc/cpuinfo") or "")
        if installed:
            draft.pi_firmware = PiFirmware(installed_bytes=installed)
        # The kernel's own driver gives the voltages too since Linux 7.4, by
        # the firmware's names.
        by_the_kernel = [sensor for sensor in draft.sensors
                         if sensor.chip == "rpi_volt" and sensor.kind is SensorKind.VOLTAGE]
        for sensor in by_the_kernel:
            if sensor.chip_label == "core":
                self._chip_voltage(draft, sensor.value)
        if not self._may_ask():
            return
        answers = self._answers(voltages=not by_the_kernel)
        if self._failed:
            return
        arm, gpu = (_mebibytes(answers[f"get_mem {part}"]) for part in ("arm", "gpu"))
        bits = _figure(r"throttled=(0x[0-9a-f]+)", answers[THROTTLED])
        draft.capabilities.add(self.name)
        draft.pi_firmware = PiFirmware(
            installed_bytes=installed, gpu_bytes=gpu,
            # Past 1 GB it only speaks of the first.
            arm_bytes=arm if None not in (arm, gpu, installed) and arm + gpu == installed else None,
            now=states(int(bits, 16)) if bits else None,
            since_boot=states(int(bits, 16) >> 16) if bits else None)
        self._version(draft, answers["version"] or "")
        self._clock(draft, _figure(r"frequency\(\d+\)=(\d+)", answers[GRAPHICS_CLOCK]))
        self._processor(draft, answers[PROCESSOR_CLOCK] or "")
        if not by_the_kernel:
            self._voltages(draft, answers)

    @staticmethod
    def _version(draft: Draft, answer: str) -> None:
        """In the rows of any machine's firmware."""
        built, version = _DATE.search(answer), _VERSION.search(answer)
        if not version or not built or built[1] not in _MONTHS:
            return
        # As a BIOS writes its date, which is what those rows read.
        month = _MONTHS.index(built[1]) + 1
        draft.board = dataclasses.replace(
            draft.board, bios_version=version[1],
            bios_date=f"{month:02}/{int(built[2]):02}/{built[3]}")
        draft.notes = [dataclasses.replace(note, hint=_("prov.pi.nodmi.hint"))
                       if note.path == "board" else note for note in draft.notes]

    @staticmethod
    def _clock(draft: Draft, hz: Optional[str]) -> None:
        for gpu in draft.gpus:
            if hz and gpu.get("driver") in GRAPHICS and not gpu.get("display_only"):
                gpu["clocks"] = dataclasses.replace(gpu.get("clocks") or GpuClocks(),
                                                    core_hz=int(hz))

    @staticmethod
    def _processor(draft: Draft, answer: str) -> None:
        """The clock it really has. If the kernel's is another, it is every
        core's from here on, as they all run at one, and the kernel's is kept
        to say so."""
        found = re.fullmatch(rf"frequency\(\d+\)=(\d+)(?:\n{_KERNEL}(\d+))?", answer)
        measured = int(found[1]) if found else 0
        if not measured:
            return
        asked = int(found[2] or 0) * 1000
        for entry in draft.types.values():
            clocks = entry.get("clocks") or Clocks()
            clocks = dataclasses.replace(clocks, measured_hz=measured)
            # Asked for another since the question, there is nothing to compare.
            if asked and asked == clocks.current_hz and abs(measured - asked) > asked * _SAME:
                clocks = dataclasses.replace(clocks, current_hz=measured, asked_hz=asked)
                for index in entry.get("cpus", ()):
                    draft.logical[index]["freq_hz"] = measured
            entry["clocks"] = clocks

    @staticmethod
    def _chip_voltage(draft: Draft, volts: float) -> None:
        for entry in draft.types.values():
            entry["chip_voltage_v"] = round(volts, 4)

    @staticmethod
    def _voltages(draft: Draft, answers: dict[str, Optional[str]]) -> None:
        _cpu, board = device_names(draft)
        for order, question in enumerate(VOLTAGES):
            if volts := _figure(r"volt=(\d+\.\d+)V", answers[question]):
                if question == CHIP_VOLTAGE:
                    PiFirmwareState._chip_voltage(draft, float(volts))
                draft.sensors.append(Sensor(
                    key=f"pi-firmware/{question.split()[1]}", chip="pi-firmware", device=board,
                    device_kind=DeviceKind.BOARD, device_key="board", label=_(VOLTAGES[question]),
                    kind=SensorKind.VOLTAGE, value=float(volts), order=order))
