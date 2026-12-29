"""`--cpu-test` on a terminal: how it goes, on a screen of its own, and its
result, on the terminal's.

Everywhere else (a file, a pipe, `--json`) the result is the JSON of always:
that is `cli.cpu_test`. Here only what is drawn, from what the test's child
says (`cputest.Live`) and the snapshots taken meanwhile. The texts that say
something of a test are the window's (`render.cpu_test_…`).
"""

from __future__ import annotations

import os
import signal
import termios
import textwrap
import threading
from dataclasses import dataclass
from typing import Optional, Sequence

from . import cputest, render
from .i18n import _

# With what a line needs: a figure and its name.
NARROWEST = 20
# Under this there is no room for the curve, and the bar gives way; and
# under the other, none for a column of names.
NARROW = 60
CRAMPED = 40
# A paragraph any wider is hard to follow.
WIDEST_TEXT = 100
# One column a second, so a minute: no line is longer for it.
CURVE_S = 60
# Not the full one, which touches the line above.
BLOCKS = "▁▂▃▄▅▆▇"
# A score in the first seconds jumps with every tile.
SCORE_AFTER_S = 5.0
EARLIER_TESTS = 5
# What a terminal that isn't UTF-8 gets instead of what it can't write.
PLAIN = str.maketrans({"·": "-", "—": "-", "–": "-", "…": "...", "«": '"', "»": '"',
                       "×": "x", "≈": "~", "⚠": "!", "\u00a0": " ", render.THOUSANDS_SPACE: " "})

# Why a saved test is to be read with care, in a word, by
# `cputest.warnings_after`'s codes: the one that counts most first.
SHORT_REASONS = {
    "throttled": "cli.cputest.why.throttled", "firmware": "cli.cputest.why.firmware",
    "undervoltage": "cli.cputest.why.undervoltage",
    "clock_dropped": "cli.cputest.why.clock_dropped", "battery": "cli.cputest.why.battery",
    "saving": "cli.cputest.why.saving", "turbo_off": "cli.cputest.why.turbo_off",
    "virtual": "cli.cputest.why.virtual", "limited": "cli.cputest.why.limited",
    "busy": "cli.cputest.why.busy", "hot": "cli.cputest.why.hot",
}


@dataclass(frozen=True)
class Look:
    """What a terminal can show: its size, its letters and its colours."""

    columns: int
    lines: int
    style: object                       # `cli.Style`
    utf8: bool = True
    # The curve's blocks and the bar's lines: the Linux console's font has
    # few of them, whatever its encoding.
    blocks: bool = True

    @property
    def narrow(self) -> bool:
        return self.columns < NARROW

    def text(self, line: str) -> str:
        return line if self.utf8 else line.translate(PLAIN)


def look_of(out, style, size) -> Look:
    utf8 = (out.encoding or "").lower().replace("-", "") == "utf8"
    return Look(size.columns, size.lines, style, utf8,
                utf8 and os.environ.get("TERM") != "linux")


# -- while it runs -----------------------------------------------------------

