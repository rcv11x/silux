"""Sensors derived from data already read.

Clocks, per-core usage and the power breakdown come from CPUID, cpufreq,
/proc/stat and RAPL rather than a hwmon chip, but in a sensor tree they are
the same kind of thing (changing values worth tracking with their minimum
and maximum), so they are reshaped here to match, as HWiNFO does under the
processor's node.

Runs last on purpose: it only reshapes what others collected and opens no
file.
"""

from __future__ import annotations

import dataclasses
import re
from typing import Optional

from .. import amdgpu, render
from ..i18n import _
from ..model import DeviceKind, Gpu, Need, Sensor, SensorKind, short_brand, thread_name
from ..processors import numbers as processor_numbers
from .base import Draft, Provider, frozen_gpu, several_processors
from .hwmon import coretemp_dies

# Rounded to one decimal, 0.845 V becomes 0.8 and says nothing: each kind
# has its own precision.
DECIMALS = {SensorKind.VOLTAGE: 3, SensorKind.TEMPERATURE: 1, SensorKind.CLOCK: 1,
             SensorKind.USAGE: 1, SensorKind.MEMORY: 0, SensorKind.NETWORK: 1,
             SensorKind.DATA: 0}


# A thread's own sensors, and a processor's own power (`_power`), by their keys.
_THREADS_SENSOR = re.compile(r"^(?:usage|clock)/cpu(\d+)$")
_PROCESSORS_POWER = re.compile(r"^rapl-(\d+)/")


def _amd_apu(draft: Draft) -> bool:
    """Whether this is an AMD APU: an AMD processor with an integrated GPU
    on amdgpu. There, RAPL's package and amdgpu's PPT count the same chip
    two ways, and each «Package» is named by its source."""
    return (any(entry.get("vendor") == "AMD" for entry in draft.types.values())
            and any(gpu.get("integrated") and gpu.get("driver") == "amdgpu"
                    for gpu in draft.gpus))


def _mhz(hz: Optional[int]) -> Optional[float]:
    return round(hz / 1e6, 1) if hz else None


def _mebibytes(byte: Optional[int]) -> Optional[float]:
    return round(byte / 1024**2, 1) if byte else None


def _megabytes(byte: Optional[int]) -> Optional[float]:
    """Network totals, decimal like the Network page."""
    return round(byte / 1e6, 1) if byte else None


# The firmware's name for the rail amdgpu labels «vddgfx» on most APUs
# (`Voltage[2]; //[mV] indices: VDDCR_VDD, VDDCR_SOC`, smu12_driver_if.h, 7.0).
VDD_RAIL = "VDDCR_VDD"

# The kernel names the power capping framework «intel-rapl» on AMD too.
RAPL_CHIP = "intel-rapl"

