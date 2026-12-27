"""MADE UP: ARM machines written by hand, not read from any.

What a real board publishes is in the dump of a Raspberry Pi 3 B+
(`cortex-a53-raspberry-pi-3b-plus`). These are for what it can't show: other
boards, and that one with something changed, missing or never seen on it.
They prove only that Silux handles what the kernel's code says it writes, so
nothing here goes in `tests/fixtures/equipos/` nor counts as a machine Silux
was tested on.

That dump confirms of `raspberry_pi` this: the model's name, the core and its
revision, the caches
and their sizes, `cpufreq-dt` with its turbo switch at 0 and no frequency
behind it, `cpu_thermal`, `rpi_volt`'s name and place, vc4 off PCI and its
renderer, the video decoder's and the image processor's nodes and what udev
writes of each, the SD card with its maker's numbers, both network cards'
folders, the USB controller's name, and `in0_lcrit_alarm` at 0. The rest is
as said below. A camera, and a 1 in that alarm, have been seen on none.

What each file looks like comes from the kernel, not from a board:
- `/proc/cpuinfo`: arch/arm64/kernel/cpuinfo.c, `c_show` (7.4); its last three
  lines, from the same file in raspberrypi/linux, rpi-6.18.y.
- `/proc/device-tree`: drivers/of/kobj.c (each property is a file with its raw
  bytes: a text ends in a NUL, a list has one after each).
- The Pi's `compatible`: bcm2710-rpi-3-b-plus.dts in raspberrypi/linux,
  rpi-6.18.y. Its `model` there is «Raspberry Pi 3 Model B+», which the
  firmware rewrites.
- The card's `type`: drivers/mmc/core/bus.c (7.4). A root hub's `serial`:
  drivers/usb/core/hcd.c. OpenGL's names: Mesa's vc4_screen.c.
- `in0_lcrit_alarm`: drivers/hwmon/raspberrypi-hwmon.c (7.4).
- What each video node can do: `device_caps` in bcm2835-v4l2-codec.c and
  bcm2835-v4l2-isp.c (raspberrypi/linux, rpi-6.18.y), and how udev writes it:
  systemd's src/udev/v4l_id/v4l_id.c.
- `/sys/devices/soc0`: drivers/base/soc.c (7.4).
- `cpu_capacity`: drivers/base/arch_topology.c (7.4).

The figures (temperature, clocks, memory) and every serial number and address
are invented.
"""

import contextlib
import json
import os
import pathlib
import tempfile

from silux import volcado

