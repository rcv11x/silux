"""Where Silux keeps what it saves of this machine: the tests' histories and
the reports it prepares. On the user's disk, never sent anywhere.

The classic processor test's history, `benchmarks.json`, stays in the same
folder for whoever had one: nothing reads it any more, and nothing deletes it.
"""

from __future__ import annotations

import os
import pathlib
import stat


def data_dir() -> pathlib.Path:
    base = os.environ.get("XDG_DATA_HOME") or (pathlib.Path.home() / ".local" / "share")
    return pathlib.Path(base) / "silux"


def make_private(folder: pathlib.Path) -> None:
    """The data folder, only its owner's: what is in it counts on that, and
    whichever part of Silux comes first makes it. One made open by an
    earlier version is closed too; one that is a link is somebody's own
    arrangement and is left as it is."""
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    now = folder.stat(follow_symlinks=False)
    if stat.S_ISDIR(now.st_mode) and now.st_uid == os.geteuid() and now.st_mode & 0o077:
        try:
            folder.chmod(0o700)
        except OSError:
            # A file system without permissions.
            pass


def reports_dir() -> pathlib.Path:
    """Where «Enviar mi informe» keeps each report it prepares."""
    return data_dir() / "informes"
