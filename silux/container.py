"""Whether Silux runs in a container, and which, from what any user can
read: the files `systemd-detect-virt --container` looks at (systemd 258,
src/basic/virt.c, `detect_container`), read through the sysroot so that a
dump answers for its own machine.

Left out on purpose:
- PID 1's environment (`container=`), which systemd reads as a last resort:
  only root can read it outside a container, and inside one it may hold
  secrets that a dump copies (a dump keeps every file Silux opens);
- WSL and proot, which systemd also calls containers: neither shares the
  kernel of a machine Silux could ask to load a driver on.
"""

from __future__ import annotations

import os
import pathlib
from typing import Optional

from . import sysroot

# What a container's processes are told, in systemd's order: the manager's
# name («systemd-nspawn», «flatpak»…) its manager writes whatever the init,
# and the one the container's own systemd writes from its `container=`
# («lxc», «docker», «podman»…).
NAMED_BY = ("/run/host/container-manager", "/run/systemd/container")
# The marks Podman and Docker leave, looked at for being there and never
# opened: Podman's holds the container's name and id.
MARKS = (("/run/.containerenv", "podman"), ("/.dockerenv", "docker"))
# The tools that run a whole distribution in a Podman or Docker container,
# by the empty file each one leaves, looked at first: Toolbx's
# (toolbox-create(1): «identified by … the /run/.toolboxenv file») and the
# one distrobox-init writes once it has set the container up.
TOOLS = (("/run/.toolboxenv", "toolbx"), ("/run/.containersetupdone", "distrobox"))
# OpenVZ: its own folder in /proc, without the one its host has.
OPENVZ = ("/proc/vz", "/proc/bc")
# systemd's last resort: a PID namespace that isn't the machine's first one,
# whose inode the kernel fixes (PROC_PID_INIT_INO, include/linux/proc_ns.h).
# It takes an LXC without systemd inside, and any sandbox of its own.
PID_NAMESPACE = "/proc/self/ns/pid"
FIRST_PID_NAMESPACE = "pid:[4026531836]"


def kind() -> Optional[str]:
    """The container's manager, as systemd names it; None outside one, or
    where nothing a user can read says so. Toolbx and Distrobox by their own
    names, not their engine's."""
    if tool := next((name for mark, name in TOOLS if _there(mark)), None):
        return tool
    if _there(OPENVZ[0]) and not _there(OPENVZ[1]):
        return "openvz"
    for name in NAMED_BY:
        try:
            with open(sysroot.path(name), encoding="utf-8") as handle:
                said = handle.readline().strip()
        except (OSError, UnicodeDecodeError):
            continue
        if said:
            return said
    if marked := next((manager for mark, manager in MARKS if _there(mark)), None):
        return marked
    try:
        namespace = os.readlink(sysroot.path(PID_NAMESPACE))
    except OSError:
        return None
    # As systemd names a container it can't tell the manager of.
    return "container-other" if namespace != FIRST_PID_NAMESPACE else None


def inside() -> bool:
    return kind() is not None


def _there(location: str) -> bool:
    return pathlib.Path(sysroot.path(location)).exists()
