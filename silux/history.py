"""Where Silux keeps what it saves of this machine: the tests' histories and
the reports it prepares. On the user's disk, never sent anywhere.

The classic processor test's history, `benchmarks.json`, stays in the same
folder for whoever had one: nothing reads it any more, and nothing deletes it.
"""

from __future__ import annotations

import os
import pathlib


def data_dir() -> pathlib.Path:
    base = os.environ.get("XDG_DATA_HOME") or (pathlib.Path.home() / ".local" / "share")
    return pathlib.Path(base) / "silux"


def reports_dir() -> pathlib.Path:
    """Where «Enviar mi informe» keeps each report it prepares."""
    return data_dir() / "informes"
