"""On an AMD APU, each «Package» row says its source: RAPL or the PPT.

A Ryzen 5 4600H laptop (December 2026) showed two «Package» rows at once,
6.5 W under the processor and 15 W under its Vega: RAPL's energy counter and
amdgpu's PPT, two counts of the same chip with the same name. On an AMD APU
they are «Package (RAPL)» and «Package (PPT)»; elsewhere, «Package» as
before. Only the names change: the keys stay.
"""

import os
import unittest

from silux.i18n import _
from silux.model import SensorKind
from tests import qt
from tests.screens import section
from tests.test_equipos import EQUIPOS
from tests.test_volcar_equipo import _herramienta

APU = "ryzen5-4600h"
DISCRETE = "5800x3d"          # an AMD with a Radeon card, no integrated one
# What the package counter moves between the two samples, in microjoules.
PACKAGE_UJ = 6_000_000


def _with_rapl_running(name: str):
    """A dump's snapshot with RAPL's package counter readable and moving, a
    second apart. On its machine only root read it; a udev rule (as on the
    5800X3D) opens it to the user, which is what is done here."""
    from silux.collector import Collector
    from tests.interval import fake_clock, next_snapshot

    with _herramienta().mounted(EQUIPOS / name) as root, fake_clock() as clock:
        counter = root / "sys/devices/virtual/powercap/intel-rapl/intel-rapl:0/energy_uj"
        os.chmod(counter, 0o644)
        if not counter.read_text().strip():
            counter.write_text("1000000\n")
        collector = Collector()
        try:
            collector.snapshot()
            counter.write_text(f"{int(counter.read_text()) + PACKAGE_UJ}\n")
            return next_snapshot(collector, clock)
        finally:
            collector.close()


def _rapl(snapshot):
    return next(s for s in snapshot.sensors if s.key == "rapl/package_w")


class TestTheApusPackages(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.apu = _with_rapl_running(APU)
        cls.discrete = _with_rapl_running(DISCRETE)

    def test_the_processor_s_is_rapl(self):
        self.assertEqual(_rapl(self.apu).label, _("sensor.package.rapl"))

    def test_the_integrated_graphics_is_the_ppt(self):
        ppt = [s for s in self.apu.sensors if s.chip == "amdgpu" and s.chip_label == "PPT"
               and s.kind is SensorKind.POWER]
        self.assertTrue(ppt)
        self.assertEqual({s.label for s in ppt}, {_("sensor.package.ppt")})
        self.assertIn(f"- {_('sensor.package.ppt')} ·", section(APU, "Sensores"))

    def test_without_an_apu_package_stays(self):
        self.assertEqual(_rapl(self.discrete).label, _("sensor.package"))
        card = [s for s in self.discrete.sensors if s.chip == "amdgpu"
                and s.chip_label == "PPT"]
        self.assertEqual({s.label for s in card}, {_("sensor.package")})

    def test_the_rapl_row_says_what_it_counts(self):
        from silux.settings import Preferences
        from silux.tracking import Tracker
        from silux.ui import theme
        from silux.ui.pages.monitor import MonitorPage

        app = qt.app()
        page = MonitorPage(theme.palette_for(app, "dark"), Preferences().normalized(), Tracker())
        self.addCleanup(lambda: qt.close_and_delete(page))
        page.apply(self.apu)
        app.processEvents()
        self.assertIn(_("sensors.rapl.apu"), page._tooltip(_rapl(self.apu)))
        page.apply(self.discrete)
        app.processEvents()
        self.assertNotIn(_("sensors.rapl.apu"), page._tooltip(_rapl(self.discrete)))

    def test_the_ppt_row_names_the_rapl_one_as_shown(self):
        # Its tooltip once said the PPT was the whole package, which a
        # Raphael desktop's (0.1 W beside RAPL's 85 W) proved false: it now
        # says only that it's amdgpu's, another count than «Package (RAPL)».
        from silux.settings import Preferences
        from silux.tracking import Tracker
        from silux.ui import theme
        from silux.ui.pages.monitor import MonitorPage

        app = qt.app()
        page = MonitorPage(theme.palette_for(app, "dark"), Preferences().normalized(), Tracker())
        self.addCleanup(lambda: qt.close_and_delete(page))
        page.apply(self.apu)
        app.processEvents()
        ppt = next(s for s in self.apu.sensors if s.chip == "amdgpu" and s.chip_label == "PPT"
                   and s.kind is SensorKind.POWER)
        tip = page._tooltip(ppt)
        self.assertIn(_("sensors.ppt.apu"), tip)
        self.assertIn(_("sensor.package.rapl"), _("sensors.ppt.apu"))


class TestTheRaplTip(unittest.TestCase):

    def test_it_says_where_the_ppt_is_shown(self):
        # The author's text (13 December): the RAPL row says the firmware
        # keeps another count, the PPT, and where it is: under the graphics.
        from silux import i18n

        self.addCleanup(i18n.set_language, i18n.current())
        for language, where in (("es", "(el PPT, en la gráfica)"),
                                ("en", "(the PPT, shown under the graphics)")):
            i18n.set_language(language)
            self.assertIn(where, _("sensors.rapl.apu"))


if __name__ == "__main__":
    unittest.main()
