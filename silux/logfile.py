"""The failure log: `silux.log`, in Silux's data folder, and what the window
says in the terminal it was started from.

What breaks goes through `failures`, as always, and from there also here. It
stays on this machine: nothing sends it, and the report doesn't carry it.

The cases, and what happens in each:

- The window: a header as it opens (version, distribution, desktop, Python,
  Qt) and then what breaks, with its traceback. In the terminal, one line
  with the version and one more for each thing that breaks.
- The terminal (`--cli`, `--json`, `--report`…): nothing it prints changes.
  Its failures go to the file, header first, only if there are any.
- As root: no file. Silux as root is the terminal only, which already says
  what failed, and a file of root's in somebody's folder would stop their
  own Silux from writing there.
- The same thing again: counted, and the count written every ten minutes at
  most and on closing. A figure in the message doesn't make it another one.
- A crash in native code (Qt, a driver's library, the Rust module):
  `faulthandler` writes the threads' tracebacks to a file of this process,
  opened beforehand. They can't be cleaned as it falls, so the next window
  that opens reads that file, covers what is private, adds it to the log
  and deletes it. The file is locked while its process lives, so another
  Silux open at the same time leaves it alone.
- Two at once: each entry is appended under a lock, and whoever finds the
  log full turns it.
- No room, a read-only or missing folder, a link or a pipe in the log's
  place, somebody else's folder: no log, Silux goes on, and what breaks
  goes to the terminal with its traceback, as without a log.

Without `start`, none of this does anything: the tests and the tools that
build a window write nowhere. Neither Qt nor anything heavy is imported here,
because `launch` uses it before Qt is known to load.
"""

from __future__ import annotations

import atexit
import dataclasses
import errno
import faulthandler
import fcntl
import os
import pathlib
import re
import signal
import stat
import sys
import tempfile
import threading
import time
from typing import Optional

from .history import data_dir, make_private
from .i18n import _

NAME = "silux.log"
# The one before, once the log fills: two files at most.
PREVIOUS = "silux.log.1"
LIMIT_BYTES = 512 * 1024
# How often the count of what repeats is written, if it goes on repeating.
REPEATS_EVERY_S = 600.0
# Different things one session writes. Past them they are only counted: a
# message that is new each time would fill the log by itself.
MAX_ENTRIES = 200
MAX_MESSAGE_CHARS = 600
MAX_TRACE_CHARS = 12_000
MAX_COVERED_CHARS = 200_000
# How long one turn at the file is waited for, with another Silux writing.
LOCK_TRIES, LOCK_PAUSE_S = 10, 0.01
# What identifies the machine is read again after this: a disk plugged in or
# another network is another serial number or address.
COVER_FOR_S = 30.0

CRASH_PREFIX, CRASH_SUFFIX = "crash-", ".txt"
_CRASH_FILE = re.compile(r"crash-[a-z0-9_]{8}\.txt")
CRASH_READ_BYTES = 64 * 1024
# What faulthandler adds after the tracebacks, the names of every extension
# loaded: long, and always the same.
_EXTENSIONS = re.compile(r"^Extension modules: .*$", re.M)

DEBUG, INFO, WARNING, ERROR, FATAL = "DEBUG", "INFO", "WARNING", "ERROR", "FATAL"
RED, YELLOW, GREY, PLAIN = "\x1b[31m", "\x1b[33m", "\x1b[90m", "\x1b[0m"
_COLORS = {WARNING: YELLOW, ERROR: RED, FATAL: RED}

# What changes from one time to the next in the same message: an amount, an
# object's address.
_FIGURES = re.compile(r"0x[0-9a-fA-F]+|\d+")


@dataclasses.dataclass
class _Seen:
    """Something already written: how often it came back since."""
    title: str
    again: int
    written: float


def path() -> pathlib.Path:
    return data_dir() / NAME


def _shorter(text: str, limit: int) -> str:
    """Its beginning and its end, the two ends of a traceback that say
    something."""
    if len(text) <= limit:
        return text
    half = limit // 2
    return f"{text[:half]}\n[… {len(text) - 2 * half} characters …]\n{text[-half:]}"


