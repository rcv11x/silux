"""How Silux starts: the window, or the terminal when there can be none.

The AppImage and `silux-gui` start here, not in `silux.ui.app`, which loads
Qt as it is imported. On a server with no graphics libraries (a Proxmox, as
root, with no desktop) `--help` died with a traceback, `ImportError:
libGL.so.1`, before it could read the option. So, with no Qt here:

- with no display (neither DISPLAY nor WAYLAND_DISPLAY), the terminal, with
  a line saying so; `--help` is then the terminal's, with nothing graphic
  loaded;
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

HELP = ("-h", "--help", "--ayuda")


def has_display(environ: Optional[Mapping[str, str]] = None) -> bool:
    """Whether there is a screen to open a window on: an X11 or a Wayland
    session."""
    env = os.environ if environ is None else environ
    return bool(env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))


def window_cannot_start() -> Optional[str]:
    """Why the window can't open here, or None. `qt_can_start` first: on a
    processor without x86-64-v2, loading Qt kills the process."""
    from .cli import qt_can_start, qt_missing_library

    if not qt_can_start():
        return _("launch.qt.unavailable")
    return qt_missing_library()


def main(argv: Optional[list[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    from . import cli, i18n, settings
    from .options import how_to_call

    i18n.set_language(settings.load().language)
    if not has_display():
        if not any(arg in HELP for arg in argv):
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
