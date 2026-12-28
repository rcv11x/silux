"""Take out of a snapshot what identifies whoever took it.

The bug report already covers these fields when writing them, since it is
meant for a public issue. A screenshot has the same problem: the graphics
card's serial number and the machine's name appear in the window, and from
there to a forum or a repository's README is one step.

The data isn't deleted: it is replaced by something of the same length and
look, so the window measures the same and the screenshot shows how the
program really looks.
"""

from __future__ import annotations

import dataclasses
import ipaddress
import os
import pathlib
import pwd
import re
import socket
import unicodedata
from typing import Callable, Optional

from . import kernel_log, sysroot
from .free_text import MOUNT, FreeText, is_system_mount
from .model import Snapshot, is_row_of_codes, short_vendor
from .pci_address import PCI_NAME

# What goes in place of each person's own. The name and IPv4 look like any
# home's on purpose: a 192.168.1.x network with its gateway at .1 is the most
# common there is, and whoever reads a report doesn't stop at it.
# `tools/comprobar_privacidad.py` accepts these for being these; any other
# private one it takes as real.
HOST_NAME = "silux-pc"
IPV4 = "192.168.1.120"
GATEWAY = "192.168.1.1"
# From the block RFC 3849 and RFC 7042 reserve for documentation: they route
# nowhere.
IPV6 = "2001:db8::11"
MAC = "00:00:5e:00:53:af"
# That of an interface that has none: the loopback. Nobody's.
NO_MAC = "00:00:00:00:00:00"
# The earlier substitutes, as made up as today's: older dumps carry them.
# «equipo» is also a word, and taking it for the machine's name covered
# «Este equipo no publica…».
OLD_SUBSTITUTES = frozenset({"equipo", "192.0.2.11", "192.0.2.1"})
# What goes in place of an interface whose name someone chose.
INTERFACE = "interfaz{}"

# The names the system gives, not a person: systemd's predictable ones
# (`enp6s0`, `wlo1`, `enx001122334455`), the kernel's classic ones, and those
# of tools that create interfaces on their own (Docker, libvirt, Tailscale,
# WireGuard with its example name). They are what diagnosis needs and say
# nothing about anyone. The rest someone chose, and that is exactly what can
# carry their name: `wg-quick` with a `<user>_wg0.conf` file creates a
# `<user>_wg0` interface, and no hostname substitute knows that is a person.
# So what's allowed is listed, not what's forbidden, and the patterns are
# strict: with a bare `en*`, `enrique-vpn` would pass for a network card.
# Proxmox VE's, numbers only, as pve-common 9.2.16 recognises and builds
# them (src/PVE/Network.pm): each guest's tap or veth (`tap<vmid>i<n>`,
# `veth<vmid>i<n>`), its firewall's bridge and veth pair (`fwbr…i…`,
# `fwln…i…`, `fwpr…p…`) or, on Open vSwitch, its internal port (`fwln…o…`),
# and a bridge's VLAN (`<bridge>v<tag>`); and `vmbr<n>`, the bridge's name
# its web interface proposes (proxmox-widget-toolkit 5.2.24,
# src/node/NetworkView.js). ASCII digits only, as the kernel writes them.
_SYSTEM_NAME = re.compile(r"""
    lo
  | (?:en|wl|ww|ib|sl)(?:x[0-9a-f]{12}|[oPpscvabui]\d+(?:[fdnsupcvi]\d+)*)
  | end\d+                          # a board's Ethernet, numbered by its device tree
  | (?:eth|wlan|wwan|usb|bond|team|dummy|tun|tap|ppp|wg|vmnet|vboxnet|virbr
      |lxcbr|lxdbr|incusbr|podman|docker|tailscale|cni|vxlan|macvtap|can|sit
      |gre|gretap|erspan|ip6tnl|ipip|ip_vti|ip6_vti|nlmon|rndis|br)\d+(?:-nic)?
  | interfaz\d+
  | br-[0-9a-f]{12}
  | veth[0-9a-f]+
  | vmbr\d+(?:v\d+)?
  | (?:tap|veth|fwbr|fwln)\d+i\d+
  | fwln\d+o\d+
  | fwpr\d+p\d+
  | zt[0-9a-z]{8,10}
  | flannel\.\d+
  | cali[0-9a-f]{11}
  | nordlynx
""", re.VERBOSE | re.ASCII)


# What a board's firmware adds to the command line about that one unit: a
# serial number under any module's name, and a network card's address. The
# Raspberry Pi's firmware writes «smsc95xx.macaddr=B8:27:EB:…», and on a
# Pi 3 or older the last three bytes are those of the board's serial.
_UNIT_PARAMETER = re.compile(r"(?:^|\.)(?:serial(?:no|_?number)?|macaddr|ethaddr)$", re.I)
# With colons, as the Pi's firmware and U-Boot write it: with dashes, an Arch
# ISO's date (archisosearchuuid=2026-11-23-00-22-34-00) would pass for one.
_MAC_VALUE = re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:])")
# The board's serial number in /proc/cpuinfo: the Raspberry Pi kernel adds it
# («Serial : 10000000a1b2c3d4»), and a 32-bit ARM kernel writes the device
# tree's `serial-number` there on any board, as free text U-Boot may fill
# with letters (arch/arm/kernel/setup.c). The same file's «Revision» names
# the model, its memory and its factory, shared by every such board.
CPUINFO_SERIAL = re.compile(r"^Serial[ \t]*:[ \t]*(\S.*?)[ \t]*$", re.M)
# NixOS starts its system from `/nix/store/<hash>-nixos-system-<name>-<label>`,
# and `<name>` is `system.name`, the host name unless set otherwise
# (nixpkgs, nixos/modules/system/activation/top-level.nix); the hash is of
# that machine's configuration. Neither is left.
_NIXOS_SYSTEM = re.compile(r"/nix/store/[0-9a-z]{32}-nixos-system-[^/\s]*")
# A machine-id, or any 128-bit identifier written as 32 hex digits without
# dashes. systemd-boot names a machine's entries and their folders with its
# machine-id unless /etc/kernel/entry-token says otherwise:
# «<machine-id>-6.12.1-arch1-1.conf», «initrd=\<machine-id>\6.12.1-arch1-1\initrd».
_HEX_ID = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{32}(?![0-9a-fA-F])")
ENTRY_TOKEN = "/etc/kernel/entry-token"


def custom_entry_token(root: str = "") -> Optional[str]:
    """The boot entry token this machine set, if it may name it: not when it
    is the distribution's ID or IMAGE_ID (`kernel-install`'s «os-id» and
    «os-image-id»), which are everyone's, nor shorter than four characters.
    `root` is where /etc is: a dump's, or the machine's."""
    token = (_read(pathlib.Path(root + ENTRY_TOKEN)) or "").strip()
    if len(token) < 4:
        return None
    os_release = _read(pathlib.Path(root + "/etc/os-release")) or ""
    generic = {value.strip().strip('"') for key, _sep, value in
               (line.partition("=") for line in os_release.splitlines())
               if key in ("ID", "IMAGE_ID")}
    return None if token in generic else token


def hide_boot_identifiers(text: str, token: Optional[str] = None) -> str:
    """A boot entry's name, or a kernel parameter, without the machine-id or
    the entry token it carries (`custom_entry_token`)."""
    text = _HEX_ID.sub("…", text)
    return text.replace(token, "…") if token else text


