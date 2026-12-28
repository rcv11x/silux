"""The raw data at the end of the full report: this machine's dump, as text.

The report says what Silux shows; the annex, what it read to show it. It is
the dump `tools/volcar_equipo.py` writes for the test suite (`volcado.py`),
through the same privacy pass, written as text someone can read before
sending it. `tools/importar_informe.py` turns it back into a dump folder, so
a report from someone else's machine becomes a test.

The block, folder by folder:

    silux-annex 1
    in /proc
    file cpuinfo
    | processor\t: 0
    link mounts -> self/mounts
    dir 1
    in /sys/devices/system/cpu/cpu0/cpufreq
    file scaling_cur_freq = 3400000
    in /sys/class/drm/card1-DP-1
    binary edid
    | 00000000  00 ff ff ff ff ff ff 00 1e 6d 7f 5b 00 00 00 00  |.........m.[....|

A content line is `| ` and the line as it is, or `|"` and the line as a JSON
string when it would not survive an editor (trailing blanks, control
characters). `file-no-eol` is a file without the final line break, and `dir`
an empty folder.
"""

from __future__ import annotations

import json
import os
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
from typing import Optional

from . import sysroot

MARK = "silux-annex"
VERSION = 1
FENCE = "```"
# How long the dump may take in its own process: here it takes two seconds.
TIMEOUT_S = 90
# What says what the rest is, first.
FIRST = ("manifiesto.json", "grabado.json")
# All a dump holds at its top: what Silux reads, its two files, and where the
# links of /etc lead on the machines dumped so far (`/usr/lib/os-release`,
# NixOS's `/.host-etc`).
TOP = frozenset({p.strip("/").split("/")[0] for p in sysroot.PREFIXES}
                | set(FIRST) | {"usr", ".host-etc"})
# The most an annex writes, each well above what a dump holds (December
# 2026, the largest: 5800 paths, 18 levels, 190 characters and 0.5 MB).
MAX_PATHS = 50_000
MAX_DEPTH = 40
MAX_PATH_CHARS = 1024
MAX_BYTES = 20_000_000
_PLAIN = re.compile(r"[^\x00-\x08\x0a-\x1f\x7f]*")
_FILES = ("file", "file-no-eol", "binary")
_HEADER = re.compile(re.escape(MARK) + r" \S+")


class AnnexError(ValueError):
    """A block this version cannot read, or a path it will not write."""


# -- writing ---------------------------------------------------------------------

def _plain(line: str) -> bool:
    """Survives as it is: no blank at the end, which an editor may trim, and
    no control character but the tab, which a terminal showing the report
    would run."""
    return bool(_PLAIN.fullmatch(line)) and line == line.rstrip(" \t")


def _content_line(line: str) -> str:
    return f"| {line}" if _plain(line) else "|" + json.dumps(line, ensure_ascii=False)


def _hexdump(data: bytes) -> list[str]:
    lines = []
    for offset in range(0, len(data), 16):
        chunk = data[offset:offset + 16]
        shown = "".join(chr(b) if 0x20 <= b < 0x7f else "." for b in chunk)
        lines.append(f"| {offset:08x}  {' '.join(f'{b:02x}' for b in chunk):<47}  |{shown}|")
    return lines


def _as_text(data: bytes) -> Optional[str]:
    if b"\x00" in data or b"\r" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def is_text(data: bytes) -> bool:
    """Whether it is written as it is, and not in hexadecimal."""
    return _as_text(data) is not None


def _checked(name: str) -> str:
    if not name or not _plain(name) or "\t" in name or " -> " in name:
        raise AnnexError(f"a name the annex cannot write: {name!r}")
    return name


def _entry(path: pathlib.Path) -> list[str]:
    name = _checked(path.name)
    if path.is_symlink():
        return [f"link {name} -> {_checked(os.readlink(path))}"]
    if path.is_dir():
        return [f"dir {name}"] if not any(path.iterdir()) else []
    data = path.read_bytes()
    text = _as_text(data)
    if text is None:
        return [f"binary {name}"] + _hexdump(data)
    body, eol = (text[:-1], True) if text.endswith("\n") else (text, False)
    lines = body.split("\n") if text else []
    if eol and len(lines) == 1 and lines[0] and _plain(lines[0]) and " = " not in name:
        return [f"file {name} = {lines[0]}"]
    return [f"{'file' if eol else 'file-no-eol'} {name}"] + [_content_line(l) for l in lines]


