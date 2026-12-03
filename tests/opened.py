"""What a piece of code opens, through `open()` or through `os.open`, which is
how `providers.base.read_text` reads. A test that only watched `open()` would
see nothing of what the providers read, and pass for that."""

import builtins
import contextlib
import os
from unittest import mock


def _as_text(path) -> str:
    return os.fsdecode(path) if isinstance(path, (str, bytes, os.PathLike)) else ""


@contextlib.contextmanager
def opened_paths():
    """The paths opened inside the `with`, in order."""
    paths: list[str] = []
    real_open, real_os_open = builtins.open, os.open

    def spy_open(file, *args, **kwargs):
        paths.append(_as_text(file))
        return real_open(file, *args, **kwargs)

    def spy_os_open(path, *args, **kwargs):
        paths.append(_as_text(path))
        return real_os_open(path, *args, **kwargs)

    with mock.patch.object(builtins, "open", spy_open), \
            mock.patch.object(os, "open", spy_os_open):
        yield paths
