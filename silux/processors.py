"""Which processor a sensor or a thread is of, on a machine with several.

A core's number repeats from one processor to the next, and from one die to
the next within some: «Core 3» alone says nothing there. The kernel numbers
the dies on its own, from 0 (`topology_logical_die_id`), and that is the
number coretemp's devices and their «Package id N» carry, not the package's
own (drivers/hwmon/coretemp.c, `coretemp_device_add`, Linux 6.18).
"""

from __future__ import annotations

from typing import Mapping, Optional

# A die by what it is in: its package and its own number there.
Die = tuple[int, int]


def dies_in_order(dies: Mapping[int, Die]) -> Optional[list[Die]]:
    """The dies as the kernel numbers them, from each CPU's; None where that
    isn't certain.

    Since Linux 6.9 they go by their APIC id, which is by package and die
    (`topology_get_logical_id`, arch/x86/kernel/cpu/topology.c); before, as
    their first CPU came up (`topology_update_die_map`, smpboot.c). Both agree
    unless the machine started on a package that isn't the first."""
    by_number = sorted(set(dies.values()))
    by_first_cpu = list(dict.fromkeys(dies[cpu] for cpu in sorted(dies)))
    return by_number if by_number == by_first_cpu else None


def numbers(dies: Mapping[int, Die]) -> dict[int, int]:
    """Each processor's number, from 1, by its package's: «Processor 1» is the
    one with the lowest."""
    return {package: number for number, package
            in enumerate(sorted({package for package, _die in dies.values()}), 1)}