SERIAL = "10000000a1b2c3d4"
STICK_SERIAL = "MADE-UP-STICK"
# The Raspberry Pi's prefix and that serial's last three bytes.
MAC = ":".join(("b8", "27", "eb", "b2", "c3", "d4"))
WIFI_MAC = ":".join(("b8", "27", "eb", "e7", "96", "81"))
PI_MODEL = "Raspberry Pi 3 Model B Plus Rev 1.3"
SOC = "sys/devices/platform/soc"
# Where every BCM2837 has its USB controller: its address and what it is.
USB_CONTROLLER = "3f980000.usb"
USB = f"{SOC}/{USB_CONTROLLER}/usb1"
# The links of sysfs, by where they are: what `write` makes of them.
LINKS = {
    "sys/class/net/eth0": f"{USB}/1-1/1-1.1/1-1.1.1/1-1.1.1:1.0/net/eth0",
    "sys/class/net/wlan0":
        f"{SOC}/3f300000.mmcnr/mmc_host/mmc1/mmc1:0001/mmc1:0001:1/net/wlan0",
    "sys/bus/usb/devices/usb1": USB,
    f"{SOC}/soc:gpu/of_node": "sys/firmware/devicetree/base/soc/gpu",
    f"{SOC}/soc:gpu/driver": "sys/bus/platform/drivers/vc4-drm",
    "sys/block/mmcblk0": f"{SOC}/3f202000.mmc/mmc_host/mmc0/mmc0:aaaa/block/mmcblk0",
    f"{SOC}/3f202000.mmc/mmc_host/mmc0/mmc0:aaaa/block/mmcblk0/device":
        f"{SOC}/3f202000.mmc/mmc_host/mmc0/mmc0:aaaa",
    f"{SOC}/3f202000.mmc/mmc_host/mmc0/device": f"{SOC}/3f202000.mmc",
    f"{SOC}/3f202000.mmc/of_node": "sys/firmware/devicetree/base/soc/mmc@7e202000",
    # The controller's node: at the address the chip's own bus gives it.
    f"{SOC}/{USB_CONTROLLER}/of_node": "sys/firmware/devicetree/base/soc/usb@7e980000",
    "sys/class/hwmon/hwmon1": f"{SOC}/soc:firmware/raspberrypi-hwmon/hwmon/hwmon1",
}
# A Le Potato's: what puts the picture out, what draws and its wired card.
VPU, MALI = f"{SOC}/d0100000.vpu", f"{SOC}/d00c0000.gpu"
MAC_IN_THE_CHIP = f"{SOC}/c9410000.ethernet"
# Its USB: the chip's controller brings up another, which the kernel numbers
# and hangs from it (drivers/usb/dwc3/host.c, 7.4). A Pi 5's are named alike.
DWC3, XHCI = f"{SOC}/c9000000.usb", "xhci-hcd.0.auto"
XHCI_HUB = f"{DWC3}/{XHCI}/usb2"
LINKS |= {
    f"{DWC3}/of_node": "sys/firmware/devicetree/base/soc/usb@c9000000",
    "sys/bus/usb/devices/usb2": XHCI_HUB,
    "sys/bus/usb/devices/2-1": f"{XHCI_HUB}/2-1",
    f"{VPU}/of_node": "sys/firmware/devicetree/base/soc/vpu@d0100000",
    f"{VPU}/driver": "sys/bus/platform/drivers/meson-drm",
    f"{MALI}/of_node": "sys/firmware/devicetree/base/soc/apb@d0000000/gpu@c0000",
    f"{MALI}/driver": "sys/bus/platform/drivers/lima",
    "sys/class/net/end0": f"{MAC_IN_THE_CHIP}/net/end0",
}
VIDEO = f"{SOC}/3f00b840.mailbox"
# The parts of the chip that work on images: each node's device, its bus, its
# name and what udev says it can do, as a real one's wrote it (systemd 257).
# The Pi has more of each; these are one of every kind.
VIDEO_NODES = {
    "video10": (f"{VIDEO}/bcm2835-codec", "vchiq-bus", "bcm2835-codec-decode", ":"),
    "video13": (f"{VIDEO}/bcm2835-isp", "vchiq-bus", "bcm2835-isp-output0", ":video_output:"),
    "video14": (f"{VIDEO}/bcm2835-isp", "vchiq-bus", "bcm2835-isp-capture0", ":capture:"),
    "video16": (f"{VIDEO}/bcm2835-isp", "vchiq-bus", "bcm2835-isp-stats2", ":"),
}
# A camera on the board's connector, by each of the three drivers that take
# one (raspberrypi/linux, rpi-6.18.y): the nodes each registers, only once it
# has a sensor, and their `device_caps`. None seen on a real board.
CSI, CFE = f"{SOC}/3f801000.csi", "sys/devices/platform/axi/1f00128000.csi"
CAMERA_NODES = {
    # drivers/media/platform/bcm2835/bcm2835-unicam.c: up to the Pi 4.
    "unicam": {"video0": (CSI, "platform", "unicam-image", ":capture:"),
               "video1": (CSI, "platform", "unicam-embedded", ":")},
    # drivers/staging/vc04_services/bcm2835-camera: the firmware's, older.
    "firmware": {"video0": (f"{VIDEO}/bcm2835-camera", "vchiq-bus", "camera0",
                            ":capture:video_overlay:")},
    # drivers/media/platform/raspberrypi/rp1-cfe/cfe.c: the Pi 5.
    "rp1": {"video0": (CFE, "platform", "rp1-cfe-csi2_ch0", ":capture:"),
            "video4": (CFE, "platform", "rp1-cfe-fe_image0", ":capture:"),
            "video7": (CFE, "platform", "rp1-cfe-fe_config", ":")},
}
for _nodes in (VIDEO_NODES, *CAMERA_NODES.values()):
    for _node, (_device, _bus, _name, _can) in _nodes.items():
        LINKS[f"{_device}/video4linux/{_node}/device"] = _device
        LINKS[f"{_device}/subsystem"] = f"sys/bus/{_bus}"
