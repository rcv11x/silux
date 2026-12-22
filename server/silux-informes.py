#!/usr/bin/env python3
"""Receives the reports Silux sends, keeps them on disk and tells Discord.

One file, Python's standard library only, behind Nginx. It listens on the
Unix socket systemd makes for it (`silux-informes.socket`, which only the
nginx group can open), or without one on 127.0.0.1, and takes one request:
POST /v1/informes with a Silux report, gzipped or not. Nothing about who
sent it is written anywhere: Nginx passes
the client's address in X-Real-IP only so the per-person cap can be counted,
as an HMAC with a key that lives in memory and changes every day.

Settings, from the environment (the unit's EnvironmentFile):
    DISCORD_WEBHOOK          the private channel's webhook; without it, no notice
    SILUX_INFORMES_DIR       where reports are kept (the unit's StateDirectory)
    SILUX_INFORMES_ADDRESS   default 127.0.0.1, without systemd's socket
    SILUX_INFORMES_PORT      default 8081, without systemd's socket
"""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import http.server
import ipaddress
import json
import os
import pathlib
import re
import secrets
import shutil
import socket
import socketserver
import sys
import threading
import time
import unicodedata
import urllib.request
import uuid
import zlib
from collections import deque
from typing import Optional

PATH = "/v1/informes"

# A full report with its annex is about 380 kB, 55 kB gzipped.
MAX_BODY = 1024 * 1024
MAX_REPORT = 1024 * 1024

PER_HOUR = 5
PER_DAY = 20
ALL_PER_DAY = 200
# Requests a person may make in an hour, counted before anything is
# inflated: what costs memory is validating, and a refused one counts too.
ATTEMPTS_PER_HOUR = 30
# Validations at once: each holds up to MAX_REPORT inflated and its text,
# and the unit has MemoryMax=256M.
VALIDATING_AT_ONCE = 4
# How long a request waits for its turn before it is told to come back.
VALIDATING_WAIT_S = 10
# An IPv6 address is a person by its /64: one machine has 2^64 of them.
IPV6_PERSON_PREFIX = 64

# Below this much free space no report is kept, and past this much in the
# folder neither: it is on the system's disk.
MIN_FREE = 2 * 1024 ** 3
MAX_FOLDER = 2 * 1024 ** 3
# How long a request may take, from its first byte to its last.
REQUEST_TIMEOUT_S = 30

KEEP_DAYS = 90

# A report identical to one kept this long ago or less is the same one.
SEEN_S = 24 * 3600

# Read aloud without doubt: no 0, O, 1 or I.
ID_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
ID_LENGTH = 4

TITLES = ("# Informe de Silux", "# Silux report")
# The annex as Silux writes it (`annex.section`): its heading, then its block
# between fences, last of all. The block's lines are never a bare fence.
ANNEX_HEADINGS = ("\n## Anexo: los datos en crudo\n", "\n## Appendix: the raw data\n")
ANNEX_OPENS = "\n```text\nsilux-annex "
ANNEX_CLOSES = re.compile(r"\n```\n\n</details>\n*\Z")
# What Silux writes in place of the annex when it couldn't make one
# (`annex.section`): the annex's heading, last, and one line saying why.
# Its reason is one line: the dumper's last, or why it refused.
ANNEX_MISSING = re.compile(
    r"\n## (?:Anexo: los datos en crudo|Appendix: the raw data)\n\n"
    r"(?:No se han podido añadir|They could not be added): [^\n]{1,2000}\n*\Z")
# A report's first and next-to-last pages, in each language: with the
# heading above, what tells a report without its annex from text that only
# borrowed the title. The short one, the terminal's without Qt
# (`report.build`), begins with the processor, in Spanish whatever the
# language until its text becomes translation keys; its English pair comes
# with them. Its annex is asked of it as of the full one.
SECTIONS = (("## Inicio", "## Diagnóstico"), ("## Home", "## Diagnosis"),
            ("## Procesador", "## Diagnóstico"))
VERSION = re.compile(r"^# (?:Informe de Silux|Silux report) (\S+)")
DISTRIBUTION = re.compile(r"^- \*\*(?:Distribución|Distribution):\*\* (.+)$", re.M)
# «sí», or «no» with how many data needed them; reports before 2026.12.9
# don't say.
PERMISSIONS = re.compile(r"^- \*\*(?:Permisos|Permissions):\*\* (.+)$", re.M)
# What that line says in either language (`report.head.permissions.*`), for
# the notice, which is read in Spanish. The count is the only number in it.
PERMISSIONS_YES = ("sí", "yes")
PERMISSIONS_UNNEEDED = ("no; ningún dato los necesita", "no; no datum needs them")
PERMISSIONS_MISSING = re.compile(
    r"^no; (?:faltan? (\d+) datos? que los necesitan?|(\d+) (?:data|datum) that needs? them (?:are|is) missing)$")
