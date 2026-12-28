"""Look for a new version and, if the user asks, replace the AppImage.

One of the two parts of the program that go on the network, with
`report_upload`, which reuses its HTTPS and its errors: it asks for the
latest version on opening (a setting turns that off) and with «Check now»,
and downloads only when «Update» is pressed. Who it connects to and why:
`docs/arquitectura.md#el-actualizador`.

No Qt. The window asks through `check_in_child` and `install_in_child`,
from a thread: the network runs in a Python of its own, so `urllib`,
`http.client`, `email` and `ssl` never load into the window. The network goes
through `open_url`, which the tests replace with a fake; none reaches GitHub.
"""

from __future__ import annotations

import errno
import hashlib
import json
import math
import os
import pathlib
import re
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field, replace
from typing import BinaryIO, Callable, Mapping, Optional

from . import __version__, build_id

REPO = "rcv11x/silux"
RELEASES_URL = f"https://github.com/{REPO}/releases"
# GitHub sends this one to the newest normal release's page, and each file of
# a release is under the second. Neither is the API, which without an account
# allows 60 questions an hour per address: behind a carrier's NAT many people
# share one, and the check failed for all of them.
LATEST_URL = f"{RELEASES_URL}/latest"
DOWNLOAD_URL = f"{RELEASES_URL}/download"
SUMS = "SHA256SUMS"
NORMAL = "silux-x86_64.AppImage"
COMPAT = "silux-x86_64-compat.AppImage"
ARM = "silux-aarch64.AppImage"
# What a release may have for each architecture, and how the header of a
# program says it is for it (`e_machine`, include/uapi/linux/elf-em.h).
FILES = {"x86_64": (NORMAL, COMPAT), "aarch64": (ARM,)}
ELF_MACHINES = {62: "x86_64", 183: "aarch64"}
# What the packager leaves at the end of a trial build's mark. It isn't a
# release's and no release has one to change it for: it never updates.
TRIAL_MARK = "-prueba"

# Caps on what each reply may bring. An AppImage is about 120 MB.
MAX_SUMS_BYTES = 64 << 10
MAX_APPIMAGE_BYTES = 400 << 20
# How long to wait for something to arrive. For the download it counts per
# read, not for the total: a slow connection that keeps moving isn't cut.
TIMEOUT_S = 15.0
DOWNLOAD_TIMEOUT_S = 60.0
CHUNK = 1 << 16


class UpdateError(Exception):
    """What prevents checking or updating. `code` is what the interface
    translates (`render.update_reason`); the text, the technical detail for
    the tooltip and the report."""

    def __init__(self, code: str, detail: str = "", reset_at: Optional[float] = None,
                 status: Optional[int] = None):
        super().__init__(detail or code)
        self.code = code
        # When GitHub takes questions again after limiting them, in seconds
        # since the epoch, if it said.
        self.reset_at = reset_at
        # The HTTP status GitHub answered with.
        self.status = status


@dataclass(frozen=True)
class Release:
    # Three numbers, or four for a second release the same day.
    version: tuple[int, ...]
    tag: str
    url: str
    # Asset name -> its download URL.
    assets: Mapping[str, str] = field(default_factory=dict)
    # The test version's number (0.4.0rc3 is 3); None for a final.
    prerelease: Optional[int] = None
    # Whether it has a file for the copy that asked (`check`).
    for_this_copy: bool = True

    @property
    def version_text(self) -> str:
        """«0.4.0» or «0.4.0rc3», as `__version__` writes it."""
        base = ".".join(str(n) for n in self.version)
        return f"{base}rc{self.prerelease}" if self.prerelease is not None else base

    @property
    def order(self) -> tuple[int, ...]:
        """To compare with `version_order`."""
        return _order(self.version, self.prerelease)


# -- versions -----------------------------------------------------------------

# A version is the day it was published, «2026.11.28», with a fourth number
# for a second release the same day, «2026.11.28.1». The pruebas before them,
# «0.4.0rc14», are still read to compare with.
_VERSION = re.compile(r"v?(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?(?:rc(\d+))?")


def _numbers(match: re.Match) -> tuple[int, ...]:
    return tuple(int(n) for n in match.groups()[:4] if n is not None)


def _order(version: tuple[int, ...], prerelease: Optional[int]) -> tuple[int, ...]:
    """A missing fourth number counts as 0, and a test version sorts below
    its final: 0.4.0rc1 < 0.4.0 < 2026.12.6 < 2026.12.6.1 < 2026.12.7."""
    padded = tuple(version) + (0,) * (4 - len(version))
    return padded + ((0, prerelease) if prerelease is not None else (1, 0))


