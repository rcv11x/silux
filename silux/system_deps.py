"""What Silux uses from the system and does not carry inside.

Data files, libraries and programs, each with the package that brings it in
each family of distributions, and what does not come out without it. The
package names were asked to each distribution's own package manager (Debian
13, Ubuntu 24.04, Fedora 45 and Arch), on 21 November 2026; docs/dependencias.md
is this same table in words, and tests/test_system_deps.py keeps them equal.

Nothing that reads the hardware needs any of these: it reads /sys, /proc,
/dev and the CPU itself, from Python. What they add are names (pci.ids,
pnp.ids), what a driver only tells through its library (NVML, Vulkan,
OpenGL, OpenCL, VA-API), asking for permissions (pkexec and the system's
Python) and a few conveniences.

A library is looked up in the dynamic loader's cache, not loaded: loading
Vulkan or NVML to see whether they are there would keep them in memory
(rule 8).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from typing import Optional

from . import sysroot
from .system_env import system_environment

FAMILIES = ("debian", "ubuntu", "fedora", "arch", "gentoo")
FAMILY_NAMES = {"debian": "Debian", "ubuntu": "Ubuntu", "fedora": "Fedora", "arch": "Arch",
                "gentoo": "Gentoo"}

LD_CACHE = "/etc/ld.so.cache"
LIBRARY_DIRS = ("/usr/lib", "/usr/lib64", "/lib", "/lib64", "/usr/lib/x86_64-linux-gnu",
                "/usr/lib/aarch64-linux-gnu", "/usr/lib/i386-linux-gnu")
# Where a program may be although a user's PATH does not say so: Debian's
# leaves out /usr/sbin, where modinfo and sensors-detect are.
PROGRAM_DIRS = ("/usr/sbin", "/sbin", "/usr/bin", "/bin", "/usr/local/sbin", "/usr/local/bin")


@dataclass(frozen=True)
class Dependency:
    key: str
    kind: str                         # "data", "library" or "program"
    names: tuple[str, ...]            # paths, sonames or program names
    packages: dict                    # family -> package, None where none brings it
    note: Optional[str] = None        # i18n key of the Diagnostics note, if it gets one


DEPENDENCIES = (
    Dependency("pci.ids", "data",
               ("/usr/share/hwdata/pci.ids", "/usr/share/misc/pci.ids", "/usr/share/pci.ids",
                "/var/lib/pciutils/pci.ids"),
               {"debian": "pci.ids", "ubuntu": "hwdata", "fedora": "hwdata", "arch": "hwdata",
                "gentoo": "sys-apps/hwdata"},
               "deps.pciids"),
    # Debian 13 ships it in its own package and Debian 12 inside hwdata;
    # hwdata brings it on both.
    Dependency("pnp.ids", "data",
               ("/usr/share/hwdata/pnp.ids", "/usr/share/misc/pnp.ids", "/usr/share/pnp.ids"),
               {"debian": "hwdata", "ubuntu": "hwdata", "fedora": "hwdata", "arch": "hwdata",
                "gentoo": "sys-apps/hwdata"},
               "deps.pnpids"),
    Dependency("usb.ids", "data",
               ("/usr/share/hwdata/usb.ids", "/usr/share/misc/usb.ids", "/usr/share/usb.ids",
                "/var/lib/usbutils/usb.ids"),
               {"debian": "usb.ids", "ubuntu": "hwdata", "fedora": "hwdata", "arch": "hwdata",
                "gentoo": "sys-apps/hwdata"},
               "deps.usbids"),
    Dependency("nvml", "library", ("libnvidia-ml.so.1",),
               # Ubuntu's carries the driver's version: libnvidia-compute-595.
               {"debian": "libnvidia-ml1", "ubuntu": "libnvidia-compute-{nvidia}",
                "fedora": "xorg-x11-drv-nvidia-cuda-libs", "arch": "nvidia-utils",
                "gentoo": "x11-drivers/nvidia-drivers"},
               "deps.nvml"),
    Dependency("vulkan", "library", ("libvulkan.so.1",),
               {"debian": "libvulkan1", "ubuntu": "libvulkan1", "fedora": "vulkan-loader",
                "arch": "vulkan-icd-loader",
                "gentoo": "media-libs/vulkan-loader"}),
    Dependency("egl", "library", ("libEGL.so.1",),
               {"debian": "libegl1", "ubuntu": "libegl1", "fedora": "libglvnd-egl",
                "arch": "libglvnd",
                "gentoo": "media-libs/libglvnd"}),
    Dependency("opengl", "library", ("libGL.so.1",),
               {"debian": "libgl1", "ubuntu": "libgl1", "fedora": "libglvnd-glx",
                "arch": "libglvnd",
                "gentoo": "media-libs/libglvnd"}),
    Dependency("opencl", "library", ("libOpenCL.so.1",),
               {"debian": "ocl-icd-libopencl1", "ubuntu": "ocl-icd-libopencl1",
                "fedora": "ocl-icd", "arch": "ocl-icd",
                "gentoo": "dev-libs/opencl-icd-loader"}),
    Dependency("vaapi", "library", ("libva.so.2", "libva-drm.so.2"),
               {"debian": "libva2 libva-drm2", "ubuntu": "libva2 libva-drm2",
                "fedora": "libva", "arch": "libva",
                "gentoo": "media-libs/libva"}),
    Dependency("pkexec", "program", ("pkexec",),
               {"debian": "pkexec", "ubuntu": "pkexec", "fedora": "polkit", "arch": "polkit",
                "gentoo": "sys-auth/polkit"},
               "deps.pkexec"),
    Dependency("python3", "program", ("python3",),
               {"debian": "python3", "ubuntu": "python3", "fedora": "python3", "arch": "python",
                "gentoo": "dev-lang/python"},
               "deps.python3"),
    Dependency("systemctl", "program", ("systemctl", "journalctl"),
               {"debian": "systemd", "ubuntu": "systemd", "fedora": "systemd", "arch": "systemd",
                "gentoo": "sys-apps/systemd"},
               "deps.systemctl"),
    Dependency("kmod", "program", ("modinfo", "modprobe"),
               {"debian": "kmod", "ubuntu": "kmod", "fedora": "kmod", "arch": "kmod",
                "gentoo": "sys-apps/kmod"},
               "deps.kmod"),
    Dependency("xdg-open", "program", ("xdg-open",),
               {"debian": "xdg-utils", "ubuntu": "xdg-utils", "fedora": "xdg-utils",
                "arch": "xdg-utils",
                "gentoo": "x11-misc/xdg-utils"},
               "deps.xdgopen"),
    # Only where RPM is the system's manager (Fedora, openSUSE), to count its
    # packages: there it always is.
    Dependency("rpm", "program", ("rpm",),
               {"debian": "rpm", "ubuntu": "rpm", "fedora": "rpm", "arch": "rpm-tools",
                "gentoo": "app-arch/rpm"}),
    Dependency("gio", "program", ("gio",),
               {"debian": "libglib2.0-bin", "ubuntu": "libglib2.0-bin", "fedora": "glib2",
                "arch": "glib2",
                "gentoo": "dev-libs/glib"}),
    Dependency("update-desktop-database", "program", ("update-desktop-database",),
               {"debian": "desktop-file-utils", "ubuntu": "desktop-file-utils",
                "fedora": "desktop-file-utils", "arch": "desktop-file-utils",
                "gentoo": "dev-util/desktop-file-utils"}),
    Dependency("gtk-update-icon-cache", "program", ("gtk-update-icon-cache",),
               {"debian": "gtk-update-icon-cache", "ubuntu": "gtk-update-icon-cache",
                "fedora": "gtk-update-icon-cache", "arch": "gtk-update-icon-cache",
                "gentoo": "dev-util/gtk-update-icon-cache"}),
    # Ubuntu 24.04 has Plasma 5 and no KF6: no package brings it there.
    Dependency("kbuildsycoca6", "program", ("kbuildsycoca6",),
               {"debian": "libkf6service-bin", "ubuntu": None,
                "fedora": "kf6-kservice", "arch": "kservice",
                "gentoo": "kde-frameworks/kservice"}),
    Dependency("dbus-send", "program", ("dbus-send",),
               {"debian": "dbus-bin", "ubuntu": "dbus-bin", "fedora": "dbus-tools",
                "arch": "dbus",
                "gentoo": "sys-apps/dbus"}),
    Dependency("ca-certificates", "data",
               ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt",
                "/etc/ssl/ca-bundle.pem", "/etc/pki/tls/cacert.pem", "/etc/ssl/cert.pem"),
               {"debian": "ca-certificates", "ubuntu": "ca-certificates",
                "fedora": "ca-certificates", "arch": "ca-certificates",
                "gentoo": "app-misc/ca-certificates"}),
    Dependency("lm-sensors", "program", ("sensors-detect",),
               {"debian": "lm-sensors", "ubuntu": "lm-sensors", "fedora": "lm_sensors",
                "arch": "lm_sensors",
                "gentoo": "sys-apps/lm-sensors"}),
    # GNOME's screen lock during the processor test: its session manager
    # wants unsigned integers over D-Bus, which PySide6 can't send.
    Dependency("gnome-session-inhibit", "program", ("gnome-session-inhibit",),
               {"debian": "gnome-session-bin", "ubuntu": "gnome-session-bin",
                "fedora": "gnome-session", "arch": "gnome-session",
                "gentoo": "gnome-base/gnome-session"}),
)

BY_KEY = {dep.key: dep for dep in DEPENDENCIES}

# The graphics libraries go in one note: four notes for one missing
# graphical environment would bury the rest.
GRAPHICS_LIBRARIES = ("vulkan", "egl", "opengl", "opencl", "vaapi")


# What Qt and its X11 and Wayland plugins load from the system, by soname,
# and the package with it in each family: (Debian, Ubuntu, Fedora, Arch).
# From each distribution's own list of what every package holds, on 22
# December 2026: `Contents-amd64` of Debian 13 and Ubuntu 24.04, `dnf
# repoquery --whatprovides` on Fedora 45, and Arch's `.files` databases.
# Gentoo's weren't looked up, but for the two already in the table above.
# Only for saying why the window can't open: with a window, they are there.
QT_LIBRARIES = {
    "libX11.so.6": ("libx11-6", "libx11-6", "libX11", "libx11"),
    "libX11-xcb.so.1": ("libx11-xcb1", "libx11-xcb1", "libX11-xcb", "libx11"),
    "libdbus-1.so.3": ("libdbus-1-3", "libdbus-1-3", "dbus-libs", "dbus"),
    "libfontconfig.so.1": ("libfontconfig1", "libfontconfig1", "fontconfig", "fontconfig"),
    "libfreetype.so.6": ("libfreetype6", "libfreetype6", "freetype", "freetype2"),
    "libglib-2.0.so.0": ("libglib2.0-0t64", "libglib2.0-0t64", "glib2", "glib2"),
    "libgthread-2.0.so.0": ("libglib2.0-0t64", "libglib2.0-0t64", "glib2", "glib2"),
    "libwayland-client.so.0": ("libwayland-client0", "libwayland-client0",
                               "libwayland-client", "wayland"),
    "libwayland-cursor.so.0": ("libwayland-cursor0", "libwayland-cursor0",
                               "libwayland-cursor", "wayland"),
    "libxcb.so.1": ("libxcb1", "libxcb1", "libxcb", "libxcb"),
    "libxcb-cursor.so.0": ("libxcb-cursor0", "libxcb-cursor0", "xcb-util-cursor",
                           "xcb-util-cursor"),
    "libxcb-icccm.so.4": ("libxcb-icccm4", "libxcb-icccm4", "xcb-util-wm", "xcb-util-wm"),
    "libxcb-image.so.0": ("libxcb-image0", "libxcb-image0", "xcb-util-image", "xcb-util-image"),
    "libxcb-keysyms.so.1": ("libxcb-keysyms1", "libxcb-keysyms1", "xcb-util-keysyms",
                            "xcb-util-keysyms"),
    "libxcb-randr.so.0": ("libxcb-randr0", "libxcb-randr0", "libxcb", "libxcb"),
    "libxcb-render.so.0": ("libxcb-render0", "libxcb-render0", "libxcb", "libxcb"),
    "libxcb-render-util.so.0": ("libxcb-render-util0", "libxcb-render-util0",
                                "xcb-util-renderutil", "xcb-util-renderutil"),
    "libxcb-shape.so.0": ("libxcb-shape0", "libxcb-shape0", "libxcb", "libxcb"),
    "libxcb-shm.so.0": ("libxcb-shm0", "libxcb-shm0", "libxcb", "libxcb"),
    "libxcb-sync.so.1": ("libxcb-sync1", "libxcb-sync1", "libxcb", "libxcb"),
    "libxcb-util.so.1": ("libxcb-util1", "libxcb-util1", "xcb-util", "xcb-util"),
    "libxcb-xfixes.so.0": ("libxcb-xfixes0", "libxcb-xfixes0", "libxcb", "libxcb"),
    "libxcb-xkb.so.1": ("libxcb-xkb1", "libxcb-xkb1", "libxcb", "libxcb"),
    "libxkbcommon.so.0": ("libxkbcommon0", "libxkbcommon0", "libxkbcommon", "libxkbcommon"),
    "libxkbcommon-x11.so.0": ("libxkbcommon-x11-0", "libxkbcommon-x11-0", "libxkbcommon-x11",
                              "libxkbcommon-x11"),
}


def library_package(soname: str, distro_family: Optional[str]) -> Optional[str]:
    """The package with a library Qt needs, as `package_text` writes it, or
    None when it isn't known: then only the library is named."""
    dep = next((d for d in DEPENDENCIES if d.kind == "library" and soname in d.names), None)
    if dep is None:
        if soname not in QT_LIBRARIES:
            return None
        dep = Dependency(soname, "library", (soname,), dict(zip(FAMILIES, QT_LIBRARIES[soname])))
    if distro_family is not None and not dep.packages.get(distro_family):
        return None
    return package_text(dep, distro_family)


