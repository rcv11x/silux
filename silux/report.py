"""Builds a pasteable report, for when someone reports a bug.

«The chart doesn't show» can't be diagnosed: it takes knowing the hardware,
the kernel, which data sources answered and which didn't. This module
produces all of that in Markdown, ready to paste into an issue or a forum.

Meant to be read by whoever sends it first: nothing is hidden. Serial
numbers and the machine's unique identifiers are replaced by a mark, since
a bug report doesn't need to know which exact machine is yours, and whoever
pastes it online shouldn't have to remember.
"""

from __future__ import annotations

import platform
import sys
from typing import Optional

from . import __version__, build_id, privacidad, render
from .i18n import in_spanish
from .model import Need, SensorKind, Snapshot

HIDDEN = "«omitido»"

NEED_REASONS = {
    Need.ROOT: "report.need.root",
    Need.DATABASE: "report.need.database",
    Need.HARDWARE: "report.need.hardware",
    Need.DRIVER: "report.need.driver",
    Need.PLATFORM: "report.need.platform",
    Need.ERROR: "report.need.error",
    Need.KERNEL: "report.need.kernel",
    Need.PACKAGE: "report.need.package",
}


def build(snapshot: Snapshot, anonymous: bool = True) -> str:
    """The whole report. `anonymous` covers what identifies the machine.

    Anonymous, the snapshot first goes through `privacidad.anonymize`, which
    decides what identifies someone: the machine's name doesn't live only in
    its field, and repeating that decision here is how it leaked through
    network names and the sensor tree. Each section's «omitted» marks stay,
    since they say something was covered instead of showing a fake value.
    """
    mounts = privacidad.mount_substitutes(snapshot) if anonymous else None
    host = privacidad.real_host(snapshot) if anonymous else None
    if anonymous:
        snapshot = privacidad.anonymize(snapshot)
    parts = [
        header(snapshot, anonymous),
        _processor(snapshot),
        _memory(snapshot),
        _board(snapshot, anonymous),
        _graphics(snapshot, anonymous),
        _storage(snapshot),
        _battery(snapshot),
        _network(snapshot, anonymous),
        _sensors(snapshot),
        cpu_test(),
        memory_test(),
        disk_test(mounts=mounts, host=host),
        diagnosis(snapshot),
    ]
    return "\n".join(part for part in parts if part).strip() + "\n"


# -- sections ----------------------------------------------------------------

def header(snapshot: Snapshot, anonymous: bool, translate=in_spanish,
            examples: bool = False) -> str:
    """The report's first lines. `translate` is the language: Spanish for
    the short report, the interface's for the full one. `examples`: the
    anonymized values look real, and the line saying so goes too."""
    t = translate
    system = snapshot.system
    qt = _qt_version()
    unknown = render.DASH
    # The desktop and the session, as far as they're known: «?» read as a
    # fault of the report.
    desktop = " · ".join(p for p in (system.desktop, system.session_type) if p)
    # A list and not a table: a key-value table has no header to give it,
    # and an empty one was the first thing the report showed.
    lines = [
        f"# {t('report.head.title')} {render.version(__version__)}"
        + (f" ({build_id()})" if build_id() else ""),
        "",
        f"- **{t('report.head.distro')}:** "
        f"{render.distribution(system.distribution, system.version_id) or unknown}",
        f"- **{t('report.head.kernel')}:** {system.kernel or unknown}",
        # What the kernel was built with: some distributions use clang and
        # most gcc, which changes what a machine looks like when something
        # goes odd.
        f"- **{t('report.head.built')}:** {system.kernel_build or unknown}",
        f"- **{t('report.head.arch')}:** {system.architecture or unknown}",
        f"- **{t('report.head.desktop')}:** {desktop or t('report.head.desktop.none')}",
        f"- **Init:** {system.init or unknown}",
        f"- **Python:** {platform.python_version()}",
        f"- **Qt (PySide6):** {qt or t('report.head.qt.none')}",
        f"- **{t('report.head.sources')}:** "
        f"{', '.join(sorted(snapshot.capabilities)) or t('report.head.sources.none')}",
        f"- **{t('report.head.from')}:** {_provenance(t)}",
        f"- **{t('report.head.permissions')}:** {_permissions(snapshot, t)}",
    ]
    if asked := _asked(snapshot, t):
        lines.append(f"- **{t('report.head.asked')}:** {asked}")
    # In the header, not the processor's section, because it isn't about the
    # processor: it changes how the whole file reads. Without this row, a VM's
    # report describes a virtual board and processor with nothing saying
    # there's no such machine.
    if virt := _hypervisor(snapshot, t):
        lines.append(f"- **{t('report.head.vm')}:** {virt}")
    # So too a container: its distribution is its own, its kernel, hardware
    # and sensors the host's.
    if system.container:
        lines.append(f"- **{t('report.head.container')}:** "
                     f"{render.container_name(system.container, t)}")
    if not anonymous and system.hostname:
        lines.append(f"- **{t('report.head.host')}:** {system.hostname}")
    if anonymous and examples:
        lines.append(f"- **{t('report.head.covered')}:** "
                     + t("report.head.covered.text").format(values=", ".join(EXAMPLE_VALUES)))
    return "\n".join(lines)


# What the anonymized full report writes in place of each identifier, as a
# reader can find it on its pages.
EXAMPLE_VALUES = (privacidad.HOST_NAME, privacidad.IPV4, privacidad.GATEWAY, privacidad.IPV6,
                  privacidad.MAC.rsplit(":", 1)[0] + ":…", privacidad.MOUNT.format(1) + "…",
                  privacidad.INTERFACE.format(1) + "…")


def _hypervisor(snapshot: Snapshot, translate=in_spanish) -> str:
    """Who's underneath, for the header. Empty on bare metal."""
    for cpu_type in snapshot.cpu.types:
        if cpu_type.in_virtual_machine:
            return cpu_type.hypervisor or translate("report.head.vm.unknown")
    return ""


