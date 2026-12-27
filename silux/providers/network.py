"""Network interfaces: what they are, how they connect and how much they move.

Nearly everything is in `/sys/class/net`, readable by anyone: link state,
negotiated speed, MAC, MTU and the traffic counters. The IP address isn't
there, since addresses belong to the network stack rather than the device,
so it is asked for with the old `ifconfig` ioctl.

The counters are totals since the interface came up, so the current upload
and download rates come from two readings.
"""

from __future__ import annotations

import fcntl
import os
import pathlib
import re
import socket
import struct
import time
from typing import NamedTuple, Optional

from .. import ethtool, pciids, sysroot, usbids
from ..model import NetworkInterface, NetworkTraffic
from ..pci_address import PCI_NAME
from ..uevents import DeviceChanges, Discovery
from . import board_net
from .base import (
    Draft,
    Provider,
    is_suspended,
    is_virtual_machine,
    read_hex,
    read_int,
    read_text,
)
from .counters import rate
from .wifi import WifiLinks

SYS_NET = "/sys/class/net"
PROC_ROUTE = "/proc/net/route"
PROC_IPV6 = "/proc/net/if_inet6"
PROC_DEV = "/proc/net/dev"

# From <linux/sockios.h>. They need an open socket, not permissions.
SIOCGIFADDR = 0x8915
SIOCGIFNETMASK = 0x891B

COUNTERS = ("rx_bytes", "tx_bytes", "rx_packets", "tx_packets",
              "rx_errors", "tx_errors", "rx_dropped", "tx_dropped")

# `type` in sysfs, from the kernel's ARPHRD_* values (include/uapi/linux/if_arp.h).
# RAWIP is IP with no link layer: what a mobile broadband modem carries.
TYPE_ETHERNET, TYPE_RAWIP, TYPE_LOOPBACK = 1, 519, 772
_PCI_ADDRESS = PCI_NAME

# Interfaces that exist but aren't a card: VM bridges, tunnels, containers.
# Shown anyway (libvirt users want to see their bridge), marked for what they
# are.
VIRTUAL_PREFIXES = ("virbr", "docker", "veth", "br-", "tun", "tap", "vmnet",
                      "wg", "tailscale", "zt", "bond", "dummy")


class _Seen(NamedTuple):
    """What changes seldom, and without an event, of an interface: read when
    the interfaces are listed (`NetworkInterfaces._find_interfaces`)."""
    ifindex: Optional[int]
    mac: Optional[str]
    mtu: Optional[int]


