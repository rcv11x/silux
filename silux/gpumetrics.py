"""The telemetry table a Radeon's firmware publishes moment to moment.

`gpu_metrics` is a binary the driver leaves in sysfs with what the card's
microcontroller reports. It has things found nowhere else:

- **Why the card is throttling**, if it is. The question anyone asks when a
  game runs slower than it should, otherwise answered only by eyeing the
  temperature.
- **The voltage regulators' temperatures**, which hwmon doesn't expose.
- **Averaged clocks**, over the firmware's own window. The memory's is
  `average_uclk_frequency`, which SMU 13 and 14 fill from their
  `AverageMemclkFrequency`: an average, the time asleep included, and not
  the data rate. On a GDDR6 card under load it reads twice the UCLK.

The format carries its version in the header and has changed several times,
not always by appending. So each version has its own explicit offset table
here: reading a v1.4 with a v1.3's offsets gives no error, only believable
wrong numbers, which is worse. A version not in the table is let through
with a note instead of guessed.
"""

from __future__ import annotations

import pathlib
import struct
from dataclasses import dataclass
from typing import Optional

HEADER = "<HBB"          # size, format revision, content revision

# Why the card throttles. The bits of `indep_throttle_status`, which AMD
# defined so they don't depend on the chip model: `SMU_THROTTLER_*_BIT` in
# drivers/gpu/drm/amd/pm/swsmu/inc/amdgpu_smu.h, the same from Linux 5.14 to
# 7.3. Power from bit 0, current from 16, temperature from 32, the rest from
# 56; the gaps are bits the kernel doesn't define.
THROTTLE_REASONS = {
    0: "gpu.throttle.amd.ppt0",          # PPT0
    1: "gpu.throttle.amd.ppt1",          # PPT1
    2: "gpu.throttle.amd.ppt2",          # PPT2
    3: "gpu.throttle.amd.ppt3",          # PPT3
    4: "gpu.throttle.amd.spl",           # SPL
    5: "gpu.throttle.amd.fppt",          # FPPT
    6: "gpu.throttle.amd.sppt",          # SPPT
    7: "gpu.throttle.amd.sppt",          # SPPT_APU
    16: "gpu.throttle.amd.tdcgfx",       # TDC_GFX
    17: "gpu.throttle.amd.tdcsoc",       # TDC_SOC
    18: "gpu.throttle.amd.tdcmem",       # TDC_MEM
    19: "gpu.throttle.amd.tdcvdd",       # TDC_VDD
    20: "gpu.throttle.amd.tdccvip",      # TDC_CVIP
    21: "gpu.throttle.amd.edccpu",       # EDC_CPU
    22: "gpu.throttle.amd.edcgfx",       # EDC_GFX
    23: "gpu.throttle.amd.apcc",         # APCC
    32: "gpu.throttle.amd.tgpu",         # TEMP_GPU
    33: "gpu.throttle.amd.tcore",        # TEMP_CORE
    34: "gpu.throttle.amd.tmem",         # TEMP_MEM
    35: "gpu.throttle.amd.tedge",        # TEMP_EDGE
    36: "gpu.throttle.amd.thotspot",     # TEMP_HOTSPOT
    37: "gpu.throttle.amd.tsoc",         # TEMP_SOC
    38: "gpu.throttle.amd.tvrgfx",       # TEMP_VR_GFX
    39: "gpu.throttle.amd.tvrsoc",       # TEMP_VR_SOC
    40: "gpu.throttle.amd.tvrmem",       # TEMP_VR_MEM0
    41: "gpu.throttle.amd.tvrmem",       # TEMP_VR_MEM1
    42: "gpu.throttle.amd.tliquid",      # TEMP_LIQUID0
    43: "gpu.throttle.amd.tliquid",      # TEMP_LIQUID1
    44: "gpu.throttle.amd.vrhot",        # VRHOT0
    45: "gpu.throttle.amd.vrhot",        # VRHOT1
    46: "gpu.throttle.amd.prochotcpu",   # PROCHOT_CPU
    47: "gpu.throttle.amd.prochotgfx",   # PROCHOT_GFX
    56: "gpu.throttle.amd.ppm",          # PPM
    57: "gpu.throttle.amd.fit",          # FIT
}