def to_text(folder: pathlib.Path) -> str:
    """A dump folder as the annex block, without the fences."""
    folder = pathlib.Path(folder)

    def order(path: pathlib.Path) -> tuple:
        relative = path.relative_to(folder)
        return (relative.parent.as_posix() != "." or relative.name not in FIRST,
                relative.parent.as_posix(), relative.name)

    lines = [f"{MARK} {VERSION}"]
    current = None
    for path in sorted(folder.rglob("*"), key=order):
        entry = _entry(path)
        if not entry:
            continue
        # The root is «.»; a folder named with a dot in front, NixOS's
        # `/.host-etc`, keeps it.
        relative = path.parent.relative_to(folder).as_posix()
        parent = "/" if relative == "." else "/" + relative
        if parent != current:
            lines.append(f"in {_checked(parent)}")
            current = parent
        lines += entry
    return "\n".join(lines) + "\n"


# -- reading ---------------------------------------------------------------------

def _parts(current: Optional[str], name: str) -> list[str]:
    """An entry's path in the dump, part by part, refusing what would leave
    the folder, what a dump doesn't hold at its top, and anything of git's."""
    if current is None:
        raise AnnexError(f"{name!r} before any «in»")
    if "\x00" in current or "\x00" in name:
        raise AnnexError(f"a name with a NUL in it: {current}/{name}".replace("\x00", "\\0"))
    parts = [p for p in current.split("/")[1:] if p] + [name]
    if not current.startswith("/") or any(p in ("..", ".", "") or "/" in p for p in parts):
        raise AnnexError(f"a path outside the dump: {current}/{name}")
    if parts[0] not in TOP:
        raise AnnexError(f"not what a dump holds: /{parts[0]}")
    # A `.git/config` runs a command of its own (`core.fsmonitor`) when any
    # git runs inside the dump, and a `.gitignore` hides files from review.
    if any(p.startswith(".git") for p in parts):
        raise AnnexError(f"git's, not a dump's: {current}/{name}")
    return parts


def _inside(folder: pathlib.Path, current: Optional[str], name: str) -> pathlib.Path:
    """Where an entry goes in `folder` (`_parts`)."""
    return folder.joinpath(*_parts(current, name))


def _link(rest: str) -> tuple[str, str]:
    """The name and the target of a `link` entry: relative, and without a NUL."""
    name, sep, target = rest.partition(" -> ")
    if not sep or target.startswith("/") or "\x00" in target:
        raise AnnexError(f"a link the annex does not write: {rest!r}".replace("\x00", "\\0"))
    return name, target


def _within_limits(text: str) -> None:
    """Refuse, before anything is written, an annex past what a dump holds:
    a report reaches the importer from anyone, and its folders and files go
    to /tmp, which is memory."""
    paths: set[tuple[str, ...]] = set()
    size = 0
    for kind, rest, content, current in _entries(text):
        if kind == "link":
            name, target = _link(rest)
            if len(target) > MAX_PATH_CHARS:
                raise AnnexError(f"a link target past {MAX_PATH_CHARS} characters")
        elif kind in _FILES:
            name, data = _file(kind, rest, content)
            size += len(data)
            if size > MAX_BYTES:
                raise AnnexError(f"past {MAX_BYTES // 1_000_000} MB of files")
        else:
            name = rest
        parts = tuple(_parts(current, name))
        if len(parts) > MAX_DEPTH:
            raise AnnexError(f"a path past {MAX_DEPTH} levels")
        if len("/".join(parts)) + 1 > MAX_PATH_CHARS:
            raise AnnexError(f"a path past {MAX_PATH_CHARS} characters")
        # Every folder on the way is made too, and counts.
        paths.update(parts[:end] for end in range(1, len(parts) + 1))
        if len(paths) > MAX_PATHS:
            raise AnnexError(f"past {MAX_PATHS} paths")


