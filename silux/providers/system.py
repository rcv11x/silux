"""Operating system, kernel, memory and activity.

Two providers because the data differ in kind: the distribution and kernel
don't change while Silux runs, while memory and process counts change every
second, and rereading /etc/os-release each sample would be wasted work.
"""

from __future__ import annotations

import dataclasses
import glob
import os
import re
import subprocess
import time
from typing import Iterable, Optional

from .. import container, kernel, kernel_log, privacidad, sysroot, system_deps
from ..i18n import _
from ..kernel_log import VARYING as _VARYING
from ..model import Boot, DeviceKind, Memory, Need, Sensor, SensorKind, Swap, System, Vulnerability
from ..system_env import system_environment
from .base import Draft, Provider, on_its_own, read_int, read_text
from .sysfs_cpu import cpu_vendor_id

OS_RELEASE = "/etc/os-release"

# The package that carries each desktop's version, as XDG_CURRENT_DESKTOP
# names the desktop (`desktop`).
DESKTOP_PACKAGES = {
    # openSUSE names Plasma's with its generation.
    "KDE": ("plasma-workspace", "plasma6-workspace", "plasma5-workspace"),
    "GNOME": ("gnome-shell",), "XFCE": ("xfce4-session",),
    "Cinnamon": ("cinnamon",), "MATE": ("mate-session-manager",),
    "LXQt": ("lxqt-session",), "Budgie": ("budgie-desktop",),
    # Compositors that are the whole desktop, under the same package name in
    # every family.
    "Hyprland": ("hyprland",), "sway": ("sway",), "niri": ("niri",),
}
GNOME_VERSION = "/usr/share/gnome/gnome-version.xml"
PACMAN_LOCAL = "/var/lib/pacman/local"
DPKG_STATUS = "/var/lib/dpkg/status"
FLATPAK_APPS = ("/var/lib/flatpak/app",)
SNAPS = "/var/lib/snapd/snaps"
# Where RPM keeps its database: Fedora, and openSUSE since it moved it.
RPM_DATABASES = ("/var/lib/rpm", "/usr/lib/sysimage/rpm")
LSM = "/sys/kernel/security/lsm"
SELINUX_ENFORCE = "/sys/fs/selinux/enforce"

# The taint bits a module can set (P, F, C, O, E, K, X, T, N): those whose
# culprit /sys/module/<name>/taint can name.
MODULE_TAINT_BITS = sum(1 << bit for bit in (0, 1, 10, 12, 13, 15, 16, 17, 18))

MEMINFO = "/proc/meminfo"

_OS_LINE = re.compile(r'^([A-Za-z_][A-Za-z0-9_]*)=(.*)$')
_MEM_FIELDS = {
    "MemTotal": "total_bytes",
    "MemAvailable": "available_bytes",
    "MemFree": "free_bytes",
    "Buffers": "buffers_bytes",
    "Cached": "cached_bytes",
    "Shmem": "shared_bytes",
    "SReclaimable": "reclaimable_bytes",
    "SwapTotal": "swap_total_bytes",
    "SwapFree": "swap_free_bytes",
}


def _unquote(value: str) -> str:
    """Strip an os-release value's quotes.

    The format is a shell fragment, so quotes may be double or single.
    """
    value = value.strip()
    for quote in ('"', "'"):
        if len(value) >= 2 and value[0] == quote and value[-1] == quote:
            value = value[1:-1]
            break
    # Inside double quotes the shell allows a few escaped characters.
    return re.sub(r"\\([\\$`\"'])", r"\1", value)