# An APU's firmware gives the limits of the one chip its processor and its
# graphics share, all in the same field: whose each is. The rest it can give
# are the processor's (TEMP_CORE, EDC_CPU, PROCHOT_CPU) or the vision
# processor's (TDC_CVIP), and say nothing of the graphics. TDC_VDD goes with
# the chip: no document says what that rail feeds.
_GRAPHICS_LIMITS = sum(1 << bit for bit in (16, 22, 32, 47))
_CHIP_LIMITS = sum(1 << bit for bit in (4, 5, 6, 7, 17, 19, 37))
_OTHER_LIMITS = sum(1 << bit for bit in (20, 21, 33, 46))

# `throttle_status` is the chip's own list. Every APU that fills it without
# the independent one shares it (`THROTTLER_STATUS_BIT_*` in
# smu12_driver_if.h, smu13_driver_if_yellow_carp.h, _v13_0_4.h and
# _v13_0_5.h, Linux 7.0): the independent bit each is, in its order, as
# `renoir_throttler_map` gives them (renoir_ppt.c).
_APU_STATUS = (4, 5, 6, 7, 33, 32, 37, 19, 17, 46, 47, 21, 22)
# Van Gogh's differs in the last two (smu11_driver_if_vangogh.h); Linux 5.13
# alone gives it a 2.1.
_VAN_GOGH_STATUS = (4, 5, 6, 7, 33, 32, 37, 19, 17, 16, 20)
VAN_GOGH_FAMILY = 144                    # AMDGPU_FAMILY_VGH, amdgpu_drm.h

# The offsets in each version of the table. v1.0 to v1.3 share the whole
# first half (each added fields at the end), so each is built on the one
# before; v1.4 and later reordered and don't fit.
_V1_0 = {
    "temp_edge": ("H", 4), "temp_hotspot": ("H", 6), "temp_mem": ("H", 8),
    "temp_vr_gfx": ("H", 10), "temp_vr_soc": ("H", 12), "temp_vr_mem": ("H", 14),
    "gfx_activity": ("H", 16), "memory_activity": ("H", 18), "video_activity": ("H", 20),
    "socket_power": ("H", 22),
    "gfx_clock_average": ("H", 40), "soc_clock_average": ("H", 42),
    "memory_clock_average": ("H", 44),
    "gfx_clock": ("H", 54), "soc_clock": ("H", 56), "memory_clock": ("H", 58),
    "throttle_status": ("I", 68),
    "fan_rpm": ("H", 72), "link_width": ("H", 74), "link_speed": ("H", 76),
}
# From v1.1 the energy accumulator is 64 bits at 24 (a u32 in v1.0) and the
# clock counter at 32 is the kernel's `ktime_get_boottime_ns()` when it
# filled the table (navi10_ppt.c, sienna_cichlid_ppt.c, smu_v13_0_0_ppt.c,
# smu_v14_0_2_ppt.c, Linux 7.3).
_V1_1 = _V1_0 | {"energy_accumulator": ("Q", 24), "clock_counter": ("Q", 32)}
_V1_3 = _V1_1 | {
    "voltage_soc": ("H", 104), "voltage_gfx": ("H", 106), "voltage_mem": ("H", 108),
    "throttle_independent": ("Q", 112),
}

# The 2.x are the APUs', and not a 1.x with fields added: the layout is
# different. They come from `gpu_metrics_v2_1` in
# `drivers/gpu/drm/amd/include/kgd_pp_interface.h`, with offsets worked out
# by C's alignment rules (the clock's `uint64` forces 8-byte alignment) for a
# total of 120 bytes, which is what the table declares.
#
# What an APU lacks isn't there: no VRAM of its own to measure, no separate
# voltage regulators, no PCIe link to negotiate. It brings its own instead:
# each CPU core's temperature and clock, and the power split between CPU,
# SoC and graphics. For now only the fields the model can already show are
# read.
#
# `fan_pwm` is deliberately not read as `fan_rpm`: one is a 0 to 255 duty
# cycle, the other revolutions per minute. A PWM shown as a speed would be a
# fan at 200 RPM that doesn't exist.
#
# Left unread on purpose, because they aren't what they seem:
# `temperature_soc` (offset 6) is the SoC's, not a graphics hot spot; and
# `average_socket_power` (offset 40) is the whole package's power, CPU cores
# included (smu_v13_0_4_get_gpu_metrics and yellow_carp_get_gpu_metrics copy
# it from `metrics.SocketPower`). Shown as the graphics' «Hot spot» and
# «Power», they lied.
#
# Nor the activity (`average_gfx_activity` and `average_mm_activity`,
# offsets 28 and 30): on APUs it comes in hundredths of a point, and 0.45 %
# of video would show as «45 %». Graphics usage comes from
# `gpu_busy_percent` and video's from `vcn_busy_percent` (6.10).
_V2_1 = {
    "temp_edge": ("H", 4),           # temperature_gfx
    "gfx_clock_average": ("H", 64),
    "soc_clock_average": ("H", 66),
    "memory_clock_average": ("H", 68),
    "gfx_clock": ("H", 76),
    "soc_clock": ("H", 78),
    "memory_clock": ("H", 80),
    "throttle_status": ("I", 108),
    # Never shown: only to tell whether the package's is in the unit the
    # kernel takes it in (`package_power_valid`). average_socket_power, and
    # its parts: average_cpu_power, average_soc_power and average_gfx_power.
    "package_power": ("H", 40),
    "rail_cpu": ("H", 42), "rail_soc": ("H", 44), "rail_gfx": ("H", 46),
}
# smu13_driver_if_v13_0_5.h (Linux 7.0) has the package's, the SoC's and the
# graphics' in mW, and the kernel divides the first by a thousand for hwmon.
# Some firmwares write it in watts. Both come in one read of one table, so it
# is the field that is wrong and not a low reading: at rest the parts are as
# low. In the same unit it is about their sum (0.94 to 1.44 times on three
# APUs) and in watts a thousandth: under a fiftieth it isn't in the same unit.
LEAST_OF_ITS_RAILS = 50