class DerivedSensors(Provider):
    name = "derived"
    provides = "sensors.derived"

    def collect(self, draft: Draft) -> None:
        self._shared_package(draft)
        self._power_from_rapl(draft)
        self._core_clock_over_the_interval(draft)
        self._memory_clock_as_graphics_shows_it(draft)
        self._apu_ppt_by_its_source(draft)
        self._chip_temperature_as_package(draft)
        self._rail_by_its_name(draft)
        self._renoir_as_it_is(draft)
        if not draft.types:
            # The GPUs may have data even without an identified processor.
            draft.sensors.extend(self._graphics(draft))
            return
        first = draft.types[next(iter(draft.types))]
        device = short_brand(first.get("brand"))

        draft.sensors.extend(self._power(draft, device))
        draft.sensors.extend(self._clocks(draft, device))
        draft.sensors.extend(self._usage(draft, device))
        draft.sensors.extend(self._graphics(draft))
        draft.sensors.extend(self._network(draft))
        self._by_processor(draft)

    @staticmethod
    def _by_processor(draft: Draft) -> None:
        """With several processors, each one's sensors under its own name, and
        under the machine's what is of all of them. Only where they hang: every
        key stays, and with it its history, its charts and its recordings."""
        if not several_processors(draft):
            return
        numbers = processor_numbers(draft.dies)
        zones = {device: numbers[die[0]]
                 for device, die in coretemp_dies(draft, draft.sensors).items()}
        brand = short_brand(draft.types[next(iter(draft.types))].get("brand"))
        names = [short_brand(name) for name in draft.brands] or [brand] * len(numbers)
        together = (" + ".join(names) if draft.brands
                    else render.many_processors(brand, len(numbers)))

        def whose(sensor: Sensor) -> Optional[int]:
            if sensor.chip == "coretemp":
                return zones.get(sensor.key.rpartition("/")[0])
            if thread := _THREADS_SENSOR.match(sensor.key):
                die = draft.dies.get(int(thread.group(1)))
                return numbers.get(die[0]) if die else None
            if own := _PROCESSORS_POWER.match(sensor.key):
                return int(own.group(1))
            return None

        for place, sensor in enumerate(draft.sensors):
            if sensor.device_key != "cpu":
                continue
            number = whose(sensor)
            draft.sensors[place] = (
                dataclasses.replace(sensor, device=together) if number is None
                else dataclasses.replace(
                    sensor, device_key=f"cpu:{number}",
                    device=_("sensor.of_processor").format(label=names[number - 1], n=number)))

    @staticmethod
    def _apu_ppt_by_its_source(draft: Draft) -> None:
        """On an AMD APU, the integrated graphics' PPT is «Package (PPT)»:
        beside it goes the processor's, RAPL's, as «Package (RAPL)», two
        counts of the same chip that needn't match (`_amd_apu`)."""
        DerivedSensors._drop_a_ppt_that_cant_be(draft)
        if not _amd_apu(draft):
            return
        integrated = {f"gpu:{gpu['pci_slot']}" for gpu in draft.gpus
                      if gpu.get("integrated") and gpu.get("pci_slot")}
        draft.sensors[:] = [
            dataclasses.replace(sensor, label=_("sensor.package.ppt"))
            if (sensor.chip == "amdgpu" and sensor.chip_label == "PPT"
                and sensor.kind is SensorKind.POWER and sensor.device_key in integrated)
            else sensor
            for sensor in draft.sensors]

    @staticmethod
    def _drop_a_ppt_that_cant_be(draft: Draft) -> None:
        """Some APUs' firmware gives the package's power in watts where the
        kernel expects milliwatts, and hwmon's comes out a thousand times
        lower: 0.1 W on a processor at 85. The firmware's table says it of
        its own field (`gpumetrics.Metrics.package_power_valid`), the one
        hwmon reads or, on 13.0.4, its average by the same firmware: never
        by how low the figure is."""
        wrong = {f"gpu:{gpu['pci_slot']}" for gpu in draft.gpus
                 if gpu.get("package_power_invalid") and gpu.get("pci_slot")}
        if wrong:
            draft.sensors[:] = [sensor for sensor in draft.sensors if not (
                sensor.chip == "amdgpu" and sensor.chip_label == "PPT"
                and sensor.kind is SensorKind.POWER and sensor.device_key in wrong)]

    @staticmethod
    def _rail_by_its_name(draft: Draft) -> None:
        """An APU's «vddgfx» that is the firmware's VDDCR_VDD
        (`amdgpu.gives_vddcr_vdd`) goes by that name."""
        keys = {f"gpu:{gpu['pci_slot']}" for gpu in draft.gpus
                if gpu.get("pci_slot") and frozen_gpu(gpu).gives_vddcr_vdd}
        if keys:
            draft.sensors[:] = [
                dataclasses.replace(sensor, label=VDD_RAIL)
                if sensor.gpu_core_rail and sensor.device_key in keys else sensor
                for sensor in draft.sensors]

    @staticmethod
    def _renoir_as_it_is(draft: Draft) -> None:
        """The memory of a Ryzen 4000 or 5000's graphics, whose clock amdgpu
        doesn't give (`amdgpu.is_renoir`), is the system's, so its rate is
        the modules', as the firmware's table says they run, where all agree."""
        renoir = [gpu for gpu in draft.gpus if frozen_gpu(gpu).is_renoir]
        if not renoir:
            return
        # The speed set, not the one a module is sold at.
        speeds = {module.configured_mts for module in draft.modules if module.populated}
        rate = speeds.pop() if len(speeds) == 1 else None
        for gpu in renoir:
            memory = gpu.get("memory")
            if memory is None:
                continue
            gpu["memory"] = dataclasses.replace(
                memory, data_rate_hz=rate * 1_000_000 if rate else None,
                bandwidth_bytes=rate * 1_000_000 * memory.bus_bits // 8
                if rate and memory.bus_bits else None)

    @staticmethod
    def _chip_temperature_as_package(draft: Draft) -> None:
        """An APU whose driver reads the whole chip's register
        (`temp_is_the_chips`) measures the package, the processor's part too:
        its channel is «Paquete», not amdgpu's «edge» (a Raven's «Borde») nor
        radeon's unlabelled temp1 («Temperatura 1»). Only the name changes:
        the key stays, for the minimums kept and for `--get`."""
        gpus = [gpu for gpu in map(frozen_gpu, draft.gpus) if gpu.temp_is_the_chips]
        if not gpus:
            return
        draft.sensors[:] = [
            dataclasses.replace(sensor, label=_("sensor.package"), unnamed=False)
            if sensor.reads_the_whole_chip(gpus) else sensor
            for sensor in draft.sensors]

    @staticmethod
    def _core_clock_over_the_interval(draft: Draft) -> None:
        """A GPU core's clock in Sensors is the one Graphics shows: over the
        interval, where it was read between samples, not hwmon's last
        instant."""
        clocks = {f"gpu:{gpu['pci_slot']}": gpu["clocks"].core_hz for gpu in draft.gpus
                  if gpu.get("pci_slot") and gpu.get("clocks") is not None
                  and gpu["clocks"].core_hz is not None}
        draft.sensors[:] = [
            dataclasses.replace(sensor, value=clocks[sensor.device_key] / 1e6)
            if sensor.gpu_core_clock and sensor.device_key in clocks else sensor
            for sensor in draft.sensors]

    @staticmethod
    def _memory_clock_as_graphics_shows_it(draft: Draft) -> None:
        """A GPU memory's clock in Sensors is the one Graphics shows: an
        AMD's GDDR6 as GPU-Z writes it, twice what hwmon gives."""
        scales = {f"gpu:{gpu['pci_slot']}": frozen_gpu(gpu).memory_clock_scale
                  for gpu in draft.gpus if gpu.get("pci_slot")}
        draft.sensors[:] = [
            dataclasses.replace(sensor, value=sensor.value * scales[sensor.device_key])
            if sensor.gpu_memory_clock and scales.get(sensor.device_key, 1) != 1 else sensor
            for sensor in draft.sensors]

    @staticmethod
    def _power_from_rapl(draft: Draft) -> None:
        """An Intel GPU inside the processor gets its power from RAPL's PP1.
        Without RAPL, its page said nothing of why: it says so, with RAPL's
        reason. Missing for permissions, the padlock already says it."""
        rapl = next((n for n in draft.notes if n.path == "cpu.power"), None)
        if rapl is None or rapl.need is Need.ROOT:
            return
        for index, gpu in enumerate(draft.gpus):
            where = Gpu(vendor=gpu.get("vendor"), vendor_id=gpu.get("vendor_id"),
                        device_id=gpu.get("device_id"), integrated=gpu.get("integrated"))
            if (gpu.get("power_w") is None and where.built_in == "cpu"
                    and gpu.get("vendor") == "Intel"):
                draft.note(f"gpus.{index}.power_w", rapl.need, _("gpu.power.rapl.note"),
                           rapl.message)

    @staticmethod
    def _shared_package(draft: Draft) -> None:
        """An Intel GPU inside the processor has no temperature sensor (i915
        and xe only register hwmon for discrete cards), so it gets the
        package's, labelled as shared with the CPU. It never becomes its
        `temp_c`, so neither Sensors nor the alerts mistake it for the GPU's.
        Without a package sensor it has none, and says so. One in the
        chipset shares nothing with the processor's package."""
        degrees = draft.cpu_extra.get("package_sensor_temp_c")
        for index, gpu in enumerate(draft.gpus):
            if not (gpu.get("integrated") and gpu.get("no_temperature_sensor")
                    and gpu.get("temp_c") is None):
                continue
            where = Gpu(vendor=gpu.get("vendor"), vendor_id=gpu.get("vendor_id"),
                        device_id=gpu.get("device_id"), integrated=gpu.get("integrated"))
            if where.built_in == "chipset":
                draft.note(f"gpus.{index}.temp_c", Need.HARDWARE, _("gpu.temp.chipset.note"),
                           detail=_("gpu.temp.detail.chipset"))
                continue
            gpu["package_temp_c"] = degrees
            if degrees is None:
                draft.note(f"gpus.{index}.temp_c", Need.HARDWARE, _("gpu.temp.none.note"),
                           detail=_("gpu.temp.detail"))
            else:
                draft.note(f"gpus.{index}.temp_c", Need.HARDWARE, _("gpu.temp.package.note"),
                           _("gpu.temp.package.why"), detail=_("gpu.temp.detail.package"))

    @staticmethod
    def _network(draft: Draft) -> list[Sensor]:
        """The rate of each interface that is up.

        Only those up: with Docker there can be fifteen idle virtual
        interfaces, and the tree gains nothing from them.
        """
        sensors: list[Sensor] = []
        for interface in draft.network:
            if not interface.up or interface.kind == "loopback":
                continue
            device = _("sensor.dev.net").format(chip=interface.name)
            traffic = interface.traffic
            fields = (
                ("rx", _("sensor.net.down"), SensorKind.NETWORK, traffic.rx_rate_bps, 0),
                ("tx", _("sensor.net.up"), SensorKind.NETWORK, traffic.tx_rate_bps, 1),
                ("rx_total", _("sensor.net.received"), SensorKind.DATA,
                 _megabytes(traffic.rx_bytes), 10),
                ("tx_total", _("sensor.net.sent"), SensorKind.DATA,
                 _megabytes(traffic.tx_bytes), 11),
            )
            for key, label, kind, value, order in fields:
                if value is None:
                    continue
                sensors.append(Sensor(
                    key=f"net/{interface.name}/{key}", chip="net", device=device,
                    device_key=f"net:{interface.name}",
                    device_kind=DeviceKind.NETWORK,
                    label=label, kind=kind,
                    value=round(float(value) / (1000 if kind is SensorKind.NETWORK else 1),
                                DECIMALS.get(kind, 1)),
                    order=order,
                ))
        return sensors

    @staticmethod
    def _graphics(draft: Draft) -> list[Sensor]:
        """The graphics card values that don't come from hwmon.

        A card's sensor chip gives temperatures, the fan and little else.
        Usage, used memory, firmware-only clocks and the regulators'
        temperatures come from the driver and its ioctl, and are just as
        worth tracking.
        """
        from ..render import fan_duty, gpu_name

        sensors: list[Sensor] = []
        for gpu in draft.gpus:
            # As every page names it.
            device = gpu_name(frozen_gpu(gpu))
            # The same key hwmon gives the card's chip: its PCI slot.
            device_key = (f"gpu:{gpu['pci_slot']}" if gpu.get("pci_slot")
                             else f"gpu-index:{gpu.get('index', 0)}")
            prefix = f"gpu{gpu.get('index', 0)}"
            clocks = gpu.get("clocks")
            memory = gpu.get("memory")

            fields: list[tuple[str, str, SensorKind, object, int]] = [
                ("busy", _("sensor.gpu.core"), SensorKind.USAGE,
                 gpu.get("busy_percent"), 0),
                ("mem_busy", _("sensor.gpu.mem"), SensorKind.USAGE,
                 gpu.get("memory_busy_percent"), 1),
                ("video_busy", _("sensor.gpu.video"), SensorKind.USAGE,
                 gpu.get("video_busy_percent"), 2),
                ("vr_gfx", _("sensor.gpu.vrgfx"), SensorKind.TEMPERATURE,
                 gpu.get("vr_gfx_c"), 10),
                ("vr_soc", _("sensor.gpu.vrsoc"), SensorKind.TEMPERATURE,
                 gpu.get("vr_soc_c"), 11),
                ("vr_mem", _("sensor.gpu.vrmem"), SensorKind.TEMPERATURE,
                 gpu.get("vr_memory_c"), 12),
                ("v_soc", "SoC", SensorKind.VOLTAGE, gpu.get("voltage_soc_v"), 20),
                ("v_mem", _("sensor.mem"), SensorKind.VOLTAGE,
                 gpu.get("voltage_memory_v"), 21),
                ("v_mem_phy", _("sensor.gpu.memphy"), SensorKind.VOLTAGE,
                 gpu.get("voltage_memory_phy_v"), 22),
                ("fan_pct", _("sensor.fan"), SensorKind.USAGE,
                 fan_duty(gpu.get("fan_rpm"), gpu.get("fan_percent")), 3),
                # An APU's graphics alone, beside the package's from hwmon.
                ("power_graphics", _("sensor.gpu.graphics"), SensorKind.POWER,
                 gpu.get("graphics_power_w"), 7),
            ]
            if gpu.get("driver") == "nvidia":
                # The proprietary driver has no hwmon: its temperature, power
                # and clocks reach the model only through NVML.
                fields += [
                    # NVML's GPU sensor is the die's (nvml.h): «Núcleo» is
                    # the core clock's name, two rows below.
                    ("temp", _("sensor.gpu.die"), SensorKind.TEMPERATURE,
                     gpu.get("temp_c"), 5),
                    ("power", _("sensor.power"), SensorKind.POWER, gpu.get("power_w"), 6),
                ]
                if clocks is not None:
                    fields += [
                        ("clk_core", _("sensor.gpucore"), SensorKind.CLOCK,
                         _mhz(clocks.core_hz), 30),
                        ("clk_mem", _("sensor.mem"), SensorKind.CLOCK,
                         _mhz(clocks.memory_hz), 33),
                    ]
                # Where there is no average but the clock itself, Graphics'
                # reading of it, under the key it has always had.
                memory_clock = (
                    (_("sensor.mem"), clocks.memory_hz)
                    if gpu.get("amd_family") in amdgpu.SMU13_APU_FAMILIES
                    else (_("sensor.mem.average"), frozen_gpu(gpu).memory_average_hz))
            if clocks is not None and gpu.get("on_soc"):
                # Nor do a chip's own: their clock is devfreq's (`soc_gpu`).
                fields.append(("clk_core", _("sensor.gpucore"), SensorKind.CLOCK,
                               _mhz(clocks.core_hz), 30))
            if clocks is not None:
                fields += [
                    ("clk_soc", "SoC", SensorKind.CLOCK, _mhz(clocks.soc_hz), 32),
                    ("clk_mem_avg", memory_clock[0], SensorKind.CLOCK, _mhz(memory_clock[1]), 31),
                ]
            if memory is not None:
                fields += [
                    ("vram_pct", _("sensor.vram"), SensorKind.USAGE,
                     memory.used_percent, 4),
                    ("vram_mb", _("sensor.vram"), SensorKind.MEMORY,
                     _mebibytes(memory.used_bytes), 40),
                    ("gtt_mb", _("sensor.gtt"), SensorKind.MEMORY,
                     _mebibytes(memory.gtt_used_bytes), 41),
                ]

            for key, label, kind, value, order in fields:
                if value is None:
                    continue
                sensors.append(Sensor(
                    key=f"{prefix}/{key}", chip="drm", device=device,
                    device_key=device_key,
                    device_kind=DeviceKind.GPU,
                    label=label, kind=kind,
                    value=round(float(value), DECIMALS.get(kind, 1)),
                    order=order,
                ))
        return sensors

    # -- internals ----------------------------------------------------------

    @staticmethod
    def _power(draft: Draft, device: str) -> list[Sensor]:
        power = draft.cpu_extra.get("power")
        if power is None:
            return []
        package = _("sensor.package.rapl") if _amd_apu(draft) else _("sensor.package")
        measured = [p for p in power.processors if p.package_w is not None]
        whole = _("cpu.power.together").format(n=len(measured)) if len(measured) > 1 else package
        fields = [
            ("rapl", power, "package_w", whole, 0),
            ("rapl", power, "core_w", _("sensor.cores"), 1),
            ("rapl", power, "uncore_w", "Uncore", 2),
            ("rapl", power, "graphics_w", _("sensor.igpu"), 2),
            ("rapl", power, "dram_w", "DRAM", 3),
        ]
        # And each processor's own, where there are several.
        for own in measured:
            fields += [(f"rapl-{own.number}", own, "package_w", package, 0),
                       (f"rapl-{own.number}", own, "core_w", _("sensor.cores"), 1),
                       (f"rapl-{own.number}", own, "dram_w", "DRAM", 3)]
        sensors = []
        for prefix, source, attribute, label, order in fields:
            value = getattr(source, attribute)
            if value is None:
                continue
            sensors.append(Sensor(
                key=f"{prefix}/{attribute}", chip=RAPL_CHIP, device=device,
                device_key="cpu",
                device_kind=DeviceKind.CPU,
                # No level from PL1 and PL2: the processor holds itself to
                # them, and reaching them under load is the turbo working, not
                # a warning. Being held back is told apart, with its reason.
                label=label, kind=SensorKind.POWER, value=value, order=order,
            ))
        return sensors

    @staticmethod
    def _clocks(draft: Draft, device: str) -> list[Sensor]:
        sensors = []
        for index, cpu in sorted(draft.logical.items()):
            frequency = cpu.get("freq_hz")
            at_rest = bool(cpu.get("clock_at_rest"))
            if frequency is None and not at_rest:
                continue
            last = cpu.get("last_clock_hz")
            sensors.append(Sensor(
                key=f"clock/cpu{index}", chip="cpufreq", device=device,
                device_key="cpu",
                device_kind=DeviceKind.CPU,
                label=thread_name(index), kind=SensorKind.CLOCK,
                value=round(frequency / 1e6, 1) if frequency else 0.0, order=index,
                at_rest=at_rest, last_value=round(last / 1e6, 1) if last else None,
            ))
        return sensors

    @staticmethod
    def _usage(draft: Draft, device: str) -> list[Sensor]:
        sensors = []
        total = draft.cpu_extra.get("usage_percent")
        if total is not None:
            sensors.append(Sensor(
                key="usage/total", chip="procfs", device=device,
                device_key="cpu",
                device_kind=DeviceKind.CPU,
                label=_("sensor.total"), kind=SensorKind.USAGE,
                value=total, order=-1,
            ))
        for index, cpu in sorted(draft.logical.items()):
            value = cpu.get("usage_percent")
            if value is None:
                continue
            sensors.append(Sensor(
                key=f"usage/cpu{index}", chip="procfs", device=device,
                device_key="cpu",
                device_kind=DeviceKind.CPU,
                label=thread_name(index), kind=SensorKind.USAGE,
                value=value, order=index,
            ))
        return sensors