PI_COMPATIBLE = ("raspberrypi,3-model-b-plus", "brcm,bcm2837")
CORTEX_A53, CORTEX_A55, CORTEX_A76 = (0x41, 0xD03), (0x41, 0xD05), (0x41, 0xD0B)


def cpuinfo(cores, tail: str = "") -> str:
    """`/proc/cpuinfo` with these (implementer, part), in order."""
    return "".join(
        f"processor\t: {cpu}\nBogoMIPS\t: 38.40\nFeatures\t: fp asimd evtstrm crc32 cpuid\n"
        f"CPU implementer\t: 0x{implementer:02x}\nCPU architecture: 8\nCPU variant\t: 0x0\n"
        f"CPU part\t: 0x{part:03x}\nCPU revision\t: 4\n\n"
        for cpu, (implementer, part) in enumerate(cores)) + tail


def device_tree(model=PI_MODEL, compatible=PI_COMPATIBLE, serial=SERIAL) -> dict:
    """The device tree's files, and `/proc/device-tree`, the link to them."""
    base = "sys/firmware/devicetree/base"
    files = {
        # Of this one unit, and nothing Silux reads: they must stay out.
        f"{base}/chosen/bootargs": f"smsc95xx.macaddr={MAC.upper()} root=/dev/mmcblk0p2\0",
        f"{base}/soc/usb@7e980000/ethernet@1/local-mac-address":
            bytes.fromhex(MAC.replace(":", "")),
    }
    if model is not None:
        files[f"{base}/model"] = model + "\0"
    if compatible is not None:
        files[f"{base}/compatible"] = "".join(f"{name}\0" for name in compatible)
    if serial is not None:
        files[f"{base}/serial-number"] = serial + "\0"
    return files


def cpus(cores, capacities=None, sizes: bool = True) -> dict:
    """The processor's folders in sysfs."""
    base = "sys/devices/system/cpu"
    span = f"0-{len(cores) - 1}\n"
    files = {f"{base}/{name}": span for name in ("online", "possible", "present")}
    files[f"{base}/cpufreq/boost"] = "0\n"
    for cpu in range(len(cores)):
        here = f"{base}/cpu{cpu}"
        files |= {
            f"{here}/topology/core_id": f"{cpu}\n",
            f"{here}/topology/physical_package_id": "0\n",
            f"{here}/topology/thread_siblings_list": f"{cpu}\n",
            f"{here}/topology/core_cpus_list": f"{cpu}\n",
            f"{here}/cpufreq/cpuinfo_min_freq": "600000\n",
            f"{here}/cpufreq/cpuinfo_max_freq": "1400000\n",
            f"{here}/cpufreq/scaling_max_freq": "1400000\n",
            f"{here}/cpufreq/scaling_cur_freq": "600000\n",
            f"{here}/cpufreq/scaling_driver": "cpufreq-dt\n",
            f"{here}/cpufreq/scaling_governor": "ondemand\n",
            # cpufreq-dt's switch, with no frequency for it to add.
            f"{here}/cpufreq/boost": "0\n",
            f"{here}/cpufreq/scaling_boost_frequencies": "\n",
        }
        if capacities is not None:
            files[f"{here}/cpu_capacity"] = f"{capacities[cpu]}\n"
        # The levels an ARM core says itself; their size, only with `sizes`,
        # as the kernel leaves the file out when it doesn't know it
        # (drivers/base/cacheinfo.c, cache_default_attrs_is_visible).
        for index, (level, kind, shared) in enumerate((
                (1, "Data", f"{cpu}\n"), (1, "Instruction", f"{cpu}\n"), (2, "Unified", span))):
            cache = f"{here}/cache/index{index}"
            files |= {f"{cache}/level": f"{level}\n", f"{cache}/type": f"{kind}\n",
                      f"{cache}/shared_cpu_list": shared}
            if sizes:
                files[f"{cache}/size"] = ("512K\n" if level == 2 else "32K\n")
    return files