def _os_release() -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        with open(sysroot.path(OS_RELEASE), encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line.startswith("#"):
                    continue
                if match := _OS_LINE.match(line):
                    values[match.group(1)] = _unquote(match.group(2))
    except OSError:
        pass
    return values


# Where a system keeps its application icons, by the icon theme
# specification (freedesktop.org, 0.13): the «hicolor» theme every theme
# falls back to, its scalable folder first and then the largest sizes; then
# its last lookup (LookupFallbackIcon), the icons' base folders themselves,
# where CachyOS puts its logo, and the old pixmaps folder. NixOS has no
# /usr/share: its system profile holds them. Only these: inside a mounted
# dump they answer from it (`sysroot.NOT_DUMPED`), never from the machine
# running the tests.
_SHARES = ("/usr/share", "/usr/local/share", "/run/current-system/sw/share")
ICON_FOLDERS = tuple(
    f"{base}/icons/hicolor/{size}/apps"
    for base in _SHARES
    # «symbolic» last: where the specification puts the «-symbolic» ones.
    for size in ("scalable", "512x512", "256x256", "192x192", "128x128", "96x96", "64x64",
                 "48x48", "symbolic")
) + tuple(f"{base}/icons" for base in _SHARES) + tuple(f"{base}/pixmaps" for base in _SHARES)
ICON_VARIANTS = ("", "-dark", "-light", "-symbolic")
ICON_FORMATS = (".svg", ".png")
# The icon of a system whose os-release names none, by its ID: Debian's is in
# `debconf`, which every Debian has (/usr/share/pixmaps/debian-logo.png,
# Debian 13). By the ID and not by the file being there: `debconf` puts it in
# its derivatives too, which aren't Debian.
LOGO_BY_ID = {"debian": "debian-logo"}


def logo_files(name: Optional[str]) -> tuple[str, ...]:
    """The files of os-release's LOGO= icon: for each variant the first one
    found, the largest; none when the system doesn't have it. A name with a
    path or anything but a plain icon name is not looked for."""
    if not name or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", name):
        return ()
    found = []
    for variant in ICON_VARIANTS:
        for folder in ICON_FOLDERS:
            hit = next((f"{folder}/{name}{variant}{ext}" for ext in ICON_FORMATS
                        if os.path.isfile(sysroot.path(f"{folder}/{name}{variant}{ext}"))), None)
            if hit:
                found.append(hit)
                break
    return tuple(found)


# Sessions that start whatever the system or the user has as default, and name
# no desktop: Debian's LightDM has one, `lightdm-xsession.desktop`, «Default
# Xsession», `Exec=default` (lightdm 1.32.0-6).
_NO_DESKTOP = re.compile(r"(?:.+-)?xsession|default|custom|failsafe", re.IGNORECASE)


def desktop(environment: dict) -> Optional[str]:
    """The desktop: XDG's variable, and else what the display manager set.
    Without logind (runit, sysvinit) the first is often missing."""
    for key in ("XDG_CURRENT_DESKTOP", "DESKTOP_SESSION", "GDMSESSION"):
        if value := (environment.get(key) or "").strip():
            if key == "XDG_CURRENT_DESKTOP":
                return _xdg_desktop(value)
            # A display manager may give the session file's path.
            name = os.path.basename(value)
            if not _NO_DESKTOP.fullmatch(name):
                return name
    return None


def _xdg_desktop(value: str) -> str:
    """The desktop in XDG's variable: «ubuntu:GNOME» is GNOME, «X-Cinnamon»
    Cinnamon.

    The variable is a list, most specific first, and a name not registered
    with freedesktop.org starts with «X-». Distributions put their own tag
    first in lower case (ubuntu, pop, zorin), which is no desktop, while a
    desktop's name has capitals: «Budgie:GNOME» is Budgie.
    """
    names = [re.sub(r"^X-", "", part.strip()) for part in value.split(":") if part.strip()]
    if not names:
        return value
    return next((name for name in names if not name.islower()), names[0])


def session_type(environment: dict) -> Optional[str]:
    """x11 or wayland: XDG's variable, and else the display this runs on.

    «tty» with a display is the console's session the graphical one was
    started from (startx, some display managers): the display says it.
    """
    value = (environment.get("XDG_SESSION_TYPE") or "").strip()
    if value and value != "tty":
        return value
    if environment.get("WAYLAND_DISPLAY"):
        return "wayland"
    if environment.get("DISPLAY"):
        return "x11"
    return value or None


class SystemIdentity(Provider):
    """What doesn't change: distribution, kernel, desktop, machine name."""

    name = "system-identity"
    provides = "system"
    static = True

    def collect(self, draft: Draft) -> None:
        release = _os_release()
        uname = sysroot.uname()
        environment = sysroot.recorded("plataforma", "entorno", lambda: {
            key: os.environ.get(key)
            for key in ("XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "SHELL",
                        "DESKTOP_SESSION", "GDMSESSION", "WAYLAND_DISPLAY", "DISPLAY",
                        "LANG")}) or {}

        draft.capabilities.add("system")
        desktop_name = desktop(environment)
        software = sysroot.recorded("plataforma", "software",
                                    installed_software, desktop_name) or {}
        control = sysroot.recorded("plataforma", "control_de_acceso", access_control)
        draft.system = System(
            distribution=release.get("PRETTY_NAME") or release.get("NAME"),
            distribution_id=release.get("ID"),
            distribution_like=tuple(release.get("ID_LIKE", "").split()),
            version_id=release.get("VERSION_ID"),
            variant=release.get("VARIANT"),
            logo=release.get("LOGO") or None,
            logo_files=logo_files(release.get("LOGO") or LOGO_BY_ID.get(release.get("ID") or "")),

            kernel=" ".join(p for p in (uname.get("system"), uname.get("release")) if p) or None,
            kernel_build=on_its_own(draft, "system.kernel_build", self._kernel_build),
            architecture=uname.get("machine"),

            hostname=read_text("/proc/sys/kernel/hostname") or uname.get("node"),
            init=on_its_own(draft, "system.init", self._init_system),
            container=container.kind(),
            desktop=desktop_name,
            session_type=session_type(environment),
            shell=os.path.basename(environment.get("SHELL") or "") or None,
            desktop_version=software.get("desktop_version"),
            packages=tuple((str(m), int(n)) for m, n in software.get("packages") or ()),
            access_control=(str(control[0]), control[1]) if control else None,
            timezone=sysroot.recorded("plataforma", "zona_horaria", timezone),
            locale=environment.get("LANG") or None,
        )
        running = kernel.version(uname.get("release") or "")
        if running is not None and running < kernel.MINIMUM:
            # What appeared after the minimum is explained value by value;
            # below it, something could be missing without anything saying why.
            draft.note("system.kernel", Need.KERNEL, _("kernel.belowminimum").format(
                tuyo=f"{running[0]}.{running[1]}",
                minimo=f"{kernel.MINIMUM[0]}.{kernel.MINIMUM[1]}"),
                _("kernel.belowminimum.why"), key="kernel.belowminimum",
                title=_("kernel.belowminimum.title").format(
                    minimo=f"{kernel.MINIMUM[0]}.{kernel.MINIMUM[1]}"))

    @staticmethod
    def _kernel_build() -> Optional[str]:
        """The date and compiler the kernel was built with.

        What matters starts at «#», the build number, followed by the date.
        The compiler is in the last parenthesised group before it, and may
        be gcc or clang.
        """
        raw = read_text("/proc/version")
        if not raw:
            return None
        hash_mark = re.search(r"(#\d+.*)$", raw)
        if not hash_mark:
            return None
        build = hash_mark.group(1).strip()
        head = raw[:hash_mark.start()]
        # Who built it. Parentheses can't be trusted, since «gcc (Gentoo 14.3.0
        # p2) 14.3.0» and «gcc-13 (Ubuntu 13.2.0) 13.2.0» nest them: find the
        # name and take the last version after it.
        if compiler := re.search(r"\b(gcc|clang)\b", head, re.IGNORECASE):
            up_to_comma = head[compiler.end():].split(",")[0]
            if versions := re.findall(r"\d+\.\d+(?:\.\d+)?", up_to_comma):
                return f"{build} · {compiler.group(1).lower()} {versions[-1]}"
        return build

    @staticmethod
    def _init_system() -> Optional[str]:
        return init_system()


def _pacman() -> tuple[int, dict[str, str]]:
    """Installed packages and each one's version, from pacman's database:
    one folder per package, «plasma-workspace-6.8.3-1»."""
    count, versions = 0, {}
    for entry in os.listdir(PACMAN_LOCAL):
        name, _sep, release = entry.rpartition("-")
        name, _sep, version = name.rpartition("-")
        if name and release:
            count += 1
            versions[name] = version.partition(":")[2] or version
    return count, versions


def _dpkg() -> tuple[int, dict[str, str]]:
    """Installed packages and versions from dpkg's status file, without
    epoch or Debian revision: «4:5.27.5-2» is 5.27.5."""
    count, versions = 0, {}
    with open(DPKG_STATUS, encoding="utf-8", errors="replace") as handle:
        for block in handle.read().split("\n\n"):
            fields = dict(line.split(": ", 1) for line in block.splitlines()
                          if ": " in line and not line.startswith(" "))
            if fields.get("Status", "").endswith(" installed") and "Package" in fields:
                count += 1
                version = fields.get("Version", "").rpartition(":")[2]
                versions[fields["Package"]] = version.split("-")[0].split("+")[0]
    return count, versions


def _rpm() -> tuple[int, dict[str, str]]:
    """Installed packages and versions, asked of rpm itself: its database is
    SQLite (Berkeley DB before), and the AppImage carries no sqlite3. dnf and
    zypper keep theirs in it. Only where the database has something: Debian
    can carry the rpm tool with none."""
    if not any(os.path.isdir(folder) and os.listdir(folder) for folder in RPM_DATABASES):
        return 0, {}
    program = system_deps.program_path("rpm")
    if program is None:
        return 0, {}
    done = subprocess.run(
        [program, "-qa", "--queryformat", "%{NAME}\t%{VERSION}\n"],
        capture_output=True, text=True, timeout=20,
        env=dict(system_environment(), LC_ALL="C"))
    if done.returncode != 0:
        return 0, {}
    count, versions = 0, {}
    for line in done.stdout.splitlines():
        name, _tab, version = line.partition("\t")
        if name and version:
            count += 1
            versions[name] = version
    return count, versions


def installed_software(desktop_name: Optional[str]) -> dict:
    """Packages per manager and the desktop's version, from each manager's
    own database; rpm's, through rpm. Asked once, at start."""
    counts, versions = [], {}
    for manager, read in (("pacman", _pacman), ("dpkg", _dpkg), ("rpm", _rpm)):
        try:
            count, found = read()
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
        if count:
            counts.append((manager, count))
            versions.update(found)
    apps = set()
    for folder in (*FLATPAK_APPS, os.path.expanduser("~/.local/share/flatpak/app")):
        try:
            apps.update(os.listdir(folder))
        except OSError:
            pass
    if apps:
        counts.append(("flatpak", len(apps)))
    try:
        snaps = {name.partition("_")[0] for name in os.listdir(SNAPS) if name.endswith(".snap")}
    except OSError:
        snaps = set()
    if snaps:
        counts.append(("snap", len(snaps)))
    version = next((versions[p] for p in DESKTOP_PACKAGES.get(desktop_name or "", ())
                    if versions.get(p)), None)
    if version is None and desktop_name == "GNOME":
        version = _gnome_version()
    return {"packages": [list(c) for c in counts], "desktop_version": version}


def _gnome_version() -> Optional[str]:
    try:
        text = open(GNOME_VERSION, encoding="utf-8").read()
    except OSError:
        return None
    parts = [re.search(rf"<{tag}>(\d+)</{tag}>", text) for tag in ("platform", "minor", "micro")]
    return ".".join(m.group(1) for m in parts if m) or None


def access_control() -> Optional[list]:
    """The mandatory access control module the kernel runs, from its list
    of active security modules, and SELinux's mode."""
    try:
        active = open(LSM, encoding="ascii").read().strip().split(",")
    except OSError:
        return None
    if "selinux" in active:
        try:
            mode = "enforcing" if open(SELINUX_ENFORCE).read().strip() == "1" else "permissive"
        except OSError:
            mode = None
        return ["selinux", mode]
    for name in ("apparmor", "smack", "tomoyo"):
        if name in active:
            return [name, None]
    return ["", None]


def timezone() -> Optional[str]:
    """«Europe/Madrid», from the link /etc/localtime is."""
    try:
        target = os.readlink("/etc/localtime")
    except OSError:
        return None
    _before, found, zone = target.partition("zoneinfo/")
    return zone if found and zone else None


def init_system() -> Optional[str]:
    """What runs as PID 1: «systemd», «runit», «openrc»…"""
    try:
        name = os.path.basename(os.readlink(sysroot.path("/proc/1/exe")))
    except OSError:
        name = read_text("/proc/1/comm")
    # OpenRC runs under sysvinit's `init`, which would read «Init: init».
    # Its runlevels live in /etc, which sysroot translates and a dump
    # carries (/run is neither, so a test would read this machine's).
    if name == "init" and os.path.isdir(sysroot.path("/etc/runlevels")):
        return "openrc"
    if name == "openrc-init":
        return "openrc"
    return name


VULNERABILITIES = "/sys/devices/system/cpu/vulnerabilities"
EFIVARS = "/sys/firmware/efi/efivars"
# The id boot loaders publish their variables under (systemd's Boot Loader
# Interface). Only these four are read; the rest carry the partition's UUID
# and a system id, which are nobody's business.
LOADER_GUID = "4a67b082-0a4c-41cf-b6c7-440b29bb8c4f"


def state_of(status: str) -> str:
    """The kernel's verdict on a vulnerability, as one of four words."""
    if status.startswith("Not affected"):
        return "unaffected"
    if status.startswith("Vulnerable"):
        return "vulnerable"
    if "Mitigation" in status:
        return "mitigated"
    return "unknown"


def _efi_variable(name: str) -> Optional[str]:
    """A boot loader variable's text: four bytes of attributes, then
    UTF-16."""
    try:
        with open(sysroot.path(f"{EFIVARS}/{name}-{LOADER_GUID}"), "rb") as handle:
            raw = handle.read(4096)
    except OSError:
        return None
    return raw[4:].decode("utf-16-le", "replace").strip("\x00 ") or None


# The firmware's FPDT table: when it launched the loader and when the loader
# left boot services, in ns since power-on. systemd reads firmware and loader
# times here when the boot manager publishes none; no permissions needed.
FPDT = "/sys/firmware/acpi/fpdt/boot"

# What systemd knows about the boot, in µs since the kernel started, over
# D-Bus, without permissions and with any boot loader.
SYSTEMD_PROPERTIES = ("InitRDTimestampMonotonic", "UserspaceTimestampMonotonic",
                          "FinishTimestampMonotonic")


def _parse_systemctl(out: str) -> Optional[dict[str, int]]:
    values = {}
    for line in out.splitlines():
        key, _sep, value = line.partition("=")
        if key in SYSTEMD_PROPERTIES and value.strip().isdigit():
            values[key] = int(value)
    return values or None


def _systemd_times() -> Optional[dict[str, int]]:
    try:
        done = subprocess.run(
            ["systemctl", "show", *(f"--property={p}" for p in SYSTEMD_PROPERTIES)],
            capture_output=True, text=True, timeout=3,
            env=dict(system_environment(), LC_ALL="C"))
    except (OSError, subprocess.SubprocessError):
        return None
    return _parse_systemctl(done.stdout) if done.returncode == 0 else None


class SystemSecurity(Provider):
    """What doesn't change during the session: mitigations and boot."""

    name = "system-security"
    provides = "system.vulnerabilities"
    static = True

    def collect(self, draft: Draft) -> None:
        draft.system = dataclasses.replace(
            draft.system, vulnerabilities=self._vulnerabilities(), boot=self._boot())

    @staticmethod
    def _vulnerabilities() -> tuple[Vulnerability, ...]:
        out = []
        for path in sorted(glob.glob(os.path.join(sysroot.path(VULNERABILITIES), "*"))):
            status = read_text(sysroot.unrooted(path))
            if status:
                out.append(Vulnerability(name=os.path.basename(path), status=status,
                                            state=state_of(status)))
        return tuple(out)

    @staticmethod
    def _boot() -> Boot:
        def seconds(name: str) -> Optional[float]:
            value = _efi_variable(name)
            return int(value) / 1e6 if value and value.isdigit() else None

        to_loader = seconds("LoaderTimeInitUSec")
        to_kernel = seconds("LoaderTimeExecUSec")
        if to_loader is None or to_kernel is None:
            launched = read_int(f"{FPDT}/bootloader_launch_ns")
            exited = read_int(f"{FPDT}/exitbootservice_end_ns")
            if launched and exited:
                to_loader, to_kernel = launched / 1e9, exited / 1e9
        loader = (round(to_kernel - to_loader, 1)
                    if to_loader is not None and to_kernel is not None
                    and to_kernel >= to_loader else None)
        if loader is None:
            to_loader = None

        systemd = sysroot.recorded("systemd", "arranque", _systemd_times) or {}
        initrd = systemd.get("InitRDTimestampMonotonic", 0)
        userspace = systemd.get("UserspaceTimestampMonotonic", 0)
        finish = systemd.get("FinishTimestampMonotonic", 0)

        def span(start: int, end: int) -> Optional[float]:
            return round((end - start) / 1e6, 1) if end > start else None

        # systemd-boot names entries with the machine-id, or with the token
        # in /etc/kernel/entry-token: hidden when read, like the disks' UUIDs.
        token = privacidad.custom_entry_token(str(sysroot.root() or ""))
        entry = _efi_variable("LoaderEntrySelected")
        return Boot(
            loader=_efi_variable("LoaderInfo"),
            entry=privacidad.hide_boot_identifiers(entry, token) if entry else None,
            firmware_s=round(to_loader, 1) if to_loader is not None else None,
            loader_s=loader,
            # Without an initrd, the kernel stage runs up to systemd.
            kernel_s=span(0, initrd or userspace) if userspace else None,
            initrd_s=span(initrd, userspace) if initrd else None,
            userspace_s=span(userspace, finish) if userspace and finish else None,
            cmdline=privacidad.hide_cmdline_identifiers(read_text("/proc/cmdline") or "", token))


def read_swaps() -> tuple[Swap, ...]:
    """Each swap space in `/proc/swaps`, with zram's own details."""
    raw = read_text("/proc/swaps") or ""
    out = []
    for line in raw.splitlines()[1:]:
        campos = line.split()
        if len(campos) < 5:
            continue
        try:
            size, used, priority = int(campos[2]) * 1024, int(campos[3]) * 1024, int(campos[4])
        except ValueError:
            continue
        name = os.path.basename(campos[0])
        partition = None
        if campos[1] == "partition" and campos[0].startswith("/dev/"):
            from . import storage
            partition = storage.below_device_mapper(name) or name
        swap = Swap(device=campos[0], kind=campos[1], size_bytes=size, used_bytes=used,
                    priority=priority, partition=partition)
        if name.startswith("zram"):
            algorithms = read_text(f"/sys/block/{name}/comp_algorithm") or ""
            chosen = next((a.strip("[]") for a in algorithms.split() if a.startswith("[")), None)
            status = (read_text(f"/sys/block/{name}/mm_stat") or "").split()
            try:
                original, compressed = int(status[0]), int(status[1])
            except (ValueError, IndexError):
                original = compressed = None
            swap = dataclasses.replace(swap, zram=True, algorithm=chosen,
                                       original_bytes=original, compressed_bytes=compressed)
        out.append(swap)
    return tuple(out)


class SystemState(Provider):
    """What changes: memory, uptime, processes and file descriptors."""

    name = "system-state"
    provides = "system.memory"

    def available(self) -> bool:
        return os.path.exists(sysroot.path(MEMINFO))

    def unavailable_reason(self):
        if self.available():
            return None
        return ("system.memory", Need.PLATFORM,
                _("prov.sys.nomeminfo"), "", "",
                _("prov.missing.detail").format(ruta="/proc/meminfo"))

    def collect(self, draft: Draft) -> None:
        uptime = self._uptime()
        draft.system = dataclasses.replace(
            draft.system,
            memory=self.memory(),
            uptime_seconds=uptime,
            boot_time=self._boot_time(uptime),
            processes=self._processes(),
            swaps=read_swaps(),
            threads=self._threads(),
            open_files=self._open_files(),
            # Can change during the session: loading a module may taint it.
            tainted=(mask := read_int("/proc/sys/kernel/tainted")),
            tainting_modules=self._tainting_modules(mask),
        )
        draft.sensors.extend(self._sensors(draft.system))

    # -- internals ----------------------------------------------------------

    def _tainting_modules(self, mask: Optional[int]) -> tuple[tuple[str, str], ...]:
        """Which loaded modules tainted the kernel, and how.

        Reread only when the mask or the number of loaded modules changes,
        and skipped when no set bit is one a module can set.
        """
        if not mask or not mask & MODULE_TAINT_BITS:
            return ()
        try:
            loaded = len(os.listdir(sysroot.path("/sys/module")))
        except OSError:
            return ()
        key = (mask, loaded)
        if getattr(self, "_taint_key", None) != key:
            found = []
            for path in sorted(glob.glob(os.path.join(sysroot.path("/sys/module"), "*", "taint"))):
                if letters := read_text(sysroot.unrooted(path)):
                    found.append((os.path.basename(os.path.dirname(path)), letters))
            self._taint_key, self._taint_modules = key, tuple(found)
        return self._taint_modules

    @staticmethod
    def _processes() -> int:
        """How many processes there are, through `recorded`: a dump doesn't
        copy all of `/proc`, and counting its folders gave «Processes: 1»."""
        count = sysroot.recorded(
            "plataforma", "procesos", lambda: len(glob.glob("/proc/[0-9]*")))
        if count is None:                      # a dump older than this recording
            count = len(glob.glob(sysroot.path("/proc/[0-9]*")))
        return int(count)

    @staticmethod
    def memory() -> Memory:
        values: dict[str, int] = {}
        try:
            with open(sysroot.path(MEMINFO), encoding="ascii") as handle:
                for line in handle:
                    key, _sep, rest = line.partition(":")
                    field = _MEM_FIELDS.get(key)
                    if field is None:
                        continue
                    # /proc/meminfo is in kibibytes, with rare exceptions.
                    values[field] = int(rest.split()[0]) * 1024
                    if len(values) == len(_MEM_FIELDS):
                        break
        except (OSError, ValueError, IndexError):
            return Memory()
        return Memory(**values)

    @staticmethod
    def _uptime() -> float:
        raw = read_text("/proc/uptime")
        try:
            return float(raw.split()[0]) if raw else 0.0
        except (ValueError, IndexError):
            return 0.0

    @staticmethod
    def _boot_time(uptime: float) -> Optional[str]:
        if uptime <= 0:
            return None
        # Year-month-day, like the firmware date (`render.bios_date`): «06/08»
        # reads two ways, this only one.
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() - uptime))

    @staticmethod
    def _threads() -> int:
        """The fourth field of /proc/loadavg counts scheduler entities, which
        are threads: far cheaper than walking /proc/*/task."""
        raw = read_text("/proc/loadavg")
        try:
            return int(raw.split()[3].split("/")[1]) if raw else 0
        except (ValueError, IndexError):
            return 0

    @staticmethod
    def _open_files() -> int:
        raw = read_text("/proc/sys/fs/file-nr")
        try:
            return int(raw.split()[0]) if raw else 0
        except (ValueError, IndexError):
            return 0

    @staticmethod
    def _sensors(system: System) -> list[Sensor]:
        """Memory use is a value worth tracking too."""
        memory = system.memory
        if not memory.total_bytes:
            return []
        sensors = [Sensor(
            key="memory/ram", chip="meminfo", device=_("sensor.mem"),
            device_key="memory",
            device_kind=DeviceKind.MEMORY,
            label=_("sensor.mem.ram"), kind=SensorKind.USAGE,
            value=memory.used_percent, order=0, high=90.0,
        )]
        if memory.swap_total_bytes:
            sensors.append(Sensor(
                key="memory/swap", chip="meminfo", device=_("sensor.mem"),
            device_key="memory",
                device_kind=DeviceKind.MEMORY,
                label=_("sensor.mem.swap"), kind=SensorKind.USAGE,
                value=memory.swap_used_percent, order=1, high=80.0,
            ))
        return sensors