def parse_version(text: str) -> Optional[tuple[int, ...]]:
    """«v0.5.0», «2026.12.6» or «2026.12.6.1» as its numbers; None if it
    isn't exactly that."""
    match = _VERSION.fullmatch((text or "").strip())
    if match is None or match.group(5) is not None:
        return None
    return _numbers(match)


def version_order(text: str) -> Optional[tuple[int, ...]]:
    """What sorts versions as they came out (`_order`); None for what isn't
    a version."""
    match = _VERSION.fullmatch((text or "").strip())
    if match is None:
        return None
    rc = match.group(5)
    return _order(_numbers(match), int(rc) if rc is not None else None)


def release_for_tag(tag: str) -> Optional[Release]:
    """The release a tag names, with where its page and its files are; None
    if the tag isn't a version, or is a prueba's (never offered).

    The files are always the same: what isn't published answers 404 when
    it's asked for (`noasset`, `nosums`)."""
    tag = (tag or "").strip()
    match = _VERSION.fullmatch(tag)
    if match is None or match.group(5) is not None:
        return None
    files = {name: f"{DOWNLOAD_URL}/{tag}/{name}" for name in (NORMAL, COMPAT, ARM, SUMS)}
    return Release(_numbers(match), tag, f"{RELEASES_URL}/tag/{tag}", files)


def is_newer(release: Optional[Release], current: str = __version__) -> bool:
    """Whether the release is ahead of this version, compared in full."""
    installed = version_order(current)
    return release is not None and installed is not None and release.order > installed


def is_current(release: Optional[Release], current: str = __version__) -> bool:
    """Whether this copy is that release: a test version or one ahead of
    the latest published is not «the latest version»."""
    return release is not None and version_order(current) == release.order


# -- which copy this is -------------------------------------------------------


def own_architecture() -> str:
    """What this copy is built for, «x86_64» or «aarch64», by its own Python
    and not by the system: under an emulator `uname` may say another's, and
    it is this copy that gets replaced."""
    built_for = getattr(sys.implementation, "_multiarch", "").partition("-")[0]
    return built_for or os.uname().machine


def asset_name(build: Optional[str] = None) -> Optional[str]:
    """The AppImage of the same kind as the one running; None on an
    architecture no release has one for.

    The packager leaves a trailing `-compat` in the compatible one's build
    mark; it is inside the package and doesn't depend on what the user named
    the file.
    """
    files = FILES.get(own_architecture())
    if files is None:
        return None
    build_mark = build_id() if build is None else build
    return COMPAT if COMPAT in files and build_mark.endswith("-compat") else files[0]


def is_trial(build: Optional[str] = None) -> bool:
    """Whether this copy is a trial build, handed to someone to try."""
    return (build_id() if build is None else build).endswith(TRIAL_MARK)


def can_replace_itself() -> bool:
    """Whether a release may have a file for this copy: a trial's has none,
    nor has an architecture nothing is published for."""
    return not is_trial() and asset_name() is not None


def normal_would_run(build: Optional[str] = None) -> bool:
    """Whether this is the compatible AppImage on a processor that runs the
    normal one: it carries an older Python and Qt for no reason there."""
    from .ui import guarda

    return asset_name(build) == COMPAT and guarda.has_x86_64_v2() is True


def own_appimage(environ: Optional[Mapping[str, str]] = None) -> Optional[pathlib.Path]:
    """The AppImage this code runs from, its real path; None from source.

    `$APPIMAGE` alone doesn't say it, as every child inherits it: in the
    terminal of an editor that is an AppImage, it is the editor's. This code
    has to be inside the folder its AppRun names (`SILUX_APPDIR`), and that
    folder be the one the runtime mounted along with `$APPIMAGE` (`APPDIR`):
    extracted and run from that same terminal, Silux has its own AppRun and
    still the editor's `$APPIMAGE`.
    """
    env = os.environ if environ is None else environ
    if not appimage_is_ours(env):
        return None
    appimage = pathlib.Path(os.path.realpath(env["APPIMAGE"]))
    return appimage if _is_appimage(appimage) else None