# The polkit agent that asks for the password, by desktop and family, as each
# distribution packages it. A full desktop (GNOME, Cinnamon) brings its own;
# a bare window manager doesn't, and then the one in every family is
# mate-polkit. hyprpolkitagent is only in Arch.
POLKIT_AGENTS = {
    "kde": {"debian": "polkit-kde-agent-1", "ubuntu": "polkit-kde-agent-1",
            "fedora": "polkit-kde", "arch": "polkit-kde-agent",
            "gentoo": "kde-plasma/polkit-kde-agent"},
    "lxqt": {"debian": "lxqt-policykit", "ubuntu": "lxqt-policykit",
             "fedora": "lxqt-policykit", "arch": "lxqt-policykit",
             "gentoo": "lxqt-base/lxqt-policykit"},
    "hyprland": {"arch": "hyprpolkitagent"},
    "any": {"debian": "mate-polkit", "ubuntu": "mate-polkit", "fedora": "mate-polkit",
            "arch": "mate-polkit", "gentoo": "mate-extra/mate-polkit"},
}


def polkit_agent(desktop: Optional[str], distro_family: Optional[str]) -> str:
    """The agent package to install on this desktop and distribution."""
    name = (desktop or "").lower()
    kind = ("kde" if "kde" in name or "plasma" in name else
            "lxqt" if "lxqt" in name else "hyprland" if "hyprland" in name else "any")
    for candidate in (kind, "any"):
        if package := POLKIT_AGENTS[candidate].get(distro_family or ""):
            return package
    return POLKIT_AGENTS["any"]["debian"]