def hide_cmdline_identifiers(cmdline: str, token: Optional[str] = None) -> tuple[str, ...]:
    """The kernel command line, parameter by parameter, without what names
    the machine: every parameter stays, with its name, but a disk's or a
    volume's name, a UUID, an address, a machine-id or the entry token become
    «…» (`free_text.FreeText.command_line`). Done when it is read, so neither
    the window, nor a report, nor a dump ever holds it."""
    hidden = []
    for parameter in FreeText(user=person_login()).command_line(cmdline):
        key, separator, value = parameter.partition("=")
        if separator and (_UNIT_PARAMETER.search(key) or _MAC_VALUE.search(value)):
            parameter = f"{key}=…"
        else:
            parameter = _NIXOS_SYSTEM.sub("/nix/store/…-nixos-system-…", parameter)
            parameter = hide_boot_identifiers(parameter, token)
        hidden.append(parameter)
    return tuple(hidden)


def cpuinfo_serials(text: str) -> list[str]:
    """The board serial numbers in /proc/cpuinfo's text."""
    return [serial for serial in CPUINFO_SERIAL.findall(text) if serial.strip("0")]


def cpuinfo_without_serial(text: str) -> str:
    """/proc/cpuinfo with the board's serial number turned to zeros, its
    length kept."""
    return CPUINFO_SERIAL.sub(
        lambda m: m.group(0)[:m.start(1) - m.start(0)] + "0" * len(m.group(1)), text)


# Where the kernel publishes a board's serial number without permissions, on a
# machine described by a device tree: the tree itself (drivers/of/kobj.c, any
# property but `security-*` is readable by all) and the SoC's driver
# (Documentation/ABI/testing/sysfs-devices-soc).
BOARD_SERIAL_FILES = ("proc/device-tree/serial-number", "sys/devices/soc*/serial_number")


def board_serial_forms(serial: str) -> list[str]:
    """A board's serial number, and its other form: a Raspberry Pi's sixteen
    digits are also written as the last eight, the ones that tell boards
    apart (its firmware's «bcm2708.serial=0xa1b2c3d4»)."""
    forms = [serial]
    if re.fullmatch(r"[0-9A-Fa-f]{16}", serial) and serial[8:].strip("0"):
        forms.append(serial[8:])
    return forms


def board_serials(root: str = "/") -> list[str]:
    """This board's serial number in each form it is written, read from a
    system. Nothing on an x86, whose DMI keeps it for root."""
    base = pathlib.Path(root)
    found = cpuinfo_serials(_read(base / "proc/cpuinfo"))
    for pattern in BOARD_SERIAL_FILES:
        # A device tree's text ends in a NUL, which `strip` leaves.
        found += [_read(path).strip("\x00 \n") for path in sorted(base.glob(pattern))]
    return list(dict.fromkeys(form for serial in found if serial.strip("0")
                              for form in board_serial_forms(serial)))


def is_system_name(name: str) -> bool:
    """Whether an interface is named as the system names it, not a person."""
    return bool(_SYSTEM_NAME.fullmatch(name))


# The bridge Docker makes for each network: «br-» and the network's id.
DOCKER_BRIDGE = re.compile(r"br-[0-9a-f]{12}")


def is_docker_bridge(name: str) -> bool:
    return bool(DOCKER_BRIDGE.fullmatch(name))


# A USB network adapter is named after its MAC: «enx» and twelve digits.
# The name is the system's, but it carries the address.
MAC_IN_NAME = re.compile(r"((?:en|wl|ww)x)([0-9a-f]{12})")


def name_without_mac(name: str, index: int) -> str:
    """`enx001122334455` with substitute MAC number `index` in its name."""
    return name_with_mac(name, fake_mac(index))


def name_with_mac(name: str, mac: str) -> str:
    """`enx001122334455` with `mac` in its name: its address's substitute."""
    match = MAC_IN_NAME.fullmatch(name)
    if match is None:
        return name
    return match.group(1) + mac.replace(":", "").lower()


def mac_substitutes(addresses) -> dict[str, str]:
    """Each distinct real address, lowercase, and its substitute, numbered in
    the order they come. «No address» (all zeros) and none get none."""
    macs: dict[str, str] = {}
    for real in addresses:
        if real and real != NO_MAC:
            macs.setdefault(real.lower(), fake_mac(len(macs)))
    return macs


# ZeroTier names its interface after the network it joined: «zt» and ten
# characters worked out from the network's ID (osdep/LinuxEthernetTap.cpp).
# The name is the system's, but it says which network: it goes by its
# substitute, numbered in name order.
NETWORK_IN_NAME = re.compile(r"zt[0-9a-z]{8,10}")
ZEROTIER = "ztinterfaz{}"


# What a container engine makes up: Docker's bridge for each network, with
# the network's ID, and the `veth` of each running container, random digits
# (podman's own are numbers from 0, which say nothing). They name nobody, but
# no other machine has them: two reports with the same are the same machine's.
# Their substitutes keep the form, which is how Docker's are told from others.
_MADE_UP = ((NETWORK_IN_NAME, ZEROTIER), (DOCKER_BRIDGE, "br-{:012d}"),
            (re.compile(r"veth[0-9a-f]{5,}"), "veth{:07d}"))


def one_machines_name(name: str) -> bool:
    """Whether an interface's name, the system's, is only this machine's: made
    from a network's ID or at random."""
    return any(form.fullmatch(name) for form, _new in _MADE_UP) and not is_substitute(name)


def made_up_substitutes(names) -> dict[str, str]:
    """Each of those names and its substitute, each kind numbered in name
    order."""
    ours = sorted({name for name in names if one_machines_name(name)})
    return {name: substitute.format(number) for form, substitute in _MADE_UP
            for number, name in enumerate(filter(form.fullmatch, ours), 1)}


# What the anonymizer writes, and so nobody's: finding it in a dump is
# finding the substitute. A real value may be the same (a 192.168.1.1
# gateway is the most common), and then it is as covered as the rest.
_NUMBERED_SUBSTITUTE = re.compile(r"interfaz\d+|/media/unidad\d+|00:00:5e:00:53:[0-9a-f]{2}"
                                 r"|(?:en|wl|ww)x00005e0053[0-9a-f]{2}|ztinterfaz\d+"
                                 r"|br-0{8}\d{4}|veth0{3}\d{4}")


def is_substitute(value: str) -> bool:
    """Whether it's what the anonymizer writes (or zeros), not someone's."""
    clean = (value or "").strip().lower()
    return (clean in {HOST_NAME, IPV4, GATEWAY, IPV6, MAC, NO_MAC, *OLD_SUBSTITUTES}
            or not clean.strip("0:.- ") or bool(_NUMBERED_SUBSTITUTE.fullmatch(clean)))


# The names a machine can have that are everyone's: the installer's default
# is the distribution («debian»), or it is the brand («lenovo»). Covered in
# the texts it broke them («ID=silux-pc» in os-release), and looked for it
# was found in the distribution's name.
_COMMON_HOST_NAMES = frozenset({
    "localhost", "localhost.localdomain", "linux", "home", "casa", "server", "servidor",
    "desktop", "escritorio", "laptop", "notebook", "portatil", "portátil", "computer",
    "ordenador", "workstation", "gaming", "router", "nas", "pc", "user", "usuario"})
# A name this short is a word or initials: it cannot block the annex.
SHORT_HOST_NAME = 4


