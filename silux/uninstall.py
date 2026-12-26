"""Removing Silux from the user's account, as «Uninstall Silux…» asks.

The program and the data, once the window has closed and everything in it has
stopped: nothing is left that could write again what is removed here. The
privileged helper is not here: it needs the administrator's password, asked
while the window is still open (`privileged.instalar`).

Nothing of the user's is ever removed or moved (`AGENTS.md`). What goes is a
closed list, `closed_list`: these folders and, in each, these names. To the
trash, but for the locks and what was half written; without a trash, nothing
goes. A folder goes only when it is empty already. What is in Silux's folders and isn't on
the list, or could be the user's (a link, a folder with one of those names, a
place too close to their home folder), stays, and `stayed` says it.
"""

from __future__ import annotations

import os
import pathlib
import pwd
import re
from dataclasses import dataclass
from typing import Callable, Iterable, NamedTuple, Optional

from . import desktop, history, presence, registro, render, settings, sysroot
from . import saved as results
from .desktop import identity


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
#
# Every file that Silux writes has to be here: `tests/test_what_silux_writes.py`
# fails with one that isn't.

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
# What a power cut leaves of the disk test where it can't make a file without
# a name: always empty (`native/silux_bench/src/disk/target.rs`).
DISK_TEST_FILES = re.compile(r"\.silux-disk-test-[0-9a-f]{16}")
# The same, of a download or of a move of the AppImage (`updates`, `desktop`),
# and of undoing a delete in Plasma's menu editor.
PART_FILES = re.compile(r"\.silux-[a-z0-9_]{8}\.part")
MENU_PART_FILES = re.compile(r"\.silux-[a-z0-9_]{8}")
# The names Silux gives them. One the user named is theirs.
RECORDINGS = re.compile(r"silux-\d{8}-\d{4}\.csv")
# Of these, what is no use to anybody and is deleted: the locks, the drawn
# icons, and what was half written. All the rest goes to the trash.
THROWAWAY = re.compile(rf".*\.lock|settings\.json\.tmp|(?:cpu|memory|disk)-tests\.tmp|{ICON_FILES.pattern}"
                       rf"|{DISK_TEST_FILES.pattern}|{PART_FILES.pattern}|{MENU_PART_FILES.pattern}")


def _processor() -> Optional[str]:
    """This machine's, as the report's name has it: the kernel's string is
    CPUID's."""
    try:
        with open(sysroot.path("/proc/cpuinfo"), encoding="utf-8", errors="replace") as file:
            for line in file:
                name, _colon, value = line.partition(":")
                if name.strip() == "model name":
                    return value.strip()
    except OSError:
        pass
    return None


def reports(brand: Optional[str]) -> re.Pattern:
    """The names `render.report_file_name` gives on this machine, in either
    language, and the number of a second one of the same day. Any other end
    was written by the user, or is of another machine: it stays."""
    model = render.model_in_a_file_name(brand)
    return re.compile(r"(?:informe-silux|silux-report)-\d{4}-\d\d-\d\d"
                      + (f"(?:-{re.escape(model)})?" if model else "")
                      + r"(?:-(?:[2-9]|[1-9]\d+))?\.md")


class Place(NamedTuple):
    """One of the folders where Silux writes, and its files' names there."""

    box: str                        # what removes them, as in `Choices`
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


def closed_list(program: Optional[pathlib.Path] = None) -> list[Place]:
    """Every place where Silux writes. The shortcuts and their icons are
    `desktop._find`'s, and the AppImage, `program`, is itself."""
    data = history.data_dir().parent
    # A relative one isn't gone by (`report_send.private_folder`).
    given = os.environ.get("XDG_CACHE_HOME") or ""
    cache = pathlib.Path(given) if os.path.isabs(given) else pathlib.Path.home() / ".cache"
    places = [Place("saved", data, ("silux", registro.folder().name), RECORDINGS),
              Place("saved", data, ("silux", history.reports_dir().name), reports(_processor())),
              Place("data", settings.config_dir().parent, ("silux",), SETTINGS_FILES),
              Place("data", data, ("silux",), DATA_FILES),
              Place("data", cache, ("silux", "send"), SENT_FILES),
              Place("data", cache, ("silux", "icons"), ICON_FILES),
              Place("data", cache, ("silux",), DISK_TEST_FILES),
              # Where the file is, if it is a link: it is written beside it.
              Place("shortcuts", pathlib.Path(os.path.realpath(desktop.kde_menu_file())).parent, (),
                    MENU_PART_FILES)]
    # An entry half written, beside it.
    places += [Place("shortcuts", folder, (), MENU_PART_FILES)
               for folder in (desktop.desktop_path().parent, desktop.desktop_dir())]
    if cache != pathlib.Path.home() / ".cache":
        # The disk test uses this one whatever the variable says.
        places.append(Place("data", pathlib.Path.home() / ".cache", ("silux",), DISK_TEST_FILES))
    if program is not None:
        places.append(Place("program", program.parent, (), PART_FILES))
    if runtime := os.environ.get("XDG_RUNTIME_DIR"):
        places += [Place("data", pathlib.Path(runtime), ("silux-icons",), ICON_FILES),
                   Place("data", pathlib.Path(runtime), (), RUNTIME_FILES)]
    return places