def system(host: str = "raspberrypi") -> dict:
    """What any Linux has, with a Raspberry Pi OS's names."""
    return {
        "proc/sys/kernel/hostname": host + "\n",
        "proc/cmdline": f"smsc95xx.macaddr={MAC.upper()} console=tty1 rootwait\n",
        "proc/meminfo": "MemTotal:         944000 kB\nMemFree:          500000 kB\n"
                        "MemAvailable:     700000 kB\nSwapTotal:             0 kB\n"
                        "SwapFree:              0 kB\n",
        "proc/stat": "cpu  100 0 100 9000 0 0 0 0 0 0\nbtime 1700000000\n",
        "proc/uptime": "1000.00 3900.00\n",
        "proc/loadavg": "0.10 0.10 0.10 1/100 1000\n",
        "proc/version": "Linux version 6.18.0-v8 (gcc) #1 SMP PREEMPT\n",
        "etc/os-release": 'ID=debian\nNAME="Debian GNU/Linux"\nVERSION_ID="13"\n'
                          'PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\n',
        "sys/class/hwmon/hwmon0/name": "cpu_thermal\n",
        "sys/class/hwmon/hwmon0/temp1_input": "48312\n",
    }


def video(nodes: dict) -> dict:
    """The files of these video nodes and udev's record of each."""
    files = {}
    for node, (device, bus, name, can) in nodes.items():
        here, number = f"{device}/video4linux/{node}", node.removeprefix("video")
        files |= {f"{here}/name": name + "\n", f"{here}/dev": f"81:{number}\n",
                  f"sys/bus/{bus}/uevent": "",
                  f"run/udev/data/c81:{number}":
                      f"E:ID_V4L_VERSION=2\nE:ID_V4L_PRODUCT={name}\n"
                      f"E:ID_V4L_CAPABILITIES={can}\n"}
    return files


class Link(str):
    """A file that is a link: to this path of the machine's."""


THERMAL = "sys/devices/virtual/thermal"


def zone(number: int, kind: str, celsius: float | None, trips=(), brakes=()) -> dict:
    """A thermal zone (drivers/thermal/thermal_sysfs.c, 7.4): its probe, its
    trip points, as (type, °C), and what cools it, as (trip, cooling device)."""
    here = f"{THERMAL}/thermal_zone{number}"
    files = {f"{here}/type": kind + "\n"}
    if celsius is not None:
        files[f"{here}/temp"] = f"{celsius * 1000:.0f}\n"
    for index, (what, limit) in enumerate(trips):
        files |= {f"{here}/trip_point_{index}_type": what + "\n",
                  f"{here}/trip_point_{index}_temp": f"{limit * 1000:.0f}\n"}
    for index, (trip, cooler) in enumerate(brakes):
        files |= {f"{here}/cdev{index}_trip_point": f"{trip}\n",
                  f"{here}/cdev{index}": Link(f"{THERMAL}/cooling_device{cooler}")}
    return files


def devfreq(device: str, hz: int, steps) -> dict:
    """A device's clock (Documentation/ABI/testing/sysfs-class-devfreq, 7.4):
    a folder under it with its own name."""
    name = pathlib.PurePosixPath(device).name
    here = f"{device}/devfreq/{name}"
    return {f"{here}/cur_freq": f"{hz}\n", f"{here}/device": Link(device),
            f"{here}/available_frequencies": " ".join(map(str, steps)) + "\n",
            f"sys/class/devfreq/{name}": Link(here)}


def cooler(number: int, kind: str, state: int = 0) -> dict:
    here = f"{THERMAL}/cooling_device{number}"
    return {f"{here}/type": kind + "\n", f"{here}/cur_state": f"{state}\n",
            f"{here}/max_state": "5\n"}