def appimage_is_ours(env: Mapping[str, str]) -> bool:
    """Whether `$APPIMAGE` is the one this code runs from, as `own_appimage`
    explains, wherever its file is now."""
    path, folder = env.get("APPIMAGE"), env.get("SILUX_APPDIR")
    if not path or not folder:
        return False
    root = pathlib.Path(os.path.realpath(folder))
    if not pathlib.Path(os.path.realpath(__file__)).is_relative_to(root):
        return False
    return not env.get("APPDIR") or os.path.realpath(env["APPDIR"]) == str(root)


def _is_appimage(path: pathlib.Path) -> bool:
    """Whether the file says it is one: an ELF with the mark of a type 2
    AppImage («AI» and a 2) in its header's padding, from byte 8, as the
    AppImage specification has it."""
    try:
        with open(path, "rb") as file:
            head = file.read(11)
    except OSError:
        return False
    return head[:4] == b"\x7fELF" and head[8:] == b"AI\x02"


def architecture_of(path: pathlib.Path) -> Optional[str]:
    """What an AppImage is for, by its header; None if it isn't one of ours."""
    if not _is_appimage(path):
        return None
    try:
        with open(path, "rb") as file:
            head = file.read(20)
    except OSError:
        return None
    return ELF_MACHINES.get(int.from_bytes(head[18:20], "little"))


def replaceable_path(environ: Optional[Mapping[str, str]] = None) -> Optional[pathlib.Path]:
    """The AppImage that can be replaced, or None if all that's left is to
    tell.

    None from source and when its folder isn't writable: the temporary file
    goes next to it, and `os.replace` needs to write to the folder, not the
    file. Its real path, not a link to it: replacing the link would leave
    the AppImage itself as it was.
    """
    appimage = own_appimage(environ)
    if (appimage is None or not can_replace_itself()
            or not os.access(appimage.parent, os.W_OK | os.X_OK)):
        return None
    return appimage


# -- the network --------------------------------------------------------------


def _https_only() -> type:
    """The redirect handler, built where the network is used: importing
    `urllib.request` here would load it into the window."""
    import urllib.request

    class HttpsOnly(urllib.request.HTTPRedirectHandler):
        """GitHub redirects assets to another domain; never to `http://`."""

        def redirect_request(self, req, fp, code, msg, headers, newurl):
            # An `UpdateError`, not a `URLError`: the latter is an `OSError`,
            # and the caller took it for a network outage and said «no
            # connection».
            if not newurl.lower().startswith("https://"):
                raise UpdateError("insecure", newurl)
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    return HttpsOnly