def _is_sure(place: Place) -> bool:
    """Whether what is there with those names can only be Silux's. Not in a
    folder that changes with where Silux was opened from, nor when it, or one
    it is in, is the user's home folder or above it, where a variable or a
    link may point: there, `silux` is any folder of theirs."""
    homes = [str(pathlib.Path.home())]
    try:
        # HOME may say another.
        homes.append(pwd.getpwuid(os.geteuid()).pw_dir)
    except KeyError:
        pass                        # a user the system doesn't know
    return place.base.is_absolute() and not any(
        pathlib.Path(os.path.realpath(home)).is_relative_to(os.path.realpath(folder))
        for folder in (*place.own_folders(), place.base) for home in homes)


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


class Trash:
    """Sends files to the user's trash, one by one, and keeps how it went:
    without a trash nothing is deleted instead, and that is said."""

    def __init__(self) -> None:
        self.sent = 0
        self.failed = False

    def __call__(self, path: pathlib.Path) -> None:
        if identity(path) is None:
            # A folder would go with all that is in it.
            raise IsADirectoryError(f"{path} isn't a file")
        try:
            self._move(path)
        except OSError:
            self.failed = True
            raise
        self.sent += 1

    def _move(self, path: pathlib.Path) -> None:
        from PySide6.QtCore import QFile

        # Qt fails, without saying why, if the folder the trash goes in is
        # missing.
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


def _remove_box(box: str, trash: Callable[[pathlib.Path], None],
                program: Optional[pathlib.Path] = None) -> None:
    """Takes away, one by one, the files of the closed list that `box` is of,
    and the folders that leaves empty. To the trash, and only if all of them
    could go there, what is no use to anybody is deleted."""
    failed: Optional[OSError] = None
    throwaway: list[tuple[pathlib.Path, tuple[int, ...]]] = []
    for place in closed_list(program):
        if place.box != box:
            continue
        if not _is_sure(place):
            if _doubtful(place):
                failed = PermissionError(f"{place.folder} may be the user's")
            continue
        try:
            files = _files(place)
        except OSError as error:
            failed = error
            continue
        for path, seen in files:
            if THROWAWAY.fullmatch(path.name):
                throwaway.append((path, seen))
                continue
            try:
                # Changed or put in its place since: it isn't that one.
                if identity(path) != seen:
                    raise FileExistsError(f"{path} has changed")
                trash(path)
            except OSError as error:
                failed = error
    if failed is None:
        for path, seen in throwaway:
            try:
                if identity(path) == seen:
                    path.unlink()
            except OSError as error:
                failed = error
    # A folder has to be empty for it. Those of the recordings too, if they hold nothing.
    _remove_if_empty(folder for place in closed_list() if _is_sure(place)
                     for folder in place.own_folders())
    if failed is not None:
        raise failed


def _remove_data(trash: Callable[[pathlib.Path], None]) -> None:
    if presence.others():
        # Opened while this one was closing: it is using them.
        raise BlockingIOError("another Silux is open")
    # A test that ends now would write its result again.
    results.stop()
    _remove_box("data", trash)


def remove_shortcuts(trash: Callable[[pathlib.Path], None], own: Optional[dict] = None) -> None:
    desktop.remove_own(trash=trash, own=own)
    _remove_box("shortcuts", trash)


def _remove_program(choices: Choices, trash: Callable[[pathlib.Path], None]) -> None:
    if choices.program_seen is None or identity(choices.program) != choices.program_seen:
        raise FileNotFoundError(f"{choices.program} isn't the file it was")
    trash(choices.program)
    try:
        _remove_box("program", trash, choices.program)
    except OSError:
        # The program did go. What is left of a download is said by `stayed`.
        pass


def remove(choices: Choices,
           trash: Optional[Callable[[pathlib.Path], None]] = None) -> list[str]:
    """Removes what was chosen; returns which of «saved», «data», «program»
    and «shortcuts» could not be, whole or in part.

    The program and then its shortcuts stay if anything before did: they are
    what to try again with, and a program without its shortcut is hard to
    find."""
    trash = trash or Trash()
    failed = []
    # Which ones open it is known while it is there.
    shortcuts = desktop.own_shortcuts() if choices.shortcuts else None
    # The recordings before the data: its folder goes only if left empty.
    for name, step in (("saved", lambda: _remove_box("saved", trash)),
                       ("data", lambda: _remove_data(trash)),
                       ("program", lambda: _remove_program(choices, trash)),
                       ("shortcuts", lambda: remove_shortcuts(trash, shortcuts))):
        if not getattr(choices, name):
            continue
        if failed and name in ("program", "shortcuts"):
            failed.append(name)
            continue
        try:
            step()
        except OSError:
            failed.append(name)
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
    places = closed_list(choices.program)
    folders = {folder for place in places for folder in place.own_folders()}
    left = desktop.left_shortcuts() if choices.shortcuts else []
    for place in places:
        if getattr(choices, place.box):
            # One of its own folders is looked at in its turn, and one that
            # is a link stays.
            left += [folder for folder in place.own_folders() if folder.is_symlink()]
            left += [path for path in _doubtful(place) if path not in folders]
    return [pathlib.Path(path) for path in dict.fromkeys(map(os.path.abspath, left))]


def in_part(choices: Choices) -> list[str]:
    """After `remove`: of what was ticked, what has something with Silux's
    very name left because it may be the user's. It isn't true that all of it
    went."""
    left = [name for name in ("saved", "data") if getattr(choices, name) and any(
        place.names.fullmatch(path.name)
        for place in closed_list() if place.box == name for path in _doubtful(place))]
    if choices.shortcuts and any(path.suffix == ".desktop" for path in desktop.left_shortcuts()):
        left.append("shortcuts")
    return left