def _processor(snapshot: Snapshot) -> str:
    cpu = snapshot.cpu
    if not cpu.types:
        return ""
    lines = ["", "## Procesador", ""]
    # On a hybrid, each core type is a block with the same brand repeated, so
    # the report listed two sections of cores and threads without saying
    # which was which or how many there are in all.
    if cpu.hybrid:
        lines += [
            f"**{cpu.types[0].brand or '?'}** — "
            f"{cpu.total_cores} núcleos · {cpu.total_threads} hilos",
            "",
        ]
    for cpu_type in cpu.types:
        clocks = cpu_type.clocks
        # As in the window's row: AMD's sheet where it gives it, and said so,
        # as the kernel's maximum beside it may go past it.
        fastest = render.has_top_ceiling(cpu.types, cpu_type)
        sheet = render.sheet_boost_hz(cpu_type) if fastest else None
        silicon = (in_spanish("cpu.clock.maxsilicon.sheet").format(clock=render.hz(sheet))
                   if sheet else render.hz(clocks.max_turbo_hz))
        with_cpuid = cpu_type.midr is None
        lines += [
            f"### {render.core_type_label(cpu_type, cpu.hybrid, in_spanish)}"
            if cpu.hybrid else f"**{cpu_type.brand or '?'}**",
            "",
            f"- Nombre en clave: {render.from_cpu_table(cpu_type.codename, in_spanish)}"
            + (f" · {render.from_cpu_table(cpu_type.technology, in_spanish)}"
               if with_cpuid or cpu_type.technology else ""),
            *([f"- Lanzamiento: {launch}"]
              if (launch := render.cpu_launch(cpu_type, in_spanish)) else []),
            *([f"- Encapsulado: {render.cpu_socket(cpu_type.socket, in_spanish)}"]
              if with_cpuid else []),
            *([f"- Nivel de x86-64: {level}"]
              if (level := render.x86_64_level(cpu_type)) else []),
            *([f"- Procesadores: {render.processors_name(cpu)}"] if cpu.processors > 1 else []),
            f"- Núcleos / hilos: {cpu_type.cores} / {cpu_type.threads}",
            *([f"- Virtualización: {virtualization}"]
              if (virtualization := render.virtualization(snapshot.platform, in_spanish)) else []),
            *([f"- Familia {render.dec(cpu_type.disp_family)} · "
               f"modelo {render.dec(cpu_type.disp_model)} · "
               f"stepping {render.dec(cpu_type.stepping)} · "
               f"firma {render.signature(cpu_type.signature)}",
               f"- Microcódigo: {render.microcode(cpu_type, in_spanish)}"]
              if with_cpuid else [f"- MIDR: {render.midr(cpu_type)}"]),
            *([f"- Direcciones físicas: {address}"]
              if (address := render.physical_addresses(cpu_type)) else []),
            f"- Relojes: base {render.hz(clocks.base_hz)} · "
            f"máx kernel {render.kernel_ceiling(clocks, in_spanish)} · "
            f"máx silicio {silicon} · "
            f"bus {render.hz(clocks.bus_hz, 0)}" if with_cpuid else
            # Without CPUID, only the ones somebody gives.
            "- Relojes: " + " · ".join(
                ([f"base {render.hz(clocks.base_hz)}"] if clocks.base_hz else [])
                + [f"máx kernel {render.kernel_ceiling(clocks, in_spanish)}"]
                + ([f"máx silicio {silicon}"] if clocks.max_turbo_hz else [])),
            f"- Driver: {clocks.driver or '—'} · {clocks.governor or '—'}",
            f"- Cachés: {_caches(cpu_type)}",
            "",
        ]
    return "\n".join(lines)


def _caches(cpu_type) -> str:
    if not cpu_type.caches:
        return "—"
    return " · ".join(
        f"{render.cache_label(cache)} {render.cache_size(cache.size_bytes)}"
        + (f" ×{cache.instances}" if cache.instances > 1 else "")
        for cache in cpu_type.caches
    )


def _memory(snapshot: Snapshot) -> str:
    memory = snapshot.system.memory
    lines = ["", "## Memoria", "",
              f"- Total: {render.size(memory.total_bytes)}"]

    # The controller's traffic is from one instant and that must be said: the
    # report is written with the machine doing anything, so a high number
    # here says nothing bad and a low one nothing good.
    if (traffic := snapshot.memory_traffic) is not None:
        parts = [f"lectura {render.rate(traffic.read_bytes_s)}",
                  f"escritura {render.rate(traffic.write_bytes_s)}"]
        if traffic.cpu_bytes_s is not None:
            parts.append(f"del procesador {render.rate(traffic.cpu_bytes_s)}")
        if traffic.processor is not None:
            parts.append(f"solo el procesador {traffic.processor}")
        lines.append("- Tráfico del controlador en este instante: "
                      + " · ".join(parts))
    if (array := snapshot.memory_array) is not None:
        detail = [f"{array.slots} ranuras" if array.slots else ""]
        if array.max_capacity_bytes:
            detail.append(f"hasta {render.size(array.max_capacity_bytes)}")
        if ecc := render.memory_error_correction(array.error_correction, in_spanish):
            detail.append(ecc)
        if any(detail):
            lines.append("- Placa: " + " · ".join(d for d in detail if d))

    if snapshot.modules:
        for module in snapshot.modules:
            lines.append(
                f"- {module.locator or '?'}: {render.size(module.size_bytes)} "
                f"{render.memory_type(module.type, in_spanish) or ''} "
                f"{render.memory_speed(module.running_mts) or ''} MT/s "
                f"{module.manufacturer or ''} {module.part_number or ''}".rstrip()
            )
    elif snapshot.not_on_this_platform("modules"):
        lines.append("- Detalle por módulo: no aplica (el firmware no tiene tabla SMBIOS)")
    else:
        lines.append("- Detalle por módulo: no leído (requiere permisos)")

    # The SPD is another source than DMI and says what DMI doesn't: who made
    # the chips as well as the module, the XMP profiles and the week of
    # manufacture. It goes apart because, when both are there, they complete
    # each other, and which one is missing is a datum in itself.
    for spd in snapshot.spd:
        parts = [f"- SPD {render.dec(spd.slot) if spd.slot is not None else '?'}:"]
        parts.append(spd.dram_type or spd.module_type or "?")
        if spd.capacity_bytes:
            parts.append(render.size(spd.capacity_bytes))
        for text in (render.maker(spd.manufacturer), spd.part_number):
            if text:
                parts.append(text)
        if spd.dram_manufacturer and spd.dram_manufacturer != spd.manufacturer:
            parts.append(f"chips {render.maker(spd.dram_manufacturer)}")
        if date := render.made(spd.manufactured_year, spd.manufactured_week, in_spanish):
            parts.append(f"fabricado {date}")
        if spd.ranks:
            parts.append(f"{spd.ranks} rangos")
        if spd.overclock_profiles:
            parts.append(f"{len(spd.overclock_profiles)} perfiles XMP/EXPO")
        read = [f"{'/'.join(names)}: {timing.speed_mts} MT/s {timing.summary} "
                f"{render.timing_voltage(timing, spd)}"
                for names, timing in render.spd_timings(spd) if timing is not spd.jedec]
        if read:
            parts.append(f"({'; '.join(read)})")
        lines.append(" ".join(parts))
    return "\n".join(lines)


