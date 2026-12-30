"""Minimum, maximum and mean per sensor.

Anyone can show the current value; knowing how hot it got during a game, or
whether a fan stopped for a moment, takes memory. Kept out of the model: the
snapshot is a photo, this is the film.
"""

from __future__ import annotations

import copy
from collections import deque
from dataclasses import dataclass, field
from typing import Iterable, Optional

from .lone_readings import LoneReadings, applies, siblings_matched
from .model import DeviceKind, Sensor, SensorKind

# Sixty samples at one second is the last minute, enough to see a trend. A
# hundred sensors by sixty samples is about 200 KB; more would only flatten
# the curve.
HISTORY_LENGTH = 60
# A minute of readings without a single change, for `Tracker.still_beside`.
STILL_SAMPLES = 60
# How far the processor has to go for a zone that didn't move to be worth a
# word: with less, the inside of a computer can well stay the same.
PROCESSOR_MOVED_C = 15.0
# hwmon's name for the firmware's ACPI zones.
ACPI_ZONES = "acpitz"


@dataclass
class Extremes:
    minimum: float
    maximum: float
    total: float = 0.0
    samples: int = 0
    last: float = 0.0
    # The recent series: the extremes say where the sensor has been, this
    # says where it is heading. One point more than the minute it shows: the
    # one going out by the left while a curve glides.
    history: deque = field(default_factory=lambda: deque(maxlen=HISTORY_LENGTH + 1))
    # Point by point, whether the sensor rested: that one is the last value
    # measured, held so that the curve goes on, and no reading of then.
    rested: deque = field(default_factory=lambda: deque(maxlen=HISTORY_LENGTH + 1))

    def add_point(self, value: float, rested: bool = False) -> None:
        self.history.append(value)
        self.rested.append(rested)

    @property
    def average(self) -> float:
        """The running mean, kept between the extremes: summed in floating
        point, six equal readings averaged a hair above themselves and
        rounded to a tenth above the maximum."""
        if not self.samples:
            return self.last
        return min(max(self.total / self.samples, self.minimum), self.maximum)


@dataclass
class Tracker:
    """Tracks a set of values by key."""

    _values: dict[str, Extremes] = field(default_factory=dict)
    # A copy that takes no more readings: the session's, in a report's window,
    # which would otherwise add its own snapshot to them twice.
    frozen: bool = False
    _lone: LoneReadings = field(default_factory=LoneReadings)

    def frozen_copy(self) -> "Tracker":
        return Tracker(_values=copy.deepcopy(self._values), frozen=True,
                       _lone=copy.deepcopy(self._lone))

    def update_sensors(self, sensors: Iterable[Sensor]) -> None:
        """A sample's sensors, a board chip's lone readings left out
        (`lone_readings`). An idle thread's clock counts for nothing: only
        its curve goes on, at the last one measured and marked so."""
        if self.frozen:
            return
        sensors = list(sensors)
        matched = siblings_matched(sensors)
        for sensor in sensors:
            if sensor.at_rest:
                if (entry := self._values.get(sensor.key)) is not None:
                    entry.add_point(entry.last, rested=True)
                continue
            if not applies(sensor):
                self.update(sensor.key, sensor.value)
                continue
            decision = self._lone.read(sensor, matched.get(sensor.key, False))
            if decision.clean_so_far is not None:
                self._values.pop(sensor.key, None)
                kept = decision.clean_so_far
            else:
                kept = decision.kept
            for value in kept:
                self.update(sensor.key, value)

    def discarded(self, key: str) -> int:
        """How many lone readings of this sensor were left out."""
        return self._lone.discarded(key)

    def samples(self) -> int:
        """The most readings any sensor has: how much session this is."""
        return max((e.samples for e in self._values.values()), default=0)

    def update(self, key: str, value: Optional[float]) -> None:
        if value is None or self.frozen:
            return
        entry = self._values.get(key)
        if entry is None:
            entry = Extremes(minimum=value, maximum=value,
                             total=value, samples=1, last=value)
            entry.add_point(value)
            self._values[key] = entry
            return
        entry.minimum = min(entry.minimum, value)
        entry.maximum = max(entry.maximum, value)
        entry.total += value
        entry.samples += 1
        entry.last = value
        entry.add_point(value)

    def get(self, key: str) -> Optional[Extremes]:
        return self._values.get(key)

    def reset(self, key: Optional[str] = None) -> None:
        """Reset one sensor, or all of them: the usual reset min/max button."""
        if key is None:
            self._values.clear()
        else:
            self._values.pop(key, None)
        self._lone.reset(key)

    def __len__(self) -> int:
        return len(self._values)

    def still_beside(self, sensor: Sensor, siblings: Iterable[Sensor]) -> Optional[tuple[Sensor, float]]:
        """A temperature that hasn't changed in `STILL_SAMPLES` readings while
        another of its device's did: that one and how far it moved, else
        None. Some probes publish a fixed number; a real one can be still
        too, so this only says what was seen and hides nothing."""
        if sensor.kind is not SensorKind.TEMPERATURE:
            return None
        own = self._values.get(sensor.key)
        if own is None or own.samples < STILL_SAMPLES or own.minimum != own.maximum:
            return None
        moved = []
        for other in siblings:
            if (other.key == sensor.key or other.kind is not SensorKind.TEMPERATURE
                    or other.device_key != sensor.device_key):
                continue
            extremes = self._values.get(other.key)
            if extremes is not None and extremes.maximum > extremes.minimum:
                moved.append((extremes.maximum - extremes.minimum, other))
        if not moved:
            return None
        spread, other = max(moved, key=lambda pair: pair[0])
        return other, spread

    def still_beside_the_processor(self, sensor: Sensor,
                                   sensors: Iterable[Sensor]) -> Optional[float]:
        """How far the processor moved while one of the firmware's ACPI zones,
        which has no other probe beside it, didn't change in `STILL_SAMPLES`
        readings; None if either isn't so. A zone can measure something that
        stays put, and a cool room is at 20 °C: this says what was seen, and
        the sensor stays. Not of one already said to be a fixed value, nor
        with a processor read for longer than the zone: it may have moved
        before."""
        own = self._values.get(sensor.key)
        if (sensor.chip != ACPI_ZONES or sensor.kind is not SensorKind.TEMPERATURE
                or sensor.placeholder
                or own is None or own.samples < STILL_SAMPLES or own.minimum != own.maximum):
            return None
        spreads = [extremes.maximum - extremes.minimum for other in sensors
                   if other.kind is SensorKind.TEMPERATURE and other.key != sensor.key
                   and other.device_kind == DeviceKind.CPU
                   and (extremes := self._values.get(other.key)) is not None
                   and extremes.samples <= own.samples]
        spread = max(spreads, default=0.0)
        return spread if spread >= PROCESSOR_MOVED_C else None