def _no_redirects() -> type:
    """A redirect handler that follows none: a report goes to one address,
    and a redirect would take the request, and who makes it, elsewhere."""
    import urllib.request

    class NoRedirects(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            raise UpdateError("badreply", f"{code} to {newurl}")

    return NoRedirects


# Where each family of distributions keeps the certificates it trusts:
# Debian, Ubuntu and Arch; Fedora and RHEL; openSUSE; and the rest. The
# OpenSSL inside the AppImage looks only where it was built to look, which
# not every family uses: with Ubuntu's, Fedora and Arch found none and
# couldn't verify GitHub.
CA_BUNDLES = (
    "/etc/ssl/certs/ca-certificates.crt",
    "/etc/pki/tls/certs/ca-bundle.crt",
    "/etc/ssl/ca-bundle.pem",
    "/etc/pki/tls/cacert.pem",
    "/etc/ssl/cert.pem",
)

_opener_built = None
# The same, following no redirect at all: what sends a report.
_opener_strict = None


def _opener(redirects: bool = True):
    """What opens the URLs: HTTPS only, verified against the system's
    certificates; with `redirects` False, following none. Built on first
    use, not on import: without the `ssl` module (a Python without OpenSSL)
    the error must be «no TLS», not a «no connection» that sends people to
    check their router."""
    global _opener_built, _opener_strict
    built = _opener_built if redirects else _opener_strict
    if built is None:
        import urllib.request
        try:
            import ssl
        except ImportError as error:
            raise UpdateError("notls", str(error)) from error
        # `create_default_context` already looks at `SSL_CERT_FILE` and the
        # bundled OpenSSL's defaults; the system's store, if any, is added.
        context = ssl.create_default_context()
        for path in CA_BUNDLES:
            if os.path.isfile(path):
                context.load_verify_locations(cafile=path)
                break
        built = urllib.request.build_opener(
            _https_only() if redirects else _no_redirects(),
            urllib.request.HTTPSHandler(context=context))
        if redirects:
            _opener_built = built
        else:
            _opener_strict = built
    return built


def user_agent() -> str:
    """Only the name and version: nothing about the machine or its user."""
    return f"silux/{__version__}"


def open_url(url: str, timeout: float) -> BinaryIO:
    """Open an HTTPS URL and return the reply, read in chunks."""
    import urllib.request

    if not url.lower().startswith("https://"):
        raise UpdateError("insecure", url)
    request = urllib.request.Request(url, headers={"User-Agent": user_agent(), "Accept": "*/*"})
    return _opener().open(request, timeout=timeout)


Opener = Callable[[str, float], BinaryIO]


def _failures() -> tuple[type, ...]:
    """What going to GitHub can raise. `http.client` only here, where the
    network is used: importing it on top would load it into the window."""
    import http.client

    return (OSError, ValueError, http.client.HTTPException)


# A network that isn't there or that turns the connection away.
OFFLINE_ERRNOS = frozenset((errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ENETDOWN,
                            errno.EHOSTDOWN, errno.ECONNREFUSED))
# The headers that say GitHub limits questions, and until when.
RATE_HEADERS = ("x-ratelimit-limit", "x-ratelimit-remaining", "x-ratelimit-reset", "retry-after")


def _network_error(error: BaseException, missing: Optional[str] = None) -> UpdateError:
    """Why going to GitHub failed, by the exception and never by its text:
    each reason has its own words (`render.update_reason`). `missing`: the
    code for a 404, when what was asked is a file that may not be published."""
    import http.client
    import socket
    import urllib.error

    detail = f"{type(error).__name__}: {error}"
    if isinstance(error, urllib.error.HTTPError):
        return _http_error(error, missing, detail)
    reason = error.reason if isinstance(error, urllib.error.URLError) else error
    try:
        import ssl
    except ImportError:
        ssl = None
    if isinstance(reason, socket.gaierror):
        return UpdateError("dns", detail)
    if ssl is not None and isinstance(reason, ssl.SSLError):
        # No certificates to check GitHub's against is a package to install
        # (ca-certificates in every family), not a network that is down.
        if isinstance(reason, ssl.SSLCertVerificationError) and \
                not any(os.path.isfile(path) for path in CA_BUNDLES):
            return UpdateError("nocerts", detail)
        return UpdateError("tls", detail)
    if isinstance(reason, TimeoutError):
        return UpdateError("timeout", detail)
    if isinstance(reason, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError,
                           http.client.IncompleteRead)):
        return UpdateError("cut", detail)
    if isinstance(reason, OSError) and reason.errno in OFFLINE_ERRNOS:
        return UpdateError("offline", detail)
    return UpdateError("connection", detail)


def _http_error(error, missing: Optional[str], detail: str) -> UpdateError:
    """What an HTTP error status means. GitHub says it limits questions with
    403 or 429, and when it opens again in its headers."""
    status = error.code
    headers = error.headers
    limits = {name: headers.get(name) for name in RATE_HEADERS} if headers is not None else {}
    shown = ", ".join(f"{name}={value}" for name, value in limits.items() if value is not None)
    detail = f"{detail} ({shown})" if shown else detail
    if status == 404 and missing:
        return UpdateError(missing, detail, status=status)
    if status in (403, 429) and (limits.get("x-ratelimit-remaining") == "0"
                                 or limits.get("retry-after") is not None):
        return UpdateError("ratelimit", detail, status=status,
                           reset_at=_reset_at(limits.get("x-ratelimit-reset"),
                                              limits.get("retry-after")))
    return UpdateError("http", detail, status=status)


# The longest wait a server's answer is believed. Not a number, or more, and
# a dialog's timer took it: «nan» broke it, and «1e308» never came back.
MAX_WAIT_S = 2 * 86400


def _reset_at(reset: Optional[str], retry_after: Optional[str]) -> Optional[float]:
    """When questions are taken again: `x-ratelimit-reset` is the moment, in
    seconds since the epoch; `Retry-After`, seconds from now (or a date,
    which isn't read). Within the next `MAX_WAIT_S`, and only a finite
    number."""
    now = time.time()
    for value, base, a_wait in ((reset, 0.0, False), (retry_after, now, True)):
        try:
            moment = base + float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(moment):
            # A wait from now is never in the past; a moment may be.
            return min(max(moment, now) if a_wait else moment, now + MAX_WAIT_S)
    return None