def _board(snapshot: Snapshot, anonymous: bool) -> str:
    board = snapshot.board
    if board.named_by_device_tree:
        return _board_of_a_device_tree(board)
    return "\n".join([
        "", "## Placa base", "",
        f"- {render.board_name(board)}",
        f"- BIOS: {render.bios_summary(board)}",
        f"- Chipset: {_chipset(board)}",
        f"- Firmware: {render.firmware_type(board, in_spanish) or '—'} · arranque seguro: "
        f"{_secure_boot(board)} · TPM: {render.tpm(board, in_spanish)}",
        # Raw and all five, since the headline above comes from here and each
        # maker writes the machine's name wherever it likes. Without this, «I
        # get an odd name» meant asking for a separate dmidecode.
        f"- DMI de la placa: {board.vendor or '—'} · {board.name or '—'}"
        f" · versión {board.version or '—'}",
        f"- DMI del sistema: {board.system_vendor or '—'}"
        f" · nombre {board.system_name or '—'}"
        f" · versión {board.system_version or '—'}"
        f" · familia {board.system_family or '—'}",
        f"- Chasis: {in_spanish(board.chassis) if board.chassis else '—'}",
        # Raw too, and only where there is one.
        *([f"- Device tree: {' · '.join(board.device_tree)}"
           f" · SoC {render.soc(board) or '—'}"] if board.device_tree else []),
    ])


def _board_of_a_device_tree(board) -> str:
    """The board where the firmware gives no DMI: what the device tree says,
    and in one line what this kind of machine doesn't have."""
    uefi = render.firmware_type(board, in_spanish)
    return "\n".join([
        "", "## Placa base", "",
        f"- {render.board_name(board)}",
        f"- Device tree: {board.vendor or '—'} · {board.name or '—'}"
        f" · {' · '.join(board.device_tree)}",
        *([f"- SoC: {soc}"] if (soc := render.soc(board)) else []),
        *([f"- Firmware: {uefi} · arranque seguro: {_secure_boot(board)}"] if uefi else []),
        f"- TPM: {render.tpm(board, in_spanish)}",
        *([f"- Chasis: {in_spanish(board.chassis)}"] if board.chassis else []),
        "- No aplica (el firmware no tiene DMI): "
        + ("" if uefi else "BIOS, arranque seguro, ") + "chipset y DMI del sistema",
    ])


def _secure_boot(board) -> str:
    """«no» only when the firmware says it is off, as the window says it."""
    if board.legacy_bios:
        return "no (BIOS heredada)"
    if board.secure_boot is None:
        return in_spanish("board.unreadable") if board.firmware_uefi else "—"
    return "sí" if board.secure_boot else "no"


def _chipset(board) -> str:
    """The chipset and, next to it, what `pci.ids` says of bus 0's bridge.

    Both, because on AMD the second is «FCH LPC Bridge» on every board and
    the first comes from the board's name: if it fails, it shows from what.
    """
    if board.chipset and board.chipset_full and board.chipset_full not in board.chipset:
        return f"{board.chipset} ({board.chipset_full})"
    return board.chipset or board.chipset_full or "—"


def _graphics(snapshot: Snapshot, anonymous: bool) -> str:
    if not snapshot.gpus:
        return "\n## Gráficos\n\nNo se detectó ninguna tarjeta.\n"
    lines = ["", "## Gráficos", ""]
    for gpu in snapshot.gpus:
        if gpu.on_soc:
            lines += _graphics_of_a_soc(gpu)
            continue
        lines += [
            f"### {render.gpu_name(gpu)}",
            "",
            f"- Fabricante: {gpu.vendor or '—'} · tarjeta de "
            f"{gpu.subsystem_name or '—'} · {gpu.codename or '—'}",
            f"- Identificador: {gpu.pci_id or '—'} · subsistema {gpu.subsystem_id or '—'}",
            f"- Driver: {gpu.driver or '—'} {gpu.driver_version or ''}".rstrip(),
        ]
        # The telemetry version the program can't interpret yet. With it and
        # the model its offset table can be written without the part at hand,
        # the only way to add it without guessing: reading it with another
        # version's offsets gives no error, only believable wrong numbers.
        if gpu.metrics_version:
            lines.append(
                f"- Telemetría sin interpretar: gpu_metrics v{gpu.metrics_version}")
        lines += [
            f"- BIOS de video: {gpu.vbios or '—'}",
            f"- Memoria: {render.size(gpu.memory.total_bytes)} "
            f"{render.vram_kind(gpu.memory)} · {render.vram_bus(gpu.memory)} · "
            f"{render.bandwidth(gpu.memory.bandwidth_bytes)}",
            f"- Unidades: {render.compute_units(gpu)} · {gpu.rops or '—'} ROP",
            f"- Enlace: {render.pcie_link(gpu.link)} (máx {render.pcie_device_max(gpu.link)})",
            *([f"- {limit}"] if (limit := render.pcie_limit_note(gpu.link)) else []),
            f"- APIs: {', '.join(f'{a.name} {a.version}' for a in gpu.apis) or '—'}",
        ]
        if not anonymous and render.unique_id(gpu.unique_id):
            lines.append(f"- Identificador único: {render.unique_id(gpu.unique_id)}")
        lines += [*_displays(gpu), ""]
    return "\n".join(lines)


def _displays(gpu) -> list[str]:
    lines = []
    for display in gpu.connected_displays:
        monitor = display.monitor
        detail = (f"{render.monitor_name(monitor)} · {render.display_mode(display)}"
                  if monitor else render.display_summary(display))
        lines.append(f"- {display.connector}: {detail}")
    return lines