# 2.2 to 2.4 (Ryzen 4000 and 5000, the Steam Deck) keep 2.1's first 120 bytes
# and add the independent status, the only thing read of them. The rest is in
# hwmon and `pp_dpm_*` already, or isn't what it seems: `current_uclk` is
# 6 MHz on every Renoir, `average_cpu_power` is the rail VDDCR_VDD and not the
# processor, `average_socket_power` changes its unit with the firmware, and
# 2.4's averages come all as zeros at times. Cyan Skillfish gives a 2.2 too
# and leaves the independent status unfilled: nothing is said of it.
_V2_2 = {"throttle_independent": ("Q", 120)}

# 3.0 is the APUs' table from SMU 14.0 on (Strix Point), `gpu_metrics_v3_0`
# in kgd_pp_interface.h of Linux 7.0, filled by
# smu_v14_0_0_get_gpu_metrics. Its 264 bytes were checked field by field
# against a real Radeon 890M: the boot-time counter at 104 matched the uptime
# and `current_gfx_maxfreq` at 224 the 2900 MHz of `pp_dpm_sclk`.
#
# It has no throttle reasons (only residency counters, «ASIC dependent»), no
# voltages and no current clocks: just one-second averages, and the rules
# allow the average where the instant isn't. The same traps as 2.1 stand:
# `average_socket_power` is the whole package, and `average_uclk_frequency`
# is the memory controller's clock, not the memory's effective one. What it
# adds is `average_gfx_power`, the graphics engine's own power in mW, apart
# from the package's: read as that, never as the card's `power_w`.
_V3_0 = {
    "temp_edge": ("H", 4),           # temperature_gfx, in centidegrees
    "gfx_clock_average": ("H", 174),
    "soc_clock": ("H", 176),         # average_socclk_frequency
    "graphics_power": ("I", 124),    # average_gfx_power, in milliwatts
}

# 1.0 is left out on purpose. In `gpu_metrics_v1_0` (kgd_pp_interface.h)
# the first thing after the header is the `uint64_t system_clock_counter`,
# and the kernel warns that this structure «is not naturally aligned»: its
# fields aren't where 1.1's are. Read with these offsets it gave
# temperatures and clocks taken from the time counter's bytes, believable
# and false. It goes through `uninterpreted`, which says so, until a dump
# can check its table.
VERSIONS = {
    (1, 1): _V1_1,
    (1, 2): _V1_1,
    (1, 3): _V1_3,
    (2, 1): _V2_1,
    (2, 2): _V2_2,
    (2, 3): _V2_2,
    (2, 4): _V2_2,
    (3, 0): _V3_0,
}

# A field of all ones is «this chip doesn't measure it». It must be dropped
# before showing 65 535 degrees or a four-billion clock.
NO_DATA = {"H": 0xFFFF, "I": 0xFFFFFFFF, "Q": 0xFFFFFFFFFFFFFFFF}


