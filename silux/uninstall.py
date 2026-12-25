"""Removing Silux from the user's account, as «Uninstall Silux…» asks.

Run once the window has closed and everything in it has stopped: nothing is
left that could write again what is removed here. The privileged helper is
not here: it needs the administrator's password, asked while the window is
still open (`privileged.instalar`).

What the user saved where they chose (reports, images) and `~/AppImages`
stay.
"""

from __future__ import annotations

import os
import pathlib
import shutil
from dataclasses import dataclass
from typing import Callable, Optional

from . import desktop, history, settings


@dataclass(frozen=True)
class Choices:
    """What was ticked."""

    shortcuts: bool = False
    # The AppImage to send to the trash; None, not asked for or not an
    # AppImage.
    program: Optional[pathlib.Path] = None
    data: bool = False
    helper: bool = False


def data_folders() -> list[pathlib.Path]:
    """Every folder Silux keeps something of its own in."""
    caches = [pathlib.Path.home() / ".cache"]
    given = os.environ.get("XDG_CACHE_HOME") or ""
    # A relative one too is what the helper's client and the icons go by.
    if given:
        caches.append(pathlib.Path(given))
    folders = [settings.config_dir(), history.data_dir(),
               *(cache / "silux" for cache in caches)]
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        folders.append(pathlib.Path(runtime) / "silux-icons")
    return list(dict.fromkeys(folders))


def _remove(path: pathlib.Path) -> None:
    """A folder with all in it. A link is only unlinked: what it points to
    is the user's own arrangement."""
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def _remove_data() -> None:
    paths = data_folders()
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        paths.append(pathlib.Path(runtime) / "silux-chips.lock")
    failed = None
    for path in paths:
        try:
            _remove(path)
        except OSError as error:
            failed = error
    if failed is not None:
        raise failed


def _trash(path: pathlib.Path) -> None:
    from PySide6.QtCore import QFile

    # Qt fails, without saying why, if the folder the trash goes in is missing.
    desktop.data_home().mkdir(parents=True, exist_ok=True)
    file = QFile(str(path))
    if not file.moveToTrash():
        raise OSError(file.errorString())


def remove(choices: Choices,
           trash: Callable[[pathlib.Path], None] = _trash) -> list[str]:
    """Removes what was chosen; returns which of «shortcuts», «program» and
    «data» could not be. One failing doesn't stop the rest."""
    steps = []
    if choices.shortcuts:
        steps.append(("shortcuts", desktop.uninstall))
    if choices.program is not None:
        program = choices.program
        steps.append(("program", lambda: trash(program)))
    if choices.data:
        steps.append(("data", _remove_data))
    failed = []
    for name, step in steps:
        try:
            step()
        except OSError:
            failed.append(name)
    return failed