def common_words(*texts: Optional[str]) -> frozenset[str]:
    """The words of a system's description (distribution, brand) and the
    default names, lowercased."""
    words = set(_COMMON_HOST_NAMES)
    for text in texts:
        if text:
            words.add(text.strip().lower())
            # Run together too: «Arch Linux» is the «archlinux» Arch
            # machines are called, and replacing it rewrote Arch's own
            # os-release and kernel builder in the annex.
            if len(together := _run_together(text)) >= 3:
                words.add(together)
            words.update(p for p in re.split(r"[\s/(),\"]+", text.lower()) if len(p) >= 3)
            if (short := short_vendor(text)):
                words.add(short.lower())
    return frozenset(words)


def machine_words(root: str = "/") -> frozenset[str]:
    """The same, read from a system: `/etc/os-release` and the makers in the
    DMI table (of this machine, or of a dump)."""
    base = pathlib.Path(root)
    texts = []
    for line in _read(base / "etc/os-release").splitlines():
        key, _sep, value = line.partition("=")
        if key in ("ID", "ID_LIKE", "NAME", "VERSION_CODENAME"):
            texts.append(value.strip().strip('"'))
    for name in ("sys_vendor", "board_vendor", "chassis_vendor", "product_family",
                   "product_name", "board_name"):
        texts.append(_read(base / "sys/class/dmi/id" / name))
    # Without DMI, the device tree names the machine: «raspberrypi» is every
    # Raspberry Pi OS's default host name and its boards' maker there.
    for name in ("model", "compatible"):
        texts.append(_read(base / "proc/device-tree" / name).replace("\x00", " "))
    # And what drivers, modules and sensor chips are called: «thinkpad» is
    # thinkpad_acpi's chip and a common name for a ThinkPad.
    names = set()
    for pattern in ("sys/module/*", "sys/bus/*/drivers/*"):
        names.update(p.name for p in base.glob(pattern))
    names.update(_read(p) for p in base.glob("sys/class/hwmon/*/name"))
    return common_words(*texts) | {n.lower() for n in names if n} | {
        part for n in names if n for part in re.split(r"[_-]", n.lower()) if len(part) >= 3}


def is_common_host_name(name: Optional[str], words: frozenset[str]) -> bool:
    """A machine's name that is everyone's: the brand, the distribution, a
    driver, a common word or a short one. It cannot block the annex."""
    if not name:
        return False
    clean = name.strip().lower()
    return len(clean) <= SHORT_HOST_NAME or clean in words or _run_together(clean) in words


def _run_together(text: str) -> str:
    """A name with only its letters and digits, lowercased: «Arch Linux»,
    «arch-linux» and «archlinux» are the same name, and so are Pop!_OS and
    the «pop-os» its machines are called."""
    return re.sub(r"[\W_]+", "", text.strip().lower())


def _rename(text: Optional[str], changes: dict[str, str]) -> Optional[str]:
    """Replace each interface name where it appears as a whole word."""
    if not text:
        return text
    for old, new in changes.items():
        text = re.sub(rf"(?<![\w.-]){re.escape(old)}(?![\w.-])", new, text)
    return text


_A_MAC = re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:])")


def any_mac(text: Optional[str]) -> Optional[str]:
    """Every MAC in a free text, the documentation one: a kernel message can
    name the router a card joined, which places the machine."""
    return _A_MAC.sub(MAC, text) if text else text


def fake_mac(index: int) -> str:
    """The documentation address number `index`, starting from `MAC`.

    The block RFC 7042 reserves has 256, and it wraps around: with more
    distinct cards than that one would repeat, which beats leaving the block.
    """
    prefix, _sep, last = MAC.rpartition(":")
    return f"{prefix}:{(int(last, 16) + index) % 256:02x}"


# A run of digits this long in a DMI version is one unit's number: some
# Lenovo boards write their serial after the part number in board_version.
# Part numbers, revisions and dates are shorter.
SERIAL_IN_VERSION = re.compile(r"\d{10,}")
# The DMI files whose version can carry it.
DMI_VERSION_FILES = frozenset({"board_version", "product_version", "chassis_version"})


def version_without_serial(text: Optional[str]) -> Optional[str]:
    """A DMI version with its serial-like run of digits zeroed; all of it where
    it is a row of codes, as a Surface's: whether they are one unit's or its
    model's isn't published, and when in doubt they are covered."""
    if not text:
        return text
    if is_row_of_codes(text):
        return re.sub(r"[0-9A-Z]", "0", text)
    return SERIAL_IN_VERSION.sub(lambda match: "0" * len(match.group()), text)


# How much of a version has to be there to be taken for it, and not for a word
# that begins the same.
LEAST_OF_A_VERSION = 8


def without_version(text: str, version: Optional[str]) -> tuple[str, Optional[str]]:
    """`text`, a sound card's long name, without the DMI version that
    `version_without_serial` covers, and what was covered. The kernel puts it
    there without its spaces and signs, and cuts it where the name ends
    (`snd_soc_set_dmi_name`, sound/soc/soc-core.c, Linux 7.4)."""
    if not version or version_without_serial(version) == version:
        return text, None
    alone = re.sub(r"[^0-9A-Za-z._]", "", version.replace("-", "_"))
    for length in range(len(alone), LEAST_OF_A_VERSION - 1, -1):
        if (found := alone[:length]) in text:
            return text.replace(found, "0" * length), found
    return text, None


def mask(value: Optional[str], fill: str = "0") -> Optional[str]:
    """Keep the length so nothing shifts when it's covered."""
    if not value:
        return value
    return fill * len(value)


def without_host(text: Optional[str], host: Optional[str]) -> Optional[str]:
    """Take the machine's name out of wherever it slipped in.

    Needed because the name doesn't live only in its field: a Tailscale or
    ZeroTier interface, or a bridge made by hand, are named after the
    machine, and so is the sensor device that names it.

    Looked for as a whole word, case-insensitive, as the system itself
    treats it. As an exact substring it missed «LAPTOP-NAME» and, with a
    short hostname, wrecked unrelated text: «lan» turned `wlan0` into
    `wequipo0`. As a whole word, a two-letter name breaks nothing, so there's
    no need to stop covering it either.
    """
    if not text or not host or len(host) < 2:
        return text
    if host == HOST_NAME or host in OLD_SUBSTITUTES:
        return text            # already covered
    return re.sub(rf"(?<![0-9A-Za-z]){re.escape(host)}(?![0-9A-Za-z])",
                  HOST_NAME, text, flags=re.IGNORECASE)


def _clean(text: Optional[str], host: Optional[str],
             names: dict[str, str]) -> Optional[str]:
    return without_host(_rename(text, names), host)


def _clean_interface(name: str, host: Optional[str], names: dict[str, str]) -> str:
    """A network interface's name as it goes out. The system's stay as they
    are, even if the machine is called «lo» or «docker», unless they carry
    an address; the rest go by their substitute."""
    if is_system_name(name):
        return names.get(name, name)
    return _clean(name, host, names) or name


def _clean_device_key(key: str, host: Optional[str], names: dict[str, str]) -> str:
    """`Sensor.device_key` as it goes out: only a network one carries a name
    someone chose, and it stays the one its interface goes by. The others
    («cpu», «gpu:0000:03:00.0») are matched against as they are."""
    kind, _sep, name = key.partition(":")
    return f"net:{_clean_interface(name, host, names)}" if kind == "net" and name else key


def without_home(text: str) -> str:
    """A traceback names where Silux runs from, and from a checkout that is
    inside the user's home folder."""
    for home in person_homes():
        text = text.replace(home, "~")
    return text


# The most of a program's own words an anonymous report carries: their end,
# where a traceback says what failed. The other report, more of them.
PROGRAM_TEXT_CHARS = 300
PROGRAM_TEXT_CHARS_OWN = 2000
# An escape sequence whole: CSI («\x1b[31m») and OSC («\x1b]8;;…\x07»).
# Python 3.13 colours its tracebacks with FORCE_COLOR, into a pipe too.
ESCAPES = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")


