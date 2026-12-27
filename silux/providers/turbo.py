"""Whether turbo is enabled.

It explains a puzzling gap: CPUID says the part reaches 4.3 GHz while the
kernel's ceiling is 2.9. Nearly always turbo is off in the firmware or the
driver, and that is worth saying.
"""

from __future__ import annotations

import dataclasses
import os
from typing import Optional

from .. import db, render, sysroot
from ..i18n import _
from ..model import Clocks, Need
from .base import Draft, Provider, is_virtual_machine, read_int, read_text

INTEL_PSTATE_NO_TURBO = "/sys/devices/system/cpu/intel_pstate/no_turbo"
CPUFREQ_BOOST = "/sys/devices/system/cpu/cpufreq/boost"
# Each policy's own switch, through its CPU's link. It is the one that rules
# (Linux v7.2, `drivers/cpufreq/cpufreq.c`): acpi-cpufreq's `set_boost` sets
# CPB_DIS in the HWCR of the policy's cores, and amd-pstate's policy at 0 is
# CPB_DIS set at boot (`amd_pstate_init_boost_support`), above which
# `amd_pstate_update` never goes. The global one can be 1 with every policy
# at 0.
POLICY_BOOST = "/sys/devices/system/cpu/cpu{cpu}/cpufreq/boost"
# The firmware's own lowest frequency, in MHz: not worked out from the base.
CPPC_LOWEST_FREQ = "/sys/devices/system/cpu/cpu{cpu}/acpi_cppc/lowest_freq"
# What that switch would add, for a driver with a table of frequencies. The
# switch is there with nothing behind it too: cpufreq-dt always has one, and
# lists here only what the device tree marks as `turbo-mode`
# (drivers/cpufreq/cpufreq-dt.c and freq_table.c, Linux 7.4).
BOOST_FREQUENCIES = "/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_boost_frequencies"
CPUINFO = "/proc/cpuinfo"
# The kernel's flags for a part with turbo: AMD's Core Performance Boost
# (CPUID 0x80000007 EDX bit 9) and Intel's Dynamic Acceleration (CPUID 6 EAX
# bit 1). Read from /proc/cpuinfo rather than CPUID because dumps carry that
# file but not those two leaves.
TURBO_FLAGS = ("cpb", "ida")


def _turbo_supported() -> Optional[bool]:
    """Whether the part has turbo, from the kernel's flags; None without them
    (not x86)."""
    for line in (read_text(CPUINFO) or "").splitlines():
        key, _sep, value = line.partition(":")
        if key.strip() == "flags":
            return any(flag in value.split() for flag in TURBO_FLAGS)
    return None


def turbo_state(draft: Draft, flags: Optional[bool]) -> tuple[Optional[bool], Optional[bool]]:
    """Whether the part has turbo and whether it is on, each None when not
    known. `flags`, `_turbo_supported`'s. The one decision for every
    provider: the clocks' asked before this one had run, and called a part
    without turbo one that hides its turbo's ceiling."""
    enabled = None
    if (value := read_int(INTEL_PSTATE_NO_TURBO)) is not None:
        enabled = value == 0
    elif (value := read_int(CPUFREQ_BOOST)) is not None:
        enabled = value == 1
    # A virtual CPU's flags come from the hypervisor, not the host's part.
    supported = None if is_virtual_machine(draft) else flags
    brands = {entry.get("brand") for entry in draft.types.values() if entry.get("brand")}
    if supported is False and brands and all(db.amd_turbo(b) is True for b in brands):
        # AMD lists a boost clock for this model: the firmware takes the
        # flag away when it switches Core Performance Boost off. Off, not
        # missing.
        supported = True
        enabled = False
    if enabled is None and supported:
        # Some parts without turbo set the flag anyway. With no boost
        # control from the kernel to say otherwise, the maker's
        # specifications decide.
        if brands and all(db.amd_turbo(brand) is False for brand in brands):
            supported = False

    if supported is False:
        # intel_pstate writes no_turbo=1 on a part without turbo: there is
        # nothing to have switched off.
        enabled = None
    return supported, enabled


def policies_boost(cpus) -> Optional[bool]:
    """Whether turbo is on in the policies of these CPUs (`POLICY_BOOST`):
    True if in all, False if in none, None if they differ or none says."""
    said = {read_int(POLICY_BOOST.format(cpu=cpu)) for cpu in cpus} - {None}
    return said.pop() == 1 if len(said) == 1 else None


def type_turbo(enabled: Optional[bool], cpus) -> Optional[bool]:
    """A type's turbo, from the machine's (`turbo_state`) and its policies':
    on only where every policy of its CPUs has it on. Policies that differ
    don't make it on or off for the whole type: nothing is said."""
    if enabled is False or not any(
            os.path.exists(sysroot.path(POLICY_BOOST.format(cpu=cpu))) for cpu in cpus):
        return enabled
    policies = policies_boost(cpus)
    if policies is False:
        return False
    return enabled if policies else None


