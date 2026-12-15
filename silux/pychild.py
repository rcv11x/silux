"""Silux's own Python children, without the current folder on their path.

`python -m module` puts the folder it is started from first on its path,
before the standard library: a `json.py` in the folder Silux was opened
from (Descargas, say) was imported by the child instead of the real one,
and ran. The children are started as the AppRun starts Silux (`ARRANQUE`
in tools/build_appimage.py): every relative entry taken out, and the module
run as `-m` would. Each caller already puts Silux's own folder on PYTHONPATH,
so Silux is still found from a checkout that isn't installed.
"""

from __future__ import annotations

import sys

# Every relative entry goes, not only the first: with PYTHONSAFEPATH (the
# AppRun sets it) there is no current folder first, and the first is Silux's
# own; an empty entry in PYTHONPATH is the current folder too. Nothing but
# `sys`, which is built in, is imported before: Python 3.10, the compat
# AppImage's, looks for `runpy` on the path. The AppRun starts Silux with
# this same text (`ARRANQUE`), so it has no single quotes.
START = ('import sys\n'
         'sys.path[:] = [entry for entry in sys.path if entry.startswith("/")]\n'
         'import runpy\n'
         'runpy.run_module(sys.argv.pop(1), run_name="__main__", alter_sys=True)')


def command(module: str, *arguments: str) -> list[str]:
    """`python -m module arguments`, without the current folder."""
    return [sys.executable, "-c", START, module, *arguments]