def _unhex(lines: list[str], name: str) -> bytes:
    data = bytearray()
    for line in lines:
        offset, _sp, rest = line[2:].partition("  ")
        try:
            if int(offset, 16) != len(data):
                raise ValueError
            data += bytes.fromhex(rest.split("  |", 1)[0])
        except ValueError:
            raise AnnexError(f"a broken hex dump in {name}") from None
    return bytes(data)


def _line_of(content: str, name: str) -> str:
    if content == "|":
        return ""                     # «| » with its blank trimmed
    if content.startswith("| "):
        return content[2:]
    if content.startswith('|"'):
        try:
            return json.loads(content[1:])
        except json.JSONDecodeError:
            raise AnnexError(f"a broken line in {name}") from None
    raise AnnexError(f"a line that belongs to no file, in {name}")


def _entries(text: str):
    """(kind, rest of the header, content lines, folder it is in)."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines or not lines[0].startswith(MARK + " "):
        raise AnnexError("no annex here")
    version = lines[0][len(MARK) + 1:].strip()
    if version != str(VERSION):
        raise AnnexError(f"an annex of version {version}; this one reads {VERSION}")
    current = None
    i = 1
    while i < len(lines):
        header = lines[i]
        i += 1
        content = []
        while i < len(lines) and lines[i].startswith("|"):
            content.append(lines[i])
            i += 1
        kind, _sp, rest = header.partition(" ")
        if kind == "in":
            current = rest
            continue
        yield kind, rest, content, current


def _file(kind: str, rest: str, content: list[str]) -> tuple[str, bytes]:
    """The name and the bytes of a `file`, `file-no-eol` or `binary` entry."""
    if kind == "binary":
        return rest, _unhex(content, rest)
    name, sep, value = rest.partition(" = ")
    if sep and kind == "file" and not content:
        return name, (value + "\n").encode("utf-8")
    body = "\n".join(_line_of(c, rest) for c in content) + ("\n" if kind == "file" else "")
    return rest, body.encode("utf-8")


def _no_link_on_the_way(folder: pathlib.Path, path: pathlib.Path) -> None:
    """Refuse a path that goes through a link already made: a folder made
    there would be wherever that link leads, before anything checks it."""
    on_the_way = folder
    for part in path.relative_to(folder).parts[:-1]:
        on_the_way = on_the_way / part
        if on_the_way.is_symlink():
            raise AnnexError(f"a path through a link: {path.relative_to(folder)}")


def _is_inside(real: str, path: str) -> bool:
    return os.path.commonpath([real, path]) == real


def leaving_links(folder: pathlib.Path) -> list[str]:
    """The links in `folder` that, followed, lead out of it.

    Each link is followed as the kernel would, through the others: one that
    looks inside by its own text can lead out through another, and a link
    made later changes where the earlier ones lead.
    """
    real = os.path.realpath(folder)
    leaving = []
    for top, dirs, files in os.walk(folder):
        for name in dirs + files:
            path = os.path.join(top, name)
            if os.path.islink(path) and not _is_inside(real, os.path.realpath(path)):
                leaving.append(os.path.relpath(path, folder))
    return sorted(leaving)


def to_folder(text: str, folder: pathlib.Path) -> None:
    """Writes the dump an annex block describes into `folder`, which must not
    exist. Links go last, no folder is made through one, and none may lead
    out of the folder: one that does leaves no link behind."""
    folder = pathlib.Path(folder)
    _within_limits(text)
    folder.mkdir(parents=True)
    links = []
    for kind, rest, content, current in _entries(text):
        if kind == "link":
            name, target = _link(rest)
            links.append((_inside(folder, current, name), target))
        elif kind == "dir":
            _inside(folder, current, rest).mkdir(parents=True, exist_ok=True)
        elif kind in _FILES:
            name, data = _file(kind, rest, content)
            path = _inside(folder, current, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        else:
            raise AnnexError(f"an entry this version does not know: {kind!r}")
    real = folder.resolve()
    made = []
    try:
        for path, target in links:
            _no_link_on_the_way(folder, path)
            path.parent.mkdir(parents=True, exist_ok=True)
            where = pathlib.Path(os.path.normpath(path.parent.resolve() / target))
            if where != real and real not in where.parents:
                raise AnnexError(f"a link that leaves the dump: {path.name} -> {target}")
            os.symlink(target, path)
            made.append(path)
        # Only now: each link made can change where an earlier one leads.
        leaving = leaving_links(folder)
        if leaving:
            raise AnnexError(f"a link that leaves the dump through another: {leaving[0]}")
    except BaseException:
        for path in made:
            path.unlink()
        raise


def find(report: str) -> str:
    """The annex block of a report, without its fences."""
    lines = report.split("\n")
    for start, line in enumerate(lines):
        if _HEADER.fullmatch(line) and start and lines[start - 1].startswith(FENCE):
            break
    else:
        raise AnnexError("this report has no annex")
    end = start
    while end < len(lines) and not lines[end].startswith(FENCE):
        end += 1
    return "\n".join(lines[start:end]) + "\n"


def size_of(block: str) -> tuple[int, int]:
    """How many files the block holds, and how many bytes they were."""
    files = size = 0
    for kind, rest, content, _current in _entries(block):
        if kind in _FILES:
            files += 1
            size += len(_file(kind, rest, content)[1])
    return files, size


# -- this machine ------------------------------------------------------------------

# This machine's annex is made in another process: the dump learns what the
# Collector reads by patching `open` for the whole process, and the window's
# sampler keeps reading meanwhile.

def command() -> list[str]:
    from . import pychild

    return pychild.command("silux.annex")


def child_environment() -> dict[str, str]:
    """Silux's own Python, finding the package wherever it runs from."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([root] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    return env