def _read_all(opener: Opener, url: str, limit: int, timeout: float = TIMEOUT_S,
              missing: Optional[str] = None) -> bytes:
    """The whole reply, or an error if it goes over the limit."""
    try:
        with opener(url, timeout) as response:
            data = response.read(limit + 1)
    except UpdateError:
        raise
    except _failures() as error:
        raise _network_error(error, missing) from error
    if len(data) > limit:
        raise UpdateError("toolarge", url)
    return data


def _open_download(opener: Opener, url: str) -> BinaryIO:
    try:
        return opener(url, DOWNLOAD_TIMEOUT_S)
    except UpdateError:
        raise
    except _failures() as error:
        raise _network_error(error, missing="noasset") from error


def check(opener: Opener = open_url, copy: Optional[str] = None) -> Optional[Release]:
    """The newest normal release; None if none is published. `copy`: which
    of its files the AppImage that asks is.

    GitHub sends `LATEST_URL` to that release's page, and the address it
    lands on says the tag: nothing of the page is read. It's the release
    GitHub marks as the latest, which leaves out drafts and prereleases, as
    Silux publishes them (each version a normal release, tagged on the
    commit that publishes it)."""
    try:
        with opener(LATEST_URL, TIMEOUT_S) as response:
            landed = response.geturl()
    except UpdateError:
        raise
    except _failures() as error:
        raise _network_error(error) from error
    release = _release_at(landed)
    # Every release has x86-64's files, and one may go without aarch64's:
    # its list of sums says which it has. Not asked for on an x86-64.
    if copy == ARM and is_newer(release):
        sums = _read_all(opener, release.assets[SUMS], MAX_SUMS_BYTES, missing="nosums")
        return replace(release, for_this_copy=copy in parse_sums(
            sums.decode("utf-8", errors="replace")))
    return release


def _release_at(url: str) -> Optional[Release]:
    """The release whose page `url` is; None at the list of releases, where
    GitHub sends when none is published."""
    from urllib.parse import unquote

    address = url.split("#", 1)[0].split("?", 1)[0].rstrip("/")
    if address == RELEASES_URL:
        return None
    page = f"{RELEASES_URL}/tag/"
    release = release_for_tag(unquote(address[len(page):])) if address.startswith(page) else None
    if release is None:
        raise UpdateError("badreply", url)
    return release


def parse_sums(text: str) -> dict[str, str]:
    """`sha256sum`'s lines: «hash  name» (with `*` if binary)."""
    sums = {}
    for line in text.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) == 2 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            sums[parts[1].lstrip("*").strip()] = parts[0].lower()
    return sums


def expected_hash(release: Release, name: str, opener: Opener = open_url) -> str:
    """The SHA-256 published for that asset. Without it nothing is downloaded."""
    if name not in release.assets:
        raise UpdateError("noasset", name)
    if SUMS not in release.assets:
        raise UpdateError("nosums", release.tag)
    data = _read_all(opener, release.assets[SUMS], MAX_SUMS_BYTES, missing="nosums")
    digest = parse_sums(data.decode("utf-8", errors="replace")).get(name)
    if digest is None:
        raise UpdateError("nosums", name)
    return digest


def install(release: Release, target: pathlib.Path, name: Optional[str] = None,
            opener: Opener = open_url,
            progress: Optional[Callable[[int], None]] = None) -> pathlib.Path:
    """Download the AppImage, check it and put it in place of `target`.

    The temporary file goes in the same folder so `os.replace` is a rename,
    not a copy: whoever opens the program at that instant finds the old one
    whole or the new one whole. If anything fails, the temporary file is
    removed and `target` is left as it was.
    """
    if not can_replace_itself():
        # Nobody asks for it without a `replaceable_path`; if someone did,
        # nothing is downloaded.
        raise UpdateError("noasset", "no release for this copy")
    name = name or asset_name()
    if name not in FILES[own_architecture()]:
        raise UpdateError("otherarch", name)
    expected = expected_hash(release, name, opener)
    descriptor, temp_path = tempfile.mkstemp(prefix=".silux-", suffix=".part",
                                            dir=str(target.parent))
    try:
        digest = hashlib.sha256()
        total = 0
        with os.fdopen(descriptor, "wb") as out, \
                _open_download(opener, release.assets[name]) as response:
            while True:
                try:
                    chunk = response.read(CHUNK)
                except _failures() as error:
                    raise _network_error(error) from error
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_APPIMAGE_BYTES:
                    raise UpdateError("toolarge", name)
                digest.update(chunk)
                out.write(chunk)
                if progress is not None:
                    progress(total)
            out.flush()
            os.fsync(out.fileno())
        if digest.hexdigest() != expected:
            raise UpdateError("badhash", name)
        # Whole and as published, and even so looked at before it takes this
        # one's place: one for another processor would leave nobody to say
        # that it doesn't open.
        if architecture_of(pathlib.Path(temp_path)) != own_architecture():
            raise UpdateError("otherarch", name)
        os.chmod(temp_path, 0o755)
        os.replace(temp_path, target)
    except BaseException as error:
        try:
            os.unlink(temp_path)
        except OSError:
            pass
        if isinstance(error, OSError):
            # Network failures already arrive as UpdateError: this is the disk.
            raise UpdateError("write", str(error)) from error
        raise
    # Make the rename reach the disk, not only the content.
    try:
        folder_fd = os.open(str(target.parent), os.O_RDONLY)
        try:
            os.fsync(folder_fd)
        finally:
            os.close(folder_fd)
    except OSError:
        pass
    return target


