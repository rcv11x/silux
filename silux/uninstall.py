"""Removing Silux from the user's account, as «Uninstall Silux…» asks.

The program and the data, once the window has closed and everything in it has
stopped: nothing is left that could write again what is removed here. The
privileged helper is not here: it needs the administrator's password, asked
while the window is still open (`privileged.instalar`).

Nothing goes that the dialog doesn't say. What the user made with Silux, the
recordings and the reports, is asked apart and goes to the trash. Of the
rest, only the files Silux writes, by their names: whatever else is in its
folders is somebody's, and stays with the folder. `~/AppImages` and what was
saved elsewhere stay too.
"""

from __future__ import annotations

import os
import pathlib
import re
import shutil
from dataclasses import dataclass
from typing import Callable, Optional

from . import desktop, history, presence, registro, settings
from .privileged.client import OLD_COPIES


@dataclass(frozen=True)
class Choices:
    """What was ticked."""

    shortcuts: bool = False
    # The AppImage to send to the trash; None, not asked for or not an
    # AppImage.
    program: Optional[pathlib.Path] = None
    # Settings, history, the tests' results and the log.
    data: bool = False
    # The recordings and the reports.
    saved: bool = False
    helper: bool = False

    @property
    def closes(self) -> bool:
        """Whether Silux has to close for it: it would go on writing its data,
        or running a program that is gone. The rest is done with it open."""
        return self.program is not None or self.data

    def items(self) -> list[str]:
        """The names of what was ticked, as `remove` returns them."""
        return [name for name in ("shortcuts", "program", "saved", "data", "helper") if getattr(self, name)]


# The names Silux gives its files, in the data folder and in the settings'.
_SQLITE = r"(?:-wal|-shm|-journal)?"
DATA_FILES = re.compile(
    rf"silux\.db{_SQLITE}"
    rf"|silux\.db\.(?:lock|dañada|(?:rescate|roto(?:\.\d+)?|v\d+\.copia){_SQLITE})"
    rf"|historial\.db{_SQLITE}"
    r"|silux\.log(?:\.1)?|crash-[a-z0-9_]{8}\.txt"
    r"|(?:cpu|memory|disk)-tests\.(?:tmp|json(?:\.(?:broken|v\d+)(?:\.\d+)?)?)"
    r"|benchmarks\.json")
SETTINGS_FILES = re.compile(r"settings\.json(?:\.tmp)?")


def _files_in(folder: pathlib.Path) -> int:
    try:
        with os.scandir(folder) as entries:
            return sum(entry.is_file(follow_symlinks=False) for entry in entries)
    except OSError:
        return 0


def saved() -> tuple[int, int]:
    """How many recordings and how many reports there are."""
    return _files_in(registro.folder()), _files_in(history.reports_dir())


def _caches() -> list[pathlib.Path]:
    caches = [pathlib.Path.home() / ".cache"]
    given = os.environ.get("XDG_CACHE_HOME") or ""
    # A relative one too is what the helper's client goes by.
    if given:
        caches.append(pathlib.Path(given))
    return list(dict.fromkeys(cache / "silux" for cache in caches))


def _remove(path: pathlib.Path) -> None:
    """A file, or a folder with all in it. A link is only unlinked: what it
    points to is the user's own arrangement."""
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def _own_paths() -> tuple[list[pathlib.Path], list[pathlib.Path]]:
    """Everything of Silux's own, and the folders to remove if that leaves
    them empty. A folder that is a link goes as a link."""
    paths, folders = [], []
    for folder, names in ((settings.config_dir(), SETTINGS_FILES), (history.data_dir(), DATA_FILES)):
        if folder.is_symlink():
            paths.append(folder)
        elif folder.is_dir():
            paths += [entry for entry in folder.iterdir() if names.fullmatch(entry.name)]
            folders.append(folder)
    folders += [folder for folder in (registro.folder(), history.reports_dir())
                if not folder.is_symlink()]
    for cache in _caches():
        if cache.is_symlink():
            paths.append(cache)
        else:
            paths += [cache / name for name in ("send", *OLD_COPIES)]
            folders.append(cache)
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        paths += [pathlib.Path(runtime) / name for name in ("silux-icons", "silux-chips.lock")]
    paths.append(presence.lock_path())
    # The innermost first: the recordings' before the data folder.
    return paths, sorted(folders, key=lambda folder: -len(folder.parts))


def _remove_data() -> None:
    paths, folders = _own_paths()
    failed = None
    for path in paths:
        try:
            _remove(path)
        except OSError as error:
            failed = error
    for folder in folders:
        try:
            folder.rmdir()
        except OSError:
            pass                    # something of somebody's in it, or not there
    if failed is not None:
        raise failed


def _trash(path: pathlib.Path) -> None:
    from PySide6.QtCore import QFile

    # Qt fails, without saying why, if the folder the trash goes in is missing.
    desktop.data_home().mkdir(parents=True, exist_ok=True)
    file = QFile(str(path))
    if not file.moveToTrash():
        raise OSError(file.errorString())


def _trash_saved(trash: Callable[[pathlib.Path], None]) -> None:
    failed = None
    for folder in (registro.folder(), history.reports_dir()):
        if not _files_in(folder):
            continue
        try:
            trash(folder)
        except OSError as error:
            failed = error
    if failed is not None:
        raise failed


def remove(choices: Choices,
           trash: Callable[[pathlib.Path], None] = _trash) -> list[str]:
    """Removes what was chosen; returns which of «shortcuts», «program»,
    «saved» and «data» could not be. One failing doesn't stop the rest."""
    steps = []
    if choices.shortcuts:
        steps.append(("shortcuts", desktop.remove_own))
    if choices.program is not None:
        program = choices.program
        steps.append(("program", lambda: trash(program)))
    # Before the data: its folder goes only if it is left empty.
    if choices.saved:
        steps.append(("saved", lambda: _trash_saved(trash)))
    if choices.data:
        steps.append(("data", _remove_data))
    failed = []
    for name, step in steps:
        try:
            step()
        except OSError:
            failed.append(name)
    return failed