REFUSED = "silux-annex-refused "


def outcome(returncode: Optional[int], stdout: str, stderr: str) -> tuple[Optional[str], Optional[str]]:
    """The block the child wrote, or why there is none, in words."""
    if returncode == 0 and stdout.startswith(MARK + " "):
        return stdout, None
    reason = stderr.strip().splitlines()
    if reason and reason[-1].startswith(REFUSED):
        from . import render
        try:
            said = json.loads(reason[-1][len(REFUSED):])
            return None, render.annex_refusal(said["campos"], said.get("archivos") or {})
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
    return None, covered_reason(reason[-1]) if reason else f"exit code {returncode}"


def covered_reason(text: str) -> str:
    """What a program said of why there is no annex, as a report can carry
    it: without the person's folder, a mount they chose or the machine's
    name. With the disk full or read-only, Python lists every folder it
    tried to write in, and the last is where Silux was opened from; a
    command that takes too long is quoted whole, with where Python is."""
    from . import privacidad

    host: Optional[str] = socket.gethostname()
    if privacidad.is_common_host_name(host, privacidad.machine_words()):
        host = None
    return privacidad.program_text(text, host, _mounts_someone_chose())


# Where the system mounts its own, under names that are nobody's: some of
# them on Fedora Atomic, on NixOS or in a container only.
_SYSTEM_FOLDERS = ("/proc/", "/sys/", "/dev/", "/run/", "/tmp/", "/etc/", "/sysroot/",
                   "/var/lib/", "/var/tmp/", "/nix/")
# Fedora Atomic's /home. What is mounted inside is someone's, as in /home.
_ATOMIC_HOME = "/var/home"
# The same home by its deployment's path, under a folder of the system's.
_DEPLOYED_HOME = re.compile(r"(?:/sysroot)?/ostree/deploy/[^/]+/var/home/.")


def _mounts_someone_chose() -> dict[str, str]:
    """Each mount point of this machine that may name someone, to what goes
    in its place: with no snapshot here to number them by, all by the one of
    a folder no longer mounted. The person's own folder goes as «~»."""
    from . import privacidad

    try:
        table = pathlib.Path("/proc/mounts").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    chosen = {}
    for line in table.splitlines():
        fields = line.split()
        point = sysroot.unescape_mount(fields[1]) if len(fields) > 1 else "/"
        if point.startswith("/run/media/") or _DEPLOYED_HOME.match(point) or not (
                privacidad.is_system_mount(point) or point == _ATOMIC_HOME
                or point in privacidad.person_homes()
                or (point + "/").startswith(_SYSTEM_FOLDERS)):
            chosen[point] = "/media/…"
    return chosen