def readable(text: str) -> str:
    """Without escape sequences, nor control or format characters but its
    line breaks: a terminal showing it would run them, and U+202E turns the
    text around."""
    text = ESCAPES.sub("", text).replace("\t", " ")
    return "".join(c for c in text
                   if c == "\n" or unicodedata.category(c) not in ("Cc", "Cf"))


def one_line(text: str, limit: int = PROGRAM_TEXT_CHARS) -> str:
    """What a program wrote, as one line a report can carry: `readable`, its
    lines joined, and only its last `limit` characters."""
    lines = (line.strip() for line in readable(text).splitlines())
    joined = " | ".join(line for line in lines if line)
    return joined if len(joined) <= limit else "…" + joined[len(joined) - limit + 1:]


def program_text(text: str, host: Optional[str], mounts: dict[str, str]) -> str:
    """`one_line`, without what points to the machine: the mounts someone
    chose (`mounts`, each real one to its substitute), the user's home, the
    machine's name and any MAC. A traceback names where Silux runs from, and
    an error the folder it was working in.

    In one pass, the longest path first: a mount under the home, or the home
    under a mount, is covered whole, and nothing is covered twice. Each path
    also as Python's `repr` writes it in an error, and both sides without
    format characters, which `readable` takes out of the text.
    """
    return one_line(any_mac(without_host(_without_paths(readable(text), mounts), host)) or "")


def _without_paths(text: str, mounts: dict[str, str]) -> str:
    """The mounts someone chose (each real one to its substitute) and the
    user's home, in one pass, the longest path first: a mount under the
    home, or the home under a mount, is covered whole, and nothing is
    covered twice. Each path also as Python's `repr` writes it in an error,
    and without format characters, which `readable` takes out of a text."""
    covered: dict[str, str] = {}
    for real, new in (*mounts.items(), *((home, "~") for home in person_homes())):
        for form in (real, readable(real), readable(repr(real)[1:-1])):
            covered.setdefault(form, new)
    if covered:
        paths = "|".join(re.escape(p) for p in sorted(covered, key=len, reverse=True))
        text = re.sub(rf"(?<![\w.-])({paths})(?![0-9A-Za-z])",
                      lambda found: covered[found.group(1)], text)
    # What a desktop mounts goes in the user's own media folder: one no
    # longer mounted is still named there, with its label.
    if user := person_login():
        text = re.sub(rf"(?<![\w.-])(?:/run)?/media/{re.escape(user)}(?:/[^/'\"\n]*)?",
                      "/media/…", text)
    return text


# /proc/self/loginuid when no one logged in: (uid_t)-1.
NO_LOGINUID = 4294967295


def _uid_behind_root() -> Optional[int]:
    """Who became root to run this: the uid the login was made with, which
    `sudo` and `su` keep (`/proc/self/loginuid`); without one, what `sudo`,
    `pkexec` or `doas` leave in the environment."""
    try:
        text = pathlib.Path("/proc/self/loginuid").read_text().strip()
    except OSError:
        text = ""
    if text.isdigit() and int(text) != NO_LOGINUID:
        return int(text)
    for variable in ("SUDO_UID", "PKEXEC_UID"):
        if (value := os.environ.get(variable, "")).isdigit():
            return int(value)
    if doas := os.environ.get("DOAS_USER"):
        try:
            return pwd.getpwnam(doas).pw_uid
        except KeyError:
            return None
    return None


def person() -> Optional[pwd.struct_passwd]:
    """The person behind this process, whose name, folder and real name a
    report must not carry. As root it is whoever became root, not root:
    with `sudo silux --report` everything pointed at «root» and the
    person's own folder went untouched. Root itself is nobody's name: a
    login as root (a server's console) has no one to cover."""
    uid: Optional[int] = os.getuid()
    if uid == 0 or os.geteuid() == 0:
        uid = _uid_behind_root()
    if not uid:
        return None
    try:
        return pwd.getpwuid(uid)
    except KeyError:
        return None


def person_home() -> Optional[str]:
    """The person's home folder: $HOME as the user, where `~` is; as root,
    the person's own, not /root."""
    if os.geteuid() != 0:
        home = str(pathlib.Path.home())
        return home if len(home) > 1 else None
    found = person()
    return found.pw_dir if found and len(found.pw_dir) > 1 else None


def person_homes() -> tuple[str, ...]:
    """The person's home folder by each name a text may give it, the longest
    first: as `person_home` has it, and where it really is. A program says
    the folder it works in by its real path, and on Fedora Atomic (Silverblue,
    Bazzite) /home is a link to /var/home."""
    home = person_home()
    if not home:
        return ()
    names = {home, os.path.realpath(home)}
    names |= {name.removeprefix("/var") for name in names if name.startswith("/var/home/")}
    return tuple(sorted((name for name in names if len(name) > 1), key=len, reverse=True))


def person_login() -> Optional[str]:
    found = person()
    return found.pw_name if found and found.pw_name else None


def _common_words_of(snapshot: Snapshot) -> frozenset[str]:
    """The words of this photo that are everyone's: the makers and the
    machine's family and name as the firmware writes them, the distribution,
    and the drivers and sensor chips (`machine_words` does the same reading a
    system)."""
    board, system = snapshot.board, snapshot.system
    texts = [*((board.system_vendor, board.vendor, board.chassis_vendor, board.system_family,
                 board.system_name, board.system_version, board.name) if board else ()),
              *((system.distribution, system.distribution_id) if system else ())]
    names = ({s.chip for s in snapshot.sensors if s.chip}
               | {g.driver for g in snapshot.gpus if g.driver}
               | {getattr(i, "driver", None) for i in snapshot.network} - {None})
    return common_words(*texts) | {n.lower() for n in names} | {
        part for n in names for part in re.split(r"[_-]", n.lower()) if len(part) >= 3}


def _mask_address(address: Optional[str], substitute: str) -> Optional[str]:
    """The substitute, but the loopback stays: 127.0.0.1 and ::1 are
    everyone's, and with the substitute «lo» read like a network card. A
    link-local address (fe80::) is covered: it can carry the MAC."""
    if not address:
        return None
    try:
        if ipaddress.ip_address(address.split("/")[0].split("%")[0]).is_loopback:
            return address
    except ValueError:
        pass
    return substitute


def mount_substitutes(snapshot: Snapshot) -> dict[str, str]:
    """What goes in place of each mount point someone chose, decided once on
    the real ones so the same disk is the same «unidadN» all over a report.
    A pen drive's mount carries its owner's name and its label."""
    mounts: dict[str, str] = {}
    for disk in snapshot.disks:
        for partition in disk.partitions:
            path = partition.mountpoint
            if path and not is_system_mount(path):
                mounts.setdefault(path, MOUNT.format(len(mounts) + 1))
    return mounts


def mount_substitute(path: Optional[str], mounts: dict[str, str]) -> Optional[str]:
    """`path` as `mount_substitutes` covers it. One no longer mounted (the
    pen drive a disk test ran on) gets a number of its own."""
    if not path or is_system_mount(path):
        return path
    return mounts.get(path) or MOUNT.format(len(mounts) + 1)


