"""`--cpu-test` on a terminal: how it goes, on a screen of its own, and its
result, on the terminal's.

Everywhere else (a file, a pipe, `--json`) the result is the JSON of always:
that is `cli.cpu_test`. Here only what is drawn, from what the test's child
says (`cputest.Live`) and the snapshots taken meanwhile. The texts that say
something of a test are the window's (`render.cpu_test_…`).
"""

from __future__ import annotations

import collections
import itertools
import math
import os
import signal
import termios
import textwrap
import threading
from dataclasses import dataclass
from typing import Callable, NamedTuple, Optional, Sequence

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
# As wide as the bar above it, and a minute long.
WIDEST_BAR = 40
PACE_STEP_S = 0.75
# What each point of the rate's line is worked out over: with less, it shakes
# with each tile finished, which isn't the processor's doing.
PACE_OVER_S = 3.0
PACE_UNITS = 100
TALLEST_LINE = 3
# Under this share of its best, a test wasn't steady; one at rest keeps 97 %.
STEADY = 0.9
# What a stretch needs to be compared with the others. The work comes in whole
# units, some six times larger than the mean and each eight times in a row: a
# steady board that finishes 40 in ten seconds seemed to fall to 78 %.
STRETCH_UNITS = 400
# A score in the first seconds jumps with every tile.
SCORE_AFTER_S = 5.0
# A cell of braille: its dots from the bottom up, on its left and its right.
BRAILLE = 0x2800
DOTS = ((0x40, 0x04, 0x02, 0x01), (0x80, 0x20, 0x10, 0x08))
# The score's digits, three lines tall, with the bar's own strokes.
DIGITS = {
    "0": ("┏━┓", "┃ ┃", "┗━┛"), "1": ("╺┓ ", " ┃ ", "╺┻╸"), "2": ("╺━┓", "┏━┛", "┗━╸"),
    "3": ("╺━┓", "╺━┫", "╺━┛"), "4": ("╻ ╻", "┗━┫", "  ╹"), "5": ("┏━╸", "┗━┓", "╺━┛"),
    "6": ("┏━╸", "┣━┓", "┗━┛"), "7": ("╺━┓", "  ┃", "  ╹"), "8": ("┏━┓", "┣━┫", "┗━┛"),
    "9": ("┏━┓", "┗━┫", "╺━┛"),
}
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
    # The braille of the rate's line and the bar's strokes: the Linux
    # console's font has few of them, whatever its encoding.
    fine: bool = True

    @property
    def narrow(self) -> bool:
        return self.columns < NARROW

    def text(self, line: str) -> str:
        return line if self.utf8 else line.translate(PLAIN)


def look_of(out, style, size) -> Look:
    utf8 = (out.encoding or "").lower().replace("-", "") == "utf8"
    return Look(size.columns, size.lines, style, utf8,
                utf8 and os.environ.get("TERM") not in ("linux", "dumb"))


# -- while it runs -----------------------------------------------------------