def _graphics_of_a_soc(gpu) -> list[str]:
    """A card that is part of a SoC: what it has, and in one line what only
    one on PCI does."""
    return [
        f"### {render.gpu_name(gpu)}",
        "",
        *([f"- Fabricante: {gpu.vendor}"] if gpu.vendor else []),
        f"- Driver: {gpu.driver or '—'} {gpu.driver_version or ''}".rstrip(),
        f"- APIs: {', '.join(f'{a.name} {a.version}' for a in gpu.apis) or '—'}",
        "- No aplica (es parte del SoC): identificador PCI, enlace, BIOS y memoria de video",
        *_displays(gpu),
        "",
    ]


def _storage(snapshot: Snapshot) -> str:
    """The disks, which the program gets wrong most often.

    The exact model and the health counters are text and fit here; without
    them, checking a disk meant asking for a screenshot as well.

    The serial number isn't written: `privacidad.anonymize` covers it before
    it arrives, as with the graphics card's.
    """
    if not snapshot.disks:
        return "\n## Almacenamiento\n\nNo se detectó ningún disco.\n"

    lines = ["", "## Almacenamiento", ""]
    for disk in snapshot.disks:
        title = _disk_title(disk)
        lines.append(f"**{title}**")
        lines.append("")
        # The bus only when it adds something: on NVMe it's the same as the type.
        bus = render.disk_bus(disk.transport) if disk.transport else None
        kind = " · ".join(p for p in (disk.kind, bus if bus != disk.kind else None)
                          if p) or "—"
        if disk.kind == "SD":
            kind = in_spanish("storage.kind.sd")       # its bus says no more
        lines.append(f"- Tipo: {kind} · {render.decimal_size(disk.size_bytes)}")
        if disk.firmware:
            lines.append(f"- Firmware: {disk.firmware}")
        # Only NVMe disks have a link: on SATA the controller negotiates, and
        # shares it with the cable's other disks.
        if disk.link:
            lines.append(f"- Enlace: {render.pcie_link(disk.link)}")
        sectors = [f"lógico {disk.logical_sector}" if disk.logical_sector else "",
                    f"físico {disk.physical_sector}" if disk.physical_sector else ""]
        if any(sectors):
            lines.append("- Sectores: "
                          + " · ".join(s for s in sectors if s) + " bytes")
        if disk.scheduler:
            lines.append(f"- Planificador: {disk.scheduler}")
        if disk.temp_c is not None:
            lines.append(f"- Temperatura: {render.temperature(disk.temp_c)}")
        if (health := disk.health) is not None:
            lines += _disk_health(health)
        if disk.partitions:
            lines.append(f"- Particiones: {_partitions(disk)}")
        lines.append("")
    return "\n".join(lines)


def _disk_title(disk) -> str:
    """Maker and model without saying the same thing twice.

    The maker comes from the model itself, since sysfs says «ATA» on SATA
    and nothing on NVMe. So once the model starts with it, joining them gives
    «Samsung Samsung SSD 970 EVO Plus».
    """
    model = (disk.model or "").strip()
    brand = (disk.vendor or "").strip()
    if not model:
        return brand or disk.name
    if brand and not model.lower().startswith(brand.lower()):
        return f"{brand} {model}"
    return model


def _disk_health(health) -> list[str]:
    """The counters that say how much life the drive has left."""
    lines = []
    used = []
    if health.percentage_used is not None:
        used.append(f"{health.percentage_used:.0f} % de vida consumida")
    if health.spare_percent is not None:
        used.append(f"{health.spare_percent:.0f} % de reserva")
    if used:
        lines.append("- Desgaste: " + " · ".join(used))

    usage = []
    if health.power_on_hours is not None:
        usage.append(f"{health.power_on_hours} h encendido")
    if health.power_cycles is not None:
        usage.append(f"{health.power_cycles} arranques")
    if usage:
        lines.append("- Uso: " + " · ".join(usage))

    traffic = []
    if health.written_bytes is not None:
        traffic.append(f"{render.decimal_size(health.written_bytes)} escritos")
    if health.read_bytes is not None:
        traffic.append(f"{render.decimal_size(health.read_bytes)} leídos")
    if traffic:
        lines.append("- Total: " + " · ".join(traffic))

    # What really needs looking at. `critical_warning` is the field an NVMe
    # warns through that it's on its way to losing data; unsafe shutdowns
    # count power cuts and aren't a fault.
    warnings = []
    if health.critical_warning:
        warnings.append(f"aviso crítico: {health.critical_warning}")
    if health.media_errors:
        warnings.append(f"{health.media_errors} errores de medio")
    for attribute, count in ((5, health.reallocated_sectors), (197, health.pending_sectors),
                             (198, health.uncorrectable_sectors)):
        if count:
            warnings.append(f"{count} en el atributo {attribute}")
    if health.unsafe_shutdowns:
        warnings.append(f"{health.unsafe_shutdowns} apagones bruscos")
    if warnings:
        lines.append("- Avisos: " + " · ".join(warnings))
    return lines


def _partitions(disk) -> str:
    """How many there are and how much of what's mounted is free.

    No mount points: a path can carry the user's name inside
    (`/media/<user>/USB`), and this file is meant to be pasted in public.
    What diagnosis needs is the layout, not where each one hangs.

    And what's mounted is told apart from the capacity on purpose: taking
    the used space off the total assumes the whole disk is mounted, and with
    Windows alongside, a foreign 570 GB partition counted as free.
    """
    mounted = [p for p in disk.partitions if p.mountpoint]
    summary = f"{len(disk.partitions)}"
    if mounted:
        free = sum(p.free_bytes for p in mounted if p.free_bytes is not None)
        filesystems = sorted({p.filesystem for p in mounted if p.filesystem})
        plural = "montada" if len(mounted) == 1 else "montadas"
        summary += (f" ({len(mounted)} {plural}, {render.decimal_size(free)} libres"
                    + (f", {', '.join(filesystems)}" if filesystems else "") + ")")
    return summary