# The short report names the processor in bold under its heading (on a
# hybrid, followed by its cores and threads), and each card as a heading
# under «Gráficos»: the first of each.
SHORT_CPU = re.compile(r"^## (?:Procesador|Processor)\n\n\*\*(.+?)\*\*", re.M)
SHORT_GPU = re.compile(r"^## (?:Gráficos|Graphics)\n\n### (.+)$", re.M)
HOME = re.compile(r"^## (?:Inicio|Home)$", re.M)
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
        self._attempts: dict[bytes, deque] = {}
        self._today = 0

    def _person(self, address: str) -> bytes:
        """Who sent it, as an HMAC: an IPv6 address by its /64, which is
        what one machine is given; anything else as it came."""
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            ip = None
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is None:
            address = str(ipaddress.ip_network(f"{ip}/{IPV6_PERSON_PREFIX}", strict=False))
        elif isinstance(ip, ipaddress.IPv6Address):
            address = str(ip.ipv4_mapped)
        return hmac.new(self._key, address.encode(), hashlib.sha256).digest()

    def attempt(self, address: str) -> None:
        """Count one request from `address` before anything of it is read,
        or refuse it: validating is what costs, refused or not."""
        now = self._clock()
        with self._lock:
            self._new_day(now)
            times = self._attempts.setdefault(self._person(address), deque())
            while times and now - times[0] >= 3600:
                times.popleft()
            if len(times) >= ATTEMPTS_PER_HOUR:
                raise Refused(429, "too many requests this hour",
                              int(3600 - (now - times[0])) + 1)
            times.append(now)

    def take(self, address: str) -> None:
        """Count one report from `address`, or refuse it with when to come back."""
        now = self._clock()
        with self._lock:
            self._new_day(now)
            if self._today >= ALL_PER_DAY:
                raise Refused(429, "too many reports today", _until_tomorrow(now))
            person = self._person(address)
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
            self._attempts.clear()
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
        # A gzip cut short inflates what it has without a word, and one with
        # something after it leaves that aside.
        if not inflater.eof or inflater.unused_data:
            raise Refused(400, "not gzip")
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
    if (not text.startswith(TITLES) or not _whole(text)
            or not (_annex_last(text) or ANNEX_MISSING.search(text))):
        raise Refused(400, "not a Silux report with its annex or why it has none")
    return text


def _whole(text: str) -> bool:
    """Its first and next-to-last pages, in one language: a title and an
    annex alone don't make a report."""
    return any(re.search(rf"^{re.escape(first)}$", text, re.M)
               and re.search(rf"^{re.escape(last)}$", text, re.M)
               for first, last in SECTIONS)


def _annex_last(text: str) -> bool:
    """The annex's heading and its block between fences, the last thing in
    the report, with no bare fence inside it."""
    opens = text.rfind(ANNEX_OPENS)
    closes = ANNEX_CLOSES.search(text)
    if opens == -1 or closes is None or closes.start() < opens:
        return False
    heading = max(text.rfind(h, 0, opens) for h in ANNEX_HEADINGS)
    inside = text[opens + len(ANNEX_OPENS):closes.start()]
    return heading != -1 and "\n```\n" not in f"\n{inside}\n"


# The most of a field of the report that its .json and its notice carry.
FIELD_CHARS = 100


def plain(value: Optional[str]) -> Optional[str]:
    """A field of someone's report as it may be shown: without control or
    format characters (a terminal runs an escape sequence; U+202E turns text
    around) and cut at `FIELD_CHARS`."""
    if value is None:
        return None
    kept = "".join(c for c in value.replace("\t", " ")
                   if unicodedata.category(c) not in ("Cc", "Cf")).strip()
    return kept[:FIELD_CHARS] or None


def summary(text: str) -> dict:
    """What the notice says of a report, read from the report itself."""
    version = VERSION.match(text)
    distribution = DISTRIBUTION.search(text)
    permissions = PERMISSIONS.search(text)
    return {"version": plain(version.group(1)) if version else None,
            "distribution": plain(distribution.group(1)) if distribution else None,
            "permissions": plain(permissions.group(1)) if permissions else None,
            # Home's rows first: under its cards' titles go the figures, where
            # the reports before them have the names. The processor's name
            # alone, without its cores and threads; every graphics card.
            "cpu": plain((_home_row(text, ("Procesador", "Processor")) or "").split(" · ")[0]
                         or _first_line_under(text, ("Procesador", "Processor"))
                         or _short_one(SHORT_CPU, text)),
            "gpu": plain(_home_row(text, ("Gráfica", "Graphics"))
                         or _first_line_under(text, ("Gráfica", "Graphics"))
                         or _short_one(SHORT_GPU, text))}


