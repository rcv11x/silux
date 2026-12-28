"""The processor's identity on ARM, which has no CPUID.

The kernel publishes what MIDR_EL1 says: who designed the core, which core
it is and its revision. That gives the name («ARM Cortex-A55 r0p0»), the
aarch64 stand-in for a brand string, which ARM silicon doesn't carry.

The rest has no equivalent and isn't faked: no x86-style family or model,
no brand string, no socket. There are instruction-set flags («Features»).
Which machine it is, a device tree or the DMI say (`devicetree`, `dmi`).
"""

from __future__ import annotations

import contextlib
import os
import pathlib
import re
from typing import Optional

from .. import db, features, rawcpuid, sysroot
from ..i18n import _
from ..model import Need
from . import devicetree
from .base import Draft, Provider, read_int, read_text
from .dmi import SYS_DMI

CPUINFO = "/proc/cpuinfo"
SYS_CPU = "/sys/devices/system/cpu"


def is_arm() -> bool:
    return features.is_arm(rawcpuid.machine())


def _cpuinfo() -> list[dict[str, str]]:
    """/proc/cpuinfo's blocks, one per logical CPU, in order.

    On aarch64 each carries the four MIDR fields. On big.LITTLE they differ,
    which is how each CPU's core is told apart.
    """
    try:
        raw = pathlib.Path(sysroot.path(CPUINFO)).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    blocks, current = [], {}
    for line in raw.splitlines():
        if not line.strip():
            if current:
                blocks.append(current)
                current = {}
            continue
        if ":" not in line:
            continue
        key, _sep, value = line.partition(":")
        current[key.strip()] = value.strip()
    if current:
        blocks.append(current)
    return blocks


def _integer(block: dict[str, str], key: str) -> Optional[int]:
    raw = block.get(key)
    if not raw:
        return None
    try:
        return int(raw, 16) if raw.startswith("0x") else int(raw)
    except ValueError:
        return None


def midr_by_cpu() -> dict[int, tuple[Optional[int], Optional[int]]]:
    """Each logical CPU's (implementer, part), which tells big cores from
    little ones without Intel's hybrid PMUs."""
    out: dict[int, tuple[Optional[int], Optional[int]]] = {}
    for block in _cpuinfo():
        index = _integer(block, "processor")
        if index is None:
            continue
        out[index] = (_integer(block, "CPU implementer"),
                          _integer(block, "CPU part"))
    return out


def core_types(cpus: tuple[int, ...]) -> dict[str, list[int]]:
    """Split an ARM's CPUs by the core each one is, the big ones first.

    Empty unless there is more than one core type (not ARM, or a single-type
    ARM), and then the usual split stands.
    """
    if not is_arm():
        return {}
    midr = midr_by_cpu()
    groups: dict[tuple, list[int]] = {}
    for cpu in cpus:
        identity = midr.get(cpu)
        if identity is None or identity == (None, None):
            return {}                     # incomplete: no guessing
        groups.setdefault(identity, []).append(cpu)
    if len(groups) < 2:
        return {}

    # Which ones are the big ones is the kernel's to say: what each CPU gets
    # done, 1024 for the most capable (`cpu_capacity`, from the device tree or
    # the firmware's CPPC; drivers/base/arch_topology.c, 7.4). Not the part
    # number: on a Snapdragon the Gold cores are 0x802 and the Silver 0x803.
    # Without it, or with the same for all, nothing is said to be big: each
    # type goes by its core's name, in the kernel's order.
    capacity = {key: max((read_int(f"{SYS_CPU}/cpu{cpu}/cpu_capacity") or 0) for cpu in members)
                for key, members in groups.items()}
    known = all(capacity.values()) and len(set(capacity.values())) == len(groups)
    order = sorted(groups, key=capacity.__getitem__, reverse=True) if known else list(groups)
    names = ["performance", "efficiency"] if known and len(order) == 2 else [
        f"nucleo{i}" for i in range(len(order))]
    return {names[i]: groups[key] for i, key in enumerate(order)}


def _midr(cpu: int, block: dict[str, str]) -> Optional[int]:
    """The whole MIDR_EL1, as arm64 publishes it since Linux 4.7, or put
    together from /proc/cpuinfo's four fields. The one missing there, the
    architecture, is 0xf on every core with this register's scheme
    (arch/arm64/include/asm/cputype.h, MIDR_CPU_MODEL)."""
    if raw := read_text(f"{SYS_CPU}/cpu{cpu}/regs/identification/midr_el1"):
        with contextlib.suppress(ValueError):
            return int(raw, 16)
    fields = [_integer(block, f"CPU {name}") for name in ("implementer", "variant", "part",
                                                          "revision")]
    if None in fields:
        return None
    implementer, variant, part, revision = fields
    return implementer << 24 | variant << 20 | 0xF << 16 | part << 4 | revision