class State:
    """A test under way: what its child says and what the snapshots do."""

    def __init__(self) -> None:
        self.plan: Optional[cputest.Plan] = None
        self.live: Optional[cputest.Live] = None
        self.cpu = None
        self.peak_c: Optional[float] = None
        # (ns, work) where the counted stretch began, and the latest.
        self._from: Optional[tuple[int, int]] = None
        self._to: Optional[tuple[int, int]] = None

    def start(self, plan: cputest.Plan) -> None:
        # No picture is followed here: without tiles, the units are counted.
        self.plan, self.live = plan, cputest.Live(plan.cpus, 0)

    def hear(self, message: dict) -> None:
        self.live.take(message)
        ns, work = message.get("ns"), message.get("work")
        if isinstance(ns, int) and isinstance(work, int) and ns >= self.plan.warmup * 1e9:
            self._to = (ns, work)
            self._from = self._from or self._to

    def see(self, snapshot) -> None:
        self.cpu = snapshot.cpu
        degrees = self.cpu.temperature_c if self.cpu is not None else None
        if degrees is not None and (self.peak_c is None or degrees > self.peak_c):
            self.peak_c = degrees

    @property
    def counted_s(self) -> float:
        """How long it has counted; less than nothing, still warming up."""
        return self.live.elapsed_s - self.plan.warmup

    def score(self) -> Optional[float]:
        """The score so far, as the end's will be worked out."""
        if self._from is None or self._to[0] - self._from[0] < SCORE_AFTER_S * 1e9:
            return None
        rate = (self._to[1] - self._from[1]) / ((self._to[0] - self._from[0]) / 1e9)
        scales = cputest.reference_scales()
        return cputest.points(rate, scales[-1], self.plan.threads) if scales else None

    def clock_hz(self) -> Optional[float]:
        """The mean clock of the test's own threads now."""
        if self.cpu is None:
            return None
        clocks = [one.freq_hz for one in self.cpu.logical
                  if one.index in self.plan.cpus and one.freq_hz]
        return sum(clocks) / len(clocks) if clocks else None


def curve(values: Sequence[float], width: int) -> str:
    """The last `width` values as blocks, from nothing to the highest of
    them: a clock that falls to a quarter is seen fall to a quarter."""
    shown = list(values)[-width:] if width > 0 else []
    top = max(shown, default=0)
    if top <= 0:
        return ""
    return "".join(BLOCKS[min(len(BLOCKS) - 1, int(value / top * len(BLOCKS)))] for value in shown)


def _bar(look: Look, share: float, width: int) -> str:
    full = max(0, min(width, round(share * width)))
    done, left = ("━", "─") if look.blocks else ("#", "-")
    return look.style.accent(done * full) + look.style.dim(left * (width - full))


def _progress(state: State, look: Look, label: int) -> str:
    """«Midiendo ━━━━━───  62 %   quedan 1 min 53 s». The warm-up has a bar
    of its own: that minute isn't part of the test."""
    warming = state.counted_s < 0
    total = state.plan.warmup if warming else state.plan.seconds
    done = min(total, state.live.elapsed_s if warming else state.counted_s)
    share = done / total if total > 0 else 1.0
    name = _("cputest.warming") if warming else _("cli.cputest.measuring")
    name = _cell(name, label)
    said = f"{render.whole_percent(int(share * 100)):>5}"
    left = _("cli.cputest.left").format(time=render.duration(round(total - done)))
    if not look.narrow:
        said = f"{said}   {left}"
    room = min(40, look.columns - 2 - len(name) - len(said) - 1)
    bar = f"{_bar(look, share, room)} " if room >= 4 else ""
    return f"  {look.style.dim(name)}{bar}{said if bar else said.strip()}"


