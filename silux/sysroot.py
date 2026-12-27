"""Read the system from another root: a dumped machine's.

With `SILUX_SYSROOT` pointing at a dump made by `tools/volcar_equipo.py`,
providers read `/sys`, `/proc` and `/etc` from there instead of from the
running machine. That is how a fix gets checked on an Intel and an AMD
without having both: their dumps are in `tests/fixtures/equipos/` and the
suite runs the Collector against each.

What doesn't come from a file (CPUID, DRM ioctls, OpenGL and Vulkan, free
disk space, IP addresses) is recorded at dump time and replayed through
`recorded`. A dump has to answer for its own processor even when the suite
runs on another; asking the real CPU would mix two machines.

Without the variable, `path` returns its argument and `recorded` just calls
the function.
"""

from __future__ import annotations

import dataclasses
import fnmatch
import json
import os
import pathlib
import re
from typing import Any, Callable, Optional, TypeVar

VARIABLE = "SILUX_SYSROOT"
# The recordings live in the dump itself, next to `sys/` and `proc/`.
RECORDING_FILE = "grabado.json"

# Not `/dev`: what is read there goes through ioctls, which are recorded.
# Of `/run`, only udev's database: the rest is sockets and runtime state.
# And what says a container (`silux.container`): a dump from inside one is
# one, and a test must not see the machine running it.
PREFIXES = ("/sys/", "/proc/", "/etc/", "/run/udev/data/",
            "/run/.containerenv", "/.dockerenv", "/run/.toolboxenv", "/run/.toolbxenv",
            "/.containersetupdone", "/run/.containersetupdone",
            "/run/systemd/container", "/run/host/container-manager")
# Read inside a mounted dump as the rest, but never copied into one nor taken
# from an annex (only `PREFIXES` are): the running kernel's module tables, a
# megabyte that says what that kernel knows. A dump has none and answers
# nothing, as a machine without them; a test can put them in its copy.
NOT_DUMPED = ("/lib/modules/",
               # The distribution's logo (`providers.system.logo_files`):
               # its artwork is a trademark, not a dump's to carry.
               "/usr/share/icons/", "/usr/share/pixmaps/",
               "/usr/local/share/icons/", "/usr/local/share/pixmaps/",
               # And a Raspberry Pi's, which its system brings
               # (`ui.brand.SYSTEM_LOGOS`).
               "/usr/share/raspberrypi-artwork/",
               # NixOS's, in its system profile.
               "/run/current-system/sw/share/icons/",
               "/run/current-system/sw/share/pixmaps/")

T = TypeVar("T")

# What goes through `recorded` while dumping.
_recording: Optional[dict[str, dict[str, Any]]] = None
_cache: dict[pathlib.Path, dict] = {}


def root() -> Optional[pathlib.Path]:
    value = os.environ.get(VARIABLE)
    return pathlib.Path(value) if value else None


def active() -> bool:
    return root() is not None


def path(location):
    """The path inside the active root, of the same type it was given.

    Idempotent: a path already inside the root comes back unchanged, since
    providers hand paths to each other without knowing whether they were
    translated.
    """
    base = root()
    if base is None:
        return location
    text = os.fspath(location)
    if text.startswith(str(base) + os.sep) or text == str(base):
        return location
    if not (text.startswith(PREFIXES + NOT_DUMPED) or text in ("/sys", "/proc", "/etc")):
        return location
    new_value = str(base) + text
    return pathlib.Path(new_value) if isinstance(location, pathlib.PurePath) else new_value


def unrooted(location) -> str:
    """The path as the system sees it, without the root prefix.

    For comparing with a system path in the code, showing it, or storing it
    in the model, which must never contain a dump folder.
    """
    base = root()
    text = os.fspath(location)
    if base is not None and text.startswith(str(base) + os.sep):
        return text[len(str(base)):]
    return text


