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
# own. An empty entry in an inherited PYTHONPATH is not caught here: Python
# turns it into the current folder's absolute path. Nothing but
# `sys`, which is built in, is imported before: Python 3.10, the compat
# AppImage's, looks for `runpy` on the path. The AppRun starts Silux with
# this same text (`ARRANQUE`), so it has no single quotes.
_CLEAN = ('import sys\n'
          'sys.path[:] = [entry for entry in sys.path if entry.startswith("/")]\n')
START = _CLEAN + ('import runpy\n'
                  'runpy.run_module(sys.argv.pop(1), run_name="__main__", alter_sys=True)')


def command(module: str, *arguments: str) -> list[str]:
    """`python -m module arguments`, without the current folder."""
    return _python(START, module, *arguments)


def code(source: str, *arguments: str) -> list[str]:
    """`python -c source arguments`, without the current folder."""
    return _python(_CLEAN + source, *arguments)


def _python(source: str, *arguments: str) -> list[str]:
    # The only place Silux starts its own Python (test_no_current_folder).
    # `-P` (3.11 on): from 3.13, `-c` hands its text to linecache, looked for
    # on the path, before the first line runs and cleans it. The AppImage's
    # children already have PYTHONSAFEPATH; a pip install's don't.
    safe = ["-P"] if sys.version_info >= (3, 11) else []
    return [sys.executable, *safe, "-c", source, *arguments]
