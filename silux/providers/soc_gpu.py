"""What the graphics inside an ARM chip publish while they work: how busy they
are, their clock, how hot they get and whether the heat holds them back.

Each driver gives a part, and all of it reads without permissions and without
waking them (Linux 7.4):

- v3d, a Raspberry Pi 4's and 5's: `gpu_stats`, how long each of its queues
  has been working since it started (drivers/gpu/drm/v3d/v3d_sysfs.c). Its
  clock, only its firmware knows.
- lima, panfrost, panthor and msm (Mali and Adreno): their clock, in the
  kernel's devfreq (Documentation/ABI/testing/sysfs-class-devfreq). How busy
  they are they only say of each program, and Silux doesn't look at those.
- vc4, up to the Raspberry Pi 3, and etnaviv: none of it.
"""

from __future__ import annotations

import dataclasses
import glob
import os
import re
from dataclasses import dataclass
from typing import Optional

from .. import sysroot
from ..i18n import _
from ..model import DeviceKind, GpuClocks
from ..uevents import DeviceChanges, Discovery
from . import devicetree
from .base import Draft, Provider, frozen_gpu, read_int, read_text
from .drm import SYS_DRM
from .thermal_zones import numbered

DEVFREQ = "/sys/class/devfreq"
# The graphics' thermal zone, by its name: «gpu-thermal», «gpuss-0-thermal».
_GPU_ZONE = re.compile(r"(?:gpu|g3d|mali)[\w-]*[-_]thermal$")
HEAT = "gpu.throttle.heat"


@dataclass(frozen=True, slots=True)
class Files:
    """Where one card's figures are; empty, those its driver doesn't give."""

    stats: str = ""
    clock: str = ""
    lowest_hz: Optional[int] = None
    highest_hz: Optional[int] = None
    brakes: tuple[str, ...] = ()


def _devfreq_of(device: str) -> str:
    """The folder of a card's clock: under its device or, as on a Snapdragon,
    whose card is the display's, the one the device tree calls a GPU's."""
    for folder in sorted(glob.glob(os.path.join(sysroot.path(device), "devfreq", "*"))):
        return sysroot.unrooted(folder)
    theirs = []
    for folder in sorted(glob.glob(os.path.join(sysroot.path(DEVFREQ), "*"))):
        try:
            node = os.path.basename(os.readlink(os.path.join(folder, "device", "of_node")))
        except OSError:
            continue
        if node.startswith("gpu@"):
            theirs.append(sysroot.unrooted(folder))
    return theirs[0] if len(theirs) == 1 else ""


def _files(node: str) -> Files:
    device = f"{SYS_DRM}/{node}/device"
    stats = f"{device}/gpu_stats"
    folder = _devfreq_of(device)
    clocks = sorted(int(hz) for hz in (read_text(f"{folder}/available_frequencies") or "").split()
                    if hz.isdigit()) if folder else []
    name = os.path.basename(folder)
    return Files(
        stats=stats if read_text(stats) else "",
        clock=f"{folder}/cur_freq" if folder else "",
        lowest_hz=clocks[0] if clocks else None, highest_hz=clocks[-1] if clocks else None,
        # What lowers its clock when it heats up, by the name the kernel gives
        # it (drivers/thermal/devfreq_cooling.c).
        brakes=tuple(f"{cooler}/cur_state" for cooler, kind in numbered("cooling_device")
                     if name and kind == f"devfreq-{name}"))


def queues(text: str) -> dict[str, tuple[int, int]]:
    """v3d's `gpu_stats`: of each queue, the moment and how long it has been
    working, both in nanoseconds."""
    found = {}
    for line in text.splitlines()[1:]:
        fields = line.split()
        if len(fields) == 4 and fields[1].isdigit() and fields[3].isdigit():
            found[fields[0]] = int(fields[1]), int(fields[3])
    return found


def busiest(before: dict[str, tuple[int, int]], now: dict[str, tuple[int, int]]
            ) -> Optional[float]:
    """How much of the time between two readings the busiest queue worked:
    they work at the same time, so adding them up would go past 100 %."""
    shares = [100 * (now[name][1] - before[name][1]) / elapsed for name in now
              if name in before and (elapsed := now[name][0] - before[name][0]) > 0]
    return round(min(max(max(shares), 0.0), 100.0), 1) if shares else None


class SocGraphics(Provider):
    """After `GpuState`, whose files these drivers don't have, and
    `ThermalZones`, which read how hot they are."""

    name = "soc-graphics"
    provides = "gpus.load"

    def __init__(self, changes: Optional[DeviceChanges] = None) -> None:
        self._found: dict[str, Discovery] = {}
        self._changes = changes
        self._before: dict[str, dict[str, tuple[int, int]]] = {}

    def available(self) -> bool:
        return devicetree.is_described() and os.path.isdir(sysroot.path(SYS_DRM))

    def collect(self, draft: Draft) -> None:
        drawing = [gpu for gpu in draft.gpus
                   if gpu.get("on_soc") and not gpu.get("display_only") and gpu.get("drm_node")]
        for gpu in drawing:
            node = gpu["drm_node"]
            if node not in self._found:
                self._found[node] = Discovery(self._changes, ("drm", "devfreq", "thermal"),
                                              lambda node=node: _files(node))
            self._read(gpu, node, self._found[node].get())
        if len(drawing) == 1:
            self._heat(draft, drawing[0])

    def _read(self, gpu: dict, node: str, files: Files) -> None:
        if files.stats:
            gpu["usage_published"] = True
            now = queues(read_text(files.stats) or "")
            gpu["busy_percent"] = busiest(self._before.get(node, {}), now)
            self._before[node] = now
        if files.clock and (hz := read_int(files.clock)) is not None:
            gpu["clocks"] = dataclasses.replace(
                gpu.get("clocks") or GpuClocks(), core_hz=hz,
                core_min_hz=files.lowest_hz, core_max_hz=files.highest_hz)
        states = [state for file in files.brakes if (state := read_int(file)) is not None]
        if states:
            gpu["throttled"] = any(states)
            gpu["throttle_reasons"] = (HEAT,) if any(states) else ()

    @staticmethod
    def _heat(draft: Draft, gpu: dict) -> None:
        """Its zones' temperatures, the hottest on its page, and all of them
        under its name among the sensors."""
        from ..render import gpu_name

        places = [index for index, sensor in enumerate(draft.sensors)
                  if _GPU_ZONE.match(sensor.chip_label or "") and not sensor.placeholder]
        if not places:
            return
        hottest = max((draft.sensors[index] for index in places), key=lambda s: s.value)
        gpu["temp_c"] = round(hottest.value, 1)
        gpu["temp_high_c"], gpu["temp_critical_c"] = hottest.high, hottest.critical
        for index in places:
            draft.sensors[index] = dataclasses.replace(
                draft.sensors[index], device=gpu_name(frozen_gpu(gpu)),
                device_kind=DeviceKind.GPU, device_key=f"gpu-index:{gpu.get('index', 0)}",
                label=_("gpu.tile.temp") if len(places) == 1 else draft.sensors[index].label)
