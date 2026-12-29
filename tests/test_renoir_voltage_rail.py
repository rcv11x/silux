"""Most APUs' «vddgfx» goes by its rail's name.

The firmware calls it VDDCR_VDD (smu12_driver_if.h and the smu13 ones). A
5700U showed it as its graphics' voltage, and it went from 0.67 to 1.40 V
with the graphics still at 400 MHz; a 9950X3D, from 1.10 to 1.39 V with them
still at 600.
"""

import unittest

from silux import render
from silux.i18n import _
from silux.model import SensorKind
from silux.settings import Preferences
from silux.tracking import Tracker
from tests import qt
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados

RENOIR = ("ryzen5-4600h", "ryzen5-5600g-rx5500xt", "ryzen7-5700u", "ryzen7-5825u")
# Phoenix and Hawk Point, and the desktop Ryzen 7000 and 9000's graphics.
LATER = ("ryzen7-8700g", "ryzen7-8745hs", "ryzen9-7900", "ryzen9-9950x3d",
         "ryzen9-9950x3d-rtx5090")


def _core_rails(dump):
    snapshot = shared_snapshot(EQUIPOS / dump)
    apus = {f"gpu:{g.pci_slot}" for g in snapshot.gpus if g.gives_vddcr_vdd}
    rails = [s for s in snapshot.sensors if s.kind is SensorKind.VOLTAGE and s.gpu_core_rail]
    return ([s for s in rails if s.device_key in apus],
            [s for s in rails if s.device_key not in apus])


class TestTheRail(unittest.TestCase):

    def test_it_isnt_given_as_the_graphics_voltage(self):
        why = _("gpu.na.renoir.voltage")
        for dump in RENOIR + LATER:
            with self.subTest(dump=dump):
                gpu = next(g for g in shared_snapshot(EQUIPOS / dump).gpus if g.gives_vddcr_vdd)
                self.assertIsNone(gpu.voltage_v)
                self.assertIn(f"- {_('gpu.sensor.voltage')}: {render.DASH} ({why})",
                              section(dump, _("nav.graphics")))

    def test_sensors_has_it_with_its_name(self):
        for dump in RENOIR + LATER:
            with self.subTest(dump=dump):
                [rail], _others = _core_rails(dump)
                self.assertEqual(rail.label, "VDDCR_VDD")
                self.assertGreater(rail.value, 0.5)

    def test_which_dumps_have_it(self):
        """Every other card keeps its own voltage: a Van Gogh's firmware has
        one for the graphics (VDDCR_GFX), and that is what it gives."""
        found = {folder.name for folder in volcados()
                 if any(g.gives_vddcr_vdd for g in shared_snapshot(folder).gpus)}
        self.assertEqual(found, set(RENOIR + LATER))
        for dump in ("custom-apu-0405", "custom-apu-0405-steamos"):
            with self.subTest(dump=dump):
                _own, [rail] = _core_rails(dump)
                self.assertEqual(rail.label, _("sensor.gpucore"))

    def test_only_a_graphics_own_is_said_to_switch_off_at_rest(self):
        from silux.ui import theme
        from silux.ui.pages.monitor import MonitorPage

        page = MonitorPage(theme.palette_for(qt.app(), "dark"), Preferences().normalized(),
                           Tracker())
        self.addCleanup(page.deleteLater)
        own, others = _core_rails("ryzen5-5600g-rx5500xt")
        self.assertNotIn(_("sensors.gpucore.off"), page._tooltip(own[0]))
        self.assertIn(_("sensors.gpucore.off"), page._tooltip(others[0]))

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