def family(os_release: dict) -> Optional[str]:
    """Which family's package names apply: Ubuntu before Debian (Mint, Pop
    and the rest say both), and None for one that is none of the five."""
    ids = [os_release.get("ID", "")] + os_release.get("ID_LIKE", "").split()
    ids = [i.strip().lower() for i in ids if i.strip()]
    for candidate in ("ubuntu", "debian", "fedora", "arch", "gentoo"):
        if candidate in ids:
            return candidate
    if any(i in ("rhel", "centos", "rocky", "almalinux") for i in ids):
        return "fedora"
    return None


def read_os_release() -> dict:
    fields: dict[str, str] = {}
    for path in ("/etc/os-release", "/usr/lib/os-release"):
        try:
            with open(sysroot.path(path), encoding="utf-8") as handle:
                for line in handle:
                    key, sep, value = line.strip().partition("=")
                    if sep:
                        # Gentoo's quotes are single: ID='gentoo'.
                        fields[key] = value.strip().strip('"').strip("'")
            return fields
        except OSError:
            continue
    return fields


def nvidia_major() -> Optional[str]:
    """The proprietary driver's major version, «595», from its module."""
    try:
        with open(sysroot.path("/sys/module/nvidia/version"), encoding="ascii") as handle:
            version = handle.read().strip()
    except OSError:
        return None
    major = version.split(".")[0]
    return major if major.isdigit() else None


