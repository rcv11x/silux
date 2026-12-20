"""Minimum, maximum and mean are only shown when there was time to have
them. The report's window had seen one snapshot, twice, and Sensores came
out as «Tctl · 61.5 · 61.5 · 61.5 · 61.5» on every row: a reading three more
times, read as figures.

- From the terminal, Sensores has only its current values, and says why.
- From the window, it has the session's, as they were: the report's own
  window doesn't add its snapshot to them.
- In the window, with one reading the three columns are «—».
"""

import unittest

from silux.i18n import _
from silux.tracking import Tracker
from tests import pantalla, qt
from tests.interval import later
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "5800x3d-noviembre"


def _sensores(report: str) -> list[str]:
    section = report.split(f"\n## {_('nav.sensors')}\n", 1)[1].split("\n## ", 1)[0]
    return [line for line in section.splitlines() if line.strip()]


class TestTheReport(unittest.TestCase):
    def setUp(self):
        qt.app()
        self.snapshot = shared_snapshot(EQUIPOS / DUMP)
        self.sensor = next(s for s in self.snapshot.sensors
                           if s.kind.value == "temperature" and not s.placeholder)

    def test_from_the_terminal_only_the_current_value(self):
        from silux.ui import full_report

        lines = _sensores(full_report.build(self.snapshot, sections=["sensors"]))
        self.assertEqual(lines[0], _("report.sensors.now"))
        header = next(line for line in lines if line.startswith("*"))
        self.assertNotIn(_("sensors.col.min"), header)
        self.assertNotIn(_("sensors.col.avg"), header)
        row = next(line for line in lines if f"{self.sensor.label} · " in line)
        self.assertEqual(row.count(" · "), 1, row)

    def test_from_the_window_the_sessions(self):
        from silux.ui import full_report

        tracker = Tracker()
        for value in (50.0, 60.0, 55.0):
            tracker.update(self.sensor.key, value)
        lines = _sensores(full_report.build(self.snapshot, sections=["sensors"],
                                            tracker=tracker))
        self.assertEqual(lines[0], _("report.sensors.session").format(n=3))
        row = next(line for line in lines if f"{self.sensor.label} · " in line)
        self.assertTrue(row.endswith(" · 50.0 · 60.0 · 55.0"), row)
        # The report's window didn't count its own snapshot in them.
        self.assertEqual(tracker.get(self.sensor.key).samples, 3)


class TestTheWindow(unittest.TestCase):
    def test_one_reading_has_no_extremes(self):
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / DUMP)
        sensor = next(s for s in snapshot.sensors if s.kind.value == "temperature")
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Sensores")
            page = window.monitor_page
            self.assertEqual(page._values(sensor)[1:], ["—", "—", "—"])
            window._on_sample(later(snapshot))
            self.assertNotIn("—", page._values(sensor)[1:])


if __name__ == "__main__":
    unittest.main()