# Without CPUID, what tells a virtual machine is the machine its hypervisor
# makes up: SMBIOS's maker, with its product where the maker makes real ones
# too (systemd's table, src/basic/virt.c, `detect_vm_dmi_vendor`), or QEMU's
# device tree (hw/arm/virt.c).
HYPERVISORS = (
    ("Microsoft Corporation", "Virtual Machine", "Hyper-V"),
    ("QEMU", "", "QEMU"), ("VMware", "", "VMware"), ("Parallels", "", "Parallels"),
    ("Apple Inc.", "Apple Virtualization", "Apple Virtualization"),
    ("Amazon EC2", "", "Amazon EC2"),
)
# What Amazon names its machines with no hypervisor: «m7g.metal».
WITHOUT_ONE = ".metal"


def hypervisor() -> Optional[str]:
    """Who makes the virtual machine this is, or None if nothing says it is
    one."""
    maker = read_text(f"{SYS_DMI}/sys_vendor") or ""
    product = read_text(f"{SYS_DMI}/product_name") or ""
    for its_maker, its_product, name in HYPERVISORS:
        if (maker.startswith(its_maker) and product.startswith(its_product)
                and WITHOUT_ONE not in product):
            return name
    return "QEMU" if "linux,dummy-virt" in devicetree.compatible() else None


class ArmIdentity(Provider):
    """Fills each core type's identity from /proc/cpuinfo."""

    name = "arm-cpuinfo"
    provides = "cpu.identity"
    static = True

    def available(self) -> bool:
        return is_arm() and os.path.exists(sysroot.path(CPUINFO))

    def unavailable_reason(self):
        return None          # on x86 nothing is missing: CPUID covers it

    def collect(self, draft: Draft) -> None:
        blocks = _cpuinfo()
        if not blocks:
            return
        draft.capabilities.add("arm-cpuinfo")
        # CPUID already noted it doesn't exist here; the identity does, read
        # another way.
        draft.resolve("cpu.identity")

        by_cpu = midr_by_cpu()
        for key, entry in draft.types.items():
            cpus = entry.get("cpus") or [0]
            implementer, part = by_cpu.get(cpus[0], (None, None))
            own = [b for b in blocks if _integer(b, "processor") in cpus] or blocks[:1]
            self._fill(entry, own, implementer, part)
            if (under := hypervisor()) is not None:
                entry.update(in_virtual_machine=True, hypervisor=under)
        draft.note("cpu.cpuid", Need.PLATFORM, _("prov.arm.nocpuid"),
                   _("prov.arm.nocpuid.hint"))

    # -- internals ----------------------------------------------------------

    @staticmethod
    def _fill(entry: dict, blocks: list[dict[str, str]],
              implementer: Optional[int], part: Optional[int]) -> None:
        """`blocks`: /proc/cpuinfo's of its CPUs, the first one's first."""
        block = blocks[0]
        # The generated database carries libcpuid's MIDR table, with each
        # core's codename and process node.
        identity = (db.identify_arm(implementer, part)
                     if None not in (implementer, part) else {})
        vendor = identity.get("vendor")
        core = identity.get("part_name")
        variant = _integer(block, "CPU variant")
        revision = _integer(block, "CPU revision")

        # rXpY is how ARM names silicon revisions, and how its errata refer
        # to them.
        stepping = (f"r{variant}p{revision}"
                if variant is not None and revision is not None else None)
        # Cores of one design may be of several: a Snapdragon X Plus has four
        # Oryon r2p1 and six r1p1. The name can't say one of them for all.
        midrs: dict[int, list[int]] = {}
        for one in blocks:
            cpu = _integer(one, "processor")
            if cpu is not None and (midr := _midr(cpu, one)) is not None:
                midrs.setdefault(midr, []).append(cpu)
        if len(midrs) > 1:
            stepping = None
            entry["midrs"] = tuple((midr, tuple(cpus)) for midr, cpus in midrs.items())

        entry.update(
            vendor=vendor,
            vendor_id=f"0x{implementer:02x}" if implementer is not None else None,
            brand=" ".join(p for p in (vendor, core, stepping) if p) or None,
            codename=identity.get("codename"),
            technology=_node(implementer, identity.get("technology")),
            architecture=rawcpuid.machine(),
            # ARM's counterpart of the CPUID signature, in a field of its own:
            # whoever finds a `signature` takes it that CPUID answered.
            midr=_midr(_integer(block, "processor") or 0, block),
            features=_flags(block),
        )
        if core:
            entry["label"] = core
        if core is None and part is not None:
            entry["brand"] = " ".join(
                p for p in (vendor,
                            _("cpu.arm.core").format(id=f"0x{part:03x}"),
                            stepping) if p)


# Arm designs cores and makes no chip: each maker prints them in its own node.
ARM_LTD = 0x41


def _node(implementer: Optional[int], technology: Optional[str]) -> Optional[str]:
    """The chip's process node, where the core tells it. The table gives an
    Arm design every node it was ever made in («28-10 nm» for a Cortex-A53):
    which one is this chip's, it doesn't say."""
    if implementer == ARM_LTD or not technology or re.search(r"\d-\d", technology):
        return None
    return technology


def _flags(block: dict[str, str]) -> tuple[str, ...]:
    raw = block.get("Features") or block.get("flags") or ""
    # As the kernel names them; display names are render's job.
    return tuple(f for f in re.split(r"\s+", raw) if f)