@dataclass(frozen=True, slots=True)
class Metrics:
    """A telemetry snapshot, already in the model's units."""

    version: str = ""
    temp_edge_c: Optional[float] = None
    temp_hotspot_c: Optional[float] = None
    temp_memory_c: Optional[float] = None
    temp_vr_gfx_c: Optional[float] = None
    temp_vr_soc_c: Optional[float] = None
    temp_vr_mem_c: Optional[float] = None
    gfx_activity_percent: Optional[float] = None
    memory_activity_percent: Optional[float] = None
    video_activity_percent: Optional[float] = None
    socket_power_w: Optional[float] = None
    # An APU's graphics engine alone, without the CPU cores or the SoC.
    graphics_power_w: Optional[float] = None
    # The firmware's energy count, in units no header documents for these
    # versions, and the kernel's clock when the table was filled, in ns.
    energy_accumulator: Optional[int] = None
    clock_counter_ns: Optional[int] = None
    gfx_clock_hz: Optional[int] = None
    gfx_clock_average_hz: Optional[int] = None
    soc_clock_hz: Optional[int] = None
    memory_clock_hz: Optional[int] = None
    # The memory clock's average over the firmware's window.
    memory_clock_average_hz: Optional[int] = None
    fan_rpm: Optional[int] = None
    link_width: Optional[int] = None
    link_speed_gts: Optional[float] = None
    voltage_gfx_v: Optional[float] = None
    voltage_soc_v: Optional[float] = None
    voltage_memory_v: Optional[float] = None
    throttle_reasons: tuple[str, ...] = ()
    throttled: Optional[bool] = None
    # An APU's limits that are the whole chip's, processor and graphics.
    chip_throttle_reasons: tuple[str, ...] = ()
    # Whether an APU's package power is in the milliwatts the kernel takes it
    # in; None where the table can't tell.
    package_power_valid: Optional[bool] = None


def _apu_limits(flags: int) -> tuple[Optional[bool], tuple[str, ...], tuple[str, ...]]:
    """Whether an APU's graphics are held back, why, and the whole chip's
    limits, from the independent bits. The processor's own aren't the
    graphics'; one the kernel doesn't define could be anybody's."""
    own = _reasons(flags & _GRAPHICS_LIMITS)
    held: Optional[bool] = bool(own)
    if not own and flags & ~(_GRAPHICS_LIMITS | _CHIP_LIMITS | _OTHER_LIMITS):
        held = None
    return held, own, _reasons(flags & _CHIP_LIMITS)


def _independent(status: int, order: tuple[int, ...]) -> int:
    """A chip's own status, in the independent bits. What is past its list
    goes to a bit the kernel doesn't define."""
    flags = sum(1 << bit for place, bit in enumerate(order) if status & (1 << place))
    return flags | (1 << 63 if status >> len(order) else 0)