def running(state: State, look: Look) -> list[str]:
    """The screen of a test under way, no wider nor taller than the
    terminal: what doesn't fit goes, the least needed first."""
    style, plan, live = look.style, state.plan, state.live
    points = state.score()
    rows = [(5, _("cli.cputest.machine"),
             render.cpu_test_machine(state.cpu) if state.cpu is not None else ""),
            (4, _("cputest.option.test"),
             f"{render.cpu_test_length(plan.seconds)} · "
             f"{render.cpu_test_threads(plan.threads, len(plan.cpus))}"),
            (0, "", ""),
            (9, None, None),                                  # the bar
            (0, "", "")]
    if state.counted_s >= 0:
        rows.append((8, _("cli.cputest.score"), style.bold(
            _("cli.cputest.sofar").format(n=render.thousands(round(points))))
            if points is not None else _("cli.cputest.soon")))
    wrong = len(live.wrong)
    rows.append((7, _("cli.cputest.errors"),
                 style.warn(render.thousands(wrong)) if wrong else _("cli.cputest.none")))
    if (clock := state.clock_hz()) is not None:
        rows.append((6, _("cli.cputest.clock"),
                     _("cli.cputest.now").format(v=render.hz(clock, 2))))
    if state.cpu is not None and state.cpu.temperature_c is not None:
        rows.append((6, _("sensor.temp"),
                     f"{render.temperature_whole(state.cpu.temperature_c)} · "
                     + _("cputest.peak").format(temp=render.temperature_whole(state.peak_c))))
    label = _label_width([name for _rank, name, _value in rows if name]
                         + [_("cputest.warming"), _("cli.cputest.measuring"), _("cli.cputest.pace")])
    if look.columns < CRAMPED:
        label = 0
    if look.blocks and not look.narrow and live.history:
        last = _("cli.cputest.lastminute")
        room = min(CURVE_S, look.columns - 2 - label - 3 - len(last))
        rows.append((3, _("cli.cputest.pace"),
                     f"{style.accent(curve(live.history, room))}   {style.dim(last)}"))
    rows += [(0, "", ""), (2, "", style.dim(_("cli.cputest.cancel")))]

    title = (4, f"  {style.bold(_('cputest.title'))} · {_('cputest.test.render')}")
    lines = [title, (0, "")]
    for rank, name, value in rows:
        if name is None:
            lines.append((rank, _progress(state, look, label)))
        elif name:
            lines.append((rank, f"  {style.dim(_cell(name, label))}{value}"))
        else:
            lines.append((rank, f"  {value}" if value else ""))
    while len(lines) > max(1, look.lines):
        least = min(rank for rank, _line in lines)
        # From the bottom up, so the blank lines at the top are the last.
        del lines[max(at for at, (rank, _line) in enumerate(lines) if rank == least)]
    return [look.text(line) for _rank, line in lines]


def _label_width(names: Sequence[str]) -> int:
    return max(map(len, names), default=0) + 3


def _cell(name: str, width: int) -> str:
    """A name in its column, or just before its figure with no column."""
    return name.ljust(width) if width else f"{name} "


class Screen:
    """The screen of a test under way, on a terminal: drawn once a second
    by a thread of its own, which writes only the lines that changed.

    Apart from the terminal's own (as `--watch`): it comes back as it was
    when the test ends, or is stopped. A terminal somebody paused (Ctrl+S)
    holds that thread, and never the one that hears the test. Straight to the
    descriptor, for the reason `cli.CpuTestProgress` gives."""

    EVERY_S = 1.0

    def __init__(self, out, style, keys=None) -> None:
        self.state = State()
        self._out, self._style, self._keys = out, style, keys
        self._drawn: list[str] = []
        self._size = None
        self._saved_keys = self._saved_stop = None
        self._done = threading.Event()
        self._thread = threading.Thread(target=self._follow, daemon=True)
        self._open = False

    def start(self, plan: cputest.Plan):
        """What hears the child of a test with this `plan`."""
        from .cli import SCREEN_ON

        self.state.start(plan)
        if threading.current_thread() is threading.main_thread():
            # A test stopped halfway measures nothing: Ctrl+Z does nothing
            # until it ends, here or in its child, which inherits this.
            self._saved_stop = signal.signal(signal.SIGTSTP, signal.SIG_IGN)
        self._quiet_keys()
        self._open = True
        self._write(SCREEN_ON)
        self._thread.start()
        return self.state.hear

    def _quiet_keys(self) -> None:
        """What is typed meanwhile isn't written over the screen. Ctrl+C
        still interrupts."""
        if self._keys is None:
            return
        try:
            self._saved_keys = termios.tcgetattr(self._keys)
            quiet = termios.tcgetattr(self._keys)
            quiet[3] &= ~termios.ECHO
            termios.tcsetattr(self._keys, termios.TCSANOW, quiet)
        except (OSError, termios.error):
            self._saved_keys = None

    def close(self) -> None:
        """The terminal as it was, whatever ended the test."""
        from .cli import SCREEN_OFF

        if not self._open:
            return
        self._open = False
        self._done.set()
        self._thread.join(timeout=self.EVERY_S)
        self._write(SCREEN_OFF)
        if self._saved_keys is not None:
            try:
                # And without what was typed, which nobody saw.
                termios.tcsetattr(self._keys, termios.TCSAFLUSH, self._saved_keys)
            except (OSError, termios.error):
                pass
        if self._saved_stop is not None:
            signal.signal(signal.SIGTSTP, self._saved_stop)

    def _follow(self) -> None:
        while not self._done.wait(self.EVERY_S):
            self.draw()

    def draw(self) -> None:
        from .cli import _terminal_size, cut_to

        size = _terminal_size(self._out)
        look = look_of(self._out, self._style, size)
        lines = [cut_to(line, look.columns) for line in running(self.state, look)]
        said = []
        if size != self._size:
            self._size, self._drawn = size, []
            said.append("\033[H\033[2J")
        for at in range(max(len(lines), len(self._drawn))):
            line = lines[at] if at < len(lines) else ""
            if at >= len(self._drawn) or line != self._drawn[at]:
                # Cleared first: at the last column, what clears to the end
                # of the line would take its last letter.
                said.append(f"\033[{at + 1};1H\033[2K{line}")
        self._drawn = lines
        if said:
            self._write("".join(said))

    def _write(self, text: str) -> None:
        data = text.encode(self._out.encoding or "utf-8", "replace")
        try:
            descriptor = self._out.fileno()
            while data:
                data = data[os.write(descriptor, data):]
        except (OSError, ValueError):
            # Nobody sees it any more.
            self._done.set()