def header(versions: str = "") -> str:
    """What this is and where it runs, in one line. `versions`: Qt's, from
    whoever has loaded it."""
    import platform

    from . import __version__, build_id, system_deps

    release = system_deps.read_os_release()
    build = build_id()
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "")
    session = os.environ.get("XDG_SESSION_TYPE", "")
    parts = [
        f"Silux {__version__}" + (f" ({build})" if build else ""),
        release.get("PRETTY_NAME") or release.get("ID") or "",
        f"kernel {platform.release()}",
        " ".join(part for part in (desktop, f"({session})" if session else "") if part),
        f"Python {platform.python_version()}",
        versions,
        "AppImage" if os.environ.get("APPIMAGE") else ""]
    return " · ".join(part for part in parts if part)


def _now(seconds: Optional[float] = None) -> str:
    # Without the time zone: it says where somebody lives.
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(seconds))


class Log:
    """The log of one Silux, from its start to its end. `window`: it says in
    the terminal what breaks, instead of whoever reports it."""

    def __init__(self, file: pathlib.Path, *, window: bool = False, verbose: bool = False,
                 versions: str = "") -> None:
        self.file = file
        self.window = window
        self.verbose = verbose
        # Why the last thing couldn't be written; None if it was.
        self.problem: Optional[str] = None
        self._versions = versions
        # Made when there is something to write: from a checkout it asks git.
        self._heading: Optional[str] = None
        self._heading_due = True
        # Again by the same thread: what is collected while an entry is
        # written can make Qt say something.
        self._lock = threading.RLock()
        self._seen: dict[tuple[str, str, str], _Seen] = {}
        self._left_out = 0
        self._cover = None
        self._cover_made = 0.0
        self._crash_fd: Optional[int] = None
        self._crash_path: Optional[str] = None

    def _header(self) -> str:
        if self._heading is None:
            self._heading = self._covered(header(self._versions))
        return self._heading

    # -- what goes in ---------------------------------------------------------

    def note(self, level: str, where: str, message: str, trace: str = "", *,
             say: Optional[str] = None, once: str = "") -> bool:
        """Something that happened, and whether it is in the file. `say`:
        what the terminal says of it, in the interface's language, with
        `{error}` where the message goes; None to say it only with
        --verbose. `once`: what tells it from another with the same words."""
        with self._lock:
            key = (level, where, once or _FIGURES.sub("#", message)[:MAX_MESSAGE_CHARS])
            if seen := self._seen.get(key):
                seen.again += 1
                if time.monotonic() - seen.written >= REPEATS_EVERY_S:
                    self._write_repeats(seen)
                return self.problem is None
            # Room of their own for the errors, whatever else is said.
            if len(self._seen) >= MAX_ENTRIES * (2 if level in (ERROR, FATAL) else 1):
                self._left_out += 1
                return False
            message = self._covered(message, MAX_MESSAGE_CHARS)
            trace = self._covered(trace, MAX_TRACE_CHARS)
            first, _newline, rest = message.partition("\n")
            title = f"{level} {where}: {first}"
            self._seen[key] = _Seen(title, 0, time.monotonic())
            body = "\n".join(part for part in (rest, trace) if part.strip())
            kept = self._append(self._entry(title, body))
            if say is not None or self.verbose:
                text = (say or "{error}").replace("{error}", message if self.verbose else first)
                if kept and trace and not self.verbose:
                    text += " " + _("log.detail").format(path=shown_path())
                self._say(level, text, trace if self.verbose or not kept else "")
            return kept

    def begin(self) -> None:
        """The window opens: its header, now."""
        with self._lock:
            self._append("")
            if self.verbose:
                self._say(INFO, self._header())
                self._say(INFO, shown_path())

    def flush(self) -> None:
        """The counts still in memory."""
        with self._lock:
            for seen in self._seen.values():
                if seen.again:
                    self._write_repeats(seen)
            if self._left_out:
                self._append(self._entry(
                    f"{WARNING} log: {self._left_out} more messages not written", ""))
                self._left_out = 0

    def _write_repeats(self, seen: _Seen) -> None:
        times, seen.again, seen.written = seen.again, 0, time.monotonic()
        self._append(self._entry(f"again ×{times}: {seen.title}", ""))

    @staticmethod
    def _entry(title: str, body: str) -> str:
        """One line, and what goes with it indented: nothing a message
        carries can pass for another entry."""
        lines = [f"{_now()} {title}", *(f"    {line}".rstrip() for line in body.splitlines())]
        return "\n".join(lines) + "\n"

    def _covered(self, text: str, limit: int = MAX_MESSAGE_CHARS) -> str:
        """`text` without what identifies anyone, up to `limit`. If that
        fails, without the text: it doesn't go in uncovered."""
        # Covered before it is cut: half a serial number isn't recognised.
        # What this first cut splits is in the middle the second one drops.
        return _shorter(self._cover_text(_shorter(text, MAX_COVERED_CHARS)), limit)

    def _cover_text(self, text: str) -> str:
        if not text:
            return ""
        try:
            from . import privacidad

            now = time.monotonic()
            if self._cover is None or now - self._cover_made > COVER_FOR_S:
                self._cover, self._cover_made = privacidad.Cover(self._cover), now
            return self._cover.text(text)
        except Exception as exc:  # noqa: BLE001
            return f"[not written: it couldn't be covered, {type(exc).__name__}]"

    # -- the terminal ---------------------------------------------------------

    def _say(self, level: str, text: str, trace: str = "") -> None:
        color, plain = (_COLORS.get(level, GREY), PLAIN) if _in_color() else ("", "")
        if level in (DEBUG, INFO):
            line = f"{color}{text}{plain}"
        else:
            label = _("log.warning") if level == WARNING else _("log.error")
            line = f"{color}{label}:{plain} {text}"
        say_line("\n".join(part for part in (line, trace) if part))

    # -- the file -------------------------------------------------------------

    def _append(self, entry: str) -> bool:
        try:
            self._write(entry)
        except (OSError, RuntimeError) as exc:
            # RuntimeError: `Path.home` with nobody's home to give.
            self.problem = getattr(exc, "strerror", None) or str(exc)
            return False
        self.problem = None
        return True

    def _write(self, entry: str) -> None:
        folder = self.file.parent
        make_private(folder)
        if folder.stat().st_uid != os.geteuid():
            raise _not_ours()
        for _turn in range(5):
            fd = _open_own(self.file)
            try:
                locked = _lock(fd)
                size = os.fstat(fd).st_size
                heading = ""
                if self._heading_due or not size:
                    heading = self._entry(f"==== {self._header()}", "")
                data = (heading + entry).encode("utf-8", "backslashreplace")
                if locked and not _is_at(fd, self.file):
                    # Another Silux turned it meanwhile.
                    continue
                if locked and size and size + len(data) > LIMIT_BYTES:
                    os.replace(self.file, self.file.with_name(PREVIOUS))
                    continue
                _write_all(fd, data)
                self._heading_due = False
                return
            finally:
                os.close(fd)
        raise OSError(errno.EAGAIN, os.strerror(errno.EAGAIN))

    # -- a crash in native code -------------------------------------------------

    def set_trap(self) -> None:
        """Where `faulthandler` writes if this process crashes. One already
        on (PYTHONFAULTHANDLER, pytest's) is left as it is."""
        if faulthandler.is_enabled():
            return
        try:
            for _turn in range(3):
                fd, name = tempfile.mkstemp(CRASH_SUFFIX, CRASH_PREFIX, self.file.parent)
                fd = _not_a_standard_one(fd)
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                if os.fstat(fd).st_nlink:
                    break
                # Another Silux, opening too, took it for one left behind.
                os.close(fd)
            else:
                raise OSError(errno.EAGAIN, os.strerror(errno.EAGAIN))
            os.write(fd, (self._header() + "\n").encode("utf-8", "backslashreplace"))
            faulthandler.enable(fd, all_threads=True)
        except (OSError, RuntimeError, ValueError):
            # Nowhere to leave it: at least on the terminal.
            _trap_on_the_terminal()
            return
        self._crash_fd, self._crash_path = fd, name

    def remove_trap(self) -> None:
        if self._crash_fd is None:
            return
        faulthandler.disable()
        try:
            os.unlink(self._crash_path)
        except OSError:
            pass
        os.close(self._crash_fd)
        self._crash_fd = self._crash_path = None

    def collect_crashes(self) -> None:
        """What crashes before this one left, into the log, and their files
        away. One whose process lives is locked; one that can't be written
        to the log waits for the next time."""
        try:
            found = sorted((p for p in self.file.parent.iterdir()
                            if _CRASH_FILE.fullmatch(p.name)),
                           key=lambda p: p.stat(follow_symlinks=False).st_mtime)
        except OSError:
            return
        for crash in found:
            try:
                fd = os.open(crash, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
            except OSError:
                continue
            try:
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    continue
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                when = os.fstat(fd).st_mtime
                text = os.read(fd, CRASH_READ_BYTES).decode("utf-8", "replace")
                which, _newline, trace = text.partition("\n")
                trace = _EXTENSIONS.sub("", trace).strip()
                # In the terminal, the last one: the others were said then.
                if not trace or self.note(
                        ERROR, "crash", f"on {_now(when)}, {which}", trace, once=crash.name,
                        say=_("log.crashed") if crash == found[-1] else None):
                    os.unlink(crash)
            except OSError:
                continue
            finally:
                os.close(fd)


# -- the file, by hand ----------------------------------------------------------

def _not_ours() -> PermissionError:
    return PermissionError(errno.EPERM, os.strerror(errno.EPERM))


def _not_a_standard_one(fd: int) -> int:
    """`fd` under a number past standard error's. With stderr closed (`2>&-`)
    a file opened next takes its number, and what a driver or a child writes
    to standard error would go in it uncovered."""
    if fd > 2:
        return fd
    try:
        return fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 3)
    finally:
        os.close(fd)