def real_host(snapshot: Snapshot) -> Optional[str]:
    """The machine's name as it is looked for in free text, or None.

    A machine named after its brand («lenovo» on a Lenovo): the brand is in
    the report a dozen times and hides nothing, and looked for in the texts
    it broke them («silux-pc LOQ 15IRH8»). Its field is covered all the same.
    """
    host = snapshot.system.hostname if snapshot.system else None
    if host and is_common_host_name(host, _common_words_of(snapshot)):
        return None
    return host


def free_text_rules(mounts: dict[str, str], words: frozenset[str], number=None) -> FreeText:
    """How a free text of this machine is cleaned, for `anonymize` and for
    the dump (`free_text`, the why). `mounts`, each real mount point and its
    substitute; `words`, the ones that are everyone's, as a login may be;
    `number`, what a volume is called instead."""
    login = person_login()
    return FreeText(mounts, number, None if login and login.lower() in words else login)


def covered_text(text: str, rule: Callable[[str], str], host: Optional[str],
                 names: dict[str, str]) -> str:
    """A unit's name, with one of `FreeText`'s rules and without the
    machine's name, its interfaces' or any MAC."""
    return rule(any_mac(_clean(text, host, names)) or "")


def anonymize(snapshot: Snapshot) -> Snapshot:
    """The same snapshot without what points to one specific machine."""
    changes: dict = {}
    host = real_host(snapshot)
    # Interfaces named by someone, numbered in the order they come. The same
    # change is then applied to everything naming them: the network makes a
    # sensor-tree branch per interface, and a notice may cite one by name.
    names: dict[str, str] = {}
    for interface in snapshot.network:
        if not is_system_name(interface.name) and interface.name not in names:
            names[interface.name] = INTERFACE.format(len(names) + 1)
    # Each distinct physical address gets a distinct fake one: with the same
    # for all, two cards came out with one address. And the same real one
    # gives the same fake, as with a bridge and the card under it.
    macs = mac_substitutes(i.mac for i in snapshot.network)
    with_mac = sorted({i.name for i in snapshot.network if MAC_IN_NAME.fullmatch(i.name)})
    for index, name in enumerate(with_mac):
        names[name] = name_without_mac(name, index)
    # An adapter named after its MAC carries its own address's substitute,
    # so the name and the address agree.
    for interface in snapshot.network:
        if MAC_IN_NAME.fullmatch(interface.name) and (interface.mac or "").lower() in macs:
            names[interface.name] = name_with_mac(interface.name, macs[interface.mac.lower()])
    names.update(made_up_substitutes(i.name for i in snapshot.network))

    if snapshot.system:
        system = snapshot.system
        # A dump's mounts are substitutes already, and its texts name them so.
        free = free_text_rules({real: new for real, new in mount_substitutes(snapshot).items()
                                if not is_substitute(real)}, _common_words_of(snapshot))
        covered = dataclasses.replace(
            system, hostname=HOST_NAME if system.hostname else system.hostname,
            # Where someone lives, to the city.
            timezone=None,
            # A disk, a folder, a network or a person can be in either. Of a
            # unit, those are covered; of a kernel error, only what is known
            # for certain is left.
            failed_units=(tuple(covered_text(unit, free.unit, host, names)
                                for unit in system.failed_units)
                          if system.failed_units is not None else None),
            kernel_errors=(kernel_log.covered_groups(system.kernel_errors)
                           if system.kernel_errors is not None else None),
            # A swap file on another disk names its mount, or its owner's home.
            swaps=tuple(dataclasses.replace(
                swap, device=free.table_path(swap.device),
                partition=free.array(swap.partition) if swap.partition else swap.partition)
                for swap in system.swaps),
            # Hidden when read already; again here, as what goes out (a
            # report sent, a screenshot) mustn't depend on that alone.
            boot=dataclasses.replace(
                system.boot,
                entry=(hide_boot_identifiers(system.boot.entry)
                       if system.boot.entry else system.boot.entry),
                cmdline=hide_cmdline_identifiers(
                    without_host(" ".join(system.boot.cmdline), host) or "")))
        if covered != system:
            changes["system"] = covered

    board = snapshot.board
    covered_board = dataclasses.replace(
        board, version=version_without_serial(board.version),
        system_version=version_without_serial(board.system_version))
    if covered_board != board:
        changes["board"] = covered_board

    if snapshot.gpus:
        # The monitor carries its serial number too, in the EDID: it's shown
        # on each display's card.
        changes["gpus"] = tuple(
            dataclasses.replace(
                g, unique_id=mask(g.unique_id),
                displays=tuple(
                    dataclasses.replace(d, monitor=dataclasses.replace(
                        d.monitor, serial=mask(d.monitor.serial)))
                    if d.monitor else d
                    for d in g.displays))
            for g in snapshot.gpus
        )

    # What's plugged in keeps its vendor:product ids and the names it writes,
    # which name the model: without them a fingerprint reader or an infrared
    # camera can't be told apart. Its serial number is never read. The same
    # for the Bluetooth adapter, a USB device like the rest.

    if snapshot.batteries:
        changes["batteries"] = tuple(
            dataclasses.replace(b, serial=mask(b.serial))
            for b in snapshot.batteries)

    if snapshot.network:
        def _mac_index(real: Optional[str]) -> Optional[str]:
            if not real or real == NO_MAC:
                return real
            return macs[real.lower()]

        changes["network"] = tuple(
            dataclasses.replace(
                i,
                # The name too: virtual interfaces are named after the machine
                # more often than it seems.
                name=_clean_interface(i.name, host, names),
                mac=_mac_index(i.mac),
                ipv4=_mask_address(i.ipv4, IPV4),
                ipv6=tuple(_mask_address(d, IPV6) for d in i.ipv6),
                gateway=GATEWAY if i.gateway else None,
            )
            for i in snapshot.network
        )

    if snapshot.disks:
        mounts = mount_substitutes(snapshot)
        changes["disks"] = tuple(
            dataclasses.replace(
                d, serial=mask(d.serial),
                partitions=tuple(dataclasses.replace(p, mountpoint=mount_substitute(
                    p.mountpoint, mounts)) for p in d.partitions))
            for d in snapshot.disks
        )

    if snapshot.sensors and (names or host):
        sensors = tuple(
            # The key too, though not painted: it's in the snapshot and in
            # whatever is exported from it. The change is the same every
            # sample, so the minimums and maximums hanging from it aren't lost.
            dataclasses.replace(s, key=_clean(s.key, host, names),
                                device_key=_clean_device_key(s.device_key, host, names),
                                device=_clean(s.device, host, names),
                                label=_clean(s.label, host, names))
            for s in snapshot.sensors)
        if sensors != snapshot.sensors:
            changes["sensors"] = sensors

    # A note says where it looked, and a failure's traceback the folder it
    # was working in: a mount someone chose goes there as on the disks.
    paths = mount_substitutes(snapshot)
    if snapshot.notes:
        notes = tuple(
            dataclasses.replace(
                n, message=_without_paths(_clean(n.message, host, names) or "", paths),
                hint=_clean(n.hint, host, names),
                detail=_without_paths(_clean(n.detail, host, names) or "", paths))
            for n in snapshot.notes)
        if notes != snapshot.notes:
            changes["notes"] = notes

    if snapshot.failures:
        changes["failures"] = tuple(
            dataclasses.replace(f, error=_without_paths(_clean(f.error, host, names) or "", paths),
                                trace=_without_paths(_clean(f.trace, host, names) or "", paths))
            for f in snapshot.failures)

    # Why looking for a new version failed: what its child wrote, a
    # traceback when it died.
    check = snapshot.update_check
    if check is not None and check.detail:
        changes["update_check"] = dataclasses.replace(check, detail=program_text(
            _rename(check.detail, names) or "", host, mount_substitutes(snapshot)))

    return dataclasses.replace(snapshot, **changes) if changes else snapshot


