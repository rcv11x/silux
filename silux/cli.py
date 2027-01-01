"""Command line interface.

It exists for three reasons: debugging without opening the window, JSON
that other programs can consume (which CPU-X's `--dump` can't give, being
text already), and proof that the data layer doesn't depend on Qt at all.
"""

from __future__ import annotations

import argparse
import errno
import io
import json
import os
import pathlib
import re
import select
import shutil
import signal
import sys
import termios
import textwrap
import threading
import time
import tty
from datetime import datetime
from typing import Optional

from . import (
    __version__,
    build_id,
    completions,
    db,
    harmless_errors,
    privacidad,
    render,
    report,
)
from .collector import Collector
from .i18n import _
from .model import Need, SensorKind, Snapshot, to_jsonable


class Style:
    """ANSI colours, turned off on their own when the output isn't a terminal."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def __call__(self, text: str, code: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text

    def bold(self, text: str) -> str:
        return self(text, "1")

    def dim(self, text: str) -> str:
        return self(text, "2")

    def reverse(self, text: str) -> str:
        return self(text, "7")

    def accent(self, text: str) -> str:
        return self(text, "38;5;173")

    def warn(self, text: str) -> str:
        return self(text, "38;5;179")


# The width of a row's label: «Preferencia de energía» and «Base con el TDP
# actual», the longest, pushed their value out of line at 20.
LABEL_WIDTH = 22
# The window's names that don't fit in it, and what the terminal says.
SHORTER = {"cpu.heat.firmware": "cli.dump.slowed", "cpu.heat.firmware.boot": "cli.dump.slowed.boot"}


def _label_cell(label: str, width: int, indent: str) -> str:
    """A name in its column of `width`, after `indent`. One longer than the
    column is a device's own (a Bluetooth adapter, a camera, a sensor the
    chip names): whole on its line, and what follows under the column, where
    every other figure starts, not pushed out of line."""
    if len(label) > width:
        return f"{label}\n{indent}{' ' * width}"
    return label.ljust(width)


def _row(style: Style, label: str, value: str, width: int = LABEL_WIDTH) -> str:
    if len(label) > width and not value:
        return f"  {style.dim(label)}"
    if len(label) > width:
        return f"  {style.dim(label)}\n  {' ' * width} {value}"
    return f"  {style.dim(_label_cell(label, width, '  '))} {value}"


class _Marked(list):
    """The dump's lines, each with the sections it belongs to, so `--only`
    keeps some of them in their order."""

    sections: tuple = ()

    def append(self, line: str) -> None:
        super().append((self.sections, line))

    def text(self, only: Optional[list[str]]) -> str:
        return "\n".join(line for sections, line in self
                         if not only or set(sections) & set(only))


def dump(snapshot: Snapshot, style: Style, only: Optional[list[str]] = None) -> str:
    """The terminal's view of the machine; with `only`, those of its
    sections (`DUMP_SECTIONS`)."""
    lines = _Marked()
    cpu = snapshot.cpu

    for cpu_type in cpu.types:
        title = render.core_type_label(cpu_type, cpu.hybrid)
        lines.sections = ("cpu", "caches")
        lines.append(style.bold(style.accent(f"┌─ {title}")))
        lines.sections = ("cpu",)
        lines.append(_row(style, _("cpu.field.vendor"), cpu_type.vendor or render.DASH))
        lines.append(_row(style, _("cpu.field.spec"), cpu_type.brand or render.DASH))
        lines.append(_row(style, _("cpu.field.codename"),
                          render.from_cpu_table(cpu_type.codename)))
        if launch := render.cpu_launch(cpu_type):
            lines.append(_row(style, _("cpu.field.launch"), launch))
        absent = render.rows_it_lacks(cpu_type)
        if "cpu.field.process" not in absent:
            lines.append(_row(style, _("cpu.field.process"),
                              render.from_cpu_table(cpu_type.technology)))
        if "cpu.field.package" not in absent:
            lines.append(_row(style, _("cpu.field.package"), render.cpu_socket(cpu_type.socket)))
        lines.append(_row(style, _("cpu.field.arch"), cpu_type.architecture or render.DASH))
        if level := render.x86_64_level(cpu_type):
            lines.append(_row(style, _("cpu.field.level"), level))
        if cpu.processors > 1:
            lines.append(_row(style, _("cli.dump.processors"), render.processors_name(cpu)))
        lines.append(_row(style, _("cli.dump.corethreads"),
                          f"{cpu_type.cores} / {cpu_type.threads}"))
        for key, value in (("cpu.field.family", render.hex_id(cpu_type.disp_family)),
                           ("cpu.field.model", render.hex_id(cpu_type.disp_model)),
                           ("cpu.field.stepping", render.dec(cpu_type.stepping)),
                           ("cpu.field.signature", render.signature(cpu_type.signature)),
                           ("cpu.field.microcode", render.microcode(cpu_type))):
            if key not in absent:
                lines.append(_row(style, _(key), value))
        if midr := render.midr(cpu_type):
            lines.append(_row(style, _("cpu.field.midr"), midr))
        if address := render.physical_addresses(cpu_type):
            lines.append(_row(style, _("cpu.field.address"), address))
        if virtualization := render.virtualization(snapshot.platform):
            lines.append(_row(style, _("cpu.field.virt"), virtualization))
            # There is no hovering here: why, under it.
            if why := render.virtualization_tip(snapshot.platform):
                lines.append(_row(style, "", style.dim(why)))
        lines.append(_row(style, _("cli.dump.instructions"), render.instructions(cpu_type)))
        lines.append("")

        clocks = cpu_type.clocks
        lines.append(style.bold(style.accent(f"├─ {_('cpu.card.clocks')}")))
        with_multiplier = "cpu.clock.multiplier" not in absent
        lines.append(_row(style, _("cpu.clock.current"),
                          _clock_now(clocks, style, with_multiplier)))
        if measured := render.measured_clock(clocks):
            lines.append(_row(style, _("cli.dump.measured"), measured[0]))
        if "cpu.clock.base" not in absent:
            lines.append(_row(style, _("cpu.clock.base"), render.clock_and_multiplier(
                clocks.base_hz, clocks.base_multiplier)))
        if configured := render.configured_base(clocks):
            lines.append(_row(style, _("cpu.clock.base.tdp"), configured))
        for key, value, factor in (
                ("cpu.clock.min", clocks.min_hz, clocks.min_multiplier),
                ("cpu.clock.maxkernel", clocks.max_hz, clocks.max_multiplier)):
            lines.append(_row(style, _(key), render.hz(value) + (
                f"  {render.multiplier(factor)}" if with_multiplier else "")))
        # As the window gives it: AMD's boost where amd.com has the model.
        fastest = render.has_top_ceiling(cpu.types, cpu_type)
        ceiling, _tip = render.silicon_ceiling(cpu_type, fastest)
        if "cpu.clock.maxsilicon" not in absent:
            lines.append(_row(style, _("cpu.clock.maxsilicon"), ceiling))
        if "cpu.clock.bus" not in absent:
            lines.append(_row(style, _("cpu.clock.bus"), render.hz(clocks.bus_hz, 0)))
        # One row each, named, as in the window: two «performance» in a row
        # didn't say which was the governor and which the energy preference.
        lines.append(_row(style, _("cpu.clock.driver"), clocks.driver or render.DASH))
        lines.append(_row(style, _("cpu.clock.governor"), clocks.governor or render.DASH))
        # As the window: a processor with a MIDR has no such preference.
        if clocks.energy_preference or cpu_type.midr is None:
            lines.append(_row(style, _("cpu.clock.epp"), clocks.energy_preference or render.DASH))
        if note := render.turbo_note(clocks, render.silicon_hz(cpu_type, fastest)):
            lines.append(_row(style, "", style.warn(note)))
        if note := render.favoured_note(clocks):
            lines.append(_row(style, "", style.dim(note)))
        if spread := render.core_quality_spread(snapshot.cpu.logical):
            lines.append(_row(style, _("cli.dump.bestcores"),
                              f"{render.best_cores(snapshot.cpu.logical)} · {spread}"))
        lines.append("")

        lines.sections = ("caches",)
        lines.append(style.bold(style.accent(f"├─ {_('nav.caches')}")))
        if unread := next((n for n in snapshot.notes if n.path == "cpu.caches"), None):
            lines.append(_row(style, "", style.dim(unread.message)))
        for cache in cpu_type.caches:
            detail = render.cache_summary(cache)
            if not cache.line_bytes:
                extra = render.cache_line(cache)
            elif cache.shared_by:
                extra = _("cli.dump.cacheline").format(line=cache.line_bytes,
                                                       threads=cache.shared_by)
            else:
                extra = _("cli.dump.cacheline.alone").format(line=cache.line_bytes)
            lines.append(_row(style, render.cache_label(cache), f"{detail}   {style.dim(extra)}"))
        lines.append("")
        lines.sections = ("cpu",)

        lines.append(style.bold(style.accent(f"├─ {_('cli.dump.state')}")))
        lines.append(_row(style, _("cli.dump.usage"), render.percent(cpu.usage_percent)))
        lines.append(_row(style, _("sys.act.load"),
                          render.load_average(cpu.load_average, cpu.total_threads)))
        lines.append(_row(style, _("cli.dump.temp"), render.temperature(cpu_type.temp_c)))
        lines.append(_row(style, _("cli.dump.pkgtemp"), render.temperature(cpu.package_temp_c)))
        for key, (value, _tip) in (render.cpu_heat(cpu)
                                   + render.pi_firmware_brake(snapshot.pi_firmware)):
            lines.append(_row(style, _(SHORTER.get(key, key)), value))
        power = cpu.power
        consumption = render.watts(power.package_w)
        if headline := render.power_headline(power):
            consumption += style.dim(f"   {headline}")
        lines.append(_row(style, _("cli.dump.power"), consumption))
        if breakdown := render.power_breakdown(power):
            lines.append(_row(style, "", style.dim(breakdown)))
        if render.has_cpu_power_limit(power, "long"):
            lines.append(_row(style, _("cli.dump.limits"),
                              style.dim(render.cpu_power_limits_line(power))))
        if "cpu.field.voltage" not in absent:
            lines.append(_row(style, _("cpu.field.voltage"), render.cpu_voltage(cpu_type)))
        if cpu_type.chip_voltage_v is not None:
            lines.append(_row(style, _("cpu.field.voltage.chip"),
                              render.volts(cpu_type.chip_voltage_v)))
        lines.append("")

    if cpu.logical:
        lines.append(style.bold(style.accent(f"├─ {_('cli.dump.percore')}"))
                     + _rest_legend(any(c.clock_at_rest for c in cpu.logical), style))
        # A column none of them has (each thread's temperature, on most
        # processors) is left out, not a row of dashes.
        temperatures = any(logical.temp_c is not None for logical in cpu.logical)
        # Each processor's apart, as in the window; one's, with no heading.
        packages = sorted({logical.package_id for logical in cpu.logical})
        groups = ([[logical for logical in cpu.logical if logical.package_id == package]
                   for package in packages] if cpu.processors > 1 else [cpu.logical])
        for number, group in enumerate(groups, 1):
            if cpu.processors > 1:
                lines.append(f"  {_('cpu.processor.n').format(n=number)}")
            cells = []
            for logical in group:
                cells.append(
                    f"  CPU{logical.index:<3}  {_per_core_clock(logical, style)}"
                    f" {render.percent(logical.usage_percent):>7}"
                    + (f" {render.temperature(logical.temp_c):>8}" if temperatures else "")
                )
            # As many cells a line as fit, by the widest one.
            widest = max(_visible(cell) for cell in cells)
            columns = max(1, (shutil.get_terminal_size((100, 24)).columns - 4) // widest)
            for i in range(0, len(cells), columns):
                lines.append("".join(cells[i : i + columns]))
        lines.append("")

    lines.sections = ("board",)
    _board(lines, snapshot, style)
    lines.sections = ("memory",)
    _memory(lines, snapshot, style)

    lines.sections = ("graphics",)
    for gpu in snapshot.gpus:
        lines.append(style.bold(style.accent(f"├─ {render.gpu_name(gpu)}")))
        lines.append(_row(style, _("gpu.field.vendor"), render.maker(gpu.vendor) or render.DASH))
        if gpu.built_in is None and not gpu.on_soc:
            lines.append(_row(style, _("gpu.field.subsystem"),
                              render.gpu_card_maker(gpu) or render.DASH))
        lines.append(_row(style, _("gpu.field.codename"), gpu.codename or render.DASH))
        lines.append(_row(style, _("gpu.field.driver"), f"{gpu.driver or render.DASH}"
                          + (f" · {gpu.driver_version}" if gpu.driver_version else "")))
        if gpu.on_soc:
            _wrapped_row(lines, style, "", _("gpu.na.onsoc.card"))
        else:
            for key, value in (("gpu.field.id", gpu.pci_id or render.DASH),
                               ("gpu.field.subid", gpu.subsystem_id or render.DASH),
                               ("gpu.field.slot", gpu.pci_slot or render.DASH),
                               ("gpu.field.vbios", gpu.vbios or render.DASH),
                               ("gpu.clock.link", render.pcie_link(gpu.link))):
                lines.append(_row(style, _(key), value))
        if link_note := render.pcie_note(gpu.link):
            lines.append(_row(style, "", style.dim(link_note)))
        limit = render.pcie_limit_note(gpu.link)
        # Through a Thunderbolt tunnel there is a maximum and no reason.
        if limit or (gpu.link.device_max_speed_gts and not gpu.link.max_speed_gts):
            lines.append(_row(style, _("gpu.clock.linkmax"), render.pcie_device_max(gpu.link)))
        if limit:
            _wrapped_row(lines, style, "", limit)

        # If how much is used isn't known, at least say how much there is.
        summary = render.gpu_memory_summary(gpu.memory)
        if summary == render.DASH and gpu.memory.total_bytes:
            summary = render.size(gpu.memory.total_bytes)
        if gpu.on_soc and summary == render.DASH and gpu.memory.gtt_total_bytes:
            # It works in the system's memory: there is no VRAM to be missing.
            lines.append(_row(style, _("gpu.vram.shared"), _("gpu.vram.shared.upto").format(
                total=render.size(gpu.memory.gtt_total_bytes))))
        else:
            lines.append(_row(style, _("cli.dump.vram"), summary))
        detail_text = " · ".join(p for p in (
            f"{render.vram_kind(gpu.memory)} · {render.vram_bus(gpu.memory)}"
            if gpu.memory.kind else None,
            render.bandwidth(gpu.memory.bandwidth_bytes)
            if gpu.memory.bandwidth_bytes else None,
            _("cli.dump.vramchips").format(maker=render.vram_maker(gpu.memory.vendor))
            if gpu.memory.vendor else None) if p)
        if detail_text:
            lines.append(_row(style, "", style.dim(detail_text)))
        # At 0, «0 MHz (en reposo)  de 2.52 GHz»: it is the 0 that is at rest.
        # A clock the card goes past is not what it is «of»: a row of its own.
        top, core = render.hz(gpu.clocks.core_max_hz), render.gpu_clock(gpu.clocks.core_hz)
        passable = gpu.clocks.core_max_hz != gpu.clocks.core_ceiling_hz
        if not passable:
            core = _("cli.dump.of").format(value=core, max=top)
        lines.append(_row(style, _("gpu.clock.core"), core))
        if passable:
            # Shorter names than the window's: the column is 22 letters wide.
            lines.append(_row(style, _("cli.dump.gameclock")
                              if gpu.clocks.core_max_kind == "game"
                              else _("cli.dump.driverclock"), top))
        # Neither known, one dash: «— of —» says no more.
        lines.append(_row(style, _("cli.dump.memclock"), render.DASH if (
            gpu.clocks.memory_hz is None and gpu.clocks.memory_max_hz is None)
            else _("cli.dump.of").format(
                value=render.gpu_memory_clock(gpu, gpu.clocks.memory_hz),
                max=render.gpu_memory_clock(gpu, gpu.clocks.memory_max_hz))))
        lines.append(_row(style, _("gpu.tile.usage"), render.gpu_usage(gpu, gpu.busy_percent)))
        if gpu.sleep_percent is not None:
            lines.append(_row(style, _("gpu.engines.idle"), render.percent(gpu.sleep_percent)))
        for engine in gpu.engines:
            # The per-engine detail is what tells «the card can't give more»
            # from «only the video decoder is busy».
            kind = _(engine.kind) if engine.kind else ""
            lines.append(_row(style, f"  {engine.name}",
                              f"{render.percent(engine.busy_percent)}"
                              + (f"  {style.dim(kind)}" if kind else "")))
        # The kernel's flags on its engines, apart as in the window: beside
        # each engine, «hevc, sfc» read as the card's codecs.
        if flags := render.engine_flags(gpu.engines):
            lines.append(_row(style, _("gpu.expert.engineflags"), style.dim(flags)))
        if gpu.codecs:
            lines.append(_row(style, _("cli.dump.codecs"), ""))
            for codec in gpu.codecs:
                flags = (_("cli.dump.codec.both") if codec.decode and codec.encode
                         else _("cli.dump.codec.decode") if codec.decode
                         else _("cli.dump.codec.encode") if codec.encode else "")
                if codec.max_bit_depth:
                    flags += f" · {codec.max_bit_depth} bits"
                lines.append(_row(style, f"  {codec.name}", style.dim(flags)))
        # Named as on the page: where its driver says it measures.
        name, celsius = render.gpu_temperature(gpu)
        lines.append(_row(style, name, render.temperature(celsius)))
        if gpu.hotspot_c is not None:
            lines.append(_row(style, "", style.dim(_("cli.dump.gputemps").format(
                hotspot=render.temperature(gpu.hotspot_c),
                memory=render.temperature(gpu.memory_temp_c)))))
        power_text = render.watts(gpu.power_w)
        if gpu.power_cap_w:
            power_text = _("cli.dump.of").format(value=power_text,
                                                 max=render.watts(gpu.power_cap_w))
        lines.append(_row(style, _("gpu.tile.power"), power_text))
        # A dedicated Radeon: where the figure comes from. Read once, as
        # here, it is a single reading, and that's said to be no fault; the
        # counter's check only once it has a verdict, which one sample never has.
        origin = (_("cli.dump.power.one") if gpu.power_origin == "one"
                  else render.gpu_power_origin(gpu))
        counter = (_("cli.dump.power.counter").format(state=render.gpu_energy_counter(gpu))
                   if gpu.energy_counter not in (None, "checking") else None)
        if origin or counter:
            lines.append(_row(style, "", style.dim(" · ".join(p for p in (origin, counter) if p))))
        duty = render.fan_duty(gpu.fan_rpm, gpu.fan_percent)
        lines.append(_row(style, _("gpu.sensor.fan"), f"{render.rpm(gpu.fan_rpm)}"
                          + (f"  ({render.percent(duty)})" if duty is not None else "")))
        units = " · ".join(p for p in (
            render.compute_units(gpu) if gpu.compute_units else None,
            f"{gpu.rops} ROP" if gpu.rops else None,
            render.counted("cli.dump.engines", gpu.shader_engines)
            if gpu.shader_engines else None) if p)
        lines.append(_row(style, _("cli.dump.units"), units or render.DASH))

        for api in gpu.apis:
            lines.append(_row(style, api.name, render.gpu_api_summary(api)))
        for output in gpu.displays:
            if output.monitor:
                lines.append(_row(style, output.connector,
                                  render.monitor_name(output.monitor)))
                lines.append(_row(style, "", style.dim(
                    f"{render.display_mode(output)} · "
                    f"{render.monitor_summary(output.monitor)}")))
            else:
                lines.append(_row(style, output.connector,
                                  style.dim(render.display_summary(output))))
        lines.append("")

    for section, write in (("storage", _storage), ("network", _network),
                           ("devices", _devices), ("battery", _battery), ("system", _system)):
        lines.sections = (section,)
        write(lines, snapshot, style)

    lines.sections = ("sensors",)
    # Each thread's use and clock are in «Per core» when that shows: not a
    # second time here. `--sensors`, -j and -r keep them.
    per_core = not only or "cpu" in only
    if snapshot.sensors:
        lines.append(style.bold(style.accent(f"├─ {_('nav.sensors')}")))
        for categories in snapshot.sensor_tree().values():
            # A number nobody measures (a thermal zone the firmware never
            # wired, an input with nothing connected) isn't shown here: the
            # window greys it, -j and -r say what it is. Nor a device left
            # with nothing.
            shown = {category: kept for category, sensors in categories.items()
                     if (kept := [s for s in sensors if not s.placeholder
                                  and not (per_core and PER_THREAD.fullmatch(s.key))])}
            if not shown:
                continue
            lines.append(f"  {style.bold(Snapshot.device_name(categories))}")
            for category, sensors in shown.items():
                # A key («cat.temperature»), translated as in the window.
                lines.append(f"    {style.dim(_(category))}"
                             + _rest_legend(any(s.at_rest for s in sensors), style))
                for sensor in sensors:
                    lines.append(f"      {_label_cell(sensor.label, 22, '      ')} "
                                 + _reading_cell(sensor, 13, style))
        lines.append("")

    if snapshot.driver_hints:
        lines.append(style.bold(style.accent(f"├─ {_('cli.dump.drivers')}")))
        for hint in snapshot.driver_hints:
            bullet = style.dim("•") if hint.already_read else style.warn("•")
            lines.append(f"  {bullet} {style.bold(hint.module)}: {hint.provides}")
            lines.append(f"    {hint.command}")
            if hint.caution:
                lines.append(f"    {style.dim(hint.caution)}")
        lines.append("")

    # Of the whole machine: shown only with all of it.
    lines.sections = ("notes",)
    if snapshot.notes:
        lines.append(style.bold(style.accent(f"└─ {_('cli.dump.missing')}")))
        for note in snapshot.notes:
            # What is missing, by its name and never its key
            # («cpu.voltage_v»), and why: the note's own title, or its kind.
            why = note.title or _(report.NEED_REASONS.get(note.need, note.need.value))
            lines.append(f"  {style.warn('•')} {style.bold(render.note_name(note) or note.path)} "
                         f"{style.dim('(' + why + ')')}")
            for line in _indented(note.message):
                lines.append(line)
            for line in _indented(note.hint):
                lines.append(style.dim(line))
    return lines.text(only)


def _indented(text: str, indent: str = "    ") -> list[str]:
    """A note's text within the terminal, broken between words, every line
    of it as far in as the first."""
    from .options import help_width

    return [line for paragraph in text.splitlines()
            for line in textwrap.wrap(paragraph, help_width(), initial_indent=indent,
                                      subsequent_indent=indent, break_long_words=False,
                                      break_on_hyphens=False)]


# A thread's own sensor, by its key: its use or its clock.
PER_THREAD = re.compile(r"(?:usage|clock)/cpu\d+")
PER_THREAD_CLOCK = re.compile(r"clock/cpu\d+")


def _heading(lines: "_Marked", style: Style, title: str) -> None:
    lines.append(style.bold(style.accent(f"├─ {title}")))


def _rows(lines: "_Marked", style: Style, rows) -> None:
    """The rows that have a value. What the machine doesn't have isn't a
    row of dashes, as in the window: its row goes."""
    for label, value in rows:
        if value:
            lines.append(_row(style, label, value))


def _wrapped_row(lines: "_Marked", style: Style, label: str, text: str) -> None:
    """A row whose value is a sentence, dimmed: broken between words, the
    lines after the first under its first word."""
    from .options import help_width

    indent = " " * (LABEL_WIDTH + 3)
    width = max(help_width() - len(indent), 20)
    parts = textwrap.wrap(text, width, break_long_words=False, break_on_hyphens=False)
    for number, part in enumerate(parts):
        lines.append(_row(style, label, style.dim(part)) if number == 0
                     else indent + style.dim(part))


def _board(lines: "_Marked", snapshot: Snapshot, style: Style) -> None:
    """The board, as its page: the board, its firmware, the chipset, the
    machine when a maker built it, and what the platform has on."""
    board = snapshot.board
    _heading(lines, style, render.board_name(board))
    _rows(lines, style, (
        (_("memory.field.vendor"), render.maker(board.vendor)),
        (_("storage.col.model"), board.name),
        (_("board.field.revision"), board.version),
        ("SoC", render.soc(board)),
        ("Device tree", " · ".join(board.device_tree)),
        (_("board.field.chassistype"), _(board.chassis) if board.chassis else None),
        (_("board.field.chassis"), render.maker(board.chassis_vendor))))
    if snapshot.cpu.in_virtual_machine:
        lines.append(_row(style, "", style.dim(_("board.virtual"))))
    lines.append("")

    _heading(lines, style, _("storage.field.firmware"))
    # SeaBIOS writes «0.0»: a field left at zero, not a release.
    revision = board.bios_release if board.bios_release not in (None, "", "0.0") else None
    # Secure Boot is UEFI's: without it there is none to read.
    no_uefi = board.secure_boot is None and not board.firmware_uefi
    secure = {True: _("board.on"), False: _("board.off"),
              None: _("board.unreadable")}[board.secure_boot]
    _rows(lines, style, (
        (_("memory.field.type"), render.firmware_type(board)),
        (_("memory.field.vendor"), render.maker(board.bios_vendor)),
        (_("sys.field.version"), board.bios_version),
        (_("board.field.date"), render.bios_date(board.bios_date)),
        (_("board.field.smbios"), revision),
        (_("board.field.secureboot"), None if no_uefi else secure),
        ("TPM", render.tpm(board))))
    if board.legacy_bios:
        lines.append(_row(style, "", style.dim(_("board.na.secureboot.legacy"))))
    lines.append("")

    if not render.without_chipset(board):
        _heading(lines, style, _("board.field.chipset"))
        # pci.ids gives some PCHs only their codename, and doesn't know the
        # newest: the row that has nothing to say goes, and a line says why.
        codename_only = not board.chipset and bool(board.chipset_full)
        unknown = not board.chipset and not board.chipset_full
        _rows(lines, style, (
            (_("board.field.chipset"),
             None if codename_only or unknown else render.board_chipset(board)),
            (_("board.field.pciid"), board.chipset_full),
            (_("board.field.hostbridge"), board.host_bridge)))
        if codename_only or unknown:
            lines.append(_row(style, "", style.dim(_(
                "board.na.chipset.codename" if codename_only else "board.na.chipset.unknown"))))
        lines.append("")

    # «System» is for machines a maker built («ThinkCentre M80q»); on a
    # board bought apart those fields are factory codes.
    if board.system_display_name:
        _heading(lines, style, _("board.card.system"))
        _rows(lines, style, (
            (_("memory.field.vendor"), render.maker(board.system_vendor)),
            (_("storage.col.model"), board.system_name),
            (_("sys.field.version"), board.system_version),
            (_("cpu.field.family"), board.system_family),
            ("SKU", board.system_sku)))
        lines.append("")

    platform = snapshot.platform
    rows = ((_("board.plat.iommu"), render.iommu(platform, board)),
            (_("board.plat.virt"), render.virtualization(platform)),
            (_("board.plat.above4g"), render.above_4g(platform)),
            (_("board.plat.sensors"),
             render.chip_name(platform.sensor_chip).upper() if platform.sensor_chip else None),
            (_("board.plat.codec"), platform.audio_codec))
    if any(value for _label, value in rows):
        _heading(lines, style, _("board.card.platform"))
        _rows(lines, style, rows)
        lines.append("")


def _memory(lines: "_Marked", snapshot: Snapshot, style: Style) -> None:
    """The memory, as its page: how much there is and how it's used, each
    module, the controller's traffic and the warnings."""
    memory = snapshot.system.memory
    installed = snapshot.installed_memory_bytes
    heading = (_("mem.title.installed").format(instalada=render.size(installed),
                                               util=render.size(memory.total_bytes))
               if installed else _("mem.title").format(util=render.size(memory.total_bytes)))
    if snapshot.pi_firmware is not None and snapshot.pi_firmware.gpu_bytes:
        heading += " · " + _("mem.title.igpu").format(
            reserved=render.size(snapshot.pi_firmware.gpu_bytes))
    _heading(lines, style, heading)
    swap = bool(memory.swap_total_bytes)
    _rows(lines, style, (
        (_("sys.mem.used"), _("sys.value.pct").format(
            valor=render.size(memory.used_bytes),
            pct=render.whole_share(memory.used_bytes, memory.total_bytes))
         if memory.used_bytes is not None and memory.used_percent is not None else None),
        (_("sys.mem.available"), render.size(memory.available_bytes)),
        (_("sys.mem.apps"), render.size(memory.apps_bytes)),
        (_("sys.mem.cache"), render.size(memory.cache_bytes)),
        (_("sys.mem.swap"), render.size(memory.swap_total_bytes) if swap else _("sys.noswap")),
        (_("sys.mem.swapused"), _("sys.value.pct").format(
            valor=render.size(memory.swap_used_bytes),
            pct=render.whole_share(memory.swap_used_bytes, memory.swap_total_bytes))
         if swap and memory.swap_used_percent is not None else None)))
    if (traffic := snapshot.memory_traffic) is not None:
        _rows(lines, style, (
            (_("memory.traffic.read"), render.rate(traffic.read_bytes_s)),
            (_("memory.traffic.write"), render.rate(traffic.write_bytes_s)),
            (_("memory.traffic.cpu"), render.rate(traffic.cpu_bytes_s)
             if traffic.cpu_bytes_s is not None else None)))
        if traffic.processor is not None:
            lines.append(_row(style, "", style.dim(
                _("memory.traffic.note.one").format(n=traffic.processor))))
    modules = [m for m in snapshot.modules if m.populated]
    if warning := render.memory_channel_warning(snapshot.modules, snapshot.cpu.processors):
        lines.append(_row(style, "", style.warn(warning)))
    if warning := render.memory_speed_warning(snapshot.modules):
        lines.append(_row(style, "", style.warn(warning)))
    elif advice := render.memory_profile_advice(snapshot.modules):
        # Nothing is wrong: in the terminal's own colour.
        lines.append(_row(style, "", advice[0]))
    lines.append("")

    for number, module in enumerate(modules, 1):
        _heading(lines, style, _("memory.module.n").format(n=number))
        size = module.size_bytes or (module.spd.capacity_bytes if module.spd else None)
        running = render.memory_speed(module.running_mts)
        _rows(lines, style, (
            (_("memory.field.slot"), module.locator),
            (_("memory.field.vendor"), render.memory_module_maker(module)),
            (_("memory.field.part"), render.memory_module_part(module)),
            (_("memory.field.type"), render.memory_module_type(module)),
            (_("memory.field.size"), render.size(size) if size else None),
            (_("memory.field.rated"), render.memory_rated(module)),
            (_("memory.field.running"), f"{running} MT/s" if running else None),
            (_("memory.field.voltage"), render.memory_voltage(module)),
            (_("memory.field.form"), render.module_form(module)),
            (_("memory.field.bank"), render.memory_bank(module.bank)),
            *render.spd_profile_lines(module.spd)))
        lines.append("")
    if not modules:
        # Without permissions the modules come from their SPD chips, read
        # without asking: fewer fields, but who made them and their speed.
        for number, spd in enumerate(snapshot.spd, 1):
            _heading(lines, style, _("memory.module.n").format(n=number))
            _rows(lines, style, (
                (_("memory.field.vendor"), render.maker(spd.manufacturer)),
                (_("memory.field.chips"), render.maker(spd.dram_manufacturer)),
                (_("memory.field.part"), spd.part_number),
                (_("memory.field.type"), spd.dram_type or spd.module_type),
                (_("memory.field.size"), render.size(spd.capacity_bytes)
                 if spd.capacity_bytes else None),
                (_("memory.field.profiles"), ", ".join(spd.overclock_profiles)),
                *render.spd_profile_lines(spd),
                (_("memory.field.made"), render.made(spd.manufactured_year,
                                                     spd.manufactured_week))))
            lines.append("")
        # Why there are none, in a row: the long why is in «Missing data».
        # A virtual machine has none to read, and Board says it's virtual.
        if not snapshot.spd and not snapshot.cpu.in_virtual_machine:
            why = ("report.need.platform" if snapshot.not_on_this_platform("modules")
                   else "memory.elev.alreadyroot" if snapshot.privileged.already_root
                   else "report.need.root")
            lines.append(_row(style, _("cli.dump.modules"), style.dim(_(why))))
            lines.append("")