def devices() -> dict:
    """The Pi's own: its two network cards, one on USB, its graphics and its
    SD card."""
    card, disk = f"{SOC}/3f202000.mmc/mmc_host/mmc0/mmc0:aaaa", LINKS["sys/block/mmcblk0"]
    files = {
        f"{USB}/serial": USB_CONTROLLER + "\n", f"{USB}/idVendor": "1d6b\n",
        f"{USB}/idProduct": "0002\n", f"{USB}/bDeviceClass": "09\n", f"{USB}/speed": "480\n",
        "sys/class/net/lo/address": "00:00:00:00:00:00\n", "sys/class/net/lo/type": "772\n",
        f"{SOC}/soc:gpu/drm/card0/dev": "226:0\n",
        f"{SOC}/soc:gpu/drm/renderD128/dev": "226:128\n",
        "sys/firmware/devicetree/base/soc/gpu/compatible": "brcm,bcm2835-vc4\0",
        "sys/bus/platform/drivers/vc4-drm/uevent": "",
        f"{card}/type": "SD\n", f"{card}/name": "SN64G\n",
        f"{card}/manfid": "0x000003\n", f"{card}/oemid": "0x5344\n", f"{card}/fwrev": "0x6\n",
        "sys/firmware/devicetree/base/soc/mmc@7e202000/compatible": "brcm,bcm2835-sdhost\0",
        f"{SOC}/soc:firmware/raspberrypi-hwmon/hwmon/hwmon1/name": "rpi_volt\n",
        f"{SOC}/soc:firmware/raspberrypi-hwmon/hwmon/hwmon1/in0_lcrit_alarm": "0\n",
        f"{disk}/size": "124735488\n", f"{disk}/queue/rotational": "0\n",
        f"{disk}/removable": "0\n", f"{disk}/dev": "179:0\n",
    }
    files |= video(VIDEO_NODES)
    # The wired card is a USB device soldered to the board: the device tree has
    # a node for it. The wireless one hangs from an SD bus, by two numbers: a
    # real 3 B+'s, which aren't its chip's.
    lan, wifi = f"{USB}/1-1/1-1.1/1-1.1.1", LINKS["sys/class/net/wlan0"].split("/net/")[0]
    files |= {
        f"{USB}/1-0:1.0/bInterfaceClass": "09\n",
        f"{USB}/1-0:1.0/driver": Link("sys/bus/usb/drivers/hub"),
        "sys/bus/usb/drivers/hub/uevent": "",
        "sys/bus/usb/devices/1-0:1.0": Link(f"{USB}/1-0:1.0"),
        "sys/bus/usb/devices/1-1.1.1": Link(lan),
        f"{lan}/idVendor": "0424\n", f"{lan}/idProduct": "7800\n",
        f"{lan}/bDeviceClass": "ff\n", f"{lan}/speed": "480\n",
        f"{lan}/of_node": Link("sys/firmware/devicetree/base/soc/usb@7e980000/ethernet@1"),
        f"{lan}/1-1.1.1:1.0/bInterfaceClass": "ff\n",
        f"{lan}/1-1.1.1:1.0/driver": Link("sys/bus/usb/drivers/lan78xx"),
        "sys/bus/usb/drivers/lan78xx/uevent": "",
        f"{LINKS['sys/class/net/eth0']}/device": Link(f"{lan}/1-1.1.1:1.0"),
        f"{wifi}/vendor": "0x02d0\n", f"{wifi}/device": "0xa9a6\n",
        f"{wifi}/subsystem": Link("sys/bus/sdio"), "sys/bus/sdio/uevent": "",
        f"{wifi}/driver": Link("sys/bus/sdio/drivers/brcmfmac"),
        "sys/bus/sdio/drivers/brcmfmac/uevent": "",
        f"{LINKS['sys/class/net/wlan0']}/device": Link(wifi),
    }
    for name, mac, state in (("eth0", MAC, "down"), ("wlan0", WIFI_MAC, "up")):
        here = LINKS[f"sys/class/net/{name}"]
        files |= {f"{here}/address": mac + "\n", f"{here}/operstate": state + "\n",
                  f"{here}/type": "1\n"}
    return files