class State:
    """A test under way: what its child says and what the snapshots do."""

    def __init__(self) -> None:
        self.plan: Optional[cputest.Plan] = None
        self.live: Optional[cputest.Live] = None
        self.cpu = None
        self.peak_c: Optional[float] = None
        # (ns, work, units) where the counted stretch began, and the latest.
        # The one that draws reads them meanwhile: what it needs of another
        # is always set before it.
        self._from: Optional[tuple[int, int, int]] = None
        self._to: Optional[tuple[int, int, int]] = None
        # The rate at each `PACE_STEP_S`, in the work the score is made of:
        # the rays of a tile depend on what it shows. The warm-up's go when
        # it ends, as its bar does.
        self.paces: list[float] = []
        self.best_pace = 0.0
        self._marks: collections.deque[tuple[int, int, int]] = collections.deque()
        self._curve: Optional[cputest.Curve] = None

    def start(self, plan: cputest.Plan) -> None:
        # No picture is followed here: without tiles, the units are counted.
        self.plan, self.live = plan, cputest.Live(plan.cpus, 0)
        self._curve = cputest.Curve(plan.warmup)

    def hear(self, message: dict) -> None:
        self.live.take(message)
        ns, work = message.get("ns"), message.get("work")
        if not (isinstance(ns, int) and isinstance(work, int)):
            return
        self._pace(ns, work)
        self._curve.take(message)
        if ns >= self.plan.warmup * 1e9:
            self._to = (ns, work, self.live.units)
            if self._from is None:
                self._from = self._to
                self.paces, self.best_pace = [], 0.0

    def _pace(self, ns: int, work: int) -> None:
        marks, units = self._marks, self.live.units
        before = marks[-1][0] if marks else 0
        marks.append((ns, work, units))
        # One mark older than the stretch is kept: the rate spans all of it.
        while (len(marks) > 2 and ns - marks[1][0] >= PACE_OVER_S * 1e9
               and units - marks[1][2] >= PACE_UNITS):
            marks.popleft()
        step = PACE_STEP_S * 1e9
        passed = int(ns // step - before // step)
        since, had, done = marks[0]
        if passed and ns - since >= PACE_OVER_S * 5e8 and units - done >= PACE_UNITS / 2:
            pace = (work - had) / ((ns - since) / 1e9)
            self.best_pace = max(self.best_pace, pace)
            # A child that said nothing for a while: its mean, for all of it.
            self.paces += [pace] * passed

    def held(self) -> Optional["Held"]:
        """`held` of what it has counted so far."""
        if self._from is None or self._to[0] <= self._from[0]:
            return None
        units = (self._to[2] - self._from[2]) / ((self._to[0] - self._from[0]) / 1e9)
        return held(evened(self._curve.points(), units))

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
        if self._from is None or self._to[0] - self._from[0] < max(1, SCORE_AFTER_S * 1e9):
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


class Held(NamedTuple):
    """What a test did with its rate: "steady", "fell" or "rose", and the
    least of it there was as a share of the best. Of one that fell, the
    least after that best, even if it came back."""

    how: str
    share: float


def evened(curve: Sequence[float], units_per_s: float) -> tuple[float, ...]:
    """A `cputest.Curve` in stretches long enough to be compared: with
    `STRETCH_UNITS` in each, for a processor that does so many a second. What
    is left over goes with the last."""
    many = 1
    if units_per_s > 0:
        many = max(1, math.ceil(STRETCH_UNITS / (units_per_s * cputest.Curve.STEP_S)))
    starts = range(0, max(1, len(curve) // many) * many, many)
    ends = [*starts[1:], len(curve)]
    return tuple(sum(curve[start:end]) / (end - start) for start, end in zip(starts, ends) if end > start)


def held(curve: Sequence[float]) -> Optional[Held]:
    """None before there are two stretches to compare."""
    if len(curve) < 2 or max(curve) <= 0:
        return None
    best, least = 0.0, 1.0
    for rate in curve:
        best = max(best, rate)
        if best > 0:
            least = min(least, rate / best)
    if least < STEADY:
        return Held("fell", least)
    lowest = min(curve) / best
    return Held("steady" if lowest >= STEADY else "rose", lowest)


def _levels(values: Sequence[float], top: float, many: int) -> list[int]:
    """How high each value goes, of `many` levels from nothing to `top`."""
    if top <= 0:
        return [0] * len(values)
    return [max(0, min(many - 1, int(value / top * many))) for value in values]


def fine_line(values: Sequence[float], top: float, width: int, height: int) -> list[str]:
    """The last `values` as a thin line of braille, two to a cell and the
    latest at the right, from nothing to `top`: a rate that falls to a
    quarter is seen fall to a quarter."""
    levels = _levels(values[-width * 2:], top, height * 4)
    cells = [[0] * width for _row in range(height)]
    for at, level in enumerate(levels):
        column = width * 2 - len(levels) + at
        # Joined to the one before, so that a fall is a line too.
        before = levels[at - 1] if at else level
        near = before + (level > before) - (level < before)
        for dot in range(min(level, near), max(level, near) + 1):
            cells[height - 1 - dot // 4][column // 2] |= DOTS[column % 2][dot % 4]
    return ["".join(chr(BRAILLE + cell) if cell else " " for cell in row) for row in cells]


def plain_line(values: Sequence[float], top: float, width: int, height: int) -> list[str]:
    """`fine_line` in ASCII: the lower of each two values in a cell."""
    shown = list(values[-width * 2:])
    # Paired from the latest, which is at the right.
    pairs = [min(shown[max(0, end - 2):end]) for end in range(len(shown), 0, -2)][::-1]
    levels = _levels(pairs, top, height)
    cells = [[" "] * width for _row in range(height)]
    for at, level in enumerate(levels):
        column = width - len(levels) + at
        before = levels[at - 1] if at else level
        low, high = sorted((before, level))
        for row in range(low, high + 1):
            cells[height - 1 - row][column] = (
                "-" if low == high else "'" if row == low else "." if row == high else "|")
    return ["".join(row) for row in cells]


def _line(values: Sequence[float], top: float, look: Look, width: int, height: int) -> list[str]:
    """The rate's line with its colour, over a faint one at nothing."""
    drawn = (fine_line if look.fine else plain_line)(values, top, width, height)
    nothing = "⣀" if look.fine else "_"
    rows = []
    for at, row in enumerate(drawn):
        said = []
        for blank, cells in itertools.groupby(row, lambda cell: cell == " "):
            text = "".join(cells)
            if not blank:
                said.append(look.style.accent(text))
            elif at == height - 1:
                said.append(look.style.dim(nothing * len(text)))
            else:
                said.append(text)
        rows.append("".join(said))
    return rows


def _pace_said(did: Optional[Held], style) -> tuple[str, str]:
    """«steady» and «within 3 %», or «fell to 25 %» (or «rose from») and
    «of its best»."""
    if did is None:
        return "", ""
    if did.how != "steady":
        said = _("cli.cputest.pace.fell" if did.how == "fell" else "cli.cputest.pace.rose")
        said = said.format(pct=render.whole_percent(did.share * 100))
        return style.warn(said), style.warn(_("cli.cputest.pace.best"))
    within = max(1, math.ceil((1 - did.share) * 100))
    return (_("cli.cputest.pace.steady"),
            _("cli.cputest.pace.within").format(pct=render.whole_percent(within)))


def _pace_rows(values: Sequence[float], top: float, did: Optional[Held], last: Callable[[int], str],
               look: Look, label: int, height: int, whole: bool = False) -> list[str]:
    """The rate, drawn with what it did beside it, on `height` lines; on
    just one, said and not drawn. `last`: what stretch the last so many
    values are. `whole`: every value, over all of the width."""
    name = look.style.dim(_cell(_("cli.cputest.pace"), label))
    said, more = _pace_said(did, look.style)
    if height < 2:
        return [f"  {name}{said}{', ' if did.how == 'steady' else ' '}{more}"] if did else []
    # The room of the longest, so that the line doesn't jump with it.
    beside = max(len(text) for text in (
        _("cli.cputest.pace.steady"), _("cli.cputest.pace.best"), last(WIDEST_BAR * 2),
        *(_(key).format(pct=render.whole_percent(88))
          for key in ("cli.cputest.pace.within", "cli.cputest.pace.fell", "cli.cputest.pace.rose"))))
    width = min(WIDEST_BAR, look.columns - 2 - label - 3 - beside)
    if whole:
        # Of those that share a point in a long test, the lowest: a fall is
        # what there is to see.
        cuts = [at * len(values) // (width * 2) for at in range(width * 2 + 1)]
        values = [min(values[start:max(end, start + 1)]) for start, end in zip(cuts, cuts[1:])]
    stretch = look.style.dim(last(min(len(values), width * 2)))
    notes = [said, more, stretch] if height > 2 else [said, stretch]
    drawn = _line(values, top, look, width, height)
    return [f"  {name if not at else ' ' * label}{row}   {note}".rstrip()
            for at, (row, note) in enumerate(zip(drawn, notes))]


def _bar(look: Look, share: float, width: int) -> str:
    """By half cells, where there is a stroke for one."""
    halves = max(0, min(width * 2, int(share * width * 2)))
    full, half = divmod(halves, 2)
    if not look.fine:
        return look.style.accent("#" * full) + look.style.dim("-" * (width - full))
    return look.style.accent("━" * full + "╾" * half) + look.style.dim("─" * (width - full - half))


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
    room = min(WIDEST_BAR, look.columns - 2 - len(name) - len(said) - 1)
    bar = f"{_bar(look, share, room)} " if room >= 4 else ""
    return f"  {look.style.dim(name)}{bar}{said if bar else said.strip()}"


def running(state: State, look: Look) -> list[str]:
    """The screen of a test under way, no wider nor taller than the
    terminal: what doesn't fit goes, the least needed first."""
    style, plan, live = look.style, state.plan, state.live
    points = state.score()
    machine = render.cpu_test_machine(state.cpu) if state.cpu is not None else ""
    length = render.cpu_test_length(plan.seconds)
    rows = [(5, _("cli.cputest.machine"), [machine, machine.split(" · ")[0]]),
            (4, _("cputest.option.test"),
             [f"{length} · {render.cpu_test_threads(plan.threads, len(plan.cpus))}", length]),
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
                     _("cli.cputest.now").format(v=render.hz(clock))))
    if state.cpu is not None and state.cpu.temperature_c is not None:
        rows.append((6, _("sensor.temp"),
                     f"{render.temperature_whole(state.cpu.temperature_c)} · "
                     + _("cputest.peak").format(temp=render.temperature_whole(state.peak_c))))
    label = _label_width([name for _rank, name, _value in rows if name]
                         + [_("cputest.warming"), _("cli.cputest.measuring"), _("cli.cputest.pace")])
    if look.columns < CRAMPED:
        label = 0
    rows += [(0, "", ""), (2, "", style.dim(_("cli.cputest.cancel")))]

    title = (4, f"  {style.bold(_('cputest.title'))} · {_('cputest.test.render')}")
    lines = [title, (0, "")]
    for rank, name, value in rows:
        if name is None:
            lines.append((rank, _progress(state, look, label)))
        elif name:
            if isinstance(value, list):
                # The whole of it, or what of it isn't cut halfway.
                room = look.columns - 2 - len(_cell(name, label))
                value = next((one for one in value if len(one) <= room), value[-1])
            lines.append((rank, f"  {style.dim(_cell(name, label))}{value}"))
        else:
            lines.append((rank, f"  {value}" if value else ""))
    if state.paces and not look.narrow:
        # As tall as fits with the rest, and a blank line before it.
        drawn = _pace_rows(state.paces, state.best_pace, state.held(), _last_seconds, look, label,
                           min(TALLEST_LINE, look.lines - len(lines) - 1))
        if drawn:
            lines[-2:-2] = [(0, "")] + [(3, row) for row in drawn]
    while len(lines) > max(1, look.lines):
        least = min(rank for rank, _line in lines)
        # From the bottom up, so the blank lines at the top are the last.
        del lines[max(at for at, (rank, _line) in enumerate(lines) if rank == least)]
    return [look.text(line) for _rank, line in lines]


def _last_seconds(many: int) -> str:
    """What the last so many of `State.paces` are: «last 24 s»."""
    return _("cli.cputest.pace.last").format(n=round(many * PACE_STEP_S))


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
        # A second Ctrl+C here would leave the terminal without its screen,
        # its cursor or its echo: the test has ended already.
        others = {}
        if threading.current_thread() is threading.main_thread():
            others = {one: signal.signal(one, signal.SIG_IGN) for one in (signal.SIGINT, signal.SIGTERM)}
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
            others[signal.SIGTSTP] = self._saved_stop
        for one, handler in others.items():
            signal.signal(one, handler)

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


def _score(result: cputest.Result, look: Look) -> list[str]:
    """The figure and what it is beside the reference machine's: in large
    where the terminal has the strokes and the room."""
    style = look.style
    versus = render.cpu_test_versus(result)
    points = cputest.score(result)
    # In a picture, one thread's would pass for the whole processor's.
    alone = f" · {render.threads(1)}" if result.threads_asked == cputest.ONE else ""
    if points is not None and look.fine:
        digits = [DIGITS[one] for one in str(round(points))]
        rows = [" ".join(digit[at] for digit in digits) for at in range(3)]
        beside = ("", _("cli.cputest.points") + alone, versus)
        if 2 + len(rows[0]) + 3 + max(map(len, beside)) <= look.columns:
            return [f"  {style.bold(style.accent(row))}   {style.bold(text) if text else ''}".rstrip()
                    for row, text in zip(rows, beside)]
    figure = render.cpu_test_figure(result) + alone
    shown = style.bold(style.accent(figure))
    if not versus:
        return [f"  {shown}"]
    if 2 + len(figure) + 3 + len(versus) <= look.columns:
        return [f"  {shown}   {versus}"]
    return [f"  {shown}", *_wrapped(versus, look, "  ")]


def _machine(result: cputest.Result) -> str:
    """«AMD Ryzen 7 5800X3D · 8 cores / 16 threads», what it knows of it."""
    known = [count for count in (render.cores(result.cores) if result.cores else "",
                                 render.threads(result.logical) if result.logical else "") if count]
    # With two, «2 ×», as the comparison says it.
    name = render.tested_processor(result.brand, result.processors or 1)
    return " · ".join([name, " / ".join(known)] if known else [name])


def ended(result: cputest.Result, earlier: Sequence[cputest.Result], look: Look,
          program: str, saved: bool = True) -> str:
    """A finished test, to stay on the terminal: its figure, the machine and
    how it was measured, whether the comparison takes it, the tests before
    it and how to send it. The first of it is what gets shared in a picture:
    it says by itself what was measured and with which Silux. `program`: how
    Silux is called here (`options.how_to_call`). `saved`: with this
    machine's others, which as root it isn't."""
    from .cli import _visible

    style = look.style
    lines = ["", f"  {style.bold(_('cputest.title'))} · Silux {result.version}".rstrip(), ""]
    if not result.measured:
        lines += _wrapped(render.cpu_test_outcome(result), look, "  ")
        return "\n".join(look.text(line) for line in (*lines, "")) + "\n"

    lines += [*_score(result, look), ""]
    mhz = cputest.mean_mhz(result)
    rows = [(_("cputest.option.test"),
             f"{_('cputest.test.render')} · {render.cpu_test_length(result.seconds_asked)} · "
             + render.cpu_test_threads(result.threads_asked, len(result.threads) or None))]
    if result.brand:
        rows.insert(0, (_("cli.cputest.machine"), _machine(result)))
    if mhz is not None:
        rows.append((_("cli.cputest.clock"),
                     _("cputest.mean_clock").format(clock=render.hz(mhz * 1e6))))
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
            lines += [f"  {style.dim(name)}", *_wrapped(value, look, "    ")]
    top, lines = lines, []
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
        lines += _wrapped(_("cli.cputest.compared" if saved else "cli.cputest.notsaved"), look, "  ")
    else:
        lines += _wrapped(_("cli.cputest.noreference"), look, "  ")

    curve = evened(result.curve, result.units / (result.measured_seconds or result.seconds_asked or 1))
    did = held(curve)

    def pace(height: int) -> list[str]:
        if look.narrow or did is None:
            return []
        rows = _pace_rows(
            curve, max(curve), did, lambda _many: _("cli.cputest.pace.over").format(
                time=render.duration(result.seconds_asked)), look, label, height, whole=True)
        return ["", *rows] if height > 1 else rows

    def before(many: int) -> list[str]:
        rows = _earlier(earlier[:many], look.columns - 4)
        return ["", f"  {style.bold(_('cputest.history.title'))}",
                *(f"    {row}" for row in rows)] if rows else []

    report = _("cli.cputest.file")
    # A report only brings a test the comparison takes (`report.cpu_test`).
    send = ["", f"  {style.bold(_('cli.cputest.tosend'))}",
            *_commands([(f"{program} --report {report}", _("cli.cputest.see")),
                        (f"{program} --send {report}", _("cli.cputest.send"))], look)
            ] if saved and cputest.comparable(result) else []
    # The score would go off the top of a terminal with less room than all of
    # it takes: what is least of this test goes, and never how it was measured.
    for many, height, sending in (*((many, TALLEST_LINE, send) for many in range(EARLIER_TESTS, -1, -1)),
                                  (0, 1, send), (0, 1, [])):
        said = [*top, *pace(height), *lines, *before(many), *sending, ""]
        # And a line for the shell's prompt.
        if sum(max(1, math.ceil(_visible(line) / look.columns)) for line in said) < look.lines:
            break
    return "\n".join(look.text(line) for line in said) + "\n"