def _storage(lines: "_Marked", snapshot: Snapshot, style: Style) -> None:
    """Each disk, as its card on Storage: what it is, its link, its
    temperature and the counters of its diagnosis."""
    for disk in snapshot.disks:
        title = render.disk_label(disk)
        _heading(lines, style, title)
        health = disk.health
        link = render.disk_link(disk)
        smart = disk.keeps_smart
        kind = render.disk_kind(disk.kind) if disk.kind else None
        bus = render.disk_bus(disk.transport) if disk.transport else None
        _rows(lines, style, (
            # The model is in the title; the bus, when it says no more than
            # the kind (NVMe and NVMe).
            (_("storage.col.model"), disk.model if disk.model and disk.model not in title
             else None),
            (_("gpu.field.vendor"), disk.vendor),
            (_("gpu.vram.type"), kind),
            (_("storage.field.rpm"), render.rpm(disk.rotation_rpm) if disk.rotation_rpm else None),
            (_("storage.field.bus"), bus if bus != kind else None),
            (_("storage.field.bridge"), render.maker(disk.usb_bridge) if disk.usb_bridge else None),
            (_("storage.col.size"), render.decimal_size(disk.size_bytes)
             if disk.size_bytes else None),
            (_("gpu.clock.link"), link if link != render.DASH else None)))
        if link_why := render.disk_link_why(disk):
            _wrapped_row(lines, style, "", link_why)
        _rows(lines, style, (
            (_("gpu.sensor.temp"), render.temperature(disk.temp_c)
             if disk.temp_c is not None else None),
            (_("storage.field.templimits"),
             render.temperature_limits(disk.temp_high_c, disk.temp_critical_c)),
            (_("storage.field.hours"), f"{render.thousands(health.power_on_hours)} h"
             if smart and health.power_on_hours else None),
            (_("storage.field.written"), render.decimal_size(health.written_bytes)
             if smart and health.written_bytes and not health.counters_unit_unknown else None),
            (_("storage.field.life"), render.disk_life(health)
             if smart and disk.kind != "HDD" and render.disk_life(health) != render.DASH
             else None)))
        # An SSD whose diagnosis was read and gives no life says why, as its
        # card does: two halves that disagree, a model drivedb.h doesn't know.
        if (smart and disk.kind != "HDD" and health.power_on_hours is not None
                and health.life_left_percent is None):
            _wrapped_row(lines, style, _("storage.field.life"),
                         render.disk_life_missing(health))
        _rows(lines, style, (
            (_("storage.field.firmware"), disk.firmware),
            (_("storage.field.logical"), f"{disk.logical_sector} B"
             if disk.logical_sector else None),
            (_("storage.field.physical"), f"{disk.physical_sector} B"
             if disk.physical_sector else None),
            (_("storage.field.scheduler"), disk.scheduler),
            (_("storage.field.trim"), render.trim(disk))))
        # As root its diagnosis is read with --report only: here, on every
        # reading, it would wake a sleeping disk. Said, not left blank; where
        # a note already says why there is none (a container), not promised.
        if (snapshot.privileged.already_root and disk.asks_for_smart
                and health.power_on_hours is None
                and not any(note.path == "disks.health" and note.need is Need.PLATFORM
                            for note in snapshot.notes)):
            lines.append(_row(style, _("storage.card.health"),
                              style.dim(_("cli.dump.health.report"))))
        lines.append("")