def _open_own(file: pathlib.Path) -> int:
    """The log open to add to it: a plain file of this user's, only theirs to
    read. A link isn't followed, and a pipe isn't waited for."""
    fd = _not_a_standard_one(os.open(
        file, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW
        | os.O_NONBLOCK | os.O_CLOEXEC, 0o600))
    try:
        what = os.fstat(fd)
        if not stat.S_ISREG(what.st_mode) or what.st_uid != os.geteuid():
            raise _not_ours()
        if what.st_mode & 0o077:
            os.fchmod(fd, 0o600)
    except OSError:
        os.close(fd)
        raise
    return fd


def _write_all(fd: int, data: bytes) -> None:
    while data:
        data = data[os.write(fd, data):]


def _lock(fd: int) -> bool:
    """Whether the file is this process's for a moment. Without it, an entry
    is still added whole (O_APPEND), but the log isn't turned."""
    for _try in range(LOCK_TRIES):
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            time.sleep(LOCK_PAUSE_S)
        except OSError:
            # A file system without locks.
            return False
    return False


def _is_at(fd: int, file: pathlib.Path) -> bool:
    try:
        there = os.stat(file, follow_symlinks=False)
    except OSError:
        return False
    return os.path.samestat(os.fstat(fd), there)


def _in_color() -> bool:
    try:
        return (sys.stderr.isatty() and not os.environ.get("NO_COLOR")
                and os.environ.get("TERM") != "dumb")
    except (AttributeError, ValueError):
        return False


