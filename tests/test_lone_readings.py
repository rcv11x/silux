"""A board chip's lone readings stay out of the extremes and the chart.

An it8688 gives, now and then and for two samples, another register's value:
another channel's temperature, a temperature read as a voltage (396 mV = 33
× 12 mV), a parked fan at 64 RPM. Two series recorded on the board the
5800x3d dump comes from, at one sample a second: twenty minutes at rest and
ten with the CPU test on every thread (tests/fixtures/series/). Each sample
is the dump's own sensors with that sample's values.

«Odd» is how the measurement counted them: a reading far from both
neighbours while they agree, also over two samples. It undercounts, as its
width is measured with the odd readings in: the rule also drops others of the
same shape, which the tests here don't count against it.
"""

import dataclasses
import gzip
import json
import pathlib
import unittest

from silux import lone_readings, render
from silux.model import SensorKind
from silux.tracking import Tracker
from tests.test_equipos import EQUIPOS, shared_snapshot

SERIES = pathlib.Path(__file__).parent / "fixtures" / "series"
SCALE = {SensorKind.VOLTAGE: 1000, SensorKind.FAN: 1, SensorKind.TEMPERATURE: 1000}
# The analysis's floors, in hwmon's units, halved for its width.
ODD_FLOOR = {SensorKind.VOLTAGE: 12, SensorKind.FAN: 25, SensorKind.TEMPERATURE: 1500}

# What the rule left out of each series when it was written: every odd
# reading (84 and 42), and the rest of the same shape. Under load, also the
# 102 °C that follows a -90 the sensor can't read (`Sensor.plausible`).
LEFT_OUT = {"x570-it8688-reposo": 194, "x570-it8688-carga": 56}


def series(name: str) -> list[dict]:
    with gzip.open(SERIES / f"{name}.json.gz", "rt", encoding="utf-8") as kept:
        return json.load(kept)["samples"]


def board_sensors():
    """The 5800x3d dump's sensors that the series recorded, by key."""
    snapshot = shared_snapshot(EQUIPOS / "5800x3d")
    recorded = set(series("x570-it8688-carga")[0])
    return {s.key: s for s in snapshot.sensors if s.key in recorded}


def sensors_at(templates: dict, sample: dict) -> list:
    return [dataclasses.replace(sensor, value=sample[key] / SCALE[sensor.kind])
            for key, sensor in templates.items() if sample.get(key) is not None]


def odd(values: list, floor: float) -> set:
    """measured.LEEME's count (herramientas/sensores/analizar_serie.py)."""
    steps = sorted(abs(b - a) for a, b in zip(values, values[1:])
                   if a is not None and b is not None)
    width = max(steps[int(0.99 * (len(steps) - 1))] if steps else 0, 1, floor)
    found = set()
    for i in range(1, len(values) - 1):
        if values[i - 1] is None or values[i] is None:
            continue
        for span in (1, 2):
            if i + span >= len(values) or values[i + span] is None:
                continue
            prev, nxt, inner = values[i - 1], values[i + span], values[i:i + span]
            if abs(prev - nxt) <= width and all(v is not None and abs(v - prev) > 3 * width
                                                and abs(v - nxt) > 3 * width for v in inner):
                found.update(range(i, i + span))
                break
    return found


def tracked(name: str, samples: int = None) -> Tracker:
    """As Sensors keeps them: only what each sensor can read."""
    templates = board_sensors()
    tracker = Tracker()
    for sample in series(name)[:samples]:
        tracker.update_sensors(s for s in sensors_at(templates, sample) if s.plausible)
    return tracker