def _network(lines: "_Marked", snapshot: Snapshot, style: Style) -> None:
    """Each card as its own on Network; what a program created (Docker's
    bridges, a VPN's tunnel) apart, a line each, as the page does."""
    cards = [i for i in snapshot.network if i.kind in ("ethernet", "wifi") or i.pci_slot]
    virtual = [i for i in snapshot.network if i not in cards and i.kind != "loopback"]
    for interface in cards:
        _heading(lines, style, render.network_name(interface))
        _rows(lines, style, (
            (_("gpu.sensor.state"), render.interface_state(interface)),
            (_("net.field.speed"), render.link_summary(interface)),
            (_("net.field.channel"), render.wifi_channel(interface.wifi)),
            (_("net.field.signal"), render.wifi_signal(interface.wifi)),
            (_("net.field.cardmax"), _("board.pci.asleep") if interface.asleep
             else render.card_maximum(interface)),
            (_("storage.col.model"), render.network_model(interface)),
            (_("gpu.field.driver"), interface.driver),
            (_("net.field.ipv4"), interface.ipv4),
            (_("net.field.mask"), interface.netmask),
            (_("net.field.ipv6"), ", ".join(interface.ipv6)),
            (_("net.field.gateway"), interface.gateway),
            (_("net.field.mac"), interface.mac),
            (_("net.field.slot"), interface.pci_slot),
            (_("net.field.usbport"), render.usb_port(interface.usb_port))))
        if narrower := render.usb_narrower(interface):
            _wrapped_row(lines, style, "", narrower)
        lines.append("")
    if virtual:
        _heading(lines, style, _("net.card.virtual"))
        # Docker makes a bridge per network, and one with no container
        # running has no link: twenty of those, a line between them.
        idle = [i for i in virtual if privacidad.is_docker_bridge(i.name)
                and (not i.up or i.carrier is False)]
        shown = [i for i in virtual if i not in idle]
        width = max(len(i.name) for i in shown) if shown else 0
        for interface in shown:
            lines.append(_row(style, interface.name, " · ".join(part for part in (
                render.interface_state(interface), interface.ipv4) if part), width))
        if idle:
            every = len(idle) == sum(privacidad.is_docker_bridge(i.name) for i in virtual)
            lines.append(_row(style, "Docker", render.counted(
                "cli.dump.bridges.alldown" if every else "cli.dump.bridges.down", len(idle)),
                max(width, len("Docker"))))
        lines.append("")