class NetworkInterfaces(Provider):
    """Lists the interfaces and works out each one's traffic rate."""

    name = "network"
    provides = "network"

    def __init__(self, changes: Optional[DeviceChanges] = None) -> None:
        # The interfaces, listed again when one comes or goes, and at least
        # every few seconds for an address or an MTU changed in place.
        self._interfaces = Discovery(changes, ("net",), self._find_interfaces)
        # The previous pass's counters, to subtract from.
        self._previous: dict[str, tuple[float, int, int]] = {}
        self._interval_s = 1.0
        # The bridges with a wired port, this sample's (`_wired_bridges`).
        self._wired: Optional[set[str]] = None
        # What doesn't change while an interface exists (its kind, driver and
        # card), by name and `ifindex`, since one deleted and recreated under
        # the same name gets a new index. Docker adds a bridge and a `veth` per
        # network and container; with forty interfaces, rereading everything
        # was about a thousand calls per sample.
        self._fixed: dict[tuple[str, Optional[int]], tuple[str, Optional[str], dict]] = {}
        # The fastest each wired card can go, asked once (None if it doesn't
        # say), and the listing in which one asleep was last looked at.
        self._maximums: dict[tuple[str, Optional[int]], Optional[int]] = {}
        self._tried: dict[str, _Seen] = {}
        self._wifi = WifiLinks()
        # Whether this is a virtual machine.
        self._guest = False

    def available(self) -> bool:
        return os.path.isdir(sysroot.path(SYS_NET))

    def collect(self, draft: Draft) -> None:
        self._interval_s = draft.interval_s
        interfaces = self._interfaces.get()
        if not interfaces:
            return

        draft.capabilities.add("network")
        self._wired = None
        self._guest = is_virtual_machine(draft)
        routes = _default_routes()
        addresses = _Addresses()
        ipv6 = _ipv6_by_interface()
        counters = _all_counters()
        fixed = self._fixed
        self._fixed = {}
        try:
            draft.network = [
                self._read(name, seen, routes, addresses, ipv6.get(name, ()),
                           counters.get(name), fixed)
                for name, seen in interfaces.items()
            ]
        finally:
            addresses.close()

    # -- internals ----------------------------------------------------------

    @staticmethod
    def _find_interfaces() -> dict[str, _Seen]:
        found = {}
        for name in sorted(p.name for p in pathlib.Path(sysroot.path(SYS_NET)).iterdir()):
            base = pathlib.Path(sysroot.path(SYS_NET), name)
            found[name] = _Seen(read_int(str(base / "ifindex")),
                                read_text(str(base / "address")) or None,
                                read_int(str(base / "mtu")))
        return found

    def _read(self, name: str, seen: _Seen, routes: dict[str, str], addresses: "_Addresses",
              ipv6: tuple[str, ...], counters: Optional[dict[str, int]],
              fixed: dict) -> NetworkInterface:
        base = pathlib.Path(sysroot.path(SYS_NET), name)
        key = (name, seen.ifindex)
        if (known := fixed.get(key)) is None:
            known = (_kind(name, base, read_int(str(base / "type"))),
                  _driver(base), _device_identity(base))
        self._fixed[key] = known
        kind, driver, identity = known
        # A virtual interface's speed is a number its driver sets, not a link:
        # tun gives 10 Gb/s (tun_default_link_ksettings) and lets anyone
        # change it.
        virtual = kind == "virtual"
        speed = None if virtual else read_int(str(base / "speed"))
        # A bridge reports its fastest port's speed, and a veth always says
        # 10 Gb/s (br_get_link_ksettings, veth_get_link_ksettings): Docker's
        # bridges came out at 10 Gb/s. Only a port with hardware behind
        # gives a bridge a link speed.
        if (base / "bridge").is_dir():
            # Worked out once a sample, for every bridge.
            if self._wired is None:
                self._wired = _wired_bridges()
            if name not in self._wired:
                speed = None
        carrier = _flag(base / "carrier")
        # Without a carrier there is no link to have a speed. sky2, with no
        # cable, gives 65535: the «unknown» of a 16-bit field, read as Mb/s
        # it was «65.535 Gb/s» on a Dell Inspiron 1525.
        if carrier is False:
            speed = None
        up = _is_up(read_text(str(base / "operstate")), base)
        # Not a virtual machine's maximum, whose figure is the hypervisor's
        # (e1000, vmxnet3), nor a USB adapter's, which gives less in a slower
        # port (aqc111); but yes one soldered to its board, whose port is
        # always the same.
        soldered = board_net.soldered_usb(base) if "usb_port" in identity else None
        asks = (kind == "ethernet" and not self._guest
                and ("usb_port" not in identity or soldered is not None))
        maximum = self._card_maximum(name, base, seen, up, soldered) if asks else None
        port = read_int(str(soldered / "speed")) if soldered is not None else None
        traffic = self._traffic(name, base, counters)
        wifi, bands = None, ()
        if kind == "wifi" and not self._guest:
            wifi, (maximum, bands) = self._wifi.of(name, base, seen.ifindex,
                                                   up and carrier is not False, traffic)

        return NetworkInterface(
            name=name,
            kind=kind,
            up=up,
            carrier=carrier,
            mac=seen.mac,
            ipv4=addresses.ip(name),
            netmask=addresses.netmask(name),
            ipv6=ipv6,
            gateway=routes.get(name),
            default_route=name in routes,
            # A down interface reports -1 as its `speed`.
            speed_mbps=speed if speed and speed > 0 else None,
            duplex=None if virtual else read_text(str(base / "duplex")) or None,
            card_max_mbps=maximum,
            card_max_bands=bands,
            wifi=wifi,
            usb_mbps=port if port and max(maximum or 0, speed or 0) > port else None,
            # Not one that was asked while awake and didn't say: it isn't
            # sleeping that keeps it.
            asleep=asks and key not in self._maximums and is_suspended(
                soldered or base / "device"),
            mtu=seen.mtu,
            driver=driver,
            traffic=traffic,
            **identity,
        )

    def _card_maximum(self, name: str, base: pathlib.Path, seen: _Seen,
                      up: bool, soldered: Optional[pathlib.Path] = None) -> Optional[int]:
        """The fastest the card can go, asked once: it doesn't change.
        `soldered`: the USB device it is, which is what sleeps: a USB
        interface has no power state of its own.

        Never of a sleeping card: the kernel would resume it to answer
        (`ethtool`), and one with no cable may sleep. Without a link, only if
        its runtime PM says «active», which is looked at without waking it
        (`base.is_suspended`); while it doesn't, again when the interfaces
        are listed."""
        key = (name, seen.ifindex)
        if key in self._maximums:
            return self._maximums[key]
        if self._tried.get(name) is seen:
            return None
        self._tried[name] = seen
        device = soldered or base / "device"
        awake = (not is_suspended(device) if up
                 else read_text(str(device / "power" / "runtime_status")) == "active")
        if not awake:
            return None
        # Kept also when it doesn't say: each question starts again the count
        # for the card to sleep.
        maximum = sysroot.recorded("ethtool", name, ethtool.card_maximum, name)
        self._maximums[key] = maximum
        return maximum

    def _traffic(self, name: str, base: pathlib.Path,
                 counters: Optional[dict[str, int]] = None) -> NetworkTraffic:
        values = counters or {field: read_int(str(base / "statistics" / field)) or 0
                                 for field in COUNTERS}
        now = time.monotonic()
        up = down = None

        previous = self._previous.get(name)
        if previous is not None:
            before, rx, tx = previous
            # The counters restart when the interface goes down and up again; a
            # negative delta is that, not a negative rate.
            down = rate(rx, before, values["rx_bytes"], now, self._interval_s)
            up = rate(tx, before, values["tx_bytes"], now, self._interval_s)
            if down is None or up is None:
                down = up = None
        self._previous[name] = (now, values["rx_bytes"], values["tx_bytes"])

        return NetworkTraffic(**values, rx_rate_bps=down, tx_rate_bps=up)


