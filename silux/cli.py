"""Command line interface.

It exists for three reasons: debugging without opening the window, JSON
that other programs can consume (which CPU-X's `--dump` can't give, being
text already), and proof that the data layer doesn't depend on Qt at all.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import signal
import sys
import threading
import time
from datetime import datetime
from typing import Optional

from . import __version__, build_id, db, render, report
from .collector import Collector
from .i18n import _
from .model import SensorKind, Snapshot, to_jsonable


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

    def accent(self, text: str) -> str:
        return self(text, "38;5;173")

    def warn(self, text: str) -> str:
        return self(text, "38;5;179")


# The width of a row's label: «Preferencia de energía» and «Base con el TDP
# actual», the longest, pushed their value out of line at 20.
LABEL_WIDTH = 22


def _row(style: Style, label: str, value: str, width: int = LABEL_WIDTH) -> str:
    return f"  {style.dim(label.ljust(width))} {value}"


def dump(snapshot: Snapshot, style: Style) -> str:
    lines: list[str] = []
    cpu = snapshot.cpu

    for cpu_type in cpu.types:
        title = render.core_type_label(cpu_type, cpu.hybrid)
        lines.append(style.bold(style.accent(f"┌─ {title}")))
        lines.append(_row(style, _("cpu.field.vendor"), cpu_type.vendor or render.DASH))
        lines.append(_row(style, _("cpu.field.spec"), cpu_type.brand or render.DASH))
        lines.append(_row(style, _("cpu.field.codename"),
                          render.from_cpu_table(cpu_type.codename)))
        lines.append(_row(style, _("cpu.field.process"),
                          render.from_cpu_table(cpu_type.technology)))
        lines.append(_row(style, _("cpu.field.package"), render.cpu_socket(cpu_type.socket)))
        lines.append(_row(style, _("cpu.field.arch"), cpu_type.architecture or render.DASH))
        lines.append(_row(style, _("cli.dump.corethreads"),
                          f"{cpu_type.cores} / {cpu_type.threads}"))
        lines.append(_row(style, _("cpu.field.family"), render.hex_id(cpu_type.disp_family)))
        lines.append(_row(style, _("cpu.field.model"), render.hex_id(cpu_type.disp_model)))
        lines.append(_row(style, _("cpu.field.stepping"), render.dec(cpu_type.stepping)))
        lines.append(_row(style, _("cpu.field.signature"), render.signature(cpu_type.signature)))
        lines.append(_row(style, _("cpu.field.microcode"), cpu_type.microcode or render.DASH))
        lines.append(_row(style, _("cpu.field.virt"),
                          cpu_type.virtualization or _("cli.dump.virt.none")))
        lines.append(_row(style, _("cli.dump.instructions"), render.instructions(cpu_type)))
        lines.append("")

        clocks = cpu_type.clocks
        lines.append(style.bold(style.accent(f"├─ {_('cpu.card.clocks')}")))
        lines.append(_row(style, _("cpu.clock.current"), f"{render.cpu_clock(clocks.current_hz, clocks.at_rest)}  {render.multiplier(clocks.multiplier)}"))
        lines.append(_row(style, _("cpu.clock.base"), render.clock_and_multiplier(clocks.base_hz, clocks.base_multiplier)))
        if configured := render.configured_base(clocks):
            lines.append(_row(style, _("cpu.clock.base.tdp"), configured))
        lines.append(_row(style, _("cpu.clock.min"), f"{render.hz(clocks.min_hz)}  {render.multiplier(clocks.min_multiplier)}"))
        lines.append(_row(style, _("cpu.clock.maxkernel"), f"{render.hz(clocks.max_hz)}  {render.multiplier(clocks.max_multiplier)}"))
        # As the window gives it: AMD's boost where amd.com has the model.
        ceiling, _tip = render.silicon_ceiling(
            cpu_type, render.has_top_ceiling(cpu.types, cpu_type))
        lines.append(_row(style, _("cpu.clock.maxsilicon"), ceiling))
        lines.append(_row(style, _("cpu.clock.bus"), render.hz(clocks.bus_hz, 0)))
        # One row each, named, as in the window: two «performance» in a row
        # didn't say which was the governor and which the energy preference.
        lines.append(_row(style, _("cpu.clock.driver"), clocks.driver or render.DASH))
        lines.append(_row(style, _("cpu.clock.governor"), clocks.governor or render.DASH))
        lines.append(_row(style, _("cpu.clock.epp"), clocks.energy_preference or render.DASH))
        if note := render.turbo_note(clocks):
            lines.append(_row(style, "", style.warn(note)))
        if note := render.favoured_note(clocks):
            lines.append(_row(style, "", style.dim(note)))
        if spread := render.core_quality_spread(snapshot.cpu.logical):
            lines.append(_row(style, _("cli.dump.bestcores"),
                              f"{render.best_cores(snapshot.cpu.logical)} · {spread}"))
        lines.append("")

        lines.append(style.bold(style.accent(f"├─ {_('nav.caches')}")))
        for cache in cpu_type.caches:
            detail = render.cache_summary(cache)
            extra = _("cli.dump.cacheline").format(line=cache.line_bytes,
                                                   threads=cache.shared_by)
            lines.append(_row(style, render.cache_label(cache), f"{detail}   {style.dim(extra)}"))
        lines.append("")

        lines.append(style.bold(style.accent(f"├─ {_('cli.dump.state')}")))
        lines.append(_row(style, _("cli.dump.usage"), render.percent(cpu.usage_percent)))
        lines.append(_row(style, _("sys.act.load"),
                          render.load_average(cpu.load_average, cpu.total_threads)))
        lines.append(_row(style, _("cli.dump.temp"), render.temperature(cpu_type.temp_c)))
        lines.append(_row(style, _("cli.dump.pkgtemp"), render.temperature(cpu.package_temp_c)))
        power = cpu.power
        consumption = render.watts(power.package_w)
        if headline := render.power_headline(power):
            consumption += style.dim(f"   {headline}")
        lines.append(_row(style, _("cli.dump.power"), consumption))
        if breakdown := render.power_breakdown(power):
            lines.append(_row(style, "", style.dim(breakdown)))
        if power.limit_long_w or power.limit_long_unlimited:
            def limit(watts, unlimited):
                return render.power_limit(None, None, True) if unlimited else render.watts(watts)
            lines.append(_row(style, _("cli.dump.limits"), style.dim(
                _("cli.dump.limits.value").format(
                    sustained=limit(power.limit_long_w, power.limit_long_unlimited),
                    peak=limit(power.limit_short_w, power.limit_short_unlimited)))))
        lines.append(_row(style, _("cpu.field.voltage"), render.volts(cpu_type.voltage_v)))
        lines.append("")

    if cpu.logical:
        lines.append(style.bold(style.accent(f"├─ {_('cli.dump.percore')}")))
        columns = max(1, (shutil.get_terminal_size((100, 24)).columns - 4) // 34)
        cells = []
        for logical in cpu.logical:
            cells.append(
                f"  CPU{logical.index:<3} {render.cpu_clock(logical.freq_hz, logical.clock_at_rest):>9}"
                f" {render.percent(logical.usage_percent):>7}"
                f" {render.temperature(logical.temp_c):>8}"
            )
        for i in range(0, len(cells), columns):
            lines.append("".join(cells[i : i + columns]))
        lines.append("")

    for gpu in snapshot.gpus:
        lines.append(style.bold(style.accent(f"├─ {render.gpu_name(gpu)}")))
        lines.append(_row(style, _("gpu.field.vendor"), gpu.vendor or render.DASH))
        if gpu.built_in is None:
            lines.append(_row(style, _("gpu.field.subsystem"),
                              render.gpu_card_maker(gpu) or render.DASH))
        lines.append(_row(style, _("gpu.field.codename"), gpu.codename or render.DASH))
        lines.append(_row(style, _("gpu.field.driver"), f"{gpu.driver or render.DASH}"
                          + (f" · {gpu.driver_version}" if gpu.driver_version else "")))
        lines.append(_row(style, _("gpu.field.id"), gpu.pci_id or render.DASH))
        lines.append(_row(style, _("gpu.field.subid"), gpu.subsystem_id or render.DASH))
        lines.append(_row(style, _("gpu.field.slot"), gpu.pci_slot or render.DASH))
        lines.append(_row(style, _("gpu.field.vbios"), gpu.vbios or render.DASH))
        lines.append(_row(style, _("gpu.clock.link"), render.pcie_link(gpu.link)))
        if link_note := render.pcie_note(gpu.link):
            lines.append(_row(style, "", style.dim(link_note)))

        # If how much is used isn't known, at least say how much there is.
        summary = render.gpu_memory_summary(gpu.memory)
        if summary == render.DASH and gpu.memory.total_bytes:
            summary = render.size(gpu.memory.total_bytes)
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
        lines.append(_row(style, _("gpu.clock.core"), _("cli.dump.of").format(
            value=render.gpu_clock(gpu.clocks.core_hz), max=render.hz(gpu.clocks.core_max_hz))))
        lines.append(_row(style, _("cli.dump.memclock"), _("cli.dump.of").format(
            value=render.gpu_memory_clock(gpu, gpu.clocks.memory_hz),
            max=render.gpu_memory_clock(gpu, gpu.clocks.memory_max_hz))))
        lines.append(_row(style, _("gpu.tile.usage"), render.percent(gpu.busy_percent)))
        if gpu.sleep_percent is not None:
            lines.append(_row(style, _("gpu.engines.idle"), render.percent(gpu.sleep_percent)))
        for engine in gpu.engines:
            # The per-engine detail is what tells «the card can't give more»
            # from «only the video decoder is busy».
            detail_text = " · ".join(p for p in (
                engine.kind, ", ".join(engine.capabilities) or None) if p)
            lines.append(_row(style, f"  {engine.name}",
                              f"{render.percent(engine.busy_percent)}"
                              + (f"  {style.dim(detail_text)}" if detail_text else "")))
        if gpu.codecs:
            lines.append(_row(style, _("cli.dump.codecs"), ""))
            for codec in gpu.codecs:
                flags = (_("cli.dump.codec.both") if codec.decode and codec.encode
                         else _("cli.dump.codec.decode") if codec.decode
                         else _("cli.dump.codec.encode") if codec.encode else "")
                if codec.max_bit_depth:
                    flags += f" · {codec.max_bit_depth} bits"
                lines.append(_row(style, f"  {codec.name}", style.dim(flags)))
        lines.append(_row(style, _("gpu.tile.temp"), render.temperature(gpu.temp_c)))
        if gpu.hotspot_c is not None:
            lines.append(_row(style, "", style.dim(_("cli.dump.gputemps").format(
                hotspot=render.temperature(gpu.hotspot_c),
                memory=render.temperature(gpu.memory_temp_c)))))
        power_text = render.watts(gpu.power_w)
        if gpu.power_cap_w:
            power_text = _("cli.dump.of").format(value=power_text,
                                                 max=render.watts(gpu.power_cap_w))
        lines.append(_row(style, _("gpu.tile.power"), power_text))
        lines.append(_row(style, _("gpu.sensor.fan"), f"{render.rpm(gpu.fan_rpm)}"
                          + (f"  ({render.percent(gpu.fan_percent)})"
                             if gpu.fan_percent is not None else "")))
        units = " · ".join(p for p in (
            render.compute_units(gpu) if gpu.compute_units else None,
            f"{gpu.rops} ROP" if gpu.rops else None,
            _("cli.dump.engines").format(n=gpu.shader_engines)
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

    if snapshot.sensors:
        lines.append(style.bold(style.accent(f"├─ {_('nav.sensors')}")))
        for categories in snapshot.sensor_tree().values():
            lines.append(f"  {style.bold(Snapshot.device_name(categories))}")
            for category, sensors in categories.items():
                # A key («cat.temperature»), translated as in the window.
                lines.append(f"    {style.dim(_(category))}")
                for sensor in sensors:
                    mark = style.warn(" ⚠") if sensor.alarm else ""
                    lines.append(f"      {sensor.label:<22} {_reading(sensor):>13}{mark}")
        lines.append("")

    if snapshot.driver_hints:
        lines.append(style.bold(style.accent(f"├─ {_('cli.dump.drivers')}")))
        for hint in snapshot.driver_hints:
            lines.append(f"  {style.warn('•')} {style.bold(hint.module)}: {hint.provides}")
            lines.append(f"    {hint.command}")
            if hint.caution:
                lines.append(f"    {style.dim(hint.caution)}")
        lines.append("")

    if snapshot.notes:
        lines.append(style.bold(style.accent(f"└─ {_('cli.dump.missing')}")))
        for note in snapshot.notes:
            tag = _(report.NEED_REASONS.get(note.need, note.need.value))
            lines.append(f"  {style.warn('•')} {style.bold(note.path)} {style.dim('(' + tag + ')')}")
            lines.append(f"    {note.message}")
            if note.hint:
                lines.append(f"    {style.dim(note.hint)}")
    return "\n".join(lines)


def sensors_text(snapshot: Snapshot, style: Style) -> str:
    """The sensor tree, as `--sensors` shows it."""
    lines = []
    for categories in snapshot.sensor_tree().values():
        lines.append(style.bold(Snapshot.device_name(categories)))
        for category, sensors in categories.items():
            # The category is a key («cat.temperature»): translated, as in the
            # window and the report.
            lines.append(f"  {style.dim(_(category))}")
            for sensor in sensors:
                mark = style.warn(" ⚠") if sensor.alarm else ""
                lines.append(f"    {sensor.label:<24} {_reading(sensor):>14}{mark}")
    return "\n".join(lines)


def _reading(sensor) -> str:
    """A sensor's reading, as the dump and `--sensors` both write it: a
    temperature through its format, a thread at rest said so, fans and
    energy whole, voltages to the millivolt, the rest to one decimal.
    `--sensors` had its own, and its fans came out «882.0 RPM»."""
    if sensor.kind is SensorKind.TEMPERATURE:
        return render.temperature(sensor.value)
    if sensor.at_rest:
        return render.cpu_clock(None, at_rest=True)
    digits = 0 if sensor.kind.value in ("fan", "energy") else (
        3 if sensor.kind.value == "voltage" else 1)
    return f"{sensor.value:.{digits}f} {sensor.unit}".strip()


# A screen of its own, with the cursor hidden, and the terminal's given back:
# what `htop` and `watch` do, so that what was on the terminal is still there.
SCREEN_ON = "\033[?1049h\033[?25l"
SCREEN_OFF = "\033[?25h\033[?1049l"


class _Terminated(Exception):
    """SIGTERM while watching: it unwinds as Ctrl+C does, through `finally`,
    so the terminal is given back."""


def _terminated(_signum, _frame) -> None:
    raise _Terminated


def _fit(body: str, rows: int, style: Style) -> str:
    """`body` cut to the terminal's `rows`, the last one saying how many
    lines are left out: scrolled, the top of the next turn went off."""
    lines = body.splitlines()
    if len(lines) <= rows - 1:
        return body
    kept = max(rows - 2, 0)
    return "\n".join(lines[:kept] + [style.dim(_("cli.watch.cut").format(n=len(lines) - kept))])


def watch(collector: Collector, style: Style, interval: float,
          only_sensors: bool = False, out=None) -> int:
    """Repeat every `interval` seconds. With `--sensors`, only the sensor
    tree: the help gives that as an example («the sensors, every second»)
    and the whole dump came out.

    On a terminal, on a screen of its own, redrawn from the top each turn
    and given back however it ends: Ctrl+C, SIGTERM or a failure. To a file
    or another program, no escape sequence: each turn goes under the last,
    with its time.
    """
    out = sys.stdout if out is None else out
    on_terminal = out.isatty()
    collector.interval_s = interval
    previous = None
    if threading.current_thread() is threading.main_thread():
        previous = signal.signal(signal.SIGTERM, _terminated)
    if on_terminal:
        out.write(SCREEN_ON)
        out.flush()
    try:
        while True:
            snapshot = collector.snapshot()
            body = sensors_text(snapshot, style) if only_sensors else dump(snapshot, style)
            if on_terminal:
                out.write("\033[H\033[2J" + _fit(body, shutil.get_terminal_size().lines, style))
            else:
                out.write(f"── {datetime.now():%H:%M:%S}\n{body}\n\n")
            out.flush()
            time.sleep(interval)
    except (KeyboardInterrupt, _Terminated):
        return 0
    finally:
        if on_terminal:
            out.write(SCREEN_OFF)
            out.flush()
        if previous is not None:
            signal.signal(signal.SIGTERM, previous)


def _sections() -> list[str]:
    """The sections the full report can be asked for. Written here rather than
    imported from the interface, so the help comes out without Qt."""
    return ["home", "cpu", "caches", "board", "memory", "graphics", "storage",
            "network", "devices", "battery", "system", "benchmark", "sensors"]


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


def build_parser() -> argparse.ArgumentParser:
    """The terminal dump's options.

    Kept apart so they can be listed without running anything: the AppImage
    dispatches between the interface and this by how it is called, and a
    test checks against this list that none is left out.

    The texts are in the interface's language: the caller sets it first
    (`main`, with the saved preferences).
    """
    from .options import Parser, epilog_for_cli, how_to_call

    _window, terminal = how_to_call()
    parser = Parser(prog=terminal, description=_("cli.description"),
                    epilog=epilog_for_cli())
    parser.add_argument("--report", nargs="?", const="-", metavar=_("cli.metavar.file"),
                        help=_("cli.opt.report"))
    parser.add_argument("--send", nargs="?", const="", metavar=_("cli.metavar.file"),
                        help=_("cli.opt.send"))
    parser.add_argument("--short", action="store_true", help=_("cli.opt.short"))
    parser.add_argument("--sections", metavar=_("cli.metavar.sections"),
                        help=_("cli.opt.sections").format(
                            lista=", ".join(_sections())))
    parser.add_argument("--without-permissions", action="store_true",
                        help=_("cli.opt.withoutperms"))
    parser.add_argument("--json", action="store_true", help=_("cli.opt.json"))
    parser.add_argument("--sensors", action="store_true", help=_("cli.opt.sensors"))
    parser.add_argument("--watch", nargs="?", type=float, const=1.0,
                        metavar=_("cli.metavar.seconds"), help=_("cli.opt.watch"))
    parser.add_argument("--no-color", action="store_true", help=_("cli.opt.nocolor"))
    parser.add_argument("--with-identifiers", action="store_true", help=_("cli.opt.ids"))
    parser.add_argument("--db-info", action="store_true", help=_("cli.opt.dbinfo"))
    parser.add_argument("--cpu-test", choices=("render",), help=_("cli.opt.cputest"))
    parser.add_argument("--cpu-test-threads", choices=("all", "one"), default="all",
                        help=_("cli.opt.cputest.threads"))
    parser.add_argument("--cpu-test-seconds", type=float, default=60.0,
                        metavar=_("cli.metavar.seconds"), help=_("cli.opt.cputest.seconds"))
    parser.add_argument("--version", action="version", help=_("cli.version"),
                        version=f"silux {__version__}"
                                + (f" ({build_id()})" if build_id() else ""))
    return parser


def cpu_test(collector: Collector, threads: str, seconds: float) -> int:
    """Run the processor test and print its result as JSON: what a tester
    sends back. A test that measured is saved with this machine's others.
    What it ran in comes from the snapshots taken before, during and after it."""
    import dataclasses

    from . import cputest

    module = cputest.native_module()
    if module is None:
        print(_("cli.cputest.nomodule"), file=sys.stderr)
        return 1
    result = cputest.run_watched(collector, module.allowed_cpus(), threads, seconds)
    if result.measured:
        cputest.append_history(result)
    json.dump(dataclasses.asdict(result), sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0 if result.measured else 1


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
    carries its annex; the short one only if `annexed` (the one sent)."""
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
            text = text.rstrip("\n") + "\n" + annex.section(block, reason)
    return text, full


