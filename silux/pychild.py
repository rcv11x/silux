"""Silux's own Python children, without the current folder on their path.

`python -m module` puts the folder it is started from first on its path,
before the standard library: a `json.py` in the folder Silux was opened
from (Descargas, say) was imported by the child instead of the real one,
and ran. The children are started as the AppRun starts Silux (`ARRANQUE`
in tools/build_appimage.py): that first entry taken out, and the module run
as `-m` would. Each caller already puts Silux's own folder on PYTHONPATH,
so Silux is still found from a checkout that isn't installed.
"""

from __future__ import annotations

import sys

_START = ("import sys, runpy\n"
          "sys.path.pop(0)\n"
          "runpy.run_module(sys.argv.pop(1), run_name='__main__', alter_sys=True)")


def command(module: str, *arguments: str) -> list[str]:
    """`python -m module arguments`, without the current folder."""
    return [sys.executable, "-c", _START, module, *arguments]
