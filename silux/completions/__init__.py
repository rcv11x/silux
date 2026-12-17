"""The shells' completion of Silux's options, as `--completion` prints it.

The three scripts beside this file are made by `tools/gen_completions.py`
from the options themselves (`options.whole_parser`), with shtab, which
Silux doesn't carry: here they are only read. A test makes them again and
compares.
"""

from __future__ import annotations

import os
import pathlib
import re
import sys
from typing import Optional

SHELLS = ("bash", "zsh", "fish")
# The commands a package installs, which the scripts complete by themselves.
COMMANDS = ("silux", "silux-gui")
# The two lines of zsh's script that say for which commands it is: saved in a
# folder of `fpath`, and loaded with `eval`.
ZSH_FPATH = "#compdef " + " ".join(COMMANDS)
ZSH_EVAL = "  compdef _shtab_silux " + COMMANDS[1]
# How the other two complete another command as they do `silux`.
_ALSO = {"bash": "complete -o bashdefault -F _shtab_silux {name}\n",
         "fish": "complete -c {name} -w silux\n"}
# A file name a shell takes as it is, with nothing to quote.
_PLAIN = re.compile(r"[\w.+-]+", re.ASCII)


def program() -> Optional[str]:
    """The AppImage's file name, which is the command typed there; None where
    the commands are a package's."""
    appimage = os.environ.get("APPIMAGE")
    return os.path.basename(appimage) if appimage else None


def script(shell: str, also: Optional[str] = None) -> str:
    """The completion script for `shell`, one of `SHELLS`, for Silux's
    commands and for `also`, the AppImage's file. One whose name would need
    quoting is left out: the script runs in the shell of whoever saves it."""
    text = (pathlib.Path(__file__).parent / f"silux.{shell}").read_text(encoding="utf-8")
    if not also or also in COMMANDS or not _PLAIN.fullmatch(also) or also.startswith("-"):
        return text
    if shell == "zsh":
        for line in (ZSH_FPATH, ZSH_EVAL):
            text = text.replace(f"{line}\n", f"{line} {also}\n", 1)
        return text
    return text + _ALSO[shell].format(name=also)


def write(shell: str) -> None:
    """What `--completion SHELL` does."""
    sys.stdout.write(script(shell, program()))