# What `--send` doesn't go with: it makes its own report, anonymous, whole.
SEND_CLASHES = (("report", "--report"), ("json", "--json"), ("sensors", "--sensors"),
                ("watch", "--watch"), ("with_identifiers", "--with-identifiers"),
                ("sections", "--sections"), ("db_info", "--db-info"),
                ("cpu_test", "--cpu-test"))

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
    # As root it would write and read where the environment says: not until
    # Silux runs as root as a whole (mejorar-cli.md, step 3).
    if os.geteuid() == 0:
        print(_("cli.send.root"), file=sys.stderr)
        return 1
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
            if not args.short and not args.without_permissions:
                from .privileged.client import already_root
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
    print(_("cli.send.written").format(path=shown), file=sys.stderr)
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

    shown = readable(render.home_path(path))
    if shown.startswith("~/"):
        return "~/" + shlex.quote(shown[2:])
    return shlex.quote(shown)


def main(argv: Optional[list[str]] = None) -> int:
    # The terminal speaks English; the report comes out in the language
    # chosen in Settings (`report_text`).
    from . import i18n
    from .options import mixed, sides
    i18n.set_language(i18n.TERMINAL)
    # The AppImage sends what starts with a terminal option straight here.
    refused = mixed(*sides(sys.argv[1:] if argv is None else argv))
    if refused:
        print(refused, file=sys.stderr)
        return 2
    parser = build_parser()
    args = parser.parse_args(argv)

    style = Style(enabled=not args.no_color and sys.stdout.isatty())

    if args.send is not None:
        return send(args)

    if args.db_info:
        if not db.available():
            print(_("cli.dbinfo.missing"), file=sys.stderr)
            return 1
        data = db.load()
        print(json.dumps({"sources": data["sources"], "counts": data["counts"]},
                         indent=2, ensure_ascii=False))
        return 0

    collector = Collector()

    if args.cpu_test:
        return cpu_test(collector, args.cpu_test_threads, args.cpu_test_seconds)

    if args.watch is not None:
        collector.snapshot()
        return watch(collector, style, max(0.1, args.watch), only_sensors=args.sensors)

    if args.report == "":
        parser.error(_("cli.report.empty"))
    if args.report and args.sections and not args.short and qt_can_start():
        # Before asking for the password: a typo shouldn't cost it.
        from .ui import full_report
        # A section goes by its name too, in the report's language: checked
        # in it, as the report will choose them.
        with i18n.speaking(_report_language()):
            unknown = full_report.unknown_sections(_comma_list(args.sections))
        if unknown:
            print(_("cli.report.unknownsection").format(
                names=", ".join(unknown), known=", ".join(full_report.section_ids())),
                file=sys.stderr)
            return 2

    if args.report and not args.short and not args.without_permissions:
        # The report is for understanding a failure, and what only the
        # administrator sees (the memory, the disks' health) is often what's
        # needed. Asked for at the start, as in the window.
        from .privileged.client import already_root
        if not already_root():
            print(_("cli.report.asking"), file=sys.stderr)
            collector.request_elevation()
    # The sensors' names and the notes come translated from the reading: a
    # report's, in its language.
    with i18n.speaking(_report_language() if args.report else i18n.TERMINAL):
        snapshot = collector.sample()

    if args.sensors:
        print(sensors_text(snapshot, style))
        return 0

    if args.report:
        text, full = report_text(snapshot, args.short, _comma_list(args.sections),
                                 anonymous=not args.with_identifiers)
        if args.report == "-":
            sys.stdout.write(text)
        else:
            try:
                pathlib.Path(args.report).write_text(text, encoding="utf-8")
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
        json.dump(to_jsonable(snapshot), sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")
        return 0

    print(dump(snapshot, style))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