def failed_units() -> Optional[list[str]]:
    """The failed systemd units, by name; None without systemd."""
    try:
        done = subprocess.run(
            ["systemctl", "--failed", "--plain", "--no-legend", "--no-pager"],
            capture_output=True, text=True, timeout=3,
            env=dict(system_environment(), LC_ALL="C"))
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    return [line.split()[0] for line in done.stdout.splitlines() if line.split()]


# What systemd says of how a unit failed: a word of its own («exit-code»,
# «timeout»; systemd.exec(5), $SERVICE_RESULT) and the number the program left.
# systemd 263's words (src/core: service, socket, mount, swap, automount,
# path, timer and scope, their `…_result_table`).
_UNIT_RESULTS = frozenset((
    "success", "resources", "protocol", "timeout", "exit-code", "signal", "core-dump", "watchdog",
    "start-limit-hit", "oom-kill", "exec-condition", "unmounted", "trigger-limit-hit",
    "service-start-limit-hit", "unit-start-limit-hit", "mount-start-limit-hit"))


def unit_results(units: Iterable[str]) -> Optional[list[list]]:
    """How each of these units failed, in their order: systemd's word and the
    program's exit number, each None where it has none (a mount runs no
    program). For the dump, which says it without the units' names; None when
    it can't be asked."""
    try:
        done = subprocess.run(
            ["systemctl", "show", "--no-pager", "--property=Result,ExecMainStatus",
             "--", *units],
            capture_output=True, text=True, timeout=3,
            env=dict(system_environment(), LC_ALL="C"))
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    found = []
    for block in done.stdout.strip().split("\n\n"):
        said = dict(line.partition("=")[::2] for line in block.splitlines())
        found.append([said.get("Result"), said.get("ExecMainStatus")])
    return checked_unit_results(found)


