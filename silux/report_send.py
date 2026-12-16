"""Send the report from the terminal: `--send`, and `--send FILE`.

What leaves the machine is what the person saw: the report is written first
to a file of its own, in a folder only they can read, and what goes is the
bytes written there, and only if the file is still those bytes when they say
yes. A file of theirs (`--send FILE`) is checked whole before a byte of it
is shown or sent: its size, that it is a Silux report shaped as the server
takes it, that it is anonymous, and that nothing identifying this machine is
in it. The answer comes only from a terminal: without one nothing is sent.

No Qt: the report itself is made by the caller (`cli.main`), and it goes
out through `report_upload.upload_in_child`, as the window's does.
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import re
import stat
import tempfile
from typing import Callable, Optional, TextIO

# The most a report may weigh: the server's own limit (`MAX_REPORT`).
MAX_BYTES = 1 << 20

# How the server tells a report (server/silux-informes.py, `read_report`):
# its title, its first and next-to-last pages in one language, and its
# annex last, or the line saying why it has none.
TITLES = ("# Informe de Silux", "# Silux report")
SECTIONS = (("## Inicio", "## Diagnóstico"), ("## Home", "## Diagnosis"),
            ("## Procesador", "## Diagnóstico"))
ANNEX_HEADINGS = ("\n## Anexo: los datos en crudo\n", "\n## Appendix: the raw data\n")
ANNEX_OPENS = "\n```text\nsilux-annex "
ANNEX_CLOSES = re.compile(r"\n```\n\n</details>\n*\Z")
ANNEX_MISSING = re.compile(
    r"\n## (?:Anexo: los datos en crudo|Appendix: the raw data)\n\n"
    r"(?:No se han podido añadir|They could not be added): [^\n]{1,2000}\n*\Z")
# The header line only a report with identifiers has: the machine's name
# (`report.header`, `report.head.host`, in both languages).
HOST_LINE = re.compile(r"^- \*\*(?:Equipo|Machine):\*\* ", re.M)
# And the one an anonymous full report has: what it covered and with what
# (`report.head.covered`). The short one has none to look for.
FULL_FIRST = re.compile(r"^## (?:Inicio|Home)$", re.M)
COVERED_LINE = re.compile(r"^- \*\*(?:Tapado|Covered):\*\* ", re.M)

# Only these answers send it.
YES = frozenset({"y", "yes"})


class SendError(Exception):
    """Why nothing was sent, as a code `cli` says in words."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.code = code


def is_report(text: str) -> bool:
    """Whether `text` is a Silux report as the server takes it."""
    if not text.startswith(TITLES):
        return False
    whole = any(re.search(rf"^{re.escape(first)}$", text, re.M)
                and re.search(rf"^{re.escape(last)}$", text, re.M)
                for first, last in SECTIONS)
    return whole and (_annex_last(text) or bool(ANNEX_MISSING.search(text)))


def _annex_last(text: str) -> bool:
    opens = text.rfind(ANNEX_OPENS)
    closes = ANNEX_CLOSES.search(text)
    if opens == -1 or closes is None or closes.start() < opens:
        return False
    heading = max(text.rfind(h, 0, opens) for h in ANNEX_HEADINGS)
    inside = text[opens + len(ANNEX_OPENS):closes.start()]
    return heading != -1 and "\n```\n" not in f"\n{inside}\n"


def check(data: bytes, identifiers: Optional[dict] = None) -> str:
    """The report in `data`, if it may be sent; `SendError` otherwise.
    `identifiers`: what identifies this machine
    (`privacidad.of_this_machine`), asked for when not given."""
    if len(data) > MAX_BYTES:
        raise SendError("toolarge")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise SendError("notutf8") from None
    if not is_report(text):
        raise SendError("notreport")
    # The header: what comes before its first page.
    header = text.split("\n## ", 1)[0]
    if HOST_LINE.search(header) or (FULL_FIRST.search(text) and not COVERED_LINE.search(header)):
        raise SendError("notanonymous")
    if identifiers is None:
        from .privacidad import of_this_machine
        identifiers = of_this_machine()
    if any(value and value in text for value in identifiers):
        raise SendError("identifiers")
    return text


def private_folder(cache: Optional[str] = None) -> pathlib.Path:
    """`~/.cache/silux/send`, made if missing, and only if it is a real
    folder of this user's that no one else can enter: the report is
    written there before it is shown."""
    # A relative XDG_CACHE_HOME is ignored, as the XDG spec says: it would
    # land in whatever folder this was called from.
    given = cache or os.environ.get("XDG_CACHE_HOME") or ""
    try:
        base = pathlib.Path(given) if given.startswith("/") else pathlib.Path.home() / ".cache"
    except (KeyError, RuntimeError) as error:
        # No HOME and a user the system doesn't know (a container).
        raise SendError("folder", str(error)) from error
    folder = base / "silux" / "send"
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = os.lstat(folder)
    except OSError as error:
        raise SendError("folder", str(error)) from error
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
            or info.st_mode & 0o077):
        raise SendError("folder", str(folder))
    return folder


def write(text: str, folder: pathlib.Path) -> tuple[pathlib.Path, bytes]:
    """The report in a file of its own in `folder`: a new name each time,
    created by this call (never one already there), readable only by this
    user."""
    data = text.encode("utf-8")
    name = None
    try:
        fd, name = tempfile.mkstemp(prefix="report-", suffix=".md", dir=folder)
        with os.fdopen(fd, "wb") as out:
            out.write(data)
    except OSError as error:
        # A full disk, a home folder gone read-only.
        if name is not None:
            try:
                os.unlink(name)
            except OSError:
                pass
        raise SendError("write", str(error)) from error
    return pathlib.Path(name), data


def read(path: pathlib.Path) -> bytes:
    """A file to send: at most `MAX_BYTES` and one more, to tell it's
    bigger, and only a regular file. Looked at before it is opened: opening
    a device does something (a serial port resets the board on it)."""
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            raise SendError("notreport")
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOCTTY)
        with os.fdopen(fd, "rb") as source:
            # Again on what was opened: the name may now be something else.
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise SendError("notreport")
            return source.read(MAX_BYTES + 1)
    except OSError as error:
        raise SendError("unreadable", str(error)) from error


def unchanged(path: pathlib.Path, data: bytes) -> bool:
    """Whether the file still holds `data`, byte for byte."""
    try:
        now = read(path)
    except SendError:
        return False
    return hashlib.sha256(now).digest() == hashlib.sha256(data).digest()


def ask(question: str, stdin: TextIO, stderr: TextIO) -> bool:
    """`question` on the standard error, the answer from the standard
    input, which must be a terminal. Only «y» or «yes» send; the end of
    the input, Ctrl+C or anything else don't."""
    if not stdin.isatty():
        return False
    # What was typed while the report was being made doesn't answer: a
    # «y» meant for something else would send it unseen.
    import termios

    try:
        termios.tcflush(stdin.fileno(), termios.TCIFLUSH)
    except (termios.error, OSError, ValueError):
        pass
    stderr.write(question)
    stderr.flush()
    try:
        answer = stdin.readline()
    except (KeyboardInterrupt, OSError, ValueError):
        # Ctrl+C, or bytes that aren't text in this terminal's encoding.
        stderr.write("\n")
        return False
    return answer.strip().lower() in YES


def send(data: bytes, upload: Optional[Callable[[str], str]] = None) -> str:
    """Send the report and return its number."""
    from . import report_upload

    return (upload or report_upload.upload_in_child)(data.decode("utf-8"))
