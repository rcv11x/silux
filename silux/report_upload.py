"""Send the anonymous report to Silux's author, when the person presses «Enviar».

The second thing Silux does on the network, after `updates`, and only when
asked: the report shown in the dialog, the same one that is saved, goes
gzipped by HTTPS to the author's server, which keeps it and posts it to a
private Discord channel. Nothing else goes with it: the User-Agent is
`updates.user_agent`, the name and the version.

No Qt. The window asks through `upload_in_child`, from a thread, so `urllib`
and `ssl` never load into the window. The report reaches the child through
an in-memory file: a few hundred kilobytes don't fit in an argument.
"""

from __future__ import annotations

import gzip
import json
import os
import re
from typing import BinaryIO, Callable, Optional

from . import updates
from .updates import UpdateError

URL = "https://informes.universolinux.org/v1/informes"

# Uploading a report takes longer than asking for a version: about 55 kB.
TIMEOUT_S = 30.0
UPLOAD_CHILD_S = 90
# The answer is `{"id": "7F3K"}`; anything longer isn't the server's.
MAX_ANSWER_BYTES = 4 << 10
# Four characters without 0, O, 1 or I, read aloud without doubt.
REPORT_ID = re.compile(r"^[A-HJ-NP-Z2-9]{4}$")

# What the server says with a status of its own. 429 comes with
# Retry-After, and `updates` reads it as a limit and when it lifts.
STATUSES = {400: "rejected", 413: "toolarge", 503: "full"}
# What the same report would meet again: not a report, too big, an answer
# that makes no sense. Sending it again isn't offered.
FINAL = frozenset({"rejected", "toolarge", "badreply"})


def retry_from(code: str, reset_at: Optional[float] = None) -> Optional[float]:
    """When sending again may be offered: None for never (`FINAL`), the
    moment a limit lifts, or 0.0 for now."""
    if code in FINAL:
        return None
    if code == "ratelimit" and reset_at is not None:
        return reset_at
    return 0.0


def post(url: str, body: bytes, timeout: float) -> BinaryIO:
    """POST a gzipped report to an HTTPS URL, through `updates`' opener."""
    import urllib.request

    if not url.lower().startswith("https://"):
        raise UpdateError("insecure", url)
    request = urllib.request.Request(url, data=body, method="POST", headers={
        "User-Agent": updates.user_agent(),
        "Content-Type": "text/markdown; charset=utf-8",
        "Content-Encoding": "gzip",
        "Accept": "application/json",
    })
    # No redirect is followed: one to HTTPS dropped the body and went on to
    # another address with who was sending.
    return updates._opener(redirects=False).open(request, timeout=timeout)


Poster = Callable[[str, bytes, float], BinaryIO]


def upload(text: str, poster: Poster = post) -> str:
    """Send `text` and return the number the server gives it."""
    body = gzip.compress(text.encode("utf-8"))
    try:
        with poster(URL, body, TIMEOUT_S) as response:
            data = response.read(MAX_ANSWER_BYTES + 1)
    except UpdateError:
        raise
    except updates._failures() as error:
        raise _upload_error(error) from error
    try:
        number = json.loads(data)["id"]
    except (ValueError, TypeError, KeyError) as error:
        raise UpdateError("badreply", repr(data[:200])) from error
    if not isinstance(number, str) or not REPORT_ID.match(number):
        raise UpdateError("badreply", repr(data[:200]))
    return number


def _upload_error(error: BaseException) -> UpdateError:
    import urllib.error

    if isinstance(error, urllib.error.HTTPError) and error.code in STATUSES:
        return UpdateError(STATUSES[error.code], f"{type(error).__name__}: {error}",
                           status=error.code)
    return updates._network_error(error)


# -- in a child -----------------------------------------------------------------


def upload_in_child(text: str) -> str:
    """`upload`, in a Python of its own."""
    from . import childrun

    data = text.encode("utf-8")
    fd = os.memfd_create("silux-report")
    try:
        os.write(fd, data)
        # From `/` and with a clean environment: it opens the network, and
        # nothing of the folder it was called from nor of the caller's
        # environment goes with it (seguridad-servidores.md 3.7).
        outcome = childrun.run(__name__, json.dumps({"fd": fd, "size": len(data)}),
                               timeout_s=UPLOAD_CHILD_S, pass_fds=(fd,), clean=True)
    finally:
        os.close(fd)
    answer = outcome.answer
    if answer is None:
        raise UpdateError("nochild", outcome.not_started or outcome.detail or "no answer")
    if "error" in answer:
        raise UpdateError(answer["error"], answer.get("detail", ""),
                          reset_at=answer.get("reset_at"), status=answer.get("status"))
    return answer["id"]


def _answer(question: dict) -> dict:
    data = b""
    while len(data) < question["size"]:
        chunk = os.pread(question["fd"], question["size"] - len(data), len(data))
        if not chunk:
            break
        data += chunk
    try:
        return {"id": upload(data.decode("utf-8"))}
    except UpdateError as error:
        return {"error": error.code, "detail": str(error), "reset_at": error.reset_at,
                "status": error.status}


def main() -> None:
    from . import childrun

    childrun.answer_once(_answer)


if __name__ == "__main__":
    main()