def _battery(snapshot: Snapshot) -> str:
    """The battery, the part that ages worst in a laptop.

    No section if there's none: a desktop without a battery isn't a gap that
    needs explaining.

    The cell's serial number isn't written, as with the disks' and the
    graphics card's.
    """
    if not snapshot.batteries:
        return ""

    lines = ["", "## Batería", ""]
    for battery in snapshot.batteries:
        title = " ".join(x for x in (battery.manufacturer, battery.model)
                          if x) or battery.name
        lines.append(f"**{title}**")
        lines.append("")
        if (health := battery.health_percent) is not None:
            lines.append(
                f"- Salud: {health:.0f} % ({render.watt_hours(battery.full_wh)} de "
                f"{render.watt_hours(battery.design_wh)} de diseño)")
        if battery.cycles:
            lines.append(f"- Ciclos de carga: {battery.cycles}")
        status = []
        if battery.percent is not None:
            status.append(f"{battery.percent:.0f} %")
        if battery.status:
            status.append(in_spanish(battery.status).lower())
        if battery.power_settling:
            status.append(in_spanish("bat.calculating").lower())
        elif battery.power_w is not None:
            status.append(render.watts(battery.power_w))
        if status:
            lines.append("- Estado: " + " · ".join(status))
        if battery.technology:
            lines.append(f"- Tecnología: {battery.technology}")
        voltages = []
        if battery.voltage_v:
            voltages.append(f"{battery.voltage_v:.2f} V")
        if battery.design_voltage_v:
            voltages.append(f"nominal {battery.design_voltage_v:.2f} V")
        if voltages:
            lines.append("- Voltaje: " + " · ".join(voltages))
        if battery.impossible_voltage_v:
            lines.append(f"- Voltaje descartado: {battery.impossible_voltage_v:.2f} V, "
                         f"imposible con ese nominal")
        if battery.impossible_design_voltage_v:
            lines.append(f"- Voltaje nominal descartado: "
                         f"{battery.impossible_design_voltage_v:.2f} V, más de 60 V")
        if battery.impossible_power_w:
            lines.append(f"- Potencia descartada: {battery.impossible_power_w:.2f} W, "
                         f"imposible para su capacidad")
        if battery.zeroed:
            lines.append("- Voltaje y carga: a cero, sin porcentaje")
        # The thresholds only when set. A laptop without a limit publishes 0
        # and 100, the whole range: that is no threshold, and writing it made
        # it look as if something were configured.
        start = battery.charge_start_percent
        end = battery.charge_end_percent
        fitted = ((start is not None or end is not None)
                   and not ((start or 0) <= 0
                            and (end if end is not None else 100) >= 100))
        if fitted:
            lines.append(
                f"- Topes de carga: "
                f"{battery.charge_start_percent if battery.charge_start_percent is not None else '—'}"
                f" – "
                f"{battery.charge_end_percent if battery.charge_end_percent is not None else '—'} %")
        lines.append("")
    return "\n".join(lines)


def _network(snapshot: Snapshot, anonymous: bool) -> str:
    if not snapshot.network:
        return ""
    lines = ["", "## Red", ""]
    for interface in snapshot.network:
        if interface.kind == "loopback":
            continue
        # Addresses are covered whenever possible: they identify the sender's
        # network and aren't needed to diagnose anything.
        address = HIDDEN if (anonymous and interface.ipv4) else (interface.ipv4 or "—")
        mac = HIDDEN if (anonymous and interface.mac) else (interface.mac or "—")
        lines.append(
            f"- **{interface.name}** ({interface.kind}): "
            f"{render.interface_state(interface)} · {render.link_summary(interface) or '—'} · "
            f"{render.with_maker(interface.vendor, interface.model) or interface.driver or '—'} · IP {address} · MAC {mac}"
        )
        if where := " · ".join(part for part in (render.wifi_channel(interface.wifi),
                                                 render.wifi_signal(interface.wifi)) if part):
            lines.append(f"  - {in_spanish('net.field.channel')}: {where}")
        if maximum := render.card_maximum(interface):
            lines.append(f"  - {in_spanish('net.field.cardmax')}: {maximum}")
    return "\n".join(lines)


def _sensors(snapshot: Snapshot) -> str:
    if not snapshot.sensors:
        return "\n## Sensores\n\nNinguno detectado.\n"
    tree = snapshot.sensor_tree()
    lines = ["", "## Sensores", "",
              f"{len(snapshot.sensors)} lecturas en {len(tree)} dispositivos.", ""]
    for categories in tree.values():
        device = Snapshot.device_name(categories)
        count = sum(len(s) for s in categories.values())
        # The categories are keys («cat.temperature»), since the names that
        # group sensors are the program's own and part of the interface.
        # Translated, and into Spanish rather than the language of whoever
        # generates it, like the rest of the report: otherwise an English
        # report would show «Procesador» and «temperatures» on one page.
        summary = ", ".join(f"{in_spanish(name).lower()} ({len(s)})"
                            for name, s in categories.items())
        lines.append(f"- **{device}**, {count}: {summary}")
        # With their names and values too. The count only says how many there
        # are, and what's checked on someone else's machine is just that: what
        # each sensor is called and whether the number is believable. A chip
        # naming its inputs «temp1, temp2, temp3», or a board declaring a
        # 127-degree minimum, show here and nowhere else in this file.
        for name, sensors in categories.items():
            values = " · ".join(
                (f"{s.label} {render.temperature(s.value)}"
                 if s.kind is SensorKind.TEMPERATURE
                 else f"{s.label} {in_spanish('cpu.clock.at_rest')}" if s.at_rest
                 else f"{s.label} {render.sensor_value(s.value, s.kind, s.decimals)} {s.unit}"
                 .strip())
                # Whoever checks a foreign machine looks at whether the number
                # is believable: let 16.8 °C say what it is.
                + (" (relleno del firmware, no es una medida)" if s.placeholder else "")
                for s in sensors)
            lines.append(f"  - {in_spanish(name).lower()}: {values}")
    return "\n".join(lines)