# The widest a USB device's name gets in Devices: past it, it is cut.
USB_NAME_WIDTH = 40


def _devices(lines: "_Marked", snapshot: Snapshot, style: Style) -> None:
    """What hangs off USB, the sound cards, the cameras and the Bluetooth
    adapters, as on Devices."""
    if snapshot.usb_devices:
        _heading(lines, style, _("dev.card.usb"))
        # The names are long and of any length: the column as wide as the
        # longest, up to a limit past which a name is cut, and always a gap
        # before the maker.
        names = [render.usb_name(device) for device in snapshot.usb_devices]
        width = min(max(len(name) for name in names), USB_NAME_WIDTH) + 2
        for name, device in zip(names, snapshot.usb_devices):
            if len(name) > USB_NAME_WIDTH:
                name = name[:USB_NAME_WIDTH - 1] + "…"
            lines.append(_row(style, name, " · ".join(part for part in (
                render.usb_maker(device), render.usb_speed(device.speed_mbps)
                if device.speed_mbps else None) if part and part != render.DASH), width))
        lines.append("")
    if snapshot.sound_cards:
        _heading(lines, style, _("dev.card.sound"))
        for card in snapshot.sound_cards:
            # An HDMI card says which graphics card it is, as on Devices.
            gpu = (render.sound_graphics(card.pci_slot, True, snapshot.gpus,
                                         snapshot.pci_devices)
                   if card.kind == "hdmi" else None)
            lines.append(f"  {render.sound_card(card, gpu)}")
        lines.append("")
    if snapshot.cameras:
        _heading(lines, style, _("dev.card.cameras"))
        for camera in snapshot.cameras:
            lines.append(_row(style, camera.name or _("dev.camera.generic"),
                              _("dev.camera.virtual" if camera.virtual else "dev.camera.real")))
        lines.append("")
    if snapshot.bluetooth:
        _heading(lines, style, _("dev.card.bluetooth"))
        for adapter in snapshot.bluetooth:
            lines.append(_row(style, adapter.product or adapter.name or _("dev.bt.generic"),
                              adapter.bus or ""))
        lines.append("")


def _battery(lines: "_Marked", snapshot: Snapshot, style: Style) -> None:
    """Each battery, as Battery: its health, charge and cell."""
    for battery in snapshot.batteries:
        title = " ".join(x for x in (battery.manufacturer, battery.model) if x)
        _heading(lines, style, title or _("bat.unnamed"))
        # A battery that gives nothing: why, where its figures would be,
        # as the window says it on hover (docs/convenciones.md).
        for line in _indented(render.battery_empty_why(battery)):
            lines.append(style.dim(line))
        health = battery.health_percent
        _rows(lines, style, (
            (_("bat.health"), f"{render.percent(health)}   " + style.dim(_("bat.health.of").format(
                full=render.watt_hours(battery.full_wh),
                design=render.watt_hours(battery.design_wh))) if health is not None else None),
            (_("bat.charge"), " · ".join(part for part in (
                render.percent(battery.percent) if battery.percent is not None else None,
                _(battery.status).lower() if battery.status else None) if part)),
            (_("bat.power"), render.watts(battery.power_w) if battery.power_w is not None
             else None),
            ("", render.counted("bat.cycles.n", battery.cycles) if battery.cycles else None),
            (_("bat.tech"), battery.technology),
            (_("bat.voltage"), render.volts(battery.voltage_v) if battery.voltage_v else None),
            (_("bat.voltage.design"), render.volts(battery.design_voltage_v)
             if battery.design_voltage_v else _impossible_design(battery))))
        lines.append("")


def _impossible_design(battery) -> Optional[str]:
    """«— (why)» for a design voltage no computer's pack can have, as the
    window says it on hover; None, and no row, for one not given."""
    if not battery.impossible_design_voltage_v:
        return None
    why = _("bat.na.designvoltage.impossible").format(
        voltage=f"{battery.impossible_design_voltage_v:.2f} V")
    return f"{render.DASH} ({why})"


def _system(lines: "_Marked", snapshot: Snapshot, style: Style) -> None:
    """The system, as its page: the distribution, the kernel, the session
    and how long it's been up."""
    system = snapshot.system
    _heading(lines, style, system.distribution or _("sys.unknown"))
    _rows(lines, style, (
        (_("sys.field.version"), system.version_id),
        (_("sys.os.variant"), system.variant),
        (_("sys.kernel.name"), system.kernel),
        (_("sys.kernel.arch"), system.architecture),
        (_("sys.kernel.init"), system.init),
        (_("sys.kernel.container"),
         render.container_name(system.container) if system.container else None),
        (_("sys.kernel.desktop"), " ".join(x for x in (system.desktop, system.desktop_version)
                                           if x)),
        (_("sys.field.session"), system.session_type),
        (_("sys.kernel.shell"), system.shell),
        (_("sys.field.hostname"), system.hostname),
        (_("sys.field.uptime"), render.uptime(system.uptime_seconds)
         if system.uptime_seconds else None),
        (_("sys.act.processes"), render.thousands(system.processes)
         if system.processes else None),
        (_("sys.act.threads"), render.thousands(system.threads) if system.threads else None),
        (_("sys.kernel.tainted"), render.tainted(system.tainted, render.taint_culprits(snapshot))
         if system.tainted is not None else None),
        (_("sys.act.kernelerrors"),
         render.kernel_errors(system.kernel_errors, system.kernel_journal_readable,
                              system.cpu_vendor_id))))
    lines.append("")
    _kernel_messages(lines, system, style)


def _kernel_messages(lines: "_Marked", system, style: Style) -> None:
    """The kernel's errors, the most repeated first and as many as the page
    lists; then what it wrote as an error and isn't a fault, dimmed, each
    with why."""
    errors, harmless = harmless_errors.split(system.kernel_errors or (), system.cpu_vendor_id)
    if errors:
        _heading(lines, style, _("sys.card.kernelerrors"))
        for text, times in sorted(errors, key=lambda g: -g[1])[:render.KERNEL_ERRORS_SHOWN]:
            for line in _indented(render.kernel_message(text, times), "  "):
                lines.append(line)
        if (rest := len(errors) - render.KERNEL_ERRORS_SHOWN) > 0:
            lines.append(f"  {style.dim(render.counted('sys.kerr.more', rest))}")
        lines.append("")
    if harmless:
        _heading(lines, style, _("sys.card.kernelharmless"))
        for text, times, reason in harmless:
            for line in (*_indented(render.kernel_message(text, times), "  "),
                         *_indented(render.harmless_reason(reason))):
                lines.append(style.dim(line))
        lines.append("")


# As wide as «3.60 GHz»: what a thread's clock takes in «Per core».
CLOCK_WIDTH = 8
# After the last clock of a thread at rest, dimmed: a mark too, for where
# there is no colour, in a place of its own so that nothing moves with it.
REST_MARK = "*"


def _per_core_clock(logical, style: Style) -> str:
    """A thread's clock for «Per core», right-aligned in eight places and one
    more for the mark of one at rest."""
    if logical.clock_at_rest:
        return style.dim(f"{render.hz(logical.last_clock_hz):>{CLOCK_WIDTH}}{REST_MARK}")
    return f"{render.hz(logical.freq_hz):>{CLOCK_WIDTH}} "


def _rest_legend(any_at_rest: bool, style: Style) -> str:
    """What the mark means, on the line of what has it: it comes and goes
    without a line more or less."""
    return style.dim(f"   {REST_MARK} {_('cli.at_rest.legend')}") if any_at_rest else ""


def _clock_now(clocks, style: Style, with_multiplier: bool = True) -> str:
    """A processor's clock and its multiplier, where it has one; at rest, the
    last one there was, said so."""
    if clocks.at_rest and clocks.last_hz:
        return f"{render.hz(clocks.last_hz)}  {style.dim('(' + _('cli.at_rest.last') + ')')}"
    now = render.cpu_clock(clocks.current_hz, clocks.at_rest)
    return f"{now}  {render.multiplier(clocks.multiplier)}" if with_multiplier else now


def sensors_text(snapshot: Snapshot, style: Style) -> str:
    """The sensor tree, as `--sensors` shows it."""
    lines = []
    for categories in snapshot.sensor_tree().values():
        # What nobody measures isn't shown (`dump`), nor a device left empty.
        measured = {category: kept for category, sensors in categories.items()
                    if (kept := [s for s in sensors if not s.placeholder])}
        if not measured:
            continue
        lines.append(style.bold(Snapshot.device_name(categories)))
        for category, sensors in measured.items():
            # The category is a key («cat.temperature»): translated, as in the
            # window and the report.
            lines.append(f"  {style.dim(_(category))}"
                         + _rest_legend(any(s.at_rest for s in sensors), style))
            for sensor in sensors:
                lines.append(f"    {_label_cell(sensor.label, 24, '    ')} "
                             + _reading_cell(sensor, 14, style))
    if snapshot.supply is not None:
        lines.append(render.supply_line(snapshot.supply))
        if snapshot.supply.seen:
            lines.append(_("supply.hint"))
    return "\n".join(lines)


def _reading_cell(sensor, width: int, style: Style) -> str:
    """A sensor's reading, right-aligned in `width`, and its mark: past its
    limit, or a clock at rest. A thread's clock always has the mark's place,
    so the columns of `--watch` stay as wide whoever rests."""
    text = f"{_reading(sensor):>{width}}"
    if sensor.at_rest:
        return style.dim(text + REST_MARK)
    if sensor.alarm:
        return text + style.warn(" ⚠")
    return text + " " if PER_THREAD_CLOCK.fullmatch(sensor.key) else text