def package_text(dep: Dependency, distro_family: Optional[str],
                 nvidia: Optional[str] = None) -> str:
    """«libvulkan1», or every family's when the distribution is none of them:
    «libvulkan1 (Debian, Ubuntu), vulkan-loader (Fedora), vulkan-icd-loader (Arch)».
    `nvidia` is the driver's major version, where the package carries it."""
    packages = {fam: template.replace("{nvidia}", nvidia or "NNN")
                for fam, template in dep.packages.items() if template}
    if distro_family is not None:
        return packages[distro_family]
    groups: dict[str, list[str]] = {}
    for fam in FAMILIES:
        if fam in packages:
            groups.setdefault(packages[fam], []).append(FAMILY_NAMES[fam])
    return ", ".join(f"{package} ({', '.join(family_names)})" for package, family_names in groups.items())


def program_path(name: str) -> Optional[str]:
    """Where a system program is, also in the sbin folders a user's PATH may
    leave out (Debian's does: modinfo is in /usr/sbin)."""
    search_path = os.pathsep.join([system_environment().get("PATH", ""), *PROGRAM_DIRS])
    return shutil.which(name, path=search_path)


def module_exists(module: str) -> bool:
    """Whether this kernel has `module` to load, as `modinfo` says. A dump
    answers what the dumped machine's said, and nothing if it wasn't asked:
    never the modinfo of the machine running the tests."""
    def ask() -> bool:
        modinfo = program_path("modinfo")
        if not modinfo:
            return False
        result = subprocess.run([modinfo, "-F", "filename", module],
                                capture_output=True, text=True,
                                env=system_environment())
        return result.returncode == 0 and bool(result.stdout.strip())
    return bool(sysroot.recorded("modinfo", module, ask))


def _in_loader_cache(soname: str) -> Optional[bool]:
    """Whether ldconfig's cache knows that soname. Its strings are shared: the
    name is usually the tail of its path («/usr/lib/libvulkan.so.1»)."""
    try:
        with open(LD_CACHE, "rb") as cache:
            data = cache.read()
    except OSError:
        return None
    needle = soname.encode() + b"\x00"
    return b"/" + needle in data or b"\x00" + needle in data


def _present_now(dep: Dependency) -> bool:
    if dep.kind == "data":
        return any(os.path.isfile(path) for path in dep.names)
    if dep.kind == "library":
        for soname in dep.names:
            cached = _in_loader_cache(soname)
            if cached is None:
                cached = any(os.path.exists(os.path.join(d, soname)) for d in LIBRARY_DIRS)
            if not cached:
                return False
        return True
    return all(program_path(program) for program in dep.names)


def present(key: str) -> Optional[bool]:
    """Whether this machine has it; with a dump mounted, what it had when it
    was dumped (None if that was not recorded)."""
    return sysroot.recorded("paquetes", key, _present_now, BY_KEY[key])