def _switch_of_nothing(cpus) -> bool:
    """Whether these CPUs' turbo switch has no frequency to add: the kernel
    lists them, and the list is empty."""
    listed = [read_text(BOOST_FREQUENCIES.format(cpu=cpu)) for cpu in cpus]
    return any(text is not None for text in listed) and not any(listed)


class TurboState(Provider):
    name = "turbo"
    provides = "cpu.clocks.turbo_enabled"
    # Not static: desktop power profiles toggle turbo at any time, and the
    # frequency ceiling moves with it.
    static = False

    def __init__(self) -> None:
        # The part doesn't change; read once.
        self._supported: Optional[bool] = None
        self._supported_read = False

    def available(self) -> bool:
        return (os.path.exists(sysroot.path(INTEL_PSTATE_NO_TURBO))
                or os.path.exists(sysroot.path(CPUFREQ_BOOST))
                or os.path.exists(sysroot.path(CPUINFO)))

    def collect(self, draft: Draft) -> None:
        if not self._supported_read:
            self._supported, self._supported_read = _turbo_supported(), True
        supported, enabled = turbo_state(draft, self._supported)
        if enabled is not None or supported is not None:
            for entry in draft.types.values():
                clocks: Clocks = entry.get("clocks") or Clocks()
                own = (type_turbo(enabled, entry.get("cpus") or (0,))
                       if supported is not False else None)
                # Only without the flags that say whether the part has turbo:
                # acpi-cpufreq leaves the list empty on one that has.
                if self._supported is None and _switch_of_nothing(entry.get("cpus") or (0,)):
                    own = None
                entry["clocks"] = dataclasses.replace(clocks, turbo_enabled=own,
                                                      turbo_supported=supported)
        # No note of turbo's state: it shows next to the clocks, and since it
        # follows the power profile, a footnote would keep coming and going.
        _base_set_by_hand(draft)


# Between the firmware's base and the maker's, more than CPPC's own rounding
# (3401 for 3400): a base set by hand in the BIOS.
CHANGED_BASE_HZ = 50_000_000


def _factory_clocks(entry: dict) -> Optional[tuple[int, Optional[int]]]:
    """An AMD model's base and boost as AMD lists them, in hertz."""
    if entry.get("vendor") != "AMD":
        return None
    row = db.amd_model(entry.get("brand") or "")
    if not row or not row.get("base_mhz"):
        return None
    boost = row.get("boost_mhz")
    return row["base_mhz"] * 1_000_000, boost * 1_000_000 if boost else None


def _base_set_by_hand(draft: Draft) -> None:
    """An AMD whose firmware base isn't AMD's: the kernel works its maximum
    out from that base (amd-pstate scales it by a fixed figure), so neither
    it nor the part's ceiling are the processor's. They go, and the note says
    the base, AMD's and AMD's boost. The minimum goes too unless it is the
    firmware's own lowest frequency, as older amd-pstate gives it."""
    if is_virtual_machine(draft):
        return
    for entry in draft.types.values():
        clocks: Clocks = entry.get("clocks") or Clocks()
        factory = _factory_clocks(entry)
        if not factory or not clocks.base_hz or abs(clocks.base_hz - factory[0]) < CHANGED_BASE_HZ:
            continue
        kernel_max = clocks.max_hz or clocks.max_turbo_hz
        cpus = entry.get("cpus") or (0,)
        lowest_mhz = read_int(CPPC_LOWEST_FREQ.format(cpu=cpus[0]))
        from_the_firmware = lowest_mhz is not None and clocks.min_hz == lowest_mhz * 1_000_000
        entry["clocks"] = dataclasses.replace(clocks, max_hz=None, max_turbo_hz=None,
                                              min_hz=clocks.min_hz if from_the_firmware else None,
                                              factory_base_hz=factory[0],
                                              factory_boost_hz=factory[1])
        hint = _("prov.cppc.basechanged.hint").format(
            kernel=render.hz(kernel_max) if kernel_max else render.DASH,
            boost=render.hz(factory[1]) if factory[1] else render.DASH)
        if clocks.turbo_enabled is False:
            hint = f"{hint} {_('prov.cppc.basechanged.noturbo')}"
        draft.note("cpu.clocks.max_hz", Need.HARDWARE,
                   _("prov.cppc.basechanged").format(base=render.hz(clocks.base_hz),
                                                     factory=render.hz(factory[0])),
                   hint, key="prov.cppc.basechanged")
        return