def _all_counters() -> dict[str, dict[str, int]]:
    """Every interface's eight counters in a single read.

    `/proc/net/dev` holds them together, where sysfs is eight files per
    interface per sample. The columns follow `dev_seq_printf_stats`
    (net/core/net-procfs.c): bytes, packets, errors and drops received, four
    more, then the same sent. Receive drops add `rx_dropped` and
    `rx_missed_errors`. A dump without this file falls back to sysfs.
    """
    out = {}
    for line in (read_text(PROC_DEV) or "").splitlines():
        name, sep, rest = line.partition(":")
        fields = rest.split()
        if not sep or len(fields) < 16:
            continue                       # the two header lines
        try:
            n = [int(c) for c in fields[:16]]
        except ValueError:
            continue
        out[name.strip()] = {
            "rx_bytes": n[0], "rx_packets": n[1], "rx_errors": n[2], "rx_dropped": n[3],
            "tx_bytes": n[8], "tx_packets": n[9], "tx_errors": n[10], "tx_dropped": n[11],
        }
    return out


class _Addresses:
    """An open socket for asking IPv4 addresses by ioctl."""

    def __init__(self) -> None:
        try:
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        except OSError:
            self._socket = None

    def close(self) -> None:
        if self._socket is not None:
            self._socket.close()
            self._socket = None

    def ip(self, name: str) -> Optional[str]:
        return self._ask(name, SIOCGIFADDR)

    def netmask(self, name: str) -> Optional[str]:
        return self._ask(name, SIOCGIFNETMASK)

    def _ask(self, name: str, code: int) -> Optional[str]:
        return sysroot.recorded("ioctl_red", f"{name}:{code:#x}",
                                self._ask_the_kernel, name, code)

    def _ask_the_kernel(self, name: str, code: int) -> Optional[str]:
        if self._socket is None:
            return None
        try:
            reply = fcntl.ioctl(self._socket.fileno(), code,
                                    struct.pack("256s", name[:15].encode()))
        except OSError:
            # An interface without an address answers with an error, which is
            # a legitimate answer: it has no IP yet.
            return None
        return socket.inet_ntoa(reply[20:24])


