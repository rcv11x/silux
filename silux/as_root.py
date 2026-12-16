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

Standard library only: this runs before the rest of Silux is imported.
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
    "APPIMAGE", "APPDIR", "ARGV0", "OWD", "PWD", "OLDPWD", "SHLVL", "_"))
KEPT_PREFIXES = ("LC_",)
# What the AppRun sets after it cleaned the environment, kept only when it
# points into the AppImage that is running (`_appimage`).
APPRUN_SET = frozenset((
    "SILUX_APPDIR", "PYTHONHOME", "PYTHONPATH", "PYTHONNOUSERSITE", "PYTHONSAFEPATH",
    "LD_LIBRARY_PATH", "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH"))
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
            if name in KEPT or name.startswith(KEPT_PREFIXES)}
    # And the folder Silux runs from, already the one its code comes from:
    # from a checkout it is found nowhere else, as its children find it.
    kept.update(PATH=PATH, HOME=root_home(), PYTHONPATH=_own_folder())
    return kept


def _own_folder() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _appimage(environ: Mapping[str, str]) -> Optional[str]:
    """The AppImage this interpreter runs from, if the AppRun said so and it
    is true: its folder is the interpreter's own (`usr/bin/python3` in it),
    which no variable can change."""
    folder = environ.get("SILUX_APPDIR")
    if not folder:
        return None
    try:
        own = os.path.realpath(os.path.join(os.path.dirname(sys.executable), "..", ".."))
    except OSError:
        return None
    return own if os.path.realpath(folder) == own else None


def _inside(value: str, folder: str) -> bool:
    """Every entry of a path list inside `folder`, none empty or relative."""
    entries = value.split(":")
    return all(entry and os.path.realpath(entry).startswith(folder + os.sep)
               for entry in entries)


def unexpected(environ: Mapping[str, str]) -> list[str]:
    """The variables `environ` has that Silux as root wouldn't: besides
    what it keeps, the AppRun's own when they are this AppImage's."""
    appimage = _appimage(environ)
    wanted = clean(environ)
    extra = []
    for name, value in environ.items():
        if name in wanted and value == wanted[name]:
            continue
        if appimage and name in APPRUN_SET and (
                value in ("1", appimage) or _inside(value, appimage)):
            continue
        extra.append(name)
    return sorted(extra + [name for name in ("PATH", "HOME") if name not in environ])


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
    os.execve(arguments[0], arguments, clean(environ))
    return None  # pragma: no cover
