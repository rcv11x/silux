"""Removing Silux from the user's account, as «Uninstall Silux…» asks.

The program and the data, once the window has closed and everything in it has
stopped: nothing is left that could write again what is removed here. The
privileged helper is not here: it needs the administrator's password, asked
while the window is still open (`privileged.instalar`).

Nothing of the user's is ever removed or moved (`AGENTS.md`). What goes is a
closed list, `closed_list`: these folders and, in each, these names. A folder
goes only when it is empty already. What is in Silux's folders and isn't on
the list, or could be the user's (a link, a folder with one of those names, a
place too close to their home folder), stays, and `stayed` says it.
"""

from __future__ import annotations

import os
import pathlib
import re
import stat
from dataclasses import dataclass
from typing import Callable, Iterable, NamedTuple, Optional

from . import desktop, history, presence, registro, settings
from . import saved as results


def identity(path: pathlib.Path) -> Optional[tuple[int, ...]]:
    """Which file it is, and as it is now. None if it isn't a file: a link,
    a folder or nothing."""
    try:
        info = path.lstat()
    except OSError:
        return None
    if not stat.S_ISREG(info.st_mode):
        return None
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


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
    # Which file the program was when it was asked: another one with its name
    # by the time it is removed isn't the one that was shown.
    program_seen: Optional[tuple[int, ...]] = None

    def __post_init__(self) -> None:
        if self.program is not None and self.program_seen is None:
            object.__setattr__(self, "program_seen", identity(self.program))

    @property
    def closes(self) -> bool:
        """Whether Silux has to close for it: it would go on writing its data,
        or running a program that is gone. The rest is done with it open."""
        return self.program is not None or self.data

    def items(self) -> list[str]:
        """The names of what was ticked, as `remove` returns them."""
        return [name for name in ("shortcuts", "program", "saved", "data", "helper") if getattr(self, name)]


# -- the closed list ----------------------------------------------------------

_SQLITE = r"(?:-wal|-shm|-journal)?"
SETTINGS_FILES = re.compile(r"settings\.json(?:\.tmp)?")
DATA_FILES = re.compile(
    # The history: the database, its lock, the mark of a damaged one, and the
    # copies made before rescuing or migrating it (`history_store`).
    rf"silux\.db{_SQLITE}"
    rf"|silux\.db\.(?:lock|dañada|(?:rescate|roto(?:\.\d+)?|v\d+\.copia){_SQLITE})"
    rf"|historial\.db{_SQLITE}"
    # The failure log (`logfile`).
    r"|silux\.log(?:\.1)?|crash-[a-z0-9_]{8}\.txt"
    # The tests' results (`saved`), and the classic one's (`history`).
    r"|(?:cpu|memory|disk)-tests\.(?:tmp|json(?:\.(?:broken|v\d+)(?:\.\d+)?)?)"
    rf"|benchmarks\.json|{re.escape(presence.NAME)}")
# What `theme` draws, and what `report_send` leaves for the network's process.
_COLOR = r"[0-9A-Fa-f]{6}"
ICON_KINDS = ("temperature", "voltage", "fan", "power", "current", "energy", "clock", "usage",
              "other", "pin")
ICON_FILES = re.compile(rf"arrow-{_COLOR}-(?:up|down|right)-5x3\.2\.png|check-{_COLOR}-15\.png"
                        rf"|sensor-(?:{'|'.join(ICON_KINDS)})-{_COLOR}\.png")
SENT_FILES = re.compile(r"report-[a-z0-9_]{8}\.md")
RUNTIME_FILES = re.compile(rf"silux-chips\.lock|{re.escape(presence.NAME)}")
# The names Silux gives them. One the user named is theirs.
RECORDINGS = re.compile(r"silux-\d{8}-\d{4}\.csv")
REPORTS = re.compile(r"(?:informe-silux|silux-report)-\d{4}-\d\d-\d\d(?:-[a-z0-9]+)*\.md")


class Place(NamedTuple):
    """One of the folders where Silux writes, and its files' names there."""

    box: str                        # "data" or "saved": what removes them
    base: pathlib.Path              # the system's, for every program
    # Silux's own in it, one inside another; none, straight in the base.
    own: tuple[str, ...]
    names: re.Pattern

    @property
    def folder(self) -> pathlib.Path:
        return self.base.joinpath(*self.own)

    def own_folders(self) -> list[pathlib.Path]:
        """The innermost first."""
        return [self.base.joinpath(*self.own[:n]) for n in range(len(self.own), 0, -1)]


def closed_list() -> list[Place]:
    """Every place where Silux writes. The shortcuts' are `desktop._find`'s."""
    data = history.data_dir().parent
    # A relative one isn't gone by (`report_send.private_folder`).
    given = os.environ.get("XDG_CACHE_HOME") or ""
    cache = pathlib.Path(given) if os.path.isabs(given) else pathlib.Path.home() / ".cache"
    places = [Place("saved", data, ("silux", registro.folder().name), RECORDINGS),
              Place("saved", data, ("silux", history.reports_dir().name), REPORTS),
              Place("data", settings.config_dir().parent, ("silux",), SETTINGS_FILES),
              Place("data", data, ("silux",), DATA_FILES),
              Place("data", cache, ("silux", "send"), SENT_FILES),
              Place("data", cache, ("silux", "icons"), ICON_FILES),
              # Nothing of this version's straight in it: what there is, is said.
              Place("data", cache, ("silux",), re.compile(r"(?!)"))]
    if runtime := os.environ.get("XDG_RUNTIME_DIR"):
        places += [Place("data", pathlib.Path(runtime), ("silux-icons",), ICON_FILES),
                   Place("data", pathlib.Path(runtime), (), RUNTIME_FILES)]
    return places