def _in_the_manifest(block: str, key: str) -> list[dict]:
    for kind, rest, content, current in _entries(block):
        if current == "/" and kind == "file" and rest == "manifiesto.json":
            try:
                return list(json.loads(_file(kind, rest, content)[1]).get(key) or ())
            except (ValueError, AttributeError):
                return []
    return []


def removed(block: str) -> list[dict]:
    """What the dumper took away because it could not cover it, from the
    block's manifest: [{"ruta": …, "dato": kind}]."""
    return _in_the_manifest(block, "quitados")


def cut(block: str) -> list[dict]:
    """What the dumper didn't take whole for its size, from the block's
    manifest: [{"ruta": …, "van": bytes}]."""
    return _in_the_manifest(block, "recortados")


def of_this_machine() -> tuple[Optional[str], Optional[str]]:
    """This machine's annex block, or why not."""
    try:
        done = subprocess.run(command(), capture_output=True, text=True, timeout=TIMEOUT_S,
                              env=child_environment(), check=False)
    except subprocess.TimeoutExpired:
        return None, f"took more than {TIMEOUT_S} s"
    except OSError as error:
        return None, covered_reason(str(error))
    return outcome(done.returncode, done.stdout, done.stderr)


def summary_of(block: str) -> str:
    """«1660 archivos, 153.4 KB»."""
    from . import render
    from .i18n import _

    files, size = size_of(block)
    return _("report.annex.summary").format(files=files, size=render.size(size))


def too_large_to_send(report: str, block: Optional[str]) -> Optional[int]:
    """What `report` would weigh with its annex, if the server takes less;
    None if it fits. Each of the processor's threads adds some 5 kB: from
    about a hundred and forty on, a server's doesn't."""
    from .report_send import MAX_BYTES

    if block is None:
        return None
    weight = len(report.encode("utf-8")) + len(section(block, None).encode("utf-8")) + 1
    return weight if weight > MAX_BYTES else None


def why_too_large(weight: int) -> str:
    """Why the raw data don't go, for the report itself (`section`)."""
    from . import render
    from .i18n import _
    from .report_send import MAX_BYTES

    return _("report.annex.toolarge").format(size=render.size(weight), most=render.size(MAX_BYTES))


def section(block: Optional[str], reason: Optional[str], preview: bool = False,
            too_large: Optional[int] = None) -> str:
    """The report's last section. The preview says what the file will carry
    without the block itself: two hundred kilobytes nobody reads there; and,
    with `too_large` (`too_large_to_send`), that only the file will."""
    from .i18n import _

    head = "\n## " + _("report.annex.title") + "\n\n"
    if block is None and reason is None:
        return head + _("report.annex.preparing") + "\n"
    if block is None:
        return head + _("report.annex.failed").format(reason=reason) + "\n"
    from . import render

    summary = summary_of(block)
    intro = "\n\n".join(filter(None, (_("report.annex.intro"), render.annex_removed(removed(block)),
                                      render.annex_cut(cut(block)))))
    if preview and too_large is not None:
        return (head + intro + "\n\n" + summary + ". "
                + _("report.annex.onlysaved").format(reason=why_too_large(too_large)) + "\n")
    if preview:
        return head + intro + "\n\n" + summary + ". " + _("report.annex.onsave") + ".\n"
    return (head + intro + "\n\n<details>\n<summary>" + summary
            + "</summary>\n\n" + FENCE + "text\n" + block + FENCE + "\n\n</details>\n")


def main() -> int:
    from . import volcado

    with tempfile.TemporaryDirectory(prefix="silux-anexo-") as tmp:
        try:
            block = to_text(volcado.dump("equipo", pathlib.Path(tmp)))
        except volcado.Refusal as refusal:
            # For the window to say it in words, in the user's language.
            print(REFUSED + json.dumps({"campos": refusal.fields, "archivos": refusal.files}),
                  file=sys.stderr)
            return 1
        except (SystemExit, AnnexError, OSError) as error:
            print(str(error).strip().replace("\n", " "), file=sys.stderr)
            return 1
    sys.stdout.write(block)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