def say_line(text: str) -> None:
    """To the terminal, if there is one: closed or gone, nothing breaks."""
    if sys.stderr is None:
        # Started with it closed (`2>&-`): `print` would take None for
        # standard output, in front of the JSON.
        return
    try:
        print(text, file=sys.stderr, flush=True)
    except (OSError, ValueError, AttributeError):
        pass


def _trap_on_the_terminal() -> None:
    if faulthandler.is_enabled():
        return
    try:
        faulthandler.enable()
    except (OSError, RuntimeError, ValueError, AttributeError):
        # No stderr, or one with no descriptor.
        pass


# -- this process's -------------------------------------------------------------

_log: Optional[Log] = None


def start(*, window: bool = False, verbose: bool = False, versions: str = "") -> None:
    """Keep a log of this process. With `window`, that of a window that
    opens: its header, what earlier crashes left, and the trap for one."""
    global _log
    stop()
    if os.geteuid() == 0:
        _trap_on_the_terminal()
        return
    try:
        file = path()
    except RuntimeError:
        # Nobody's home folder to be found.
        _trap_on_the_terminal()
        return
    _log = Log(file, window=window, verbose=verbose, versions=versions)
    if window:
        _log.begin()
        _log.collect_crashes()
        _log.set_trap()
    else:
        _trap_on_the_terminal()


