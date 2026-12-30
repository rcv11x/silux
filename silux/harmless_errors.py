"""The kernel's messages at error level that aren't a fault.

The kernel writes some notices at its error level: a server processor's
feature this machine doesn't have, a module it was told not to load. Read as
errors, a machine with nothing wrong has «2 errors».

A message gets in this table only if the kernel's own code shows it can't
mean a fault, wherever it is printed, with the file, the function and the
version it was read in. When in doubt it stays out, and is shown as an error.
Each pattern is the whole message, from its subsystem's prefix to its last
character: with another reason, another ending or the older kernels' wording,
it is an error. Only where the kernel's own code ends it with a version and a
date (`_HARMLESS_WITH_A_NAME`) is the ending left open.

`providers.system.group_errors` joins the messages that differ only in their
numbers and keeps the first. So no pattern here may hold an error code: one
with another code could be hidden behind it.

Left out on purpose, though they often mean nothing:
- «x86/cpu: VMX (outside TXT) disabled by BIOS»: virtual machines won't work
  until it is turned on, and that is worth knowing.
- «amdgpu: Overdrive is enabled, …»: the commit that added it (b472b8d829c1)
  says it may compromise stability.
- «usb 1-5: 1:1: cannot get freq at ep 0x82»: many devices don't answer that
  (`set_sample_rate_v1`, sound/usb/clock.c), but one that is failing doesn't
  either, and the message doesn't say which.
- «logitech-djreceiver …: logi_dj_recv_query_paired_devices error:-32»: the
  first try may fail with a KVM switch, and the driver retries it later
  (logi_dj_probe, drivers/hid/hid-logitech-dj.c). Since commit ca389a55d8b2
  the retry failing writes the very same line, and then a mouse or keyboard
  the driver doesn't know yet may not answer.
"""

from __future__ import annotations

import re
from typing import Iterable, Optional

# Pattern → its reason, which `render.harmless_reason` words. All read in
# Linux 7.3 and the same in 7.4.
_HARMLESS = (
    # arch/x86/virt/vmx/tdx/tdx.c, tdx_enable(): there is no TDX to turn on
    # (X86_FEATURE_TDX_HOST_PLATFORM), AMD's processors included, and it
    # returns before touching anything. Which of the two, that the machine
    # hasn't it or that the BIOS has it off, the kernel doesn't say. Where it
    # is on and tdx_init() failed («initialization failed: …»), this line
    # comes after that one, and then it isn't harmless (`split`).
    (re.compile(r"virt/tdx: TDX not supported by the host platform"), "tdx"),
    # arch/x86/kernel/cpu/feat_ctl.c, init_ia32_feat_ctl(): the firmware left
    # SGX off, and all the kernel does is clear that one feature. Commit
    # 7678a53a1688 worded it so because it confused those reading the log.
    (re.compile(r"x86/cpu: SGX disabled or unsupported by BIOS\."), "sgx"),
    # kernel/module/main.c, early_mod_check(): only for the modules named in
    # `module_blacklist=`, on the kernel's command line
    # (Documentation/admin-guide/kernel-parameters.txt). The speaker's only:
    # without another module something may well not work.
    (re.compile(r"Module pcspkr is blacklisted"), "pcspkr"),
    # arch/x86/kvm/svm/svm.c, __kvm_is_svm_supported(): AMD's module, loaded
    # on another maker's processor, whose own is another module. On an AMD one
    # without virtualization the message is another («SVM not supported …»).
    (re.compile(r"kvm_amd: CPU \d+ isn't AMD or Hygon"), "kvm_amd"),
)

# The same, with an ending that changes from one machine to another and can
# name somebody: it doesn't leave the machine (`kernel_messages` has them too).
_HARMLESS_WITH_A_NAME = (
    # NVIDIA's open-gpu-kernel-modules (main branch, December 2026),
    # kernel-open/nvidia/nv.c, nvidia_init_module(): its version, at its error
    # level each time it loads. It gets there only with a card started; with
    # none it leaves before, and one that fails has a message of its own. The
    # ending says who built the module and where.
    (re.compile(r"NVRM: loading NVIDIA UNIX Open Kernel Module for (?:x86_64|aarch64)  [^\n]+"),
     "nvrm"),
)

# The same, but only on some makers' processors: on another's, or on one not
# known, it is an error. By the `vendor_id` of /proc/cpuinfo.
_HARMLESS_ON = (
    # arch/x86/kvm/vmx/vmx.c, __kvm_is_vmx_supported() (Linux 7.0): Intel's
    # module, loaded on a processor that has AMD's virtualization, SVM, and
    # never VMX. On an Intel one, or on VIA's and Zhaoxin's, which have VMX,
    # the same line says that it is missing.
    (re.compile(r"kvm_intel: VMX not supported by CPU \d+"), "kvm_intel",
     frozenset({"AuthenticAMD", "HygonGenuine"})),
)


def names_nobody(message: str) -> bool:
    """Whether it is one that isn't a fault and is the same everywhere: it
    can leave the machine as it is."""
    return any(pattern.fullmatch(message) for pattern, _why in _HARMLESS)


def reason(message: str, cpu_vendor_id: Optional[str] = None) -> Optional[str]:
    """Why this message isn't a fault on a processor of this maker, as a key;
    None for an error."""
    for pattern, why in _HARMLESS + _HARMLESS_WITH_A_NAME:
        if pattern.fullmatch(message):
            return why
    for pattern, why, vendors in _HARMLESS_ON:
        if cpu_vendor_id in vendors and pattern.fullmatch(message):
            return why
    return None


def split(groups: Iterable[tuple[str, int]], cpu_vendor_id: Optional[str] = None,
          ) -> tuple[tuple[tuple[str, int], ...], tuple[tuple[str, int, str], ...]]:
    """The kernel's messages (`System.kernel_errors`) in two: the errors, as
    they came, and those that aren't a fault, each with its reason. TDX's
    isn't one next to another error of its own: it is on, and it failed."""
    groups = tuple(groups)
    tdx_failed = any(message.startswith("virt/tdx: ") and reason(message) is None
                     for message, _times in groups)
    errors, harmless = [], []
    for message, times in groups:
        why = reason(message, cpu_vendor_id)
        if why is None or (why == "tdx" and tdx_failed):
            errors.append((message, times))
        else:
            harmless.append((message, times, why))
    return tuple(errors), tuple(harmless)