def raspberry_pi(host: str = "raspberrypi", serial: str = SERIAL) -> dict:
    cores = [CORTEX_A53] * 4
    tail = f"Revision\t: a020d3\nSerial\t\t: {serial}\nModel\t\t: {PI_MODEL}\n"
    return {"proc/cpuinfo": cpuinfo(cores, tail), **device_tree(serial=serial),
            **cpus(cores, [1024] * 4), **system(host), **devices()}


def le_potato() -> dict:
    """A Libre Computer AML-S905X-CC, «Le Potato», with a mainline kernel:
    nobody's, and nothing of it seen on one. From its device tree
    (arch/arm64/boot/dts/amlogic/meson-gxl-s905x-libretech-cc.dts, 7.4), and
    what the drivers it names register: graphics in two devices, lima's with
    a render node (drivers/gpu/drm/lima/lima_drv.c) and meson's with none
    (drivers/gpu/drm/meson/meson_drv.c), in either order; no low-voltage
    alarm; its wired card in the chip, not on USB; and a USB controller named
    by a number, with a pen drive in it."""
    cores = [CORTEX_A53] * 4
    files = {"proc/cpuinfo": cpuinfo(cores), **device_tree(
        "Libre Computer AML-S905X-CC",
        ("libretech,aml-s905x-cc", "amlogic,s905x", "amlogic,meson-gxl")),
        **cpus(cores), **system("lepotato"),
        "sys/bus/platform/drivers/meson-drm/uevent": "",
        "sys/bus/platform/drivers/lima/uevent": "",
        "sys/firmware/devicetree/base/soc/vpu@d0100000/compatible": "amlogic,meson-gxl-vpu\0",
        "sys/firmware/devicetree/base/soc/apb@d0000000/gpu@c0000/compatible":
            "amlogic,meson-gxl-mali\0arm,mali-450\0",
        f"{VPU}/drm/card0/dev": "226:0\n", f"{MALI}/drm/card1/dev": "226:1\n",
        f"{MALI}/drm/renderD128/dev": "226:128\n",
        # Its clocks, from meson-gx-mali450.dtsi; and suspended, as lima leaves
        # it 200 ms after each frame.
        **devfreq(MALI, 125_000_000, (125_000_000, 250_000_000, 285_714_285, 400_000_000,
                                      500_000_000, 666_666_666, 744_000_000)),
        f"{MALI}/power/runtime_status": "suspended\n",
        f"{MAC_IN_THE_CHIP}/net/end0/address": MAC + "\n",
        f"{MAC_IN_THE_CHIP}/net/end0/operstate": "up\n",
        f"{MAC_IN_THE_CHIP}/net/end0/type": "1\n",
        f"{MAC_IN_THE_CHIP}/net/end0/device": Link(MAC_IN_THE_CHIP),
        # The chip its cable goes to: inside too (drivers/net/phy/meson-gxl.c).
        f"{MAC_IN_THE_CHIP}/net/end0/phydev": Link(f"{MAC_IN_THE_CHIP}/mdio_bus/phy"),
        f"{MAC_IN_THE_CHIP}/mdio_bus/phy/driver":
            Link("sys/bus/mdio_bus/drivers/Meson GXL Internal PHY"),
        "sys/bus/mdio_bus/drivers/Meson GXL Internal PHY/uevent": "",
        # Its processor's zone, from meson-gx.dtsi, fed by a hwmon chip that
        # isn't named after it (drivers/hwmon/scpi-hwmon.c).
        **zone(0, "cpu-thermal", 51.0,
               (("passive", 80), ("hot", 90), ("critical", 110)), ((0, 0), (1, 0))),
        **cooler(0, "cpufreq-cpu0"),
        "sys/class/hwmon/hwmon0/name": "scpi_sensors\n",
        "sys/class/hwmon/hwmon0/temp1_input": "51000\n",
        "sys/class/hwmon/hwmon0/temp1_label": "aml_thermal\n",
        "sys/firmware/devicetree/base/soc/usb@c9000000/compatible": "snps,dwc3\0",
        f"{XHCI_HUB}/serial": XHCI + "\n", f"{XHCI_HUB}/idVendor": "1d6b\n",
        f"{XHCI_HUB}/idProduct": "0003\n", f"{XHCI_HUB}/bDeviceClass": "09\n",
        f"{XHCI_HUB}/speed": "5000\n",
        f"{XHCI_HUB}/2-1/serial": STICK_SERIAL + "\n", f"{XHCI_HUB}/2-1/idVendor": "0781\n",
        f"{XHCI_HUB}/2-1/idProduct": "5581\n", f"{XHCI_HUB}/2-1/bDeviceClass": "00\n",
        f"{XHCI_HUB}/2-1/speed": "480\n"}
    return {name: text.replace("cpufreq-dt", "scpi-cpufreq") if type(text) is str else text
            for name, text in files.items()}