def checked_unit_results(found) -> list[list]:
    """Only systemd's words and exit numbers: whatever else is there, None."""
    clean = []
    for pair in found if isinstance(found, (list, tuple)) else ():
        word, status = pair if isinstance(pair, (list, tuple)) and len(pair) == 2 else (None, None)
        status = str(status)
        clean.append([
            word if isinstance(word, str) and word in _UNIT_RESULTS else None,
            int(status) if status.isascii() and status.isdigit() and len(status) <= 3 else None])
    return clean


def kernel_error_lines() -> Optional[list[str]]:
    """The kernel's messages of priority error or worse since boot, as the
    journal keeps them; None when journalctl can't be asked. A user who
    can't read the system journal gets none and no error: whether they can
    is `system_journal_readable`."""
    try:
        done = subprocess.run(
            ["journalctl", "--dmesg", "--boot", "--priority=err", "--output=cat",
             "--no-pager", "--quiet"],
            capture_output=True, text=True, timeout=5,
            env=dict(system_environment(), LC_ALL="C"))
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    return [line for line in done.stdout.splitlines() if line.strip()]


# Where journald keeps the system's journal: on disk, or in memory only.
JOURNAL_GLOBS = ("/var/log/journal/*/system.journal", "/run/log/journal/*/system.journal")


