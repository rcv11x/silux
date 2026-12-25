"""A Ryzen 4000 or 5000's «vddgfx» goes by its rail's name.

The firmware calls it VDDCR_VDD (smu12_driver_if.h). A 5700U showed it as
its graphics' voltage, and it went from 0.67 to 1.40 V with the graphics
still at 400 MHz.
"""

import unittest

from silux import render
from silux.i18n import _
from silux.model import SensorKind
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

RENOIR = ("ryzen5-4600h", "ryzen5-5600g-rx5500xt", "ryzen7-5700u", "ryzen7-5825u")


def _core_rails(dump):
    snapshot = shared_snapshot(EQUIPOS / dump)
    renoir = {f"gpu:{g.pci_slot}" for g in snapshot.gpus if g.is_renoir}
    rails = [s for s in snapshot.sensors if s.kind is SensorKind.VOLTAGE and s.gpu_core_rail]
    return ([s for s in rails if s.device_key in renoir],
            [s for s in rails if s.device_key not in renoir])


class TestTheRail(unittest.TestCase):

    def test_it_isnt_given_as_the_graphics_voltage(self):
        why = _("gpu.na.renoir.voltage")
        for dump in RENOIR:
            with self.subTest(dump=dump):
                gpu = next(g for g in shared_snapshot(EQUIPOS / dump).gpus if g.is_renoir)
                self.assertIsNone(gpu.voltage_v)
                self.assertIn(f"- {_('gpu.sensor.voltage')}: {render.DASH} ({why})",
                              section(dump, _("nav.graphics")))

    def test_sensors_has_it_with_its_name(self):
        for dump in RENOIR:
            with self.subTest(dump=dump):
                [rail], _others = _core_rails(dump)
                self.assertEqual(rail.label, "VDDCR_VDD")
                self.assertGreater(rail.value, 0.5)

    def test_the_card_beside_it_keeps_its_own(self):
        _own, [rail] = _core_rails("ryzen5-5600g-rx5500xt")
        self.assertEqual(rail.label, _("sensor.gpucore"))

    def test_what_it_feeds_isnt_said(self):
        # No document of AMD's says it.
        for language in ("es", "en"):
            self.assertNotRegex(_texts(language)["gpu.na.renoir.voltage"].lower(),
                                "procesador|processor|núcleo|core|alimenta|feeds")


def _texts(language):
    import json
    import pathlib

    from silux import db

    return json.loads((pathlib.Path(db.__file__).parent / "lang" / f"{language}.json")
                      .read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