class TestTheSeries(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.templates = board_sensors()
        cls.trackers = {name: tracked(name) for name in LEFT_OUT}

    def test_no_odd_reading_reaches_the_extremes(self):
        for name, tracker in self.trackers.items():
            samples = series(name)
            for key, sensor in self.templates.items():
                if not lone_readings.applies(sensor):
                    continue
                with self.subTest(series=name, sensor=key):
                    raw = [s.get(key) for s in samples]
                    drop = odd(raw, ODD_FLOOR[sensor.kind])
                    clean = [v / SCALE[sensor.kind] for i, v in enumerate(raw)
                             if i not in drop and v is not None]
                    extremes = tracker.get(key)
                    self.assertGreaterEqual(extremes.minimum, min(clean) - 1e-9)
                    self.assertLessEqual(extremes.maximum, max(clean) + 1e-9)

    def test_how_many_it_left_out(self):
        for name, tracker in self.trackers.items():
            with self.subTest(series=name):
                self.assertEqual(sum(tracker.discarded(key) for key in self.templates),
                                 LEFT_OUT[name])

    def test_the_vcore_moves_for_real_and_is_kept(self):
        key = "it8688_40050607/in0"
        for name, tracker in self.trackers.items():
            raw = [s[key] / 1000 for s in series(name)]
            with self.subTest(series=name):
                self.assertEqual(tracker.discarded(key), 0)
                self.assertEqual((tracker.get(key).minimum, tracker.get(key).maximum),
                                 (min(raw), max(raw)))

    def test_a_rise_that_stays_is_kept(self):
        # When the CPU test starts, the socket's temperature on the board
        # goes from 53 to 76 °C in a few seconds, and fan 1 from 1004 to
        # 1245 RPM: jumps the rule holds, and lets through as they stay.
        tracker = self.trackers["x570-it8688-carga"]
        for key in ("gigabyte_wmi/temp3", "it8688_40050607/fan1"):
            raw = [s[key] for s in series("x570-it8688-carga") if s.get(key) is not None]
            scale = SCALE[self.templates[key].kind]
            with self.subTest(sensor=key):
                self.assertEqual(tracker.get(key).maximum, max(raw) / scale)

    def test_the_value_of_another_channel_is_told_apart(self):
        # Second 57 at rest: temp4 reads 48 °C, temp3's value then.
        sample = series("x570-it8688-reposo")[57]
        matched = lone_readings.siblings_matched(sensors_at(self.templates, sample))
        self.assertTrue(matched["it8688_40050607/temp4"])
        self.assertFalse(matched["it8688_40050607/temp2"])

    def test_never_the_processors(self):
        # Under load Tctl goes from 49 to 80 °C in a second or two: real.
        for key in ("k10temp/temp1", "k10temp/temp3"):
            raw = [s[key] / 1000 for s in series("x570-it8688-carga")]
            extremes = self.trackers["x570-it8688-carga"].get(key)
            with self.subTest(sensor=key):
                self.assertFalse(lone_readings.applies(self.templates[key]))
                self.assertEqual((extremes.minimum, extremes.maximum), (min(raw), max(raw)))
                self.assertEqual(extremes.samples, len(raw))


class TestTheFirstMinute(unittest.TestCase):
    """At rest the it8688 gave three in its first minute: fan4 at 90 RPM with
    nothing plugged in (seconds 19 and 20), in6 at 396 mV (43 and 44), and
    temp4 at 48 °C (57 and 58)."""

    def test_kept_as_they_come_until_the_channel_is_known(self):
        tracker = tracked("x570-it8688-reposo", 59)
        self.assertEqual(tracker.get("it8688_40050607/fan4").maximum, 90)
        self.assertEqual(tracker.get("it8688_40050607/in6").minimum, 0.396)
        self.assertEqual(tracker.discarded("it8688_40050607/fan4"), 0)

    def test_then_judged_and_its_extremes_made_again(self):
        tracker = tracked("x570-it8688-reposo", 60)
        self.assertEqual(tracker.get("it8688_40050607/fan4").maximum, 0)
        self.assertEqual(tracker.get("it8688_40050607/in6").minimum, 1.38)
        self.assertEqual(tracker.get("it8688_40050607/temp4").maximum, 35)
        self.assertEqual(tracker.discarded("it8688_40050607/fan4"), 2)
        # The chart keeps only what was clean.
        self.assertNotIn(90, tracker.get("it8688_40050607/fan4").history)


class TestInTheSensorsPage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from tests import qt

        qt.app()

    def test_its_tooltip_says_how_many(self):
        from tests import pantalla

        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        templates = board_sensors()
        others = [s for s in snapshot.sensors if s.key not in templates]
        samples = [dataclasses.replace(snapshot, sensors=tuple(others + sensors_at(templates, s)))
                   for s in series("x570-it8688-reposo")[:61]]
        with pantalla.Ventana(samples[0]) as window:
            # The first minute while another page is open, and the next
            # sample with Sensors open, as the window hands them out.
            for sample in samples[1:60]:
                window.monitor_page.record(sample)
            window.select_section("Sensores")
            window._on_sample(samples[60])
            row = window.monitor_page.tree._rows["it8688_40050607/fan4"]
            tooltip = row.toolTip(1)
        self.assertIn(render.counted("sensors.lone.discarded", 2), tooltip)


if __name__ == "__main__":
    unittest.main()