# -- when it ends ------------------------------------------------------------

def _reason(result: cputest.Result) -> str:
    """What a saved test is to be read with, in a word: «frenado por calor y
    1 más», or that it was clean."""
    codes = cputest.warnings_after(result)
    known = [code for code in SHORT_REASONS if code in codes]
    if not known:
        return _("cli.cputest.clean")
    said = _(SHORT_REASONS[known[0]])
    if len(known) > 1:
        said = _("cli.cputest.andmore").format(why=said, n=len(known) - 1)
    return said


def _earlier(results: Sequence[cputest.Result], room: int) -> list[str]:
    """This machine's latest tests, one a line and aligned; with little
    `room`, without its threads and then without its length."""
    rows = []
    for one in results[:EARLIER_TESTS]:
        used = one.logical if one.threads_asked == cputest.ALL else 1
        rows.append((render.moment_short(one.timestamp), render.cpu_test_length(one.seconds_asked),
                     render.threads(used) if used else "",
                     render.cpu_test_figure(one) if one.measured else "—",
                     _reason(one) if one.measured else render.cpu_test_outcome(one)))
    lines: list[str] = []
    for left in ((0, 1, 2, 3, 4), (0, 1, 3, 4), (0, 3, 4)):
        widths = {at: max((len(row[at]) for row in rows), default=0) for at in left}
        lines = ["   ".join(row[at].ljust(widths[at]) for at in left).rstrip() for row in rows]
        if max(map(len, lines), default=0) <= room:
            break
    return lines


def _wrapped(text: str, look: Look, indent: str) -> list[str]:
    width = max(NARROWEST, min(look.columns, WIDEST_TEXT))
    return textwrap.wrap(text, width, initial_indent=indent, subsequent_indent=indent,
                         break_long_words=False, break_on_hyphens=False)


def _commands(rows: Sequence[tuple[str, str]], look: Look) -> list[str]:
    """Each command to copy and what it is for, beside it or, with no room,
    under it. Never cut: half a command does something else."""
    width = max(len(command) for command, _what in rows) + 4
    beside = all(4 + width + len(what) <= look.columns for _command, what in rows)
    lines = []
    for command, what in rows:
        if beside or not what:
            lines.append(f"    {command.ljust(width) if what else command}{look.style.dim(what)}")
        else:
            lines += [f"    {command}", f"      {look.style.dim(what)}"]
    return lines


