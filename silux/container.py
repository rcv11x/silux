"""Whether Silux runs in a container, and which, from what any user can
read: the files `systemd-detect-virt --container` looks at (systemd 258,
src/basic/virt.c, `detect_container`), read through the sysroot so that a
dump answers for its own machine.

Names as systemd's: what its table doesn't know is «container-other»
(`KNOWN`). Two tools on top of Podman or Docker go by their own names,
Toolbx and Distrobox, and Flatpak, which names itself, keeps its name.

Left out on purpose:
- PID 1's environment (`container=`), which systemd reads as a last resort:
  only root can read it outside a container, and inside one it may hold
  secrets that a dump copies (a dump keeps every file Silux opens);
- WSL, which systemd also calls a container: it's a virtual machine of its
  own (the processor says so), and its distributions' PID namespace would
  pass for an unnamed container. Looked for first, and not called one.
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
ENGINES = frozenset(name for _mark, name in MARKS)
# The tools that run a whole distribution in a Podman or Docker container,
# by the empty file each one leaves, looked at first and in this order.
# Distrobox's distrobox-init writes /.containersetupdone once it has set the
# container up (from 1.6; /run/.containersetupdone before), and also touches
# /run/.toolboxenv for Toolbx's tools: so Distrobox goes first. Toolbx leaves
# /run/.toolbxenv (0.4, toolbox-create(1)) and /run/.toolboxenv (before, and
# kept «for legacy compatibility»). /.containersetupdone survives a `podman
# commit`: an image made from a Distrobox, run by Podman alone, still says
# Distrobox.
TOOLS = (("/.containersetupdone", "distrobox"), ("/run/.containersetupdone", "distrobox"),
         ("/run/.toolbxenv", "toolbx"), ("/run/.toolboxenv", "toolbx"))
# systemd's container names (src/basic/virt.c, container_table, systemd
# 258), and Flatpak's, which names itself in /run/host/container-manager.
# Any other name in those files is «container-other», as systemd says it.
KNOWN = frozenset({"lxc", "lxc-libvirt", "systemd-nspawn", "docker", "podman", "rkt",
                   "proot", "pouch", "flatpak"})
# WSL's kernel names itself in its release (systemd's detect_container
# looks here first).
OSRELEASE = "/proc/sys/kernel/osrelease"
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
    if _in_wsl():
        return None
    if tool := next((name for mark, name in TOOLS if _there(mark)), None):
        return tool
    if _there(OPENVZ[0]) and not _there(OPENVZ[1]):
        return "openvz"
    marked = next((manager for mark, manager in MARKS if _there(mark)), None)
    for name in NAMED_BY:
        try:
            with open(sysroot.path(name), encoding="utf-8") as handle:
                said = handle.readline().strip()
        except (OSError, UnicodeDecodeError):
            continue
        if said == "oci":
            # As systemd's translate_name: an OCI runtime, by its marks.
            return marked or "container-other"
        if marked and said in ENGINES:
            # Ubuntu's official image carries the file with «docker» in it,
            # whoever runs it. The mark is written by the engine as it starts.
            return marked
        if said:
            return said if said in KNOWN else "container-other"
    if marked:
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


def _in_wsl() -> bool:
    """WSL's kernel, by its release («…-microsoft-standard-WSL2»), as
    systemd's detect_container looks first."""
    try:
        with open(sysroot.path(OSRELEASE), encoding="utf-8") as handle:
            release = handle.readline().lower()
    except (OSError, UnicodeDecodeError):
        return False
    return "microsoft" in release or "wsl" in release
