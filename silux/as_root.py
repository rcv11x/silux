"""Silux as root: only an environment it chose.

As root, Silux trusted all it inherited, and with `sudo -E`, `su` without a
dash or `doas` with keepenv that is the user's: PYTHONPATH and the user's
site-packages load code, the drivers' variables (VK_ICD_FILENAMES,
LIBVA_DRIVERS_PATH…) load libraries, SSL_CERT_FILE adds authorities, PATH
picks the programs it runs and HOME where it writes. Whatever runs as the
user could then run as root the next time Silux does.

So as root it starts again, before anything else, with a list of what it
keeps: the terminal's and the language's, a fixed PATH and root's own
HOME. The AppImage's AppRun does the same in shell before Python starts
(tools/build_appimage.py), and what it sets for itself afterwards is let
through here only when it is that AppImage's.

What acts as the interpreter starts (PYTHONPATH, the user's site, a
PYTHONPYCACHEPREFIX) has acted by the time Python code runs: starting again
clean undoes it for all that follows, not for the start itself. The AppImage
cleans in shell before Python starts; from pip or the source, root's own
environment (`sudo` without -E, `su -`) is what keeps that start clean too,
as SECURITY.md says. Standard library only.
"""

from __future__ import annotations

import os
import pwd
import sys
from typing import Mapping, Optional

# The PATH of every program Silux runs as root: the system's, nobody's.
PATH = "/usr/sbin:/usr/bin:/sbin:/bin"
# What is kept, as it came: the terminal, the language, the AppImage's own
# names, and what a shell sets by itself.
KEPT = frozenset((
    "TERM", "LANG", "LANGUAGE", "NO_COLOR", "COLUMNS", "LINES",
    "APPIMAGE", "APPDIR", "ARGV0", "OWD", "PWD", "OLDPWD", "SHLVL", "_",
    # Who became root, read only to cover that person in the report
    # (`privacidad.person`) where there is no login uid: a forged one can
    # only point the covering at another account.
    "SUDO_UID", "SUDO_GID", "SUDO_USER", "PKEXEC_UID", "DOAS_USER"))
KEPT_PREFIXES = ("LC_",)
# Kept only without a path or a format in them, as sudo's env_check keeps
# them (sudoers(5)): LANGUAGE=/folder makes gettext load its catalogue from
# there, and LC_ALL=/folder makes glibc load locale data it trusts.
CHECKED = frozenset(("TERM", "LANG", "LANGUAGE"))
# What the AppRun sets after it cleaned the environment, kept only when it
# points into the AppImage that is running (`_appimage`): the folder itself,
# paths inside it, or a «1» where that is what it sets.
APPRUN_FOLDER = "SILUX_APPDIR"
APPRUN_FLAGS = frozenset(("PYTHONNOUSERSITE", "PYTHONSAFEPATH"))
APPRUN_PATHS = frozenset(("PYTHONHOME", "PYTHONPATH", "LD_LIBRARY_PATH", "QT_PLUGIN_PATH",
                          "QT_QPA_PLATFORM_PLUGIN_PATH"))
# Silux reading a dump instead of this machine: as root, never.
SYSROOT = "SILUX_SYSROOT"


def is_root() -> bool:
    return os.geteuid() == 0


def root_home() -> str:
    try:
        return pwd.getpwuid(0).pw_dir or "/root"
    except KeyError:
        return "/root"


def clean(environ: Mapping[str, str]) -> dict[str, str]:
    """The environment Silux runs with as root: what it keeps of `environ`,
    a fixed PATH and root's own HOME."""
    kept = {name: value for name, value in environ.items()
            if (name in KEPT or name.startswith(KEPT_PREFIXES)) and _harmless(name, value)}
    # And the folder Silux runs from, already the one its code comes from:
    # from a checkout it is found nowhere else, as its children find it.
    kept.update(PATH=PATH, HOME=root_home(), PYTHONPATH=_own_folder())
    return kept