def stop() -> None:
    global _log
    log, _log = _log, None
    if log is not None:
        log.flush()
        log.remove_trap()


def flush() -> None:
    if _log is not None:
        _log.flush()


def says_it() -> bool:
    """Whether the log said what broke in the terminal, so that whoever
    caught it needn't: with a window, always."""
    return _log is not None and _log.window


def failure(where: str, error: str, trace: str) -> None:
    """One of Silux's own (`failures.Failures.record`)."""
    if _log is not None:
        _log.note(ERROR, where, error, trace, say=_("log.failed") if _log.window else None)


def qt_message(level: str, message: str, category: str = "") -> None:
    """Something Qt says. Its warnings, meant for whoever programs, go to
    the file; the terminal gets what is critical."""
    where = f"qt {category}" if category and category != "default" else "qt"
    if _log is None:
        # A tool or a test that builds a window: as Qt would.
        say_line(message)
    elif level in (DEBUG, INFO):
        if _log.verbose:
            _log.note(level, where, message)
    else:
        _log.note(level, where, message,
                  say="{error}" if level in (ERROR, FATAL) and _log.window else None)


def without_crash(errors: str) -> str:
    """A child's standard error, without the tracebacks faulthandler adds as
    native code takes it down."""
    return re.split(r"^Fatal Python error: ", errors, maxsplit=1, flags=re.M)[0]


def child_died(where: str, returncode: int, errors: str) -> None:
    """A child of Silux's killed by a signal, with what faulthandler left in
    its standard error. Its page already says the test or the driver
    failed."""
    if _log is None or returncode >= 0:
        return
    try:
        name = signal.Signals(-returncode).name
    except ValueError:
        name = str(-returncode)
    _log.note(WARNING, where, f"the child process died: {name}",
              _EXTENSIONS.sub("", errors).strip())


def cannot_start(reason: str) -> None:
    """The window can't open: `launch` tells the user, and here it stays."""
    if _log is not None:
        _log.note(ERROR, "start", reason)


def problem() -> Optional[str]:
    """Why the log can't be written, if it can't."""
    return _log.problem if _log is not None else None


def shown_path() -> str:
    """Where the log is, as it is shown: with «~»."""
    from .render import home_path

    try:
        return home_path(path())
    except RuntimeError:
        return NAME


def open_it() -> Optional[str]:
    """Open the log with the desktop's program, what was only counted
    written first. None, or why it couldn't be, to show."""
    from . import system_env

    if _log is not None:
        _log.flush()
        if not path().is_file():
            # Deleted with the window open.
            _log.begin()
    try:
        there = path().is_file()
    except (OSError, RuntimeError):
        there = False
    if not there:
        if why := problem():
            return _("log.open.unwritable").format(path=shown_path(), error=why)
        return _("log.open.none")
    if system_env.open_path(str(path())):
        return None
    return _("log.open.failed").format(path=shown_path())


# At the very end, after Qt's own cleaning up: a crash there is a crash too.
# `atexit` runs what was registered first last, so this module is imported
# before PySide6 (`launch`, `ui.app`).
atexit.register(stop)