def _reading(sensor) -> str:
    """A sensor's reading, as the dump and `--sensors` both write it: a
    temperature through its format, a thread at rest with its last clock (a
    dash before any), fans and energy whole, voltages to the millivolt, the
    rest to one decimal. `--sensors` had its own, and its fans came out
    «882.0 RPM»."""
    if sensor.kind is SensorKind.TEMPERATURE:
        # What can't be one (−273.1 °C, a Surface's for a probe it hasn't)
        # says nothing, as in the window.
        return render.temperature(sensor.value) if sensor.plausible else render.DASH
    if sensor.kind in render.TRAFFIC:
        # As the window writes them: whole where a tenth says nothing.
        return f"{render.sensor_value(sensor.value, sensor.kind)} {sensor.unit}"
    value = sensor.last_value if sensor.at_rest else sensor.value
    if value is None:
        return render.DASH
    digits = 0 if sensor.kind.value in ("fan", "energy") else (
        3 if sensor.kind.value == "voltage" else 1)
    return f"{value:.{digits}f} {sensor.unit}".strip()


# A screen of its own, with the cursor hidden, and the terminal's given back:
# what `htop` and `watch` do, so that what was on the terminal is still there.
SCREEN_ON = "\033[?1049h\033[?25l"
SCREEN_OFF = "\033[?25h\033[?1049l"


class _Terminated(Exception):
    """SIGTERM while watching: it unwinds as Ctrl+C does, through `finally`,
    so the terminal is given back."""


def _terminated(_signum, _frame) -> None:
    raise _Terminated


# The mouse's wheel, reported as SGR sequences (1006) rather than bytes a
# wide terminal can't fit: what htop turns on, and off when it leaves.
MOUSE_ON = "\033[?1000h\033[?1006h"
MOUSE_OFF = "\033[?1006l\033[?1000l"
# The keys `--watch` answers, as xterm sends them; VTE, Konsole, kitty,
# Alacritty and the Linux console send the same. Each cursor key has two
# forms: the second is the one sent in the cursor's application mode.
WATCH_KEYS = (
    (b"\033[A", "up"), (b"\033OA", "up"), (b"\033[B", "down"), (b"\033OB", "down"),
    (b"\033[5~", "page_up"), (b"\033[6~", "page_down"),
    (b"\033[H", "home"), (b"\033OH", "home"), (b"\033[1~", "home"), (b"\033[7~", "home"),
    (b"\033[F", "end"), (b"\033OF", "end"), (b"\033[4~", "end"), (b"\033[8~", "end"),
    (b"q", "quit"), (b"Q", "quit"))
_MOUSE = re.compile(rb"\033\[<(\d+);\d+;\d+[Mm]")
# Any other sequence, skipped whole so none of its bytes reads as a key.
_SEQUENCE = re.compile(rb"\033(?:\[[0-?]*[ -/]*[@-~]|O.)?")
# How many lines a turn of the wheel moves, as in most terminals.
WHEEL_LINES = 3
_ANSI = re.compile(r"\033\[[0-9;]*m")
# Alike lines in a row (each CPU's use, each core's temperature) before they
# are worth columns, the fewest lines a column keeps, and the gap between.
COLUMN_RUN = 8
COLUMN_ROWS = 4
COLUMN_GAP = 4


def watch_keys(data: bytes) -> list[str]:
    """What was pressed, in order, of the keys `--watch` answers: the rest
    is skipped. A wheel turn with Shift, Alt or Ctrl held is still one."""
    found = []
    at = 0
    while at < len(data):
        mouse = _MOUSE.match(data, at)
        if mouse:
            button = int(mouse.group(1)) & ~(4 | 8 | 16)
            if button in (64, 65):
                found.append("wheel_up" if button == 64 else "wheel_down")
            at = mouse.end()
            continue
        for sequence, name in WATCH_KEYS:
            if data.startswith(sequence, at):
                found.append(name)
                at += len(sequence)
                break
        else:
            other = _SEQUENCE.match(data, at)
            at = other.end() if other else at + 1
    return found


def help_bar(keys: str, where: str, width: int) -> str:
    """The last line of `--watch`, as htop's and nano's: the keys on the
    left, which lines are seen on the right when not all fit, the whole
    width filled, so that its background reads as a bar. Cut, never
    wrapped: a wrapped last line would scroll the whole screen."""
    gap = width - len(keys) - len(where)
    line = f"{keys}{' ' * gap}{where}" if where and gap >= 2 else keys
    return line[:width].ljust(width)


def _visible(line: str) -> int:
    return len(_ANSI.sub("", line))


def cut_to(line: str, width: int) -> str:
    """`line` no wider than `width` on screen: what is past it goes, its
    colors don't count, and a color left open is closed. A line wider than
    the terminal wraps, and the screen below it moves down a line."""
    if _visible(line) <= width:
        return line
    kept, seen, at = [], 0, 0
    while at < len(line) and seen < width:
        if escape := _ANSI.match(line, at):
            kept.append(escape.group())
            at = escape.end()
            continue
        kept.append(line[at])
        seen += 1
        at += 1
    return "".join(kept) + ("\033[0m" if "\033[" in line else "")


def _alike(line: str) -> Optional[tuple[int, str]]:
    """A numbered row's indent and its label with the numbers out, or None:
    «CPU 3   12 %» and «CPU 11   4 %» are alike, «Total   13 %» isn't."""
    plain = _ANSI.sub("", line)
    label = re.split(r"\s{2,}", plain.strip(), maxsplit=1)[0]
    if not re.search(r"\d", label):
        return None
    return len(plain) - len(plain.lstrip(" ")), re.sub(r"\d+", "#", label)


def in_columns(text: str, width: int) -> str:
    """`text` with each long run of alike rows in as many columns as fit in
    `width`, read down each column; with no room for two, as it was."""
    lines = text.splitlines()
    result: list[str] = []
    at = 0
    while at < len(lines):
        kind = _alike(lines[at])
        end = at + 1
        while kind is not None and end < len(lines) and _alike(lines[end]) == kind:
            end += 1
        run = lines[at:end]
        result.extend(_columned(run, kind[0], width) if kind and len(run) >= COLUMN_RUN else run)
        at = end
    return "\n".join(result)