def system_journal_readable() -> Optional[bool]:
    """Whether this user can open the system's journal, which journald
    grants to `adm`, `systemd-journal` and `wheel` by ACL (that `os.access`
    honours); None when there's none to open."""
    journals = [path for pattern in JOURNAL_GLOBS for path in glob.glob(pattern)]
    if not journals:
        return None
    return any(os.access(path, os.R_OK) for path in journals)


# The lines of a kernel dump (a WARN or an oops) after its message: a
# continuation, which journalctl keeps indented, the modules loaded, the
# machine, the registers and the call trace. They are that fault's detail,
# and counted each as an error they made one warning dozens of «kinds».
_DUMP_LINE = re.compile(
    r"^(\s|Modules linked in:|CPU: \d+ |Tainted: |Hardware name: |Workqueue: |"
    r"RIP: |Code: |RSP: |R[A-Z0-9]{1,2}: |[CDEFG]S: |CR2: |PKRU: |Call Trace:|"
    r"---\[ end trace|-+\[ cut here \]-+)")


def is_dump_line(line: str) -> bool:
    """Whether it is a kernel dump's (`_DUMP_LINE`), and no error of its own."""
    return bool(_DUMP_LINE.match(line))


def group_errors(lines) -> tuple[tuple[str, int], ...]:
    """The same fault repeated is one line with how many times: grouped by
    the message without its numbers, each kept as it first came, its
    control characters written as codes (`kernel_log.written`). A kernel
    dump's lines are left out (`_DUMP_LINE`)."""
    groups: dict[str, list] = {}
    for line in lines:
        if is_dump_line(line):
            continue
        line = kernel_log.written(line)
        key = _VARYING.sub("#", line)
        if key in groups:
            groups[key][1] += 1
        else:
            groups[key] = [line, 1]
    return tuple((text, times) for text, times in groups.values())


