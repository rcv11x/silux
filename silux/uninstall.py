"""Removing Silux from the user's account, as «Uninstall Silux…» asks.

The program and the data, once the window has closed and everything in it has
stopped: nothing is left that could write again what is removed here. The
privileged helper is not here: it needs the administrator's password, asked
while the window is still open (`privileged.instalar`).

Nothing goes that the dialog doesn't say, and nothing that Silux didn't
write: single files, by their names, and never a folder with what is in it.
Whatever else is in Silux's folders is somebody's, and stays with the folder.
What the user made with Silux, the recordings and the reports, is asked apart
and goes to the trash. `~/AppImages` and what was saved elsewhere stay too.
"""

from __future__ import annotations

import os
import pathlib
import re
import stat
from dataclasses import dataclass
from typing import Callable, Iterable, Optional

from . import desktop, history, presence, registro, settings
from . import saved as results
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


# The names Silux gives its files, in each of its folders.
_SQLITE = r"(?:-wal|-shm|-journal)?"
DATA_FILES = re.compile(
    rf"silux\.db{_SQLITE}"
    rf"|silux\.db\.(?:lock|dañada|(?:rescate|roto(?:\.\d+)?|v\d+\.copia){_SQLITE})"
    rf"|historial\.db{_SQLITE}"
    r"|silux\.log(?:\.1)?|crash-[a-z0-9_]{8}\.txt"
    r"|(?:cpu|memory|disk)-tests\.(?:tmp|json(?:\.(?:broken|v\d+)(?:\.\d+)?)?)"
    rf"|benchmarks\.json|{re.escape(presence.NAME)}")
SETTINGS_FILES = re.compile(r"settings\.json(?:\.tmp)?")
RUNTIME_FILES = re.compile(rf"silux-chips\.lock|{re.escape(presence.NAME)}")
OLD_COPY_FILES = re.compile("|".join(map(re.escape, OLD_COPIES)))
# What `theme` draws, and what `report_send` leaves for the network's process.
ICON_FILES = re.compile(r"(?:arrow|check|sensor)-[\w.-]+\.png")
SENT_FILES = re.compile(r"report-\w+\.md")
RECORDINGS = re.compile(r".+\.csv", re.IGNORECASE)
REPORTS = re.compile(r".+\.md", re.IGNORECASE)


def _files(folder: pathlib.Path, names: re.Pattern, links: bool = True) -> list[pathlib.Path]:
    """The files in it with one of those names, also when the folder is a
    link to where the user keeps it. A folder is never one of them, however
    it is called; a link is, if `links`: only the link goes."""
    try:
        found = [path for path in folder.iterdir() if names.fullmatch(path.name)]
    except (FileNotFoundError, NotADirectoryError):
        return []
    modes = ((path, path.lstat().st_mode) for path in found)
    return sorted(path for path, mode in modes
                  if stat.S_ISREG(mode) or (links and stat.S_ISLNK(mode)))


def _recordings() -> list[pathlib.Path]:
    return _files(registro.folder(), RECORDINGS, links=False)


def _reports() -> list[pathlib.Path]:
    return _files(history.reports_dir(), REPORTS, links=False)


def saved() -> tuple[int, int]:
    """How many recordings and how many reports there are: the same files
    that go."""
    try:
        return len(_recordings()), len(_reports())
    except OSError:
        return 0, 0


def _own_folders() -> list[tuple[pathlib.Path, re.Pattern]]:
    """Where Silux writes, and its files' names there; the innermost first."""
    folders = [(settings.config_dir(), SETTINGS_FILES), (history.data_dir(), DATA_FILES)]
    given = os.environ.get("XDG_CACHE_HOME") or ""
    for cache in filter(None, (str(pathlib.Path.home() / ".cache"), given)):
        silux = pathlib.Path(cache) / "silux"
        folders.append((silux, OLD_COPY_FILES))
        # A relative one is only what the helper's client went by.
        if silux.is_absolute():
            folders += [(silux / "send", SENT_FILES), (silux / "icons", ICON_FILES)]
    if runtime := os.environ.get("XDG_RUNTIME_DIR"):
        folders += [(pathlib.Path(runtime) / "silux-icons", ICON_FILES),
                    (pathlib.Path(runtime), RUNTIME_FILES)]
    return sorted(dict.fromkeys(folders), key=lambda entry: -len(entry[0].parts))


def _remove_if_empty(folders: Iterable[pathlib.Path]) -> None:
    """One that is a link stays: the user made it."""
    for folder in folders:
        try:
            folder.rmdir()
        except OSError:
            pass


def _remove_data() -> None:
    if presence.others():
        # Opened while this one was closing: it is using them.
        raise BlockingIOError("another Silux is open")
    # A test that ends now would write its result again.
    results.stop()
    failed = None
    folders = _own_folders()
    for folder, names in folders:
        try:
            for path in _files(folder, names):
                path.unlink(missing_ok=True)
        except OSError as error:
            failed = error
    _remove_if_empty([registro.folder(), history.reports_dir()])
    _remove_if_empty(folder for folder, names in folders if names is not RUNTIME_FILES)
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
    for path in _recordings() + _reports():
        try:
            trash(path)
        except OSError as error:
            failed = error
    _remove_if_empty([registro.folder(), history.reports_dir()])
    if failed is not None:
        raise failed


def remove(choices: Choices,
           trash: Callable[[pathlib.Path], None] = _trash) -> list[str]:
    """Removes what was chosen; returns which of «shortcuts», «saved»,
    «data» and «program» could not be. One failing doesn't stop the rest,
    but for the program, the last: it is what to try again with."""
    steps = []
    if choices.shortcuts:
        steps.append(("shortcuts", desktop.remove_own))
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
    if choices.program is None:
        return failed
    if failed:
        return [*failed, "program"]
    try:
        trash(choices.program)
    except OSError:
        failed.append("program")
    return failed