def _read(path: pathlib.Path) -> str:
    try:
        return path.read_text(errors="ignore").strip()
    except OSError:
        return ""


# -- this machine's ---------------------------------------------------------------

def _ipv6_parts(address: ipaddress.IPv6Address) -> dict[str, str]:
    """The address and the parts of it enough to recognize the machine.

    The low half (the interface identifier) is stable within a connection
    and doesn't change with the network; in a global address the high half
    also says whose connection it is.
    """
    parts = {}
    hex_text = address.exploded.replace(":", "")
    parts[hex_text] = IPV6_ADDRESS
    parts[str(address)] = IPV6_ADDRESS
    # As the kernel's %pI6 writes it, and a hand-written `ip=`: whole groups.
    parts[address.exploded] = IPV6_ADDRESS
    groups = address.exploded.split(":")
    interface_id = groups[4:]
    for i in range(3):
        pair = interface_id[i:i + 2]
        # A pair with a group at 0 has 16 bits that mean something, and they
        # are in any text: «0000e000» is a BAR's address in `resource`. The
        # whole address is looked for all the same.
        if any(int(g, 16) == 0 for g in pair):
            continue
        parts["".join(pair)] = IPV6_PART
        parts[":".join(f"{int(g, 16):x}" for g in pair)] = IPV6_PART
    if address.is_global:
        prefix = ":".join(f"{int(g, 16):x}" for g in groups[:3])
        parts[prefix] = IPV6_PREFIX
    return parts


# What each of `_ipv6_parts` is, as the annex says it; `volcado` looks for
# them as hexadecimal words.
IPV6_ADDRESS = "una dirección IPv6 de este equipo"
IPV6_PART = "parte del identificador IPv6 de este equipo"
IPV6_PREFIX = "el prefijo IPv6 de la conexión de este equipo"
IPV6_DESCRIPTIONS = frozenset({IPV6_ADDRESS, IPV6_PART, IPV6_PREFIX})


def _own_addresses() -> dict[str, str]:
    data: dict[str, str] = {}
    for line in _read(pathlib.Path("/proc/net/if_inet6")).splitlines():
        fields = line.split()
        if not fields:
            continue
        try:
            address = ipaddress.IPv6Address(int(fields[0], 16))
        except ValueError:
            continue
        if address.is_loopback:
            continue
        data.update(_ipv6_parts(address))
    # /proc/net/fib_trie gives each local address with «/32 host LOCAL» under it.
    previous = None
    for line in _read(pathlib.Path("/proc/net/fib_trie")).splitlines():
        if (m := re.search(r"\|-- (\d+\.\d+\.\d+\.\d+)$", line)):
            previous = m.group(1)
        elif "/32 host LOCAL" in line and previous and not previous.startswith("127."):
            data[previous] = "una dirección IPv4 de este equipo"
    return data


# What the firmware writes when there's no serial number. Looking for it would
# flag any line of code that recognizes it.
_FILLER = re.compile(r"(?i)filled by o\.?e\.?m|default string|not specified|system serial|"
                      r"chassis serial|^none$|^n/a$|0123456789|^unknown$")


# A USB root hub gives its PCI address («0000:00:14.0») as its «serial
# number», which is in any sysfs path and nobody's.
_PCI_ADDRESS = re.compile(rf"^{PCI_NAME.pattern}$")


def serial_parts(value: str) -> list[str]:
    """What of a serial number is looked for: the whole and its last word
    («SN 1234567» is also found as «1234567»), unless it says nothing. A
    whole filler gives no part: «O.E.M.», the last word of «To be filled by
    O.E.M.», isn't anyone's serial."""
    if _FILLER.search(value):
        return []
    parts = []
    for chunk in {value, value.split()[-1] if value.split() else ""}:
        if (len(chunk) >= 6 and chunk.strip("0 ") and not _FILLER.search(chunk)
                and not _PCI_ADDRESS.match(chunk)):
            parts.append(chunk)
    return parts


# A device's name when the kernel makes it from a device tree's node: its
# address in the chip and the node's name, «3f980000.usb»
# (drivers/of/device.c, `of_device_make_bus_id`, Linux 7.4). Eleven digits at
# most: with twelve it could be a network card's address.
_PLACE_IN_THE_CHIP = re.compile(r"[0-9a-f]{1,11}\.([a-z][a-z0-9-]*)")
# A USB 3 controller that another one inside the chip brings up (dwc3, cdns3):
# the kernel numbers them as they appear (drivers/usb/dwc3/host.c and
# drivers/base/platform.c, Linux 7.4).
_NUMBERED_BY_THE_KERNEL = re.compile(r"xhci-hcd\.[0-9]{1,3}\.auto")


def _is_a_controllers_name(path: pathlib.Path) -> bool:
    """Whether a USB device's `serial` is the name of a controller inside the
    chip, the same on every board of its model: a root hub has no serial
    number, and the kernel puts its controller's name there
    (drivers/usb/core/hcd.c). Only with everything that says so: it is written
    as a place in the chip or as the kernel numbers one, the device hangs from
    the folder of that very name, as only a root hub does, and the device tree
    has that controller, or the one that brings it up."""
    serial = (_read(path) or "").strip()
    controller = path.resolve().parent.parent
    if controller.name != serial:
        return False
    if _NUMBERED_BY_THE_KERNEL.fullmatch(serial):
        return (controller.parent / "of_node").is_symlink()
    place = _PLACE_IN_THE_CHIP.fullmatch(serial)
    node = controller / "of_node"
    return bool(place) and node.is_symlink() \
        and os.readlink(node).rpartition("/")[2].startswith(f"{place[1]}@")


def _own_serials(root: str = "/") -> dict[str, str]:
    """The serial numbers readable without permissions (and the others, if possible)."""
    data: dict[str, str] = {}
    places = {
        "/sys/block/*/device/serial": "el número de serie de un disco",
        "/sys/class/nvme/*/serial": "el número de serie de un disco",
        "/sys/block/*/device/wwid": "el identificador de un disco",
        "/sys/bus/usb/devices/*/serial": "el número de serie de algo enchufado por USB",
        "/sys/class/drm/card*/device/unique_id": "el número de serie de la gráfica",
        "/sys/class/dmi/id/product_uuid": "el UUID del equipo",
        "/sys/class/dmi/id/product_serial": "el número de serie del equipo",
        "/sys/class/dmi/id/board_serial": "el número de serie de la placa",
        "/sys/class/dmi/id/chassis_serial": "el número de serie del chasis",
        "/etc/machine-id": "el machine-id",
    }
    for pattern, kind in places.items():
        for path in pathlib.Path(root).glob(pattern.lstrip("/")):
            if "/usb/" in pattern and _is_a_controllers_name(path):
                continue
            for chunk in serial_parts(_read(path)):
                data[chunk] = kind
    for serial in board_serials(root):
        for chunk in serial_parts(serial):
            data[chunk] = "el número de serie de la placa"
    for path in pathlib.Path(root, "sys/class/drm").glob("card*-*/edid"):
        try:
            edid = path.read_bytes()
        except OSError:
            continue
        for text in _edid_serials(edid):
            data[text] = "el número de serie de un monitor"
    return data