def _recorded() -> dict:
    base = root()
    if base is None:
        return {}
    if base not in _cache:
        try:
            _cache[base] = json.loads((base / RECORDING_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _cache[base] = {}
    return _cache[base]


def did_record(space: str, key: Optional[Any] = None) -> bool:
    """Whether the active dump recorded anything under `space`, or, with
    `key`, that answer.

    For what started being recorded after the first dumps: without it, the
    caller falls back to how it worked before.
    """
    if key is None:
        return space in _recorded()
    return str(key) in _recorded().get(space, {})


def recorded_keys(space: str) -> list[str]:
    """The questions the active dump answered under `space`."""
    return list(_recorded().get(space, {}))


def recorded(space: str, key: Any, function: Callable[..., T], *args,
             kind: Optional[type] = None, **kwargs) -> Optional[T]:
    """Call `function`, or return what it answered when the machine was dumped.

    `space` and `key` name the question: `("cpuid", "0:7:0")`,
    `("amdgpu", "/dev/dri/renderD128")`. With a root active nothing is
    called, and an unrecorded question returns None, as a missing source
    does. `kind` rebuilds a dataclass from the recorded dict.
    """
    key = str(key)
    if active():
        raw = _recorded().get(space, {}).get(key)
        if raw is None:
            return None
        # Dumping a mounted dump records its answers, as with a real machine.
        if _recording is not None:
            _recording.setdefault(space, {})[key] = raw
        if kind is not None and dataclasses.is_dataclass(kind):
            return kind(**raw)
        if isinstance(raw, list):
            return tuple(raw)
        return raw
    value = function(*args, **kwargs)
    if _recording is not None:
        storable = dataclasses.asdict(value) if dataclasses.is_dataclass(value) else value
        _recording.setdefault(space, {})[key] = storable
    return value


# What the kernel calls a root it mounted itself, without an initramfs. No
# file has that name.
KERNEL_ROOT = "/dev/root"

# The characters /proc/mounts writes in octal (\040 for a space): Linux
# 6.18, fs/proc_namespace.c, mangle(): seq_escape(m, s, " \t\n\\#").
_MOUNT_ESCAPES = re.compile(r"\\(040|011|012|134|043)")


def unescape_mount(text: str) -> str:
    """A path or a source as /proc/mounts writes it, unescaped. In one pass:
    a backslash it wrote as \\134 followed by digits stays a backslash."""
    return _MOUNT_ESCAPES.sub(lambda found: chr(int(found.group(1), 8)), text)


def block_device(source: str, mountpoint: str) -> str:
    """The block device a mount's `source` names: dm-0 for a /dev/mapper
    name, and for /dev/root, the one whose number is that of what is mounted
    at `mountpoint`, as findmnt finds it."""
    real = recorded("realpath", source, os.path.realpath, source) or source
    if real == KERNEL_ROOT:
        found = recorded("mount_device", mountpoint, _numbered_device, mountpoint)
        if found:
            return found
    return os.path.basename(real)


def _numbered_device(mountpoint: str) -> Optional[str]:
    try:
        number = os.stat(mountpoint).st_dev
    except OSError:
        return None
    block = f"/sys/dev/block/{os.major(number)}:{os.minor(number)}"
    return os.path.basename(os.path.realpath(block)) if os.path.exists(block) else None


def uname() -> dict:
    """The kernel's uname, recorded with the dump; {} where it wasn't.

    `os.uname()` and not `platform.uname()`, whose `processor` runs
    `uname -p` in another process: in one report's annex the whole record
    went missing.
    """
    fields = ("system", "node", "release", "version", "machine")
    return recorded("plataforma", "uname", lambda: dict(zip(fields, os.uname()))) or {}


def start_recording() -> None:
    global _recording
    _recording = {}


def recorded_data() -> dict:
    global _recording
    result, _recording = _recording or {}, None
    return result


def recording(space: str) -> Optional[dict]:
    """What is being recorded under `space`, to add to as it is asked; None
    when nothing is being dumped. For answers that come one call at a time
    rather than from one function (`nvml_record`)."""
    if _recording is None:
        return None
    return _recording.setdefault(space, {})


def forget() -> None:
    """For tests that switch dumps within one process."""
    _cache.clear()
    _second_applied.clear()


# A dump's second reading: the files whose difference between two samples
# is a usage, a rate or a rest, read again an interval after the dump's copy.
# Only these, and only plain counters, are taken or written back.
SECOND_READING = "segunda_lectura"
COUNTER_FILES = (
    "/proc/stat", "/proc/net/dev", "/proc/self/net/dev", "/proc/diskstats",
    "/sys/devices/system/cpu/cpu*/cpuidle/state*/usage",
    "/sys/devices/system/cpu/cpu*/cpuidle/state*/time",
    "/sys/devices/system/cpu/cpu*/cpuidle/state*/above",
    "/sys/devices/system/cpu/cpu*/cpuidle/state*/below",
    "/sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq",
    "/sys/devices/system/cpu/cpufreq/policy*/scaling_cur_freq",
    "/sys/devices/*/net/*/statistics/*",
    "/sys/devices/*/block/*/stat",
    "/sys/devices/*/drm/card*/gt/gt*/rc6_residency_ms",
    "/sys/devices/*/drm/card*/power/rc6_residency_ms",
    "/sys/devices/*/drm/card*/gt/gt*/rps_act_freq_mhz",
    "/sys/devices/*/gpu_busy_percent",
    "/sys/devices/*/hwmon/hwmon*/*_input",
    "/sys/devices/*/hwmon/hwmon*/*_average",
    # RAPL's energy, where it's readable without permissions: with one
    # reading, a dump said the processor's counter stood still.
    "/sys/devices/virtual/powercap/*/energy_uj",
)
# What a counter file holds: printable ASCII, and not much of it.
_COUNTER_TEXT = re.compile(r"[\x20-\x7e\t\n]{0,65536}")
_second_applied: set[pathlib.Path] = set()


def is_counter_file(location: str) -> bool:
    return ".." not in location.split("/") and any(
        fnmatch.fnmatchcase(location, pattern) for pattern in COUNTER_FILES)


def is_counter_text(text: str) -> bool:
    return bool(_COUNTER_TEXT.fullmatch(text))


def read_once(location) -> bool:
    """Whether the active dump holds a single reading of this counter: one
    dumped before its second reading was taken. Such a counter stands still
    between two samples without having stood still on the machine, so its
    standing still says nothing. False without a dump, and for a counter the
    dump read twice, which stood still if it didn't change. Through links
    (`/sys/class/...`): the second reading is kept by the file's own path."""
    base = root()
    if base is None:
        return False
    inside = base.resolve()
    target = pathlib.Path(path(location)).resolve()
    if inside not in target.parents:
        return False
    text = "/" + target.relative_to(inside).as_posix()
    if not is_counter_file(text):
        return False
    readings = _recorded().get(SECOND_READING)
    return not (isinstance(readings, dict) and text in readings)


def apply_second_reading() -> None:
    """The active dump's second reading of its counters, written over its
    first: the Collector's second snapshot finds them as a machine would an
    interval later. Once per mount. Only counter files that are already
    there take it; the rest of what a dump says is left alone."""
    base = root()
    if base is None or base in _second_applied:
        return
    _second_applied.add(base)
    readings = _recorded().get(SECOND_READING)
    if not isinstance(readings, dict):
        return
    inside = base.resolve()
    for location, text in readings.items():
        if not (isinstance(location, str) and isinstance(text, str)
                and is_counter_file(location) and is_counter_text(text)):
            continue
        target = inside / location.lstrip("/")
        if target.is_symlink() or not target.is_file() or inside not in target.resolve().parents:
            continue
        target.write_text(text)