OPENGL = {"renderer": "VC4 V3D 2.1", "vendor": "Broadcom", "version": "2.1 Mesa 26.2.8",
          "glsl": "1.20"}
# lima's: src/gallium/drivers/lima/lima_screen.c, Mesa 26.2.
OPENGL_LIMA = {**OPENGL, "renderer": "Mali450", "vendor": "Mesa"}


def write(folder: pathlib.Path, files: dict, machine: str = "aarch64",
          opengl: dict = OPENGL) -> pathlib.Path:
    """`files` as a dump `volcado.mounted` accepts."""
    folder.mkdir(exist_ok=True)
    for name, content in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, Link):
            path.symlink_to(os.path.relpath(folder / content, path.parent))
            continue
        path.write_bytes(content if isinstance(content, bytes) else content.encode())
    if (folder / "sys/firmware/devicetree/base").is_dir():
        (folder / "proc").mkdir(exist_ok=True)
        os.symlink("../sys/firmware/devicetree/base", folder / "proc/device-tree")
    nodes = {f"sys/class/video4linux/{path.name}": str(path.relative_to(folder))
             for path in folder.glob("sys/devices/**/video4linux/video*")}
    nodes |= {f"sys/class/thermal/{path.name}": f"{THERMAL}/{path.name}"
              for path in folder.glob(f"{THERMAL}/*")}
    for path in folder.glob("sys/devices/**/drm/card*"):
        here = path.relative_to(folder)
        nodes[f"sys/class/drm/{path.name}"] = str(here)
        nodes[f"{here}/device"] = str(here.parent.parent)
    for link, target in {**LINKS, **nodes}.items():
        if (folder / target).is_dir():
            (folder / link).parent.mkdir(parents=True, exist_ok=True)
            os.symlink(os.path.relpath(folder / target, (folder / link).parent), folder / link)
    (folder / volcado.MANIFEST).write_text(
        json.dumps({"vacios": ["/sys/class/drm", "/sys/class/power_supply"],
                    "sin_leer": [], "ilegibles": []}))
    (folder / "grabado.json").write_text(json.dumps({"gpuapi": {"consultar": {
        "failed": {"opencl": "platforms", "vaapi": "initialize"},
        "opengl": opengl, "opencl": [], "vaapi": [], "vulkan": []}}, "plataforma": {
        "machine": machine,
        "uname": {"system": "Linux", "node": "raspberrypi", "release": "6.18.0-v8",
                  "version": "#1 SMP PREEMPT", "machine": machine}}}))
    return folder


@contextlib.contextmanager
def mounted(files: dict, machine: str = "aarch64", opengl: dict = OPENGL):
    """A made-up machine, mounted as a dump is."""
    with tempfile.TemporaryDirectory(prefix="silux-made-up-") as tmp:
        folder = write(pathlib.Path(tmp) / "machine", files, machine, opengl)
        with volcado.mounted(folder) as root:
            yield pathlib.Path(root)


def snapshot(files: dict, machine: str = "aarch64", opengl: dict = OPENGL):
    """What the Collector gives of a made-up machine: its first reading."""
    from silux.collector import Collector

    with mounted(files, machine, opengl):
        collector = Collector()
        try:
            return collector.snapshot()
        finally:
            collector.close()