class SystemHealth(Provider):
    """Failed services and the kernel's errors since boot. Asking systemd
    and the journal costs two processes, so at most every half minute."""

    name = "system-health"
    provides = "system.health"
    EVERY_S = 30.0

    def __init__(self) -> None:
        super().__init__()
        self._read_at: Optional[float] = None
        self._found: tuple = (None, None, None)
        # It doesn't change: read the first time, and the file is long.
        self._cpu_vendor_id: Optional[str] = None

    def collect(self, draft: Draft) -> None:
        now = time.monotonic()
        if self._read_at is None:
            self._cpu_vendor_id = cpu_vendor_id()
        if self._read_at is None or now - self._read_at >= self.EVERY_S:
            self._read_at = now
            units = sysroot.recorded("systemd", "fallidos", failed_units)
            if units and sysroot.recording("systemd") is not None:
                # Only for a dump: why they failed isn't shown yet.
                sysroot.recorded("systemd", "resultados", unit_results, units)
            lines = sysroot.recorded("kernel", "errores", kernel_error_lines)
            # A dump from before this question answers None: as it read then.
            readable = sysroot.recorded("kernel", "diario_legible", system_journal_readable)
            if readable is False:
                lines = None
            self._found = (tuple(units) if units is not None else None,
                           group_errors(lines) if lines is not None else None, readable)
        draft.system = dataclasses.replace(
            draft.system, failed_units=self._found[0], kernel_errors=self._found[1],
            kernel_journal_readable=self._found[2], cpu_vendor_id=self._cpu_vendor_id)
