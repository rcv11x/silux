#!/usr/bin/env python3
"""Receives the reports Silux sends, keeps them on disk and tells Discord.

One file, Python's standard library only, behind Nginx. It listens on
127.0.0.1 and takes one request: POST /v1/informes with a Silux report,
gzipped or not. Nothing about who sent it is written anywhere: Nginx passes
the client's address in X-Real-IP only so the per-person cap can be counted,
as an HMAC with a key that lives in memory and changes every day.

Settings, from the environment (the unit's EnvironmentFile):
    DISCORD_WEBHOOK          the private channel's webhook; without it, no notice
    SILUX_INFORMES_DIR       where reports are kept (the unit's StateDirectory)
    SILUX_INFORMES_ADDRESS   default 127.0.0.1
    SILUX_INFORMES_PORT      default 8081
"""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import http.server
import json
import os
import pathlib
import re
import secrets
import shutil
import sys
import threading
import time
import urllib.request
import uuid
import zlib
from collections import deque
from typing import Optional

PATH = "/v1/informes"

# A full report with its annex is about 380 kB, 55 kB gzipped.
MAX_BODY = 1024 * 1024
MAX_REPORT = 2 * 1024 * 1024

PER_HOUR = 5
PER_DAY = 20
ALL_PER_DAY = 500

# Below this much free space no report is kept.
MIN_FREE = 200 * 1024 * 1024

KEEP_DAYS = 90

# A report identical to one kept this long ago or less is the same one.
SEEN_S = 24 * 3600

# Read aloud without doubt: no 0, O, 1 or I.
ID_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
ID_LENGTH = 4

TITLES = ("# Informe de Silux", "# Silux report")
ANNEX_MARK = re.compile(r"^silux-annex \S+", re.M)
# What Silux writes in place of the annex when it couldn't make one
# (`annex.section`): the annex's heading, last, and one line saying why.
# Its reason is one line: the dumper's last, or why it refused.
ANNEX_MISSING = re.compile(
    r"\n## (?:Anexo: los datos en crudo|Appendix: the raw data)\n\n"
    r"(?:No se han podido añadir|They could not be added): [^\n]{1,2000}\n*\Z")
# A report's first and next-to-last pages, in each language: with the
# heading above, what tells a report without its annex from text that only
# borrowed the title.
SECTIONS = (("## Inicio", "## Diagnóstico"), ("## Home", "## Diagnosis"))
VERSION = re.compile(r"^# (?:Informe de Silux|Silux report) (\S+)")
DISTRIBUTION = re.compile(r"^- \*\*(?:Distribución|Distribution):\*\* (.+)$", re.M)
# «sí», or «no» with how many data needed them; reports before 2026.12.9
# don't say.
PERMISSIONS = re.compile(r"^- \*\*(?:Permisos|Permissions):\*\* (.+)$", re.M)
DAY_FOLDER = re.compile(r"^\d{4}-\d{2}-\d{2}$")

USER_AGENT = "silux-informes"


class Refused(Exception):
    def __init__(self, status: int, reason: str, retry_after: Optional[int] = None):
        super().__init__(reason)
        self.status, self.reason, self.retry_after = status, reason, retry_after


class Limits:
    """How many reports came, per person and in all, counted in memory.

    A person is an HMAC of their address with a key drawn every day: it is
    never written, and once the key changes nothing leads back to it.
    """

    def __init__(self, clock=time.time) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._day: Optional[dt.date] = None
        self._key = b""
        self._times: dict[bytes, deque] = {}
        self._today = 0

    def take(self, address: str) -> None:
        """Count one report from `address`, or refuse it with when to come back."""
        now = self._clock()
        with self._lock:
            self._new_day(now)
            if self._today >= ALL_PER_DAY:
                raise Refused(429, "too many reports today", _until_tomorrow(now))
            person = hmac.new(self._key, address.encode(), hashlib.sha256).digest()
            times = self._times.setdefault(person, deque())
            if len(times) >= PER_DAY:
                raise Refused(429, "too many reports today", _until_tomorrow(now))
            last_hour = [t for t in times if now - t < 3600]
            if len(last_hour) >= PER_HOUR:
                raise Refused(429, "too many reports this hour",
                              int(3600 - (now - min(last_hour))) + 1)
            times.append(now)
            self._today += 1

    def _new_day(self, now: float) -> None:
        day = dt.datetime.fromtimestamp(now, dt.timezone.utc).date()
        if day != self._day:
            self._day, self._key = day, secrets.token_bytes(32)
            self._times.clear()
            self._today = 0