def _edid_serials(edid: bytes) -> list[str]:
    """The text of the serial number descriptor (0xFF), unless it's zeros."""
    serials = []
    for start in range(54, 126, 18):
        block = edid[start:start + 18]
        if len(block) == 18 and block[:3] == b"\0\0\0" and block[3] == 0xFF:
            text = block[5:].split(b"\n")[0].decode("latin-1").strip()
            if len(text) >= 4 and text.strip("0 "):
                serials.append(text)
    return serials


# Where a DisplayID's blocks carry one unit's number: from and to, in the
# block's own bytes, by its tag (None: to its end). Three of version 1 and
# three of version 2 (drivers/gpu/drm/drm_displayid_internal.h, Linux 7.4): the
# product's identification, which is three bytes of maker, two of product and
# four of serial; the serial number as text; a tiled display's topology, with
# that same identification in its last nine (`struct displayid_tiled_block`);
# and the ContainerID. Its free text (0x0B) isn't looked at, as the base block's
# (0xFE) isn't: what the panels write there is their model.
DISPLAYID_SERIALS = {0x00: (5, 9), 0x0A: (0, None), 0x12: (18, 22),
                     0x20: (5, 9), 0x28: (18, 22), 0x29: (0, None)}
# A headset's or a specialised monitor's block in the CTA-861, of 21 bytes: this
# maker, a version, flags and the unit's ContainerID (`cea_db_is_microsoft_vsdb`
# and `drm_parse_microsoft_vsdb`, drivers/gpu/drm/drm_edid.c, Linux 7.4).
MICROSOFT_OUI = b"\x5c\x12\xca"
# A DisplayID's block with a CTA-861's own blocks inside (`DATA_BLOCK_CTA`).
DISPLAYID_CTA = 0x81


def _containers(block: bytes, start: int, end: int) -> list[tuple[int, int]]:
    """Where the CTA-861 blocks from `start` to `end` carry a ContainerID."""
    places, at = [], start
    while at < end:
        length = block[at] & 0x1F
        if block[at] >> 5 == 3 and length == 21 and block[at + 1:at + 4] == MICROSOFT_OUI:
            places.append((at + 6, min(at + 22, end)))
        at += 1 + length
    return places


def edid_extension_serials(edid: bytes) -> list[tuple[int, int]]:
    """Where an EDID's extensions carry the unit's number and it isn't covered,
    from and to. The base block's two places are looked at apart."""
    places = []
    for base in range(128, len(edid) - 127, 128):
        block = edid[base:base + 128]
        if block[0] == 0x02:
            # CTA-861: the base block's descriptors, where byte 2 says, and
            # before them its own blocks.
            places += [(base + at + 5, base + at + 18) for at in range(block[2] or 127, 110, 18)
                       if block[at:at + 3] == b"\0\0\0" and block[at + 3] == 0xFF]
            places += [(base + first, base + last)
                       for first, last in _containers(block, 4, min(block[2], 127))]
        elif block[0] == 0x70:
            at, end = 5, min(5 + block[2], 126)
            while at + 3 <= end:
                tag = block[at]
                # Never past the section, whatever length it says: what
                # follows is another block's, or another extension's.
                length = min(block[at + 2], end - at - 3)
                if not tag and not length:
                    break                                   # padding
                if tag in DISPLAYID_SERIALS:
                    first, last = DISPLAYID_SERIALS[tag]
                    last = length if last is None else min(last, length)
                    if first < last:
                        places.append((base + at + 3 + first, base + at + 3 + last))
                elif tag == DISPLAYID_CTA:
                    places += [(base + first, base + last) for first, last
                               in _containers(block, at + 3, at + 3 + length)]
                at += 3 + length
    return [(start, end) for start, end in places if edid[start:end].strip(b"\0 0\n")]


def of_this_machine() -> dict[str, str]:
    """What identifies the machine being worked on right now."""
    data = {}
    if not is_common_host_name(socket.gethostname(), machine_words(str(sysroot.root() or "/"))):
        data[socket.gethostname()] = "el nombre de este equipo"
    for path in pathlib.Path("/sys/class/net").glob("*/address"):
        mac = _read(path)
        if mac and not mac.startswith("00:00:00"):
            data[mac] = f"la dirección física de {path.parent.name}"
            # As a USB adapter's name carries it: «enx» and the digits.
            data[mac.replace(":", "").lower()] = f"la dirección física de {path.parent.name}"
        name = path.parent.name
        if not is_system_name(name) or MAC_IN_NAME.fullmatch(name) or one_machines_name(name):
            data[name] = "una interfaz de red con nombre puesto a mano"
    data.update(_own_addresses())
    data.update(_own_serials())
    if token := custom_entry_token():
        data[token] = "la ficha de arranque de este equipo"
    if home := person_home():
        data[home] = "la carpeta personal"
    found = person()
    real_name = found.pw_gecos.split(",")[0].strip() if found else ""
    if found and len(real_name) >= 4 and real_name != found.pw_name:
        data[real_name] = "el nombre de quien usa este equipo"
    # What is a substitute is not this machine's, though it may be its value
    # (a real 192.168.1.120 is the report's IPv4).
    return {d: q for d, q in data.items() if d and len(d) >= 4 and not is_substitute(d)}


# -- the failure log --------------------------------------------------------------

# What goes in the failure log (`logfile`) in place of what was there. Said
# as covered, not a value that looks real: whoever reads the log looks for
# what broke, and a made-up address would be one more thing to check.
COVERED_MAC, COVERED_IP, COVERED_ID = "[mac]", "[ip]", "[id]"
COVERED_HOST, COVERED_USER = "[host]", "[user]"
COVERED_MOUNT, COVERED_OWN, COVERED_EMAIL = "[mount]", "[private]", "[email]"

# Six pairs or more, however they are written: «AA:BB:…», «aa-bb-…» and
# BlueZ's «dev_AA_BB_…».
_MAC_ANYHOW = re.compile(r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{2}([:_-])(?:[0-9A-Fa-f]{2}\1){4,}"
                         r"[0-9A-Fa-f]{2}(?![0-9A-Fa-f])")
_BYTE = r"(?:25[0-5]|2[0-4]\d|1?\d?\d)"
_IPV4_IN_TEXT = re.compile(rf"(?<![\w.])(?:{_BYTE}\.){{3}}{_BYTE}(?!\w|\.\d)")
# An IPv6 address that ends as an IPv4 one: «::ffff:203.0.113.7».
_IPV4_IN_IPV6 = re.compile(rf"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{{0,4}}:){{2,7}}(?:{_BYTE}\.){{3}}{_BYTE}"
                           r"(?!\w|\.\d)")
# What may be an IPv6 address; `ipaddress` says whether it is.
_IPV6_IN_TEXT = re.compile(r"(?<![0-9A-Fa-f:])[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){2,8}"
                           r"(?:%[\w.-]+)?")
# A field called «serial» with its value: a dataclass in an error message
# («serial='S5GX…'»), udev's «ID_SERIAL_SHORT=…», «Serial Number: …», «S/N: …»
# and the makers' tags, which are one too. The value whole: up to its closing
# quote, of text or of bytes; without quotes, also the words after it that
# read like more of a number («AB 12 CD»).
_SERIAL_FIELD = re.compile(
    r"(?i)((?:\b|_)(?:serial(?:[ _-]?(?:number|num|no|short))?|s/n|(?:service|asset)[ _-]tag)\b"
    r"['\"]?\s*[:=]\s*)(?!None\b)"
    r"(?:(b?(['\"]))(?:\\.|(?!\3)[^\\\n])*\3"
    r"|(?:b?['\"])?[^\s'\",;)}\]]+(?:[ ](?-i:[A-Z0-9][A-Z0-9_-]*|[0-9a-f]{1,8})\b)*)")