def disk_test(translate=in_spanish, mounts: Optional[dict[str, str]] = None,
               host: Optional[str] = None) -> str:
    """The latest disk test, whole: every lap of every test, the engine and
    why, what the checks after each test found, and what went wrong with
    its code, which the screen never shows.

    `mounts`, from `privacidad.mount_substitutes`, covers where it ran as the
    rest of the report does: a pen drive's mount carries its owner's name.
    With them, what went wrong is covered too, and `host` with it
    (`privacidad.real_host`): a test whose child died left the end of a
    traceback, which names the user's home when Silux runs from a checkout.
    """
    from . import disktest

    result = next(iter(disktest.load_history()), None)
    if result is None:
        return ""
    t = translate
    mountpoint = (result.mountpoint if mounts is None
                  else privacidad.mount_substitute(result.mountpoint, mounts))
    megabytes = lambda rate: f"{rate / 1e6:.1f}"  # noqa: E731
    lines = [f"\n## {t('report.disktest.title')}\n"]
    if result.measures:
        lines += [t("report.disktest.columns"),
                  "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for measure in result.measures:
        middle = measure.median
        first = next((lap for lap in measure.laps if lap.number == 0), None)
        name = measure.name + (t("report.disktest.standsfor").format(test=measure.stands_for)
                               if measure.stands_for else "")
        ratio = (render.DASH if measure.disk_bytes is None or not measure.moved_bytes
                 else f"{measure.disk_bytes / measure.moved_bytes:.2f}")
        cells = [
            name, measure.direction,
            megabytes(middle.bytes_per_second)
            + (t("report.disktest.varied") if measure.noisy else ""),
            megabytes(measure.best.bytes_per_second), megabytes(measure.worst.bytes_per_second),
            megabytes(first.bytes_per_second) if first else render.DASH,
            " ".join(megabytes(lap.bytes_per_second) for lap in measure.counted),
            f"{middle.requests_per_second:.0f}",
            render.DASH if middle.latency_mean_ns is None else f"{middle.latency_mean_ns / 1e3:.1f}",
            render.DASH if middle.latency_p99_ns is None else f"{middle.latency_p99_ns / 1e3:.1f}",
            render.DASH if measure.cached_bytes is None else str(measure.cached_bytes),
            ratio, render.DASH if measure.temperature_c is None else f"{measure.temperature_c:.1f}",
        ] if middle is not None else [name, measure.direction] + [render.DASH] * 11
        lines.append("| " + " | ".join(cells) + " |")
    facts = [t("report.disktest.profile").format(profile=result.profile),
             t("report.test.engine").format(
                 engine=result.engine or t("report.disktest.engine.none"))]
    if result.uring_errno is not None:
        facts.append(f"io_uring_setup: errno {result.uring_errno}")
    if result.model:
        facts.append(result.model)
    if mountpoint:
        facts.append(f"{mountpoint} ({result.filesystem})")
    if result.disks:
        facts.append(t("report.disktest.on").format(disks=" + ".join(result.disks)))
    if result.layers:
        facts.append(t("report.disktest.layers").format(layers=", ".join(result.layers)))
    if result.bytes_:
        facts.append(t("report.disktest.file").format(size=render.size(result.bytes_),
                                                      creation=result.creation or "?"))
    if result.no_cow is not None:
        facts.append(t("report.disktest.nocow.yes" if result.no_cow
                       else "report.disktest.nocow.no"))
    if result.align_declared is not None:
        facts.append(t("report.disktest.align.declared" if result.align_declared
                       else "report.disktest.align.assumed"))
    if result.laps:
        facts.append(t("report.disktest.laps").format(
            laps=result.laps, seconds=f"{result.lap_seconds:g}",
            pause=f"{result.pause_seconds:g}"))
    facts.append(t("report.disktest.written").format(
        gb=f"{result.written_bytes / 1e9:.1f}", seconds=f"{result.seconds:.1f}"))
    if result.temperature_peak_c is not None:
        facts.append(t("report.disktest.temperature").format(
            start=result.temperature_start_c, peak=result.temperature_peak_c,
            end=result.temperature_end_c))
    if result.warnings:
        facts.append(t("report.disktest.warnings").format(warnings=", ".join(result.warnings)))
    lines += ["", " · ".join(facts)]
    if result.reason:
        figures = ", ".join(f"{name}={value}" for name, value in result.figures)
        if mounts is None:
            detail = privacidad.one_line(result.detail, privacidad.PROGRAM_TEXT_CHARS_OWN)
        else:
            # Where it ran, though no longer mounted, as said above.
            covered = dict(mounts)
            if result.mountpoint and mountpoint != result.mountpoint:
                covered[result.mountpoint] = mountpoint
            detail = privacidad.program_text(result.detail, host, covered)
        lines += ["", t("report.disktest.unfinished").format(reason=result.reason,
                                                            detail=detail)
                  + (f" ({figures})" if figures else "")]
    return "\n".join(lines) + "\n"


def memory_test(translate=in_spanish) -> str:
    """The latest memory test, whole: each level, each pass and the curve.

    The curve goes here and not on the page: it is what lets a figure from
    a machine not at hand be checked against its caches and its clock.
    """
    from . import memtest

    result = next(iter(memtest.load_history()), None)
    if result is None or not result.measured:
        return ""
    t = translate
    noisy = t("report.memtest.noisy")
    lines = [f"\n## {t('report.memtest.title')}\n"]
    if result.levels:
        lines += [t("report.memtest.levels.columns"), "|---|---|---|---|---|"]
        for level in result.levels:
            cycles = render.core_cycles(level.nanoseconds, level.frequency_hz)
            lines.append(
                f"| {level.level} | {level.nanoseconds:.2f} ns | "
                f"{render.DASH if cycles is None else f'{cycles:.1f}'} | "
                f"{render.hz(level.frequency_hz)} | {render.size(level.bytes_)} |")
    if result.rates:
        lines += ["", t("report.memtest.rates.columns"), "|---|---|---|---|---|"]
        for rate in result.rates:
            name = rate.operation + (t("report.memtest.nontemporal") if rate.non_temporal else "")
            if rate.level != "RAM":
                name = f"{rate.level} {name}"
            lines.append(
                f"| {name} | {rate.threads} | {rate.bytes_per_second / 1e9:.1f}"
                f"{noisy if rate.noisy else ''} | {rate.isa or render.DASH} | "
                f"{render.hz(rate.frequency_hz)} |")
    facts = [t("report.test.engine").format(engine=result.engine)]
    if result.cpu is not None:
        facts.append(f"CPU {result.cpu}")
    if result.ram_block:
        facts.append(t("report.memtest.ramblock").format(size=render.size(result.ram_block))
                     + (t("report.memtest.ramblock.limited") if result.ram_block_limited else ""))
    if result.huge_fraction is not None:
        facts.append(t("report.memtest.huge").format(pct=f"{result.huge_fraction * 100:.0f}"))
    facts.append(t("report.memtest.frequency").format(
        source=result.frequency_source or t("report.memtest.frequency.none")))
    if result.governor:
        facts.append(t("report.memtest.governor").format(governor=result.governor))
    if result.energy_preference:
        facts.append(f"EPP {result.energy_preference}")
    share = memtest.share_of_theoretical(result)
    if share is not None:
        facts.append(t("report.memtest.share").format(
            pct=f"{share:.0f}", channels=result.channels,
            speed=render.memory_speed(result.speed_mts)))
    for step in memtest.curve_steps(result.points, result.levels, result.caches):
        facts.append(
            t("report.memtest.step").format(
                level=step.level, declared=render.size(step.declared_bytes),
                flat=render.size(step.flat_until), rises=render.size(step.rises_by))
            + ("" if step.matches else t("report.memtest.mismatch")))
    lines += ["", " · ".join(facts)]
    if result.points:
        lines += ["", t("report.memtest.points.columns"), "|---|---|---|---|"]
        for point in result.points:
            mhz = render.DASH if not point.frequency_hz else f"{point.frequency_hz / 1e6:.0f}"
            lines.append(
                f"| {render.size(point.bytes_)} | {point.nanoseconds:.2f} | {mhz} | "
                f"{point.spread * 100:.1f} %{noisy if point.noisy else ''} |")
    return "\n".join(lines)


def cpu_test(translate=in_spanish) -> str:
    """The latest comparable processor test with every thread and with one
    (`cputest.latest_comparable`), side by side: what it scored, on what and
    what it ran in. That is what lets a figure from a machine not at hand be
    read, and set beside the reference's."""
    from . import cputest

    history = cputest.load_history()
    results = [result for result in (cputest.latest_comparable(history, cputest.ALL),
                                     cputest.latest_comparable(history, cputest.ONE))
               if result is not None]
    if not results:
        return ""
    t = translate

    def degrees(value: Optional[float]) -> str:
        return render.DASH if value is None else render.temperature_whole(value)

    def known(value: Optional[bool]) -> str:
        if value is None:
            return t("report.cputest.unknown")
        return t("report.cputest.yes") if value else t("report.cputest.no")

    def column(result: cputest.Result) -> dict:
        mhz = cputest.mean_mhz(result)
        kept, sank = cputest.sustained(result.curve), cputest.sank_to(result)
        sustained = render.DASH if kept is None else f"{kept:.0f} %"
        if sank is not None:
            sustained = t("report.cputest.sank").format(end=sustained, low=f"{sank:.0f} %")
        drop = cputest.clock_dropped(result)
        throttled = known(result.throttled)
        if result.throttled and result.throttled_ms is not None:
            throttled = t("report.cputest.throttled").format(
                time=render.seconds(result.throttled_ms / 1000))
        background = render.DASH
        if result.background_pct is not None:
            background = (f"{result.background_pct:.1f} % · "
                          f"{result.background_peak_pct or 0.0:.1f} %")
        dropped = t("report.cputest.no")
        if drop is not None:
            dropped = t(render.CPU_TEST_CLOCK_ROW[drop.how]).format(
                start=f"{drop.from_mhz:.0f}", low=f"{drop.lowest_mhz:.0f}",
                end=f"{drop.to_mhz:.0f}", n=drop.minute, times=drop.times)
        return {
            "score": f"{cputest.score(result):.0f}",
            "rays": f"{result.rays_per_s / 1e6:.1f} M",
            "table": result.table or render.DASH,
            "engine": str(result.engine_version or cputest.FIRST_ENGINE),
            "isa": result.isa or render.DASH,
            "threads": str(len(result.threads)),
            "machine": result.brand or render.DASH,
            "silux": result.version or render.DASH,
            "date": render.moment(result.timestamp),
            "clock": render.DASH if mhz is None else render.hz(mhz * 1e6),
            "temperature": " → ".join(degrees(value) for value in (
                result.temperature_start_c, result.temperature_peak_c,
                result.temperature_end_c)),
            "limits": t("report.cputest.limits").format(
                high=degrees(result.temperature_high_c),
                critical=degrees(result.temperature_critical_c)),
            "background": background,
            "own": render.DASH if result.silux_pct is None else f"{result.silux_pct:.1f} %",
            "sustained": sustained,
            "settings": " · ".join(render.DASH if value is None else str(value) for value in (
                result.governor, result.driver, result.energy_preference)),
            "turbo": known(result.turbo),
            "profile": result.platform_profile or render.DASH,
            "throttled": throttled,
            "clock_dropped": dropped,
            "warnings": ", ".join(cputest.warnings_after(result)) or t("report.cputest.none"),
        }

    columns = [column(result) for result in results]
    heads = [t(CPU_TEST_THREADS[result.threads_asked]) for result in results]
    lines = [f"\n## {t('report.cputest.title')}\n",
             "| | " + " | ".join(heads) + " |",
             "|---|" + "---|" * len(results)]
    for field, key in CPU_TEST_ROWS:
        lines.append(f"| {t(key)} | " + " | ".join(values[field] for values in columns) + " |")
    return "\n".join(lines) + "\n"


# The processor test's section: each row's field and its name.
CPU_TEST_ROWS = (
    ("score", "report.cputest.row.score"), ("rays", "report.cputest.row.rays"),
    ("table", "report.cputest.row.table"), ("engine", "report.cputest.row.engine"),
    ("isa", "report.cputest.row.isa"),
    ("threads", "report.cputest.row.threads"), ("machine", "report.cputest.row.machine"),
    ("silux", "report.cputest.row.silux"), ("date", "report.cputest.row.date"),
    ("clock", "report.cputest.row.clock"), ("temperature", "report.cputest.row.temperature"),
    ("limits", "report.cputest.row.limits"), ("background", "report.cputest.row.background"),
    ("own", "report.cputest.row.own"),
    ("sustained", "report.cputest.row.sustained"), ("settings", "report.cputest.row.settings"),
    ("turbo", "report.cputest.row.turbo"), ("profile", "report.cputest.row.profile"),
    ("throttled", "report.cputest.row.throttled"),
    ("clock_dropped", "report.cputest.row.clock_dropped"),
    ("warnings", "report.cputest.row.warnings"),
)
CPU_TEST_THREADS = {"all": "report.cputest.threads.all", "one": "report.cputest.threads.one"}


def diagnosis(snapshot: Snapshot, translate=in_spanish) -> str:
    """What couldn't be read and why. The useful part of a bug report."""
    t = translate
    lines = ["", f"## {t('report.diag.title')}", ""]

    if snapshot.driver_hints:
        lines.append(f"**{t('report.diag.modules')}**")
        lines.append("")
        for hint in snapshot.driver_hints:
            name = "Super I/O" if hint.module == "(Super I/O)" else f"`{hint.module}`"
            lines.append(f"- {name}: {hint.provides}")
            if hint.command:
                lines.append(f"  `{hint.command}`")
        lines.append("")

    if snapshot.notes:
        lines.append(f"**{t('report.diag.missing')}**")
        lines.append("")
        for note in snapshot.notes:
            if note.title:
                reason = note.title[:1].lower() + note.title[1:]
            else:
                reason = t(NEED_REASONS[note.need]) if note.need in NEED_REASONS else note.need.value
            # What's missing for a package says which: the hint is the datum.
            hint = f" {note.hint}" if note.need is Need.PACKAGE and note.hint else ""
            lines.append(f"- `{note.path}` ({reason}): {note.message}{hint}"
                          + (f" ({note.detail})" if note.detail else ""))
    else:
        lines.append(t("report.diag.nothing"))

    lines += _gpu_power_answers(snapshot, t)
    lines += _update_check(snapshot, t)

    if snapshot.failures:
        lines += ["", f"**{t('report.diag.failures')}**", ""]
        for failure in snapshot.failures:
            times = (" " + t("report.diag.times").format(n=failure.count)
                     if failure.count > 1 else "")
            lines += [f"- `{failure.where}`{times}: {failure.error}", "",
                       "```text", failure.trace, "```", ""]
    return "\n".join(lines)


# How this copy can be updated, and what the last check found.
UPDATE_RUNS = {"appimage": "report.diag.updates.runs.appimage",
               "readonly": "report.diag.updates.runs.readonly",
               "source": "report.diag.updates.runs.source"}
UPDATE_FOUND = {"newer": "report.diag.updates.newer", "current": "report.diag.updates.current",
                "ahead": "report.diag.updates.ahead", "none": "report.diag.updates.none",
                "elsewhere": "report.diag.updates.elsewhere"}


def _update_check(snapshot: Snapshot, t) -> list[str]:
    """Looking for a new version: whether it does on opening, how this copy
    is updated, and what the last check found, with why it failed in full.
    From the terminal there's none: the report never goes on the network."""
    check = snapshot.update_check
    lines = ["", f"**{t('report.diag.updates')}**", ""]
    if check is None:
        return lines + [t("report.diag.updates.terminal")]
    if check.runs == "trial":
        return lines + [t("updates.trial")]
    lines.append("- " + t("report.diag.updates.at_start.on" if check.at_start
                          else "report.diag.updates.at_start.off"))
    lines.append("- " + t(UPDATE_RUNS.get(check.runs, "report.diag.updates.runs.source")))
    if check.at_s is None:
        return lines + ["- " + t("report.diag.updates.never")]
    if check.found == "error":
        result = t("report.diag.updates.error").format(
            reason=render.update_reason(check.code or "connection", check.reset_at_s,
                                        check.status))
    else:
        result = t(UPDATE_FOUND.get(check.found, "report.diag.updates.none")).format(
            version=render.version(check.version or ""))
    lines.append("- " + t("report.diag.updates.last").format(when=render.moment(check.at_s),
                                                             result=result))
    if check.found == "error":
        # One line in the list: anonymous, `privacidad.anonymize` covered it.
        detail = privacidad.one_line(check.detail or "", privacidad.PROGRAM_TEXT_CHARS_OWN)
        lines.append(f"  - `{check.code}`: {detail}")
    return lines


def _gpu_power_answers(snapshot: Snapshot, t) -> list[str]:
    """What each of NVML's ways of reading the power answered, with the card's
    runtime PM state: what had to be asked for by hand to tell a sensor from
    an estimate, or a sleeping card from a broken reading."""
    cards = [g for g in snapshot.gpus if g.power_answers or g.runtime_status]
    if not cards:
        return []
    lines = ["", f"**{t('report.diag.gpupower')}**", ""]
    for gpu in cards:
        lines.append(f"- {render.gpu_name(gpu)} ({gpu.pci_slot or render.DASH})")
        if gpu.runtime_status:
            lines.append(f"  - runtime_status: {gpu.runtime_status}")
        if gpu.power_source:
            lines.append(f"  - {t('report.diag.gpupower.source')}: {gpu.power_source}")
        lines += [f"  - {way}: {answer}" for way, answer in gpu.power_answers]
    return lines


ASKED_KEYS = {None: "report.head.asked.never", "denied": "report.head.asked.denied",
              "no agent": "report.head.asked.noagent", "helper died": "report.head.asked.died",
              "failed": "report.head.asked.failed", "sent without": "report.head.asked.without",
              "granted": "report.head.asked.lost"}


def _needing_root(snapshot: Snapshot) -> int:
    """How many data need permissions, pkexec or not: `permission_notes`
    drops them all where there's nobody to ask."""
    return sum(1 for n in snapshot.notes if n.need is Need.ROOT and n.what)


def _asked(snapshot: Snapshot, translate=in_spanish) -> Optional[str]:
    """Why a report without permissions has none, where data needed them:
    never asked, the password cancelled, no polkit agent, the helper's
    failure, or «Send without them». Anonymous testers can't be asked to
    send it again; the next report says why. Only fixed words, never what
    pkexec or the helper wrote."""
    privileged = snapshot.privileged
    if privileged.connected or privileged.already_root or not _needing_root(snapshot):
        return None
    if not privileged.supported:
        return translate("report.head.asked.unsupported")
    # A code this version doesn't know isn't «never asked».
    key = ASKED_KEYS.get(privileged.asked)
    return translate(key) if key else None


def _permissions(snapshot: Snapshot, translate=in_spanish) -> str:
    """Whether it was made with administrator rights, and if not, how many
    data needed them: who reads it knows what it can't say."""
    if snapshot.privileged.connected or snapshot.privileged.already_root:
        return translate("report.head.permissions.yes")
    # The same count as «Por qué no» below: without pkexec, the data that
    # need them still do.
    missing = _needing_root(snapshot)
    if not missing:
        return translate("report.head.permissions.unneeded")
    return render.counted("report.head.permissions.no", missing, translate=translate)


def _provenance(translate=in_spanish) -> str:
    """Whether it runs from an AppImage or from source.

    It matters more than it seems: from an AppImage the privileged helper
    needs a detour, and «it won't let me elevate» without this goes nowhere.
    """
    import os

    if os.environ.get("APPIMAGE") or "/.mount_" in sys.executable:
        return "AppImage"
    return translate("report.head.from.source")


def _qt_version() -> Optional[str]:
    try:
        import PySide6
        return PySide6.__version__
    except Exception:                                  # noqa: BLE001
        return None