# A cold disk and an old processor take a few seconds; past this it isn't slow.
START_CHECK_S = 30


def why_not_starting(appimage: pathlib.Path) -> Optional[str]:
    """What stops the AppImage just put in place from starting here, in the
    system's words, or None when it starts.

    Asked for its version before this copy gives way to it: from then on
    nobody is left to say that it didn't. It doesn't open a window, so what
    only that needs isn't seen.
    """
    import subprocess

    from .system_env import system_environment
    try:
        run = subprocess.run([str(appimage), "--version"], env=system_environment(),
                             stdin=subprocess.DEVNULL, capture_output=True, text=True,
                             errors="replace", timeout=START_CHECK_S)
    except subprocess.TimeoutExpired:
        return f"--version: > {START_CHECK_S} s"
    except OSError as error:
        return error.strerror or str(error)
    if run.returncode == 0 and "silux " in run.stdout:
        return None
    said = [line.strip() for line in (run.stderr or run.stdout).splitlines() if line.strip()]
    # Without FUSE the first of its lines says what to do, and the last only
    # that a folder isn't there.
    return next((line for line in said if "fuse" in line.lower()),
                said[-1] if said else f"--version: {run.returncode}")


# -- in a child -----------------------------------------------------------------

# How long the child may take. A download times out per read, not in total.
CHECK_CHILD_S = 120
INSTALL_CHILD_S = 3600


def check_in_child() -> Optional[Release]:
    """`check`, in a Python of its own."""
    copy = asset_name() if own_appimage() is not None else None
    answer = _ask_child({"do": "check", "copy": copy}, CHECK_CHILD_S)
    release = answer.get("release")
    return _release_from(release) if release else None


def install_in_child(release: Release, target: pathlib.Path,
                     name: Optional[str] = None) -> pathlib.Path:
    """`install`, in a Python of its own."""
    answer = _ask_child({"do": "install", "release": asdict(release),
                         "target": str(target), "name": name}, INSTALL_CHILD_S)
    return pathlib.Path(answer["path"])


def _release_from(raw: dict) -> Release:
    return Release(version=tuple(raw["version"]), tag=raw["tag"], url=raw["url"],
                   assets=dict(raw.get("assets") or {}), prerelease=raw.get("prerelease"),
                   for_this_copy=raw.get("for_this_copy", True))


def _ask_child(question: dict, timeout_s: float) -> dict:
    from . import childrun

    outcome = childrun.run(__name__, json.dumps(question), timeout_s=timeout_s)
    answer = outcome.answer
    if answer is None:
        # The child that asks didn't answer: not the network, and said so.
        raise UpdateError("nochild", outcome.not_started or outcome.detail or "no answer")
    if "error" in answer:
        raise UpdateError(answer["error"], answer.get("detail", ""),
                          reset_at=answer.get("reset_at"), status=answer.get("status"))
    return answer


def _answer(question: dict) -> dict:
    try:
        if question.get("do") == "check":
            release = check(copy=question.get("copy"))
            return {"release": asdict(release) if release else None}
        if question.get("do") == "install":
            path = install(_release_from(question["release"]),
                           pathlib.Path(question["target"]), question.get("name"))
            return {"path": str(path)}
    except UpdateError as error:
        return {"error": error.code, "detail": str(error), "reset_at": error.reset_at,
                "status": error.status}
    raise ValueError(f"unknown question: {question!r}")


def main() -> None:
    from . import childrun

    childrun.answer_once(_answer)


if __name__ == "__main__":
    main()