class Seen:
    """The reports kept in the last day, by the SHA-256 of their text, in
    memory only: the same report sent again gets the first one's number,
    and is neither kept nor announced twice. Nothing about who sent it."""

    def __init__(self, clock=time.time) -> None:
        self._clock = clock
        self._reports: dict[bytes, tuple[str, float]] = {}
        # Held from looking a report up to remembering it, so two copies
        # arriving at once don't both get through.
        self.lock = threading.Lock()

    def number(self, digest: bytes) -> Optional[str]:
        now = self._clock()
        for old in [d for d, (_i, when) in self._reports.items() if now - when >= SEEN_S]:
            del self._reports[old]
        seen = self._reports.get(digest)
        return seen[0] if seen else None

    def remember(self, digest: bytes, ident: str) -> None:
        self._reports[digest] = (ident, self._clock())


def _until_tomorrow(now: float) -> int:
    today = dt.datetime.fromtimestamp(now, dt.timezone.utc)
    tomorrow = (today + dt.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return int((tomorrow - today).total_seconds()) + 1


def read_report(body: bytes, encoding: str) -> str:
    """The report's text, refused if it is too big or not a Silux report."""
    if encoding == "gzip":
        inflater = zlib.decompressobj(wbits=zlib.MAX_WBITS | 16)
        try:
            data = inflater.decompress(body, MAX_REPORT + 1)
        except zlib.error:
            raise Refused(400, "not gzip") from None
        if len(data) > MAX_REPORT or inflater.unconsumed_tail:
            raise Refused(413, "report too big")
    elif encoding in ("", "identity"):
        data = body
        if len(data) > MAX_REPORT:
            raise Refused(413, "report too big")
    else:
        raise Refused(415, "unknown encoding")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Refused(400, "not UTF-8") from None
    if not text.startswith(TITLES) or not (ANNEX_MARK.search(text) or _says_why_no_annex(text)):
        raise Refused(400, "not a Silux report with its annex or why it has none")
    return text


def _says_why_no_annex(text: str) -> bool:
    """A whole report that ends saying why it carries no annex: its first
    and next-to-last pages, in one language, and the annex's heading last."""
    if not ANNEX_MISSING.search(text):
        return False
    lines = set(text.splitlines())
    return any(first in lines and last in lines for first, last in SECTIONS)


def summary(text: str) -> dict:
    """What the notice says of a report, read from the report itself."""
    version = VERSION.match(text)
    distribution = DISTRIBUTION.search(text)
    permissions = PERMISSIONS.search(text)
    return {"version": version.group(1) if version else None,
            "distribution": distribution.group(1).strip() if distribution else None,
            "permissions": permissions.group(1).strip() if permissions else None,
            "cpu": _first_line_under(text, ("Procesador", "Processor")),
            "gpu": _first_line_under(text, ("Gráfica", "Graphics"))}


def _first_line_under(text: str, titles: tuple) -> Optional[str]:
    for title in titles:
        match = re.search(rf"^### {title}\n\n(.+)$", text, re.M)
        if match:
            return match.group(1).strip()
    return None


class Store:
    """The reports on disk: one folder per day, `<id>.md` and `<id>.json`."""

    def __init__(self, folder: pathlib.Path, clock=time.time) -> None:
        self.folder = folder
        self._clock = clock
        self._lock = threading.Lock()
        self._swept: Optional[dt.date] = None

    def keep(self, text: str) -> str:
        now = dt.datetime.fromtimestamp(self._clock(), dt.timezone.utc)
        self._sweep(now.date())
        if shutil.disk_usage(self.folder).free < MIN_FREE:
            raise Refused(503, "no room for reports")
        day = self.folder / now.date().isoformat()
        day.mkdir(mode=0o700, exist_ok=True)
        data = text.encode("utf-8")
        while True:
            ident = "".join(secrets.choice(ID_ALPHABET) for _n in range(ID_LENGTH))
            try:
                with open(day / f"{ident}.md", "xb") as out:
                    out.write(data)
                break
            except FileExistsError:
                continue
        about = dict(summary(text), size=len(data),
                     received=now.replace(second=0, microsecond=0).isoformat())
        (day / f"{ident}.json").write_text(json.dumps(about, ensure_ascii=False) + "\n")
        return ident

    def _sweep(self, today: dt.date) -> None:
        """Once a day, the days older than `KEEP_DAYS`, also those already
        fetched (`traidos/`)."""
        with self._lock:
            if self._swept == today:
                return
            self._swept = today
        oldest = today - dt.timedelta(days=KEEP_DAYS)
        for parent in (self.folder, self.folder / "traidos"):
            if not parent.is_dir():
                continue
            for day in parent.iterdir():
                if (day.is_dir() and DAY_FOLDER.match(day.name)
                        and dt.date.fromisoformat(day.name) < oldest):
                    shutil.rmtree(day, ignore_errors=True)


def notify(webhook: str, ident: str, text: str) -> None:
    """Tell the private channel, with the report attached. A failure only
    says so in the journal: the report is on disk either way."""
    about = summary(text)
    lines = [f"**Informe {ident}** · Silux {about['version'] or '?'}"]
    for label, key in (("CPU", "cpu"), ("GPU", "gpu"), ("Distribución", "distribution"),
                       ("Permisos", "permissions")):
        if about[key]:
            lines.append(f"{label}: {about[key]}")
    payload = json.dumps({"content": "\n".join(lines)[:1900], "allowed_mentions": {"parse": []}},
                         ensure_ascii=False)
    boundary = uuid.uuid4().hex
    body = b"".join((
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"payload_json\"\r\n"
        "Content-Type: application/json\r\n\r\n".encode(),
        payload.encode("utf-8"), b"\r\n",
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"files[0]\"; "
        f"filename=\"informe-{ident}.md\"\r\nContent-Type: text/markdown\r\n\r\n".encode(),
        text.encode("utf-8"), b"\r\n",
        f"--{boundary}--\r\n".encode()))
    request = urllib.request.Request(
        webhook, data=body, method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                 "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=20) as answer:
            answer.read()
    except Exception as exc:                            # noqa: BLE001
        print(f"notice for {ident} not sent: {type(exc).__name__}: {exc}",
              file=sys.stderr, flush=True)


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "silux-informes"
    sys_version = ""
    # Set by `make_server`.
    limits: Limits
    store: Store
    seen: Seen
    webhook: Optional[str]

    def log_message(self, format, *args):              # noqa: A002
        # BaseHTTPRequestHandler writes each request with the client's
        # address to stderr, and so to the journal: nothing is written.
        pass

    def do_POST(self):
        if self.path != PATH:
            return self._answer(404, {"error": "not found"})
        try:
            ident = self._receive()
        except Refused as refused:
            headers = {"Retry-After": str(refused.retry_after)} if refused.retry_after else {}
            # What wasn't read of the body would be taken for the next request.
            self.close_connection = True
            headers["Connection"] = "close"
            return self._answer(refused.status, {"error": refused.reason}, headers)
        return self._answer(201, {"id": ident})

    def do_GET(self):
        if self.path != PATH:
            return self._answer(404, {"error": "not found"})
        return self._answer(405, {"error": "only POST"}, {"Allow": "POST"})

    do_HEAD = do_PUT = do_DELETE = do_PATCH = do_GET

    def _receive(self) -> str:
        address = (self.headers.get("X-Real-IP") or "").strip()
        if not address:
            # Without it every sender would count as one person, and the
            # first five of the hour would shut out everyone else.
            print("request without X-Real-IP: Nginx is not passing it", file=sys.stderr,
                  flush=True)
            raise Refused(500, "server misconfigured")
        length = self.headers.get("Content-Length")
        if length is None or not length.isdigit():
            raise Refused(411, "length required")
        if int(length) > MAX_BODY:
            raise Refused(413, "report too big")
        body = self.rfile.read(int(length))
        text = read_report(body, (self.headers.get("Content-Encoding") or "").strip().lower())
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        with self.seen.lock:
            if (ident := self.seen.number(digest)) is not None:
                return ident
            self.limits.take(address)
            ident = self.store.keep(text)
            self.seen.remember(digest, ident)
        if self.webhook:
            threading.Thread(target=notify, args=(self.webhook, ident, text),
                             daemon=True).start()
        return ident

    def _answer(self, status: int, payload: dict, headers: Optional[dict] = None) -> None:
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # The default prints a traceback headed by the client's address.
        print(f"request failed: {sys.exc_info()[0].__name__}", file=sys.stderr, flush=True)


def make_server(address: str, port: int, folder: pathlib.Path, webhook: Optional[str],
                clock=time.time) -> Server:
    handler = type("BoundHandler", (Handler,), {
        "limits": Limits(clock), "store": Store(folder, clock), "seen": Seen(clock),
        "webhook": webhook})
    return Server((address, port), handler)


def main() -> int:
    folder = pathlib.Path(os.environ.get("SILUX_INFORMES_DIR", "/var/lib/silux-informes"))
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    webhook = os.environ.get("DISCORD_WEBHOOK") or None
    if webhook is None:
        print("DISCORD_WEBHOOK is not set: reports are kept without a notice",
              file=sys.stderr, flush=True)
    server = make_server(os.environ.get("SILUX_INFORMES_ADDRESS", "127.0.0.1"),
                         int(os.environ.get("SILUX_INFORMES_PORT", "8081")), folder, webhook)
    print(f"listening on {server.server_address[0]}:{server.server_address[1]}",
          file=sys.stderr, flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