# A UUID, and a 128-bit identifier without its dashes (a machine-id).
_ID_IN_TEXT = re.compile(r"(?i)[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}"
                         r"|(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])")
# A disk by whatever name says which one it is.
_DISK_LINK = re.compile(r"(/dev/disk/by-[a-z]+/)[^\s,:'\"]+")
# Somebody's folder, whoever's: the person's own is already «~». On an OSTree
# system, also by its deployment's path.
_SOMEBODYS_HOME = re.compile(
    r"(?<![\w.-])((?:(?:(?:/sysroot)?/ostree/deploy/[^/\s'\"]+)?/var)?/home/)[^/\s'\":,;)]+")
# Where disks are mounted, by a desktop or by hand: whatever hangs from there,
# as one that is gone is on no list, and its being gone is what fails.
_SOMEBODYS_MEDIA = re.compile(r"(?<![\w.-])((?:/run)?/media/|/mnt/)[^'\"\n]*")
# Where what is mounted is the system's, or gone with the session.
_NOT_A_DISKS_MOUNT = ("/proc", "/sys", "/dev", "/run", "/tmp", "/etc", "/var/lib")
# Names that are Silux's own or everyone's: covered, they would only make a
# traceback unreadable.
_NOBODYS_LOGIN = _COMMON_HOST_NAMES | {"silux", "root", "python", "admin"}


def _mounts_somebody_chose() -> list[str]:
    paths = []
    for line in _read(pathlib.Path("/proc/self/mounts")).splitlines():
        fields = line.split(" ")
        if len(fields) < 2:
            continue
        # A space, a tab or a backslash in the path comes in octal.
        path = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), fields[1])
        inside = any(path == top or path.startswith(top + "/") for top in _NOT_A_DISKS_MOUNT)
        if path.startswith("/run/media/") or not (inside or is_system_mount(path)):
            paths.append(path)
    return paths


def _more_serials() -> dict[str, str]:
    """The serial numbers `_own_serials` doesn't look for: a SATA disk's, as
    udev noted it, and a battery's."""
    data: dict[str, str] = {}
    for path in pathlib.Path("/run/udev/data").glob("b*"):
        for key, value in re.findall(r"^E:(ID_SERIAL(?:_SHORT)?|ID_WWN)=(.+)$", _read(path), re.M):
            data.update(dict.fromkeys(serial_parts(value), COVERED_ID))
    for path in pathlib.Path("/sys/class/power_supply").glob("*/serial_number"):
        data.update(dict.fromkeys(serial_parts(_read(path)), COVERED_ID))
    return data


def _by_length(texts) -> str:
    return "|".join(re.escape(t) for t in sorted(texts, key=len, reverse=True))


class Cover:
    """Takes out of free text (an error, a traceback) what identifies this
    machine or a person, with no snapshot at hand: the serial numbers, the
    addresses, the names of the machine and of the user, the home folder,
    the mount points someone chose and whatever is written like one of them,
    also when it isn't this machine's.

    Reads the machine when made (some milliseconds), so it is made when there
    is something to write, not before. `before`, one made earlier: what it
    knew is still covered, as a disk just pulled out is no longer on any list
    and its mount is what the error names.
    """

    def __init__(self, before: Optional[Cover] = None) -> None:
        # Silux's own folder first: from a checkout or a pip install it is
        # inside the home folder, and «silux/ui/app.py» says all there is
        # to say.
        code = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self._code = code.rstrip("/") + "/"
        self._mounts = dict.fromkeys(_mounts_somebody_chose(), COVERED_MOUNT)
        # A home folder that is a link (Fedora Atomic's /home is /var/home).
        home = person_home()
        real = os.path.realpath(home) if home else None
        if home and real and real != home and len(real) > 1:
            self._mounts[real] = "~"
        own = {text: COVERED_OWN for text in of_this_machine() if text != home}
        own.update(_more_serials())
        self._own = {text.lower(): covered for text, covered in own.items()
                     if text.lower() not in _NOBODYS_LOGIN}
        self._names = self._people()
        if before is not None:
            self._mounts = {**before._mounts, **self._mounts}
            self._own = {**before._own, **self._own}
            self._names = {**before._names, **self._names}
        self._own_pattern = re.compile(_by_length(self._own), re.I) if self._own else None

    @staticmethod
    def _people() -> dict[str, str]:
        """The machine's name, also without its domain, and the user's: as
        short as they are, but not when they are everyone's."""
        names: dict[str, str] = {}
        host = socket.gethostname()
        everyones = machine_words(str(sysroot.root() or "/")) | _NOBODYS_LOGIN
        for name in (host, host.partition(".")[0]):
            if len(name) >= 2 and name.lower() not in everyones:
                names[name.lower()] = COVERED_HOST
        login = person_login()
        if login and login.lower() not in _NOBODYS_LOGIN:
            names[login.lower()] = COVERED_USER
        return names

    def text(self, text: str) -> str:
        text = readable(text).replace(self._code, "")
        text = _without_paths(text, self._mounts)
        text = _DISK_LINK.sub(rf"\1{COVERED_ID}", text)
        text = _SOMEBODYS_HOME.sub(rf"\1{COVERED_USER}", text)
        text = _SOMEBODYS_MEDIA.sub(rf"\1{COVERED_MOUNT}", text)
        if self._own_pattern is not None:
            text = self._own_pattern.sub(
                lambda m: self._own.get(m.group().lower(), COVERED_OWN), text)
        text = EMAIL.sub(COVERED_EMAIL, text)
        text = _SERIAL_FIELD.sub(
            lambda m: f"{m.group(1)}{m.group(2) or ''}{COVERED_ID}{m.group(3) or ''}", text)
        text = _ID_IN_TEXT.sub(COVERED_ID, text)
        text = _MAC_ANYHOW.sub(COVERED_MAC, text)
        text = MAC_IN_NAME.sub(rf"\1{COVERED_MAC}", text)
        text = _IPV4_IN_IPV6.sub(COVERED_IP, text)
        text = _IPV6_IN_TEXT.sub(_covered_ipv6, text)
        text = _IPV4_IN_TEXT.sub(
            lambda m: m.group() if m.group().startswith(("127.", "0.")) else COVERED_IP, text)
        for name, covered in self._names.items():
            text = re.sub(rf"(?<![0-9A-Za-z]){re.escape(name)}(?![0-9A-Za-z])", covered, text,
                          flags=re.I)
        return text


def _covered_ipv6(found: re.Match) -> str:
    """An address that names a machine, covered; the loopback, a time
    («18:04:11») and a C++ name («Fade::add») as they were."""
    whole = found.group()
    for start, end in ((0, 0), (0, 1), (1, 0), (1, 1)):
        # A colon of the sentence's, before it («ip:2001:…») or after it.
        if (start and whole[0] != ":") or (end and whole[-1] != ":"):
            continue
        token = whole[start:len(whole) - end]
        try:
            address = ipaddress.IPv6Address(token.partition("%")[0])
        except ValueError:
            continue
        if address.is_loopback or address.is_unspecified or not re.search(r"\d", token):
            return whole
        return whole[:start] + COVERED_IP + whole[len(whole) - end:]
    return whole


# An email address, and those that are nobody's. Tried only where a run of its
# letters begins: from each letter of a long one without spaces, it took the
# square of its length.
EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ALLOWED_EMAILS = re.compile(
    r"(noreply@anthropic\.com|noreply@github\.com|git@github\.com"
    r"|@example\.(com|org|net)|@kernel\.org)$", re.I)