def permissions_in_spanish(said: str) -> str:
    """The report's permissions line in Spanish whatever its language; a
    shape it doesn't know, as it came."""
    if said in PERMISSIONS_YES:
        return "sí"
    if said in PERMISSIONS_UNNEEDED:
        return PERMISSIONS_UNNEEDED[0]
    if match := PERMISSIONS_MISSING.match(said):
        n = int(match.group(1) or match.group(2))
        return ("no; falta 1 dato que los necesita" if n == 1
                else f"no; faltan {n} datos que los necesitan")
    return said


def _first_line_under(text: str, titles: tuple) -> Optional[str]:
    for title in titles:
        match = re.search(rf"^### {title}\n\n(.+)$", text, re.M)
        if match:
            return match.group(1).strip()
    return None


def _home_row(text: str, titles: tuple) -> Optional[str]:
    """What a row at the top of Home says («- Procesador: …»). Only of Home:
    other pages have rows with those names."""
    home = HOME.search(text)
    if home is None:
        return None
    end = text.find("\n## ", home.end())
    page = text[home.end():end if end != -1 else None]
    for title in titles:
        match = re.search(rf"^- {title}: (.+)$", page, re.M)
        if match:
            return match.group(1).strip()
    return None


def _short_one(pattern: re.Pattern, text: str) -> Optional[str]:
    match = pattern.search(text)
    return match.group(1).strip() if match else None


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
        data = text.encode("utf-8")
        if (shutil.disk_usage(self.folder).free < MIN_FREE
                or self._used() + len(data) > MAX_FOLDER):
            raise Refused(503, "no room for reports")
        day = self.folder / now.date().isoformat()
        day.mkdir(mode=0o700, exist_ok=True)
        with self._lock:
            while True:
                ident = "".join(secrets.choice(ID_ALPHABET) for _n in range(ID_LENGTH))
                # Unique on every day kept, not only today's: «traer
                # informes» goes by the number, and a new one equal to an
                # old one would never be fetched.
                if self._taken(ident):
                    continue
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

    def _taken(self, ident: str) -> bool:
        return any(True for _found in self.folder.glob(f"*/{ident}.md")) or any(
            True for _found in self.folder.glob(f"traidos/*/{ident}.md"))

    def _used(self) -> int:
        """What the reports kept take, fetched ones included."""
        return sum(path.stat().st_size for path in self.folder.rglob("*") if path.is_file())

    def sweep(self) -> None:
        """The days past `KEEP_DAYS`, now: at start and once a day, whether
        any report arrives or not (`sweeping`)."""
        self._sweep(dt.datetime.fromtimestamp(self._clock(), dt.timezone.utc).date(),
                    again=True)

    def _sweep(self, today: dt.date, again: bool = False) -> None:
        """Once a day, the days older than `KEEP_DAYS`, also those already
        fetched (`traidos/`)."""
        with self._lock:
            if self._swept == today and not again:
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


# Discord's Markdown: each of these, escaped, is shown as itself.
MARKDOWN = re.compile(r"([\\*_~`|>#\[\]()<@])")
# Discord's flag for a message without previews: no card for a link.
SUPPRESS_EMBEDS = 1 << 2


def _shown(value: str) -> str:
    """A field of someone's report as the notice shows it: plain (`plain`),
    with every Markdown character as itself, so no link is masked, no
    heading or quote made, and nothing looks like a mention."""
    return MARKDOWN.sub(r"\\\1", plain(value) or "")


