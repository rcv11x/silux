"""Whether another Silux window of this user's is open.

Each window holds a lock file, shared with the others, from its start to its
end: whoever can have it alone is the only one. The kernel lets it go if the
process dies, so nothing is left to clean.

Only what must not be done under another window's feet asks: uninstalling,
which would leave it writing again what was removed.
"""

from __future__ import annotations

import fcntl
import os
import pathlib
from typing import Optional

from .history import data_dir

NAME = "silux-open.lock"
# The history's: a window from before this file existed holds it alone while
# it writes (`history_store`).
HISTORY_LOCK = "silux.db.lock"

_descriptor: Optional[int] = None


def lock_path() -> pathlib.Path:
    """In the folder that goes with the session, or without one, in Silux's."""
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    return pathlib.Path(runtime) / NAME if runtime else data_dir() / NAME


def _open(path: pathlib.Path, create: bool) -> Optional[int]:
    try:
        return os.open(path, os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW | (os.O_CREAT if create else 0),
                       0o600)
    except OSError:
        return None


def announce() -> None:
    """This window is open. Without a folder to say it in, it goes on: only
    the notice of `others` is lost."""
    global _descriptor
    if _descriptor is None:
        _descriptor = _open(lock_path(), create=True)
    if _descriptor is not None:
        try:
            fcntl.flock(_descriptor, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except OSError:
            pass


def leave() -> None:
    global _descriptor
    if _descriptor is not None:
        os.close(_descriptor)
        _descriptor = None


def _held(descriptor: int) -> bool:
    """Whether somebody else has it. A lock turned from shared to alone is
    let go first, so ours is taken again whatever the answer."""
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        held = False
    except BlockingIOError:
        held = True
    except OSError:
        return False            # a file system without locks tells nothing
    try:
        fcntl.flock(descriptor, (fcntl.LOCK_SH if descriptor == _descriptor else fcntl.LOCK_UN)
                    | fcntl.LOCK_NB)
    except OSError:
        pass
    return held


def others(writes_history: bool = False) -> bool:
    """Whether another window is open. `writes_history`: this one holds the
    history's lock, which then says nothing of the others."""
    asked = [(_descriptor, lock_path())]
    if lock_path() != data_dir() / NAME:
        # One opened without a session's folder says it there.
        asked.append((None, data_dir() / NAME))
    if not writes_history:
        asked.append((None, data_dir() / HISTORY_LOCK))
    for descriptor, path in asked:
        own = descriptor if descriptor is not None else _open(path, create=False)
        if own is None:
            continue
        try:
            if _held(own):
                return True
        finally:
            if own != _descriptor:
                os.close(own)
    return False