# -- single readings --------------------------------------------------------

def _is_up(operstate: Optional[str], base: pathlib.Path) -> bool:
    """Whether the interface is working.

    `operstate` saying «up» isn't enough: loopback and tunnels say «unknown»
    because their driver doesn't report link state, and calling them down
    would be wrong. For those, `carrier` decides.
    """
    state = (operstate or "").lower()
    if state == "up":
        return True
    if state == "unknown":
        return read_int(str(base / "carrier")) == 1
    return False


def _flag(path: pathlib.Path) -> Optional[bool]:
    value = read_int(str(path))
    return None if value is None else bool(value)


def _kind(name: str, base: pathlib.Path, arphrd: Optional[int]) -> str:
    if arphrd == TYPE_LOOPBACK:
        return "loopback"
    if (base / "wireless").is_dir() or (base / "phy80211").exists():
        return "wifi"
    if (base / "bridge").is_dir():
        return "puente"
    if name.startswith(VIRTUAL_PREFIXES) or not (base / "device").exists():
        return "virtual"
    if arphrd == TYPE_RAWIP or "wwan" in _device_path(base).parts:
        return "mobile"
    return "ethernet" if arphrd == TYPE_ETHERNET else "otro"


def _device_path(base: pathlib.Path) -> pathlib.Path:
    """Where the interface's device is in sysfs, or an empty path."""
    try:
        return (base / "device").resolve()
    except OSError:
        return pathlib.Path()


def _pci_card(base: pathlib.Path) -> Optional[pathlib.Path]:
    """The PCI card behind the interface: its own `device`, or for a WWAN
    modem, the card up its chain (MHI sits between them). Other chains are
    not climbed: above an SDIO Wi-Fi is the SD controller, another card.

    A virtio network device (`subsystem` → `virtio`, «virtio5») sits on the
    virtio bus its PCI function creates: the card is its parent. Told by
    what it publishes, not by its folder's name."""
    device = _device_path(base)
    if _PCI_ADDRESS.fullmatch(device.name):
        return device
    if "wwan" in device.parts:
        return next((p for p in device.parents if _PCI_ADDRESS.fullmatch(p.name)), None)
    if _subsystem(device) == "virtio" and _PCI_ADDRESS.fullmatch(device.parent.name):
        return device.parent
    return None


def _subsystem(device: pathlib.Path) -> Optional[str]:
    """The bus a device is on, by its `subsystem` link: «pci», «virtio»…"""
    try:
        return os.path.basename(os.readlink(device / "subsystem"))
    except OSError:
        return None


def _wired_bridges() -> set[str]:
    """The bridges with a port that has hardware behind it (a `device`
    link): one pass over the interfaces, each port's `master` link naming
    its bridge. Not the bridge's `brif/`: a dump doesn't hold it."""
    found: set[str] = set()
    try:
        entries = list(pathlib.Path(sysroot.path(SYS_NET)).iterdir())
    except OSError:
        return found
    for entry in entries:
        master = entry / "master"
        if os.path.islink(master) and os.path.lexists(entry / "device"):
            found.add(os.path.basename(os.readlink(master)))
    return found