def parse(raw: bytes, family: Optional[int] = None) -> Optional[Metrics]:
    """None if the table is empty or of an unknown version. `family`:
    amdgpu's, for the one APU whose own status differs."""
    if len(raw) < 4:
        return None
    size, format_rev, content_rev = struct.unpack_from(HEADER, raw, 0)
    layout = VERSIONS.get((format_rev, content_rev))
    if layout is None:
        return None
    # The firmware itself says how long it is: if what was read falls short,
    # the table is cut and there's no telling which fields are good.
    usable = min(size, len(raw))

    def field(name: str) -> Optional[int]:
        if name not in layout:
            return None
        field_format, offset = layout[name]
        if offset + struct.calcsize(field_format) > usable:
            return None
        value = struct.unpack_from("<" + field_format, raw, offset)[0]
        return None if value == NO_DATA[field_format] else value

    mhz = lambda name: (lambda v: v * 1_000_000 if v else None)(field(name))
    def temperature(name: str) -> Optional[float]:
        """A temperature, whether in degrees or centidegrees.

        Told apart by the range, not the version: a GPU runs between 0 and
        125 degrees, so 4410 can't be degrees and 44 can't be centidegrees.
        Centidegrees come in versions 2.1 and 3.0, where the driver copies
        the firmware's value without dividing it by a hundred.

        Zero is no reading: the firmware writes it for the sensors the card
        doesn't have (the memory and the regulators on some Navi 14).
        """
        value = field(name)
        if not value:
            return None
        if value > 200:                  # no GPU reaches 200 degrees
            return round(value / 100, 1)
        return float(value)
    volts = lambda name: (lambda v: round(v / 1000, 3) if v else None)(field(name))
    percent = lambda name: (lambda v: float(v) if v is not None and v <= 100 else None)(field(name))

    # The chip-independent one goes first; the other only makes sense knowing
    # the ASIC underneath, and then the reason can't be named.
    flags, status = field("throttle_independent"), field("throttle_status")
    chip_reasons: tuple[str, ...] = ()
    if format_rev == 2:
        if flags is None and status is not None:
            flags = _independent(status, _VAN_GOGH_STATUS if family == VAN_GOGH_FAMILY else _APU_STATUS)
        throttled, reasons, chip_reasons = (None, (), ()) if flags is None else _apu_limits(flags)
    elif flags is None:
        throttled, reasons = None if status is None else bool(status), ()
    else:
        throttled, reasons = bool(flags), _reasons(flags)

    package = field("package_power")
    rails = sum(field(name) or 0 for name in ("rail_cpu", "rail_soc", "rail_gfx"))

    width = field("link_width")
    speed = field("link_speed")
    return Metrics(
        version=f"{format_rev}.{content_rev}",
        temp_edge_c=temperature("temp_edge"),
        temp_hotspot_c=temperature("temp_hotspot"),
        temp_memory_c=temperature("temp_mem"),
        temp_vr_gfx_c=temperature("temp_vr_gfx"),
        temp_vr_soc_c=temperature("temp_vr_soc"),
        temp_vr_mem_c=temperature("temp_vr_mem"),
        gfx_activity_percent=percent("gfx_activity"),
        memory_activity_percent=percent("memory_activity"),
        video_activity_percent=percent("video_activity"),
        socket_power_w=(lambda v: float(v) if v is not None else None)(field("socket_power")),
        graphics_power_w=(lambda v: round(v / 1000, 2) if v is not None else None)(
            field("graphics_power")),
        energy_accumulator=field("energy_accumulator"),
        clock_counter_ns=field("clock_counter"),
        gfx_clock_hz=mhz("gfx_clock"),
        gfx_clock_average_hz=mhz("gfx_clock_average"),
        soc_clock_hz=mhz("soc_clock"),
        memory_clock_hz=mhz("memory_clock"),
        memory_clock_average_hz=mhz("memory_clock_average"),
        fan_rpm=field("fan_rpm"),
        link_width=width or None,
        # In tenths of a gigatransfer: 160 is 16.0 GT/s.
        link_speed_gts=round(speed / 10, 1) if speed else None,
        voltage_gfx_v=volts("voltage_gfx"),
        voltage_soc_v=volts("voltage_soc"),
        voltage_memory_v=volts("voltage_mem"),
        throttle_reasons=reasons,
        throttled=throttled,
        chip_throttle_reasons=chip_reasons,
        package_power_valid=package * LEAST_OF_ITS_RAILS >= rails if package is not None and rails else None,
    )


def read(device: pathlib.Path | str, family: Optional[int] = None) -> Optional[Metrics]:
    """Read the table from a card's PCI node."""
    raw = raw_of(device)
    return parse(raw, family) if raw else None


def raw_of(device: pathlib.Path | str) -> Optional[bytes]:
    """The table as is, uninterpreted."""
    try:
        return pathlib.Path(device, "gpu_metrics").read_bytes() or None
    except OSError:
        return None


def uninterpreted(device: pathlib.Path | str) -> Optional[tuple[str, int]]:
    """The version and size of a table that exists and can't be read.

    None when there is no table or when it is understood. It lets the user
    be told that the card publishes telemetry this program doesn't interpret
    yet, rather than saying nothing, and puts the version in the report,
    which is where its offset table can come from without the part at hand.

    Interpreting a version with another's offsets gives no error, only
    believable wrong numbers: until a real dump can check it, it is said to
    be unread rather than guessed.
    """
    raw = raw_of(device)
    if not raw or len(raw) < 4:
        return None
    size, format_rev, content_rev = struct.unpack_from(HEADER, raw, 0)
    if (format_rev, content_rev) in VERSIONS:
        return None
    return f"{format_rev}.{content_rev}", min(size, len(raw))


def version_of(raw: bytes) -> Optional[str]:
    """A table's version, even when its content can't be interpreted."""
    if len(raw) < 4:
        return None
    _size, format_rev, content_rev = struct.unpack_from(HEADER, raw, 0)
    return f"{format_rev}.{content_rev}"


def _reasons(flags: int) -> tuple[str, ...]:
    """The reasons set, without repeats: several bits name the same thing."""
    seen: list[str] = []
    for bit, reason in THROTTLE_REASONS.items():
        if flags & (1 << bit) and reason not in seen:
            seen.append(reason)
    return tuple(seen)