def _columned(run: list[str], indent: int, width: int) -> list[str]:
    cell = max(_visible(line) for line in run) - indent
    count = min((width - indent + COLUMN_GAP) // (cell + COLUMN_GAP), len(run) // COLUMN_ROWS)
    if count < 2:
        return run
    rows = -(-len(run) // count)
    columned = []
    for row in range(rows):
        cells = [run[column * rows + row][indent:] for column in range(count)
                 if column * rows + row < len(run)]
        padded = [part + " " * (cell - _visible(part)) for part in cells[:-1]]
        columned.append(" " * indent + (" " * COLUMN_GAP).join(padded + cells[-1:]))
    return columned


def _terminal_size(out) -> os.terminal_size:
    """The size of the terminal `out` writes to; of the program's own one if
    it can't be asked (a file object without a descriptor) or doesn't know: a
    serial console says 0 by 0, and nothing fits in that."""
    try:
        size = os.get_terminal_size(out.fileno())
    except (OSError, ValueError, AttributeError, io.UnsupportedOperation):
        size = os.terminal_size((0, 0))
    if size.columns > 0 and size.lines > 0:
        return size
    size = shutil.get_terminal_size()
    # Python 3.10 repeats the 0 of that console; the ones after it don't.
    return os.terminal_size((size.columns or 80, size.lines or 24))


def _descriptor(stream) -> Optional[int]:
    """The descriptor `stream` writes to; None without one."""
    try:
        return stream.fileno()
    except (OSError, ValueError, AttributeError, io.UnsupportedOperation):
        return None


def _same_file(one, other) -> bool:
    """Whether two streams end in the same file or pipe."""
    ends = [_descriptor(stream) for stream in (one, other)]
    if None in ends:
        return False
    try:
        return os.path.samestat(*map(os.fstat, ends))
    except OSError:
        return False


def _pause(sources: list[int], seconds: float) -> list[int]:
    """Wait `seconds`, or until one of `sources` can be read: those that
    can. With nothing to listen to, just the wait."""
    if not sources:
        time.sleep(seconds)
        return []
    try:
        return select.select(sources, [], [], seconds)[0]
    except InterruptedError:                        # pragma: no cover
        return []


def _noted(_signum, _frame) -> None:
    """A signal whose number is already in `_Screen`'s pipe: with no handler
    it would take its default action, and not be written."""


class _Screen:
    """`--watch` on a terminal, as `htop`: a screen of its own, the cursor
    hidden, no echo of what is typed, and the keys and the mouse's wheel to
    move through what doesn't fit; `q` ends it. It redraws as soon as the
    terminal changes size, with what it already read, and gives everything
    back as it was however it ends, and while it is stopped with Ctrl+Z.

    `keys` is the terminal's input, or None when there is none to read
    (the input is a file or another program): then it only redraws."""

    def __init__(self, out, keys, style: Style) -> None:
        self.out, self.style = out, style
        self.keys = keys.fileno() if keys is not None else None
        self.text = ""
        self.top = 0
        self._saved = None
        self._woken = None
        self._previous_winch = self._previous_tstp = None
        self._previous_wakeup = -1

    def __enter__(self) -> "_Screen":
        if self.keys is not None:
            self._saved = termios.tcgetattr(self.keys)
        self._take()
        if threading.current_thread() is threading.main_thread():
            # A signal only writes its number in a pipe; the wait wakes, reads
            # it and does the rest. Not from a handler: it may come in the
            # middle of a write to the screen, where another is an error.
            # And written as the signal arrives (`set_wakeup_fd`): a handler
            # of Python's would wait, if it came just before the wait began,
            # until the wait ended.
            self._woken = os.pipe()
            for end in self._woken:
                os.set_blocking(end, False)
            self._previous_wakeup = signal.set_wakeup_fd(self._woken[1],
                                                         warn_on_full_buffer=False)
            self._previous_winch = signal.signal(signal.SIGWINCH, _noted)
            self._previous_tstp = signal.signal(signal.SIGTSTP, _noted)
        return self

    def __exit__(self, *_exc) -> None:
        if self._woken is not None:
            signal.signal(signal.SIGWINCH, self._previous_winch)
            signal.signal(signal.SIGTSTP, self._previous_tstp)
            signal.set_wakeup_fd(self._previous_wakeup)
            for end in self._woken:
                os.close(end)
        self._give_back()

    def _take(self) -> None:
        self.out.write(SCREEN_ON + (MOUSE_ON if self.keys is not None else ""))
        self.out.flush()
        if self.keys is not None:
            # Without echo and a key at a time; Ctrl+C still interrupts.
            tty.setcbreak(self.keys, termios.TCSANOW)

    def _give_back(self) -> None:
        if self._saved is not None:
            termios.tcsetattr(self.keys, termios.TCSADRAIN, self._saved)
        self.out.write((MOUSE_OFF if self.keys is not None else "") + SCREEN_OFF)
        self.out.flush()

    def _stop(self) -> None:
        """Ctrl+Z: the terminal given back before stopping, as the shell
        expects it, and taken again on `fg`."""
        self._give_back()
        signal.signal(signal.SIGTSTP, signal.SIG_DFL)
        os.kill(os.getpid(), signal.SIGTSTP)
        # Here again after SIGCONT. Ctrl+Z pressed twice was one stop.
        self._signals()
        signal.signal(signal.SIGTSTP, _noted)
        self._take()

    def _signals(self) -> bytes:
        """The numbers of the signals that came since the last time."""
        came = b""
        while more := _read_some(self._woken[0]):
            came += more
        return came

    def show(self, text: str) -> None:
        self.text = text
        self.draw()

    def draw(self) -> None:
        size = _terminal_size(self.out)
        lines = [cut_to(line, size.columns)
                 for line in in_columns(self.text, size.columns).splitlines()]
        room = max(size.lines - 1, 1)
        self.top = max(0, min(self.top, len(lines) - room))
        where = ""
        if len(lines) > room:
            where = _("cli.watch.lines").format(first=self.top + 1, total=len(lines),
                                                last=min(self.top + room, len(lines)))
        self.out.write("\033[H\033[2J" + "\n".join(lines[self.top:self.top + room] + [""])
                       + self.style.reverse(help_bar(_("cli.watch.bar"), where, size.columns)))
        self.out.flush()

    def wait(self, seconds: float) -> bool:
        """Answer keys, resizes and Ctrl+Z for `seconds`; False when `q`
        ends it."""
        deadline = time.monotonic() + seconds
        sources = [fd for fd in (self.keys, self._woken and self._woken[0]) if fd is not None]
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                return True
            ready = _pause(sources, left)
            if self._woken is not None and self._woken[0] in ready:
                if signal.SIGTSTP in self._signals():
                    self._stop()
                self.draw()
            if self.keys is not None and self.keys in ready:
                pressed = watch_keys(_read_some(self.keys))
                if "quit" in pressed:
                    return False
                if pressed:
                    self._move(pressed)
                    self.draw()

    def _move(self, pressed: list[str]) -> None:
        page = max(_terminal_size(self.out).lines - 2, 1)
        steps = {"up": -1, "down": 1, "wheel_up": -WHEEL_LINES, "wheel_down": WHEEL_LINES,
                 "page_up": -page, "page_down": page}
        for key in pressed:
            if key == "home":
                self.top = 0
            elif key == "end":
                self.top = len(self.text.splitlines()) * 2   # clamped when drawn
            else:
                self.top = max(0, self.top + steps.get(key, 0))


def _read_some(fd: int) -> bytes:
    try:
        return os.read(fd, 1024)
    except (BlockingIOError, InterruptedError):
        return b""


# How often, while it waits, `--watch` reads what is read between samples,
# as the window does (its sampler's ENTRE_LECTURAS_MS).
BETWEEN_S = 0.25


def _sleep(seconds: float) -> bool:
    time.sleep(seconds)
    return True


def _wait_reading(collector: Collector, seconds: float, wait) -> bool:
    """Wait `seconds` with `wait` (False to stop), reading between samples
    what the window reads (`Collector.between_samples`): a Radeon's power
    and amdgpu's usage are the interval's mean, as in the window. `--cli`
    and `--report` take one sample and have no between: one reading each.
    With nothing to read between, one wait, as before."""
    if not collector.wants_between_samples():
        return wait(seconds)
    deadline = time.monotonic() + seconds
    while True:
        left = deadline - time.monotonic()
        if left <= 0:
            return True
        between = collector.wants_between_samples()
        if not wait(min(left, BETWEEN_S) if between else left):
            return False
        if between and deadline - time.monotonic() > 0:
            collector.between_samples()


def watch(collector: Collector, style: Style, interval: float,
          only_sensors: bool = False, out=None, body=None, plain: bool = False,
          keys=None) -> int:
    """Repeat every `interval` seconds. With `--sensors`, only the sensor
    tree: the help gives that as an example («the sensors, every second»)
    and the whole dump came out. `body`, what each turn shows of a snapshot,
    when it is something else (`--only`, `--get`, `--json`).

    On a terminal, on a screen of its own (`_Screen`), with `keys` the
    terminal's input when there is one. To a file or another program, no
    escape sequence: each turn goes under the last, with its time; `plain`,
    each turn a line and nothing else (JSON Lines).
    """
    out = sys.stdout if out is None else out
    collector.interval_s = interval
    previous = None
    if threading.current_thread() is threading.main_thread():
        previous = signal.signal(signal.SIGTERM, _terminated)
    try:
        if out.isatty():
            with _Screen(out, keys, style) as screen:
                while True:
                    snapshot = collector.snapshot()
                    screen.show(body(snapshot) if body else sensors_text(snapshot, style)
                                if only_sensors else dump(snapshot, style))
                    if not _wait_reading(collector, interval, screen.wait):
                        return 0
        while True:
            snapshot = collector.snapshot()
            text = (body(snapshot) if body else sensors_text(snapshot, style)
                    if only_sensors else dump(snapshot, style))
            out.write(f"{text}\n" if plain else f"── {datetime.now():%H:%M:%S}\n{text}\n\n")
            out.flush()
            _wait_reading(collector, interval, _sleep)
    except (KeyboardInterrupt, _Terminated):
        return 0
    finally:
        if previous is not None:
            signal.signal(signal.SIGTERM, previous)


# The sections `--only` takes: the full report's, by their English names.
# Written here rather than imported from the interface, so the help comes out
# without Qt; a test checks them against the report's.
SECTIONS = ("home", "cpu", "caches", "board", "memory", "graphics", "storage",
            "network", "devices", "battery", "system", "benchmark", "sensors")

# What each section is in `--json`: its keys at the top. Home sums up the
# others and the benchmarks are not in a snapshot, so they have none there.
JSON_SECTIONS = {
    "cpu": ("cpu",),
    "caches": ("cpu",),
    "board": ("board", "platform"),
    "memory": ("modules", "spd", "memory_array", "memory_traffic"),
    "graphics": ("gpus", "usb_display_outputs"),
    "storage": ("disks",),
    "network": ("network",),
    "devices": ("pci_devices", "usb_devices", "sound_cards", "cameras", "bluetooth"),
    "battery": ("batteries",),
    "system": ("system",),
    "sensors": ("sensors", "driver_hints"),
}
# The keys that belong to no section: how the reading went.
SECTIONLESS_KEYS = ("monotonic_ns", "privileged", "capabilities", "notes", "failures",
                    "update_check", "first_reading")
# What the terminal dump shows.
DUMP_SECTIONS = ("cpu", "caches", "board", "memory", "graphics", "storage", "network",
                 "devices", "battery", "system", "sensors")

# `--watch`'s shortest turn: each one reads and prints the whole machine,
# and more often than once a second costs more than it shows.
WATCH_MIN_S = 1.0


def qt_can_start() -> bool:
    """Whether Qt can start here, for the full report, which builds the
    window without a screen.

    On a processor without x86-64-v2, Qt 6.10 and later die with «Illegal
    instruction» while loading, before anything can be said. Inside the
    AppImage, Python's guard can't tell which PySide6 it carries (it is
    copied, not installed), so it looks at the build's mark: `-compat`
    carries a Qt that starts on any x86-64.
    """
    import importlib.util

    if importlib.util.find_spec("PySide6") is None:
        return False
    from .ui import guarda

    if not guarda.banderas_que_faltan():
        return True
    if (build_id() or "").endswith("-compat"):
        return True
    version = guarda.version_de_pyside()
    return version is not None and version < (6, 10)


def qt_missing_library() -> Optional[str]:
    """What the system lacks for Qt's widgets, or None. The AppImage leaves
    the graphics driver's libraries to the system (libGL, libEGL, X11…); on a
    system without them, a server or a minimal container, the full report
    died with a traceback. Only after `qt_can_start`: loading Qt on a
    processor without x86-64-v2 kills the process."""
    try:
        import PySide6.QtWidgets  # noqa: F401
    except ImportError as error:
        return str(error)
    return None


def add_terminal_options(everyday, testers) -> None:
    """The terminal's options: what anyone uses in `everyday`, what testers
    use in `testers`. Both are the parser itself, or two groups of the help
    (`options.help_text`). The one-letter forms are for what is used most.
    """
    everyday.add_argument("--cli", action="store_true", help=_("cli.opt.cli"))
    everyday.add_argument("-r", "--report", nargs="?", const="-",
                          metavar=_("cli.metavar.file"), help=_("cli.opt.report"))
    everyday.add_argument("--send", nargs="?", const="", metavar=_("cli.metavar.file"),
                          help=_("cli.opt.send"))
    everyday.add_argument("--short", action="store_true", help=_("cli.opt.short"))
    everyday.add_argument("--without-permissions", action="store_true",
                          help=_("cli.opt.withoutperms"))
    everyday.add_argument("--with-identifiers", action="store_true", help=_("cli.opt.ids"))
    everyday.add_argument("-j", "--json", action="store_true", help=_("cli.opt.json"))
    everyday.add_argument("-s", "--sensors", action="store_true", help=_("cli.opt.sensors"))
    everyday.add_argument("-w", "--watch", nargs="?", type=float, const=1.0,
                          metavar=_("cli.metavar.seconds"), help=_("cli.opt.watch"))
    everyday.add_argument("--only", metavar=_("cli.metavar.sections"),
                          help=_("cli.opt.only").format(
                              sections=", ".join(SECTIONS),
                              # What the screen lacks, from the lists
                              # themselves: the help once promised what the
                              # dump didn't have.
                              missing=render.enumeration(
                                  [s for s in SECTIONS if s not in DUMP_SECTIONS])))
    everyday.add_argument("--get", action="append", metavar=_("cli.metavar.key"),
                          help=_("cli.opt.get"))
    everyday.add_argument("--no-color", action="store_true", help=_("cli.opt.nocolor"))
    everyday.add_argument("--completion", choices=completions.SHELLS,
                          help=_("cli.opt.completion"))
    # One test for now: a value only when there are more to choose from.
    testers.add_argument("--cpu-test", nargs="?", const="render", choices=("render",),
                         help=_("cli.opt.cputest"))
    testers.add_argument("--threads", choices=("all", "one"),
                         help=_("cli.opt.cputest.threads"))
    testers.add_argument("--duration", type=float,
                         metavar=_("cli.metavar.seconds"), help=_("cli.opt.cputest.seconds"))
    testers.add_argument("--db-info", action="store_true", help=_("cli.opt.dbinfo"))


def add_version(target) -> None:
    target.add_argument("--version", action="version", help=_("cli.version"),
                        version=f"silux {__version__}"
                                + (f" ({build_id()})" if build_id() else ""))


def build_parser() -> argparse.ArgumentParser:
    """The terminal dump's options.

    Kept apart so they can be listed without running anything: the AppImage
    dispatches between the interface and this by how it is called, and a
    test checks against this list that none is left out. Its `--help` is
    the one help, the window's and the terminal's.
    """
    from .options import Parser, how_to_call

    _window, terminal = how_to_call()
    from .options import add_both_options

    parser = Parser(prog=terminal)
    add_terminal_options(parser, parser)
    add_both_options(parser)
    add_version(parser)
    return parser


class CpuTestProgress:
    """How a processor test goes, on the standard error: the standard output
    has its result and nothing else.

    On a terminal, one line written over itself every second; anywhere else,
    a file or a pipe, a line every `LINE_EVERY_S`. From a thread of its own:
    a terminal somebody paused (Ctrl+S) holds whoever writes on it, and that
    can't be the one that hears the test. And straight to the descriptor:
    what a stream couldn't write it tries again as Python ends, which then
    waits for its lock, or ends in an error."""

    EVERY_S = 1.0
    LINE_EVERY_S = 30.0

    def __init__(self) -> None:
        self._out = sys.stderr
        terminal = self._out is not None and self._out.isatty()
        # Closed (`2>&-`), or the very file the result goes to (`2>&1`, and
        # `nohup`, which does it by itself): nothing is said.
        self._silent = self._out is None or (not terminal and _same_file(sys.stdout, self._out))
        self._over_itself = terminal and os.environ.get("TERM", "dumb") != "dumb"
        self._plan = self._live = None
        self._told_s: Optional[float] = None
        self._done = threading.Event()
        self._thread = threading.Thread(target=self._follow, daemon=True)

    def start(self, plan):
        """What hears the child of a test with this `plan`."""
        from . import cputest

        if self._silent:
            return None
        # No picture is followed here: without tiles, the units are counted.
        self._plan, self._live = plan, cputest.Live(plan.cpus, 0)
        self._thread.start()
        return self._live.take

    def finish(self) -> None:
        """Say no more; on a terminal, how it was at the end, and off its line."""
        self._done.set()
        if self._live is None:
            return
        self._thread.join(timeout=self.EVERY_S)
        if self._over_itself and self._told_s is not None and not self._thread.is_alive():
            self._tell()
            self._write("\n")

    def _follow(self) -> None:
        while not self._done.wait(self.EVERY_S):
            at = self._live.elapsed_s
            if at and (self._over_itself or self._told_s is None
                       or at - self._told_s >= self.LINE_EVERY_S):
                self._tell()

    def _tell(self) -> None:
        self._told_s = self._live.elapsed_s
        line = render.cpu_test_progress(self._live, self._plan)
        if self._live.rays_per_s is not None:
            line = f"{line} · {render.rays_per_second(self._live.rays_per_s)}"
        if self._over_itself:
            # One that wraps isn't written over: the row above it stays.
            self._write(f"\r{cut_to(line, _terminal_size(self._out).columns - 1)}\033[K")
        else:
            self._write(f"{line}\n")

    def _write(self, text: str) -> None:
        descriptor = _descriptor(self._out)
        try:
            if descriptor is None:
                self._out.write(text)
            else:
                os.write(descriptor, text.encode(self._out.encoding or "utf-8", "replace"))
        except (OSError, ValueError):
            # Nobody reads it any more: the test goes on.
            self._done.set()


def _aside(text: str) -> None:
    """Say it on the standard error. Closed (`2>&-`), Python has none, and
    `print` would leave it among the result."""
    if sys.stderr is not None:
        print(text, file=sys.stderr)


def cpu_test(collector: Collector, threads: str, seconds: float) -> int:
    """Run the processor test and print its result as JSON: what a tester
    sends back, with its score and whether the comparison takes it, or why
    not. A test that measured is saved with this machine's others. What it ran
    in comes from the snapshots taken before, during and after it."""
    import dataclasses

    from . import cputest, features

    if not features.native_tests_run_here():
        _aside(_("bench.notx86"))
        return 1
    module = cputest.native_module()
    if module is None:
        _aside(_("cli.cputest.nomodule"))
        return 1
    progress, result = CpuTestProgress(), None
    try:
        result = cputest.run_watched(collector, module.allowed_cpus(), threads, seconds,
                                     progress.start)
    except KeyboardInterrupt:
        pass
    finally:
        progress.finish()
    if result is None:
        # Ctrl+C: said, with no traceback, and no JSON of a test cut short.
        _aside(_("cputest.reason.cancelled"))
        return 130
    # Not saved as root: what runs as root reads and never writes. The
    # result is printed all the same.
    if result.measured and os.geteuid() != 0:
        cputest.append_history(result)
    score, left_out = cputest.score(result), cputest.left_out(result)
    # Last, where a terminal ends. With a decimal, unlike the window's: on a
    # slow board a whole point is some 4 %.
    printed = {**dataclasses.asdict(result),
               "score": None if score is None else round(score, 1),
               "comparable": not left_out, "not_comparable_why": left_out}
    json.dump(printed, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0 if result.measured else 1


def _in_front(out) -> bool:
    """Whether this is what the terminal of `out` has in front, and not a
    job left behind (`silux --cpu-test &`): one that drew there would do it
    over whatever is being typed."""
    try:
        return os.tcgetpgrp(out.fileno()) == os.getpgrp()
    except (OSError, ValueError, AttributeError, io.UnsupportedOperation):
        # Not this session's terminal: nobody else uses it.
        return True


def cpu_test_shown(collector: Collector, threads: str, seconds: float, style: Style) -> int:
    """The processor test on a terminal: a screen while it runs and its
    result after it (`cputest_screen`), saved with this machine's others as
    `cpu_test` does. A terminal that can't move back, or that has something
    else in front, gets lines and not a screen."""
    from . import cputest, cputest_screen, features
    from .options import how_to_call

    if not features.native_tests_run_here():
        _aside(_("bench.notx86"))
        return 1
    module = cputest.native_module()
    if module is None:
        _aside(_("cli.cputest.nomodule"))
        return 1
    out, main_thread = sys.stdout, threading.current_thread() is threading.main_thread()
    dumb = os.environ.get("TERM", "dumb") == "dumb"
    style, drawn = Style(style.enabled and not dumb), not dumb and _in_front(out)
    screen = cputest_screen.Screen(
        out, style, sys.stdin if sys.stdin is not None and sys.stdin.isatty() else None)
    progress, result, earlier, code = CpuTestProgress(), None, [], 130
    previous = signal.signal(signal.SIGTERM, _terminated) if main_thread else None
    try:
        result = cputest.run_watched(collector, module.allowed_cpus(), threads, seconds,
                                     screen.start if drawn else progress.start,
                                     see=screen.state.see if drawn else None)
        # Before the screen goes: a paused terminal holds whoever writes on it.
        earlier = cputest.load_history()
        if result.measured and os.geteuid() != 0:
            cputest.append_history(result)
    except KeyboardInterrupt:
        pass
    except _Terminated:
        code = 143
    finally:
        screen.close()
        progress.finish()
        if previous is not None:
            signal.signal(signal.SIGTERM, previous)
    if result is None:
        _aside(_("cputest.reason.cancelled"))
        return code
    look = cputest_screen.look_of(out, style, _terminal_size(out))
    text = cputest_screen.ended(result, earlier, look, how_to_call()[1], os.geteuid() != 0)
    # What the terminal can't write is a «?», never an error at the very end.
    encoding = out.encoding or "utf-8"
    out.write(text.encode(encoding, "replace").decode(encoding))
    out.flush()
    return 0 if result.measured else 1


def _write_report(path: str, text: str) -> None:
    """The report where it was asked for. As root, as the person who became
    root: `sudo silux --report informe.md` writes in that person's folder,
    and a link left there by anything they run (to a file, or a folder on
    the way) would have root write wherever it points. Written with their
    permissions, the kernel stops it, and the file is theirs."""
    data = text.encode("utf-8")
    if os.geteuid() != 0:
        pathlib.Path(path).write_bytes(data)
        return
    who = privacidad.person()
    if who is not None:
        _write_as(who, path, data)
    else:
        _write_as_root(path, data)


def _write_as(who, path: str, data: bytes) -> None:
    """Write `data` to `path` as `who`, no longer root: the system's `tee`,
    started with their uid, group and groups (dropped in the child before
    it runs, not by a fork of this process, whose threads could hold a
    lock the child would wait on forever)."""
    import subprocess

    from .system_env import system_environment

    try:
        groups = os.getgrouplist(who.pw_name, who.pw_gid)
    except OSError:
        groups = [who.pw_gid]
    done = subprocess.run(["tee", "--", path], input=data, stdout=subprocess.DEVNULL,
                          stderr=subprocess.PIPE, user=who.pw_uid, group=who.pw_gid,
                          extra_groups=groups, env=system_environment(), check=False)
    if done.returncode != 0:
        said = done.stderr.decode("utf-8", "replace").strip()
        raise OSError(said or f"{path}: {os.strerror(errno.EACCES)}")


def _write_as_root(path: str, data: bytes) -> None:
    """Logged in as root, with nobody behind: only into a plain file of its
    own name, looked at before it is opened to write. Not a link, not a
    second name of another file (a hard link), not a device or a FIFO,
    which opening alone can set going."""
    import stat

    try:
        probe = os.open(path, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC)
    except FileNotFoundError:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                             | os.O_CLOEXEC, 0o644)
    else:
        try:
            found = os.fstat(probe)
            if not stat.S_ISREG(found.st_mode) or found.st_nlink != 1:
                raise OSError(errno.EPERM, "not a plain file of its own", path)
            descriptor = os.open(f"/proc/self/fd/{probe}",
                                 os.O_WRONLY | os.O_TRUNC | os.O_CLOEXEC)
        finally:
            os.close(probe)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)


def _comma_list(text: Optional[str]) -> Optional[list[str]]:
    if not text:
        return None
    return [s.strip() for s in text.split(",") if s.strip()]


def _report_language() -> str:
    """The language a report is written in: the one chosen in Settings."""
    from . import settings

    return settings.load().language


def report_text(snapshot: Snapshot, short: bool, sections: Optional[list[str]],
                anonymous: bool, annexed: bool = False) -> tuple[str, bool]:
    """The report and whether it is the full one: with Qt, unless `short`
    is asked; without it, the short one, saying why. The full one, whole,
    carries its annex; the short one only if `annexed` (the one sent), which
    goes without it if both are more than the server takes."""
    too_large = None
    full = not short and qt_can_start()
    missing = qt_missing_library() if full else None
    if missing:
        full = False
        print(_("cli.report.nolibs").format(error=missing), file=sys.stderr)
    elif not short and not full:
        print(_("cli.report.noqt"), file=sys.stderr)
    from . import i18n

    # Content, like the window's pages: in the language chosen in Settings,
    # and the terminal speaks its own again after it.
    with i18n.speaking(_report_language()):
        if full:
            from .ui import full_report
            text = full_report.build(snapshot, sections=sections, anonymous=anonymous)
        else:
            text = report.build(snapshot, anonymous=anonymous)
        # What it read to show all that, to reproduce it in the tests; a
        # chosen part of the report is not for that.
        if (full or annexed) and not sections:
            from . import annex
            block, reason = annex.of_this_machine()
            if annexed and (too_large := annex.too_large_to_send(text, block)) is not None:
                block, reason = None, annex.why_too_large(too_large)
            text = text.rstrip("\n") + "\n" + annex.section(block, reason)
    if too_large is not None:
        # Before the question, and in the terminal's own language.
        print(_("cli.send.noraw").format(reason=annex.why_too_large(too_large)), file=sys.stderr)
    return text, full


# The options that each make an output of their own: two of them don't go
# together, but for those that repeat another (`--watch`).
MODES = (("report", "--report"), ("json", "--json"), ("sensors", "--sensors"),
         ("watch", "--watch"), ("get", "--get"), ("cpu_test", "--cpu-test"),
         ("db_info", "--db-info"), ("completion", "--completion"))
TOGETHER = (frozenset(("watch", "sensors")), frozenset(("watch", "json")),
            frozenset(("watch", "get")), frozenset(("json", "cpu_test")))
# The options that change another's output, and the outputs they change;
# None is the plain dump. `--watch` repeats an output and changes nothing.
MODIFIERS = (("short", "--short", ("report",)),
             ("without_permissions", "--without-permissions", ("report",)),
             ("with_identifiers", "--with-identifiers", ("report", "get")),
             ("anonymous", "--anonymous", (None, "json", "sensors", "get", "report", "watch")),
             ("only", "--only", (None, "json", "report", "watch")),
             ("threads", "--threads", ("cpu_test",)),
             ("duration", "--duration", ("cpu_test",)))


def _on_terminal() -> bool:
    return sys.stdout.isatty()


def clashing(args) -> Optional[str]:
    """Why the options given don't go together, or None: said before
    anything is read or asked for. `--send` says its own."""
    modes = [(dest, name) for dest, name in MODES if getattr(args, dest, None) not in (None, False)]
    for index, (first, first_name) in enumerate(modes):
        for second, second_name in modes[index + 1:]:
            if frozenset((first, second)) not in TOGETHER:
                return _("cli.clash.pair").format(first=first_name, second=second_name)
    # One covers what identifies the machine, the other keeps it.
    if getattr(args, "anonymous", False) and getattr(args, "with_identifiers", False):
        return _("cli.clash.identifiers")
    if args.watch is not None and args.json and _on_terminal():
        return _("cli.clash.watchjson")
    outputs = [dest for dest, _name in modes if dest != "watch"] or [None]
    if "cpu_test" in outputs:
        # `--json` is how the test's result is written, not an output more.
        outputs = ["cpu_test"]
    for dest, name, changes in MODIFIERS:
        if getattr(args, dest, None) in (None, False):
            continue
        other = next((output for output in outputs if output not in changes), "")
        if other == "":
            continue
        needed = [_("cli.clash.dump") if output is None else dict(MODES)[output]
                  for output in changes]
        listed = (needed[0] if len(needed) == 1 else
                  f"{', '.join(needed[:-1])} {_('cli.clash.or')} {needed[-1]}")
        if other is None:
            return _("cli.clash.needs").format(option=name, needed=listed)
        return _("cli.clash.needs.with").format(option=name, other=dict(MODES)[other],
                                                needed=listed)
    return None


def json_line(snapshot: Snapshot) -> str:
    """A snapshot as one line of JSON: `--watch --json` to another program
    writes one a turn (JSON Lines)."""
    return json.dumps(to_jsonable(snapshot), ensure_ascii=False)


# What `--send` doesn't go with: it makes its own report, anonymous, whole.
SEND_CLASHES = (("report", "--report"), ("json", "--json"), ("sensors", "--sensors"),
                ("watch", "--watch"), ("with_identifiers", "--with-identifiers"),
                ("only", "--only"), ("get", "--get"), ("db_info", "--db-info"),
                ("cpu_test", "--cpu-test"), ("completion", "--completion"))

# Why a report wasn't sent, by `report_send.SendError`'s code.
SEND_ERRORS = {"toolarge": "cli.send.err.toolarge", "notutf8": "cli.send.err.notutf8",
               "notreport": "cli.send.err.notreport",
               "notanonymous": "cli.send.err.notanonymous",
               "identifiers": "cli.send.err.identifiers", "folder": "cli.send.err.folder",
               "write": "cli.send.err.write", "unreadable": "cli.send.err.unreadable"}


def send(args, collector_factory=None, upload=None) -> int:
    """`--send`: the anonymous report, whole, written to a private file,
    shown where, and sent only if the person says yes at a terminal and
    the file is still what was written. `--send FILE`: that file, checked
    whole before anything of it is shown or sent."""
    from . import render, report_send
    from .privacidad import readable
    from .report_send import SendError
    from .updates import UpdateError

    clashes = [option for dest, option in SEND_CLASHES if getattr(args, dest, None)]
    if clashes:
        print(_("cli.send.alone").format(options=", ".join(clashes)), file=sys.stderr)
        return 2
    # As root the environment is already Silux's own (`as_root`): the report
    # goes in a folder of root's, which `report_send.private_folder` checks.
    # Before reading anything or asking for a password: without a terminal
    # no one can say yes.
    if not sys.stdin.isatty():
        print(_("cli.send.noterminal"), file=sys.stderr)
        return 1
    try:
        if args.send:
            path = pathlib.Path(args.send)
            data = report_send.read(path)
            report_send.check(data)
        else:
            collector = (collector_factory or Collector)()
            from .privileged.client import already_root
            # As root nothing is asked, --without-permissions or not: the
            # reading is opened all the same, the disks' diagnosis with it.
            if not args.short and (already_root() or not args.without_permissions):
                if not already_root():
                    print(_("cli.report.asking"), file=sys.stderr)
                collector.request_elevation()
            from . import i18n
            with i18n.speaking(_report_language()):
                snapshot = collector.sample()
            text, _full = report_text(snapshot, args.short, None,
                                      anonymous=True, annexed=True)
            path, data = report_send.write(text, report_send.private_folder())
            try:
                report_send.check(data)
            except SendError as error:
                # Silux's own report, and not one it may send: nothing goes,
                # and the file doesn't stay. Not «that file»: they gave none.
                path.unlink(missing_ok=True)
                print(_("cli.send.err.leak" if error.code in ("identifiers", "notanonymous")
                        else "cli.send.err.own").format(code=error.code), file=sys.stderr)
                return 1
    except SendError as error:
        print(_(SEND_ERRORS[error.code]).format(
            detail=render.home_path(readable(str(error)))), file=sys.stderr)
        return 1
    shown = _shown_path(path)
    # As root it is in root's folder: in the person's shell «~» is theirs,
    # and only root can read it.
    written = "cli.send.written.root" if os.geteuid() == 0 else "cli.send.written"
    print(_(written).format(path=shown), file=sys.stderr)
    if not report_send.ask(_("cli.send.question"), sys.stdin, sys.stderr):
        print(_("cli.send.declined").format(path=shown), file=sys.stderr)
        return 1
    # What goes is what was shown: if the file changed meanwhile, nothing.
    if not report_send.unchanged(path, data):
        print(_("cli.send.changed").format(path=shown), file=sys.stderr)
        return 1
    try:
        number = report_send.send(data, upload)
    except KeyboardInterrupt:
        # It may have arrived: the same bytes again get the same number
        # within a day.
        print("\n" + _("cli.send.interrupted").format(path=shown), file=sys.stderr)
        return 130
    except UpdateError as error:
        from .report_upload import retry_from

        # Only the reason, by its code: nothing the server wrote. Sending
        # again is offered only where it may go.
        print(_("cli.send.failed" if retry_from(error.code, error.reset_at) is not None
                else "cli.send.failed.final").format(
            reason=render.upload_cause(error.code, error.reset_at, error.status),
            path=shown), file=sys.stderr)
        return 1
    if args.send:
        print(_("cli.send.sent.file").format(id=number))
    else:
        # Silux's own copy, sent: the person's file stays where it was.
        path.unlink(missing_ok=True)
        print(_("cli.send.sent").format(id=number))
    return 0


def _shown_path(path: pathlib.Path) -> str:
    """A path as the person reads it and copies it into a command: the home
    folder as «~», without control characters, quoted if it needs it."""
    import shlex

    from . import render
    from .privacidad import readable

    # As root, whole: «~» in the person's shell is their folder, not root's.
    shown = readable(str(path) if os.geteuid() == 0 else render.home_path(path))
    if shown.startswith("~/"):
        return "~/" + shlex.quote(shown[2:])
    return shlex.quote(shown)


def main(argv: Optional[list[str]] = None) -> int:
    # The terminal speaks English; the report comes out in the language
    # chosen in Settings (`report_text`).
    from . import as_root, failures, i18n, logfile
    from .options import mixed, sides
    i18n.set_language(i18n.TERMINAL)
    # As root, before anything else: only an environment Silux chose.
    if as_root.start_clean("silux.cli", list(sys.argv[1:] if argv is None else argv)):
        print(_("launch.root.sysroot"), file=sys.stderr)
        return 2
    # The AppImage sends what starts with a terminal option straight here.
    refused = mixed(*sides(sys.argv[1:] if argv is None else argv))
    if refused:
        print(refused, file=sys.stderr)
        return 2
    parser = build_parser()
    args = parser.parse_args(argv)

    # What fails goes to the log too. What this prints stays as it was, on
    # both its outputs: scripts read it, with 2>&1 as well.
    logfile.start(verbose=args.verbose)
    try:
        return _run(args, parser)
    except BrokenPipeError:
        # Whoever was reading left (`silux | head`).
        raise
    except Exception as exc:
        failures.Failures().record("terminal", exc)
        raise
    finally:
        logfile.stop()


def _run(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """What the options ask for."""
    from . import i18n
    from .options import how_to_call

    # NO_COLOR, set and not empty, means no colours in any program
    # (https://no-color.org).
    style = Style(enabled=not args.no_color and not os.environ.get("NO_COLOR")
                  and sys.stdout.isatty())

    if args.send is not None:
        return send(args)
    # Before reading anything or asking for a password.
    clash = clashing(args)
    if clash:
        print(clash, file=sys.stderr)
        return 2

    if args.completion:
        completions.write(args.completion)
        return 0
    if args.db_info:
        if not db.available():
            # From the source it can be made; a package came without it.
            from_source = how_to_call()[1] == "python3 -m silux.cli"
            print(_("cli.dbinfo.missing" if from_source else "cli.dbinfo.missing.package"),
                  file=sys.stderr)
            return 1
        data = db.load()
        print(json.dumps({"sources": data["sources"], "counts": data["counts"]},
                         indent=2, ensure_ascii=False))
        return 0

    # Before reading anything or asking for a password: a typo shouldn't
    # cost it.
    only = _comma_list(args.only)
    if only:
        unknown = [name for name in only if name not in SECTIONS]
        if unknown:
            print(_("cli.only.unknown").format(names=", ".join(unknown),
                                               known=", ".join(SECTIONS)), file=sys.stderr)
            return 2
        outside = [name for name in only if name not in DUMP_SECTIONS]
        if outside and not (args.report or args.json):
            print(_("cli.only.notindump").format(names=", ".join(outside),
                                                 shown=", ".join(DUMP_SECTIONS)), file=sys.stderr)
            return 2

    collector = Collector()

    if args.cpu_test:
        # Neither «inf» nor «nan», which are numbers for argparse.
        if args.duration is not None and not 1 <= args.duration < float("inf"):
            _aside(_("cli.cputest.duration"))
            return 2
        asked = collector, args.threads or "all", args.duration or 60.0
        if _on_terminal() and not args.json:
            return cpu_test_shown(*asked, style)
        return cpu_test(*asked)

    if args.watch is not None:
        collector.snapshot()

        def turn(snapshot: Snapshot) -> str:
            if args.anonymous:
                snapshot = privacidad.anonymize(snapshot)
            if args.json:
                return json_line(snapshot)
            if args.get:
                values, error = got(snapshot, args.get, args.with_identifiers)
                return error or "\n".join(values)
            if args.sensors:
                return sensors_text(snapshot, style)
            return dump(snapshot, style, only)

        # More often than a second costs more than Silux allows itself.
        interval = args.watch
        if interval < WATCH_MIN_S:
            print(_("cli.watch.min").format(seconds=f"{WATCH_MIN_S:g}"), file=sys.stderr)
            interval = WATCH_MIN_S
        return watch(collector, style, interval, body=turn, plain=args.json,
                     keys=sys.stdin if sys.stdin is not None and sys.stdin.isatty() else None)

    if args.report == "":
        parser.error(_("cli.report.empty"))

    from .privileged.client import already_root

    if args.report and not args.short and (already_root() or not args.without_permissions):
        # The report is for understanding a failure, and what only the
        # administrator sees (the memory, the disks' health) is often what's
        # needed. Asked for at the start, as in the window. As root nothing
        # is asked, --without-permissions or not: the reading is opened all
        # the same, the disks' diagnosis with it.
        if not already_root():
            print(_("cli.report.asking"), file=sys.stderr)
        collector.request_elevation()
    # The sensors' names and the notes come translated from the reading: a
    # report's, in its language.
    with i18n.speaking(_report_language() if args.report else i18n.TERMINAL):
        snapshot = collector.sample()
    # As the window's and the report's: what identifies the machine, covered.
    if args.anonymous:
        snapshot = privacidad.anonymize(snapshot)

    if args.get:
        values, error = got(snapshot, args.get, args.with_identifiers)
        if error:
            print(error, file=sys.stderr)
            return 1
        print("\n".join(values))
        return 0

    if args.sensors:
        print(sensors_text(snapshot, style))
        return 0

    if args.report:
        text, full = report_text(snapshot, args.short, only,
                                 anonymous=not args.with_identifiers)
        if args.report == "-":
            sys.stdout.write(text)
        else:
            try:
                _write_report(args.report, text)
            except OSError as error:
                print(_("cli.report.writefail").format(error=error), file=sys.stderr)
                return 1
            print(_("cli.report.saved").format(path=args.report))
            if not args.with_identifiers:
                # Replaced, not left out: the full report carries values that
                # look real, and its header says which.
                print(_("cli.report.covered.full" if full else "cli.report.covered.short"))
                print(_("cli.report.real"))
        return 0

    if args.json:
        data = to_jsonable(snapshot)
        if only:
            kept = {key for name in only for key in JSON_SECTIONS.get(name, ())}
            data = {key: value for key, value in data.items() if key in kept}
        json.dump(data, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")
        return 0

    print(dump(snapshot, style, only))
    return 0


def got(snapshot: Snapshot, paths: list[str], identifiers: bool) -> tuple[list[str], str]:
    """`--get`: each datum by its path in the JSON, as a script reads it,
    and what to say if one isn't there. What identifies the machine is
    covered as in the report, unless `identifiers`."""
    from . import privacidad

    data = to_jsonable(snapshot if identifiers else privacidad.anonymize(snapshot))
    values = []
    for path in paths:
        current, walked = data, []
        for part in path.split("."):
            if isinstance(current, dict) and part in current:
                current = current[part]
            elif (isinstance(current, list) and part.isdigit()
                  and int(part) < len(current)):
                current = current[int(part)]
            else:
                there = (list(current) if isinstance(current, dict)
                         else [str(n) for n in range(len(current))]
                         if isinstance(current, list) else [])
                return [], _("cli.get.missing" if walked else "cli.get.missing.top").format(
                    part=part, path=".".join(walked), there=", ".join(there) or render.DASH)
            walked.append(part)
        if isinstance(current, (dict, list)):
            # Not a value: what is inside it, each by the path to ask for.
            keys = current if isinstance(current, dict) else range(len(current))
            values.append("\n".join(f"{path}.{key}" for key in keys))
        else:
            values.append(_shown_value(current))
    return values, ""


def _shown_value(value) -> str:
    """A datum as a script reads it: a text as it is, nothing as an empty
    line, a number or a truth as JSON writes it."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


if __name__ == "__main__":
    raise SystemExit(main())