def ended(result: cputest.Result, earlier: Sequence[cputest.Result], look: Look,
          program: str) -> str:
    """A finished test, to stay on the terminal: its figure, how it was
    measured, whether the comparison takes it, the tests before it and how
    to send it. `program`: how Silux is called here (`options.how_to_call`)."""
    from .cli import _visible

    style = look.style
    lines = ["", f"  {style.bold(_('cputest.title'))} · {_('cputest.test.render')} · "
                 f"{render.cpu_test_length(result.seconds_asked)}", ""]
    if not result.measured:
        lines += _wrapped(render.cpu_test_outcome(result), look, "  ")
        return "\n".join(look.text(line) for line in (*lines, "")) + "\n"

    versus = render.cpu_test_versus(result)
    figure = render.cpu_test_figure(result)
    shown = style.bold(style.accent(figure))
    if not versus:
        lines.append(f"  {shown}")
    elif 2 + len(figure) + 3 + len(versus) <= look.columns:
        lines.append(f"  {shown}   {versus}")
    else:
        lines += [f"  {shown}", *_wrapped(versus, look, "  ")]
    lines.append("")
    mhz = cputest.mean_mhz(result)
    rows = [(_("cputest.option.threads"), render.cpu_test_threads(
                result.threads_asked, len(result.threads) or None))]
    if mhz is not None:
        rows.append((_("cli.cputest.clock"),
                     _("cputest.mean_clock").format(clock=render.hz(mhz * 1e6, 2))))
    if result.temperature_peak_c is not None:
        rows.append((_("sensor.temp"), _("cputest.peak").format(
            temp=render.temperature_whole(result.temperature_peak_c))))
    rows.append((_("cli.cputest.errors"),
                 style.warn(render.thousands(result.wrong)) if result.wrong
                 else _("cli.cputest.none")))
    if result.background_pct is not None:
        rows.append((_("cli.cputest.others"), _("cli.cputest.mean").format(
            v=render.percent(result.background_pct))))
    label = 0 if look.columns < CRAMPED else _label_width([name for name, _value in rows])
    for name, value in rows:
        if 2 + max(label, len(name) + 1) + _visible(value) <= look.columns:
            lines.append(f"  {style.dim(_cell(name, label))}{value}")
        else:
            lines += [f"  {style.dim(name)}", f"    {value}"]

    if codes := cputest.warnings_after(result):
        lines += ["", f"  {style.bold(_('cputest.after.title'))}"]
        for code in codes:
            lines += [style.warn(line) for line in _wrapped(
                render.cpu_test_after(code, result), look, "    ")]
    lines.append("")
    if result.seconds_asked != cputest.STANDARD_S:
        lines += _wrapped(_("cli.cputest.notstandard"), look, "  ")
        again = f"{program} --cpu-test --duration {cputest.STANDARD_S:.0f}"
        if result.threads_asked == cputest.ONE:
            again += " --threads one"
        lines += _commands([(again, "")], look)
    elif unranked := render.cpu_test_unranked(result):
        lines += _wrapped(unranked, look, "  ")
    elif cputest.comparable(result):
        lines += _wrapped(_("cli.cputest.compared"), look, "  ")
    else:
        lines += _wrapped(_("cli.cputest.noreference"), look, "  ")

    if before := _earlier(earlier, look.columns - 4):
        lines += ["", f"  {style.bold(_('cputest.history.title'))}"]
        lines += [f"    {row}" for row in before]
    report = _("cli.cputest.file")
    lines += ["", f"  {style.bold(_('cli.cputest.tosend'))}"]
    lines += _commands([(f"{program} --report {report}", _("cli.cputest.see")),
                        (f"{program} --send {report}", _("cli.cputest.send"))], look)
    return "\n".join(look.text(line) for line in (*lines, "")) + "\n"
