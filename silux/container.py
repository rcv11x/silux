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

import pathlib
from typing import Optional

from . import sysroot

# What systemd writes for the container's own processes: its manager's name
# («lxc», «systemd-nspawn», «docker», «podman»…), by the container's systemd
# from its `container=`, or by systemd-nspawn for any init.
NAMED_BY = ("/run/systemd/container", "/run/host/container-manager")
# The marks Podman and Docker leave, looked at for being there and never
# opened: Podman's holds the container's name and id.
MARKS = (("/run/.containerenv", "podman"), ("/.dockerenv", "docker"))
# OpenVZ: its own folder in /proc, without the one its host has.
OPENVZ = ("/proc/vz", "/proc/bc")


def kind() -> Optional[str]:
    """The container's manager, as systemd names it; None outside one, or
    where nothing a user can read says so."""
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
    return next((manager for mark, manager in MARKS if _there(mark)), None)


def inside() -> bool:
    return kind() is not None


def _there(location: str) -> bool:
    return pathlib.Path(sysroot.path(location)).exists()
