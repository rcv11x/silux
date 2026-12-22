"""How Silux starts: the window, or the terminal when there can be none.

The AppImage and `silux-gui` start here, not in `silux.ui.app`, which loads
Qt as it is imported. On a server with no graphics libraries (a Proxmox, as
root, with no desktop) `--help` died with a traceback, `ImportError:
libGL.so.1`, before it could read the option. So, with no Qt here:

- `--help` is answered here, the one help of the window and the terminal,
  with nothing graphic loaded;
- the options decide first: one only the window has (`--screenshot`,
  `--page`…) goes to the window, with a display or without; one only the
  terminal has, to the terminal; the two together, an error that runs
  neither;
- with none of them and no display (neither DISPLAY nor WAYLAND_DISPLAY,
  nor a Qt platform that needs no session), the terminal, with a line
  saying so;
- with a display, the window, once Qt is known to load; if it can't, what
  is missing and that the terminal works, never a traceback.

The AppImage leaves libGL, libEGL and X11 to the system, on purpose: the
graphics driver is the system's.

Without FUSE the AppImage doesn't get this far: its runtime, which mounts it,
says so and leaves before anything of Silux's runs (docs/usage.md).
"""

from __future__ import annotations

import os
import re
import sys
from typing import Mapping, Optional, Sequence

from . import logfile
from .i18n import _

HELP = ("-h", "--help")

# The Qt platforms for Linux and the BSDs that draw without an X11 or a
# Wayland session: the plugins in qtbase's src/plugins/platforms (Qt 6.12.0)
# other than xcb, wayland and those of other systems. Asked for with
# QT_QPA_PLATFORM, as the CI and the screenshots do with `offscreen`.
SESSIONLESS_PLATFORMS = frozenset((
    "bsdfb", "directfb", "eglfs", "linuxfb", "minimal", "minimalegl", "offscreen",
    "vkkhrdisplay", "vnc"))


def has_display(environ: Optional[Mapping[str, str]] = None) -> bool:
    """Whether there is somewhere to open a window: an X11 or a Wayland
    session, or a Qt platform asked for that needs neither.

    QT_QPA_PLATFORM is a list of fallbacks separated by «;», each with its
    options after «:» («vnc:size=800x600»): one that needs no session is
    enough."""
    env = os.environ if environ is None else environ
    if env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"):
        return True
    asked = (entry.split(":", 1)[0].strip()
             for entry in env.get("QT_QPA_PLATFORM", "").split(";"))
    return any(platform in SESSIONLESS_PLATFORMS for platform in asked)


def window_cannot_start() -> Optional[str]:
    """Why the window can't open here, or None. `qt_can_start` first: on a
    processor without x86-64-v2, loading Qt kills the process. With nowhere
    to draw, Qt would abort with a core dump."""
    from .cli import qt_can_start, qt_missing_library

    if not qt_can_start():
        return _("launch.qt.unavailable")
    if not has_display():
        return _("launch.window.nodisplay")
    error = qt_missing_library()
    return library_missing(error) or error if error else None


# How the dynamic loader says that a library isn't there: its bare name
# before the colon. With a path before it, the library is there and what
# fails is something else (a symbol, a glibc too old). What comes after the
# colon is in the system's language.
_NOT_FOUND = re.compile(r"([\w.+-]+\.so[.\d]*): ")


def library_missing(error: str) -> Optional[str]:
    """What to install when the loader's error is a library that isn't in the
    system: its name, and the package with it where it is known."""
    from . import system_deps

    found = _NOT_FOUND.match(error)
    if not found:
        return None
    library = found.group(1)
    package = system_deps.library_package(
        library, system_deps.family(system_deps.read_os_release()))
    if package is None:
        return _("launch.library").format(library=library)
    return _("launch.library.package").format(library=library, package=package)


# Qt's platforms for a session: how the file of each one's plugin begins, the
# variable that says there is such a session, and what the plugin says when it
# did load and found nobody there (the texts in Qt 6.12's libQt6XcbQpa and
# libQt6WaylandClient).
SESSION_PLUGINS = {"wayland": ("libqwayland", "WAYLAND_DISPLAY", "Failed to create wl_display"),
                   "xcb": ("libqxcb", "DISPLAY", "could not connect to display")}


def screen_out_of_reach(folders: Sequence[str], said: Sequence[str]) -> str:
    """Why Qt couldn't use the screen, asked once it has given up: the
    library the plugin for this session lacks, as the loader names it, or
    else what Qt said (`said`), like a display it can't connect to.

    Only a plugin Qt tried and couldn't load: Wayland's in an X11 session
    may lack a library too, and installing it wouldn't open the window; and
    one that tried to connect had all its libraries."""
    import ctypes

    asked = [entry.strip() for entry in os.environ.get("QT_QPA_PLATFORM", "").split(";")
             if entry.strip()]
    files = tuple(
        file for platform, (file, session, nobody) in SESSION_PLUGINS.items()
        if (any(entry.startswith(platform) for entry in asked) if asked
            else os.environ.get(session))
        and not any(nobody in message for message in said))
    for folder in folders:
        try:
            plugins = sorted(p for p in os.listdir(folder) if p.startswith(files))
        except OSError:
            continue
        for plugin in plugins:
            try:
                ctypes.CDLL(os.path.join(folder, plugin))
            except OSError as error:
                if missing := library_missing(str(error)):
                    return missing
    return _("launch.qt.screen").format(error=" ".join(said))


def tell_why_not(reason: str) -> None:
    """The window can't open: why, and that the terminal works."""
    from .options import how_to_call

    window, terminal = how_to_call()
    # The AppImage is one file for both: its terminal is `--cli`.
    command = f"{terminal} --cli" if terminal == window else terminal
    logfile.cannot_start(reason)
    logfile.say_line(_("launch.noqt").format(error=reason))
    logfile.say_line(_("launch.noqt.hint").format(command=command))


def main(argv: Optional[list[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    from . import as_root, cli, i18n
    from .options import mixed, sides

    # What this says is the terminal's; the window sets its own language.
    i18n.set_language(i18n.TERMINAL)
    # As root, before anything else: only an environment Silux chose.
    if as_root.start_clean("silux.launch", argv):
        print(_("launch.root.sysroot"), file=sys.stderr)
        return 2
    # The one help, with no Qt loaded, whatever else was asked for: as
    # argparse does, `--help` wins.
    options_given = argv[:argv.index("--")] if "--" in argv else argv
    if any(arg in HELP for arg in options_given):
        from .options import help_text
        sys.stdout.write(help_text())
        return 0
    for_window, for_terminal = sides(argv)
    refused = mixed(for_window, for_terminal)
    if refused:
        print(refused, file=sys.stderr)
        return 2
    # As root, the terminal only. In X11 any program of the session can
    # send a window keys and clicks, and as root those would load modules,
    # write a test file or install the helper without a password.
    if as_root.is_root():
        if for_window:
            print(_("launch.root.window"), file=sys.stderr)
            return 2
        return cli.main(argv)
    if for_terminal or (not for_window and not has_display()):
        if not has_display():
            print(_("launch.nodisplay"), file=sys.stderr)
        return cli.main(argv)
    missing = window_cannot_start()
    if missing:
        logfile.start()
        tell_why_not(missing)
        logfile.stop()
        return 1
    from .ui import app

    return app.main(argv)


if __name__ == "__main__":
    sys.exit(main())