def notify(webhook: str, ident: str, text: str) -> None:
    """Tell the private channel, with the report attached. A failure only
    says so in the journal: the report is on disk either way."""
    about = summary(text)
    lines = [f"**Informe {ident}** · Silux {_shown(about['version'] or '?')}"]
    if about["permissions"]:
        about["permissions"] = permissions_in_spanish(about["permissions"])
    for label, key in (("CPU", "cpu"), ("GPU", "gpu"), ("Distribución", "distribution"),
                       ("Permisos", "permissions")):
        if about[key]:
            lines.append(f"{label}: {_shown(about[key])}")
    payload = json.dumps({"content": "\n".join(lines)[:1900], "allowed_mentions": {"parse": []},
                          "flags": SUPPRESS_EMBEDS}, ensure_ascii=False)
    boundary = uuid.uuid4().hex
    body = b"".join((
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"payload_json\"\r\n"
        "Content-Type: application/json\r\n\r\n".encode(),
        payload.encode("utf-8"), b"\r\n",
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"files[0]\"; "
        f"filename=\"informe-{ident}.md\"\r\nContent-Type: text/markdown\r\n\r\n".encode(),
        text.encode("utf-8"), b"\r\n",
        f"--{boundary}--\r\n".encode()))
    # The request is made inside the `try` and only the error's type is
    # written: the webhook carries the channel's token, and urllib puts the
    # whole address in some of its messages («unknown url type: '…'»).
    try:
        request = urllib.request.Request(
            webhook, data=body, method="POST",
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                     "User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=20) as answer:
            answer.read()
    except Exception as exc:                            # noqa: BLE001
        print(f"notice for {ident} not sent: {type(exc).__name__}",
              file=sys.stderr, flush=True)


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "silux-informes"
    sys_version = ""
    # Each read and write of the socket: a request that sends a byte now and
    # then held a thread for ever.
    timeout = REQUEST_TIMEOUT_S
    # Set by `make_server`.
    limits: Limits
    store: Store
    seen: Seen
    webhook: Optional[str]
    validating: threading.BoundedSemaphore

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
        # «²» is a digit to `isdigit` and not to `int`: the request ended
        # without an answer.
        if length is None or not (length.isascii() and length.isdecimal()):
            raise Refused(411, "length required")
        if int(length) > MAX_BODY:
            raise Refused(413, "report too big")
        # Counted before anything is read or inflated: what costs is that.
        self.limits.attempt(address)
        if not self.validating.acquire(timeout=VALIDATING_WAIT_S):
            raise Refused(503, "busy", VALIDATING_WAIT_S)
        try:
            body = self.rfile.read(int(length))
            text = read_report(body, (self.headers.get("Content-Encoding") or "").strip().lower())
        finally:
            self.validating.release()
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


class UnixServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    """The same service on a Unix socket made by systemd
    (`silux-informes.socket`), which only the nginx group can open."""

    daemon_threads = True
    handle_error = Server.handle_error

    def __init__(self, listening: socket.socket, handler):
        # Already bound and listening: systemd did it, with its owner and
        # mode. Nothing to bind or activate here.
        super().__init__(listening.getsockname(), handler, bind_and_activate=False)
        self.socket.close()
        self.socket = listening


# The first socket systemd passes (SD_LISTEN_FDS_START, sd_listen_fds(3)).
SYSTEMD_FIRST_FD = 3


def systemd_socket(environ=os.environ, first_fd: int = SYSTEMD_FIRST_FD) -> Optional[socket.socket]:
    """The listening socket systemd passed this process, or None. LISTEN_PID
    says which process they are for: a child that inherited the environment
    mustn't take them."""
    if environ.get("LISTEN_PID") != str(os.getpid()):
        return None
    count = environ.get("LISTEN_FDS", "")
    if not (count.isascii() and count.isdecimal()) or int(count) < 1:
        return None
    return socket.socket(fileno=first_fd)


def make_server(address: str, port: int, folder: pathlib.Path, webhook: Optional[str],
                clock=time.time, listening: Optional[socket.socket] = None):
    """The service on `listening`, the socket systemd passed; without it, on
    `address` and `port`, as in the suite and by hand."""
    handler = type("BoundHandler", (Handler,), {
        "limits": Limits(clock), "store": Store(folder, clock), "seen": Seen(clock),
        "webhook": webhook, "validating": threading.BoundedSemaphore(VALIDATING_AT_ONCE)})
    if listening is not None:
        return UnixServer(listening, handler)
    return Server((address, port), handler)


def sweeping(store: Store, stop: threading.Event, every_s: float = 86400) -> None:
    """Take away the days past `KEEP_DAYS` now and once a day, until `stop`:
    the 90 days held only when a report arrived."""
    while True:
        try:
            store.sweep()
        except OSError as error:
            print(f"sweep failed: {type(error).__name__}", file=sys.stderr, flush=True)
        if stop.wait(every_s):
            return


def main() -> int:
    folder = pathlib.Path(os.environ.get("SILUX_INFORMES_DIR", "/var/lib/silux-informes"))
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    webhook = os.environ.get("DISCORD_WEBHOOK") or None
    if webhook is None:
        print("DISCORD_WEBHOOK is not set: reports are kept without a notice",
              file=sys.stderr, flush=True)
    listening = systemd_socket()
    server = make_server(os.environ.get("SILUX_INFORMES_ADDRESS", "127.0.0.1"),
                         int(os.environ.get("SILUX_INFORMES_PORT", "8081")), folder, webhook,
                         listening=listening)
    threading.Thread(target=sweeping, args=(server.RequestHandlerClass.store, threading.Event()),
                     daemon=True).start()
    if listening is not None:
        print(f"listening on the socket systemd passed, {server.server_address}",
              file=sys.stderr, flush=True)
    else:
        print(f"listening on {server.server_address[0]}:{server.server_address[1]}",
              file=sys.stderr, flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
