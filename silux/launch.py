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
"""

from __future__ import annotations

import os
import sys
from typing import Mapping, Optional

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
    return qt_missing_library()


def main(argv: Optional[list[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    from . import as_root, cli, i18n
    from .options import how_to_call, mixed, sides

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
        window, terminal = how_to_call()
        # The AppImage is one file for both: its terminal is `--cli`.
        command = f"{terminal} --cli" if terminal == window else terminal
        print(_("launch.noqt").format(error=missing), file=sys.stderr)
        print(_("launch.noqt.hint").format(command=command), file=sys.stderr)
        return 1
    from .ui import app

    return app.main(argv)


if __name__ == "__main__":
    sys.exit(main())