def _driver(base: pathlib.Path) -> Optional[str]:
    """The device's driver; for a WWAN modem, whose own device has none, its
    card's."""
    for device in (base / "device", _pci_card(base)):
        link = device / "driver" if device is not None else None
        try:
            if link is not None and link.exists():
                return link.resolve().name
        except OSError:
            pass
    return None


# A USB interface's name: its device («1-3», port 3 of bus 1) and, after the
# colon, the configuration and the interface («1.0»).
_USB_INTERFACE = re.compile(r"^\d+-[\d.]+:\d+\.\d+$")


def _device_identity(base: pathlib.Path) -> dict:
    """The card's model, and where it is plugged: a PCI slot or a USB port."""
    device = base / "device"
    try:
        resolved = device.resolve() if device.exists() else None
    except OSError:
        resolved = None
    if resolved is not None and _USB_INTERFACE.match(resolved.name):
        found = _usb_identity(resolved.parent)
    else:
        found = _pci_identity(base)
    return board_net.named(base, found)


def _usb_identity(device: pathlib.Path) -> dict:
    """A USB card's model from usb.ids, or else the names its own
    descriptor gives («802.11n NIC»), which are often the chip maker's
    generic ones."""
    data: dict = {"usb_port": device.name}
    vendor_id, product_id = read_hex(device / "idVendor"), read_hex(device / "idProduct")
    found = (usbids.lookup(vendor_id, product_id)
             if vendor_id is not None and product_id is not None else None)
    if found and found[1]:
        data["vendor"], data["model"] = found
    elif product := read_text(str(device / "product")):
        data["vendor"] = (found[0] if found else None) or read_text(
            str(device / "manufacturer")) or None
        data["model"] = product
    elif found:
        data["vendor"] = found[0]
    return data


def _pci_identity(base: pathlib.Path) -> dict:
    """The card's model, if it sits on the PCI bus."""
    device = _pci_card(base)
    if device is None:
        return {}
    vendor_id, device_id = read_hex(device / "vendor"), read_hex(device / "device")
    data: dict = {"pci_slot": device.name}
    if vendor_id is None or device_id is None:
        return data

    names = pciids.lookup([(vendor_id, device_id)])
    if found := names.get((vendor_id, device_id)):
        data["vendor"], data["model"] = found
    return data


def _default_routes() -> dict[str, str]:
    """The interface and gateway that internet traffic leaves through.

    `/proc/net/route` writes addresses in hex, byte-reversed, as the kernel
    keeps them in memory.
    """
    found: dict[str, str] = {}
    try:
        with open(sysroot.path(PROC_ROUTE), encoding="utf-8") as handle:
            next(handle, None)
            for line in handle:
                fields = line.split()
                if len(fields) < 3 or fields[1] != "00000000":
                    continue
                try:
                    gateway = socket.inet_ntoa(bytes.fromhex(fields[2])[::-1])
                except (ValueError, OSError):
                    continue
                found.setdefault(fields[0], gateway)
    except OSError:
        return {}
    return found


def _ipv6_by_interface() -> dict[str, tuple[str, ...]]:
    """IPv6 addresses, which the kernel writes without colons."""
    found: dict[str, list[str]] = {}
    try:
        with open(sysroot.path(PROC_IPV6), encoding="utf-8") as handle:
            for line in handle:
                fields = line.split()
                if len(fields) < 6:
                    continue
                try:
                    address = socket.inet_ntop(socket.AF_INET6,
                                                 bytes.fromhex(fields[0]))
                except (ValueError, OSError):
                    continue
                found.setdefault(fields[5], []).append(address)
    except OSError:
        return {}
    return {name: tuple(addresses_list) for name, addresses_list in found.items()}
