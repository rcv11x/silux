"""Lone readings: a board chip's value that jumps and is back in one or two
samples.

Some Super I/O chips now and then give, for a sample or two, the value of
another of their registers: another channel's temperature, or a temperature
read as a voltage. The driver keeps a reading for about a second and a half,
so at one sample a second it lasts two. Those readings stay in the current
value, which is what the chip said, but not in the minimum, maximum, mean or
chart.

A reading is lone when it jumps from the channel's last kept value by more
than `SPREAD_TIMES` its usual movement (the 99th percentile of its changes
from one sample to the next), or by more than `SIBLING_SPREAD_TIMES` while
it is another channel's value of the same chip in that sample; and the
channel is back within its usual movement one or two samples later. A
voltage that jumps and stays, like a Vcore under load, is kept.

Until a channel has `FIRST_SAMPLES` readings its movement isn't known: they
are all kept as they come, and at that reading the rule is run over them and
the channel's extremes are made again from what was clean.

Only board chips (Super I/O, WMI, ACPI): a processor's or a graphics card's
temperature can spike for a second, and that spike is real.
"""

from __future__ import annotations

from array import array
from dataclasses import dataclass, field
from typing import Iterable, Optional

from .model import DeviceKind, Sensor, SensorKind

FIRST_SAMPLES = 60
SPREAD_TIMES = 4
SIBLING_SPREAD_TIMES = 2
# Ten minutes at one sample a second: what «usual movement» is measured over.
STEPS_KEPT = 600
# The least jump that can count, per kind: two steps of a Super I/O's 12 mV,
# a fan's jitter, a few degrees.
FLOOR = {SensorKind.VOLTAGE: 0.024, SensorKind.FAN: 50.0, SensorKind.TEMPERATURE: 3.0}
# Within this, a reading is another channel's value.
SAME_VALUE = {kind: floor / 4 for kind, floor in FLOOR.items()}
# A lone reading lasts one or two samples.
MOST_HELD = 2
FIRST_MINUTE_PASSES = 3
# A channel's usual movement: this percentile of its changes. The first
# minute's first guess takes a lower one (`LoneReadings._first_minute`).
USUAL = 0.99
FIRST_GUESS = 0.90


def applies(sensor: Sensor) -> bool:
    return (sensor.device_kind == DeviceKind.BOARD and sensor.kind in FLOOR
            and not sensor.placeholder)


def siblings_matched(sensors: Iterable[Sensor]) -> dict[str, bool]:
    """For each board sensor, whether its value is that of another channel
    of the same chip and kind in this sample."""
    groups: dict[tuple, list[Sensor]] = {}
    for sensor in sensors:
        if applies(sensor):
            groups.setdefault((sensor.chip, sensor.device_key, sensor.kind), []).append(sensor)
    matched = {}
    for (_chip, _device, kind), members in groups.items():
        for sensor in members:
            matched[sensor.key] = any(
                other is not sensor and abs(other.value - sensor.value) <= SAME_VALUE[kind]
                for other in members)
    return matched


@dataclass
class Decision:
    """What a reading leaves: the values to count now, in order, and, once
    the first minute is judged, all of the channel's clean values so far."""

    kept: list[float] = field(default_factory=list)
    clean_so_far: Optional[list[float]] = None


class _Steps:
    """The last `STEPS_KEPT` changes, in an array reserved at once: four
    bytes apiece, and nothing that grows as samples come. A deque of Python
    floats took 32 bytes each, 600 times per channel."""

    def __init__(self) -> None:
        self._data = array("f", bytes(4 * STEPS_KEPT))
        self._next = 0
        self._count = 0

    def append(self, change: float) -> None:
        self._data[self._next] = change
        self._next = (self._next + 1) % STEPS_KEPT
        self._count = min(self._count + 1, STEPS_KEPT)

    def values(self):
        return self._data[:self._count]


@dataclass
class _Channel:
    kind: SensorKind
    readings: int = 0
    first: list = field(default_factory=list)
    steps: _Steps = field(default_factory=_Steps)
    last: Optional[float] = None
    held: list = field(default_factory=list)
    discarded: int = 0

    def usual(self) -> float:
        """The 99th percentile of the kept changes from one sample to the next."""
        return _percentile(self.steps.values())

    def keep(self, value: float) -> None:
        if self.last is not None:
            self.steps.append(abs(value - self.last))
        self.last = value

    def judge(self, value: float, matched: bool, usual: float) -> list[float]:
        """One reading by the rule: what it leaves to keep now."""
        floor = FLOOR[self.kind]
        back = max(SPREAD_TIMES * usual, floor)
        if self.held:
            if abs(value - self.last) <= back:
                self.discarded += len(self.held)
                self.held.clear()
                self.keep(value)
                return [value]
            if len(self.held) < MOST_HELD:
                self.held.append(value)
                return []
            # Away for three samples: it moved for real.
            kept = [*self.held, value]
            self.held.clear()
            for each in kept:
                self.keep(each)
            return kept
        jump = abs(value - self.last) if self.last is not None else 0.0
        if jump > back or (matched and jump > max(SIBLING_SPREAD_TIMES * usual, floor)):
            self.held.append(value)
            return []
        self.keep(value)
        return [value]


class LoneReadings:
    """The rule, channel by channel, over the samples as they come."""

    def __init__(self) -> None:
        self._channels: dict[str, _Channel] = {}

    def read(self, sensor: Sensor, matched: bool) -> Decision:
        channel = self._channels.get(sensor.key)
        if channel is None:
            channel = self._channels[sensor.key] = _Channel(sensor.kind)
        channel.readings += 1
        if channel.readings < FIRST_SAMPLES:
            channel.first.append((sensor.value, matched))
            return Decision(kept=[sensor.value])
        if channel.readings == FIRST_SAMPLES:
            channel.first.append((sensor.value, matched))
            return Decision(clean_so_far=self._first_minute(channel))
        return Decision(kept=channel.judge(sensor.value, matched, channel.usual()))

    def discarded(self, key: str) -> int:
        channel = self._channels.get(key)
        return channel.discarded if channel else 0

    def reset(self, key: Optional[str] = None) -> None:
        if key is None:
            self._channels.clear()
        else:
            self._channels.pop(key, None)

    @staticmethod
    def _first_minute(channel: _Channel) -> list[float]:
        """The first readings judged as if the rule had known the channel's
        movement from the start.

        Their movement includes the lone readings themselves: in a minute's
        sixty changes, a lone reading's way out and back are the top ones,
        and the 99th percentile lands on them. The first guess takes the
        90th, which leaves out six; then the movement is measured again on
        what was kept, and judged again, until it no longer changes.
        """
        values = [value for value, _matched in channel.first]
        usual = _percentile([abs(b - a) for a, b in zip(values, values[1:])], FIRST_GUESS)
        for _pass in range(FIRST_MINUTE_PASSES):
            judged = _Channel(channel.kind)
            clean = []
            for value, matched in channel.first:
                clean += judged.judge(value, matched, usual)
            again = judged.usual()
            if again == usual:
                break
            usual = again
        channel.steps, channel.last = judged.steps, judged.last
        channel.held, channel.discarded = judged.held, judged.discarded
        channel.first = []
        return clean


def _percentile(changes, fraction: float = USUAL) -> float:
    ordered = sorted(changes)
    return ordered[int(fraction * (len(ordered) - 1))] if ordered else 0.0
