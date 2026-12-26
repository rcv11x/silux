"""MADE UP: ARM machines written by hand, not read from any.

No dump of an ARM machine exists yet. Until the Raspberry Pi 3 B+'s does,
these stand in for one, and they prove only that Silux handles what the
kernel's code says it writes. They don't prove what a real board publishes,
so nothing here goes in `tests/fixtures/equipos/` nor counts as a machine
Silux was tested on.

What each file looks like comes from the kernel, not from a board:
- `/proc/cpuinfo`: arch/arm64/kernel/cpuinfo.c, `c_show` (7.4); its last three
  lines, from the same file in raspberrypi/linux, rpi-6.18.y.
- `/proc/device-tree`: drivers/of/kobj.c (each property is a file with its raw
  bytes: a text ends in a NUL, a list has one after each).
- The Pi's names: bcm2710-rpi-3-b-plus.dts in raspberrypi/linux, rpi-6.18.y.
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
# The Raspberry Pi's prefix and that serial's last three bytes.
MAC = ":".join(("b8", "27", "eb", "b2", "c3", "d4"))
PI_MODEL = "Raspberry Pi 3 Model B+"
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


def cpus(cores, capacities=None) -> dict:
    """The processor's folders in sysfs."""
    base = "sys/devices/system/cpu"
    span = f"0-{len(cores) - 1}\n"
    files = {f"{base}/{name}": span for name in ("online", "possible", "present")}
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
        }
        if capacities is not None:
            files[f"{here}/cpu_capacity"] = f"{capacities[cpu]}\n"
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


def raspberry_pi(host: str = "raspberrypi", serial: str = SERIAL) -> dict:
    cores = [CORTEX_A53] * 4
    tail = f"Revision\t: a020d3\nSerial\t\t: {serial}\nModel\t\t: {PI_MODEL}\n"
    return {"proc/cpuinfo": cpuinfo(cores, tail), **device_tree(serial=serial),
            **cpus(cores, [1024] * 4), **system(host)}


def write(folder: pathlib.Path, files: dict, machine: str = "aarch64") -> pathlib.Path:
    """`files` as a dump `volcado.mounted` accepts."""
    folder.mkdir(exist_ok=True)
    for name, content in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode())
    if (folder / "sys/firmware/devicetree/base").is_dir():
        (folder / "proc").mkdir(exist_ok=True)
        os.symlink("../sys/firmware/devicetree/base", folder / "proc/device-tree")
    (folder / volcado.MANIFEST).write_text(
        json.dumps({"vacios": [], "sin_leer": [], "ilegibles": []}))
    (folder / "grabado.json").write_text(json.dumps({"plataforma": {
        "machine": machine,
        "uname": {"system": "Linux", "node": "raspberrypi", "release": "6.18.0-v8",
                  "version": "#1 SMP PREEMPT", "machine": machine}}}))
    return folder


@contextlib.contextmanager
def mounted(files: dict, machine: str = "aarch64"):
    """A made-up machine, mounted as a dump is."""
    with tempfile.TemporaryDirectory(prefix="silux-made-up-") as tmp:
        folder = write(pathlib.Path(tmp) / "machine", files, machine)
        with volcado.mounted(folder) as root:
            yield pathlib.Path(root)


def snapshot(files: dict, machine: str = "aarch64"):
    """What the Collector gives of a made-up machine: its first reading."""
    from silux.collector import Collector

    with mounted(files, machine):
        collector = Collector()
        try:
            return collector.snapshot()
        finally:
            collector.close()