def _harmless(name: str, value: str) -> bool:
    if name in CHECKED or name.startswith(KEPT_PREFIXES):
        return "/" not in value and "%" not in value
    return True


def _own_folder() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _appimage(environ: Mapping[str, str]) -> Optional[str]:
    """The AppImage this interpreter runs from, if the AppRun said so and it
    is true: its folder is the interpreter's own (`usr/bin/python3` in it),
    which no variable can change."""
    folder = environ.get(APPRUN_FOLDER)
    if not folder:
        return None
    try:
        own = os.path.realpath(os.path.join(os.path.dirname(sys.executable), "..", ".."))
    except OSError:
        return None
    # An AppImage's folder has its AppRun: /usr/bin/python3 makes /usr «its
    # own» too.
    if os.path.realpath(folder) != own or not os.path.isfile(os.path.join(own, "AppRun")):
        return None
    return own


def _inside(value: str, folder: str) -> bool:
    """Every entry of a path list inside `folder`, none empty or relative:
    a relative one is wherever whoever reads it stands."""
    entries = value.split(":")
    return all(os.path.isabs(entry) and os.path.realpath(entry).startswith(folder + os.sep)
               for entry in entries)


def _apprun_own(environ: Mapping[str, str]) -> dict[str, str]:
    """What the AppRun set for itself, when it is this AppImage's."""
    appimage = _appimage(environ)
    if not appimage:
        return {}
    return {name: value for name, value in environ.items()
            if (name == APPRUN_FOLDER and value == appimage)
            or (name in APPRUN_FLAGS and value == "1")
            or (name in APPRUN_PATHS and _inside(value, appimage))}


def unexpected(environ: Mapping[str, str]) -> list[str]:
    """The variables `environ` has that Silux as root wouldn't: besides
    what it keeps, the AppRun's own when they are this AppImage's."""
    wanted = clean(environ)
    own = _apprun_own(environ)
    extra = [name for name, value in environ.items()
             if wanted.get(name) != value and own.get(name) != value]
    return sorted(extra + [name for name in ("PATH", "HOME") if name not in environ])


# What container runtimes leave: Docker's and Podman's marks, and the file
# systemd writes in any container it knows (an LXC of Proxmox's included,
# which leaves neither of the others).
CONTAINER_MARKS = ("/.dockerenv", "/run/.containerenv", "/run/systemd/container")
# The uid map of a process in the system's own user namespace: every uid,
# mapped to itself. Anything else is root of a namespace, not of the machine.
WHOLE_UID_MAP = ("0", "0", "4294967295")


def in_container() -> bool:
    """Whether this runs in a container or a user namespace: as root there,
    the machine's disks and kernel may be the host's."""
    if any(os.path.exists(mark) for mark in CONTAINER_MARKS):
        return True
    # What LXC, systemd-nspawn and others set for the container's first
    # process, with or without systemd inside.
    try:
        with open("/proc/1/environ", "rb") as handle:
            if any(entry.startswith(b"container=") for entry in handle.read().split(b"\0")):
                return True
    except OSError:
        pass
    try:
        with open("/proc/self/uid_map", encoding="ascii") as handle:
            lines = handle.read().split("\n")
    except OSError:
        return False
    return [line.split() for line in lines if line.strip()] != [list(WHOLE_UID_MAP)]


def start_clean(module: str, argv: list[str], environ=None) -> Optional[str]:
    """As root, with anything inherited Silux doesn't keep: start `module`
    again with the clean environment, as its own Python children start
    (`pychild`). Returns why it can't go on, or None to go on as it is.

    SILUX_SYSROOT is refused rather than dropped: who set it wanted a dump
    read, and that is done as the user."""
    if not is_root():
        return None
    environ = os.environ if environ is None else environ
    if environ.get(SYSROOT):
        return "sysroot"
    if not unexpected(environ):
        return None
    from .pychild import command

    arguments = command(module, *argv)
    # The AppImage's own carried over: its Python finds nothing without them.
    os.execve(arguments[0], arguments, {**clean(environ), **_apprun_own(environ)})
    return None  # pragma: no cover