def _is_sure(place: Place) -> bool:
    """Whether what is there with those names can only be Silux's. Not in a
    folder that changes with where Silux was opened from, nor when it, or one
    it is in, is the user's home folder or above it, where a variable or a
    link may point: there, `silux` is any folder of theirs."""
    home = pathlib.Path(os.path.realpath(pathlib.Path.home()))
    return place.base.is_absolute() and not any(
        home.is_relative_to(os.path.realpath(folder)) for folder in (*place.own_folders(), place.base))


def _files(place: Place) -> list[tuple[pathlib.Path, tuple[int, ...]]]:
    """The files there with one of those names, and which they are now. Only
    files: a link or a folder with that name was put there by the user."""
    if not _is_sure(place):
        return []
    try:
        named = [path for path in place.folder.iterdir() if place.names.fullmatch(path.name)]
    except (FileNotFoundError, NotADirectoryError):
        return []
    return sorted((path, seen) for path in named if (seen := identity(path)) is not None)


def saved() -> tuple[int, int]:
    """How many recordings and how many reports there are: the same files
    that go."""
    try:
        recordings, reports = (len(_files(place)) for place in closed_list() if place.box == "saved")
    except OSError:
        return 0, 0
    return recordings, reports


# -- removing -----------------------------------------------------------------


def _trash(path: pathlib.Path) -> None:
    from PySide6.QtCore import QFile

    # Qt fails, without saying why, if the folder the trash goes in is missing.
    desktop.data_home().mkdir(parents=True, exist_ok=True)
    file = QFile(str(path))
    if not file.moveToTrash():
        raise OSError(file.errorString())


def _remove_if_empty(folders: Iterable[pathlib.Path]) -> None:
    """Never with anything in it, whatever it is. One that is a link stays:
    the user made it."""
    for folder in folders:
        try:
            folder.rmdir()
        except OSError:
            pass


def _remove_box(box: str, take: Callable[[pathlib.Path], None]) -> None:
    """Takes away, one by one, the files of the closed list that `box` is of,
    and the folders that leaves empty."""
    failed: Optional[OSError] = None
    places = [place for place in closed_list() if place.box == box]
    for place in places:
        if not _is_sure(place):
            if _doubtful(place):
                failed = PermissionError(f"{place.folder} may be the user's")
            continue
        try:
            for path, seen in _files(place):
                # Changed or put in its place since: it isn't that one.
                if identity(path) != seen:
                    raise FileExistsError(f"{path} has changed")
                take(path)
        except OSError as error:
            failed = error
    # A folder has to be empty for it. Those of the recordings too, if they hold nothing.
    _remove_if_empty(folder for place in closed_list() if _is_sure(place)
                     for folder in place.own_folders())
    if failed is not None:
        raise failed


def _remove_data() -> None:
    if presence.others():
        # Opened while this one was closing: it is using them.
        raise BlockingIOError("another Silux is open")
    # A test that ends now would write its result again.
    results.stop()
    _remove_box("data", lambda path: path.unlink())


def remove(choices: Choices,
           trash: Callable[[pathlib.Path], None] = _trash) -> list[str]:
    """Removes what was chosen; returns which of «shortcuts», «saved»,
    «data» and «program» could not be, whole or in part. One failing doesn't
    stop the rest, but for the program, the last: it is what to try again
    with."""
    steps = []
    if choices.shortcuts:
        steps.append(("shortcuts", desktop.remove_own))
    # Before the data: its folder goes only if it is left empty.
    if choices.saved:
        steps.append(("saved", lambda: _remove_box("saved", trash)))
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
        if choices.program_seen is None or identity(choices.program) != choices.program_seen:
            raise FileNotFoundError(f"{choices.program} isn't the file it was")
        trash(choices.program)
    except OSError:
        failed.append("program")
    return failed


# -- what stayed --------------------------------------------------------------


def _doubtful(place: Place) -> list[pathlib.Path]:
    """What is there and wasn't removed for being perhaps the user's."""
    try:
        there = sorted(place.folder.iterdir())
    except OSError:
        return []
    named = [path for path in there if place.names.fullmatch(path.name)]
    if not _is_sure(place):
        return named
    # A file of the list still there isn't doubtful: it couldn't be removed,
    # which `remove` says. And straight in the system's folder, what has no
    # name of Silux's is other programs'.
    return [path for path in (there if place.own else named)
            if path not in named or identity(path) is None]


def stayed(choices: Choices) -> list[pathlib.Path]:
    """After `remove`: what is left in the places it looked in because it may
    be the user's."""
    places = closed_list()
    folders = {folder for place in places for folder in place.own_folders()}
    boxes = [box for box in ("saved", "data") if getattr(choices, box)]
    left = desktop.left_shortcuts() if choices.shortcuts else []
    for place in places:
        if place.box in boxes:
            # One of its own folders is looked at in its turn.
            left += [path for path in _doubtful(place) if path not in folders]
    return [pathlib.Path(path) for path in dict.fromkeys(map(os.path.abspath, left))]
